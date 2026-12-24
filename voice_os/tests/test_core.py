"""Pure-Python unit tests for Voice OS core logic (runnable on Windows & Linux)."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent_manager import AgentManager, AgentRegistryError  # noqa: E402
from dictation.openwhisper_backend import cleanup_punctuation_local  # noqa: E402
from models import AgentConfig  # noqa: E402
from quota_guard import QuotaGuard  # noqa: E402


class TestVoiceOSCore(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.registry_path = Path(self._tmp.name) / "agents.json"
        shutil.copy2(ROOT / "agents.json", self.registry_path)
        self.manager = AgentManager(self.registry_path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_preloaded_agents_exist(self) -> None:
        ids = {a.id for a in self.manager.list_agents()}
        self.assertIn("jarvis", ids)
        self.assertIn("ultron", ids)
        self.assertIn("arc-luna-lunasight", ids)

    def test_add_edit_duplicate_delete_flow(self) -> None:
        new_agent = AgentConfig(
            id="chem-coach",
            name="CHEM COACH",
            domain="Chemistry Tutor",
            system_prompt="Explain reactions concisely.",
            accent_color="#0D9488",
            voice_preset="en-US-JennyNeural",
            hotkey="ctrl+alt+c",
            gemini_free_model="gemini-3.5-flash-lite",
            vision_on_demand=True,
            dictation_enabled=True,
            grounding_enabled=False,
        )
        added = self.manager.add_agent(new_agent)
        self.assertEqual(added.id, "chem-coach")

        # Duplicate must clear hotkey to avoid conflict
        dup = self.manager.duplicate_agent("chem-coach")
        self.assertEqual(dup.hotkey, "")
        self.assertTrue(dup.id.startswith("chem-coach-copy-"))

        # Update name
        dup.name = "CHEM COACH PRO"
        updated = self.manager.update_agent(dup.id, dup)
        self.assertEqual(updated.name, "CHEM COACH PRO")

        # Reload from disk verifies atomic persistence
        reloaded = AgentManager(self.registry_path)
        self.assertIsNotNone(reloaded.get_agent("chem-coach"))
        self.assertEqual(reloaded.get_agent(dup.id).name, "CHEM COACH PRO")

        # Delete cloned and new agents
        self.manager.delete_agent(dup.id)
        self.manager.delete_agent("chem-coach")
        self.assertIsNone(self.manager.get_agent("chem-coach"))

    def test_hotkey_conflict_rejected(self) -> None:
        conflict = AgentConfig(
            id="dup-hotkey",
            name="Conflict",
            domain="Test",
            system_prompt="Test",
            hotkey="ctrl+alt+j",  # Reserved by jarvis
        )
        with self.assertRaises(AgentRegistryError):
            self.manager.add_agent(conflict)

    def test_dictation_hotkey_conflict_rejected(self) -> None:
        conflict = AgentConfig(
            id="dup-dict",
            name="Conflict",
            domain="Test",
            system_prompt="Test",
            hotkey="ctrl+alt+d",  # Reserved for dictation
        )
        with self.assertRaises(AgentRegistryError):
            self.manager.add_agent(conflict)

    def test_export_and_import_json(self) -> None:
        export_path = Path(self._tmp.name) / "export.json"
        self.manager.export_json(export_path)
        data = json.loads(export_path.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(data["agents"]), 3)

        self.manager.import_json(export_path, merge=False)
        self.assertGreaterEqual(len(self.manager.list_agents()), 3)

    def test_quota_guard_429_cooldown(self) -> None:
        guard = QuotaGuard(default_cooldown_seconds=10, min_request_gap_seconds=0.0)
        allowed, wait, _ = guard.can_send()
        self.assertTrue(allowed)
        self.assertEqual(wait, 0)

        guard.record_request()
        cd = guard.record_rate_limit("HTTP 429 RESOURCE_EXHAUSTED retry in 25s")
        self.assertEqual(cd, 25)

        allowed2, wait2, reason = guard.can_send()
        self.assertFalse(allowed2)
        self.assertGreaterEqual(wait2, 20)
        self.assertIn("429", reason)

        stats = guard.stats()
        self.assertEqual(stats["requests_today"], 1)
        self.assertEqual(stats["requests_last_minute"], 1)

        guard.clear_cooldown()
        allowed3, _, _ = guard.can_send()
        self.assertTrue(allowed3)

    def test_local_punctuation_cleanup(self) -> None:
        self.assertEqual(cleanup_punctuation_local("hello   world , test"), "Hello world, test.")
        self.assertEqual(cleanup_punctuation_local(""), "")


if __name__ == "__main__":
    unittest.main()
