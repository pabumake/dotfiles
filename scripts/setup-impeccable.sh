#!/bin/bash

# Install the Impeccable design skill once in the shared skills directory and
# link it into Claude Code. Codex, OpenCode and Hermes read the shared copy.
set -euo pipefail

DRY_RUN=0
ASSUME_YES=0
UPGRADE=0
HOOKS=1
TRUST_HOOKS=0

usage() {
  cat <<'USAGE'
Usage: setup-impeccable.sh [options]

Install Impeccable (https://impeccable.style) for detected Codex, Claude Code,
OpenCode, or Hermes. One copy lives in ~/.agents/skills/impeccable;
~/.claude/skills/impeccable links to it.

  --dry-run       Show the plan without writes or network requests
  --yes           Accept the printed plan
  --upgrade       Reinstall the latest release over an existing copy
  --no-hooks      Install the skill without its design-check hooks
  --trust-hooks   Also trust the Codex hooks (otherwise approve them in /hooks)
  --help          Show this help
USAGE
}

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
note() { printf '    %s\n' "$*"; }
run() {
  if [ "$DRY_RUN" -eq 1 ]; then note "Would run: $*"; else "$@"; fi
}
confirm() {
  local answer
  [ "$ASSUME_YES" -eq 1 ] && return 0
  [ -r /dev/tty ] || die "Confirmation requires a terminal or --yes."
  printf '%s [y/N] ' "$1" > /dev/tty
  IFS= read -r answer < /dev/tty || return 1
  case "$answer" in y|Y|yes|YES|Yes) return 0 ;; *) return 1 ;; esac
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --yes) ASSUME_YES=1 ;;
    --upgrade) UPGRADE=1 ;;
    --no-hooks) HOOKS=0 ;;
    --trust-hooks) TRUST_HOOKS=1 ;;
    --help|-h) usage; exit 0 ;;
    *) die "Unknown option: $1" ;;
  esac
  shift
done

# Bootstrap runs in non-login Bash, which may not have the user's CLI paths.
find_tool() {
  local tool="$1" candidate
  if command -v "$tool" >/dev/null 2>&1; then command -v "$tool"; return; fi
  # Tests set IMPECCABLE_TOOL_DIRS to keep the machine's CLIs out of view.
  for candidate in "$HOME/.local/bin/$tool" "$HOME/.$tool/bin/$tool" \
    ${IMPECCABLE_TOOL_DIRS-/opt/homebrew/bin /usr/local/bin}; do
    case "$candidate" in */"$tool") ;; *) candidate="$candidate/$tool" ;; esac
    if [ -x "$candidate" ]; then printf '%s\n' "$candidate"; return; fi
  done
  return 1
}

codex_bin="$(find_tool codex || true)"
claude_bin="$(find_tool claude || true)"
opencode_bin="$(find_tool opencode || true)"
hermes_bin="$(find_tool hermes || true)"
if [ -z "$codex_bin$claude_bin$opencode_bin$hermes_bin" ]; then
  note "Impeccable skipped: no supported agent CLI is installed."
  exit 0
fi

npx_bin="$(find_tool npx || true)"
[ -n "$npx_bin" ] || die "Impeccable needs Node.js (npx was not found)."
PATH="${npx_bin%/*}:$PATH"
export PATH

SHARED_DIR="$HOME/.agents/skills/impeccable"
CLAUDE_SKILLS_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills"
CLAUDE_LINK="$CLAUDE_SKILLS_DIR/impeccable"
LINK_TARGET="$SHARED_DIR"
[ -n "${CLAUDE_CONFIG_DIR:-}" ] || LINK_TARGET="../../.agents/skills/impeccable"

note "Shared copy: $SHARED_DIR"
note "Codex: ${codex_bin:-not installed}"
note "Claude Code: ${claude_bin:-not installed}"
note "OpenCode: ${opencode_bin:-not installed}"
note "Hermes: ${hermes_bin:-not installed}"
note "Hooks: $([ "$HOOKS" -eq 1 ] && printf on || printf off)"

