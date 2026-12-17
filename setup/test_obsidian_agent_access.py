"""Verify settings preservation, repeatability, and failure before mutation."""

import json
import os
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent / "macos"))
import obsidian_agent_access as access  # noqa: E402


class AgentAccessTests(unittest.TestCase):
    def test_codex_profile_is_reproducible_and_scoped(self):
        socket = Path('/Users/a user/.obsidian-cli.sock')
        result = access.codex_config('', socket)
        config = tomllib.loads(result)
        self.assertEqual(config['features'], {'network_proxy': True})
        self.assertEqual(config['default_permissions'], 'obsidian')
        self.assertEqual(config['permissions']['obsidian']['extends'], ':workspace')
        self.assertEqual(config['permissions']['obsidian']['network']['unix_sockets'],
                         {str(socket): 'allow'})
        self.assertEqual(access.codex_config(result, socket), result)

    def test_codex_preserves_user_owned_profile(self):
        with self.assertRaises(ValueError):
            access.codex_config('model = "custom"\n', Path('/tmp/socket'))

    def test_claude_preserves_socket_entries_and_sandbox_state(self):
        source = json.dumps({'statusLine': {'type': 'command', 'command': 'keep'},
                             'sandbox': {'enabled': False, 'network': {'allowUnixSockets': ['/tmp/other']}}})
        result = access.claude_config(source, Path('/tmp/socket'))
        config = json.loads(result)
        self.assertFalse(config['sandbox']['enabled'])
        self.assertEqual(config['sandbox']['network']['allowUnixSockets'], ['/tmp/other', '/tmp/socket'])
        self.assertEqual(config['statusLine']['command'], 'keep')
        self.assertEqual(access.claude_config(result, Path('/tmp/socket')), result)

    def test_plan_rejects_bad_second_config_before_writing_first(self):
        with tempfile.TemporaryDirectory(dir=os.path.realpath(tempfile.gettempdir())) as directory:
            root = Path(directory)
            codex, claude = root/'codex', root/'claude'
            codex.mkdir()
            claude.mkdir()
            original = access.codex_config('', Path('/tmp/previous-socket'))
            (codex/'obsidian.config.toml').write_text(original)
            (claude/'settings.json').write_text('{broken')
            with patch.dict('os.environ', CODEX_HOME=str(codex), CLAUDE_CONFIG_DIR=str(claude)), patch.object(access.sys, 'platform', 'darwin'):
                with self.assertRaises(ValueError):
                    access.main(['--yes'])
            self.assertEqual((codex/'obsidian.config.toml').read_text(), original)
            self.assertFalse((codex/'obsidian.config.toml.obsidian-access.bak').exists())

    def test_preview_apply_and_repeat(self):
        with tempfile.TemporaryDirectory(dir=os.path.realpath(tempfile.gettempdir())) as directory:
            root = Path(directory)
            codex, claude = root/'codex', root/'claude'
            codex.mkdir()
            global_config = codex/'config.toml'
            global_config.write_text('# keep this byte for byte\nmodel = "custom"\n')
            original = global_config.read_bytes()
            with patch.dict('os.environ', CODEX_HOME=str(codex), CLAUDE_CONFIG_DIR=str(claude)), patch.object(access.sys, 'platform', 'darwin'):
                self.assertEqual(access.main(['--dry-run']), 0)
                self.assertFalse((codex/'obsidian.config.toml').exists())
                self.assertEqual(global_config.read_bytes(), original)
                self.assertEqual(access.main(['--yes']), 0)
                paths = [codex/'obsidian.config.toml', claude/'settings.json']
                before = [(p.read_bytes(), p.stat().st_mtime_ns) for p in paths]
                self.assertEqual(access.main(['--yes']), 0)
                self.assertEqual(before, [(p.read_bytes(), p.stat().st_mtime_ns) for p in paths])
                self.assertEqual(global_config.read_bytes(), original)

    def test_backup_preserves_original_and_rejects_overwrite(self):
        with tempfile.TemporaryDirectory(dir=os.path.realpath(tempfile.gettempdir())) as directory:
            path = Path(directory)/'settings.json'
            path.write_text('{}')
            access.write_config(path, '{}', '{"keep":true}')
            self.assertEqual(path.with_name('settings.json.obsidian-access.bak').read_text(), '{}')
            with self.assertRaises(ValueError):
                access.write_config(path, '{"keep":true}', '{}')
            self.assertEqual(path.read_text(), '{"keep":true}')


if __name__ == '__main__':
    unittest.main()
