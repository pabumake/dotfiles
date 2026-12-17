"""Install shared Stow packages without replacing Omarchy's desktop defaults."""

import argparse
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

import layout_migrations


REPO = Path(__file__).resolve().parents[3]
# Stow packages by the folder that holds them. Stow takes one --dir per run, so
# each folder is stowed separately; package names stay unique across folders.
STOW_DIRS = {
    "shared": ("nvim", "starship", "yazi", "gh-manager", "herdr-app", "claude", "codex"),
    "linux/omarchy": ("omarchy-bash", "omarchy-desktop", "omarchy-handy"),
    # Shell plugins keep the plugin's own layout: each one is a package whose
    # files link into ~/.config/omarchy/plugins/<id>/.
    "linux/omarchy/plugins": ("pabu.hold-to-quit",),
}
# Home-relative folder each package links into, by Stow folder; $HOME if absent.
STOW_TARGETS = {"linux/omarchy/plugins": ".config/omarchy/plugins/{name}"}
PACKAGES = tuple(f"{folder}/{name}" for folder, names in STOW_DIRS.items() for name in names)
DEPENDENCIES = (
    "git", "stow", "starship", "eza", "yazi", "neovim", "ripgrep",
    "fd", "fzf", "lazygit", "ffmpeg", "7zip", "jq", "poppler",
    "zoxide", "resvg", "imagemagick", "tree-sitter-cli",
    "ttf-jetbrains-mono-nerd", "ttf-hack-nerd",
    # Herdr has no `-e <command>` mode, so Omarchy menus and TUI launchers need
    # a real emulator for xdg-terminal-exec. Ghostty is Omarchy's default one.
    "ghostty",
)
SOURCE_LINE = '[[ -r "$HOME/.config/pabu-dotfiles/bash.sh" ]] && source "$HOME/.config/pabu-dotfiles/bash.sh"'
AUR_PACKAGES = ("keeper-password-manager", "zen-browser-bin", "handy-bin")
# Installed only with --gaming.
GAMING_AUR_PACKAGES = ("input-remapper-git", "wowup-cf-bin")
# Opt-in packages under evaluation. Orion is currently a macOS-only trial here.
TRIAL_DEPENDENCIES = ()
TRIAL_AUR_PACKAGES = ()
RETIRED_PACKAGES = ("cliamp", "herdr")
HERDR_APP_INSTALL_URL = "https://releases.herdr.dev/app/install.sh"
MIME_DEFAULTS = {
    "text/html": "zen.desktop",
    "application/xhtml+xml": "zen.desktop",
    "x-scheme-handler/http": "zen.desktop",
    "x-scheme-handler/https": "zen.desktop",
    "x-scheme-handler/keeper": "keeperpasswordmanager.desktop",
}
GAMING_MIME_DEFAULTS = {
    "x-scheme-handler/steam": "steam.desktop",
    "x-scheme-handler/steamlink": "steam.desktop",
}


def installed(package):
    return subprocess.run(["pacman", "-Q", package], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode == 0


def herdr_app_installed(home):
    # The herdr.dev installer drops a launcher entry; treat any Herdr .desktop
    # file in the per-user application dirs as proof the app is present.
    data_home = Path(os.environ.get("XDG_DATA_HOME", str(home / ".local/share")))
    data_dirs = os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":")
    for base in [data_home, *(Path(d) for d in data_dirs if d)]:
        apps = base / "applications"
        if apps.is_dir() and any(apps.glob("*[Hh]erdr*.desktop")):
            return True
    return False


def default_commands(gaming=False):
    # Omarchy's shell exports BROWSER; xdg-settings refuses changes with it set.
    env = {key: value for key, value in os.environ.items() if key != "BROWSER"}
    # hyprland-mimeapps.list routes links through omarchy-browser.desktop, which
    # would hide the browser stored in mimeapps.list and fail verification. Query
    # and set without the desktop name, as omarchy-default-browser does.
    env["XDG_CURRENT_DESKTOP"] = ""
    commands = []
    browser = subprocess.run(["xdg-settings", "get", "default-web-browser"],
                             env=env, text=True, capture_output=True)
    if browser.returncode or browser.stdout.strip() != "zen.desktop":
        commands.append(["xdg-settings", "set", "default-web-browser", "zen.desktop"])
    for mime, desktop in {**MIME_DEFAULTS, **(GAMING_MIME_DEFAULTS if gaming else {})}.items():
        current = subprocess.run(["xdg-mime", "query", "default", mime],
                                 env=env, text=True, capture_output=True)
        if current.returncode or current.stdout.strip() != desktop:
            commands.append(["xdg-mime", "default", desktop, mime])
    return commands, env


