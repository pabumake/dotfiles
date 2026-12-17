"""Run the Bash test of the zsh archive utility in scripts/macos/.

The utility needs zsh, Homebrew's rsync 3 and BSD stat, so the test runs only
on a Mac that has them.
"""
from pathlib import Path
import os
import platform
import subprocess
import unittest

TEST = Path(__file__).with_name('migrate-stale-projects.test.sh')
RSYNC = '/opt/homebrew/bin/rsync'


@unittest.skipUnless(platform.system() == 'Darwin' and os.access('/bin/zsh', os.X_OK)
                     and os.access(RSYNC, os.X_OK), f'needs macOS, /bin/zsh and {RSYNC}')
class MigrateStaleProjectsTests(unittest.TestCase):
    def test_bash_suite(self):
        result = subprocess.run(['/bin/bash', str(TEST)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
