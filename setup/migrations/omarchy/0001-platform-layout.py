#!/usr/bin/env python3
"""Layout 1: move Stow packages into shared/ and linux/omarchy/."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from layout_migrations import Move, migration_main, plan_moves  # noqa: E402

LABEL = '0001'
MOVES = [
    *(Move(name, f'shared/{name}') for name in
      ('nvim', 'starship', 'yazi', 'gh-manager', 'claude', 'codex', 'herdr-app')),
    Move('omarchy-bash', 'linux/omarchy/omarchy-bash'),
    Move('omarchy-desktop', 'linux/omarchy/omarchy-desktop'),
    Move('omarchy-handy', 'linux/omarchy/omarchy-handy'),
    # Shell plugins live in linux/omarchy/plugins/<id>/ and link into
    # ~/.config/omarchy/plugins/<id>/.
    Move('omarchy-desktop/.config/omarchy/plugins/pabu.hold-to-quit',
         'linux/omarchy/plugins/pabu.hold-to-quit', '.config/omarchy/plugins/pabu.hold-to-quit'),
]


def plan(repo, home):
    return plan_moves(repo, home, MOVES, LABEL)


if __name__ == '__main__':
    migration_main(plan, LABEL)