def run(*args, **kwargs):
    print("  + " + shlex.join(map(str, args)), flush=True)
    return subprocess.run(list(map(str, args)), check=True, **kwargs)


def exists(path):
    return path.exists() or path.is_symlink()


def ignore_patterns(repo):
    # A repository-root .stow-local-ignore is not inherited by its packages.
    # Pass these patterns explicitly to Stow and use the same ones for planning.
    return layout_migrations.stow_ignore_rules(repo)


def stow_target(package):
    """The home-relative folder a package links into ("" for $HOME)."""
    folder, _, name = package.rpartition("/")
    return STOW_TARGETS.get(folder, "").format(name=name)


def stow_commands(repo, home, packages=PACKAGES, *options):
    """One Stow command per folder and target that hold the given packages."""
    groups = {}
    for package in packages:
        folder, _, name = package.rpartition("/")
        groups.setdefault((folder, stow_target(package)), []).append(name)
    names = [name for group in groups.values() for name in group]
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        raise RuntimeError("Stow package names must be unique across folders: " + " ".join(duplicates))
    return [["stow", "--no-folding", "--restow", f"--dir={repo / folder}", f"--target={home / target}",
             *options, *group] for (folder, target), group in groups.items()]


def stow_target_dirs(home, packages=PACKAGES):
    """Target folders below $HOME that must exist before Stow runs."""
    return sorted({home / stow_target(package) for package in packages if stow_target(package)})


def managed_files(repo, packages=PACKAGES):
    """Yield (package root, source, home-relative target) for every linked file."""
    rules = [re.compile(pattern) for pattern in ignore_patterns(repo)]
    for package in packages:
        root = repo / package
        if not root.is_dir():
            raise RuntimeError(f"Missing Stow package: {root}")
        for source in sorted(root.rglob("*")):
            relative = source.relative_to(root)
            if any(rule.search(relative.as_posix()) for rule in rules):
                continue
            if source.is_file() or source.is_symlink():
                yield root, source, Path(stow_target(package)) / relative


def conflicts_for(repo, home, packages=PACKAGES):
    conflicts = set()
    for root, source, relative in managed_files(repo, packages):
        prefix = len(Path(stow_target(root.relative_to(repo).as_posix())).parts)
        target = home
        for index, part in enumerate(relative.parts):
            target = target / part
            if index < prefix:
                # The target folder itself must be a real directory.
                if target.is_symlink() or (exists(target) and not target.is_dir()):
                    conflicts.add(target)
                    break
                continue
            corresponding = root.joinpath(*relative.parts[prefix:index + 1])
            if target.is_symlink():
                if target.resolve() != corresponding.resolve():
                    conflicts.add(target)
                break
            if exists(target) and (not target.is_dir() or target == home / relative):
                conflicts.add(target)
                break
    return sorted(p for p in conflicts if not any(parent in conflicts for parent in p.parents))


def bash_content(home, omarchy):
    bashrc = home / ".bashrc"
    if bashrc.is_symlink():
        raise RuntimeError("~/.bashrc is a symlink. Add the documented Bash source line to its owner, then rerun with --skip-bash.")
    old = bashrc.read_text() if bashrc.exists() else (omarchy / "default/bashrc").read_text()
    if SOURCE_LINE in old.splitlines():
        return None
    if "default/bash/rc" not in old:
        raise RuntimeError("~/.bashrc does not source Omarchy defaults. Review it before adding the documented overlay, or use --skip-bash.")
    return old.rstrip("\n") + "\n\n# Pabu's shared shell customizations (after Omarchy defaults).\n" + SOURCE_LINE + "\n"


