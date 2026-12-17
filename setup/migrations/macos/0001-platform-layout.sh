#!/bin/bash
# Layout 1: move Stow packages into shared/ and macos/.
set -u
LAYOUT_LABEL=0001
# shellcheck source=setup/migrations/macos/lib.sh
. "$(cd "$(dirname "$0")" && pwd -P)/lib.sh"

layout_parse_args "$@"
for package in nvim starship yazi gh-manager claude codex herdr-app; do
  layout_move "${package}" "shared/${package}"
done
for package in aerospace borders zsh; do
  layout_move "${package}" "macos/${package}"
done
layout_run
