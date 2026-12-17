"""Test the Impeccable phase with a fake npx and no network access."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]

# Writes the copy a real `impeccable install --providers=...` would write.
FAKE_NPX = '''#!/bin/bash
printf '%s\\n' "$*" >> "$HOME/npx-calls"
case "$*" in *--providers=codex*) dir="$HOME/.agents/skills/impeccable" ;;
  *--providers=claude*) dir="$HOME/.claude/skills/impeccable" ;; esac
mkdir -p "$dir/scripts"
printf '#!/bin/bash\nprintf "%%s\\n" "$*" >> "$HOME/impeccable-calls"\n' > "$dir/scripts/impeccable"
chmod +x "$dir/scripts/impeccable"
printf -- '---\\nname: impeccable\\n---\\n%s\\n' "$*" > "$dir/SKILL.md"
'''


class ImpeccablePhaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="dotfiles-impeccable-")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.home = root / "home"
        self.bin = root / "bin"
        self.home.mkdir()
        self.bin.mkdir()
        self.tool("npx", FAKE_NPX)
        self.env = dict(os.environ, HOME=str(self.home), PATH=f"{self.bin}:/usr/bin:/bin",
                        IMPECCABLE_TOOL_DIRS="")
        self.env.pop("CLAUDE_CONFIG_DIR", None)
        self.link = self.home / ".claude/skills/impeccable"
        self.shared = self.home / ".agents/skills/impeccable"

    def tool(self, name, body="#!/bin/bash\nexit 0\n"):
        (self.bin / name).write_text(body)
        (self.bin / name).chmod(0o755)

    def run_phase(self, *args):
        return subprocess.run(["/bin/bash", str(REPO / "scripts/shared/setup-impeccable.sh"), *args],
                              env=self.env, text=True, capture_output=True)

    def calls(self):
        path = self.home / "npx-calls"
        return path.read_text().splitlines() if path.exists() else []

    def test_skips_without_agent_cli(self):
        result = self.run_phase("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("skipped", result.stdout)
        self.assertEqual(self.calls(), [])

    def test_dry_run_writes_nothing(self):
        self.tool("claude")
        result = self.run_phase("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Would run: npx -y impeccable install --providers=codex", result.stdout)
        self.assertEqual(self.calls(), [])
        self.assertFalse((self.home / ".claude").exists())

    def test_claude_links_to_shared_copy(self):
        self.tool("claude")
        self.tool("codex")
        result = self.run_phase("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(os.readlink(self.link), "../../.agents/skills/impeccable")
        self.assertIn("--providers=codex", (self.shared / "SKILL.md").read_text())
        codex_call, claude_call = self.calls()
        self.assertNotIn("--no-hooks", codex_call)
        self.assertIn("--providers=claude", claude_call)

    def test_telemetry_is_turned_off(self):
        self.tool("claude")
        result = self.run_phase("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.home / "impeccable-calls").read_text(), "telemetry off\n")

    def test_codex_hooks_need_codex(self):
        self.tool("claude")
        self.run_phase("--yes")
        self.assertIn("--no-hooks", self.calls()[0])
        self.assertNotIn("--no-hooks", self.calls()[1])

    def test_rerun_keeps_install_and_upgrade_protects_shared_copy(self):
        self.tool("claude")
        self.run_phase("--yes")
        self.run_phase("--yes")
        self.assertEqual(len(self.calls()), 2)
        result = self.run_phase("--yes", "--upgrade")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--force", self.calls()[2])
        self.assertTrue(self.link.is_symlink())
        self.assertIn("--providers=codex", (self.shared / "SKILL.md").read_text())

    def test_foreign_claude_skill_is_left_in_place(self):
        self.tool("claude")
        self.shared.mkdir(parents=True)
        (self.shared / "SKILL.md").write_text("---\nname: impeccable\n---\n")
        self.link.mkdir(parents=True)
        (self.link / "SKILL.md").write_text("---\nname: something-else\n---\n")
        result = self.run_phase("--yes")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("left in place", result.stderr)
        self.assertTrue((self.link / "SKILL.md").exists())


if __name__ == "__main__":
    unittest.main()
