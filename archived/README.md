# Archived / sunset packages

Tools this repo has fully retired. Their Stow-package folders now live under
`sunset/` at the repository root, out of the active Stow selection on every
platform.

Retirement means "no longer stowed or installed by `setup/bootstrap.sh`
(macOS) or `setup/omarchy_bootstrap.py` (Omarchy)". `scripts/sunset.sh` removes
the installed artifacts and any stale Stow symlinks; both bootstraps call it
during cleanup, and it also runs standalone.

## Retired

| Stow package | Retired | Replaced by | Removal driver |
|---|---|---|---|
| `sunset/cliamp/` | 2026-08 | `mole` (macOS) | `scripts/sunset.sh` uninstalls the `cliamp` formula and the `bjarneo/cliamp` tap; Omarchy removes the `cliamp` package |
| `sunset/herdr/` (TUI) | 2026-12 | Herdr desktop app (`shared/herdr-app/`) | `scripts/sunset.sh` uninstalls the `herdr` formula; Omarchy removes the `herdr` package |
| `sunset/ghostty/` | 2026-12 | Omarchy's own terminal default | `scripts/sunset.sh` uninstalls the `ghostty` cask; Omarchy removes the `ghostty` package |

The Herdr desktop app (`shared/herdr-app/`) is installed through the official Homebrew
`herdr-app` cask on Apple Silicon Macs and from
`https://releases.herdr.dev/app/install.sh` on Omarchy. The app self-updates.
Neither bootstrap manages a terminal default anymore.

## Adding a new retirement

1. Remove the package from the macOS `SHARED_STOW_PACKAGES` or
   `MACOS_STOW_PACKAGES` and `macos/Brewfile`, and from the Omarchy
   `STOW_DIRS`/`DEPENDENCIES`; add it to `RETIRED_PACKAGES`.
2. Add a `sunset_<name>()` function in `scripts/sunset.sh` and call it from
   that script's `main()`.
3. Move the Stow-package folder into `sunset/` and update any path references
   (`.gitignore`, bootstrap validation, the `remove_stow_symlink` globs).
4. Add a row to the table above.
5. Update `setup/test_macos_packages.py` and `setup/test_omarchy_bootstrap.py`.

## Legacy files

`archived/bash/.bashrc` is the SUSE Bash configuration this repository started
with. No bootstrap installs it; Omarchy uses the `linux/omarchy/omarchy-bash`
overlay instead.
