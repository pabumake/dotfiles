"""scripts/macos/key-repeat.sh against a stubbed defaults command."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tests import REPO

SCRIPT = REPO / 'scripts/macos/key-repeat.sh'
# A defaults stand-in: one file per domain and key under $DEFAULTS_STATE.
DEFAULTS = r'''#!/bin/bash
command="$1" domain="$2" key="$3"
file="${DEFAULTS_STATE}/${domain}.${key}"
case "${command}" in
  read) [ -f "${file}" ] || exit 1; cat "${file}" ;;
  write) value="$5"; [ "$4" = -bool ] && { [ "${value}" = false ] && value=0 || value=1; }; printf '%s\n' "${value}" > "${file}" ;;
  delete) rm -f "${file}" ;;
esac
'''
UNAME = '#!/bin/bash\nif [ "$*" = "-s" ]; then echo Darwin; exit 0; fi\nexec /usr/bin/uname "$@"\n'


class KeyRepeatTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='key-repeat-')
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.prefs = base / 'prefs'
        self.prefs.mkdir()
        bin_dir = base / 'bin'
        bin_dir.mkdir()
        for name, body in (('defaults', DEFAULTS), ('uname', UNAME)):
            (bin_dir / name).write_text(body)
            (bin_dir / name).chmod(0o755)
        self.backups = base / 'state/pabu-dotfiles/backups/key-repeat'
        self.env = {**os.environ, 'PATH': f'{bin_dir}:{os.environ["PATH"]}',
                    'DEFAULTS_STATE': str(self.prefs), 'XDG_STATE_HOME': str(base / 'state')}

    def run_script(self, *args):
        result = subprocess.run(['/bin/bash', str(SCRIPT), *args], env=self.env,
                                text=True, capture_output=True, stdin=subprocess.DEVNULL)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def pref(self, domain, key):
        path = self.prefs / f'{domain}.{key}'
        return path.read_text().strip() if path.exists() else None

    def prefs_snapshot(self):
        return {path.name: path.read_text() for path in self.prefs.iterdir()}

    def test_dry_run_reports_without_prompting_or_writing(self):
        output = self.run_script('enable', '--dry-run')
        self.assertIn('Dry run: would ask:', output)
        self.assertIn('defaults write dev.herdr.app ApplePressAndHoldEnabled -bool false', output)
        self.assertEqual(self.prefs_snapshot(), {})
        self.assertFalse(self.backups.exists())

    def test_enable_turns_off_press_and_hold_then_restore_puts_it_back(self):
        self.run_script('enable', '--yes')
        self.assertEqual(self.pref('NSGlobalDomain', 'KeyRepeat'), '2')
        self.assertEqual(self.pref('NSGlobalDomain', 'InitialKeyRepeat'), '17')
        self.assertEqual(self.pref('dev.herdr.app', 'ApplePressAndHoldEnabled'), '0')
        self.assertIn('already matches', self.run_script('enable', '--yes'))
        self.run_script('restore', '--yes')
        self.assertEqual(self.prefs_snapshot(), {})

    def test_machine_with_only_key_repeat_set_gains_press_and_hold(self):
        # A Mac that ran the helper before press-and-hold was managed.
        (self.prefs / 'NSGlobalDomain.KeyRepeat').write_text('2\n')
        (self.prefs / 'NSGlobalDomain.InitialKeyRepeat').write_text('17\n')
        self.backups.mkdir(parents=True)
        (self.backups / 'original.tsv').write_text('KeyRepeat\t\nInitialKeyRepeat\t\n')
        output = self.run_script('enable', '--yes')
        self.assertNotIn('Log out and back in', output)
        self.assertIn('Quit and reopen dev.herdr.app', output)
        self.assertEqual(self.pref('dev.herdr.app', 'ApplePressAndHoldEnabled'), '0')
        self.assertEqual((self.backups / 'press-and-hold.tsv').read_text(), 'dev.herdr.app\t\n')
        self.run_script('restore', '--yes')
        self.assertEqual(self.prefs_snapshot(), {})

    def test_restore_keeps_an_explicit_original_value(self):
        (self.prefs / 'dev.herdr.app.ApplePressAndHoldEnabled').write_text('1\n')
        self.run_script('enable', '--yes')
        self.run_script('restore', '--yes')
        self.assertEqual(self.pref('dev.herdr.app', 'ApplePressAndHoldEnabled'), '1')


if __name__ == '__main__':
    unittest.main()
