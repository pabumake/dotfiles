"""Exercise setup against isolated vaults, including repeat runs and local edits."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]


class WikiSetupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="obsidian-wiki-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.vault = self.root / "vault with spaces"

    def invoke(self, *args):
        return subprocess.run(["bash", str(REPO / "scripts/shared/setup-obsidian-llm-wiki.sh"),
                               "--vault", str(self.vault), *args], text=True, capture_output=True)

    def snapshot(self):
        if not self.vault.exists():
            return {}
        return {str(p.relative_to(self.vault)): (os.readlink(p) if p.is_symlink() else
                (p.read_bytes(), p.stat().st_mtime_ns) if p.is_file() else None)
                for p in self.vault.rglob("*")}

    def test_missing_vault_preview_is_read_only(self):
        result = self.invoke("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Create directory: 01-inbox", result.stdout)
        self.assertFalse(self.vault.exists())

    def test_fresh_setup_and_repeat_preserve_learned_history(self):
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        config = json.loads((self.vault / ".obsidian/app.json").read_text())
        self.assertEqual(config["newFileFolderPath"], "01-inbox")
        log = self.vault / "10-machine/IMPROVEMENTS.md"
        log.write_text(log.read_text() + "\n## A learned lesson\nKeep this.\n")
        before = self.snapshot()
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before, self.snapshot())

    def test_existing_instructions_and_human_notes_are_preserved(self):
        self.vault.mkdir()
        (self.vault / "AGENTS.md").write_text("My local instructions\n")
        human = self.vault / "02-knowledge"
        human.mkdir()
        (human / "note.md").write_text("Human original\n")
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Preserve local instructions", result.stdout)
        self.assertEqual((self.vault / "AGENTS.md").read_text(), "My local instructions\n")
        self.assertEqual((human / "note.md").read_text(), "Human original\n")
        state = json.loads((self.vault / "10-machine/.setup-state.json").read_text())
        self.assertIn("AGENTS.md", state["pending_review"])
        self.assertNotIn("AGENTS.md", state["applied"])

    def test_configuration_keeps_unrelated_values_and_backup(self):
        folder = self.vault / ".obsidian"
        folder.mkdir(parents=True)
        original = b'{"unrelated":{"keep":true}}\n'
        (folder / "app.json").write_bytes(original)
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        config = json.loads((folder / "app.json").read_text())
        self.assertEqual(config["unrelated"], {"keep": True})
        self.assertEqual(config["newFileFolderPath"], "01-inbox")
        backups = list((self.vault / "10-machine/.setup-backups").glob("*.json"))
        self.assertEqual([p.read_bytes() for p in backups], [original])

    def test_existing_new_note_folder_leaves_configuration_unchanged(self):
        folder = self.vault / ".obsidian"
        folder.mkdir(parents=True)
        config = folder / "app.json"
        # Shape of a baseline vault that already files new notes into its inbox.
        original = (b'{\n  "promptDelete": false,\n  "attachmentFolderPath": "_system/attachments",\n'
                    b'  "newFileLocation": "folder",\n  "newFileFolderPath": "01-inbox",\n'
                    b'  "propertiesInDocument": "visible"\n}')
        config.write_bytes(original)
        before = config.stat().st_mtime_ns
        result = self.invoke("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("app.json", result.stdout)
        self.assertEqual(config.read_bytes(), original)
        self.assertEqual(config.stat().st_mtime_ns, before)
        self.assertFalse((self.vault / "10-machine/.setup-backups").exists())

    def test_other_new_note_folder_is_kept(self):
        folder = self.vault / ".obsidian"
        folder.mkdir(parents=True)
        original = b'{"newFileLocation":"folder","newFileFolderPath":"Inbox"}\n'
        (folder / "app.json").write_bytes(original)
        self.assertEqual(self.invoke("--yes").returncode, 0)
        self.assertEqual((folder / "app.json").read_bytes(), original)

    def test_state_drops_entries_for_retired_template_paths(self):
        state_path = self.vault / "10-machine/.setup-state.json"
        state_path.parent.mkdir(parents=True)
        state_path.write_text(json.dumps({"format": 1, "applied": {"old-area/AGENTS.md": "0" * 64}}))
        self.assertEqual(self.invoke("--yes").returncode, 0)
        state = json.loads(state_path.read_text())
        self.assertNotIn("old-area/AGENTS.md", state["applied"])
        self.assertIn("10-machine/AGENTS.md", state["applied"])

    def test_malformed_configuration_changes_nothing(self):
        folder = self.vault / ".obsidian"
        folder.mkdir(parents=True)
        (folder / "app.json").write_text("{broken")
        before = self.snapshot()
        result = self.invoke("--yes")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(before, self.snapshot())

    def test_redirected_targets_are_rejected_before_writes(self):
        self.vault.mkdir()
        outside = self.root / "outside"
        outside.mkdir()
        (self.vault / "10-machine").symlink_to(outside, target_is_directory=True)
        before = self.snapshot()
        result = self.invoke("--yes")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("symlink", result.stderr)
        self.assertEqual(before, self.snapshot())
        self.assertEqual(list(outside.iterdir()), [])

    def test_preview_does_not_run_tools_or_mutate_existing_files(self):
        self.assertEqual(self.invoke("--yes").returncode, 0)
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        for tool in ("obsidian", "git", "curl", "npm", "node", "rg", "jq", "pdftotext"):
            path = bin_dir / tool
            path.write_text("#!/bin/sh\necho unexpected-execution >&2\nexit 99\n")
            path.chmod(0o755)
        before = self.snapshot()
        result = subprocess.run(["bash", str(REPO / "scripts/shared/setup-obsidian-llm-wiki.sh"),
                                 "--vault", str(self.vault), "--dry-run"],
                                env={**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"},
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("unexpected-execution", result.stderr)
        self.assertEqual(before, self.snapshot())

    def test_changed_managed_instructions_remain_local(self):
        self.assertEqual(self.invoke("--yes").returncode, 0)
        instructions = self.vault / "AGENTS.md"
        instructions.write_text(instructions.read_text() + "\nLocal refinement.\n")
        before = instructions.read_bytes()
        self.assertEqual(self.invoke("--yes").returncode, 0)
        self.assertEqual(instructions.read_bytes(), before)

    def test_template_upgrade_updates_only_unchanged_managed_files(self):
        fixture = self.root / "setup"
        fixture.mkdir()
        shutil.copy(REPO / "setup/shared/obsidian_llm_wiki.py", fixture)
        shutil.copytree(REPO / "setup/shared/obsidian-llm-wiki", fixture / "obsidian-llm-wiki")
        script = fixture / "obsidian_llm_wiki.py"
        def apply():
            return subprocess.run(["python3", "-B", str(script), "--vault", str(self.vault), "--yes"],
                                  capture_output=True, text=True)
        self.assertEqual(apply().returncode, 0)
        target = self.vault / "10-machine/AGENTS.md"
        target.write_text(target.read_text() + "Local refinement.\n")
        for name in ("AGENTS.md", "10-machine/AGENTS.md", "10-machine/IMPROVEMENTS.md"):
            template = fixture / "obsidian-llm-wiki" / name
            template.write_text(template.read_text() + "New template guidance.\n")
        self.assertEqual(apply().returncode, 0)
        self.assertIn("New template guidance.", (self.vault / "AGENTS.md").read_text())
        self.assertNotIn("New template guidance.", target.read_text())
        self.assertNotIn("New template guidance.", (self.vault / "10-machine/IMPROVEMENTS.md").read_text())

    def test_missing_vault_is_never_guessed(self):
        result = subprocess.run(["bash", str(REPO / "scripts/shared/setup-obsidian-llm-wiki.sh"), "--dry-run"],
                                stdin=subprocess.DEVNULL, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Ask the user", result.stderr)

    def test_both_bootstraps_expose_switches(self):
        for script in ("setup/bootstrap.sh", "setup/bootstrap-omarchy.sh"):
            result = subprocess.run(["bash", str(REPO / script), "--help"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            for option in ("--obsidian-llm-wiki", "--obsidian-vault", "--skip-skills"):
                self.assertIn(option, result.stdout)


if __name__ == "__main__":
    unittest.main()
