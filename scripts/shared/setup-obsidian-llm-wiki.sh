#!/bin/bash
# Shared entry point for macOS and Omarchy; never installs tools ad hoc.
set -euo pipefail
command -v python3 >/dev/null || { echo 'Python 3 is required.' >&2; exit 1; }
exec python3 -B "$(cd "$(dirname "$0")/../../setup/shared" && pwd)/obsidian_llm_wiki.py" "$@"
