#!/bin/bash
# Enable the custom Codex status line from shared/codex/.codex/statusline.py.
# config.toml also holds machine state that Codex writes itself (trusted hook
# hashes, model notices, projects), so it is edited in place, never stowed.

set -u

COMMAND="${1:-status}"
if [ "$#" -gt 0 ]; then shift; fi

DRY_RUN=0
CODEX_DIR="${CODEX_HOME:-${HOME}/.codex}"
CONFIG="${CODEX_DIR}/config.toml"
SERVER="pabu-statusline"
TOOL="statusline"
FEATURE="tui_extensions_statusline"
SCRIPT="${CODEX_DIR}/statusline.py"

usage() {
  cat <<'USAGE'
Usage: codex-settings.sh [apply|status] [--dry-run]

Commands:
  apply   Enable the experimental custom status line feature, register the
          pabu-statusline MCP server, and select it as the status line provider
  status  Report whether all three are in place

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

# Reads, checks or sets [tui] status_line_provider with Python's TOML parser.
provider() { # get | set
  python3 -I - "$1" "${CONFIG}" "${SERVER}" "${TOOL}" <<'PY'
import sys, tomllib, re, pathlib
action, path, server, tool = sys.argv[1:]
p = pathlib.Path(path)
src = p.read_text() if p.exists() else ""
want = {"server": server, "tool": tool}
current = tomllib.loads(src).get("tui", {}).get("status_line_provider")
if action == "get":
    sys.exit(0 if current == want else 1)
line = f'status_line_provider = {{ server = "{server}", tool = "{tool}" }}'
lines = src.splitlines(keepends=True)
start = next((i for i, l in enumerate(lines) if l.strip() == "[tui]"), None)
if start is None:
    src = src.rstrip("\n") + ("\n\n" if src else "") + "[tui]\n" + line + "\n"
else:
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"\s*\[", lines[i])), len(lines))
    key = next((i for i in range(start + 1, end) if re.match(r"\s*status_line_provider\s*=", lines[i])), None)
    if key is None:
        lines.insert(start + 1, line + "\n")
    else:
        lines[key] = line + "\n"
    src = "".join(lines)
tomllib.loads(src)  # refuse to write anything that no longer parses
p.write_text(src)
PY
}

feature_on() { codex features list 2>/dev/null | awk -v f="${FEATURE}" '$1 == f { print $NF }' | grep -qx true; }
server_on() { codex mcp get "${SERVER}" >/dev/null 2>&1; }

command -v codex >/dev/null 2>&1 || { note "Codex is not installed; status line setup skipped."; exit 0; }
command -v python3 >/dev/null 2>&1 || die "python3 is required"

case "${COMMAND}" in
  status)
    ok=0
    if feature_on; then note "Feature ${FEATURE}: enabled"; else note "Feature ${FEATURE}: disabled"; ok=1; fi
    if server_on; then note "MCP server ${SERVER}: registered"; else note "MCP server ${SERVER}: missing"; ok=1; fi
    if provider get; then note "Status line provider: ${SERVER}"; else note "Status line provider: not selected"; ok=1; fi
    exit "${ok}"
    ;;
  apply)
    [ -e "${SCRIPT}" ] || die "Status line script is missing (is the codex package stowed?): ${SCRIPT}"
    # Back up only when something will change, so reruns leave the tree alone.
    if [ "${DRY_RUN}" -eq 0 ] && [ -f "${CONFIG}" ] && ! { feature_on && server_on && provider get; }; then
      cp -p "${CONFIG}" "${CONFIG}.bak" || die "Could not back up ${CONFIG}"
    fi
    if feature_on; then note "Feature ${FEATURE} is enabled"
    elif [ "${DRY_RUN}" -eq 1 ]; then note "Dry run: would enable feature ${FEATURE}"
    else codex features enable "${FEATURE}" >/dev/null || die "Could not enable ${FEATURE}"; note "Enabled feature ${FEATURE}"; fi

    if server_on; then note "MCP server ${SERVER} is registered"
    elif [ "${DRY_RUN}" -eq 1 ]; then note "Dry run: would register MCP server ${SERVER}"
    else
      codex mcp add "${SERVER}" -- "$(command -v python3)" -u "${SCRIPT}" >/dev/null || die "Could not register ${SERVER}"
      note "Registered MCP server ${SERVER}"
    fi

    if provider get; then note "Status line provider is ${SERVER}"
    elif [ "${DRY_RUN}" -eq 1 ]; then note "Dry run: would select ${SERVER} as the status line provider"
    else provider set || die "Could not set the status line provider in ${CONFIG}"; note "Selected ${SERVER} as the status line provider"; fi
    ;;
  *) usage; exit 1 ;;
esac
