#!/bin/bash
# Match macOS key repeat to Omarchy's Hyprland defaults: 40 repeats per second
# after a 250 ms delay. macOS counts both in 15 ms steps, so the closest values
# are KeyRepeat 2 (30 ms, about 33 per second) and InitialKeyRepeat 17 (255 ms).
#
# AppKit apps that take text input, such as Herdr, open the accent picker when a
# letter key is held instead of repeating it. Turning off press-and-hold for
# those apps lets every key repeat at the same speed.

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
HOLD_KEY="ApplePressAndHoldEnabled"
HOLD_DOMAINS=(dev.herdr.app)
HOLD_BACKUP_FILE="${BACKUP_DIR}/press-and-hold.tsv"

usage() {
  cat <<'USAGE'
Usage: key-repeat.sh [enable|status|restore] [--yes] [--dry-run]

Commands:
  enable   Back up the current values, set Omarchy's speed, and turn off
           press-and-hold in Herdr so held letter keys repeat
  status   Report the current and managed values
  restore  Restore the values saved by the first enable

Options:
  --yes      Skip confirmation for enable or restore
  --dry-run  Print planned changes without applying them
  --help     Show this help

Log out and back in for the new speed to reach every app. Quit and reopen
Herdr after a press-and-hold change.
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

# Prints 1 or 0, or nothing when the app has no setting (press-and-hold on).
hold_value() {
  local value
  value="$(defaults read "$1" "${HOLD_KEY}" 2>/dev/null)" || return 0
  case "${value}" in 1|true|YES) printf '1' ;; 0|false|NO) printf '0' ;; esac
}

repeat_matches() {
  local i
  for i in "${!KEYS[@]}"; do
    [ "$(current_value "${KEYS[$i]}")" = "${VALUES[$i]}" ] || return 1
  done
}

hold_matches() {
  local domain
  for domain in "${HOLD_DOMAINS[@]}"; do
    [ "$(hold_value "${domain}")" = 0 ] || return 1
  done
}

status() {
  local i value domain
  for i in "${!KEYS[@]}"; do
    value="$(current_value "${KEYS[$i]}")"
    note "${KEYS[$i]}: ${value:-unset (macOS default)}; managed value ${VALUES[$i]}"
  done
  for domain in "${HOLD_DOMAINS[@]}"; do
    value="$(hold_value "${domain}")"
    note "${domain} ${HOLD_KEY}: ${value:-unset (press-and-hold on)}; managed value 0"
  done
  if [ -r "${BACKUP_FILE}" ]; then note "Original values: ${BACKUP_FILE}"; fi
  if [ -r "${HOLD_BACKUP_FILE}" ]; then note "Original press-and-hold values: ${HOLD_BACKUP_FILE}"; fi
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

create_hold_backup() {
  local domain temporary
  if [ -e "${HOLD_BACKUP_FILE}" ]; then
    note "Original press-and-hold backup retained: ${HOLD_BACKUP_FILE}"
    return
  fi
  if [ "${DRY_RUN}" -eq 1 ]; then
    note "Dry run: would back up the current press-and-hold values to ${HOLD_BACKUP_FILE}"
    return
  fi
  umask 077
  mkdir -p "${BACKUP_DIR}" || die "Could not create ${BACKUP_DIR}"
  temporary="${HOLD_BACKUP_FILE}.tmp.$$"
  for domain in "${HOLD_DOMAINS[@]}"; do
    printf '%s\t%s\n' "${domain}" "$(hold_value "${domain}")"
  done > "${temporary}" || { rm -f "${temporary}"; die "Could not write the press-and-hold backup"; }
  mv "${temporary}" "${HOLD_BACKUP_FILE}" || die "Could not finalize the press-and-hold backup"
  note "Original press-and-hold values backed up: ${HOLD_BACKUP_FILE}"
}

enable() {
  local i domain
  if repeat_matches && hold_matches; then
    note "Key repeat already matches Omarchy (40/s after 250 ms); held keys repeat in ${HOLD_DOMAINS[*]}."
    return
  fi
  status
  confirm "Set macOS key repeat to Omarchy's speed and turn off press-and-hold in ${HOLD_DOMAINS[*]}?" \
    || die "Key repeat change declined."
  if ! repeat_matches; then
    create_backup
    for i in "${!KEYS[@]}"; do
      if [ "${DRY_RUN}" -eq 1 ]; then
        note "Dry run: would run defaults write ${DOMAIN} ${KEYS[$i]} -int ${VALUES[$i]}"
      else
        defaults write "${DOMAIN}" "${KEYS[$i]}" -int "${VALUES[$i]}" || die "Could not set ${KEYS[$i]}"
      fi
    done
    note "Log out and back in for the new speed to reach every app."
  fi
  if ! hold_matches; then
    create_hold_backup
    for domain in "${HOLD_DOMAINS[@]}"; do
      if [ "${DRY_RUN}" -eq 1 ]; then
        note "Dry run: would run defaults write ${domain} ${HOLD_KEY} -bool false"
      else
        defaults write "${domain}" "${HOLD_KEY}" -bool false || die "Could not set ${HOLD_KEY} for ${domain}"
      fi
    done
    note "Quit and reopen ${HOLD_DOMAINS[*]} so held letter keys repeat."
  fi
  [ "${DRY_RUN}" -eq 1 ] || { repeat_matches && hold_matches; } || die "Key repeat verification failed."
}

known_hold_domain() {
  local domain
  for domain in "${HOLD_DOMAINS[@]}"; do [ "$1" = "${domain}" ] && return 0; done
  return 1
}

restore_hold() {
  local domain value
  while IFS=$'\t' read -r domain value; do
    known_hold_domain "${domain}" || die "Unexpected app in press-and-hold backup: ${domain}"
    if [ "${DRY_RUN}" -eq 1 ]; then
      note "Dry run: would restore ${domain} ${HOLD_KEY} to ${value:-unset}"
    elif [ -z "${value}" ]; then
      defaults delete "${domain}" "${HOLD_KEY}" 2>/dev/null || true
    else
      case "${value}" in 0) value=false ;; 1) value=true ;; *) die "Unexpected value in backup for ${domain}" ;; esac
      defaults write "${domain}" "${HOLD_KEY}" -bool "${value}" || die "Could not restore ${HOLD_KEY} for ${domain}"
    fi
  done < "${HOLD_BACKUP_FILE}"
  note "Quit and reopen ${HOLD_DOMAINS[*]} for the restored press-and-hold setting."
}

restore() {
  local key value
  [ -r "${BACKUP_FILE}" ] || [ -r "${HOLD_BACKUP_FILE}" ] || die "No backup to restore in ${BACKUP_DIR}"
  confirm "Restore the original key repeat values?" || die "Restore declined."
  [ -r "${HOLD_BACKUP_FILE}" ] && restore_hold
  [ -r "${BACKUP_FILE}" ] || return 0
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
