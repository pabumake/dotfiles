# Pabu's Herdr app notes

## Files and ownership

`~/.config/herdr-app` links to `~/src/dotfiles/herdr-app/.config/herdr-app`.
Edit personal configuration there. Herdr rewrites its generated `AGENTS.md`,
type definitions, shipped layouts and shipped mods. Keep personal changes in
`settings.json`, `keys.json`, `themes/catppuccin-mocha.json`, `layouts/pabu.json`,
`layouts/pabu.svg`, and the `mods/pabu-*` folders. Runtime state belongs to Herdr.

## Migration source and preferences

The original `~/.config/herdr/config.toml` is absent. Its archived copy is
`~/src/dotfiles/sunset/herdr/.config/herdr/config.toml`.
The user chose native Cmd shortcuts on 2026-12-03. Ctrl+B goes to the terminal;
there is no prefix mode. Existing Cmd shortcuts remain available.

The `pabu` layout is a personal clone of `main`, needed for system notifications.
It keeps the shipped panels. Catppuccin Mocha is selected in settings with fixed
dark appearance, using the official Catppuccin Ghostty palette:
https://github.com/catppuccin/ghostty/blob/main/themes/catppuccin-mocha.conf
The original named only `catppuccin`, so Mocha is the chosen dark variant.
Sounds remain enabled. Agents are grouped by space through shared `agents.sort`.
Status indicators use the shipped GUI's symbols and labels.

## Native shortcuts

| Action | Key |
| --- | --- |
| Help / settings | Cmd+/ / Cmd+, |
| Detach by closing window, terminals keep running | Cmd+Shift+Q |
| Workspace picker | Cmd+P |
| New / rename / close workspace | Cmd+N / Cmd+Shift+N / Cmd+Option+W |
| New worktree | Cmd+Shift+G |
| Previous / next workspace | Cmd+Option+[ / Cmd+Option+] |
| Select workspace | Ctrl+1 through Ctrl+9 |
| New / rename / close tab | Cmd+T / F2 / Cmd+W |
| Previous / next tab | Cmd+Shift+[ / Cmd+Shift+] |
| Select tab | Cmd+1 through Cmd+9 |
| Rename pane | Cmd+Shift+R |
| Focus pane | Cmd+Option+arrow, or Cmd+Option+J/K/L |
| Previous / next pane | Cmd+Ctrl+[ / Cmd+Ctrl+] |
| Split right / down | Cmd+D / Cmd+Shift+D |
| Close / zoom pane | Cmd+Shift+W / Cmd+Shift+Enter |
| Resize pane | Cmd+Ctrl+arrow |
| Toggle sidebar | Cmd+B |
| Latest notification target | Cmd+Shift+O |
| Paste image into remote terminal | Ctrl+V |

Cmd+Option+H keeps macOS Hide Others. Use Cmd+Option+Left to focus left.
Navigate and resize modes become the direct shortcuts above. Saving configuration
reloads it automatically. Scrollback editing has no direct GUI equivalent;
Cmd+F searches history, and Cmd+A selects the available screen and scrollback.

## Personal mods

- `pabu-worktree` opens the shipped worktree dialog for the focused workspace.
- `pabu-pane-next` and `pabu-pane-prev` cycle through the current tab's panes.
- `pabu-notification` follows the most recent actionable notification target.
- `pabu-system-toast`, cloned from `toast`, requests macOS notifications with
  `/usr/bin/osascript`. It retains the shipped in-app toast if that command fails.
  Notification text is passed as arguments, never inserted into script source.
  macOS notification permissions and Focus determine whether a banner is shown.
  Use Cmd+Shift+O to follow a notification target; system banners have no action.

The shortcut helper mods briefly open and close themselves to invoke app actions.
They use no shell programs or network access. The toast mod runs only the local
notification command. Every helper guards side effects during `herdr-app check`.

The source had no worktree directory override; the app default stays in use.
Before this migration, `keys.json`, `settings.json`, and this note were backed up
under `~/.local/state/herdr-app-migration/20261203-062022/`.
