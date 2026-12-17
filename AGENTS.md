# Working in this repository

Public dotfiles for macOS and Omarchy, managed with GNU Stow. Stow packages
live by platform: cross-platform ones in `shared/`, macOS ones in `macos/`, and
Omarchy ones in `linux/omarchy/` (shell plugins in `linux/omarchy/plugins/<id>/`,
linked into `~/.config/omarchy/plugins/<id>/`). A new Linux distribution gets
`linux/<distribution>/`; Windows gets `windows/`. Stow takes one `--dir` per
folder, so keep package names unique across folders. `README.md` lists the
packages; `docs/setup.md` and `docs/omarchy.md` document bootstrap behavior.

## Keep it generic

This repository is public. Do not commit personal or machine-specific details:
usernames in paths, absolute home paths, hostnames, email addresses, IPs, vault
or project names, account names, sync services in use, tokens or keys.

- Write paths as `$HOME`, `~`, or a placeholder such as `/path/to/vault`.
- Do not add defaults that encode one machine's layout. Take the value as a flag.
- When a personal value is required to run something (a vault path, an
  account, a host), ask the user. Do not guess it or write it into the repo.
- Tool-generated backups and state stay out of Git (see `.gitignore`).

## Setup changes

Route installs and machine configuration through `setup/` and `scripts/` so
another machine can reproduce them. Both follow the platform layout:
`setup/macos/` and `setup/linux/omarchy/` hold each bootstrap and its layout
migrations, `scripts/macos/` holds macOS helpers, and `shared/` folders hold
code both platforms use. `setup/bootstrap.sh` (macOS) and
`setup/bootstrap-omarchy.sh` are the published entry points and stay where
they are. Every helper supports `--dry-run`; preview before applying.

Tests live in `tests/`, mirrored by platform (`tests/shared/`, `tests/macos/`,
`tests/linux/omarchy/`). Run all of them from the repository root with:

```bash
python3 -B -m unittest discover -s tests -t .
```

## Layout migrations

A change that moves, renames, or removes a stowed path or a managed file needs
a layout migration, so machines with links into the old path move cleanly.

- Raise `setup/layout-version` by one. Number the migration with the new
  version: `NNNN-short-name`.
- Write one script per OS, in that OS's bootstrap language:
  `setup/macos/migrations/NNNN-name.sh` (Bash 3.2, sourcing `lib.sh`) and
  `setup/linux/omarchy/migrations/NNNN-name.py` (using `layout_migrations.py`).
  Declare the moves; the engines plan, back up, and relink. In the macOS
  engine, `layout_move` moves a Stow package path and `layout_link` moves a
  file that bootstrap links once outside Stow. Every version needs a script
  on each OS, even one with nothing to move.
- Replace only symlinks that resolve into this repository's old paths. Leave
  regular files, directories, and other links in place and report them.
- On any mismatch, stop before the first change with a message that says what
  to fix.
- Back up every replaced link under
  `${XDG_STATE_HOME:-$HOME/.local/state}/pabu-dotfiles/backups/`.
- Support `--dry-run` (report each change, write nothing) and `--yes`.
- Make it idempotent: a second run changes nothing. The runners record the
  version only after a migration succeeds and refuse a checkout older than the
  machine.
- Test it in `tests/shared/test_layout_migrations.py` against a home stowed
  from the old layout.
