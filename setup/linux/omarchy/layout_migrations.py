#!/usr/bin/env python3
"""Apply the repository's versioned layout migrations on Omarchy.

The repository declares its layout version in setup/layout-version. A machine
records the version it has applied in
${XDG_STATE_HOME:-~/.local/state}/pabu-dotfiles/layout-version; a missing file
means version 0. Each migration in setup/linux/omarchy/migrations/NNNN-name.py moves
this machine from version NNNN-1 to NNNN.

A migration declares moves of package paths inside the repository. This module
finds the symlinks in $HOME that still point into the old paths and replaces
them with links to the new paths, as Stow would have created them. It never
touches regular files, directories, or links that point anywhere else.
"""
import argparse
import importlib.util
import os
from pathlib import Path
import re
import sys
import tempfile


REPO = Path(__file__).resolve().parents[3]
# Repository-relative: the layout version both platforms share, and this
# platform's migrations.
VERSION_FILE = 'setup/layout-version'
MIGRATIONS = 'setup/linux/omarchy/migrations'
NAME = re.compile(r'(\d{4})-[a-z0-9-]+\.py')


class MigrationError(RuntimeError):
    pass


def stow_ignore_rules(repo):
    # A repository-root .stow-local-ignore is not inherited by its packages.
    # Callers pass these patterns explicitly to Stow and use them for planning.
    rules = []
    for line in (repo / '.stow-local-ignore').read_text().splitlines():
        line = re.split(r'(?<!\\)#', line, maxsplit=1)[0].strip()
        if line:
            if line.startswith('^/'):
                line = '^' + line[2:]
            rules.append(r'(^|/)(?:' + line + r')($|/)')
    return rules


def state_dir(home):
    return Path(os.environ.get('XDG_STATE_HOME') or home / '.local/state') / 'pabu-dotfiles'


def physical(path):
    """Resolve symlinked parent directories but never the last component."""
    path = os.path.normpath(os.path.abspath(path))
    head, tail = os.path.split(path)
    parts = [tail]
    while head != os.path.dirname(head) and not os.path.isdir(head):
        head, part = os.path.split(head)
        parts.append(part)
    return os.path.normpath(os.path.join(os.path.realpath(head), *reversed(parts)))


def link_destination(link):
    raw = os.readlink(link)
    return raw, physical(os.path.join(os.path.realpath(link.parent), raw))


def within(path, prefix):
    return path == prefix or path.startswith(prefix.rstrip('/') + '/')


class Move:
    """Repository path `old` moved to `new`.

    Files under `new` link into $HOME/<target>/ at the same relative path; the
    default target is $HOME itself, as for an ordinary Stow package.
    """

    def __init__(self, old, new, target=''):
        self.old, self.new, self.target = old.strip('/'), new.strip('/'), target.strip('/')

    def bind(self, repo):
        self.old_prefix = os.path.join(repo, self.old)
        self.new_prefix = os.path.join(repo, self.new)
        return self


class Plan:
    def __init__(self, label):
        self.label = label
        self.carry = []    # (source, destination) of files left in old folders
        self.relink = []   # (link, old raw target, new raw target)
        self.kept = []     # (path, reason)
        self.errors = []
        self.old_roots = []

    @property
    def changes(self):
        return bool(self.carry or self.relink)

    def relinked_paths(self):
        return {link for link, _, _ in self.relink}


def display(path, home):
    try:
        return '~/' + Path(path).relative_to(home).as_posix()
    except ValueError:
        return str(path)


def map_old(path, moves):
    best = None
    for move in moves:
        if within(path, move.old_prefix) and (best is None or len(move.old_prefix) > len(best.old_prefix)):
            best = move
    if best is None:
        return None
    return best.new_prefix + path[len(best.old_prefix):]


