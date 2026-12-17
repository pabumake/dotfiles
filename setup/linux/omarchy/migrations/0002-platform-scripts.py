#!/usr/bin/env python3
"""Layout 2: move helper scripts into scripts/shared/ and scripts/macos/.

Omarchy has no link or saved path into setup/ or scripts/: its bootstrap runs
the helpers from the checkout. This migration has nothing to relink; it exists
because the runner expects one migration for each layout version.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from layout_migrations import migration_main, plan_moves  # noqa: E402

LABEL = '0002'
MOVES = []


def plan(repo, home):
    return plan_moves(repo, home, MOVES, LABEL)


if __name__ == '__main__':
    migration_main(plan, LABEL)
