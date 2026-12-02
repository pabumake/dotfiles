# Pabu's Herdr app notes

<!-- Herdr never writes or replaces this file. See AGENTS.md for the generated guide. -->

## Managed by dotfiles

`settings.json` and `keys.json` in this folder are symlinks into
`~/Documents/dotfiles/herdr-app/.config/herdr-app/`, stowed by `setup/bootstrap.sh`.
Edit the originals in the repo, not the symlinks (editing through the symlink
is fine too, both point to the same file).

Everything else in `~/.config/herdr-app/` (`AGENTS.md`, `frame/`, `installed.json`,
`shared.json`, `view.json`, `window.json`, shipped `mods/`, shipped `layouts/`)
is rewritten by Herdr on every start. Do not version-control those.

## Migrated from the old TUI (`~/.config/herdr/config.toml`)

The old `herdr` TUI and the new `herdr-app` are different products. There is no
prefix mode in the GUI. The following TUI bindings mapped cleanly and are now
in `keys.json`:

- `prefix+b` toggle sidebar       → `cmd-b` (shipped)
- `prefix+h/j/k/l` focus pane     → `cmd-alt-j/k/l` (right stays with `cmd-alt-right`;
  `cmd-alt-h` is reserved by macOS for `app.hide_others`)
- vertical / horizontal split     → `cmd-d` right, `cmd-shift-d` down (shipped)
- close pane                       → `cmd-shift-w` (shipped)
- zoom pane                        → `cmd-shift-enter` (shipped)
- workspace picker                 → `cmd-p` (shipped — opens picker mod)
- new workspace                    → `cmd-n` (shipped — `space.new`)
- switch tab 1..9                  → `cmd-1..9` (shipped)
- previous/next tab                → `cmd-shift-[` / `cmd-shift-]` (shipped)

Not migrated (no `herdr-app` equivalent):
- prefix/resize/navigate modes
- `rename_pane`, `edit_scrollback`, `open_notification_target`
- `reload_config` (herdr-app hot-reloads on save; no command needed)
- `remote_image_paste` — `ctrl-v` on terminal already is `terminal.paste_image`

## TODO: port the catppuccin theme

The TUI's `[theme] name = "catppuccin"` lives in a layout `look` block in the
new app, not in `settings.json`. Clone `main` and style it when ready:

```sh
herdr-app do layout.clone --layout main --as catppuccin-main
# edit ~/.config/herdr-app/layouts/catppuccin-main.json
# copy it into ~/Documents/dotfiles/herdr-app/.config/herdr-app/layouts/ and
# add that path to the stow run.
```

## Worktrees directory

Not set here yet. If you want to keep worktrees inside the dotfiles tree, add:

```json
{ "worktrees": { "directory": "~/Developer/worktrees" } }
```

to `settings.json` (merge into the existing object).