def plan_moves(repo, home, moves, label):
    repo = Path(os.path.realpath(repo))
    home = Path(home)
    moves = [move.bind(str(repo)) for move in moves]
    plan = Plan(label)
    plan.old_roots = sorted({repo / move.old.split('/')[0] for move in moves})
    for move in moves:
        if not os.path.exists(move.new_prefix):
            plan.errors.append(f'{Path(move.new_prefix).relative_to(repo)} is missing. '
                               f'Check out a commit at layout version {label} or newer, then rerun.')
    if plan.errors:
        return plan

    # Files that Git left behind in old package folders: ignored runtime state
    # that an application wrote through a folded directory link.
    planned = set()
    for root in plan.old_roots:
        if not root.is_dir() or root.is_symlink():
            continue
        for directory, directories, files in os.walk(root):
            for name in sorted(files + [d for d in directories if os.path.islink(os.path.join(directory, d))]):
                source = os.path.join(directory, name)
                destination = map_old(source, moves)
                if destination is None:
                    plan.errors.append(f'{Path(source).relative_to(repo)} is in an old package folder '
                                       'that this migration does not move. Move or delete it, then rerun.')
                elif not os.path.islink(source) and not os.path.isfile(source):
                    plan.kept.append((source, 'not a regular file (a runtime socket?); delete it once the '
                                              'application that made it has quit'))
                elif os.path.lexists(destination):
                    plan.errors.append(f'Both {Path(source).relative_to(repo)} and '
                                       f'{Path(destination).relative_to(repo)} exist. Keep one of them, '
                                       'then rerun.')
                else:
                    plan.carry.append((Path(source), Path(destination)))
                    planned.add(destination)

    rules = [re.compile(pattern) for pattern in stow_ignore_rules(repo)]
    seen = set()
    folders = set()
    for move in moves:
        for directory, directories, files in os.walk(move.new_prefix):
            entries = files + [d for d in directories if os.path.islink(os.path.join(directory, d))]
            for name in sorted(entries):
                inside = Path(directory, name).relative_to(move.new_prefix)
                if any(rule.search(inside.as_posix()) for rule in rules):
                    continue
                relative = Path(move.target) / inside
                target = home
                for index, part in enumerate(relative.parts):
                    target = target / part
                    if target.is_symlink():
                        if target not in seen:
                            seen.add(target)
                            classify(plan, target, moves, planned, home)
                        break
                    if not target.exists():
                        break
                    if index == len(relative.parts) - 1 or not target.is_dir():
                        if target not in seen:
                            seen.add(target)
                            plan.kept.append((target, 'not a symlink; Stow decides whether it conflicts'))
                        break
                    folders.add(target)
    # A link whose source the checkout no longer has is not on any path above.
    # Look at every link in the folders passed through, but act only on links
    # into the old package paths.
    for folder in sorted(folders):
        for entry in sorted(folder.iterdir()):
            if entry.is_symlink() and entry not in seen:
                seen.add(entry)
                classify(plan, entry, moves, planned, home, report_foreign=False)
    return plan


def classify(plan, link, moves, planned, home, report_foreign=True):
    raw, destination = link_destination(link)
    mapped = map_old(destination, moves)
    if mapped is None:
        if report_foreign and not any(within(destination, move.new_prefix) for move in moves):
            plan.kept.append((link, f'points outside the old package paths: {raw}'))
        return
    if not os.path.lexists(mapped) and mapped not in planned:
        plan.errors.append(f'{display(link, home)} points into an old package path, but its new '
                           f'source {mapped} is missing. Restore that file in the checkout, then rerun.')
        return
    plan.relink.append((link, raw, os.path.relpath(mapped, os.path.realpath(link.parent))))


def report(plan, repo, home, dry_run):
    repo = Path(os.path.realpath(repo))
    prefix = f'Layout {plan.label}'
    for source, destination in plan.carry:
        print(f'{prefix}: move leftover {source.relative_to(repo)} -> {destination.relative_to(repo)}')
    for link, old, new in plan.relink:
        print(f'{prefix}: relink {display(link, home)} -> {new} (was {old})')
    for path, reason in plan.kept:
        print(f'{prefix}: leave {display(path, home)}: {reason}')
    for error in plan.errors:
        print(f'{prefix}: STOP: {error}')
    if not plan.changes and not plan.errors:
        print(f'{prefix}: nothing to change')
    elif dry_run and not plan.errors:
        print(f'{prefix}: dry run; nothing changed')


def confirm(question):
    if not sys.stdin.isatty():
        raise MigrationError('Run interactively, or pass --yes.')
    return input(question + ' [y/N] ').strip().lower() in ('y', 'yes')


def apply_plan(plan, repo, home, yes=False):
    if plan.errors:
        raise MigrationError(f'Layout migration {plan.label} stopped before any change.')
    if not plan.changes:
        return
    if not yes and not confirm(f'Apply layout migration {plan.label}?'):
        raise MigrationError(f'Layout migration {plan.label} declined; nothing changed.')
    repo = Path(os.path.realpath(repo))
    home = Path(home)
    for source, destination in plan.carry:
        if os.path.lexists(destination):
            raise MigrationError(f'{destination} appeared during the migration; nothing more changed.')
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.rename(source, destination)
    for root in plan.old_roots:
        for directory, _, _ in os.walk(root, topdown=False):
            if not os.listdir(directory):
                os.rmdir(directory)
    if plan.relink:
        base = state_dir(home) / 'backups'
        base.mkdir(parents=True, exist_ok=True)
        backup = Path(tempfile.mkdtemp(prefix=f'layout-{plan.label}-', dir=base))
        print(f'Layout {plan.label}: backups in {backup}')
        with (backup / 'manifest.txt').open('w') as manifest:
            for link, old, new in plan.relink:
                if os.readlink(link) != old:
                    raise MigrationError(f'{link} changed during the migration; rerun to plan again.')
                saved = backup / link.relative_to(home)
                saved.parent.mkdir(parents=True, exist_ok=True)
                os.symlink(old, saved)
                manifest.write(f'{link} -> {old} => {new}\n')
                temporary = link.parent / f'.{link.name}.layout-{os.getpid()}'
                os.symlink(new, temporary)
                os.replace(temporary, link)
    print(f'Layout {plan.label}: applied')


