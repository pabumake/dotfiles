# Archived / sunset packages

Tools that this repo has retired on **macOS** but may still ship on other
platforms. Nothing lives here as a stow package — only this index and the
pointer to `scripts/sunset.sh`, which removes the installed artifacts.

Sunset only means "no longer stowed or installed on macOS by
`setup/bootstrap.sh`". The underlying stow-package folders stay at the repo
root when another platform (e.g. Omarchy, `setup/omarchy_bootstrap.py`) still
uses them.

## Retired on macOS

| Stow package | Retired | Replaced by | Still used on | Removal driver |
|---|---|---|---|---|
| `herdr/` (TUI) | 2026-12 | `herdr-app/` stow package | Omarchy | `scripts/sunset.sh` uninstalls the `herdr` formula |
| `ghostty/` | 2026-12 | `herdr-app` terminal | Omarchy | `scripts/sunset.sh` uninstalls the `ghostty` cask |

The macOS `Brewfile` and `STOW_PACKAGES` in `setup/bootstrap.sh` no longer
reference these. Omarchy-side wiring (`setup/omarchy_bootstrap.py`,
`setup/test_omarchy_bootstrap.py`) still does.

## Adding a new retirement

1. Remove the package from the macOS `STOW_PACKAGES` and from `Brewfile`.
2. Add a `sunset_<name>()` function in `scripts/sunset.sh` and call it from
   that script's `main()`.
3. Add a row to the table above.
4. If no platform still uses the stow package, delete the folder.
