"""scripts/shared/sunset.sh against a temporary home and checkout.

The checkout sits in a folder that is not named "dotfiles", and a second
checkout named "dotfiles" holds links that must survive: ownership comes from
the checkout the script runs in, not from a folder name.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parent.parent
HERDR = '.config/herdr/config.toml'
GHOSTTY = '.config/ghostty/config.ghostty'


class SunsetFixture:
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='dotfiles-sunset-')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.repo = self.base / 'checkout with spaces'
        for name in ('shared/sunset.sh', 'macos/sunset-packages.sh'):
            (self.repo / 'scripts' / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / 'scripts' / name, self.repo / 'scripts' / name)
        shutil.copytree(REPO / 'sunset/ghostty', self.repo / 'sunset/ghostty')
        self.home = self.base / 'home'
        for folder in ('.config/herdr', '.config/ghostty'):
            (self.home / folder).mkdir(parents=True)
        self.bin = self.base / 'bin'
        self.bin.mkdir()
        self.env = {**os.environ, 'HOME': str(self.home), 'PATH': f'{self.bin}:{os.environ["PATH"]}'}

    def stub(self, name, body):
        (self.bin / name).write_text(f'#!/bin/bash\n{body}\n')
        (self.bin / name).chmod(0o755)

    def link(self, relative, destination):
        """Link $HOME/relative to destination with a relative path, as Stow does."""
        path = self.home / relative
        path.symlink_to(os.path.relpath(destination, path.parent))
        return path

    def sunset(self, *args):
        return subprocess.run(['bash', str(self.repo / 'scripts/shared/sunset.sh'), *args],
                              env=self.env, text=True, capture_output=True)

    def snapshot(self):
        return {str(p): (os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else None)
                for root in (self.home, self.repo) for p in root.rglob('*')}


class LinuxSunsetTests(SunsetFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.stub('uname', 'echo Linux')
        # Stale: the package folder before retirement no longer exists.
        self.herdr = self.link(HERDR, self.repo / 'herdr/.config/herdr/config.toml')
        self.ghostty = self.link(GHOSTTY, self.repo / 'sunset/ghostty/.config/ghostty/config.ghostty')

    def test_dry_run_plans_removals_and_changes_nothing(self):
        before = self.snapshot()
        result = self.sunset('--dry-run')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f'Remove stale symlink: {self.herdr}', result.stdout)
        self.assertIn(f'DRY-RUN: rm {self.herdr}', result.stdout)
        self.assertIn(f'DRY-RUN: rm {self.ghostty}', result.stdout)
        self.assertIn('Omarchy bootstrap removes retired pacman packages', result.stdout)
        self.assertEqual(before, self.snapshot())

    def test_removes_owned_links_and_second_run_changes_nothing(self):
        result = self.sunset('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(os.path.lexists(self.herdr))
        self.assertFalse(os.path.lexists(self.ghostty))
        before = self.snapshot()
        for args in (('--yes',), ('--dry-run',), ()):
            result = self.sunset(*args)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertNotIn('Remove stale symlink', result.stdout)
        self.assertEqual(before, self.snapshot())

    def test_foreign_links_and_regular_files_are_left_alone(self):
        # Another checkout whose folder is named dotfiles, as the old glob expected.
        other = self.base / 'dotfiles/sunset/herdr/.config/herdr/config.toml'
        other.parent.mkdir(parents=True)
        other.write_text('other checkout')
        self.herdr.unlink()
        self.link(HERDR, other)
        self.ghostty.unlink()
        self.ghostty.write_text('local config')
        before = self.snapshot()
        result = self.sunset('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f'Leaving {self.herdr} alone', result.stdout)
        self.assertEqual(before, self.snapshot())

    def test_folded_folder_link_into_the_retired_package_is_removed(self):
        self.herdr.unlink()
        (self.home / '.config/herdr').rmdir()
        folder = self.link('.config/herdr', self.repo / 'herdr/.config/herdr')
        result = self.sunset('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(os.path.lexists(folder))

    def test_link_through_a_symlinked_checkout_path_is_owned(self):
        alias = self.base / 'alias'
        alias.symlink_to(self.repo)
        self.herdr.unlink()
        self.herdr.symlink_to(alias / 'herdr/.config/herdr/config.toml')
        result = self.sunset('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(os.path.lexists(self.herdr))


class MacOSSunsetTests(SunsetFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.stub('uname', 'echo Darwin')
        self.log = self.base / 'brew-log'
        self.env['BREW_LOG'] = str(self.log)

    def test_without_homebrew_only_links_are_removed(self):
        link = self.link(HERDR, self.repo / 'sunset/herdr/.config/herdr/config.toml')
        self.env['PATH'] = f'{self.bin}:/usr/bin:/bin'
        result = self.sunset('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Homebrew is not on PATH', result.stdout)
        self.assertFalse(os.path.lexists(link))

    def test_links_then_packages_for_each_tool(self):
        self.link(HERDR, self.repo / 'herdr/.config/herdr/config.toml')
        self.stub('brew', 'echo "$*" >> "$BREW_LOG"\n'
                          'case "$*" in "list --formula herdr"|"list --cask ghostty") exit 0 ;;'
                          ' list*) exit 1 ;; tap) exit 0 ;; esac')
        result = self.sunset('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        output = result.stdout
        self.assertLess(output.index('Retired: herdr (TUI)'), output.index('Remove stale symlink'))
        self.assertLess(output.index('Remove stale symlink'), output.index('Uninstall formula: herdr'))
        calls = self.log.read_text().splitlines()
        self.assertIn('uninstall --formula herdr', calls)
        self.assertIn('uninstall --cask ghostty', calls)
        self.assertNotIn('uninstall --formula cliamp', calls)


if __name__ == '__main__':
    unittest.main()