install_needed=0
if [ ! -f "$SHARED_DIR/SKILL.md" ] || [ "$UPGRADE" -eq 1 ]; then
  install_needed=1
  note "Will download Impeccable from npm and install it."
else
  note "Impeccable is installed; pass --upgrade to reinstall the latest release."
fi

if [ -n "$claude_bin" ] && [ -e "$CLAUDE_LINK" ] && [ ! -L "$CLAUDE_LINK" ] && \
  [ "$install_needed" -eq 0 ]; then
  note "Claude Code's separate copy will be replaced with a link."
fi

if [ "$DRY_RUN" -eq 0 ]; then
  confirm "Apply the Impeccable setup plan?" || { note "Impeccable setup skipped."; exit 0; }
fi

impeccable() {
  # The installer writes global installs relative to the working directory's home.
  (cd "$HOME" && run npx -y impeccable "$@")
}

if [ "$install_needed" -eq 1 ]; then
  force=()
  [ "$UPGRADE" -eq 0 ] || force=(--force)

  # The shared copy comes from the Codex provider. Its hooks go to
  # ~/.codex/hooks.json, so write them only when Codex is present.
  codex_args=(install --providers=codex --scope=global --yes ${force[@]+"${force[@]}"})
  if [ "$HOOKS" -eq 0 ] || [ -z "$codex_bin" ]; then
    codex_args+=(--no-hooks)
  elif [ "$TRUST_HOOKS" -eq 1 ]; then
    codex_args+=(--trust-hooks)
  fi
  impeccable "${codex_args[@]}"

  # The Claude provider adds Impeccable's subagents and Claude hooks. Remove the
  # link first so the installer cannot write Claude paths into the shared copy.
  if [ -n "$claude_bin" ]; then
    [ ! -L "$CLAUDE_LINK" ] || run rm "$CLAUDE_LINK"
    claude_args=(install --providers=claude --scope=global --yes --force)
    [ "$HOOKS" -eq 1 ] || claude_args+=(--no-hooks)
    impeccable "${claude_args[@]}"
  fi
fi

if [ -n "$claude_bin" ]; then
  if [ -L "$CLAUDE_LINK" ] && [ "$(readlink "$CLAUDE_LINK")" = "$LINK_TARGET" ]; then
    note "Claude Code link is current: $CLAUDE_LINK"
  else
    if [ -L "$CLAUDE_LINK" ]; then
      run rm "$CLAUDE_LINK"
    elif [ -e "$CLAUDE_LINK" ]; then
      # Only a copy the Impeccable installer wrote is replaced.
      grep -q '^name: impeccable$' "$CLAUDE_LINK/SKILL.md" 2>/dev/null || \
        die "Not an Impeccable install; left in place: $CLAUDE_LINK"
      run rm -rf "$CLAUDE_LINK"
    elif [ "$DRY_RUN" -eq 1 ] && [ "$install_needed" -eq 1 ]; then
      note "Would replace the Claude Code copy the installer writes."
    fi
    run mkdir -p "$CLAUDE_SKILLS_DIR"
    run ln -s "$LINK_TARGET" "$CLAUDE_LINK"
  fi
fi

# Impeccable asks whether to send anonymous usage data; keep it off.
if [ -x "$SHARED_DIR/scripts/impeccable" ] || [ "$DRY_RUN" -eq 1 ]; then
  run "$SHARED_DIR/scripts/impeccable" telemetry off
else
  die "Impeccable CLI missing; could not turn telemetry off: $SHARED_DIR/scripts/impeccable"
fi

[ -z "$hermes_bin" ] || note "Hermes reads ~/.agents/skills through skills.external_dirs (set by the skills phase)."
if [ -n "$codex_bin" ] && [ "$HOOKS" -eq 1 ] && [ "$TRUST_HOOKS" -eq 0 ] && [ "$install_needed" -eq 1 ]; then
  note "Codex: run /hooks once and approve Impeccable's two hooks."
fi
note "Start new agent sessions to load Impeccable."