def confirm(question):
    if not sys.stdin.isatty():
        raise RuntimeError("Run interactively, or use --yes (and --backup-conflicts for replacements).")
    return input(question + " [y/N] ").strip().lower() in ("y", "yes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Show changes without writing or installing")
    parser.add_argument("--yes", action="store_true", help="Accept package installation, retired-package removal, and Bash overlay setup")
    parser.add_argument("--include-trials", action="store_true", help="Also install optional trial packages configured for Omarchy")
    parser.add_argument("--backup-conflicts", action="store_true", help="Back up conflicting Stow targets before replacing them")
    parser.add_argument("--gaming", action="store_true",
                        help="Also install the gaming setup: Steam, Input Remapper, WowUp-CF")
    parser.add_argument("--skip-bash", action="store_true", help="Link the overlay without editing ~/.bashrc")
    parser.add_argument("--obsidian-llm-wiki", action="store_true", help="Initialize the optional Obsidian agent wiki")
    parser.add_argument("--obsidian-vault", help="Absolute vault path for the optional wiki (no default)")
    parser.add_argument("--skip-skills", action="store_true", help="Skip the shared agent skills phase")
    parser.add_argument("--skills-repo-dir", help="Select the shared skills checkout")
    parser.add_argument("--no-repo-update", action="store_true", help="Use the current skills checkout without fetching")
    args = parser.parse_args()
    if args.obsidian_llm_wiki and not args.obsidian_vault:
        parser.error("--obsidian-llm-wiki requires --obsidian-vault PATH; there is no default vault")
    if args.obsidian_llm_wiki and not Path(args.obsidian_vault).is_absolute():
        parser.error("--obsidian-vault must be an absolute path")
    home = Path.home()
    omarchy = Path(os.environ.get("OMARCHY_PATH", "/usr/share/omarchy"))
    if sys.platform != "linux" or not (omarchy / "default/bash/rc").is_file():
        raise RuntimeError("This bootstrap requires an existing Omarchy installation.")
    if os.geteuid() == 0:
        raise RuntimeError("Run as your desktop user, not root; package installation requests sudo itself.")
    if os.environ.get("XDG_CONFIG_HOME", str(home / ".config")) != str(home / ".config"):
        raise RuntimeError("These Stow packages require XDG_CONFIG_HOME=~/.config.")
    if (home / ".config").is_symlink() or (exists(home / ".config") and not (home / ".config").is_dir()):
        raise RuntimeError("~/.config must be a real directory; refusing to replace or traverse a redirected config root.")
    for command in ("pacman", "omarchy", "bash", "xdg-settings", "xdg-mime"):
        if not shutil.which(command):
            raise RuntimeError(f"Required command is missing: {command}")

    from omarchy_desktop import Desktop
    desktop = Desktop(REPO, home)
    desktop.preflight(live=not args.dry_run)
    print("Layout migrations:")
    migration_plans = layout_migrations.preview(REPO, home)
    relinked = set().union(*(plan.relinked_paths() for plan in migration_plans))
    conflicts = [path for path in conflicts_for(REPO, home) if path not in relinked]
    bash_text = None if args.skip_bash else bash_content(home, omarchy)
    dependencies = list(DEPENDENCIES)
    aur_packages = list(AUR_PACKAGES)
    if args.gaming:
        aur_packages.extend(GAMING_AUR_PACKAGES)
    if args.include_trials:
        dependencies.extend(TRIAL_DEPENDENCIES)
        aur_packages.extend(TRIAL_AUR_PACKAGES)
    if any(plan['build'] for plan in desktop.plugin_plans) and not shutil.which("cargo"):
        dependencies.append("rust")
    if any(plugin['id'] == "ozdil.security-sentinel" for plugin in desktop.plugins):
        dependencies += ["libnotify", "networkmanager", "zenity", "pacman-contrib"]
    if any(plugin['id'] == "ipkalid.settings" for plugin in desktop.plugins):
        dependencies += ["gcc", "make", "qt6-base", "qt6-declarative", "qt6-wayland",
                         "qt6-imageformats", "squashfs-tools"]
    # Omarchy manages development runtimes with mise; keep an available Node.
    if not shutil.which("node"):
        dependencies += ["nodejs", "npm"]
    missing = [pkg for pkg in dependencies if not installed(pkg)]
    missing_aur = [pkg for pkg in aur_packages if not installed(pkg)]
    retired = [pkg for pkg in RETIRED_PACKAGES if installed(pkg)]
    removals = [["sudo", "pacman", "-R", "--noconfirm", *retired]] if retired else []
    applications = []
    if missing_aur:
        if not shutil.which("yay"):
            raise RuntimeError("Omarchy's yay helper is required to install AUR applications.")
        applications.append(["omarchy", "pkg", "aur", "add", *missing_aur])
    if args.gaming and not installed("steam"):
        applications.append(["omarchy", "install", "gaming", "steam"])
    remapper_service_change = args.gaming and any(
        subprocess.run(["systemctl", check, "--quiet", "input-remapper.service"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0
        for check in ("is-enabled", "is-active")
    )
    if remapper_service_change:
        applications.append(["sudo", "systemctl", "enable", "--now", "input-remapper.service"])
    # Select Handy only when no dictation backend is configured; never override a choice.
    current_dictation = subprocess.run(["omarchy-default-dictation"], text=True,
                                       capture_output=True).stdout.strip()
    dictation_change = current_dictation == ""
    if current_dictation not in ("", "handy"):
        print(f"Dictation backend '{current_dictation}' kept; run 'omarchy-dictation-use handy' to switch to Handy.")
    herdr_app_change = not herdr_app_installed(home)
    defaults, desktop_env = default_commands(args.gaming)
    mime_preferences = sorted((home / ".config").glob("*mimeapps.list"))
    if defaults:
        for path in mime_preferences:
            if path.is_symlink():
                raise RuntimeError(f"Refusing to overwrite a symlinked MIME preferences file: {path}")
    print(f"Repository: {REPO}\nTarget: {home}")
    print("Stow packages: " + " ".join(PACKAGES))
    print("Missing system packages: " + (" ".join(missing) or "none"))
    print("Missing AUR packages: " + (" ".join(missing_aur) or "none"))
    print("Retired packages to remove: " + (" ".join(retired) or "none"))
    print("Herdr app: " + ("install from " + HERDR_APP_INSTALL_URL if herdr_app_change
                           else "already installed (self-updating)"))
    print("Trial packages: " + ((" ".join(TRIAL_DEPENDENCIES + TRIAL_AUR_PACKAGES) or "none configured for Omarchy")
                                if args.include_trials else "skipped; use --include-trials"))
    print("Bash: " + ("append overlay source (with backup)" if bash_text is not None else "no edit"))
    print("Hyprland desktop overlay managed through hooks")
    print("Defaults: Zen browser, Keeper URI handler"
          + (", Steam URI handlers" if args.gaming else ""))
    print("Gaming setup: " + ("Steam, Input Remapper, WowUp-CF" if args.gaming else "skipped (use --gaming)"))
    if dictation_change:
        print("Planned: omarchy-dictation-use handy")
    for command in removals + applications + defaults:
        print("Planned: " + shlex.join(command))
    for path in conflicts:
        print(f"Conflict (backup required): {path}")
    skills_command = ["bash", str(REPO / "scripts/shared/setup-skills.sh")]
    if args.skills_repo_dir:
        skills_command += ["--repo-dir", args.skills_repo_dir]
    if args.no_repo_update:
        skills_command += ["--no-repo-update"]
    if args.yes:
        skills_command += ["--yes"]
    wiki_command = ["bash", str(REPO / "scripts/shared/setup-obsidian-llm-wiki.sh"), "--vault", args.obsidian_vault or ""]
    if args.yes:
        wiki_command += ["--yes"]
    # Removes stale links of retired tools; pacman packages are removed above.
    sunset_command = ["bash", str(REPO / "scripts/shared/sunset.sh"), *(["--yes"] if args.yes else [])]
    claude_command = ["bash", str(REPO / "scripts/shared/claude-settings.sh"), "apply"]
    codex_command = ["bash", str(REPO / "scripts/shared/codex-settings.sh"), "apply"]
    if args.dry_run:
        # The Codex helper needs the stowed script, so it cannot preview here.
        print("Would run: " + shlex.join(claude_command))
        print("Would run: " + shlex.join(codex_command))
        run(*sunset_command, "--dry-run")
        if not args.skip_skills:
            run(*skills_command, "--dry-run")
        if args.obsidian_llm_wiki:
            run(*wiki_command, "--dry-run")
        if missing:
            print("Would run: " + shlex.join(["omarchy", "pkg", "add", *missing]))
        if herdr_app_change:
            print("Would run: curl -fsSL " + HERDR_APP_INSTALL_URL + " | sh")
        print("Dry run complete; no files, packages, or Git state changed.")
        return
    if conflicts and not args.backup_conflicts:
        if args.yes or not confirm("Back up the listed conflicts and replace them with managed links?"):
            raise RuntimeError("Conflicts require --backup-conflicts; nothing changed.")
    if not args.yes and not confirm("Apply this Omarchy setup?"):
        raise RuntimeError("Setup declined; nothing changed.")
    # Move links into the current layout before anything else, so a failed
    # migration stops the run before packages or links change.
    layout_migrations.migrate(REPO, home, yes=args.yes)
    if missing:
        run("omarchy", "pkg", "add", *missing)
    for command in applications:
        run(*command)
    for command in removals:
        run(*command)
    run(*sunset_command)
    run("bash", "-n", REPO / "linux/omarchy/omarchy-bash/.config/pabu-dotfiles/bash.sh")
    run("bash", "-n", REPO / "linux/omarchy/omarchy-handy/.local/bin/omarchy-dictation-handy")

    backup = None

    def backup_path(path, move=False):
        nonlocal backup
        if backup is None:
            base = Path(os.environ.get("XDG_STATE_HOME", str(home / ".local/state"))) / "pabu-dotfiles/backups"
            base.mkdir(parents=True, exist_ok=True)
            backup = Path(tempfile.mkdtemp(prefix="omarchy-", dir=base))
            print(f"Backups: {backup}", flush=True)
        destination = backup / path.relative_to(home)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if move:
            shutil.move(str(path), str(destination))
        else:
            shutil.copy2(path, destination, follow_symlinks=False)
        return destination

    # Herdr is a self-updating GUI app installed from its official script; it
    # adds itself to the app launcher. The installer is idempotent.
    if herdr_app_change:
        run("sh", "-c", f"curl -fsSL {shlex.quote(HERDR_APP_INSTALL_URL)} | sh")
        if not herdr_app_installed(home):
            raise RuntimeError("Herdr app installation did not add a launcher entry.")
    if defaults:
        for path in mime_preferences:
            backup_path(path)
        for command in defaults:
            run(*command, env=desktop_env)
        remaining, _ = default_commands(args.gaming)
        if remaining:
            raise RuntimeError("Desktop default verification failed; see the printed preference backups.")

    moved = []
    stows = stow_commands(REPO, home, PACKAGES, *(f"--ignore={pattern}" for pattern in ignore_patterns(REPO)))
    try:
        for path in conflicts:
            moved.append((path, backup_path(path, move=True)))
        for directory in stow_target_dirs(home):
            directory.mkdir(parents=True, exist_ok=True)
        for stow in stows:
            run(*stow, "--simulate", "--verbose=1")
    except BaseException:
        for original, saved in reversed(moved):
            shutil.move(str(saved), str(original))
        raise
    # A real Stow failure may leave some links: retain backups for manual recovery.
    for stow in stows:
        run(*stow)
    if bash_text is not None:
        bashrc = home / ".bashrc"
        if bashrc.exists():
            backup_path(bashrc)
        with tempfile.NamedTemporaryFile(mode="w", dir=home, prefix=".bashrc-dotfiles-", delete=False) as output:
            temporary = Path(output.name)
            output.write(bash_text)
        try:
            run("bash", "-n", temporary)
            temporary.chmod(bashrc.stat().st_mode & 0o777 if bashrc.exists() else 0o644)
            temporary.replace(bashrc)
        finally:
            temporary.unlink(missing_ok=True)
    desktop.apply(backup_path)
    if dictation_change:
        run("omarchy-dictation-use", "handy")
    for stow in stows:
        run(*stow, "--simulate")
    run(*claude_command)
    run(*codex_command)
    if not args.skip_skills:
        run(*skills_command)
    if args.obsidian_llm_wiki:
        run(*wiki_command)
    print("Complete. Open a new Bash shell; use y for Yazi. Launch Herdr from your app launcher.")
    print("Neovim installs its plugins on first launch.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
