"""Layout migrations on both platforms, against a home stowed from the old layout.

Each fixture copies the repository, moves its packages back to layout 0, stows
them with real GNU Stow as that platform's bootstrap did, and then moves them to
the current layout, as a `git pull` would. The macOS migration runs with the
local Bash; macOS-only commands are not needed.
"""
import functools
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests import REPO, import_path
import_path('setup/linux/omarchy')
import layout_migrations  # noqa: E402

SHARED = ('nvim', 'starship', 'yazi', 'gh-manager', 'claude', 'codex', 'herdr-app')
HOLD = '.config/omarchy/plugins/pabu.hold-to-quit'
# (path at layout 1, path at layout 0)
OMARCHY_MOVES = [*((f'shared/{name}', name) for name in SHARED),
                 ('linux/omarchy/omarchy-bash', 'omarchy-bash'),
                 ('linux/omarchy/omarchy-desktop', 'omarchy-desktop'),
                 ('linux/omarchy/omarchy-handy', 'omarchy-handy'),
                 ('linux/omarchy/plugins/pabu.hold-to-quit', f'omarchy-desktop/{HOLD}')]
MACOS_MOVES = [*((f'shared/{name}', name) for name in SHARED),
               *((f'macos/{name}', name) for name in ('aerospace', 'borders', 'zsh'))]
# Files that moved in layout 2, as (path now, path at layout 0 and 1). Only
# macOS links one of them, the archive utility.
ARCHIVE = 'src/archive/migrate-stale-projects.sh'
SCRIPT_MOVES = [('scripts/macos/migrate-stale-projects.sh', 'scripts/migrate-stale-projects.sh'),
                ('scripts/macos/migrate-stale-projects.conf', 'scripts/migrate-stale-projects.conf')]
LATEST = int((REPO / 'setup/layout-version').read_text())


@functools.cache
def git_visible_paths():
    """Repository paths Git does not ignore, with every parent folder."""
    listed = subprocess.run(
        ['git', '-C', str(REPO), 'ls-files', '-z', '--cached', '--others', '--exclude-standard'],
        check=True, capture_output=True, text=True).stdout.split('\0')
    keep = set()
    for path in filter(None, listed):
        keep.add(Path(path))
        keep.update(Path(path).parents)
    return keep


def ignore_untracked(directory, names):
    """copytree ignore: skip what Git ignores, such as runtime files and
    sockets that apps write through folded Stow links into the checkout."""
    here = Path(directory).relative_to(REPO)
    return [name for name in names if here / name not in git_visible_paths()]


def old_package_names(moves):
    return sorted({old.split('/')[0] for _, old in moves})


