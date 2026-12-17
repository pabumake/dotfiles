# Pabu's dotfiles

Personal macOS and Omarchy configuration managed with [GNU Stow](https://www.gnu.org/software/stow/).

## Layout

Configuration is grouped by platform. Each folder below holds Stow packages,
which link into `$HOME`:

| Folder | Contents |
| --- | --- |
| `shared/` | Cross-platform Stow packages |
| `macos/` | macOS Stow packages, app settings for Hidden Bar, Thaw, and Vorssaint, and the Brewfiles |
| `linux/omarchy/` | Omarchy Stow packages, shell plugins in `plugins/`, and the Input Remapper preset |
| `setup/`, `scripts/` | Bootstraps, layout migrations, and helpers, in the same `shared/`, `macos/`, and `linux/omarchy/` folders |
| `tests/` | Tests for both platforms, in the same folders |
| `docs/`, `archived/`, `sunset/`, `wallpapers/` | Guides, retired and legacy files, wallpapers |

Another Linux distribution gets its own `linux/<distribution>/` folder beside
`omarchy/`, and Windows a top-level `windows/` folder. When a change moves,
renames, or removes a stowed path, a versioned layout migration relinks
existing machines; see [Setup](docs/setup.md#layout-migrations) and
[Omarchy](docs/omarchy.md#layout-migrations).

## Packages

| Stow package | Platform | Purpose |
| --- | --- | --- |
| `macos/aerospace` | macOS | Omachy-inspired tiling and workspace management |
| `macos/borders` | macOS | Supervised Catppuccin Mocha focused-window highlighting |
| `shared/herdr-app` | macOS, Omarchy | Herdr desktop app: settings, native shortcuts, theme, layout, mods, and agent notes |
| `macos/zsh` | macOS | Shell configuration and aliases |
| `shared/nvim` | Both | Neovim configuration |
| `shared/starship` | Both | Shell prompt |
| `shared/yazi` | Both | Terminal file management with rich previews |
| `shared/gh-manager` | Both | GitHub Manager configuration; binary installed separately |
| `shared/claude` | macOS, Omarchy | Claude Code status line script (Hack Nerd Font icons); bootstrap merges its `statusLine` entry into `~/.claude/settings.json` via `scripts/shared/claude-settings.sh` |
| `shared/codex` | macOS, Omarchy | Codex status line provider matching the Claude one; bootstrap enables the experimental `tui_extensions_statusline` feature, registers the `pabu-statusline` MCP server, and selects it via `scripts/shared/codex-settings.sh` |
| `linux/omarchy/omarchy-bash` | Omarchy | Bash overlay loaded after Omarchy defaults |
| `linux/omarchy/omarchy-desktop` | Omarchy | Hyprland bindings, monitors, keyboard layout, and shell plugin list |
| `linux/omarchy/plugins/pabu.hold-to-quit` | Omarchy | The shell plugin behind Super+Q; each folder in `linux/omarchy/plugins/` links into `~/.config/omarchy/plugins/<id>/` |
| `linux/omarchy/omarchy-handy` | Omarchy | Handy dictation adapters and startup configuration |

The bootstraps select the packages for their platform. The legacy
`archived/bash/.bashrc` is not installed by either bootstrap. Menu-bar preferences and the optional
Input Remapper preset use separate helpers rather than Stow. The `cliamp`,
`ghostty`, and `herdr` (TUI) stow packages are retired on all platforms, moved
under `sunset/`, and no longer installed by either bootstrap. Both bootstraps
run `scripts/shared/sunset.sh`, which removes their stale Stow links and, on
macOS, their Homebrew packages; the Omarchy bootstrap removes the pacman
packages itself. The
Herdr desktop app is installed through the official Homebrew `herdr-app` cask
on Apple Silicon Macs and its official installer on Omarchy. The Omarchy
bootstrap still installs the Ghostty application, with Omarchy's own config, so
menus and TUI launchers have a terminal for `xdg-terminal-exec`.
See `archived/README.md` for the full list.

On macOS, bootstrap offers [Hidden Bar](https://github.com/dwarvesf/hidden),
[Thaw](https://github.com/thaw-app/Thaw), or no menu-bar manager. The choice is
remembered locally and can be changed safely with `--switch-bar-manager`. Thaw is
the default on supported macOS versions unless another choice is selected.
Provider preferences have tracked first-run baselines and guarded backup helpers;
other applications' icon positions remain device-specific macOS state.

[SwipeAeroSpace](https://github.com/MediosZ/SwipeAeroSpace) provides universal
three-finger horizontal workspace navigation. The native three-finger-up
Mission Control gesture and SwipeAeroSpace's workspace overview are disabled,
so vertical swipes do not display an overlay.

## Quick start

### macOS

Bootstrap a new Mac or update an existing checkout with the same command:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/pabumake/dotfiles/main/setup/bootstrap.sh)"
```

The bootstrap always prints its plan. By default it installs only missing
packages, fast-forwards only clean Git checkouts, and asks before backing up any
existing config that conflicts with Stow. Package upgrades require `--upgrade`.
It requires macOS 15.6 or newer and is the macOS installation and update entry point.
JankyBorders is registered as a per-user Homebrew service so it starts at login
and automatically recovers if its process exits.
Bootstrap also installs the native ZMK Studio app for keyboard configuration.
For a standalone install, run `./scripts/macos/install-zmk-studio.sh`.

From an existing checkout, preview or apply without updating the repository:

```bash
cd ~/src/dotfiles
./setup/bootstrap.sh --dry-run --no-repo-update
./setup/bootstrap.sh --no-repo-update
```

Both bootstraps remove an installed Cliamp on the next run. To try optional
macOS apps, including Kagi's Orion browser, run from the checkout:

```bash
./setup/bootstrap.sh --include-trials
```

Trials live in `macos/Brewfile.trials`, separate from the standard `macos/Brewfile`.
The flag applies to that run only. Later runs without it leave trial apps installed.

When OpenCode or Hermes is installed, the macOS bootstrap also runs the
[shared skills setup](docs/setup.md#agent-skills). It reuses an existing skills
checkout or clones `pabumake/skills` to `~/src/skills`.
It then installs the [Impeccable](https://impeccable.style) design skill once
and links it for Claude Code (see [Impeccable](docs/setup.md#impeccable-design-skill)).

To inspect the script before running it:

```bash
bootstrap_file="$(mktemp /tmp/pabu-dotfiles-bootstrap.XXXXXX)"
curl -fsSL https://raw.githubusercontent.com/pabumake/dotfiles/main/setup/bootstrap.sh -o "$bootstrap_file"
less "$bootstrap_file"
/bin/bash "$bootstrap_file"
```

### Omarchy

For an existing Omarchy installation, run from this checkout:

```bash
./setup/bootstrap-omarchy.sh --dry-run
./setup/bootstrap-omarchy.sh
# Optional Steam, Input Remapper, and WowUp-CF setup:
./setup/bootstrap-omarchy.sh --gaming
```

The default setup installs Keeper, Zen, Ghostty, and Handy, and manages the
dock, keybindings, monitors, and US International keyboard layout. Gaming is
opt-in on each run. The [Orbweaver MMO preset](linux/omarchy/input-remapper/README.md) is
copied and applied separately; bootstrap preserves local presets.

The [Omarchy bootstrap guide](docs/omarchy.md) covers shared terminal configs,
application defaults, dictation, gaming, desktop editing, Bash integration, and
backups. Omarchy accepts `--include-trials`, but its trial package lists are
currently empty; Orion is a macOS trial.

## Documentation

- [Documentation home](https://pabumake.github.io/dotfiles/)
- [Bootstrap, updates, and Stow usage](https://pabumake.github.io/dotfiles/setup.html)
- [AeroSpace workflow and keybindings](https://pabumake.github.io/dotfiles/aerospace.html)
- [Ghostty and Herdr keybindings](https://pabumake.github.io/dotfiles/terminal.html)
- [Complete dotfiles shortcut overview](https://pabumake.github.io/dotfiles/assets/dotfiles-shortcuts-overview.png)
- Visual shortcut cards: [AeroSpace windows](https://pabumake.github.io/dotfiles/assets/aerospace-windows-shortcuts.png),
  [AeroSpace workspaces](https://pabumake.github.io/dotfiles/assets/aerospace-workspaces-shortcuts.png),
  [Herdr terminal](https://pabumake.github.io/dotfiles/assets/herdr-terminal-shortcuts.png), and
  [Yazi file manager](https://pabumake.github.io/dotfiles/assets/yazi-shortcuts.png)
- [Shortcut-card SVG template and regeneration](docs/assets/shortcut-cards/README.md)
- [Menu-bar icon management](https://pabumake.github.io/dotfiles/menubar.html)
- [Code archive offload](https://pabumake.github.io/dotfiles/migrate-stale-projects.html)

The longer guides live in `/docs` so this README stays useful as a quick entry
point. Configure GitHub Pages to publish from `main` and `/docs` as described
in the [setup guide](docs/setup.md#enable-github-pages).

## Validation

Run every test from the repository root:

```bash
python3 -B -m unittest discover -s tests -t .
```

Tests live in `tests/shared/`, `tests/macos/`, and `tests/linux/omarchy/`; see
[tests/README.md](tests/README.md). They use temporary directories and stubbed
package managers. GNU Stow is required for the Stow and layout migration
tests, and the MIME association test requires `xdg-mime`. The archive utility
test runs only on macOS with zsh and Homebrew's rsync. Missing tools cause
those tests to be skipped. The tests do not install applications or change
live desktop preferences.

## Thanks

This setup is built on excellent open-source work. Thank you to the maintainers
and contributors of the projects directly installed, configured, or used as
inspiration here:

- **Desktop and workflow:** [AeroSpace](https://github.com/nikitabobko/AeroSpace),
  [JankyBorders](https://github.com/FelixKratz/JankyBorders),
  [Ghostty](https://github.com/ghostty-org/ghostty),
  [Herdr](https://github.com/herdrdev/herdr),
  [Vorssaint](https://github.com/vorssaintapp/vorssaint-utils),
  [SwipeAeroSpace](https://github.com/MediosZ/SwipeAeroSpace),
  [Thaw](https://github.com/thaw-app/Thaw), and
  [Hidden Bar](https://github.com/dwarvesf/hidden)
- **Shell and editor:** [Zsh](https://github.com/zsh-users/zsh),
  [Starship](https://github.com/starship/starship),
  [Yazi](https://github.com/sxyazi/yazi),
  [Neovim](https://github.com/neovim/neovim),
  [LazyVim](https://github.com/LazyVim/LazyVim),
  [lazy.nvim](https://github.com/folke/lazy.nvim), and
  [gh-manager](https://github.com/pabumake/gh-manager)
- **Command-line tooling:** [Git](https://github.com/git/git),
  [eza](https://github.com/eza-community/eza),
  [ripgrep](https://github.com/BurntSushi/ripgrep),
  [fd](https://github.com/sharkdp/fd), [fzf](https://github.com/junegunn/fzf),
  [lazygit](https://github.com/jesseduffield/lazygit),
  [rsync](https://rsync.samba.org/),
  [Mole](https://github.com/tw93/Mole),
  [Tree-sitter](https://github.com/tree-sitter/tree-sitter), and
  [Node.js](https://github.com/nodejs/node)
- **Foundations and design:** [Homebrew](https://github.com/Homebrew/brew),
  [GNU Stow](https://github.com/aspiers/stow),
  [Nerd Fonts](https://github.com/ryanoasis/nerd-fonts),
  [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono), and
  [Catppuccin](https://github.com/catppuccin/catppuccin)
- **Inspiration and documentation:** [Omachy](https://github.com/dough654/omachy),
  [Jekyll](https://github.com/jekyll/jekyll), and the
  [Hacker theme](https://github.com/pages-themes/hacker)

The Neovim lockfile contains the complete pinned plugin list; those projects and
their contributors are appreciated as well.

Obsidian skills are part of the default agent catalog. Add
`--obsidian-llm-wiki` to either bootstrap to initialize an optional agent-maintained
vault, with `--obsidian-vault PATH` to select its location. See
[Obsidian agent wiki setup](docs/setup.md#obsidian-agent-wiki) for preview,
repeat-run behavior, and preservation of local instructions and learned history.
