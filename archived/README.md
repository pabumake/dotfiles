# Archived / sunset packages

Tools this repo has fully retired. Their files now live under
`sunset/` at the repository root, out of the active Stow selection on every
platform.

Retirement means "no longer stowed or installed by `setup/bootstrap.sh`
(macOS) or `setup/bootstrap-omarchy.sh` (Omarchy)". Both bootstraps run
`scripts/shared/sunset.sh` during setup, and it also runs standalone. It
removes the stale Stow links of retired tools on both platforms. On macOS it
also uninstalls their Homebrew packages, through
`scripts/macos/sunset-packages.sh`. On Omarchy, the bootstrap removes the
retired pacman packages in `RETIRED_PACKAGES`.

A link is removed only if it resolves into this checkout's `sunset/<name>/`
folder or the package folder the tool had before retirement. Links to
anything else and regular files stay in place and are reported. The checkout
can have any folder name.

## Retired

| Archive | Retired | Replaced by | Removal driver |
|---|---|---|---|
| `sunset/cliamp/` | 2026-08 | `mole` (macOS) | `scripts/macos/sunset-packages.sh` uninstalls the `cliamp` formula and the `bjarneo/cliamp` tap; Omarchy removes the `cliamp` package |
| `sunset/herdr/` (TUI) | 2026-12 | Herdr desktop app (`shared/herdr-app/`) | `scripts/shared/sunset.sh` removes the stale `~/.config/herdr/config.toml` link; `scripts/macos/sunset-packages.sh` uninstalls the `herdr` formula; Omarchy removes the `herdr` package |
| `sunset/ghostty/` | 2026-12 | Herdr desktop app; Omarchy's own Ghostty config | `scripts/shared/sunset.sh` removes the stale `~/.config/ghostty/config.ghostty` link; `scripts/macos/sunset-packages.sh` uninstalls the `ghostty` cask; Omarchy keeps the Ghostty app with its own config |
| `sunset/input-remapper/` (Orbweaver preset and helper) | 2026-12 | None | Omarchy disables and stops `input-remapper.service` and removes `input-remapper-git`. The preset was copied manually and local copies stay in place. |

The Herdr desktop app (`shared/herdr-app/`) is installed through the official Homebrew
`herdr-app` cask on Apple Silicon Macs and from
`https://releases.herdr.dev/app/install.sh` on Omarchy. The app self-updates.
Neither bootstrap manages a terminal default anymore.

## Adding a new retirement

1. Remove the package from the macOS `SHARED_STOW_PACKAGES` or
   `MACOS_STOW_PACKAGES` in `setup/macos/bootstrap.sh` and from
   `macos/Brewfile`, and from `STOW_DIRS` and `DEPENDENCIES` in
   `setup/linux/omarchy/omarchy_bootstrap.py`. Add its pacman packages to
   `RETIRED_PACKAGES` there.
2. Add a line to `RETIRED` in `scripts/shared/sunset.sh`: the tool's name, its
   heading, the home-relative links that Stow created, and the paths it owned
   (`sunset/<name>` and its package folder before the move). This one list
   serves both platforms.
3. Add a `sunset_packages_<name>()` function to
   `scripts/macos/sunset-packages.sh` that uninstalls its Homebrew packages.
   Every line in `RETIRED` needs one, even if it does nothing.
4. Move the Stow-package folder into `sunset/` and update any path references
   (`.gitignore`, bootstrap validation).
5. Add a row to the table above.
6. Update the tests in `tests/` (see `tests/README.md`).

## Legacy files

`archived/bash/.bashrc` is the SUSE Bash configuration this repository started
with. No bootstrap installs it; Omarchy uses the `linux/omarchy/omarchy-bash`
overlay instead.
