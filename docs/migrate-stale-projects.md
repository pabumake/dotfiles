---
layout: default
title: Code archive offload
---

# Code archive offload

`migrate-stale-projects.sh` moves inactive code projects to a NAS in two
verified steps. The Mac copy stays under `~/src/archive` until a separate purge
command checks the finished NAS copy again.

The script lives at `scripts/macos/migrate-stale-projects.sh`, and the macOS
bootstrap links it here:

```text
~/src/archive/migrate-stale-projects.sh
```

Layout migration 0002 moves an existing link from the script's old path,
`scripts/migrate-stale-projects.sh`, to the new one.

## Safety model

The utility processes one explicitly named project at a time. It has no
scheduler, bulk mode, age-based selection, automatic overwrite, or automatic
source deletion.

Before transfer it requires:

- Homebrew `rsync` 3.x at the configured path.
- Absolute, non-overlapping source and target paths, with the target inside the configured NAS mount.
- The NAS share mounted at `TARGET_MOUNT_ROOT`, and the target folder present.
- A real project directory directly below `SOURCE_ROOT`.
- A clean working tree for every Git repository in the project.
- Every local branch and tag to exist at a remote on a host in `ALLOWED_REMOTE_MARKERS`.
- No finalized NAS directory or unfinished incoming transfer with the same name.

`migrate` copies into a run-specific `.incoming` directory. It rejects source
changes, verifies the copy with checksum-based rsync, runs Git connectivity
checks, restores and compares a test file, then renames the verified directory
to its final NAS name. The local source remains untouched.

`purge` repeats verification and requires the complete project name on standard
input before it removes the exact direct child under `SOURCE_ROOT`.

## Configuration

The NAS share, folders, and Git hosts belong to one machine, so they are not
in the repository. They live in
`~/.config/pabu-dotfiles/migrate-stale-projects.conf` (under
`$XDG_CONFIG_HOME` when it is set). Create or change the file by answering the
questions of `configure`:

```bash
~/src/archive/migrate-stale-projects.sh configure --dry-run
~/src/archive/migrate-stale-projects.sh configure
```

Each question shows the current value, or a suggestion, in brackets; press
Enter to keep it. The mount point is suggested from the share URL, and the
archive folder from the mount point. The first command run from a terminal
without a configuration asks these questions before it continues. Without a
terminal, the command stops and names `configure`. The file is written with
mode 600. Set `ARCHIVE_MIGRATION_CONFIG` to use another file, for example in
tests.

The file uses allowlisted `KEY=VALUE` entries. Do not use shell expressions,
quotes, spaces around `=`, or commands. Unknown keys stop the utility.

| Key | Purpose |
| --- | --- |
| `SOURCE_ROOT` | Local staging folder for inactive code projects; default `~/src/archive` |
| `NAS_URL` | Optional share to mount, such as `smb://nas.local/share`; `afp://`, `nfs://`, and `cifs://` also work |
| `TARGET_MOUNT_ROOT` | Where the share is mounted, such as `/Volumes/share` |
| `TARGET_ROOT` | The archive folder on the share |
| `RSYNC_BIN` | rsync 3 executable; default Homebrew's |
| `ALLOWED_REMOTE_MARKERS` | Comma-separated strings a Git remote URL must contain, such as host names; default `github.com` |
| `MIN_FREE_BYTES` | Minimum free bytes on the target; default 5 GiB |
| `REQUIRE_MOUNT` | `1` for real use; `0` only for local tests |

## Mounting the NAS

When `REQUIRE_MOUNT=1` and the share is not mounted at `TARGET_MOUNT_ROOT`,
every command that needs the NAS mounts `NAS_URL` first. To mount it on its
own:

```bash
~/src/archive/migrate-stale-projects.sh mount --dry-run
~/src/archive/migrate-stale-projects.sh mount
```

macOS mounts the share (`osascript -e 'mount volume "URL"'`) and shows its own
login dialog when Keychain has no password for it, so the utility never sees
the password. `configure` refuses a URL that contains one. Put a user name in
the URL (`smb://user@nas.local/share`) to skip that field in the dialog. If the
share mounts somewhere other than `TARGET_MOUNT_ROOT`, for example
`/Volumes/share-1`, the command stops; run `configure` with the right folder.
Without `NAS_URL`, mount the share yourself before running the utility.

## Usage

Run `configure` once on each Mac first. Then list staged projects:

```bash
~/src/archive/migrate-stale-projects.sh list
```

Inspect one transfer without writing to the NAS:

```bash
~/src/archive/migrate-stale-projects.sh plan 2026-03-project-name
```

Copy, verify, and finalize the NAS archive while keeping the Mac source:

```bash
~/src/archive/migrate-stale-projects.sh migrate 2026-03-project-name
```

Repeat verification before removal:

```bash
~/src/archive/migrate-stale-projects.sh verify 2026-03-project-name
```

Permanently remove the verified Mac staging copy:

```bash
~/src/archive/migrate-stale-projects.sh purge 2026-03-project-name
```

Type the complete project name when prompted. A wrong or missing confirmation
leaves the source untouched.

## Failure recovery

If transfer or verification fails, the source remains unchanged. Inspect the
run-specific directory below `TARGET_ROOT/.incoming`.
Do not rename or merge it manually. Remove it only after deciding that the
failed transfer is no longer needed, then run `plan` again.

If a finalized destination already exists, the utility stops. Compare the two
copies manually and choose a new approved plan. The utility never guesses that
two project directories are equivalent.

## Tests

The tests use temporary local directories and local bare Git remotes. They do
not access the NAS or contact Forgejo or GitHub.

```bash
cd ~/src/dotfiles
/bin/bash tests/macos/migrate-stale-projects.test.sh
```

The full test command, `python3 -B -m unittest discover -s tests -t .`, runs
it too on a Mac with zsh and Homebrew's rsync.
