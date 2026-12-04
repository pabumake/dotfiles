#!/bin/bash
# Merge the managed Claude Code settings into ~/.claude/settings.json.
# settings.json also holds machine state that Claude Code writes itself
# (plugins, permissions, model settings), so it is merged, never stowed.

set -u

COMMAND="${1:-status}"
if [ "$#" -gt 0 ]; then shift; fi

DRY_RUN=0
SETTINGS="${CLAUDE_CONFIG_DIR:-${HOME}/.claude}/settings.json"
MANAGED='{"statusLine":{"type":"command","command":"~/.claude/statusline.sh","refreshInterval":60}}'

usage() {
  cat <<'USAGE'
Usage: claude-settings.sh [apply|status] [--dry-run]

Commands:
  apply   Merge the managed keys (statusLine) into ~/.claude/settings.json,
          keeping every other key
  status  Report whether the managed keys are current

Options:
  --dry-run  Print planned changes without applying them
  --help     Show this help
USAGE
}

die() { printf 'ERROR: %s\n' "$1" >&2; exit 1; }
note() { printf '    %s\n' "$1"; }

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --help|-h) usage; exit 0 ;;
    *) die "Unknown option: $1" ;;
  esac
  shift
done

command -v jq >/dev/null 2>&1 || die "jq is required"

current() { [ -f "${SETTINGS}" ] && cat "${SETTINGS}" || printf '{}'; }

is_current() {
  current | jq -e --argjson m "${MANAGED}" '.statusLine == $m.statusLine' >/dev/null 2>&1
}

case "${COMMAND}" in
  status)
    if is_current; then note "Claude Code settings are current: ${SETTINGS}"
    else note "Claude Code settings differ from the managed keys: ${SETTINGS}"; exit 1; fi
    ;;
  apply)
    if is_current; then
      note "Claude Code settings are current: ${SETTINGS}"
      exit 0
    fi
    if [ "${DRY_RUN}" -eq 1 ]; then
      note "Dry run: would merge statusLine into ${SETTINGS}"
      exit 0
    fi
    [ -f "${SETTINGS}" ] && ! jq empty "${SETTINGS}" 2>/dev/null && die "Not valid JSON: ${SETTINGS}"
    mkdir -p "$(dirname "${SETTINGS}")" || die "Could not create $(dirname "${SETTINGS}")"
    tmp="$(mktemp "${SETTINGS}.XXXXXX")" || die "Could not create a temporary file"
    if current | jq --argjson m "${MANAGED}" '. * $m' >"${tmp}"; then
      [ -f "${SETTINGS}" ] && cp -p "${SETTINGS}" "${SETTINGS}.bak"
      mv "${tmp}" "${SETTINGS}" || die "Could not write ${SETTINGS}"
      note "Merged statusLine into ${SETTINGS}"
    else
      rm -f "${tmp}"
      die "Could not merge settings"
    fi
    ;;
  *) usage; exit 1 ;;
esac
