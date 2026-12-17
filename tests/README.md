# Tests

Run every test from the repository root:

```bash
python3 -B -m unittest discover -s tests -t .
```

The folders mirror the platform layout of `setup/` and `scripts/`:

| Folder | Covers |
| --- | --- |
| `tests/shared/` | Code that runs on both platforms, and tests that cover both: layout migrations, the sunset step, skills, Impeccable, and the Obsidian wiki |
| `tests/macos/` | The macOS bootstrap's package phases, key repeat, the Obsidian socket helper, and the archive utility |
| `tests/linux/omarchy/` | The Omarchy bootstrap and desktop integration |

`tests/__init__.py` gives each test the repository root (`REPO`) and makes
the Python modules in a `setup/` folder importable (`import_path`). Every
folder has an `__init__.py`, so `unittest` finds the tests in it.

A Bash test sits beside a small Python test that runs it, so the one command
covers it too: `tests/macos/migrate-stale-projects.test.sh` runs through
`tests/macos/test_migrate_stale_projects.py`.

Tests use temporary home folders and stubbed package managers. They do not
install packages or change live settings. Tests that need a tool the machine
lacks are skipped: GNU Stow for the Stow and layout tests, `xdg-mime` for the
MIME test, and macOS with zsh and Homebrew's rsync for the archive utility.
