"""Configure narrowly scoped macOS Obsidian CLI access for local coding agents."""

import argparse
import copy
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import tomllib

BEGIN = "# BEGIN dotfiles Obsidian agent access"
END = "# END dotfiles Obsidian agent access"


def codex_config(source, socket_path):
    """Manage a dedicated profile file, leaving global config.toml untouched."""
    if source and not (source.startswith(BEGIN + "\n") and source.rstrip().endswith(END)):
        raise ValueError("Existing obsidian.config.toml is user-owned; rename it before setup")
    block = f'''{BEGIN}
default_permissions = "obsidian"

[features]
network_proxy = true

[permissions.obsidian]
description = "Workspace editing with the local Obsidian CLI socket."
extends = ":workspace"

[permissions.obsidian.network]
enabled = true

[permissions.obsidian.network.unix_sockets]
{json.dumps(str(socket_path))} = "allow"
{END}
'''
    result = block
    tomllib.loads(result)
    return result


def claude_config(source, socket_path):
    parsed = json.loads(source or "{}")
    desired = copy.deepcopy(parsed)
    sockets = desired.setdefault("sandbox", {}).setdefault("network", {}).setdefault("allowUnixSockets", [])
    if not isinstance(sockets, list) or not all(isinstance(p, str) for p in sockets):
        raise ValueError("Claude allowUnixSockets must be an array of strings")
    if str(socket_path) not in sockets:
        sockets.append(str(socket_path))
    return source if desired == parsed else json.dumps(desired, indent=2, ensure_ascii=False) + "\n"


def write_config(path, source, desired):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        # Do not overwrite earlier backups or follow redirected config files.
        backup = path.with_name(path.name + ".obsidian-access.bak")
        if backup.exists():
            raise ValueError(f"Backup already exists; preserve or move it first: {backup}")
        shutil.copy2(path, backup)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(desired)
    try:
        temporary.chmod(path.stat().st_mode & 0o777 if path.exists() else 0o600)
        if path.exists() and path.read_text() != source:
            raise ValueError(f"Configuration changed during setup: {path}")
        temporary.replace(path)
        if path.read_text() != desired:
            raise ValueError(f"Read-back verification failed: {path}")
    finally:
        temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--yes", action="store_true", help="Apply the printed plan without a prompt")
    args = parser.parse_args(argv)
    if sys.platform != "darwin":
        print("Obsidian socket access: skipped; this setup supports macOS only.")
        return 0
    socket_path = Path.home() / ".obsidian-cli.sock"
    configs = [
        (Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "obsidian.config.toml", codex_config),
        (Path(os.environ.get("CLAUDE_CONFIG_DIR", str(Path.home() / ".claude"))) / "settings.json", claude_config),
    ]
    changes = []
    for path, transform in configs:
        if path.is_symlink() or any(parent.is_symlink() for parent in path.parents):
            raise ValueError(f"Refusing a redirected config path: {path}")
        source = path.read_text() if path.exists() else ""
        desired = transform(source, socket_path)
        print(f"{'Update' if source != desired else 'Current'}: {path}")
        if source != desired:
            if path.with_name(path.name + ".obsidian-access.bak").exists():
                raise ValueError(f"Existing backup requires review: {path}.obsidian-access.bak")
            changes.append((path, source, desired))
    print(f"Allow only this Unix socket: {socket_path}")
    print("Codex: use codex --profile obsidian. Legacy --sandbox/config sandbox_mode overrides this profile.")
    print("Claude: preserves sandbox enablement and existing socket entries.")
    print("Socket access permits Obsidian CLI writes as well as reads; it is not a read-only API.")
    if args.dry_run:
        print("Dry run; no changes made.")
        return 0
    if changes and not args.yes and input("Apply these agent settings? [y/N] ").lower().strip() not in ("y", "yes"):
        print("Skipped.")
        return 0
    for path, source, desired in changes:
        write_config(path, source, desired)
    print("Start a fresh agent session, then ask it to run obsidian help and verify the vault path.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, AttributeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
