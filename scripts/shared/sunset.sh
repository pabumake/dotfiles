#!/bin/bash
#
# sunset.sh: remove retired tools cleanly, on macOS and on Omarchy.
#
# RETIRED below is the one list of retired tools and their Stow links for
# both platforms. Each run removes a listed link only if it resolves into this
# checkout's retired package paths. On macOS, it then sources
# scripts/macos/sunset-packages.sh to uninstall the tool's Homebrew packages.
# On Omarchy, the bootstrap removes retired pacman packages itself
# (RETIRED_PACKAGES in setup/linux/omarchy/omarchy_bootstrap.py).
#
# Every step is idempotent and respects --dry-run and --yes. Both bootstraps
# call this script during setup; it also runs on its own.

set -u

DRY_RUN=0
ASSUME_YES=0

usage() {
  cat <<'USAGE'
Usage: sunset.sh [options]

Remove tools that have been retired from this dotfiles repo: stale Stow
links on every platform, and Homebrew packages on macOS. Each step is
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

# Retired tools, one per line: name|heading|home-relative links|owned paths.
# A link is removed only if it resolves into one of the owned paths, given
# relative to the repository: the tool's sunset/ folder and its package folder
# before retirement. Separate several links or paths with spaces.
RETIRED='cliamp|cliamp||
herdr|herdr (TUI)|.config/herdr/config.toml|sunset/herdr herdr
ghostty|ghostty|.config/ghostty/config.ghostty|sunset/ghostty ghostty'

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

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
REPO_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd -P)"
TARGET="${HOME}"

# -------- link ownership --------

# Collapse //, . and .. in an absolute path without touching the file system.
normalize_path() {
  local part out="" IFS=/
  set -f
  for part in $1; do
    case "${part}" in
      ""|.) ;;
      ..) out="${out%/*}" ;;
      *) out="${out}/${part}" ;;
    esac
  done
  set +f
  printf '%s\n' "${out:-/}"
}

# Resolve symlinked parent directories of an absolute path; never follow the
# last component. Missing components are kept as they are.
physical_path() {
  local path head rest phys
  path="$(normalize_path "$1")"
  [ "${path}" != / ] || { printf '/\n'; return 0; }
  head="${path%/*}"; [ -n "${head}" ] || head=/
  rest="/${path##*/}"
  while [ "${head}" != / ] && [ ! -d "${head}" ]; do
    rest="/${head##*/}${rest}"
    head="${head%/*}"; [ -n "${head}" ] || head=/
  done
  phys="$(CDPATH='' cd -P -- "${head}" 2>/dev/null && pwd -P)" || return 1
  normalize_path "${phys}${rest}"
}

# Print where link $1 points, with symlinked folders resolved.
link_destination() {
  local raw parent
  raw="$(readlink "$1")" || return 1
  case "${raw}" in
    /*) physical_path "${raw}" ;;
    *)
      parent="$(CDPATH='' cd -P -- "$(dirname "$1")" && pwd -P)" || return 1
      physical_path "${parent}/${raw}" ;;
  esac
}

# remove_stale_link PATH OWNED: walk from $HOME to PATH. At the first symlink
# on the way, remove it if it resolves into one of the OWNED repository paths,
# otherwise leave it and say so. Real folders are walked through.
remove_stale_link() {
  local relative="$1" owned="$2" path="${TARGET}" part dest prefix rest
  rest="${relative}"
  while [ -n "${rest}" ]; do
    part="${rest%%/*}"
    if [ "${part}" = "${rest}" ]; then rest=""; else rest="${rest#*/}"; fi
    path="${path}/${part}"
    if [ -L "${path}" ]; then
      dest="$(link_destination "${path}")" || die "Could not resolve ${path}"
      for prefix in ${owned}; do
        case "${dest}/" in
          "${REPO_DIR}/${prefix}/"*)
            note "Remove stale symlink: ${path} -> $(readlink "${path}")"
            run rm "${path}" || die "Could not remove ${path}"
            return 0 ;;
        esac
      done
      note "Leaving ${path} alone (points outside the retired tree: $(readlink "${path}"))"
      return 0
    fi
    [ -d "${path}" ] || return 0
  done
}

# -------- main --------

main() {
  local platform=linux name title links owned link
  [ "$(uname -s)" = Darwin ] && platform=macos
  if [ "${platform}" = macos ]; then
    # shellcheck source=scripts/macos/sunset-packages.sh
    . "${REPO_DIR}/scripts/macos/sunset-packages.sh" || die "Could not load scripts/macos/sunset-packages.sh"
    sunset_packages_init
  else
    note "Only stale symlinks are removed here; the Omarchy bootstrap removes retired pacman packages."
  fi
  while IFS='|' read -r name title links owned; do
    [ -n "${name}" ] || continue
    heading "Retired: ${title}"
    for link in ${links}; do
      remove_stale_link "${link}" "${owned}"
    done
    if [ "${platform}" = macos ]; then
      "sunset_packages_${name}" || exit 1
    fi
  done <<< "${RETIRED}"
  heading "Sunset complete"
  note "Add new retirements to RETIRED in scripts/shared/sunset.sh (see archived/README.md)."
}

main "$@"
