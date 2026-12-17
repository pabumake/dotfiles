#!/bin/bash
# Layout 2: move helper scripts into scripts/shared/ and scripts/macos/.
#
# Bootstrap links ~/src/archive/migrate-stale-projects.sh to the archive
# utility, which moved to scripts/macos/. No other link or saved path points
# into setup/ or scripts/.
set -u
LAYOUT_LABEL=0002
# shellcheck source=setup/macos/migrations/lib.sh
. "$(cd "$(dirname "$0")" && pwd -P)/lib.sh"

layout_parse_args "$@"
layout_link scripts/migrate-stale-projects.sh scripts/macos/migrate-stale-projects.sh \
  src/archive/migrate-stale-projects.sh
layout_run
