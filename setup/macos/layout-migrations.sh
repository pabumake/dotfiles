#!/bin/bash
# Apply the repository's macOS layout migrations in order.
#
# The repository declares its layout version in setup/layout-version. This
# machine records the version it has applied in
# ${XDG_STATE_HOME:-~/.local/state}/pabu-dotfiles/layout-version; a missing file
# means version 0. setup/macos/migrations/NNNN-name.sh moves a machine from
# version NNNN-1 to NNNN. The version is written only after a migration succeeds.
set -u

REPO_DIR="$(cd "$(dirname "$0")/../.." && pwd -P)"
DRY_RUN=0
ASSUME_YES=0
PLAN_OUT=""

usage() {
  cat <<'USAGE'
Usage: layout-migrations.sh [--dry-run] [--yes] [--repo-dir PATH] [--plan-out FILE]

Apply every macOS layout migration above this machine's recorded version.

  --dry-run        Report each planned change; change nothing
  --yes            Apply without asking
  --repo-dir PATH  Repository checkout (default: this script's checkout)
  --plan-out FILE  In a dry run, write the paths that would be relinked
USAGE
}

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
note() { printf '    %s\n' "$*"; }

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --yes) ASSUME_YES=1 ;;
    --repo-dir) shift; [ "$#" -gt 0 ] || die "--repo-dir requires a path"; REPO_DIR="$1" ;;
    --plan-out) shift; [ "$#" -gt 0 ] || die "--plan-out requires a file"; PLAN_OUT="$1" ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; die "Unknown option: $1" ;;
  esac
  shift
done

read_version() {
  local value
  value="$(tr -d '[:space:]' < "$1")" || return 1
  case "${value}" in ""|*[!0-9]*) die "$2 is not a whole number: $1" ;; esac
  printf '%s\n' "$((10#${value}))"
}

[ -f "${REPO_DIR}/setup/layout-version" ] || die "Missing ${REPO_DIR}/setup/layout-version"
TARGET="$(read_version "${REPO_DIR}/setup/layout-version" "The repository layout version")" || exit 1
STATE_DIR="${XDG_STATE_HOME:-${HOME}/.local/state}/pabu-dotfiles"
STATE_FILE="${STATE_DIR}/layout-version"
CURRENT=0
if [ -f "${STATE_FILE}" ]; then
  CURRENT="$(read_version "${STATE_FILE}" "The recorded layout version")" || exit 1
fi
note "Layout version: machine ${CURRENT}, repository ${TARGET}"
[ "${CURRENT}" -le "${TARGET}" ] || \
  die "This machine is at layout version ${CURRENT}, but the checkout is at ${TARGET}. Update the checkout; downgrades are not supported."

# Find every script before running any, so a gap stops before changes.
SCRIPTS=()
version=$((CURRENT + 1))
while [ "${version}" -le "${TARGET}" ]; do
  matches=()
  for candidate in "${REPO_DIR}/setup/macos/migrations/$(printf '%04d' "${version}")"-*.sh; do
    [ -f "${candidate}" ] && matches+=("${candidate}")
  done
  [ "${#matches[@]}" -eq 1 ] || \
    die "Expected one migration for layout version ${version} in setup/macos/migrations, found ${#matches[@]}."
  SCRIPTS+=("${matches[0]}")
  version=$((version + 1))
done

[ -z "${PLAN_OUT}" ] || : > "${PLAN_OUT}" || die "Could not write ${PLAN_OUT}"
version="${CURRENT}"
for script in ${SCRIPTS[@]+"${SCRIPTS[@]}"}; do
  version=$((version + 1))
  args=(--repo-dir "${REPO_DIR}")
  [ "${DRY_RUN}" -eq 0 ] || args+=(--dry-run)
  [ "${ASSUME_YES}" -eq 0 ] || args+=(--yes)
  [ -z "${PLAN_OUT}" ] || args+=(--plan-out "${PLAN_OUT}")
  /bin/bash "${script}" "${args[@]}" || die "Layout migration $(basename "${script}") failed; the recorded version stays at $((version - 1))."
  if [ "${DRY_RUN}" -eq 0 ]; then
    mkdir -p "${STATE_DIR}" || die "Could not create ${STATE_DIR}"
    printf '%s\n' "${version}" > "${STATE_FILE}.tmp.$$" && mv "${STATE_FILE}.tmp.$$" "${STATE_FILE}" || \
      die "Could not record layout version ${version}"
    note "Layout version ${version} recorded in ${STATE_FILE}"
  fi
done
[ "${DRY_RUN}" -eq 0 ] || [ "${#SCRIPTS[@]}" -eq 0 ] || note "Dry run: layout version unchanged."
