"""Run with: python3 -B -m unittest discover -s tests/linux/omarchy -t ."""

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tests import REPO, import_path

import_path("setup/linux/omarchy")


SPEC = importlib.util.spec_from_file_location("bootstrap", REPO / "setup/linux/omarchy/omarchy_bootstrap.py")
bootstrap = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bootstrap)


@unittest.skipUnless(shutil.which("stow"), "GNU Stow is required for integration tests")
class BootstrapTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="dotfiles-test-")
        self.addCleanup(self.temp.cleanup)
        # Resolve the temporary folder: on macOS it is under /var, a link to
        # /private/var, and relative links must be computed from the real path.
        self.base = Path(self.temp.name).resolve()
        self.home = self.base / "home with spaces"
        self.home.mkdir()
        self.bin = self.base / "bin"
        self.bin.mkdir()
        self.omarchy = self.base / "omarchy"
        (self.omarchy / "default/bash").mkdir(parents=True)
        (self.omarchy / "default/bash/rc").write_text("")
        self.original = '# Local customization\nsource "$OMARCHY_PATH/default/bash/rc"\nalias mine=true\n'
        (self.omarchy / "default/bashrc").write_text(self.original)
        (self.home / ".bashrc").write_text(self.original)
        (self.home / ".config/ghostty").mkdir(parents=True)
        # Herdr app is detected via a launcher entry; pre-create one so tests
        # don't attempt the network installer.
        apps = self.home / ".local/share/applications"
        apps.mkdir(parents=True)
        (apps / "herdr.desktop").write_text("[Desktop Entry]\nName=Herdr\n")
        self.command("xdg-settings", 'if [[ "$1" == get ]]; then echo zen.desktop; else exit 98; fi')
        self.command("xdg-mime", 'case "$3" in\n'
                     'x-scheme-handler/keeper) echo keeperpasswordmanager.desktop ;;\n'
                     'x-scheme-handler/steam*) echo steam.desktop ;;\n'
                     '*) echo zen.desktop ;;\nesac')
        # Package managers are stubbed; all file linking uses the real GNU Stow.
        self.command("pacman", '[[ "$2" != cliamp && "$2" != herdr && "$2" != input-remapper-git ]]')
        self.command("sudo", "echo unexpected-sudo >&2; exit 99")
        self.command("systemctl", "exit 0")
        self.command("codex", 'if [[ "$1 $2" == "features list" ]]; then '
                     'echo "tui_extensions_statusline experimental true"; fi')
        self.command("omarchy", "echo unexpected-package-install >&2; exit 99")
        self.command("herdr", "exit 0")
        self.command("omarchy-default-dictation", "echo handy")
        self.command("hyprctl", "exit 0")
        self.command("git", 'case "$2" in *ipkalid.settings) echo https://github.com/ipkalid/omarchy-settings.git ;; *ozdil.security-sentinel) echo https://github.com/ozdil/omarchy-security-sentinel.git ;; *air.workspaces) echo https://github.com/airenare/omarchy-workspaces-by-monitor.git ;; *n0d3x.input-language) echo https://github.com/n0d3xt-max/n0d3x.input-language.git ;; *) echo https://github.com/rosakodu/omarchy-dock.git ;; esac')
        (self.omarchy / "config/hypr").mkdir(parents=True)
        for name in ("bindings.lua", "monitors.lua", "input.lua"):
            (self.omarchy / "config/hypr" / name).write_text("-- defaults\n")
        plugin = self.home / ".config/omarchy/plugins/rosakodu.dock"
        plugin.mkdir(parents=True)
        (plugin / "manifest.json").write_text('{"id":"rosakodu.dock"}')
        plugin = self.home / '.config/omarchy/plugins/n0d3x.input-language'
        plugin.mkdir()
        (plugin / 'manifest.json').write_text('{"id":"n0d3x.input-language"}')
        plugin = self.home / '.config/omarchy/plugins/ipkalid.settings'
        plugin.mkdir(parents=True)
        (plugin / 'manifest.json').write_text('{"id":"ipkalid.settings","kinds":["service"]}')
        plugin = self.home / '.config/omarchy/plugins/air.workspaces'
        plugin.mkdir()
        (plugin / 'manifest.json').write_text('{"id":"air.workspaces"}')
        plugin = self.home / '.config/omarchy/plugins/ozdil.security-sentinel'
        plugin.mkdir()
        (plugin / 'manifest.json').write_text('{"id":"ozdil.security-sentinel"}')
        (plugin / 'sentinel-engine').write_text('built engine')
        (plugin / 'sentinel-engine').chmod(0o755)
        (self.home / ".config/omarchy/shell.json").write_text(json.dumps({
            "version": 1, "bar": {"layout": {"left": [{"id": "air.workspaces"}], "right": [{"id": "ozdil.security-sentinel"}, {"id": "n0d3x.input-language"}], "center": [
                {"id": "rosakodu.dock"}, {"id": "omarchy.system-update"}]}}}))
        self.env = {**os.environ, "HOME": str(self.home), "OMARCHY_PATH": str(self.omarchy),
                    "PATH": f"{self.bin}:{os.environ['PATH']}",
                    "XDG_CONFIG_HOME": str(self.home / ".config"),
                    "XDG_STATE_HOME": str(self.home / ".local/state"),
                    # Keep the host's launcher entries and agent configs out.
                    "XDG_DATA_HOME": str(self.home / ".local/share"),
                    "XDG_DATA_DIRS": str(self.base / "share"),
                    "CLAUDE_CONFIG_DIR": str(self.home / ".claude"),
                    "CODEX_HOME": str(self.home / ".codex"),
                    "PYTHONDONTWRITEBYTECODE": "1"}
        # Report Linux to shell helpers that branch on uname -s, so a run on a
        # macOS host takes the Omarchy path and never reaches Homebrew.
        self.command("uname", 'if [ "$*" = "-s" ]; then echo Linux; exit 0; fi\nexec /usr/bin/uname "$@"')

        # Exercise the shared helper without network or the developer's skills checkout.
        checkout = self.home / "src/skills"
        (checkout / ".git").mkdir(parents=True, exist_ok=True)
        (checkout / "install.sh").write_text("#!/bin/bash\n# --dry-run supported\necho fixture-skills-installer\n")

    def command(self, name, body):
        if name == "omarchy":
            body = 'case "$*" in "plugin validate "*) exit 0 ;; "plugin list --json") echo \'[{"id":"rosakodu.dock","enabled":true},{"id":"n0d3x.input-language","enabled":true},{"id":"air.workspaces","enabled":true},{"id":"ozdil.security-sentinel","enabled":true},{"id":"ipkalid.settings","enabled":true},{"id":"pabu.hold-to-quit","enabled":true}]\'; exit 0 ;; esac\n' + body
        path = self.bin / name
        path.write_text("#!/bin/bash\n" + body + "\n")
        path.chmod(0o755)

    def invoke(self, *args):
        args = ("--skills-repo-dir", str(self.home / "src/skills"), "--no-repo-update", *args)

        command = ["bash", str(bootstrap.REPO / "setup/bootstrap-omarchy.sh")]
        if sys.platform != "linux":
            # Fixtures emulate Omarchy; permit package-manager tests on macOS too.
            command = [sys.executable, "-c",
                       "import runpy, sys; sys.platform = 'linux'; "
                       "directory = sys.argv.pop(1); sys.path.insert(0, directory); "
                       "runpy.run_path(directory + '/omarchy_bootstrap.py', run_name='__main__')",
                       str(bootstrap.REPO / "setup/linux/omarchy")]
        return subprocess.run([*command, *args],
                              env=self.env, text=True, capture_output=True)

    def snapshot(self):
        return {str(p.relative_to(self.home)): (os.readlink(p) if p.is_symlink() else
                p.read_bytes() if p.is_file() else None) for p in self.home.rglob("*")}

    def test_optional_wiki_preview_is_read_only(self):
        vault = self.home / "vault"
        before = self.snapshot()
        result = self.invoke("--dry-run", "--obsidian-llm-wiki", "--obsidian-vault", str(vault))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Obsidian LLM wiki vault:", result.stdout)
        self.assertFalse(vault.exists())
        self.assertEqual(before, self.snapshot())

    def test_optional_wiki_apply_uses_selected_vault(self):
        vault = self.home / "custom vault"
        result = self.invoke("--yes", "--obsidian-llm-wiki", "--obsidian-vault", str(vault))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        config = json.loads((vault / ".obsidian/app.json").read_text())
        self.assertEqual(config["newFileFolderPath"], "01-inbox")
        self.assertIn("fixture-skills-installer", result.stdout)

    def test_sunset_removes_stale_links_once(self):
        stale = self.home / ".config/herdr/config.toml"
        stale.parent.mkdir(parents=True)
        stale.symlink_to(os.path.relpath(bootstrap.REPO / "herdr/.config/herdr/config.toml", stale.parent))
        foreign = self.home / ".config/ghostty/config.ghostty"
        foreign.symlink_to(self.base / "dotfiles/sunset/ghostty/.config/ghostty/config.ghostty")
        before = self.snapshot()
        result = self.invoke("--dry-run")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f"Remove stale symlink: {stale}", result.stdout)
        self.assertIn(f"DRY-RUN: rm {stale}", result.stdout)
        self.assertEqual(before, self.snapshot())
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("sunset.sh --yes", result.stdout)
        self.assertFalse(os.path.lexists(stale))
        self.assertTrue(foreign.is_symlink())
        before = self.snapshot()
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("Remove stale symlink", result.stdout)
        self.assertEqual(before, self.snapshot())

    def test_dry_run_is_read_only_with_conflicts(self):
        config = self.home / ".config/starship.toml"
        config.parent.mkdir(exist_ok=True)
        config.write_text("old config")
        before = self.snapshot()
        result = self.invoke("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Conflict (backup required)", result.stdout)
        self.assertEqual(before, self.snapshot())

    def test_conflict_requires_explicit_backup_before_any_change(self):
        config = self.home / ".config/starship.toml"
        config.parent.mkdir(exist_ok=True)
        config.write_text("old config")
        before = self.snapshot()
        result = self.invoke("--yes")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(before, self.snapshot())

    def test_install_backups_idempotence_and_desktop_preservation(self):
        config = self.home / ".config/starship.toml"
        config.parent.mkdir(exist_ok=True)
        config.write_text("old config")
        ghostty = self.home / ".config/ghostty/config"
        ghostty.parent.mkdir(exist_ok=True)
        ghostty.write_text("keybind = super+c=copy_to_clipboard\n")
        hypr = self.home / ".config/hypr/bindings.lua"
        hypr.parent.mkdir()
        hypr.write_text("-- personal bindings\n")
        result = self.invoke("--yes", "--backup-conflicts")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        theme = self.home / ".config/omarchy/themes/mmocoder-epic"
        self.assertIn('accent = "#cf63ff"', (theme / "colors.toml").read_text())
        for name in ("1-mulgore-day.png", "2-mulgore-night.png"):
            installed = theme / "backgrounds" / name
            self.assertFalse(installed.is_symlink())
            self.assertEqual(installed.read_bytes(), (REPO / "wallpapers/wow" / name).read_bytes())
        self.assertTrue(hypr.read_text().startswith("-- personal bindings\n"))
        self.assertEqual(hypr.read_text().count("-- BEGIN pabu-dotfiles omarchy"), 1)
        self.assertEqual(config.resolve(), bootstrap.REPO / "shared/starship/.config/starship.toml")
        self.assertTrue((self.home / ".bashrc").read_text().startswith(self.original))
        self.assertEqual((self.home / ".bashrc").read_text().count(bootstrap.SOURCE_LINE), 1)
        backups = list((self.home / ".local/state/pabu-dotfiles/backups").iterdir())
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / ".config/starship.toml").read_text(), "old config")
        self.assertEqual((backups[0] / ".bashrc").read_text(), self.original)
        self.assertEqual(bootstrap.conflicts_for(bootstrap.REPO, self.home), [])
        for _, source, relative in bootstrap.managed_files(bootstrap.REPO):
            self.assertEqual((self.home / relative).resolve(), source.resolve())
        before = self.snapshot()
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(before, self.snapshot())

    def test_simulation_failure_restores_moved_conflicts(self):
        self.command("stow", "exit 1")
        config = self.home / ".config/starship.toml"
        config.parent.mkdir(exist_ok=True)
        config.write_text("recover me")
        result = self.invoke("--yes", "--backup-conflicts")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(config.read_text(), "recover me")
        self.assertFalse(config.is_symlink())
        self.assertEqual((self.home / ".bashrc").read_text(), self.original)

    def test_existing_nested_readme_is_ignored_by_planner_and_stow(self):
        readme = self.home / ".config/nvim/README.md"
        readme.parent.mkdir(parents=True)
        readme.write_text("Existing Omarchy documentation\n")
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(readme.read_text(), "Existing Omarchy documentation\n")
        self.assertFalse(readme.is_symlink())
        self.assertEqual(bootstrap.conflicts_for(bootstrap.REPO, self.home), [])

    def test_external_directory_symlink_is_backed_up_without_touching_owner(self):
        external = self.base / "external"
        external.mkdir()
        (external / "config.toml").write_text("external config")
        (self.home / ".config").mkdir(exist_ok=True)
        (self.home / ".config/nvim").symlink_to(external, target_is_directory=True)
        result = self.invoke("--yes", "--backup-conflicts")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((external / "config.toml").read_text(), "external config")
        self.assertFalse((self.home / ".config/nvim").is_symlink())

    def test_symlinked_bashrc_requires_skip_bash(self):
        bashrc = self.home / ".bashrc"
        bashrc.unlink()
        owner = self.base / "owned-bashrc"
        owner.write_text(self.original)
        bashrc.symlink_to(owner)
        self.assertNotEqual(self.invoke("--yes").returncode, 0)
        result = self.invoke("--yes", "--skip-bash")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(bashrc.is_symlink())
        self.assertEqual(owner.read_text(), self.original)

    def test_missing_bashrc_uses_omarchy_template(self):
        (self.home / ".bashrc").unlink()
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.home / ".bashrc").read_text().startswith(self.original))

    def test_non_omarchy_and_redirected_config_fail_before_changes(self):
        for change in ("bashrc", "config"):
            with self.subTest(change=change):
                if change == "bashrc":
                    (self.home / ".bashrc").write_text("# custom shell\n")
                else:
                    (self.home / ".bashrc").write_text(self.original)
                    self.env["XDG_CONFIG_HOME"] = str(self.base / "elsewhere")
                before = self.snapshot()
                self.assertNotEqual(self.invoke("--yes").returncode, 0)
                self.assertEqual(before, self.snapshot())

    def test_missing_applications_use_omarchy_installers_once(self):
        self.env["TEST_STATE"] = str(self.base / "package-state")
        Path(self.env["TEST_STATE"]).mkdir()
        self.command("yay", "exit 99")
        self.command("pacman", 'case "$2" in\n'
                     'cliamp|herdr|input-remapper-git) exit 1 ;;\n'
                     'keeper-password-manager|zen-browser-bin|wowup-cf-bin|steam) [[ -f "$TEST_STATE/$2" ]] ;;\n'
                     '*) exit 0 ;;\nesac')
        self.command("omarchy", 'echo "$*" >> "$TEST_STATE/commands"\n'
                     'case "$*" in\n'
                     '"pkg aur add keeper-password-manager zen-browser-bin wowup-cf-bin") touch "$TEST_STATE/keeper-password-manager" "$TEST_STATE/zen-browser-bin" "$TEST_STATE/wowup-cf-bin" ;;\n'
                     '"install gaming steam") touch "$TEST_STATE/steam" ;;\n'
                     '*) exit 99 ;;\nesac')
        before = self.snapshot()
        result = self.invoke("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        for gaming in ("steam", "input-remapper", "wowup-cf"):
            self.assertNotIn(gaming, result.stdout.replace("Gaming setup: skipped (use --gaming)", ""))
        self.assertIn("Gaming setup: skipped (use --gaming)", result.stdout)
        result = self.invoke("--gaming", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("install gaming steam", result.stdout)
        self.assertIn("already installed (self-updating)", result.stdout)
        self.assertIn("pkg aur add keeper-password-manager zen-browser-bin wowup-cf-bin", result.stdout)
        self.assertEqual(before, self.snapshot())
        self.assertFalse((Path(self.env["TEST_STATE"]) / "commands").exists())
        result = self.invoke("--gaming", "--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        commands = (Path(self.env["TEST_STATE"]) / "commands").read_text()
        self.assertEqual(len(commands.splitlines()), 2)
        result = self.invoke("--gaming", "--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((Path(self.env["TEST_STATE"]) / "commands").read_text(), commands)

    def test_handy_dictation_is_selected_only_when_unconfigured(self):
        state = self.base / "dictation"
        self.env["DICTATION_STATE"] = str(state)
        self.command("omarchy-default-dictation", '[[ -f "$DICTATION_STATE" ]] && cat "$DICTATION_STATE"; exit 0')
        self.command("omarchy-dictation-use", 'echo "$1" > "$DICTATION_STATE"')
        result = self.invoke("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Planned: omarchy-dictation-use handy", result.stdout)
        self.assertFalse(state.exists())
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(state.read_text().strip(), "handy")
        self.assertTrue((self.home / ".local/bin/omarchy-dictation-handy").is_symlink())
        self.assertTrue((self.home / ".config/handy/shortcuts.lua").is_symlink())
        state.write_text("voxtype\n")
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Dictation backend 'voxtype' kept", result.stdout)
        self.assertEqual(state.read_text().strip(), "voxtype")

    def test_remapper_retirement_stops_service_before_removal_even_with_gaming(self):
        state = self.base / "remapper-installed"
        state.touch()
        log = self.base / "removal-log"
        self.env.update(TEST_REMAPPER=str(state), TEST_REMOVALS=str(log))
        self.command("pacman", 'case "$2" in cliamp|herdr) exit 1 ;; input-remapper-git) [[ -f "$TEST_REMAPPER" ]] ;; *) exit 0 ;; esac')
        self.command("sudo", 'echo "$*" >> "$TEST_REMOVALS"\n'
                     'if [[ "$*" == "pacman -R --noconfirm input-remapper-git" ]]; then rm "$TEST_REMAPPER"; fi')
        commands = ["systemctl disable --now input-remapper.service", "pacman -R --noconfirm input-remapper-git"]
        result = self.invoke("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        for command in commands:
            self.assertIn("sudo " + command, result.stdout)
        self.assertFalse(log.exists())
        for _ in range(2):
            result = self.invoke("--gaming", "--yes")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(log.read_text().splitlines(), commands)

    def test_retired_cliamp_removal_is_planned_and_only_runs_once(self):
        state = self.base / "cliamp-installed"
        state.touch()
        log = self.base / "removal-log"
        self.env.update(TEST_CLIAMP=str(state), TEST_REMOVALS=str(log))
        self.command("pacman", 'case "$2" in herdr|input-remapper-git) exit 1 ;; cliamp) [[ -f "$TEST_CLIAMP" ]] ;; *) exit 0 ;; esac')
        self.command("sudo", '[[ "$*" == "pacman -R --noconfirm cliamp" ]] || exit 99\n'
                     'echo "$*" >> "$TEST_REMOVALS"\nrm "$TEST_CLIAMP"')
        before = self.snapshot()
        result = self.invoke("--dry-run", "--include-trials")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("sudo pacman -R --noconfirm cliamp", result.stdout)
        self.assertIn("none configured for Omarchy", result.stdout)
        self.assertTrue(state.exists())
        self.assertFalse(log.exists())
        self.assertEqual(before, self.snapshot())
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(state.exists())
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(log.read_text(), "pacman -R --noconfirm cliamp\n")

    def test_herdr_app_installed_when_launcher_entry_absent_and_tui_retired(self):
        installer = self.base / "install.sh"
        installer.write_text("echo installer-ran\n")
        log = self.base / "removal-log"
        self.env.update(TEST_REMOVALS=str(log))
        # herdr (retired) and ghostty (kept) are installed; cliamp is not.
        self.command("pacman", 'case "$2" in herdr|ghostty) exit 0 ;; cliamp|input-remapper-git) exit 1 ;; *) exit 0 ;; esac')
        self.command("sudo", 'echo "$*" >> "$TEST_REMOVALS"')
        # Remove the pre-seeded launcher entry so the app looks absent, and make
        # the installer create one so verification passes.
        (self.home / ".local/share/applications/herdr.desktop").unlink()
        self.command("curl", 'cat "%s"' % installer)
        self.command("sh", 'if [ "$1" = -c ]; then eval "$2"; else '
                     'mkdir -p "$HOME/.local/share/applications"; '
                     'printf "[Desktop Entry]\\nName=Herdr\\n" > "$HOME/.local/share/applications/herdr.desktop"; fi')
        result = self.invoke("--dry-run")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Would run: curl -fsSL https://releases.herdr.dev/app/install.sh | sh", result.stdout)
        self.assertIn("sudo pacman -R --noconfirm herdr", result.stdout)
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.home / ".local/share/applications/herdr.desktop").exists())
        self.assertEqual(log.read_text(), "pacman -R --noconfirm herdr\n")
        # A second run sees the launcher entry and skips the installer.
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("already installed (self-updating)", result.stdout)

    def test_missing_ghostty_is_installed_and_never_removed(self):
        state = self.base / "ghostty-installed"
        log = self.base / "package-log"
        self.env.update(TEST_GHOSTTY=str(state), TEST_LOG=str(log))
        self.command("pacman", 'case "$2" in cliamp|herdr|input-remapper-git) exit 1 ;; ghostty) [[ -f "$TEST_GHOSTTY" ]] ;; *) exit 0 ;; esac')
        self.command("omarchy", '[[ "$*" == "pkg add ghostty" ]] || exit 99\n'
                     'echo "$*" >> "$TEST_LOG"\ntouch "$TEST_GHOSTTY"')
        before = self.snapshot()
        result = self.invoke("--dry-run")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Missing system packages: ghostty", result.stdout)
        self.assertIn("Would run: omarchy pkg add ghostty", result.stdout)
        self.assertIn("Retired packages to remove: none", result.stdout)
        self.assertEqual(before, self.snapshot())
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(state.exists())
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(log.read_text(), "pkg add ghostty\n")
        self.assertNotIn("unexpected-sudo", result.stderr)

    def test_conflicts_prevent_retired_package_removal(self):
        (self.home / ".config/starship.toml").write_text("keep me")
        self.command("pacman", "exit 0")
        result = self.invoke("--yes")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Conflicts require --backup-conflicts", result.stderr)
        self.assertNotIn("unexpected-sudo", result.stderr)

    def test_future_omarchy_trials_are_installed_only_with_flag(self):
        from contextlib import ExitStack, redirect_stdout
        import io

        for flags in ([], ["--include-trials"]):
            with self.subTest(flags=flags), ExitStack() as stack:
                stack.enter_context(patch.dict(os.environ, self.env))
                stack.enter_context(patch.object(sys, "argv", ["bootstrap", "--yes", "--skip-bash", *flags]))
                stack.enter_context(patch.object(sys, "platform", "linux"))
                stack.enter_context(patch.object(bootstrap, "TRIAL_DEPENDENCIES", ("trial-cli",)))
                stack.enter_context(patch.object(bootstrap, "TRIAL_AUR_PACKAGES", ("trial-app-bin",)))
                stack.enter_context(patch.object(bootstrap, "installed",
                                                side_effect=lambda pkg: pkg not in ("cliamp", "trial-cli", "trial-app-bin")))
                stack.enter_context(patch.object(bootstrap.shutil, "which", return_value="/test/bin"))
                desktop = stack.enter_context(patch("omarchy_desktop.Desktop")).return_value
                desktop.plugin_plans = []
                desktop.plugins = []
                stack.enter_context(patch.object(bootstrap, "default_commands", return_value=([], self.env)))
                commands = stack.enter_context(patch.object(bootstrap, "run"))
                stack.enter_context(redirect_stdout(io.StringIO()))
                bootstrap.main()
                package_calls = [call.args for call in commands.call_args_list
                                 if call.args[:2] == ("omarchy", "pkg")]
                self.assertEqual(package_calls, [("omarchy", "pkg", "add", "trial-cli"),
                                                 ("omarchy", "pkg", "aur", "add", "trial-app-bin")]
                                 if flags else [])

    @unittest.skipUnless(shutil.which("xdg-mime"), "xdg-mime is required for real MIME association tests")
    def test_defaults_preserve_unrelated_associations_and_are_backed_up(self):
        # Exercise real xdg-mime with an isolated home and desktop database.
        (self.bin / "xdg-mime").unlink()
        data = self.home / ".local/share"
        apps = data / "applications"
        # A desktop-specific list must not hide the browser being set.
        self.env["XDG_CURRENT_DESKTOP"] = "Hyprland"
        (self.home / ".config/hyprland-mimeapps.list").write_text(
            "[Default Applications]\nx-scheme-handler/http=omarchy-browser.desktop\n"
            "x-scheme-handler/https=omarchy-browser.desktop\n")
        (apps / "omarchy-browser.desktop").write_text(
            "[Desktop Entry]\nName=Browser\nType=Application\nExec=/usr/bin/true %u\n")
        self.env["BROWSER"] = "a-shell-browser-override"
        for desktop in set(bootstrap.MIME_DEFAULTS.values()):
            (apps / desktop).write_text(f"[Desktop Entry]\nName={desktop}\nType=Application\nExec=/usr/bin/true %u\n")
        preferences = self.home / ".config/mimeapps.list"
        preferences.write_text("[Default Applications]\ntext/html=old.desktop\nx-scheme-handler/mailto=mail.desktop\napplication/pdf=reader.desktop\n")
        original = preferences.read_text()
        # xdg-settings is stubbed to avoid dependence on the host desktop backend.
        self.command("xdg-settings", '[[ -z "${BROWSER:-}" ]] || exit 97\n'
                     'if [[ "$1" == get ]]; then xdg-mime query default text/html; '
                     'else xdg-mime default "$3" text/html; fi')
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for mime, desktop in bootstrap.MIME_DEFAULTS.items():
            current = subprocess.check_output(["xdg-mime", "query", "default", mime],
                                              env={**self.env, "XDG_CURRENT_DESKTOP": ""}, text=True)
            self.assertEqual(current.strip(), desktop)
        self.assertIn("x-scheme-handler/mailto=mail.desktop", preferences.read_text())
        self.assertIn("application/pdf=reader.desktop", preferences.read_text())
        saved = list((self.home / ".local/state/pabu-dotfiles/backups").glob("*/.config/mimeapps.list"))
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0].read_text(), original)
        before = self.snapshot()
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(before, self.snapshot())

    def test_bash_overlay_preserves_yazi_status_and_changes_directory(self):
        destination = self.base / "directory with spaces"
        destination.mkdir()
        self.env["YAZI_DESTINATION"] = str(destination)
        self.command("yazi", 'for argument in "$@"; do case "$argument" in '
                     '--cwd-file=*) printf "%s" "$YAZI_DESTINATION" > "${argument#--cwd-file=}" ;; '
                     'esac; done; exit 7')
        overlay = bootstrap.REPO / "linux/omarchy/omarchy-bash/.config/pabu-dotfiles/bash.sh"
        result = subprocess.run(["bash", "--noprofile", "--norc", "-ic",
                                 'source "$1"; y; result=$?; printf "%s\\n%s\\n" "$result" "$PWD"',
                                 "bash", str(overlay)], env=self.env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["7", str(destination)])

    def test_bash_overlay_is_inactive_for_noninteractive_shells(self):
        overlay = bootstrap.REPO / "linux/omarchy/omarchy-bash/.config/pabu-dotfiles/bash.sh"
        result = subprocess.run(["bash", "--noprofile", "--norc", "-c",
                                 'source "$1"; ! declare -F y; ! alias cls 2>/dev/null',
                                 "bash", str(overlay)], env=self.env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
