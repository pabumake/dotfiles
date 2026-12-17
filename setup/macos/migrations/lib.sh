# Engine for macOS layout migrations. Source it, then call layout_parse_args,
# layout_move for each moved package path, layout_link for each managed link
# to a moved file, and layout_run.
#
# A migration replaces only symlinks in $HOME whose target resolves into one of
# the old package paths it declares. Regular files, directories, and links to
# anything else are left alone and reported. Every replaced link is backed up
# first. Written for the Bash 3.2 that ships with macOS.

LAYOUT_DRY_RUN=0
LAYOUT_YES=0
LAYOUT_PLAN_OUT=""
LAYOUT_REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd -P)"

MOVE_OLD=()     # repo-relative old path
MOVE_NEW=()     # repo-relative new path
MOVE_TARGET=()  # home-relative folder that the new path links into, or empty
LINK_OLD=()     # repo-relative old path of a file that one managed link uses
LINK_NEW=()     # repo-relative new path of that file
LINK_HOME=()    # home-relative path of the managed link

CARRY_SRC=(); CARRY_DST=()
RELINK_PATH=(); RELINK_OLD=(); RELINK_NEW=()
KEPT=(); ERRORS=()
SEEN=$'\n'
PLANNED=$'\n'
FOLDERS=$'\n'

layout_usage() {
  cat <<USAGE
Usage: $(basename "$0") [--dry-run] [--yes] [--repo-dir PATH] [--plan-out FILE]

Layout migration ${LAYOUT_LABEL}: relink Stow symlinks in \$HOME that point into
old package paths of this repository.

  --dry-run        Report every planned change; change nothing
  --yes            Apply without asking
  --repo-dir PATH  Repository checkout (default: this script's checkout)
  --plan-out FILE  In a dry run, append each path that would be relinked
USAGE
}

layout_die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
layout_note() { printf '    Layout %s: %s\n' "${LAYOUT_LABEL}" "$*"; }

layout_parse_args() {
  while [ "$#" -gt 0 ]; do
    case "$1" in
      --dry-run) LAYOUT_DRY_RUN=1 ;;
      --yes) LAYOUT_YES=1 ;;
      --repo-dir) shift; [ "$#" -gt 0 ] || layout_die "--repo-dir requires a path"; LAYOUT_REPO="$1" ;;
      --plan-out) shift; [ "$#" -gt 0 ] || layout_die "--plan-out requires a file"; LAYOUT_PLAN_OUT="$1" ;;
      -h|--help) layout_usage; exit 0 ;;
      *) layout_usage >&2; layout_die "Unknown option: $1" ;;
    esac
    shift
  done
  LAYOUT_REPO="$(cd "${LAYOUT_REPO}" 2>/dev/null && pwd -P)" || layout_die "Repository not found"
}

# layout_move OLD NEW [TARGET]: repository path OLD moved to NEW. Files under
# NEW link into $HOME/TARGET at the same relative path; by default TARGET is
# $HOME itself, as for an ordinary Stow package.
layout_move() {
  MOVE_OLD+=("$1")
  MOVE_NEW+=("$2")
  MOVE_TARGET+=("${3:-}")
}

# layout_link OLD NEW LINK: repository file OLD moved to NEW, and bootstrap
# manages one link to it at $HOME/LINK (not through Stow). Only that link is
# relinked; it keeps its absolute or relative form. Nothing else under the
# folder of OLD is scanned.
layout_link() {
  LINK_OLD+=("$1")
  LINK_NEW+=("$2")
  LINK_HOME+=("$3")
}

# Collapse //, . and .. in an absolute path without touching the file system.
layout_normalize() {
  local part out="" IFS=/
  set -f
  for part in $1; do
    case "${part}" in
      ""|.) ;;
      ..) out="${out%/*}" ;;
      *) out="${out}/${part}" ;;
    esac
  done
  printf '%s\n' "${out:-/}"
}

