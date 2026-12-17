#!/bin/bash
# Configure only Obsidian's Unix socket; keep setup reproducible in dotfiles.
set -euo pipefail
exec python3 -B "$(cd "$(dirname "$0")/../../setup/macos" && pwd)/obsidian_agent_access.py" "$@"
