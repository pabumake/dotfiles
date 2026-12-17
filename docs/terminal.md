---
layout: default
title: Herdr desktop app and Yazi
---

# Herdr desktop app and Yazi

## Herdr desktop app

The Herdr desktop app is the terminal on both platforms. The macOS bootstrap
installs it from the [official Homebrew cask](https://formulae.brew.sh/cask/herdr-app)
on Apple Silicon. The Omarchy bootstrap runs Herdr's official installer, and
`Super + Return` opens it. The app updates itself on both platforms.

Both bootstraps stow `shared/herdr-app/.config/herdr-app` into
`~/.config/herdr-app`. Git tracks only the personal files:

| File | Contents |
| --- | --- |
| `settings.json` | Catppuccin Mocha with fixed dark appearance, notification sounds, telemetry off |
| `keys.json` | Native shortcuts, listed below |
| `themes/catppuccin-mocha.json` | The theme |
| `layouts/pabu.json`, `layouts/pabu.svg` | The `pabu` layout, which sends system notifications |
| `mods/pabu-*` | Worktree picker, notification follower, pane cycling, and system toasts |
| `AGENTS.local.md` | Local notes for agents that run in Herdr |

The app writes its shipped files and runtime state into the same folder.
`.gitignore` keeps those out of Git. Configuration reloads on save.

Two choices are local runtime state and stay outside Git. After the first
start, select the `pabu` layout and set the agent list's sort menu to
**Grouped by space**.

### Herdr shortcuts

[Open the full-size Herdr shortcut card](assets/herdr-terminal-shortcuts.png).
It shows the most used keys; the table lists them all.

<a href="assets/herdr-terminal-shortcuts.png"><img src="assets/herdr-terminal-shortcuts.png" alt="Herdr shortcut card" width="520"></a>

The table uses macOS modifier names. `Ctrl+B` is not bound, so terminal
programs still receive it.

| Key | Action |
| --- | --- |
| `Cmd+/` / `Cmd+,` / `Cmd+Shift+P` | Help / settings / command palette |
| `Cmd+N` / `Cmd+Shift+N` / `Cmd+Option+W` | New / rename / close space |
| `Ctrl+1` through `Ctrl+9` | Select space |
| `Cmd+Option+[` / `Cmd+Option+]` | Previous / next space |
| `Cmd+P` / `Cmd+Shift+G` | Space picker / new worktree |
| `Cmd+T` / `F2` / `Cmd+W` | New / rename / close tab |
| `Cmd+Shift+[` / `Cmd+Shift+]`, or `Ctrl+Shift+Tab` / `Ctrl+Tab` | Previous / next tab |
| `Cmd+1` through `Cmd+9` | Select tab |
| `Cmd+[` / `Cmd+]` | Previous / next agent |
| `Cmd+D` / `Cmd+Shift+D` | Split pane right / down |
| `Cmd+Option+arrow`, or `Cmd+Option+J/K/L` | Focus pane |
| `Cmd+Option+Shift+arrow` | Swap pane |
| `Cmd+Ctrl+[` / `Cmd+Ctrl+]` | Previous / next pane |
| `Cmd+Ctrl+arrow` | Resize pane |
| `Cmd+Shift+R` | Rename pane |
| `Cmd+Shift+W` / `Cmd+Shift+Enter` | Close / zoom pane |
| `Cmd+B` / `Cmd+Shift+L` | Toggle sidebar / switch layout |
| `Cmd+Shift+O` | Follow the latest notification |
| `Cmd+=` / `Cmd+-` / `Cmd+0` | Zoom in / out / reset |
| `Cmd+Shift+Q` | Close the window; terminals keep running |
| `Cmd+F` | Search the scrollback |
| `Cmd+C` / `Cmd+V` / `Ctrl+V` | Copy / paste / paste an image into a remote terminal |
| `Option+Left` / `Option+Right` / `Option+Backspace` | Word left / word right / delete word |
| `Cmd+Left` / `Cmd+Right` / `Cmd+Backspace` | Line start / line end / delete to line start |

`Cmd+Option+H` keeps macOS **Hide Others**, so focus the left pane with
`Cmd+Option+Left`.

On macOS, held letter keys repeat in Herdr instead of opening the accent
picker. Bootstrap's key repeat helper sets this; see
[Key repeat](setup.html#key-repeat).

## Yazi file manager

Yazi is installed with its media, archive, document, search, and navigation
helpers. The managed configuration shows hidden files and adds a theme. Other
settings use the upstream defaults:

```text
shared/yazi/
└── .config/
    └── yazi/
        ├── theme.toml
        └── yazi.toml
```

This maps to `~/.config/yazi/`. The theme uses the same Catppuccin Mocha palette
and lavender-to-surface status pills as Starship, and keeps Yazi's built-in
file-type icon colors. Start Yazi with `y`. Quit with `q` to change the shell
to Yazi's last directory, or with `Q` to stay where you started. The `yazi`
command opens Yazi without changing the shell's directory.

[Open the full-size Yazi shortcut card](assets/yazi-shortcuts.png).

<a href="assets/yazi-shortcuts.png"><img src="assets/yazi-shortcuts.png" alt="Yazi file manager shortcut card" width="520"></a>

### Essential Yazi keys

| Key | Action |
| --- | --- |
| `H/J/K/L` or arrow keys | Move left/down/up/right |
| `Enter` or `L` | Open the selected file or directory |
| `1–9` | Switch to tab 1–9 |
| `T`, then `T` | Create a new tab |
| `Space` | Toggle selection |
| `Y` / `X` | Copy / cut selected files |
| `P` / `Shift (⇧) + P` | Paste / paste and overwrite |
| `A` / `R` | Create / rename |
| `D` / `Shift (⇧) + D` | Move to Trash / delete permanently |
| `S` / `Shift (⇧) + S` | Search names with `fd` / contents with `ripgrep` |
| `Z` / `Shift (⇧) + Z` | Jump with `fzf` / `zoxide` |
| `Q` / `Shift (⇧) + Q` | Quit and change to Yazi's directory / quit without changing directory |
| `F1` or `~` | Open the complete built-in help |

`ffmpeg-full` and `imagemagick-full` are keg-only Homebrew formulae. The managed
Zsh setup adds their `bin` folders to `PATH` when they are installed, instead
of force-linking them over the regular Homebrew versions.

## Retired terminal configurations

The Herdr TUI and the managed Ghostty config are retired on all platforms.
Their Stow folders are in `sunset/herdr/` and `sunset/ghostty/`, and
`scripts/shared/sunset.sh` removes their old links. On macOS it also uninstalls
the `herdr` formula and the `ghostty` cask. Omarchy keeps the Ghostty app with
Omarchy's own config, because its menus and TUI launchers need a terminal for
`xdg-terminal-exec`. See [Archived packages](https://github.com/pabumake/dotfiles/blob/main/archived/README.md).

The `Ctrl+B` prefix shortcuts, the Ghostty Left Option remap, and the Ghostty
shortcut list described that retired setup. They are in the Git history of
this file. The tag `terminal-pre-herdr-keymap-20260810` marks the repository
before the TUI took over keybindings. It predates the platform layout, so check
it out whole instead of restoring single files into the current layout:

```bash
cd ~/src/dotfiles
git switch --detach terminal-pre-herdr-keymap-20260810
```
