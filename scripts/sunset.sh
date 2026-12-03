#!/bin/bash
#
# sunset.sh — remove retired tools cleanly.
#
# Add one function per retired tool below and call it from main(). Each
# function MUST be idempotent (safe to re-run when the tool is already gone)
# and MUST respect --dry-run and --yes.
#
# This script is called from setup/bootstrap.sh's cleanup phase and can also
# be run on its own.

set -u

DRY_RUN=0
ASSUME_YES=0

usage() {
  cat <<'USAGE'
Usage: sunset.sh [options]

Remove tools that have been retired from this dotfiles repo. Each step is
idempotent and prompts before uninstalling unless --yes is given.

Options:
  --dry-run   Print what would happen without changing anything
  --yes       Accept all prompts (non-interactive)
  -h, --help  Show this help
USAGE
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --yes) ASSUME_YES=1 ;;
    -h|--help) usage; exit 0 ;;
    *) printf 'sunset.sh: unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

note()    { printf '  %s\n' "$*"; }
heading() { printf '\n==> %s\n' "$*"; }
die()     { printf 'sunset.sh: %s\n' "$*" >&2; exit 1; }

confirm() {
  local prompt="$1"
  [ "${ASSUME_YES}" -eq 1 ] && return 0
  printf '%s [y/N] ' "${prompt}"
  local answer=""
  IFS= read -r answer || return 1
  case "${answer}" in y|Y|yes|YES) return 0 ;; *) return 1 ;; esac
}

run() {
  if [ "${DRY_RUN}" -eq 1 ]; then
    printf '  DRY-RUN: %s\n' "$*"
    return 0
  fi
  "$@"
}

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
TARGET="${HOME}"

# -------- helpers --------

brew_available() { command -v brew >/dev/null 2>&1; }

formula_installed() {
  brew_available && brew list --formula "$1" >/dev/null 2>&1
}

cask_installed() {
  brew_available && brew list --cask "$1" >/dev/null 2>&1
}

# Remove a stale stow symlink only if it still points inside this repo. The
# marker match is a shell glob applied to the link's destination (so pass
# patterns that match both pre-move and post-move paths when relevant).
# Usage: remove_stow_symlink <relative-target-path> <glob> [<glob> ...]
remove_stow_symlink() {
  local path="${TARGET}/$1"
  shift
  if [ ! -L "${path}" ]; then
    return 0
  fi
  local dest pattern
  dest="$(readlink "${path}")" || return 0
  for pattern in "$@"; do
    case "${dest}" in
      ${pattern})
        note "Remove stale symlink: ${path} -> ${dest}"
        run rm "${path}" || die "Could not remove ${path}"
        return 0
        ;;
    esac
  done
  note "Leaving ${path} alone (points outside the retired tree: ${dest})"
}

# -------- retired: cliamp (music player, replaced by mole) --------

sunset_cliamp() {
  local untap=1 installed_packages item
  heading "Retired: cliamp"
  if formula_installed cliamp; then
    note "Uninstall formula: cliamp"
    if confirm "Uninstall retired cliamp formula?"; then
      run env HOMEBREW_NO_AUTOREMOVE=1 brew uninstall --formula cliamp \
        || die "Could not uninstall cliamp"
    else
      note "Skipped."
    fi
  else
    note "cliamp formula is already absent."
  fi
  if brew_available && brew tap | /usr/bin/grep -Fxq bjarneo/cliamp; then
    installed_packages="$(brew list --full-name)" \
      || die "Could not inspect installed Homebrew packages"
    for item in ${installed_packages}; do
      case "${item}" in
        cliamp|bjarneo/cliamp/cliamp) ;; # Ignore the planned removal during dry runs.
        bjarneo/cliamp/*)
          note "Keeping bjarneo/cliamp because ${item} still uses it."
          untap=0
          break ;;
      esac
    done
    if [ "${untap}" -eq 1 ]; then
      run brew untap bjarneo/cliamp || die "Could not remove the retired cliamp tap"
    fi
  fi
}

# -------- retired: herdr (TUI, replaced by herdr-app) --------

sunset_herdr() {
  heading "Retired: herdr (TUI)"
  remove_stow_symlink ".config/herdr/config.toml" "*dotfiles/sunset/herdr/*" "*dotfiles/herdr/*"
  if formula_installed herdr; then
    note "Uninstall formula: herdr"
    if confirm "Uninstall retired herdr formula?"; then
      run env HOMEBREW_NO_AUTOREMOVE=1 brew uninstall --formula herdr \
        || die "Could not uninstall herdr"
    else
      note "Skipped."
    fi
  else
    note "herdr formula is already absent."
  fi
}

# -------- retired: ghostty (replaced by Omarchy's default terminal) --------

sunset_ghostty() {
  heading "Retired: ghostty"
  remove_stow_symlink ".config/ghostty/config.ghostty" "*dotfiles/sunset/ghostty/*" "*dotfiles/ghostty/*"
  if cask_installed ghostty; then
    note "Uninstall cask: ghostty"
    if confirm "Uninstall retired ghostty cask?"; then
      run brew uninstall --cask ghostty || die "Could not uninstall ghostty"
    else
      note "Skipped."
    fi
  else
    note "ghostty cask is already absent."
  fi
}

# -------- main --------

main() {
  if ! brew_available; then
    note "Homebrew is not on PATH; only stale symlinks will be removed."
  fi
  sunset_cliamp
  sunset_herdr
  sunset_ghostty
  heading "Sunset complete"
  note "Add new retirements as functions above and call them from main()."
}

main "$@"
