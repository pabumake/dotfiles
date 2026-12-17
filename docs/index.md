---
layout: default
title: Documentation
---

# Pabu's dotfiles

These guides cover installation, updates, keyboard ownership, and recovery for
the macOS and Omarchy dotfiles in this repository.

## Installation paths

Run these commands from a checkout of the repository:

| Platform | Preview | Apply | Optional additions |
| --- | --- | --- | --- |
| macOS 15.6+ | `./setup/bootstrap.sh --dry-run` | `./setup/bootstrap.sh` | `--include-trials` installs Orion; `--upgrade` upgrades declared packages |
| Existing Omarchy desktop | `./setup/bootstrap-omarchy.sh --dry-run` | `./setup/bootstrap-omarchy.sh` | `--gaming` installs Steam, Input Remapper, and WowUp-CF |

Both accept `--obsidian-llm-wiki --obsidian-vault PATH` for the optional
[Obsidian agent wiki](setup.html#obsidian-agent-wiki). Trial, gaming, and wiki
flags apply to the current run. Leaving them out later keeps what they
installed.

macOS reads its packages from `macos/Brewfile` and opt-in trials from
`macos/Brewfile.trials`. Omarchy keeps its package lists in
`setup/linux/omarchy/omarchy_bootstrap.py`. Both bootstraps run
`scripts/shared/sunset.sh`, which removes retired tools, and apply any pending
[layout migrations](setup.html#layout-migrations) before Stow.

## Guides

- [macOS bootstrap, updates, and Stow](setup.html)
- [Omarchy bootstrap, desktop overlay, and Bash](omarchy.html)
- [AeroSpace workflow and keybindings](aerospace.html)
- [Herdr desktop app and Yazi](terminal.html)
- [Menu-bar icon management](menubar.html)
- [Code archive offload](migrate-stale-projects.html)

## Keyboard ownership

| Layer | Owner |
| --- | --- |
| macOS windows and workspaces | AeroSpace |
| Three-finger horizontal workspace swipes on macOS | SwipeAeroSpace |
| Focused-window outline on macOS | JankyBorders, supervised by a Homebrew login service |
| macOS menu-bar icon visibility | The selected Hidden Bar or Thaw provider |
| macOS key repeat and held keys in Herdr | `scripts/macos/key-repeat.sh`, matched to Omarchy's speed |
| Omarchy desktop bindings, monitors, and keyboard layout | Hyprland overlays in `linux/omarchy/omarchy-desktop` |
| Omarchy Super+Q | The `pabu.hold-to-quit` shell plugin |
| Omarchy dictation | The selected backend; bootstrap chooses Handy only when none is set |
| Terminal spaces, tabs, panes, copy, paste, and search | The Herdr desktop app |

Every cheat sheet names its modifiers. There is no unexplained `Mod` key.

## Visual shortcut cards

[Open the complete dotfiles shortcut overview](assets/dotfiles-shortcuts-overview.png).

<a href="assets/dotfiles-shortcuts-overview.png"><img src="assets/dotfiles-shortcuts-overview.png" alt="Complete dotfiles shortcut overview" width="1040"></a>

The individual cards sit beside the written guides:

- [AeroSpace window shortcuts](assets/aerospace-windows-shortcuts.png)
- [AeroSpace workspace shortcuts](assets/aerospace-workspaces-shortcuts.png)
- [Yazi file-manager shortcuts](assets/yazi-shortcuts.png)

The overview still contains the retired Herdr TUI card. The
[Herdr shortcut table](terminal.html#herdr-shortcuts) is current.