class LayoutFixture:
    platform = None

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='dotfiles-layout-')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.repo = self.base / 'repo with spaces'
        self.home = self.base / 'home'
        self.home.mkdir()
        skip = shutil.ignore_patterns('.git', '.worktree', 'wallpapers', 'docs', 'tests', '__pycache__')
        shutil.copytree(REPO, self.repo, symlinks=True,
                        ignore=lambda directory, names: set(skip(directory, names)) | set(ignore_untracked(directory, names)))
        self.env = {**os.environ, 'HOME': str(self.home), 'XDG_STATE_HOME': str(self.home / '.local/state'),
                    'PYTHONDONTWRITEBYTECODE': '1'}
        self.env.pop('XDG_CONFIG_HOME', None)
        for directory in ('.config', '.claude', '.codex'):
            (self.home / directory).mkdir()
        self.to_layout(0)
        self.stow_old_layout()
        self.to_layout(1)

    def to_layout(self, version):
        moves = self.moves + SCRIPT_MOVES
        moves = moves if version == 0 else [(old, new) for new, old in reversed(moves)]
        for source, destination in moves:
            destination = self.repo / destination
            destination.parent.mkdir(parents=True, exist_ok=True)
            (self.repo / source).rename(destination)
        for folder in ('shared', 'macos', 'linux', 'scripts'):
            for directory, _, _ in os.walk(self.repo / folder, topdown=False):
                if not os.listdir(directory):
                    os.rmdir(directory)

    def snapshot(self):
        result = {}
        for root in (self.home, self.repo):
            for path in root.rglob('*'):
                result[str(path)] = os.readlink(path) if path.is_symlink() else (
                    path.read_bytes() if path.is_file() else None)
        return result

    def version_file(self):
        return self.home / '.local/state/pabu-dotfiles/layout-version'

    def link(self, relative):
        return self.home / relative

    def assert_points_to(self, relative, repo_relative):
        self.assertEqual(Path(os.path.realpath(self.home / relative)), Path(os.path.realpath(self.repo / repo_relative)))

    def all_home_links(self):
        return [path for path in self.home.rglob('*') if path.is_symlink()]

    def assert_no_old_links(self):
        old_roots = [os.path.realpath(self.repo) + '/' + name + '/' for name in old_package_names(self.moves)]
        for link in self.all_home_links():
            destination = layout_migrations.link_destination(link)[1] + '/'
            self.assertFalse(any(destination.startswith(root) for root in old_roots), (link, destination))

    def backups(self):
        return list((self.home / '.local/state/pabu-dotfiles/backups').glob('layout-0001-*'))

    # The same scenarios on both platforms.

    def test_dry_run_plans_changes_and_touches_nothing(self):
        before = self.snapshot()
        result = self.migrate('--dry-run')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('relink ~/' + self.sample, result.stdout)
        self.assertIn('nothing changed', result.stdout)
        self.assertEqual(before, self.snapshot())
        self.assertFalse(self.version_file().exists())

    def test_apply_sets_version_and_second_run_changes_nothing(self):
        result = self.migrate('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.version_file().read_text().strip(), str(LATEST))
        self.assert_no_old_links()
        self.assert_points_to(self.sample, self.sample_source)
        self.assertEqual(self.stow_conflicts(), '')
        manifest = (self.backups()[0] / 'manifest.txt').read_text()
        self.assertIn(str(self.home / self.sample), manifest)
        self.assertTrue((self.backups()[0] / self.sample).is_symlink())
        before = self.snapshot()
        for args in (('--yes',), ('--dry-run',)):
            result = self.migrate(*args)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertNotIn('relink', result.stdout)
        self.assertEqual(before, self.snapshot())
        # The migration on its own is idempotent too, not only the runner.
        result = self.run_migration_script('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('nothing to change', result.stdout)
        self.assertEqual(before, self.snapshot())

    def test_foreign_symlink_and_regular_file_are_left_alone(self):
        elsewhere = self.base / 'elsewhere.toml'
        elsewhere.write_text('not ours')
        foreign = self.home / '.config/starship.toml'
        foreign.unlink()
        foreign.symlink_to(elsewhere)
        regular = self.home / self.regular
        regular.unlink()
        regular.write_text('local edit')
        result = self.migrate('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(os.readlink(foreign), str(elsewhere))
        self.assertEqual(elsewhere.read_text(), 'not ours')
        self.assertEqual(regular.read_text(), 'local edit')
        self.assertFalse(regular.is_symlink())
        self.assertIn('leave ~/.config/starship.toml: points outside the old package paths', result.stdout)
        self.assertIn(f'leave ~/{self.regular}: not a symlink', result.stdout)
        self.assertEqual(self.version_file().read_text().strip(), str(LATEST))

    def test_mismatch_stops_before_any_change(self):
        source = self.repo / self.sample_source
        shutil.rmtree(source) if source.is_dir() else source.unlink()
        before = self.snapshot()
        for args in (('--dry-run',), ('--yes',)):
            result = self.migrate(*args)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('STOP:', result.stdout)
            self.assertIn('Restore that file in the checkout', result.stdout)
        self.assertEqual(before, self.snapshot())
        self.assertFalse(self.version_file().exists())

    def test_machine_newer_than_repository_is_an_error(self):
        self.version_file().parent.mkdir(parents=True)
        self.version_file().write_text(f'{LATEST + 1}\n')
        before = self.snapshot()
        result = self.migrate('--yes')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('downgrades are not supported', result.stderr)
        self.assertEqual(before, self.snapshot())

    def test_machine_already_at_version_skips_migration(self):
        self.version_file().parent.mkdir(parents=True)
        self.version_file().write_text(f'{LATEST}\n')
        before = self.snapshot()
        result = self.migrate('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn('relink', result.stdout)
        self.assertEqual(before, self.snapshot())


@unittest.skipUnless(shutil.which('stow'), 'GNU Stow is required for layout migration tests')
class OmarchyLayoutTests(LayoutFixture, unittest.TestCase):
    moves = OMARCHY_MOVES
    sample = '.config/nvim/init.lua'
    sample_source = 'shared/nvim/.config/nvim/init.lua'
    regular = '.config/yazi/theme.toml'

    def stow_old_layout(self):
        ignores = [f'--ignore={rule}' for rule in layout_migrations.stow_ignore_rules(self.repo)]
        subprocess.run(['stow', '--no-folding', f'--dir={self.repo}', f'--target={self.home}', *ignores,
                        *old_package_names(self.moves)], check=True, capture_output=True)
        self.assertTrue((self.home / self.sample).is_symlink())

    def migrate(self, *args):
        return subprocess.run([sys.executable, '-B', str(self.repo / 'setup/linux/omarchy/layout_migrations.py'), *args],
                              env=self.env, text=True, capture_output=True)

    def run_migration_script(self, *args, script='0001-platform-layout.py'):
        return subprocess.run([sys.executable, '-B', str(self.repo / 'setup/linux/omarchy/migrations' / script),
                               *args], env=self.env, text=True, capture_output=True)

    def test_migration_0002_has_nothing_to_relink(self):
        result = self.migrate('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Layout 0002: nothing to change', result.stdout)
        self.assertEqual(self.version_file().read_text().strip(), str(LATEST))

    def stow_conflicts(self):
        spec = __import__('importlib.util').util.spec_from_file_location('fixture_bootstrap', REPO / 'setup/linux/omarchy/omarchy_bootstrap.py')
        bootstrap = __import__('importlib.util').util.module_from_spec(spec)
        spec.loader.exec_module(bootstrap)
        ignores = [f'--ignore={rule}' for rule in bootstrap.ignore_patterns(self.repo)]
        output = ''
        for command in bootstrap.stow_commands(self.repo, self.home, bootstrap.PACKAGES, *ignores):
            result = subprocess.run([*command, '--simulate', '--verbose=1'], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            output += ''.join(line for line in result.stderr.splitlines(True) if 'CONFLICT' in line)
        self.assertEqual(bootstrap.conflicts_for(self.repo, self.home), [])
        return output

    def test_hold_to_quit_plugin_moves_to_the_plugins_folder(self):
        result = self.migrate('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for name in ('manifest.json', 'Service.qml', 'i18n/en.json'):
            self.assert_points_to(f'{HOLD}/{name}', f'linux/omarchy/plugins/pabu.hold-to-quit/{name}')
        self.assert_points_to('.config/pabu-dotfiles/omarchy/bindings.lua',
                              'linux/omarchy/omarchy-desktop/.config/pabu-dotfiles/omarchy/bindings.lua')
        self.assertFalse((self.repo / 'omarchy-desktop').exists())


@unittest.skipUnless(shutil.which('stow'), 'GNU Stow is required for layout migration tests')
class MacOSLayoutTests(LayoutFixture, unittest.TestCase):
    moves = MACOS_MOVES
    # Stow folds directories on macOS, so the link is the whole folder.
    sample = '.config/nvim'
    sample_source = 'shared/nvim/.config/nvim'
    regular = '.zshrc'

    def stow_old_layout(self):
        # Herdr writes runtime state through the folded link into the checkout;
        # Git leaves it behind when the tracked files move.
        subprocess.run(['stow', f'--dir={self.repo}', f'--target={self.home}', *old_package_names(self.moves)],
                       check=True, capture_output=True)
        self.assertTrue((self.home / self.sample).is_symlink())
        self.assertTrue((self.home / '.config/herdr-app').is_symlink())
        (self.home / '.config/herdr-app/session.json').write_text('runtime state')
        # Bootstrap links the archive utility with an absolute path.
        (self.home / ARCHIVE).parent.mkdir(parents=True)
        (self.home / ARCHIVE).symlink_to(self.repo / 'scripts/migrate-stale-projects.sh')

    def to_layout(self, version):
        if version == 1:
            # Untracked files stay where they are when Git moves tracked ones.
            leftover = self.repo / 'herdr-app/.config/herdr-app/session.json'
            kept = leftover.read_bytes() if leftover.exists() else None
            if kept is not None:
                leftover.unlink()
        super().to_layout(version)
        if version == 1 and kept is not None:
            leftover.parent.mkdir(parents=True)
            leftover.write_bytes(kept)

    def migrate(self, *args):
        return subprocess.run(['bash', str(self.repo / 'setup/macos/layout-migrations.sh'), *args],
                              env=self.env, text=True, capture_output=True)

    def run_migration_script(self, *args, script='0001-platform-layout.sh'):
        return subprocess.run(['bash', str(self.repo / 'setup/macos/migrations' / script), *args],
                              env=self.env, text=True, capture_output=True)

    def stow_conflicts(self):
        output = ''
        for folder, packages in (('shared', SHARED), ('macos', ('aerospace', 'borders', 'zsh'))):
            result = subprocess.run(['stow', '--simulate', '--restow', '--verbose=1', f'--dir={self.repo / folder}',
                                     f'--target={self.home}', *packages], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            output += ''.join(line for line in result.stderr.splitlines(True) if 'CONFLICT' in line)
        return output

    def test_leftover_runtime_files_follow_the_folded_link(self):
        result = self.migrate('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('move leftover herdr-app/.config/herdr-app/session.json', result.stdout)
        self.assertEqual((self.home / '.config/herdr-app/session.json').read_text(), 'runtime state')
        self.assert_points_to('.config/herdr-app', 'shared/herdr-app/.config/herdr-app')
        self.assertFalse((self.repo / 'herdr-app').exists())
        self.assert_points_to('.zshrc', 'macos/zsh/.zshrc')

    def test_leftover_that_collides_stops_before_any_change(self):
        leftover = self.repo / 'herdr-app/.config/herdr-app/settings.json'
        leftover.write_text('{"rewritten": true}')
        before = self.snapshot()
        result = self.migrate('--yes')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Keep one of them', result.stdout)
        self.assertEqual(before, self.snapshot())

    def archive_backups(self):
        return list((self.home / '.local/state/pabu-dotfiles/backups').glob('layout-0002-*'))

    def test_archive_link_follows_the_moved_script(self):
        result = self.migrate('--dry-run')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f'Layout 0002: relink ~/{ARCHIVE} -> {self.repo.resolve()}/scripts/macos/', result.stdout)
        self.assertEqual(os.readlink(self.home / ARCHIVE), str(self.repo / 'scripts/migrate-stale-projects.sh'))
        result = self.migrate('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        # The link keeps its absolute form, as bootstrap creates it.
        self.assertEqual(os.readlink(self.home / ARCHIVE),
                         str(self.repo.resolve() / 'scripts/macos/migrate-stale-projects.sh'))
        backup = self.archive_backups()[0]
        self.assertEqual(os.readlink(backup / ARCHIVE), str(self.repo / 'scripts/migrate-stale-projects.sh'))
        self.assertIn(str(self.home / ARCHIVE), (backup / 'manifest.txt').read_text())
        before = self.snapshot()
        result = self.run_migration_script('--yes', script='0002-platform-scripts.sh')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Layout 0002: nothing to change', result.stdout)
        self.assertEqual(before, self.snapshot())

    def test_relative_archive_link_stays_relative(self):
        link = self.home / ARCHIVE
        link.unlink()
        link.symlink_to(os.path.relpath(self.repo / 'scripts/migrate-stale-projects.sh', link.parent))
        result = self.migrate('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(os.readlink(link).startswith('/'))
        self.assert_points_to(ARCHIVE, 'scripts/macos/migrate-stale-projects.sh')

    def test_foreign_archive_link_and_regular_file_are_left_alone(self):
        for kind in ('foreign', 'regular'):
            with self.subTest(kind=kind):
                link = self.home / ARCHIVE
                link.unlink(missing_ok=True)
                if kind == 'foreign':
                    elsewhere = self.base / 'my-archive-tool.sh'
                    elsewhere.write_text('#!/bin/zsh\n')
                    link.symlink_to(elsewhere)
                else:
                    link.write_text('local copy')
                before = os.readlink(link) if link.is_symlink() else link.read_text()
                result = self.run_migration_script('--yes', script='0002-platform-scripts.sh')
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(f'leave ~/{ARCHIVE}', result.stdout)
                self.assertEqual(before, os.readlink(link) if link.is_symlink() else link.read_text())
                self.assertEqual(self.archive_backups(), [])

    def test_archive_link_without_its_new_source_stops_before_any_change(self):
        (self.repo / 'scripts/macos/migrate-stale-projects.sh').unlink()
        link = os.readlink(self.home / ARCHIVE)
        result = self.migrate('--yes')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('scripts/macos/migrate-stale-projects.sh is missing', result.stdout)
        # Migration 0001 succeeded and is recorded; 0002 changed nothing.
        self.assertEqual(self.version_file().read_text().strip(), '1')
        self.assertEqual(os.readlink(self.home / ARCHIVE), link)
        self.assertEqual(self.archive_backups(), [])

    def test_bootstrap_dry_run_then_apply_with_stubbed_macos(self):
        """Run the macOS bootstrap's layout and Stow phase on its own."""
        text = (self.repo / 'setup/macos/bootstrap.sh').read_text()
        prelude = text.partition('\nfind_brew() {')[0]
        phase = text.partition('# BEGIN layout and Stow phase')
        functions = phase[0][phase[0].index('\nresolve_path() {'):]
        section = phase[2].partition('# END layout and Stow phase')[0]
        script = self.base / 'stow-phase.sh'
        script.write_text(prelude + functions + section + '\nconfigure_archive_migration_link\n')
        stubs = self.base / 'bin'
        stubs.mkdir()
        for name, body in (('uname', 'echo Darwin'), ('sw_vers', 'echo 26.0')):
            (stubs / name).write_text(f'#!/bin/bash\n{body}\n')
            (stubs / name).chmod(0o755)
        env = {**self.env, 'PATH': f'{stubs}:{os.environ["PATH"]}', 'TMPDIR': str(self.base)}

        def bootstrap(*args):
            return subprocess.run(['bash', str(script), '--local-pass', '--repo-dir', str(self.repo), *args],
                                  env=env, text=True, capture_output=True)
        before = self.snapshot()
        result = bootstrap('--dry-run')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('relink ~/.config/nvim', result.stdout)
        self.assertIn(f'relink ~/{ARCHIVE}', result.stdout)
        self.assertIn('Dry run: the layout migration relinks', result.stdout)
        self.assertNotIn('Conflicting targets', result.stdout)
        self.assertEqual(before, self.snapshot())
        result = bootstrap('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.version_file().read_text().strip(), str(LATEST))
        self.assert_no_old_links()
        self.assert_points_to('.aerospace.toml', 'macos/aerospace/.aerospace.toml')
        self.assert_points_to(ARCHIVE, 'scripts/macos/migrate-stale-projects.sh')
        self.assert_points_to('.claude/statusline.sh', 'shared/claude/.claude/statusline.sh')
        before = self.snapshot()
        result = bootstrap('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Archive utility link is current', result.stdout)
        self.assertEqual(before, self.snapshot())


class StowGroupingTests(unittest.TestCase):
    def test_one_stow_run_per_folder_and_unique_names(self):
        spec = __import__('importlib.util').util.spec_from_file_location('grouping_bootstrap', REPO / 'setup/linux/omarchy/omarchy_bootstrap.py')
        bootstrap = __import__('importlib.util').util.module_from_spec(spec)
        spec.loader.exec_module(bootstrap)
        commands = bootstrap.stow_commands(Path('/repo'), Path('/home'))
        self.assertEqual([(command[3], command[4]) for command in commands], [
            ('--dir=/repo/shared', '--target=/home'),
            ('--dir=/repo/linux/omarchy', '--target=/home'),
            ('--dir=/repo/linux/omarchy/plugins', '--target=/home/.config/omarchy/plugins/pabu.hold-to-quit')])
        self.assertTrue(all('--no-folding' in command for command in commands))
        with self.assertRaisesRegex(RuntimeError, 'unique'):
            bootstrap.stow_commands(Path('/repo'), Path('/home'), ('shared/nvim', 'linux/omarchy/nvim'))


if __name__ == '__main__':
    unittest.main()