# Resolve symlinked parent directories; never follow the last component.
layout_physical() {
  local path head rest phys
  path="$(layout_normalize "$1")"
  [ "${path}" != / ] || { printf '/\n'; return 0; }
  head="${path%/*}"; [ -n "${head}" ] || head=/
  rest="/${path##*/}"
  while [ "${head}" != / ] && [ ! -d "${head}" ]; do
    rest="/${head##*/}${rest}"
    head="${head%/*}"; [ -n "${head}" ] || head=/
  done
  phys="$(CDPATH='' cd -P -- "${head}" 2>/dev/null && pwd -P)" || return 1
  layout_normalize "${phys}${rest}"
}

# Relative path from directory $1 to path $2, both absolute and normalized.
layout_relpath() {
  local common="$1" up="" rest
  while [ "${common}" != / ]; do
    case "$2/" in "${common}"/*) break ;; esac
    common="${common%/*}"; [ -n "${common}" ] || common=/
    up="../${up}"
  done
  if [ "${common}" = / ]; then rest="${2#/}"; else rest="${2#"${common}"/}"; fi
  printf '%s\n' "${up}${rest}"
}

layout_within() {
  case "$1" in "$2"|"$2"/*) return 0 ;; esac
  return 1
}

# Print the new path for an absolute path inside an old package path; the
# longest matching old path wins.
layout_map_old() {
  local index best=-1 best_length=0 prefix
  for ((index = 0; index < ${#MOVE_OLD[@]}; index++)); do
    prefix="${LAYOUT_REPO}/${MOVE_OLD[${index}]}"
    if layout_within "$1" "${prefix}" && [ "${#prefix}" -gt "${best_length}" ]; then
      best="${index}"; best_length="${#prefix}"
    fi
  done
  [ "${best}" -ge 0 ] || return 1
  printf '%s\n' "${LAYOUT_REPO}/${MOVE_NEW[${best}]}${1#"${LAYOUT_REPO}/${MOVE_OLD[${best}]}"}"
}

layout_in_new() {
  local index
  for ((index = 0; index < ${#MOVE_NEW[@]}; index++)); do
    layout_within "$1" "${LAYOUT_REPO}/${MOVE_NEW[${index}]}" && return 0
  done
  return 1
}

layout_show() {
  case "$1" in "${HOME}"/*) printf '~/%s\n' "${1#"${HOME}"/}" ;; *) printf '%s\n' "$1" ;; esac
}

layout_old_roots() {
  local index root roots=$'\n'
  for ((index = 0; index < ${#MOVE_OLD[@]}; index++)); do
    root="${MOVE_OLD[${index}]%%/*}"
    case "${roots}" in *$'\n'"${root}"$'\n'*) ;; *) roots="${roots}${root}"$'\n'; printf '%s\n' "${root}" ;; esac
  done
}

# Stow's default ignore list, applied to a package-relative path.
layout_ignored() {
  case "/$1" in
    /README.*|/LICENSE.*|/COPYING) return 0 ;;
    */.git|*/.git/*|*/.gitignore|*/.gitmodules|*~|*/.#*|*/\#*\#) return 0 ;;
  esac
  return 1
}

