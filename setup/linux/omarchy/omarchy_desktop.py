"""Small Hyprland hooks and explicit synchronization of writable dock files."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[3]
RELATIVE = Path('.config/pabu-dotfiles/omarchy')
PACKAGE = 'linux/omarchy/omarchy-desktop'
PLUGINS = 'linux/omarchy/plugins'
THEMES = 'linux/omarchy/themes'
THEME_FILES = {
    'mmocoder-epic': ('colors.toml', 'backgrounds/1-mulgore-day.png', 'backgrounds/2-mulgore-night.png'),
}
DOCK_FILES = ('dock-settings.json', 'dock-pinned.json')
# Shell plugins kept in this repository under linux/omarchy/plugins/<id>/. Stow
# links them into ~/.config/omarchy/plugins/<id>/; they are services, so they
# need no bar placement, but Omarchy leaves a new third-party plugin disabled
# until it is enabled.
LOCAL_PLUGINS = ('pabu.hold-to-quit',)
# Stow packages that desktop apply links: the overlay and the local plugins.
PACKAGES = (PACKAGE, *(f'{PLUGINS}/{plugin_id}' for plugin_id in LOCAL_PLUGINS))
BEGIN = '-- BEGIN pabu-dotfiles omarchy'
END = '-- END pabu-dotfiles omarchy'
PINS_BEGIN = '-- air.workspaces: BEGIN auto-generated workspace pins'
PINS_END = '-- air.workspaces: END auto-generated workspace pins'


def command(*args):
    result = subprocess.run(args, text=True, capture_output=True, check=True)
    return result.stdout.strip()


def read_json(path):
    value = json.loads(path.read_text())
    if not isinstance(value, dict):
        raise RuntimeError(f'Expected a JSON object: {path}')
    if path.name == 'dock-pinned.json' and not isinstance(value.get('pinned'), list):
        raise RuntimeError(f'Expected a pinned array: {path}')
    return value


def safe_target(path, home):
    # Do not follow runtime config symlinks into another owner's configuration.
    for parent in (path, *path.parents):
        if parent == home:
            break
        if parent.is_symlink():
            raise RuntimeError(f'Refusing redirected runtime configuration: {parent}')
    if path.exists() and not path.is_file():
        raise RuntimeError(f'Expected a regular file: {path}')


def atomic_write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='wb', dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        output.write(content.encode() if isinstance(content, str) else content)
    try:
        temporary.chmod(path.stat().st_mode & 0o777 if path.exists() else 0o644)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


class Backups:
    def __init__(self, home):
        self.home = home
        self.directory = None

    def __call__(self, path, move=False):
        if not path.exists() and not path.is_symlink():
            return
        if self.directory is None:
            base = Path(os.environ.get('XDG_STATE_HOME', str(self.home / '.local/state'))) / 'pabu-dotfiles/backups'
            base.mkdir(parents=True, exist_ok=True)
            self.directory = Path(tempfile.mkdtemp(prefix='omarchy-desktop-', dir=base))
            print(f'Backups: {self.directory}')
        try:
            relative = path.relative_to(self.home)
        except ValueError:
            relative = Path('repository') / path.name
        target = self.directory / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() and not target.is_symlink():
            if move:
                shutil.move(str(path), str(target))
            else:
                shutil.copy2(path, target, follow_symlinks=False)


def hook_content(old, name):
    if old.count(BEGIN) != old.count(END) or old.count(BEGIN) > 1:
        raise RuntimeError(f'Malformed managed hook in {name}')
    if BEGIN in old:
        pattern = re.escape(BEGIN) + r'\n.*?' + re.escape(END) + r'\n?'
        old, count = re.subn(pattern, '', old, flags=re.S)
        if count != 1:
            raise RuntimeError(f'Malformed managed hook in {name}')
    if name == 'bindings.lua':
        # Only remove the exact binding previously installed on this desktop.
        binding = ('hl.unbind("SUPER + SHIFT + D")\n'
                   'o.bind("SUPER + SHIFT + D", "Dock", "omarchy-shell -q rosakodu.dock toggleReveal")')
        old = old.replace(binding, '')
        old = old.replace('-- Omarchy Dock - omarchy plugin add https://github.com/rosakodu/omarchy-dock.git --enable\n', '')
        old = old.replace('-- Omarchy assigns this shortcut to Docker by default, so replace it explicitly.\n', '')
    elif name == 'monitors.lua':
        # Migrate the two known blocks, without matching other monitor rules.
        for output, mode, position in [('DP-2', '3840x2160@240.02Hz', '0x0'),
                                       ('DP-3', '3440x1440@120.00Hz', '160x-1152')]:
            pattern = (r'(?m)^hl\.monitor\(\{\s*output\s*=\s*"' + re.escape(output)
                       + r'",\s*mode\s*=\s*"' + re.escape(mode)
                       + r'",\s*position\s*=\s*"' + re.escape(position)
                       + r'",\s*scale\s*=\s*omarchy_monitor_scale\s*\}\)\n?')
            old = re.sub(pattern, '', old)
        old = re.sub(r'(?m)^local omarchy_gdk_scale = 1$', 'local omarchy_gdk_scale = 2', old)
        old = re.sub(r'(?m)^local omarchy_monitor_scale = 1\.25$', 'local omarchy_monitor_scale = "auto"', old)
    if name == 'monitors.lua':
        if old.count(PINS_BEGIN) != old.count(PINS_END) or old.count(PINS_BEGIN) > 1:
            raise RuntimeError('Malformed air.workspaces pin markers in monitors.lua')
        if PINS_BEGIN not in old:
            old = old.rstrip('\n') + f'\n\n{PINS_BEGIN}\n{PINS_END}\n'
        elif old.index(PINS_BEGIN) > old.index(PINS_END):
            raise RuntimeError('Malformed air.workspaces pin markers in monitors.lua')
    hook = f'dofile(os.getenv("HOME") .. "/{RELATIVE.as_posix()}/{name}")'
    return old.rstrip('\n') + f'\n\n{BEGIN}\n{hook}\n{END}\n'


class Desktop:
    def __init__(self, repo=REPO, home=None):
        self.repo = repo
        self.home = home or Path.home()
        self.source = repo / PACKAGE / RELATIVE
        self.omarchy = Path(os.environ.get('OMARCHY_PATH', '/usr/share/omarchy'))
        self.edits = []

    def preflight(self, live=True):
        if os.environ.get('XDG_CONFIG_HOME', str(self.home / '.config')) != str(self.home / '.config'):
            raise RuntimeError('Desktop setup requires XDG_CONFIG_HOME=~/.config.')
        metadata = read_json(self.source / 'plugins.json')
        self.plugins = metadata.get('plugins')
        if not isinstance(self.plugins, list) or not self.plugins:
            raise RuntimeError('Expected a nonempty plugins array in plugins.json.')
        ids = set()
        for plugin in self.plugins:
            if not isinstance(plugin, dict):
                raise RuntimeError('Expected plugin metadata objects.')
            plugin_id = plugin.get('id')
            if not isinstance(plugin_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)+', plugin_id):
                raise RuntimeError('Expected a namespaced plugin ID.')
            if plugin_id in ids:
                raise RuntimeError(f'Duplicate plugin ID: {plugin_id}')
            ids.add(plugin_id)
            if plugin.get('kind') == 'service':
                if 'section' in plugin or 'before' in plugin:
                    raise RuntimeError(f'Service plugins cannot have bar placement: {plugin_id}')
            elif plugin.get('kind', 'widget') != 'widget' or plugin.get('section') not in ('left', 'center', 'right'):
                raise RuntimeError(f'Expected a valid bar section for {plugin_id}.')
            if not isinstance(plugin.get('url'), str) or not plugin['url'].startswith('https://'):
                raise RuntimeError('Expected an HTTPS plugin repository URL.')
            if 'cargo_binary' in plugin and (not isinstance(plugin['cargo_binary'], str) or not re.fullmatch(r'[A-Za-z0-9_-]+', plugin['cargo_binary'])):
                raise RuntimeError(f'Invalid Cargo binary name for {plugin_id}.')
            if 'before' in plugin and (not isinstance(plugin['before'], str) or plugin['before'] == plugin_id):
                raise RuntimeError(f'Invalid placement anchor for {plugin_id}.')
        self.edits = []
        for name in ('bindings.lua', 'monitors.lua', 'input.lua'):
            target = self.home / '.config/hypr' / name
            safe_target(target, self.home)
            old = target.read_text() if target.exists() else (self.omarchy / 'config/hypr' / name).read_text()
            new = hook_content(old, name)
            if not target.exists() or new != old:
                self.edits.append((target, new))
        for name in DOCK_FILES:
            value = read_json(self.source / name)
            target = self.home / '.config/omarchy' / name
            safe_target(target, self.home)
            if not target.exists() or read_json(target) != value:
                self.edits.append((target, json.dumps(value, indent=2) + '\n'))
        # Omarchy stages themes with cp -r, which would relocate relative Stow links.
        for theme, files in THEME_FILES.items():
            for name in files:
                target = self.home / '.config/omarchy/themes' / theme / name
                safe_target(target, self.home)
                data = (self.repo / THEMES / theme / name).read_bytes()
                if not target.exists() or target.read_bytes() != data:
                    self.edits.append((target, data))
        self.shell_path = self.home / '.config/omarchy/shell.json'
        safe_target(self.shell_path, self.home)
        self.shell = read_json(self.shell_path if self.shell_path.exists() else self.omarchy / 'config/omarchy/shell.json')
        if self.shell.get('version') != 1 or not isinstance(self.shell.get('bar', {}).get('layout'), dict):
            raise RuntimeError('Unsupported Omarchy shell configuration.')
        for section in ('left', 'center', 'right'):
            entries = self.shell['bar']['layout'].get(section)
            if not isinstance(entries, list) or any(not isinstance(entry, dict) for entry in entries):
                raise RuntimeError(f'Invalid bar layout: {section}')
        self.plugin_plans = [self.plan_plugin(plugin) for plugin in self.plugins]
        for plugin_id in LOCAL_PLUGINS:
            manifest = read_json(self.repo / PLUGINS / plugin_id / 'manifest.json')
            if manifest.get('id') != plugin_id:
                raise RuntimeError(f'Unexpected local plugin identity: {plugin_id}')
        self.local_enable = list(LOCAL_PLUGINS)
        if live:
            errors = command('hyprctl', 'configerrors')
            if errors:
                raise RuntimeError(f'Hyprland already reports configuration errors: {errors}')
            # Prove that both session IPC endpoints work before any changes.
            catalog = json.loads(command('omarchy', 'plugin', 'list', '--json'))
            if not isinstance(catalog, list):
                raise RuntimeError('Could not read the live plugin catalog.')
            for plan in self.plugin_plans:
                if not any(p.get('id') == plan['plugin']['id'] and p.get('enabled') for p in catalog):
                    plan['enable'] = True
            self.local_enable = [plugin_id for plugin_id in LOCAL_PLUGINS
                                 if not any(p.get('id') == plugin_id and p.get('enabled') for p in catalog)]
        for path, _ in self.edits:
            print(f'Desktop: update {path}')
        for plan in self.plugin_plans:
            plugin = plan['plugin']
            if plan['install']:
                print(f'Desktop: install {plugin["url"]}')
            if plan['build']:
                print(f'Desktop: build {plugin["cargo_binary"]} with cargo build --release --locked')
            if plan['enable'] or plan['install']:
                print(f'Desktop: enable {plugin["id"]} ' + ' '.join(plan['placement']))
        for plugin_id in self.local_enable:
            print(f'Desktop: enable {plugin_id}')

    def plan_plugin(self, plugin):
        plugin_dir = self.home / '.config/omarchy/plugins' / plugin['id']
        install = not (plugin_dir.exists() or plugin_dir.is_symlink())
        if not install:
            manifest = read_json(plugin_dir / 'manifest.json')
            if manifest.get('id') != plugin['id']:
                raise RuntimeError(f'Unexpected plugin identity: {plugin_dir}')
            origin = command('git', '-C', str(plugin_dir), 'remote', 'get-url', 'origin')
            if origin.removesuffix('.git').rstrip('/') != plugin['url'].removesuffix('.git').rstrip('/'):
                raise RuntimeError(f'Existing plugin has a different origin: {origin}')
            command('omarchy', 'plugin', 'validate', str(plugin_dir))
        binary = plugin.get('cargo_binary')
        build = bool(binary and not os.access(plugin_dir / binary, os.X_OK))
        placement, enable = self.bar_placement(plugin) if 'section' in plugin else ([], install)
        return {'plugin': plugin, 'install': install, 'enable': enable, 'placement': placement, 'build': build}

    def bar_placement(self, plugin):
        placement = ['--section', plugin['section']]
        entries = self.shell['bar']['layout'][plugin['section']]
        anchor = plugin.get('before')
        if any(entry.get('id') == anchor for entry in entries):
            placement += ['--before', anchor]
        ids = [entry.get('id') for entry in entries]
        occurrences = sum(entry.get('id') == plugin['id'] for values in self.shell['bar']['layout'].values() for entry in values)
        desired = [entry for entry in ids if entry != plugin['id']]
        index = desired.index(anchor) if anchor in desired else len(desired)
        if anchor not in desired:
            placement += ['--index', str(index)]
        desired.insert(index, plugin['id'])
        enable = occurrences != 1 or ids != desired
        return placement, enable

    def apply(self, backup=None):
        backup = backup or Backups(self.home)
        for plan in self.plugin_plans:
            plugin = plan['plugin']
            if plan['install']:
                print(command('omarchy', 'plugin', 'add', plugin['url'], '--yes'))
                manifest = read_json(self.home / '.config/omarchy/plugins' / plugin['id'] / 'manifest.json')
                if manifest.get('id') != plugin['id']:
                    raise RuntimeError('Installed plugin identity does not match metadata.')
        for plan in self.plugin_plans:
            if plan['build']:
                plugin = plan['plugin']
                plugin_dir = self.home / '.config/omarchy/plugins' / plugin['id']
                target = plugin_dir / 'target'
                print(f'Building {plugin["id"]}...', flush=True)
                command('cargo', 'build', '--release', '--locked', '--manifest-path',
                        str(plugin_dir / 'Cargo.toml'), '--target-dir', str(target))
                command('install', '-m', '755', str(target / 'release' / plugin['cargo_binary']),
                        str(plugin_dir / plugin['cargo_binary']))
        for path, text in self.edits:
            if path.exists():
                backup(path)
            atomic_write(path, text)
        pending = [plan for plan in self.plugin_plans if plan['enable'] or plan['install']]
        if pending or self.local_enable:
            if self.shell_path.exists():
                backup(self.shell_path)
            command('omarchy-shell', 'shell', 'rescanPlugins')
            for plan in pending:
                print(command('omarchy', 'plugin', 'enable', plan['plugin']['id'], *plan['placement']))
            for plugin_id in self.local_enable:
                print(command('omarchy', 'plugin', 'enable', plugin_id))
        command('hyprctl', 'reload')
        errors = command('hyprctl', 'configerrors')
        if errors:
            raise RuntimeError(f'Hyprland configuration errors after apply: {errors}. Restore the printed backups.')
        actual = read_json(self.shell_path)
        catalog = json.loads(command('omarchy', 'plugin', 'list', '--json'))
        for plugin in self.plugins:
            if 'section' in plugin:
                entries = actual['bar']['layout'][plugin['section']]
                if not any(entry.get('id') == plugin['id'] for entry in entries):
                    raise RuntimeError(f'Plugin enablement verification failed: {plugin["id"]}')
            if not any(p.get('id') == plugin['id'] and p.get('enabled') for p in catalog):
                raise RuntimeError(f'The running shell does not report {plugin["id"]} as enabled.')
        for plugin_id in LOCAL_PLUGINS:
            if not any(p.get('id') == plugin_id and p.get('enabled') for p in catalog):
                raise RuntimeError(f'The running shell does not report {plugin_id} as enabled.')
        print('Desktop applied; Hyprland reports no configuration errors and all configured plugins are enabled.')

    def capture(self, dry_run=False):
        edits = []
        for name in DOCK_FILES:
            runtime = self.home / '.config/omarchy' / name
            if not runtime.exists():
                print(f'Capture: {name} is absent; repository unchanged')
                continue
            value = read_json(runtime)
            target = self.source / name
            if read_json(target) != value:
                edits.append((target, json.dumps(value, indent=2) + '\n'))
                print(f'Capture: update {target}')
        if not dry_run:
            backup = Backups(self.home)
            for path, text in edits:
                backup(path)
                atomic_write(path, text)
        print('Capture dry run complete.' if dry_run else 'Capture complete; review the Git diff before committing.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('apply', 'capture-dock'))
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--yes', action='store_true', help='Apply without an interactive confirmation')
    parser.add_argument('--backup-conflicts', action='store_true', help='Allow replacing conflicting Stow targets with backups')
    args = parser.parse_args()
    try:
        desktop = Desktop()
        if args.action == 'capture-dock':
            desktop.capture(args.dry_run)
            return
        import omarchy_bootstrap as bootstrap
        desktop.preflight(live=not args.dry_run)
        if not args.dry_run and any(plan['build'] for plan in desktop.plugin_plans) and not shutil.which('cargo'):
            raise RuntimeError('Cargo is required. Run setup/bootstrap-omarchy.sh to install build dependencies.')
        import layout_migrations
        if layout_migrations.pending(REPO, desktop.home):
            raise RuntimeError('This machine has pending layout migrations. Run setup/bootstrap-omarchy.sh '
                               '(or python3 setup/linux/omarchy/layout_migrations.py) first.')
        conflicts = bootstrap.conflicts_for(REPO, desktop.home, packages=PACKAGES)
        for path in conflicts:
            print(f'Conflict (backup required): {path}')
        if args.dry_run:
            print('Desktop dry run complete; no changes made.')
            return
        if conflicts and not args.backup_conflicts:
            if args.yes or not bootstrap.confirm('Back up conflicting desktop overlay targets?'):
                raise RuntimeError('Conflicts require --backup-conflicts; nothing changed.')
        if not args.yes and not bootstrap.confirm('Apply the desktop overlay (changed runtime files will be backed up)?'):
            return
        backup = Backups(desktop.home)
        moved = []
        stows = bootstrap.stow_commands(REPO, desktop.home, PACKAGES)
        try:
            for directory in bootstrap.stow_target_dirs(desktop.home, PACKAGES):
                directory.mkdir(parents=True, exist_ok=True)
            for path in conflicts:
                backup(path, move=True)
                destination = backup.directory / path.relative_to(desktop.home)
                moved.append((path, destination))
            for stow in stows:
                command(*stow, '--simulate')
        except BaseException:
            for path, saved in reversed(moved):
                shutil.move(str(saved), str(path))
            raise
        for stow in stows:
            command(*stow)
        desktop.apply(backup)
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as error:
        detail = getattr(error, 'stderr', '') or ''
        print(f'ERROR: {error}\n{detail}', file=sys.stderr)
        sys.exit(1)
