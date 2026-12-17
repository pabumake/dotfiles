#!/bin/bash
# Match macOS key repeat to Omarchy's Hyprland defaults: 40 repeats per second
# after a 250 ms delay. macOS counts both in 15 ms steps, so the closest values
# are KeyRepeat 2 (30 ms, about 33 per second) and InitialKeyRepeat 17 (255 ms).

set -u

COMMAND="${1:-}"
[ -n "${COMMAND}" ] || COMMAND="status"
if [ "$#" -gt 0 ]; then shift; fi

DRY_RUN=0
ASSUME_YES=0
DOMAIN="NSGlobalDomain"
KEYS=(KeyRepeat InitialKeyRepeat)
VALUES=(2 17)
STATE_ROOT="${XDG_STATE_HOME:-${HOME}/.local/state}/pabu-dotfiles"
BACKUP_DIR="${STATE_ROOT}/backups/key-repeat"
BACKUP_FILE="${BACKUP_DIR}/original.tsv"

usage() {
  cat <<'USAGE'
Usage: key-repeat.sh [enable|status|restore] [--yes] [--dry-run]

Commands:
  enable   Back up the current key repeat values, then set Omarchy's speed
  status   Report the current and managed values
  restore  Restore the values saved by the first enable

Options:
  --yes      Skip confirmation for enable or restore
  --dry-run  Print planned changes without applying them
  --help     Show this help

Log out and back in for the new speed to reach every app.
USAGE
}

die() {
  printf 'ERROR: %s\n' "$1" >&2
  exit 1
}

note() {
  printf '    %s\n' "$1"
}

confirm() {
  local answer
  if [ "${ASSUME_YES}" -eq 1 ]; then
    note "Confirmation accepted by --yes."
    return 0
  fi
  if [ "${DRY_RUN}" -eq 1 ]; then
    note "Dry run: would ask: $1"
    return 0
  fi
  [ -r /dev/tty ] || die "Confirmation requires a terminal; rerun with --yes."
  printf '%s [y/N] ' "$1" > /dev/tty
  IFS= read -r answer < /dev/tty || return 1
  case "${answer}" in y|Y|yes|YES|Yes) return 0 ;; *) return 1 ;; esac
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --yes) ASSUME_YES=1 ;;
    --dry-run) DRY_RUN=1 ;;
    --help|-h) usage; exit 0 ;;
    *) die "Unknown option: $1" ;;
  esac
  shift
done

case "${COMMAND}" in enable|status|restore) ;; --help|-h) usage; exit 0 ;; *) die "Unknown command: ${COMMAND}" ;; esac
[ "$(uname -s)" = Darwin ] || die "This helper supports macOS only."

# Prints the value, or nothing when the key is unset (the macOS default).
current_value() {
  defaults read "${DOMAIN}" "$1" 2>/dev/null || true
}

matches() {
  local i
  for i in "${!KEYS[@]}"; do
    [ "$(current_value "${KEYS[$i]}")" = "${VALUES[$i]}" ] || return 1
  done
}

status() {
  local i value
  for i in "${!KEYS[@]}"; do
    value="$(current_value "${KEYS[$i]}")"
    note "${KEYS[$i]}: ${value:-unset (macOS default)}; managed value ${VALUES[$i]}"
  done
  if [ -r "${BACKUP_FILE}" ]; then note "Original values: ${BACKUP_FILE}"; fi
}

create_backup() {
  local key temporary
  if [ -e "${BACKUP_FILE}" ]; then
    note "Original value backup retained: ${BACKUP_FILE}"
    return
  fi
  if [ "${DRY_RUN}" -eq 1 ]; then
    note "Dry run: would back up the current values to ${BACKUP_FILE}"
    return
  fi
  umask 077
  mkdir -p "${BACKUP_DIR}" || die "Could not create ${BACKUP_DIR}"
  temporary="${BACKUP_FILE}.tmp.$$"
  for key in "${KEYS[@]}"; do
    printf '%s\t%s\n' "${key}" "$(current_value "${key}")"
  done > "${temporary}" || { rm -f "${temporary}"; die "Could not write the backup"; }
  mv "${temporary}" "${BACKUP_FILE}" || die "Could not finalize the backup"
  note "Original values backed up: ${BACKUP_FILE}"
}

enable() {
  local i
  if matches; then
    note "Key repeat already matches Omarchy (40/s after 250 ms)."
    return
  fi
  status
  confirm "Set macOS key repeat to Omarchy's speed?" || die "Key repeat change declined."
  create_backup
  for i in "${!KEYS[@]}"; do
    if [ "${DRY_RUN}" -eq 1 ]; then
      note "Dry run: would run defaults write ${DOMAIN} ${KEYS[$i]} -int ${VALUES[$i]}"
    else
      defaults write "${DOMAIN}" "${KEYS[$i]}" -int "${VALUES[$i]}" || die "Could not set ${KEYS[$i]}"
    fi
  done
  [ "${DRY_RUN}" -eq 1 ] || { matches || die "Key repeat verification failed."; }
  note "Log out and back in for the new speed to reach every app."
}

restore() {
  local key value
  [ -r "${BACKUP_FILE}" ] || die "No backup to restore: ${BACKUP_FILE}"
  confirm "Restore the original key repeat values?" || die "Restore declined."
  while IFS=$'\t' read -r key value; do
    case "${key}" in KeyRepeat|InitialKeyRepeat) ;; *) die "Unexpected key in backup: ${key}" ;; esac
    if [ "${DRY_RUN}" -eq 1 ]; then
      note "Dry run: would restore ${key} to ${value:-unset}"
    elif [ -z "${value}" ]; then
      defaults delete "${DOMAIN}" "${key}" 2>/dev/null || true
    else
      case "${value}" in *[!0-9]*) die "Unexpected value in backup for ${key}" ;; esac
      defaults write "${DOMAIN}" "${key}" -int "${value}" || die "Could not restore ${key}"
    fi
  done < "${BACKUP_FILE}"
  note "Log out and back in for the restored speed to reach every app."
}

case "${COMMAND}" in
  enable) enable ;;
  status) status ;;
  restore) restore ;;
esac