# layout_classify LINK [quiet]: plan LINK; with "quiet", ignore links that do
# not point into an old package path.
layout_classify() {
  local link="$1" quiet="${2:-}" raw parent dest mapped
  raw="$(readlink "${link}")" || { ERRORS+=("Could not read $(layout_show "${link}")"); return; }
  parent="$(CDPATH='' cd -P -- "$(dirname "${link}")" && pwd -P)" || {
    ERRORS+=("Could not resolve the folder of $(layout_show "${link}")"); return; }
  case "${raw}" in
    /*) dest="$(layout_physical "${raw}")" ;;
    *) dest="$(layout_physical "${parent}/${raw}")" ;;
  esac
  if ! mapped="$(layout_map_old "${dest}")"; then
    [ -z "${quiet}" ] || return 0
    layout_in_new "${dest}" || KEPT+=("$(layout_show "${link}"): points outside the old package paths: ${raw}")
    return
  fi
  if [ ! -e "${mapped}" ] && [ ! -L "${mapped}" ]; then
    case "${PLANNED}" in
      *$'\n'"${mapped}"$'\n'*) ;;
      *)
        ERRORS+=("$(layout_show "${link}") points into an old package path, but its new source ${mapped} is missing. Restore that file in the checkout, then rerun.")
        return ;;
    esac
  fi
  RELINK_PATH+=("${link}")
  RELINK_OLD+=("${raw}")
  RELINK_NEW+=("$(layout_relpath "${parent}" "${mapped}")")
}

layout_plan() {
  local index root source destination scan file inside relative target part parts last
  for ((index = 0; index < ${#MOVE_NEW[@]}; index++)); do
    [ -e "${LAYOUT_REPO}/${MOVE_NEW[${index}]}" ] || \
      ERRORS+=("${MOVE_NEW[${index}]} is missing. Check out a commit at layout version ${LAYOUT_LABEL} or newer, then rerun.")
  done
  for ((index = 0; index < ${#LINK_NEW[@]}; index++)); do
    [ -e "${LAYOUT_REPO}/${LINK_NEW[${index}]}" ] || \
      ERRORS+=("${LINK_NEW[${index}]} is missing. Check out a commit at layout version ${LAYOUT_LABEL} or newer, then rerun.")
  done
  [ "${#ERRORS[@]}" -eq 0 ] || return 0

  for ((index = 0; index < ${#LINK_HOME[@]}; index++)); do
    layout_plan_link "${index}"
  done

  # Files that Git left in old package folders: ignored runtime state that an
  # application wrote through a folded directory link.
  while IFS= read -r root; do
    [ -d "${LAYOUT_REPO}/${root}" ] && [ ! -L "${LAYOUT_REPO}/${root}" ] || continue
    while IFS= read -r source; do
      if ! destination="$(layout_map_old "${source}")"; then
        ERRORS+=("${source#"${LAYOUT_REPO}"/} is in an old package folder that this migration does not move. Move or delete it, then rerun.")
      elif [ ! -L "${source}" ] && [ ! -f "${source}" ]; then
        KEPT+=("${source#"${LAYOUT_REPO}"/}: not a regular file (a runtime socket?); delete it once the application that made it has quit")
      elif [ -e "${destination}" ] || [ -L "${destination}" ]; then
        ERRORS+=("Both ${source#"${LAYOUT_REPO}"/} and ${destination#"${LAYOUT_REPO}"/} exist. Keep one of them, then rerun.")
      else
        CARRY_SRC+=("${source}"); CARRY_DST+=("${destination}")
        PLANNED="${PLANNED}${destination}"$'\n'
      fi
    done < <(find "${LAYOUT_REPO}/${root}" ! -type d -print | LC_ALL=C sort)
  done < <(layout_old_roots)

  for ((index = 0; index < ${#MOVE_NEW[@]}; index++)); do
    scan="${LAYOUT_REPO}/${MOVE_NEW[${index}]}"
    while IFS= read -r file; do
      inside="${file#"${scan}"/}"
      layout_ignored "${inside}" && continue
      relative="${MOVE_TARGET[${index}]:+${MOVE_TARGET[${index}]}/}${inside}"
      target="${HOME}"
      IFS=/ read -r -a parts <<< "${relative}"
      last=$((${#parts[@]} - 1))
      for ((part = 0; part <= last; part++)); do
        target="${target}/${parts[${part}]}"
        if [ -L "${target}" ]; then
          case "${SEEN}" in *$'\n'"${target}"$'\n'*) ;; *)
            SEEN="${SEEN}${target}"$'\n'
            layout_classify "${target}" ;;
          esac
          break
        fi
        [ -e "${target}" ] || break
        if [ "${part}" -eq "${last}" ] || [ ! -d "${target}" ]; then
          case "${SEEN}" in *$'\n'"${target}"$'\n'*) ;; *)
            SEEN="${SEEN}${target}"$'\n'
            KEPT+=("$(layout_show "${target}"): not a symlink; Stow decides whether it conflicts") ;;
          esac
          break
        fi
        case "${FOLDERS}" in *$'\n'"${target}"$'\n'*) ;; *) FOLDERS="${FOLDERS}${target}"$'\n' ;; esac
      done
    done < <(find "${scan}" \( -type f -o -type l \) -print | LC_ALL=C sort)
  done

  # A link whose source the checkout no longer has is not on any path above.
  # Look at every link in the folders passed through, but act only on links
  # into the old package paths.
  while IFS= read -r target; do
    [ -n "${target}" ] || continue
    for file in "${target}"/* "${target}"/.[!.]* "${target}"/..?*; do
      [ -L "${file}" ] || continue
      case "${SEEN}" in *$'\n'"${file}"$'\n'*) continue ;; esac
      SEEN="${SEEN}${file}"$'\n'
      layout_classify "${file}" quiet
    done
  done <<< "${FOLDERS}"
}

# layout_plan_link INDEX: plan the managed link that layout_link declared.
layout_plan_link() {
  local old="${LAYOUT_REPO}/${LINK_OLD[$1]}" new="${LAYOUT_REPO}/${LINK_NEW[$1]}"
  local link="${HOME}/${LINK_HOME[$1]}" raw parent dest mapped
  case "${SEEN}" in *$'\n'"${link}"$'\n'*) return 0 ;; esac
  SEEN="${SEEN}${link}"$'\n'
  if [ ! -L "${link}" ]; then
    [ ! -e "${link}" ] || KEPT+=("$(layout_show "${link}"): not a symlink; bootstrap reports it")
    return 0
  fi
  raw="$(readlink "${link}")" || { ERRORS+=("Could not read $(layout_show "${link}")"); return 0; }
  parent="$(CDPATH='' cd -P -- "$(dirname "${link}")" && pwd -P)" || {
    ERRORS+=("Could not resolve the folder of $(layout_show "${link}")"); return 0; }
  case "${raw}" in
    /*) dest="$(layout_physical "${raw}")" ;;
    *) dest="$(layout_physical "${parent}/${raw}")" ;;
  esac
  if layout_within "${dest}" "${new}"; then
    return 0
  fi
  if ! layout_within "${dest}" "${old}"; then
    KEPT+=("$(layout_show "${link}"): points outside the old paths: ${raw}")
    return 0
  fi
  mapped="${new}${dest#"${old}"}"
  if [ ! -e "${mapped}" ]; then
    ERRORS+=("$(layout_show "${link}") points into an old path, but its new source ${mapped} is missing. Restore that file in the checkout, then rerun.")
    return 0
  fi
  RELINK_PATH+=("${link}")
  RELINK_OLD+=("${raw}")
  case "${raw}" in
    /*) RELINK_NEW+=("${mapped}") ;;
    *) RELINK_NEW+=("$(layout_relpath "${parent}" "${mapped}")") ;;
  esac
}

layout_report() {
  local index
  for ((index = 0; index < ${#CARRY_SRC[@]}; index++)); do
    layout_note "move leftover ${CARRY_SRC[${index}]#"${LAYOUT_REPO}"/} -> ${CARRY_DST[${index}]#"${LAYOUT_REPO}"/}"
  done
  for ((index = 0; index < ${#RELINK_PATH[@]}; index++)); do
    layout_note "relink $(layout_show "${RELINK_PATH[${index}]}") -> ${RELINK_NEW[${index}]} (was ${RELINK_OLD[${index}]})"
  done
  for ((index = 0; index < ${#KEPT[@]}; index++)); do layout_note "leave ${KEPT[${index}]}"; done
  for ((index = 0; index < ${#ERRORS[@]}; index++)); do layout_note "STOP: ${ERRORS[${index}]}"; done
  if [ "${#CARRY_SRC[@]}" -eq 0 ] && [ "${#RELINK_PATH[@]}" -eq 0 ] && [ "${#ERRORS[@]}" -eq 0 ]; then
    layout_note "nothing to change"
  fi
}

layout_confirm() {
  local answer
  [ "${LAYOUT_YES}" -eq 0 ] || return 0
  [ -r /dev/tty ] || layout_die "Confirmation requires a terminal. Rerun interactively or pass --yes."
  printf 'Apply layout migration %s? [y/N] ' "${LAYOUT_LABEL}" > /dev/tty
  IFS= read -r answer < /dev/tty || return 1
  case "${answer}" in y|Y|yes|YES|Yes) return 0 ;; esac
  return 1
}

layout_apply() {
  local index root backup base stamp counter=0 link saved temporary
  for ((index = 0; index < ${#CARRY_SRC[@]}; index++)); do
    if [ -e "${CARRY_DST[${index}]}" ] || [ -L "${CARRY_DST[${index}]}" ]; then
      layout_die "${CARRY_DST[${index}]} appeared during the migration; nothing more changed."
    fi
    mkdir -p "$(dirname "${CARRY_DST[${index}]}")" || layout_die "Could not create $(dirname "${CARRY_DST[${index}]}")"
    mv "${CARRY_SRC[${index}]}" "${CARRY_DST[${index}]}" || layout_die "Could not move ${CARRY_SRC[${index}]}"
  done
  while IFS= read -r root; do
    [ -d "${LAYOUT_REPO}/${root}" ] && [ ! -L "${LAYOUT_REPO}/${root}" ] || continue
    find "${LAYOUT_REPO}/${root}" -depth -type d -empty -exec rmdir {} \; || \
      layout_die "Could not remove empty folders under ${root}"
  done < <(layout_old_roots)

  [ "${#RELINK_PATH[@]}" -gt 0 ] || return 0
  base="${XDG_STATE_HOME:-${HOME}/.local/state}/pabu-dotfiles/backups"
  stamp="$(date +%Y%m%d-%H%M%S)"
  backup="${base}/layout-${LAYOUT_LABEL}-${stamp}"
  while [ -e "${backup}" ]; do counter=$((counter + 1)); backup="${base}/layout-${LAYOUT_LABEL}-${stamp}-${counter}"; done
  mkdir -p "${backup}" || layout_die "Could not create ${backup}"
  : > "${backup}/manifest.txt"
  layout_note "backups in ${backup}"
  for ((index = 0; index < ${#RELINK_PATH[@]}; index++)); do
    link="${RELINK_PATH[${index}]}"
    [ "$(readlink "${link}")" = "${RELINK_OLD[${index}]}" ] || \
      layout_die "${link} changed during the migration; rerun to plan again."
    saved="${backup}/${link#"${HOME}"/}"
    mkdir -p "$(dirname "${saved}")" || layout_die "Could not create the backup for ${link}"
    ln -s "${RELINK_OLD[${index}]}" "${saved}" || layout_die "Could not back up ${link}"
    printf '%s -> %s => %s\n' "${link}" "${RELINK_OLD[${index}]}" "${RELINK_NEW[${index}]}" >> "${backup}/manifest.txt"
    rm "${link}" || layout_die "Could not replace ${link}"
    if ! ln -s "${RELINK_NEW[${index}]}" "${link}"; then
      ln -s "${RELINK_OLD[${index}]}" "${link}"
      layout_die "Could not relink ${link}; the old link was restored."
    fi
  done
}

layout_run() {
  local index
  layout_plan
  layout_report
  [ "${#ERRORS[@]}" -eq 0 ] || layout_die "Layout migration ${LAYOUT_LABEL} stopped before any change."
  if [ "${LAYOUT_DRY_RUN}" -eq 1 ]; then
    if [ -n "${LAYOUT_PLAN_OUT}" ]; then
      for ((index = 0; index < ${#RELINK_PATH[@]}; index++)); do
        printf '%s\n' "${RELINK_PATH[${index}]}" >> "${LAYOUT_PLAN_OUT}"
      done
    fi
    [ "${#CARRY_SRC[@]}" -eq 0 ] && [ "${#RELINK_PATH[@]}" -eq 0 ] || layout_note "dry run; nothing changed"
    return 0
  fi
  [ "${#CARRY_SRC[@]}" -gt 0 ] || [ "${#RELINK_PATH[@]}" -gt 0 ] || return 0
  layout_confirm || layout_die "Layout migration ${LAYOUT_LABEL} declined; nothing changed."
  layout_apply
  layout_note "applied"
}
