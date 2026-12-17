---
layout: default
title: Setup, Updates, and Stow
---

# Setup, updates, and Stow

The macOS bootstrap supports macOS 15.6 or newer on Apple Silicon and Intel. The same
entry point can prepare a new Mac or update an existing dotfiles checkout.
For Linux, use the separate [Omarchy bootstrap](omarchy.html).

## One-command setup

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/pabumake/dotfiles/main/setup/bootstrap.sh)"
```

The command downloads the current bootstrap from the public repository. The
script prints each phase and asks for confirmation before installing Homebrew,
cloning or fast-forwarding the repository, installing packages, or replacing a
conflicting configuration.

## Inspect before running

`setup/bootstrap.sh` is a short wrapper. In a checkout it runs
`setup/macos/bootstrap.sh`; without one it downloads that script from `main`
and runs it. To read the full bootstrap first, download it directly:

```bash
bootstrap_file="$(mktemp /tmp/pabu-dotfiles-bootstrap.XXXXXX)"
curl -fsSL https://raw.githubusercontent.com/pabumake/dotfiles/main/setup/macos/bootstrap.sh -o "$bootstrap_file"
less "$bootstrap_file"
/bin/bash "$bootstrap_file"
```

Remove the temporary file afterward when it is no longer needed.

## Command options

| Option | Behavior |
| --- | --- |
| `--dry-run` | Report every phase without changing files, packages, or Git state |
| `--yes` | Accept ordinary prompts after the plan is printed |
| `--upgrade` | Upgrade declared packages after installing missing ones |
| `--include-trials` | Also install optional packages from `macos/Brewfile.trials` for this run |
| `--no-repo-update` | Use the current checkout without fetching or pulling |
| `--backup-conflicts` | Permit conflict backups when using `--yes` |
| `--trust-third-party` | Approve the required item-level Homebrew trust entries |
| `--with-hushlogin` | Explicitly create `~/.hushlogin` |
| `--menu-bar-manager M` | Select and remember `hiddenbar`, `thaw`, or `none` |
| `--switch-bar-manager` | Reopen the interactive provider selector |
| `--repo-dir PATH` | Override `~/src/dotfiles` |
| `--skills-repo-dir PATH` | Select the skills checkout |
| `--skip-skills` | Skip skill installation (including Impeccable) and CLI configuration |
| `--obsidian-llm-wiki` | Set up the optional [Obsidian agent wiki](#obsidian-agent-wiki) and agent access to the Obsidian CLI |
| `--obsidian-vault PATH` | Vault for `--obsidian-llm-wiki`; there is no default, and interactive runs prompt for it |
| `--deduplicate-hermes-imports` | Back up verified identical Hermes imports so shared copies take precedence |
| `--help` | Print usage and safety rules |

Local examples:

```bash
cd ~/src/dotfiles
./setup/bootstrap.sh --dry-run
./setup/bootstrap.sh --no-repo-update
./setup/bootstrap.sh --include-trials --dry-run
./setup/bootstrap.sh --upgrade
./setup/bootstrap.sh --yes --trust-third-party --backup-conflicts
./setup/bootstrap.sh --switch-bar-manager
```

`--yes` does not silently replace existing configs. When conflicts exist it
also requires `--backup-conflicts`; otherwise the run stops safely.
Likewise, adding third-party Homebrew trust requires `--trust-third-party` when
`--yes` is used. Interactive runs show the missing entries and ask once before
changing Homebrew's trust configuration.

## What gets installed

The committed `macos/Brewfile` is the source of truth for Homebrew packages.
Additional installation paths have their own controls:

| Component | Source | When it runs |
| --- | --- | --- |
| Standard Homebrew packages | `macos/Brewfile` | Every bootstrap; upgrades require `--upgrade` |
| Trial Homebrew packages | `macos/Brewfile.trials` | Only with `--include-trials` |
| ZMK Studio | `scripts/macos/install-zmk-studio.sh` | Every bootstrap; existing apps are preserved unless `--upgrade` is supplied |
| Herdr app | Official Homebrew `herdr-app` cask in `macos/Brewfile` | Apple Silicon only; installed during the standard package phase; app self-updates |
| Menu-bar manager | Remembered Hidden Bar, Thaw, or None choice | Every bootstrap; change with `--menu-bar-manager` or `--switch-bar-manager` |
| JankyBorders login service | `scripts/macos/borders-service.sh` | Every bootstrap; a healthy service is kept |
| Trackpad gestures | `scripts/macos/trackpad-gestures.sh` | Every bootstrap; see [Trackpad gesture recovery](#trackpad-gesture-recovery) |
| Key repeat | `scripts/macos/key-repeat.sh` | Every bootstrap; see [Key repeat](#key-repeat) |
| Retired tools | `scripts/shared/sunset.sh` | Every bootstrap; asks before it uninstalls |
| Claude Code and Codex status lines | `scripts/shared/claude-settings.sh`, `scripts/shared/codex-settings.sh` | Every bootstrap; other settings in those files are kept |
| Code archive link | `~/src/archive/migrate-stale-projects.sh` | Every bootstrap; see [Code archive offload](migrate-stale-projects.html) |
| Shared agent skills | `scripts/shared/setup-skills.sh` | When a supported agent CLI is detected; bypass with `--skip-skills` |
| Impeccable design skill | `scripts/shared/setup-impeccable.sh` | After the shared skills; bypass with `--skip-skills` |
| Obsidian agent wiki | `scripts/shared/setup-obsidian-llm-wiki.sh` | Only with `--obsidian-llm-wiki` |

### Taps

```text
nikitabobko/tap
FelixKratz/formulae
mediosz/tap
chattymin/tap
```

### Formulae

```text
git rsync stow starship eza borders yazi mole ffmpeg-full sevenzip jq poppler zoxide resvg imagemagick-full neovim ripgrep fd fzf lazygit tree-sitter node
```

### Casks

```text
aerospace swipeaerospace poke-token-bar font-ibm-plex-mono font-jetbrains-mono-nerd-font font-symbols-only-nerd-font font-hack-nerd-font
```

On Apple Silicon, bootstrap also installs `herdr-app` and `vorssaint`. These
casks do not ship Intel builds, so Intel systems skip them. Herdr is installed
in `/Applications/Herdr.app`, and Homebrew adds the `herdr-app` command to its
bin directory. See the [official cask](https://formulae.brew.sh/cask/herdr-app).

Hidden Bar or Thaw is installed separately after the remembered provider choice
is resolved. Thaw requires macOS 26+ and is the default on those versions.
Earlier supported versions default to Hidden Bar. The selector or
`--menu-bar-manager` can choose any available provider or None. These are the
only managed menu-bar providers.

Normal runs use Homebrew Bundle's install-only mode. Existing packages are not
upgraded unless `--upgrade` is supplied, and `brew bundle cleanup` is never used.
After Vorssaint is installed on Apple Silicon, bootstrap offers to remove the
exact replaced-cask list: Caffeine, Flameshot, and CaskHub. Interactive runs ask
first; `--yes` accepts this ordinary prompt. Intel systems skip the cleanup
because Vorssaint is unavailable there. Menu-bar providers retain their separate
confirmed removal workflow.

Retired tools are removed by `scripts/shared/sunset.sh`, which both bootstraps
run (it also runs standalone). On macOS it uninstalls Cliamp's formula and
removes the `bjarneo/cliamp` tap when no other installed package uses it, and
uninstalls the retired Herdr TUI formula and the Ghostty cask, through
`scripts/macos/sunset-packages.sh`. On both platforms it removes the stale Stow
links of retired tools, such as `~/.config/herdr/config.toml`, but only links
that resolve into this checkout's `sunset/` folder or the tool's old package
folder. Each step is idempotent, prompts before uninstalling, and honors
`--dry-run` and `--yes`. See [Archived packages](https://github.com/pabumake/dotfiles/blob/main/archived/README.md). User data and unrelated
dependencies are retained. The retired packages' Stow folders live under
`sunset/` in the repository.

On Homebrew versions that enforce tap trust, bootstrap checks the current trust
configuration and asks before adding any missing entries. Trust is limited to
the four required definitions: `felixkratz/formulae/borders`,
`mediosz/tap/swipeaerospace`,
`nikitabobko/tap/aerospace`, and `chattymin/tap/poke-token-bar`. It never trusts
a complete third-party tap.

JankyBorders comes from a third-party tap. On Homebrew versions that enforce
tap trust, the bootstrap explicitly trusts only
`felixkratz/formulae/borders`; it does not trust every formula in the tap.
After Stow links its configuration, bootstrap enables the formula's per-user
Homebrew service. The service starts at login and uses launchd `KeepAlive` to
recover from an unexpected process exit.

SwipeAeroSpace comes from its project's `mediosz/tap` Homebrew tap. Bootstrap
installs the cask, configures its three-finger workspace gesture through the
separate `scripts/macos/trackpad-gestures.sh` helper, and starts it with AeroSpace.
On Homebrew versions that enforce tap trust, bootstrap trusts only
`mediosz/tap/swipeaerospace`, not every cask in the tap.

AeroSpace receives the same item-level treatment: bootstrap trusts only the
`nikitabobko/tap/aerospace` cask.

PokeTokenBar comes from the `chattymin/tap` Homebrew tap. Bootstrap trusts only
the `chattymin/tap/poke-token-bar` cask.

Vorssaint and Mole come from Homebrew's official catalogs, so they need no
third-party trust entry. The Vorssaint cask requires Apple Silicon and is
skipped on Intel systems.

`gh-manager` is configuration only. Stow links its package, but bootstrap does
not install its binary or the GitHub CLI.

### Optional trial installations

`macos/Brewfile.trials` holds macOS packages under evaluation. It currently contains
[Kagi's Orion browser](https://formulae.brew.sh/cask/orion), using the official
Homebrew `orion` cask. It is excluded from the standard `macos/Brewfile`.

```bash
./setup/bootstrap.sh --include-trials --dry-run
./setup/bootstrap.sh --include-trials
./setup/bootstrap.sh --include-trials --upgrade
```

The flag is opt-in for each run and is not remembered. With it, bootstrap lists
the trial packages and installs missing ones without upgrades. Combining it
with `--upgrade` also upgrades trials. Runs without the flag neither install,
upgrade, nor remove trials. Installing Orion does not change the default browser.

Add future trials to `macos/Brewfile.trials`. To adopt one, move its declaration into
`macos/Brewfile` and update bootstrap's package summary arrays. To reject Orion, remove
its trial declaration and explicitly uninstall it on each test Mac:

```bash
brew uninstall --cask orion
```

Removing a declaration alone does not uninstall a package. Trials from
third-party taps also need item-level entries in bootstrap's trust handling;
Orion uses the official catalog and needs none.

### ZMK Studio

Bootstrap installs [ZMK Studio](https://zmk.dev/docs/features/studio) 0.3.1
from the [official release](https://github.com/zmkfirmware/zmk-studio/releases/tag/v0.3.1).
The universal macOS app supports Apple Silicon and Intel. The installer verifies
the archive's pinned SHA-256 checksum and installs into `~/Applications` without
sudo. An existing app in `~/Applications` or `/Applications` is preserved by
default. With `--upgrade`, a matching pinned version is left alone; a different
version is backed up beside the installation and replaced with the pin.
A protected `/Applications` installation requires a writable destination through
the standalone helper's `--app-dir` option.

To install it separately from bootstrap:

```bash
./scripts/macos/install-zmk-studio.sh --dry-run
./scripts/macos/install-zmk-studio.sh
```

Use `--upgrade` to replace an existing version, or `--app-dir /absolute/path`
to select a destination. Open the app from that directory and grant Bluetooth
access when macOS requests it. The keyboard must already have firmware with
Studio support enabled.

To update the pinned release, change `VERSION` and `SHA256` in
`scripts/macos/install-zmk-studio.sh` after checking the official archive, then update
the version documented here.

### Vorssaint settings

Vorssaint 3.3.2 can export a portable settings plist from **Settings →
Advanced → Export Settings** and restore it through **Import Settings** on
another Mac. Its supported export excludes permissions, clipboard history,
device-specific state, run history, and file access grants. macOS permissions
must therefore be granted separately on every device.

Vorssaint does not provide command-line settings export or import. Bootstrap
must not substitute a raw `defaults import`, which bypasses Vorssaint's key and
type validation and can overwrite local state. Keep an official export at
`macos/vorssaint/settings.plist` only after checking it for scratchpad text, snippets,
saved links, and other personal configuration. Bootstrap validates and reports
that file, but Vorssaint must import it after the app is installed.

The implementation research and upstream source references are in
[Vorssaint settings portability](research/vorssaint-settings-portability.md).

## Agent skills

Bootstrap detects Codex, Claude Code, OpenCode, and Hermes through `PATH`,
user-local CLI locations, and the Apple Silicon and Intel Homebrew prefixes. If any is installed,
`scripts/shared/setup-skills.sh` runs the installer from
[pabumake/skills](https://github.com/pabumake/skills). The helper can also run
separately from the rest of the macOS setup:

```bash
/bin/bash scripts/shared/setup-skills.sh --dry-run
/bin/bash scripts/shared/setup-skills.sh --repo-dir "$HOME/Documents/skills" --no-repo-update
```

The default checkout is `~/src/skills`. If it is absent, the helper reuses
`~/Documents/skills` when that directory is a Git checkout. Use
`--skills-repo-dir PATH` with bootstrap, or `--repo-dir PATH` with the helper,
to select another location. The CLIs themselves must already be installed.

The skills installer links the promoted local catalog and refreshes its selected
Matt Pocock baseline. It also configures any other tools it detects, such as
Codex or Claude Code. Existing private catalogs can use the skills repository's
machine-local `local.sh` configuration.

OpenCode discovers `~/.agents/skills` automatically. Hermes receives that path
in `skills.external_dirs`, preserving existing entries. `HERMES_HOME` selects a
specific Hermes profile; otherwise the active profile is used. The installer
reports the selected profile. OpenCode reloads skills automatically.

Hermes-local skills take precedence over the shared directory. Each run reports
overrides and compares complete directories, including references, scripts,
symlinks, and executable bits. Ordinary runs retain imported skills. To preview
and then migrate verified duplicates:

```bash
/bin/bash scripts/shared/setup-skills.sh --no-repo-update --dry-run --deduplicate-hermes-imports
/bin/bash scripts/shared/setup-skills.sh --no-repo-update --deduplicate-hermes-imports
```

Migration moves identical ordinary directories from `skills/claude-code-imports`
to `skill-import-backups` inside the selected Hermes home. The output gives each
backup path. Differing imports and foreign links remain in place. Review and
merge useful local changes before retiring those overrides.

`--dry-run` performs no writes, CLI initialization, Git fetches, or npm requests
in the skills phase. If a checkout is missing, it reports the clone and defers
the installer preview. Apply runs require an installer with Hermes and dry-run
support. The skills repository uses the same clean-checkout and fast-forward
rules as dotfiles; `--no-repo-update` applies to both repositories and requires
an existing skills checkout. External installation failures return a nonzero
status; local links already created remain applied.

## Impeccable design skill

After the shared skills, bootstrap runs `scripts/shared/setup-impeccable.sh`. It installs
[Impeccable](https://impeccable.style) once, in `~/.agents/skills/impeccable`,
which Codex, OpenCode and Hermes read. `~/.claude/skills/impeccable` is a link to
that copy. The helper can also run on its own:

```bash
/bin/bash scripts/shared/setup-impeccable.sh --dry-run
/bin/bash scripts/shared/setup-impeccable.sh --upgrade
```

The installer generates a copy per tool, but they differ only in fallback paths
and frontmatter, and the scripts are identical. The Claude Code install still
runs, for Impeccable's subagents in `~/.claude/agents` and its hooks in
`~/.claude/settings.json`; the helper then replaces that copy with the link.

The design checks (hooks) run after edits to UI files and when a session stops.
Claude Code runs them without approval. Codex asks once: run `/hooks` and
approve them, or pass `--trust-hooks`. Use `--no-hooks` to skip them. Later runs
leave an existing install alone; `--upgrade`, or bootstrap's `--upgrade`,
reinstalls the latest release. `--skip-skills` skips this phase too.
Every run turns off Impeccable's anonymous usage data (`impeccable telemetry off`).

## Homebrew bootstrap

The script checks `PATH`, `/opt/homebrew/bin/brew`, and
`/usr/local/bin/brew`. If Homebrew is absent, it displays and downloads the
official installer from:

<https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh>

The Homebrew installer may install Apple's Command Line Tools and request
administrator authentication. Afterward, `brew shellenv` configures the current
process. The managed Zsh config supports both Apple Silicon and Intel prefixes.

## Repository update rules

The default checkout is `~/src/dotfiles` and fresh installations clone
<https://github.com/pabumake/dotfiles.git>.

| Repository state | Bootstrap behavior |
| --- | --- |
| Missing | Explain and confirm, then clone over HTTPS |
| Clean and current | Continue without changing Git history |
| Clean and behind | Show incoming commits/files, then offer a fast-forward |
| Clean and ahead | Keep local commits and continue |
| Dirty | Show `git status`; never fetch, reset, or stash |
| Diverged | Never merge automatically; offer to use the current checkout |
| Non-`main` branch | Preserve the branch and offer to skip repository update |

Automated runs stop on dirty, divergent, or non-`main` checkouts unless
`--no-repo-update` was explicitly supplied.

When testing local edits, run `./setup/bootstrap.sh --no-repo-update`, adding
`--dry-run` to preview. This flag also skips updates to an existing skills
checkout. The Omarchy bootstrap always uses the current checkout directly.

## Stow packages

```text
shared/  herdr-app nvim starship yazi gh-manager claude codex
macos/   aerospace borders zsh
```

Stow takes one `--dir` per run, so bootstrap stows `shared/` and `macos/`
separately. Package names are unique across both folders. Each package repeats
the path it creates below the home directory:

```text
~/.aerospace.toml             → macos/aerospace/.aerospace.toml
~/.config/borders/bordersrc   → macos/borders/.config/borders/bordersrc
~/.config/herdr-app/          → shared/herdr-app/.config/herdr-app/
~/.config/nvim/               → shared/nvim/.config/nvim/
~/.config/starship.toml       → shared/starship/.config/starship.toml
~/.config/yazi/yazi.toml      → shared/yazi/.config/yazi/yazi.toml
~/.config/yazi/theme.toml     → shared/yazi/.config/yazi/theme.toml
```

### Layout migrations

When the repository moves a stowed path, existing links still point at the old
one. Before Stow, bootstrap runs `setup/macos/layout-migrations.sh`, which applies
each migration in `setup/macos/migrations/` above the version this Mac has
recorded in `~/.local/state/pabu-dotfiles/layout-version` (a missing file means
version 0). The current version is in `setup/layout-version`.

| Migration | What it moves |
| --- | --- |
| 0001 `platform-layout` | Relinks the packages that moved from the repository root into `shared/` and `macos/`. On a Mac, Stow links whole folders, so the Herdr app had written runtime files into the checkout; the migration moves those leftovers to the new folder too |
| 0002 `platform-scripts` | Relinks `~/src/archive/migrate-stale-projects.sh` to the archive utility, which moved to `scripts/macos/`. The link keeps its absolute form |

A migration replaces only links that point into this repository's old package
paths and backs each one up under
`~/.local/state/pabu-dotfiles/backups/layout-NNNN-*/`. It leaves regular files
and other links alone and reports them. If something does not match, it stops
before any change and says what to fix. To run or preview it on its own:

```bash
./setup/macos/layout-migrations.sh --dry-run
./setup/macos/layout-migrations.sh
```

A checkout older than the recorded version is an error: update the checkout
instead of downgrading. On a Mac that has not run migration 0001 yet, quit the
Herdr app first, so it does not write into the old folder during the move.
To add a migration, follow the rules in `AGENTS.md`.

The Herdr app writes its own files into `~/.config/herdr-app`; Git tracks only
the personal ones. See [Herdr desktop app](terminal.html#herdr-desktop-app).

The bootstrap inventories targets before running `stow --restow`. Correct links
into this repository are treated as managed. Every run performs a complete
Stow simulation before applying changes.

## Existing config conflicts

Real files and links pointing outside this repository are listed before they
are changed. If backup is approved, the original paths are moved beneath:

```text
~/.local/state/pabu-dotfiles/backups/YYYYMMDD-HHMMSS/
```

The home-relative directory structure is retained and `manifest.txt` records
each source and backup destination. If the post-backup Stow simulation fails,
the bootstrap restores the moved paths automatically.

To restore a backed-up file manually:

```bash
backup_dir="$HOME/.local/state/pabu-dotfiles/backups/YYYYMMDD-HHMMSS"
cp "$backup_dir/.config/example/config.toml" "$HOME/.config/example/config.toml"
```

Review `manifest.txt` first and remove the corresponding Stow link before
restoring a file over it.

## Optional login-message suppression

The bootstrap leaves the macOS last-login message unchanged. To suppress it:

```bash
./setup/bootstrap.sh --with-hushlogin
```

Undo it with:

```bash
rm "$HOME/.hushlogin"
```

## Validation and post-install steps

The bootstrap validates Zsh, JankyBorders, the selected menu-bar manager, Yazi,
the Herdr app's JSON configuration, and the AeroSpace config when running. JankyBorders setup is
idempotent: an existing healthy service is retained and refreshed, while an old
unmanaged process is stopped gracefully and replaced by the login service.

Service controls are kept separate from bootstrap for recovery and diagnostics:

```bash
cd ~/src/dotfiles
./scripts/macos/borders-service.sh status
./scripts/macos/borders-service.sh restart
./scripts/macos/borders-service.sh disable
./scripts/macos/borders-service.sh enable
```

Disabling the service unregisters it from login but retains the Stow-managed
configuration. Service logs are stored at
`$(brew --prefix)/var/log/borders/`.

After the first installation:

1. Open a new shell.
2. Run `y`, navigate to another directory, and quit with `q` to adopt that directory in the shell.
3. Start Herdr and verify `Command + /` opens help and `Command + ,` opens settings.
   Hold `j` in a Herdr terminal and verify it repeats.
4. Select the `pabu` layout for system notifications and set the agent list to
   **Grouped by space**. These choices are local runtime state. See the
   [native Herdr shortcuts](terminal.html#herdr-desktop-app).
5. Start AeroSpace and grant **System Settings → Privacy & Security → Accessibility** permission.
6. Grant SwipeAeroSpace Accessibility permission in the same settings panel.
7. Swipe horizontally with three fingers and verify it moves between occupied AeroSpace workspaces.
8. Swipe upward with three fingers and verify neither a SwipeAeroSpace workspace
   overview nor the macOS Mission Control overlay appears.
9. Move focus between windows and verify the focused window receives a subtle blue border.
10. Arrange menu-bar icons around the selected provider with `Command (⌘) + drag`.
11. For Thaw, grant Accessibility and enable **Launch at login** in its settings.
12. Start Neovim once so LazyVim can install its pinned plugins.
13. Log out and back in so every app uses the new key repeat speed.

On a fresh setup, bootstrap imports the selected provider's tracked baseline
only when no preferences exist. Later runs preserve live settings. Switching,
manual exports, imports, and recovery remain separate from Stow; see
[Menu-bar icon management](menubar.md#manual-exports-and-imports).

### Key repeat

Bootstrap sets macOS key repeat to match Omarchy, so holding Delete removes
text at the same speed on both systems. Omarchy's Hyprland default is 40
repeats per second after a 250 ms delay. macOS stores both values in 15 ms
steps, so the closest match is `KeyRepeat = 2` (30 ms, about 33 per second) and
`InitialKeyRepeat = 17` (255 ms). Log out and back in for the change to reach
every app.

Some AppKit apps open the accent picker when a letter key is held, instead of
repeating it. The helper turns off press-and-hold (`ApplePressAndHoldEnabled =
false`) for Herdr (`dev.herdr.app`) only, so held keys such as `j` and `k` repeat
there while other apps keep the accent picker. Quit and reopen Herdr after the
change. To add another app, append its bundle identifier to `HOLD_DOMAINS` in
`scripts/macos/key-repeat.sh`.

```bash
cd ~/src/dotfiles
./scripts/macos/key-repeat.sh status
./scripts/macos/key-repeat.sh enable --dry-run
./scripts/macos/key-repeat.sh restore --dry-run
```

The first real `enable` saves the original key repeat values at
`~/.local/state/pabu-dotfiles/backups/key-repeat/original.tsv` and the original
press-and-hold values in `press-and-hold.tsv` beside it. Later runs keep those
files. `restore` puts the saved values back, and deletes a key that was unset
before.

### Trackpad gesture recovery

Gesture preferences are deliberately managed by a separate helper rather than
Stow. Its interface is:

```bash
cd ~/src/dotfiles
./scripts/macos/trackpad-gestures.sh status
./scripts/macos/trackpad-gestures.sh enable --dry-run
./scripts/macos/trackpad-gestures.sh restore --dry-run
```

The first real `enable` records the original values of only the affected
trackpad, Mission Control, and SwipeAeroSpace keys at
`~/.local/state/pabu-dotfiles/backups/trackpad-gestures/original.tsv`. Later
enables never replace that baseline. A real `restore` restores those values,
marks the integration disabled, restarts Dock, and quits SwipeAeroSpace. The
backup is retained so the operation remains auditable and repeatable.

To remove the application after restoring the native preferences:

```bash
brew uninstall --cask swipeaerospace
brew untap mediosz/tap
```

Only untap `mediosz/tap` when no other installed cask uses it. A later bootstrap
will reinstall SwipeAeroSpace because gestures are part of every managed setup.

## Obsidian agent wiki

Machine setup goes through this repository. The default skills phase installs the
complete official Obsidian skill collection through `~/src/skills`, alongside the
existing defaults. It runs when Codex, Claude Code, OpenCode, or Hermes is detected.
The skills repository tracks the unchanged upstream snapshot, revision, license,
and file hashes. It owns agent-specific links and preserves foreign conflicts.
Skill installation does not install every external tool mentioned by a skill.

The wiki itself is optional on both platforms:

```bash
./setup/bootstrap.sh --obsidian-llm-wiki --obsidian-vault /path/to/vault --dry-run
./setup/bootstrap.sh --obsidian-llm-wiki --obsidian-vault /path/to/vault
./setup/bootstrap-omarchy.sh --obsidian-llm-wiki --obsidian-vault /path/to/vault --dry-run
```

There is no default vault. Pass `--obsidian-vault /absolute/path`; the macOS
bootstrap prompts for it when run interactively without `--yes`. Omit the wiki switch on later runs to leave that setup untouched.
`--skip-skills` bypasses skill installation, independently of wiki setup. On
Omarchy, `--skills-repo-dir` and `--no-repo-update` configure the shared skills
phase just as on macOS.

To initialize or inspect only the vault without running the package/bootstrap
phases:

```bash
/bin/bash scripts/shared/setup-obsidian-llm-wiki.sh --vault /path/to/vault --dry-run
/bin/bash scripts/shared/setup-obsidian-llm-wiki.sh --vault /path/to/vault --yes
```

The helper creates the human capture folder `01-inbox` and the agent inbox,
sources, wiki, and work folders under `10-machine`. It creates `.obsidian` only
when it is missing. It copies tracked templates for root and agent instructions,
Obsidian tooling, and the initial improvement log. When `.obsidian/app.json` has
no new-note folder, the helper sets the new-note location to `01-inbox`, keeps all
other values and backs up the original. An existing new-note folder, such as one a
baseline vault already sets, leaves `app.json` unchanged. It does not import documents, run models, change sync settings,
install another sync service, or publish anything.

Templates are in `setup/shared/obsidian-llm-wiki`. Existing instruction files that differ
are preserved with a printed comparison. Matching files are adopted. Files last
written by setup can be updated on later runs only while their content still
matches the recorded applied hash. Local refinements stay intact. The helper
records the current template version, applied hashes, and pending comparisons in
`10-machine/.setup-state.json`. Entries for retired template paths drop out. Existing `IMPROVEMENTS.md` is always retained,
including an empty or locally edited log. Merge desired template changes into
existing instructions deliberately; a later run recognizes exact template matches.

Setup validates all planned targets and JSON before writing. It rejects symlinked
setup targets and makes individual writes atomically. It checks files again before
replacement; a failure can leave earlier safe changes applied, so rerun after
resolving the reported issue. Repeat runs preserve unchanged file timestamps.
`--dry-run` makes no writes, network requests, or app calls.

Core search and extraction dependencies already belong to the platform package
lists. The helper reports missing commands and leaves provisioning to bootstrap.
The Obsidian desktop app and CLI registration are separate prerequisites for app
operations. Enable Settings > General > Command line interface in the running
app, then check `obsidian help`. The helper does not launch the app or claim that
executable presence establishes connectivity. File-based wiki work remains usable.

Run the isolated tests with:

```bash
python3 -B -m unittest tests.shared.test_obsidian_llm_wiki
python3 -B -m unittest tests.shared.test_skills_setup
```

## Obsidian CLI access from agents on macOS

The optional `--obsidian-llm-wiki` bootstrap phase also runs
`scripts/macos/setup-obsidian-agent-access.sh`. To configure access separately:

```bash
cd ~/src/dotfiles
bash scripts/macos/setup-obsidian-agent-access.sh --dry-run
bash scripts/macos/setup-obsidian-agent-access.sh
codex --profile obsidian --cd /path/to/vault
```

The helper merges the absolute path to `~/.obsidian-cli.sock` into Claude's
`sandbox.network.allowUnixSockets`, preserving other entries and sandbox
settings. It creates `~/.codex/obsidian.config.toml` with a named permission profile
called `obsidian`. The Codex permission profile extends `:workspace` and enables the
network proxy with this socket allowlisted. It adds no external network domains.
Existing global settings remain unchanged. Other inherited or managed domain
rules may still apply. The proxy feature is selected only in the named config
profile.

Backups use `.obsidian-access.bak`; unchanged runs do not write files. An
existing backup blocks a later change until reviewed. The helper validates both
configs before writing and refuses user-owned `obsidian.config.toml` files or symlinked
configuration paths. Use Python 3.11 or newer, as the existing Codex settings
helper also requires.

Codex's beta permission profiles are overridden by legacy `sandbox_mode`
settings or a `--sandbox` argument. Check user, project and selected profile
configuration before using `--profile obsidian`. Managed requirements or the
hosting app can also determine effective access. Do not remove an organization's
restrictions to make this profile work. A desktop session that still reports a
legacy sandbox policy has not established that this profile is active.

Keep Obsidian running with its CLI enabled. Start a fresh Claude session or the
named Codex profile, then ask the agent to run `obsidian help`, list
`obsidian vaults verbose`, confirm `vault=<name> vault info=path`, and read an
explicit vault-relative path. A successful command typed by the user does not
verify access from the agent's sandbox. Socket access permits writes through
Obsidian as well as reads; vault ownership rules still apply. The helper does
not change socket permissions, install a CLI, or enable all Unix sockets.

References: [Codex permission profiles](https://learn.chatgpt.com/docs/permissions)
and [Claude socket settings](https://code.claude.com/docs/en/settings-reference#sandbox-network-allowunixsockets).

## Troubleshooting

- **Homebrew:** rerun the official installer or complete the Command Line Tools prompt.
- **Repository:** resolve local changes or divergence manually, then rerun; never reset merely for the bootstrap.
- **Packages:** rerun `brew bundle check --verbose --file="$HOME/src/dotfiles/macos/Brewfile"`. An available update can make this check fail even when bootstrap's install-only mode needs no new packages.
- **Trials:** inspect `brew bundle list --all --file="$HOME/src/dotfiles/macos/Brewfile.trials"`; add `--include-trials` to install them through bootstrap.
- **Stow:** inspect the printed targets and the timestamped conflict manifest.
- **JankyBorders:** run `./scripts/macos/borders-service.sh status`, then `restart`; inspect `$(brew --prefix)/var/log/borders/borders.err.log` if validation still fails.
- **Trackpad gestures:** run `./scripts/macos/trackpad-gestures.sh status`; confirm SwipeAeroSpace has Accessibility permission.
- **Key repeat:** run `./scripts/macos/key-repeat.sh status`; log out and back in after a change, and quit and reopen Herdr after a press-and-hold change.
- **Menu-bar manager:** use `--switch-bar-manager` to change providers; backups are recorded before removal.
- **Application validation:** run the commands in the [AeroSpace](aerospace.md) or [terminal](terminal.md) guides.

## Enable GitHub Pages

The repository is configured as a Jekyll site in `/docs`. After pushing:

1. Open the repository on GitHub.
2. Go to **Settings → Pages**.
3. Select **Deploy from a branch**.
4. Select `main` and `/docs`, then save.

The resulting site is <https://pabumake.github.io/dotfiles/>.
