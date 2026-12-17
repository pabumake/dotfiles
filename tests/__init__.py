"""Tests for the bootstraps, layout migrations, and helpers.

Run every test from the repository root:

    python3 -B -m unittest discover -s tests -t .
"""
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parent.parent


def import_path(relative):
    """Make the Python modules in a repository folder importable."""
    path = str(REPO / relative)
    if path not in sys.path:
        sys.path.insert(0, path)