def migration_main(plan_function, label):
    """Command line for one migration script: plan, report, and apply."""
    parser = argparse.ArgumentParser(description=f'Layout migration {label}')
    parser.add_argument('--dry-run', action='store_true', help='Report planned changes; change nothing')
    parser.add_argument('--yes', action='store_true', help='Apply without asking')
    parser.add_argument('--repo', default=str(REPO), help=argparse.SUPPRESS)
    args = parser.parse_args()
    home = Path.home()
    try:
        plan = plan_function(Path(args.repo), home)
        report(plan, args.repo, home, args.dry_run)
        if plan.errors:
            raise MigrationError(f'Layout migration {label} stopped before any change.')
        if not args.dry_run:
            apply_plan(plan, args.repo, home, args.yes)
    except (MigrationError, OSError) as error:
        print(f'ERROR: {error}', file=sys.stderr)
        sys.exit(1)


def read_version(path, what):
    try:
        text = path.read_text().strip()
    except FileNotFoundError:
        return None
    if not text.isdigit():
        raise MigrationError(f'{what} is not a whole number: {path}')
    return int(text)


def repo_version(repo):
    version = read_version(repo / VERSION_FILE, 'The repository layout version')
    if version is None:
        raise MigrationError(f'Missing {repo / VERSION_FILE}.')
    return version


def machine_version(home):
    return read_version(state_dir(home) / 'layout-version', 'The recorded layout version') or 0


def write_machine_version(home, version):
    directory = state_dir(home)
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', dir=directory, prefix='.layout-version-', delete=False) as output:
        output.write(f'{version}\n')
    os.replace(output.name, directory / 'layout-version')


def load(path):
    spec = importlib.util.spec_from_file_location(f'layout_migration_{path.stem.replace("-", "_")}', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pending(repo, home, directory=None):
    """Return [(version, path)] for the migrations this machine still needs."""
    directory = directory or repo / MIGRATIONS
    target, current = repo_version(repo), machine_version(home)
    if current > target:
        raise MigrationError(f'This machine is at layout version {current}, but the checkout is at '
                             f'{target}. Update the checkout; downgrades are not supported.')
    found = {}
    for path in sorted(directory.glob('*.py')) if directory.is_dir() else []:
        match = NAME.fullmatch(path.name)
        if match:
            if int(match.group(1)) in found:
                raise MigrationError(f'Two migrations for layout version {int(match.group(1))} in {directory}.')
            found[int(match.group(1))] = path
    missing = [version for version in range(current + 1, target + 1) if version not in found]
    if missing:
        raise MigrationError(f'No migration for layout version {missing[0]} in {directory}.')
    return [(version, found[version]) for version in range(current + 1, target + 1)]


def preview(repo, home, directory=None):
    """Plan every pending migration against the current state and report it."""
    plans = []
    todo = pending(repo, home, directory)
    if not todo:
        print(f'Layout version {machine_version(home)}: up to date')
    for version, path in todo:
        plan = load(path).plan(repo, home)
        report(plan, repo, home, dry_run=True)
        plans.append(plan)
    if any(plan.errors for plan in plans):
        raise MigrationError('A layout migration cannot run; fix the reported paths first. Nothing changed.')
    return plans


def migrate(repo, home, yes=False, directory=None):
    """Apply pending migrations in order; record each version after it succeeds."""
    for version, path in pending(repo, home, directory):
        plan = load(path).plan(repo, home)
        report(plan, repo, home, dry_run=False)
        apply_plan(plan, repo, home, yes)
        write_machine_version(home, version)
        print(f'Layout version {version} recorded in {state_dir(home) / "layout-version"}')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--dry-run', action='store_true', help='Report planned changes; change nothing')
    parser.add_argument('--yes', action='store_true', help='Apply without asking')
    args = parser.parse_args()
    home = Path.home()
    try:
        current, target = machine_version(home), repo_version(REPO)
        print(f'Layout version: machine {current}, repository {target}')
        if args.dry_run:
            preview(REPO, home)
        else:
            migrate(REPO, home, args.yes)
    except (MigrationError, OSError) as error:
        print(f'ERROR: {error}', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
