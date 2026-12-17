"""Initialize an agent-maintained Obsidian wiki without replacing local knowledge."""

import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

TEMPLATES = Path(__file__).resolve().parent / "obsidian-llm-wiki"
AGENT_AREA = "10-machine"
HUMAN_INBOX = "01-inbox"
STATE = f"{AGENT_AREA}/.setup-state.json"
LEARNING_LOG = f"{AGENT_AREA}/IMPROVEMENTS.md"
DIRECTORIES = (".obsidian", HUMAN_INBOX, f"{AGENT_AREA}/inbox", f"{AGENT_AREA}/sources",
               f"{AGENT_AREA}/wiki", f"{AGENT_AREA}/work")


def digest(content):
    return hashlib.sha256(content).hexdigest()


def read_regular(path):
    if path.exists() and not path.is_file():
        raise ValueError(f"Expected a regular file: {path}")
    return path.read_bytes() if path.exists() else None


def check_path(vault, relative):
    target = vault / relative
    for path in [target, *target.parents]:
        if path == vault:
            break
        if path.is_symlink():
            raise ValueError(f"Refusing a symlinked setup target or parent: {path}")
    return target


def atomic_write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".wiki-setup-", delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(content)
    try:
        temporary.chmod(mode)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def plan(vault):
    """Complete validation before creating any directories or changing files."""
    if vault == Path(vault.anchor) or vault == Path.home().resolve():
        raise ValueError("Select a vault directory, not the filesystem root or your home directory")
    if vault.exists() and not vault.is_dir():
        raise ValueError(f"Vault is not a directory: {vault}")
    for relative in DIRECTORIES:
        path = check_path(vault, relative)
        if path.exists() and not path.is_dir():
            raise ValueError(f"Expected a directory: {path}")
    state_path = check_path(vault, STATE)
    state_raw = read_regular(state_path)
    state = json.loads(state_raw) if state_raw is not None else {}
    if not isinstance(state, dict) or not isinstance(state.get("applied", {}), dict):
        raise ValueError(f"Invalid setup state: {state_path}")
    required = {"AGENTS.md", f"{AGENT_AREA}/AGENTS.md", f"{AGENT_AREA}/OBSIDIAN.md", LEARNING_LOG}
    if {p.relative_to(TEMPLATES).as_posix() for p in TEMPLATES.rglob("*.md")} != required:
        raise ValueError(f"Missing or unexpected wiki templates under {TEMPLATES}")
    previous = state.get("applied", {})
    # Record only current templates, so entries for retired template paths drop out.
    applied = {relative: value for relative, value in previous.items() if relative in required}
    updates, differences, preserved = [], [], []
    template_hashes = {}
    for source in sorted(TEMPLATES.rglob("*.md")):
        relative = source.relative_to(TEMPLATES).as_posix()
        target = check_path(vault, relative)
        desired = source.read_bytes()
        template_hashes[relative] = digest(desired)
        current = read_regular(target)
        if relative == LEARNING_LOG and current is not None:
            preserved.append(relative)
            continue
        if current == desired:
            applied[relative] = digest(desired)
        elif current is None or digest(current) == previous.get(relative):
            updates.append((target, current, desired))
            applied[relative] = digest(desired)
        else:
            differences.append((relative, current, desired))
    config_path = check_path(vault, ".obsidian/app.json")
    config_raw = read_regular(config_path)
    config = json.loads(config_raw) if config_raw is not None else {}
    if not isinstance(config, dict):
        raise ValueError(f"Expected a JSON object in {config_path}")
    # An existing new-note folder is the vault's own choice, such as a baseline that already sets it.
    desired_config = config if config.get("newFileFolderPath") else \
        {**config, "newFileLocation": "folder", "newFileFolderPath": HUMAN_INBOX}
    if config != desired_config:
        desired = (json.dumps(desired_config, indent=2, ensure_ascii=False) + "\n").encode()
        updates.append((config_path, config_raw, desired))
        if config_raw is not None:
            backup = check_path(vault, f"{AGENT_AREA}/.setup-backups/app-{digest(config_raw)}.json")
            existing = read_regular(backup)
            if existing is not None and existing != config_raw:
                raise ValueError(f"Backup does not match original config: {backup}")
            if existing is None:
                updates.insert(0, (backup, None, config_raw))
    new_state = {"format": 1, "template_version": digest(json.dumps(template_hashes, sort_keys=True).encode()),
                 "templates": template_hashes, "applied": applied,
                 "pending_review": [relative for relative, _, _ in differences]}
    desired_state = (json.dumps(new_state, indent=2, sort_keys=True) + "\n").encode()
    if state_raw != desired_state:
        updates.append((state_path, state_raw, desired_state))
    return updates, differences, preserved


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vault", help="Absolute vault path; prompted for when omitted interactively")
    parser.add_argument("--dry-run", action="store_true", help="Plan with no writes, network, or app commands")
    parser.add_argument("--yes", action="store_true", help="Apply the printed plan without a prompt")
    args = parser.parse_args(argv)
    if not args.vault:
        if args.yes or not sys.stdin.isatty():
            parser.error("--vault is required; there is no default vault. Ask the user which vault to use.")
        args.vault = input("Obsidian vault path (absolute): ").strip()
        if not args.vault:
            parser.error("no vault selected")
    selected = Path(args.vault).expanduser()
    if not selected.is_absolute():
        parser.error("--vault must be an absolute path")
    vault = selected.resolve()
    updates, differences, preserved = plan(vault)
    print(f"Obsidian LLM wiki vault: {vault}")
    for tool in ("python3", "rg", "jq", "pdftotext", "node"):
        print(f"Dependency {tool}: {shutil.which(tool) or 'missing; provision through dotfiles bootstrap'}")
    print("Obsidian CLI executable: " + (shutil.which("obsidian") or "not on PATH"))
    print("App connectivity is not tested here. In the running app, enable Settings > General > Command line interface; then run obsidian help.")
    for relative in DIRECTORIES:
        if not (vault / relative).exists():
            print(f"Create directory: {relative}")
    for path, current, _ in updates:
        print(f"{'Create' if current is None else 'Update'}: {path.relative_to(vault)}")
    for relative in preserved:
        print(f"Preserve learning history: {relative}")
    for relative, current, desired in differences:
        print(f"Preserve local instructions; review template difference: {relative}")
        lines = list(difflib.unified_diff(current.decode().splitlines(), desired.decode().splitlines(),
                                        fromfile=relative, tofile=f"template/{relative}", lineterm=""))
        print("\n".join(lines[:60]))
        if len(lines) > 60:
            print("Further differences omitted; compare with the tracked template.")
    if args.dry_run:
        print("Dry run complete; no files, network requests, or app commands changed state.")
        return 0
    if not args.yes and input("Apply this wiki setup? [y/N] ").strip().lower() not in ("y", "yes"):
        print("Wiki setup skipped.")
        return 0
    # Re-plan after confirmation to avoid overwriting changes made while reviewing.
    current_plan = plan(vault)
    if current_plan != (updates, differences, preserved):
        raise ValueError("Vault changed during review; rerun to inspect the new plan")
    for relative in DIRECTORIES:
        check_path(vault, relative).mkdir(parents=True, exist_ok=True)
    for path, expected, desired in updates:
        check_path(vault, path.relative_to(vault))
        if read_regular(path) != expected:
            raise ValueError(f"File changed during setup; preserved it: {path}")
        atomic_write(path, desired)
        if path.read_bytes() != desired:
            raise ValueError(f"Readback failed: {path}")
    print("Wiki setup complete. Existing human notes and learning history were preserved.")
    if differences:
        print(f"Local instruction differences remain listed in {STATE} for review.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, EOFError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
