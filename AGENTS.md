# Working in this repository

Public dotfiles for macOS and Omarchy, managed with GNU Stow. Each top-level
directory except `setup/`, `scripts/`, `docs/`, `archived/`, `sunset/` and
`wallpapers/` is a Stow package. `README.md` lists the packages;
`docs/setup.md` documents bootstrap behavior.

## Keep it generic

This repository is public. Do not commit personal or machine-specific details:
usernames in paths, absolute home paths, hostnames, email addresses, IPs, vault
or project names, account names, sync services in use, tokens or keys.

- Write paths as `$HOME`, `~`, or a placeholder such as `/path/to/vault`.
- Do not add defaults that encode one machine's layout. Take the value as a flag.
- When a personal value is required to run something (a vault path, an
  account, a host), ask the user. Do not guess it or write it into the repo.
- Tool-generated backups and state stay out of Git (see `.gitignore`).

## Setup changes

Route installs and machine configuration through `setup/` and `scripts/` so
another machine can reproduce them. Every helper supports `--dry-run`; preview
before applying. Run the Python tests with:

```bash
python3 -B -m unittest discover -s setup -p 'test_*.py'
```
