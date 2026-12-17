# Pabu's dotfiles

Personal macOS and Omarchy configuration managed with [GNU Stow](https://www.gnu.org/software/stow/).

## Layout

Configuration is grouped by platform. Each folder below holds Stow packages,
which link into `$HOME`:

| Folder | Contents |
| --- | --- |
| `shared/` | Cross-platform Stow packages |
| `macos/` | macOS Stow packages, app settings for Hidden Bar, Thaw, and Vorssaint, and the Brewfiles |
| `linux/omarchy/` | Omarchy Stow packages, shell plugins in `plugins/`, theme bundles in `themes/`, and the Input Remapper preset |
| `setup/` | The two bootstrap entry points, and per-platform bootstraps and layout migrations |
| `scripts/` | Helpers: `scripts/shared/` for both platforms, `scripts/macos/` for macOS |
| `tests/` | Tests for both platforms, in `shared/`, `macos/`, and `linux/omarchy/` |
| `sunset/`, `archived/` | Stow folders of retired tools, and legacy files no bootstrap installs |
| `docs/`, `wallpapers/` | Guides and the GitHub Pages site, and wallpapers with their generation prompts |

Another Linux distribution gets its own `linux/<distribution>/` folder beside
`omarchy/`, and Windows a top-level `windows/` folder. When a change moves,
renames, or removes a stowed path, a versioned layout migration relinks
existing machines; see [macOS](docs/setup.md#layout-migrations) and
[Omarchy](docs/omarchy.md#layout-migrations).

## Packages

| Stow package | Platform | Purpose |
| --- | --- | --- |
| `shared/herdr-app` | Both | Herdr desktop app: settings, shortcuts, theme, layout, mods, and agent notes |
| `shared/nvim` | Both | Neovim (LazyVim) configuration |
| `shared/starship` | Both | Shell prompt |
| `shared/yazi` | Both | Terminal file manager with rich previews |
| `shared/gh-manager` | Both | GitHub Manager configuration; the binary is installed separately |
| `shared/claude` | Both | Claude Code status line (Hack Nerd Font icons); `scripts/shared/claude-settings.sh` adds its `statusLine` entry to `~/.claude/settings.json` |
| `shared/codex` | Both | Codex status line that matches the Claude one; `scripts/shared/codex-settings.sh` turns on `tui_extensions_statusline`, registers the `pabu-statusline` MCP server, and selects it |
| `macos/aerospace` | macOS | Omachy-inspired tiling and workspaces |
| `macos/borders` | macOS | Catppuccin Mocha outline on the focused window, run as a login service |
| `macos/zsh` | macOS | Shell configuration and aliases |
| `linux/omarchy/omarchy-bash` | Omarchy | Bash overlay loaded after Omarchy's defaults |
| `linux/omarchy/omarchy-desktop` | Omarchy | Hyprland bindings, monitors, keyboard layout, dock, and shell plugin list |
| `linux/omarchy/omarchy-handy` | Omarchy | Handy dictation adapters and startup configuration |
| `linux/omarchy/plugins/pabu.hold-to-quit` | Omarchy | Shell plugin behind hold-to-quit Super+Q; each folder in `plugins/` links into `~/.config/omarchy/plugins/<id>/` |

Each bootstrap selects the packages for its platform. Menu-bar preferences,
key repeat, trackpad gestures, and the optional Input Remapper preset use
helpers instead of Stow.

The Herdr desktop app is the terminal on both platforms. It comes from the
official Homebrew `herdr-app` cask on Apple Silicon Macs and from its official
installer on Omarchy. The Herdr TUI, the managed Ghostty config, and Cliamp are
retired: their Stow folders are in `sunset/`, and both bootstraps run
`scripts/shared/sunset.sh` to remove their old links (and, on macOS, their
Homebrew packages). Omarchy still installs the Ghostty app with Omarchy's own
config, because its menus need a terminal for `xdg-terminal-exec`. See
[archived/README.md](archived/README.md).

## Quick start

### macOS

Bootstrap a new Mac or update an existing checkout with the same command:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/pabumake/dotfiles/main/setup/bootstrap.sh)"
```

The bootstrap prints its plan first. It installs only missing packages,
fast-forwards only clean Git checkouts, and asks before it backs up a config
that conflicts with Stow. Package upgrades need `--upgrade`. It requires macOS
15.6 or newer. To read the script before you run it, see
[Inspect before running](docs/setup.md#inspect-before-running).

From an existing checkout, preview or apply without updating the repository:

```bash
cd ~/src/dotfiles
./setup/bootstrap.sh --dry-run --no-repo-update
./setup/bootstrap.sh --no-repo-update
```

Besides Homebrew packages and Stow links, the macOS bootstrap:

- registers JankyBorders as a Homebrew login service that restarts itself;
- installs the ZMK Studio app (`scripts/macos/install-zmk-studio.sh`);
- installs the menu-bar manager you choose (Hidden Bar, Thaw, or none);
- sets three-finger swipes for SwipeAeroSpace (`scripts/macos/trackpad-gestures.sh`);
- sets key repeat to Omarchy's speed and lets held keys repeat in Herdr
  (`scripts/macos/key-repeat.sh`);
- links `~/src/archive/migrate-stale-projects.sh` to the
  [code archive utility](docs/migrate-stale-projects.md).

Optional apps under evaluation, such as Kagi's Orion browser, are in
`macos/Brewfile.trials`. Add `--include-trials` to install them on that run.

### Omarchy

For an existing Omarchy installation, run from this checkout:

```bash
./setup/bootstrap-omarchy.sh --dry-run
./setup/bootstrap-omarchy.sh
# Optional Steam, Input Remapper, and WowUp-CF setup:
./setup/bootstrap-omarchy.sh --gaming
```

The default setup installs Keeper, Zen, Ghostty, Handy, and the Herdr app. It
manages the dock, keybindings, hold-to-quit Super+Q, monitors, and the US
International keyboard layout. Gaming is opt-in on each run. The
[Orbweaver MMO preset](linux/omarchy/input-remapper/README.md) is copied and
applied separately. The [Omarchy guide](docs/omarchy.md) covers the rest.

### Both platforms

When Codex, Claude Code, OpenCode, or Hermes is installed, both bootstraps run
the [shared skills setup](docs/setup.md#agent-skills). It reuses a skills
checkout or clones `pabumake/skills` to `~/src/skills`. On macOS it then
installs the [Impeccable](docs/setup.md#impeccable-design-skill) design skill
once for all agents. `--skip-skills` skips the whole phase.

Add `--obsidian-llm-wiki --obsidian-vault /path/to/vault` to either bootstrap
to set up the optional agent-maintained Obsidian vault; see
[Obsidian agent wiki](docs/setup.md#obsidian-agent-wiki).

## Documentation

- [Documentation home](https://pabumake.github.io/dotfiles/)
- [macOS bootstrap, updates, and Stow](https://pabumake.github.io/dotfiles/setup.html)
- [Omarchy bootstrap, desktop overlay, and Bash](https://pabumake.github.io/dotfiles/omarchy.html)
- [AeroSpace workflow and keybindings](https://pabumake.github.io/dotfiles/aerospace.html)
- [Herdr desktop app and Yazi](https://pabumake.github.io/dotfiles/terminal.html)
- [Menu-bar icon management](https://pabumake.github.io/dotfiles/menubar.html)
- [Code archive offload](https://pabumake.github.io/dotfiles/migrate-stale-projects.html)
- Shortcut cards: [overview](https://pabumake.github.io/dotfiles/assets/dotfiles-shortcuts-overview.png),
  [AeroSpace windows](https://pabumake.github.io/dotfiles/assets/aerospace-windows-shortcuts.png),
  [AeroSpace workspaces](https://pabumake.github.io/dotfiles/assets/aerospace-workspaces-shortcuts.png),
  [Herdr](https://pabumake.github.io/dotfiles/assets/herdr-terminal-shortcuts.png), and
  [Yazi](https://pabumake.github.io/dotfiles/assets/yazi-shortcuts.png);
  see [how to regenerate them](docs/assets/shortcut-cards/README.md)

The guides live in `docs/`, which GitHub Pages publishes; see
[Enable GitHub Pages](docs/setup.md#enable-github-pages).

## Validation

Run every test from the repository root:

```bash
python3 -B -m unittest discover -s tests -t .
```

Tests use temporary home folders and stubbed package managers. They do not
install applications or change live settings. Tests that need a missing tool
are skipped. See [tests/README.md](tests/README.md).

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
