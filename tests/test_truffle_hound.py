from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from scripts import kevos_book_harness as harness
from ui import app_ui, bridge


class TruffleHoundTests(unittest.TestCase):
    def test_one_bounded_request_replaces_standard_discovery_and_preserves_native_queries(self):
        query = "生成AI 実証実験 終了後 見直し"
        response = SimpleNamespace(
            status="completed",
            output_text="# Truffle Hound\n\nNo finding earns space yet.",
            usage={"total_tokens": 91},
            output=[SimpleNamespace(type="web_search_call", action=SimpleNamespace(queries=[query]))],
        )
        create = Mock(return_value=response)
        client = SimpleNamespace(responses=SimpleNamespace(create=create))
        with tempfile.TemporaryDirectory() as tmp, patch.object(harness, "_client", return_value=(client, "test-model")), \
                patch.object(harness, "_run_dir", side_effect=lambda run_id: Path(tmp) / run_id), \
                patch.dict("os.environ", {"OPENAI_BACKGROUND_RESPONSES": "0"}):
            result = harness.run_book_mission("We already covered training.", topic="What persisted?",
                                             research_queries=[query], run_id="truffle-test", truffle_hound=True)
            artifact = result["artifacts"]["research"]
            self.assertEqual(set(result["artifacts"]), {"research"})
            self.assertEqual(Path(artifact["path"]).name, "truffle-hound.md")
            self.assertEqual(Path(artifact["path"]).read_text(encoding="utf-8").strip(), artifact["content"].strip())
        create.assert_called_once()
        request = create.call_args.kwargs
        self.assertEqual(request["tools"], [{"type": "web_search"}])
        self.assertEqual(request["max_tool_calls"], 8)
        self.assertEqual(request["max_output_tokens"], 5000)
        self.assertIn("Start in original local languages.", request["input"])
        self.assertIn(query, request["input"])
        self.assertIn("We already covered training.", request["input"])
        self.assertNotIn("Perspective-Guided Discovery", request["input"])
        self.assertIn(f"## Search directions sent\n\n- {query}", artifact["content"])
        self.assertIn("Built-in tool call limit requested: 8", artifact["content"])
        self.assertIn("Web tool calls reported: 1", artifact["content"])
        self.assertIn(f"- Search query: {query}", artifact["content"])
        self.assertIn("No finding earns space yet.", artifact["content"])
        self.assertEqual(result["research_metadata"]["usage"]["total_tokens"], 91)

    def test_mock_mission_appears_in_saved_runs_and_exports_only_its_own_brief(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(harness, "ROOT", Path(tmp)), \
                patch.object(bridge, "ROOT", Path(tmp)):
            result = bridge.run_mission_backend("Chapter angle", topic="One test question", mock_mode=True, truffle_hound=True)
            self.assertTrue(result["success"])
            self.assertIn(result["run_id"], bridge.list_saved_runs())
            saved = bridge.load_previous_run(result["run_id"])
            self.assertTrue(saved["success"])
            self.assertEqual(set(saved["artifacts"]), {"research"})
            report = Path(saved["download_path"]).read_text(encoding="utf-8")
            self.assertIn("No web searches were sent", report)
            self.assertNotIn("Adversarial Review", report)

    def test_ui_defaults_to_standard_and_offers_truffle_hound(self):
        app = app_ui.build_app()
        radios = [component for component in app.get_config_file()["components"] if component["type"] == "radio"]
        mode = next(component for component in radios if component["props"]["label"] == "Mission type")
        self.assertEqual(mode["props"]["value"], "Standard")
        self.assertIn(["Truffle Hound", "Truffle Hound"], [list(choice) for choice in mode["props"]["choices"]])
        toggle = next(function for function in app.fns.values() if function.fn.__name__ == "update_mission_fields")
        controls, challenge, rerearch = toggle.fn("Truffle Hound")
        self.assertTrue(controls["visible"])
        self.assertFalse(challenge["visible"])
        self.assertFalse(rerearch["visible"])
        self.assertFalse(toggle.fn("Standard")[0]["visible"])
        callback = next(function for function in app.fns.values() if function.fn.__name__ == "handle_run_mission")
        self.assertEqual(len(callback.inputs), 14)
        for field in callback.inputs[-2:]:
            self.assertEqual(field.get_block_name(), "checkboxgroup")
        with tempfile.TemporaryDirectory() as tmp, patch.object(harness, "ROOT", Path(tmp)), \
                patch.object(bridge, "ROOT", Path(tmp)):
            output = callback.fn("Chapter baseline", "Question", "Find a documented handoff.", True, False, False,
                                 "Truffle Hound", "Work psychology", "France", "French", 1980, 2015,
                                 ["Academic research and archives"], ["Place or region", "Publication years"])
        self.assertEqual(len(output), 12)
        self.assertIn("TEST MODE COMPLETED", output[0])
        self.assertIn("No web searches were sent", output[1])
        for text in ("Field or discipline: Work psychology", "Place or region: France (required)", "languages: French (preferred)",
                     "publication year: 1980 (required)", "publication year: 2015 (required)", "Academic research and archives (preferred)",
                     "Shortlist only sources that meet every required setting", "Find a documented handoff."):
            self.assertIn(text, output[1])

    def test_ui_rejects_reversed_years_for_truffle_hound_and_ignores_hidden_fields_for_standard(self):
        app = app_ui.build_app()
        callback = next(function for function in app.fns.values() if function.fn.__name__ == "handle_run_mission")
        scope = ("Work psychology", "France", "French", 2025, 2000, ["Practitioner writing"], ["Publication years"])
        with patch.object(app_ui, "run_mission_backend", return_value={"success": False, "error": "Stop here"}) as run:
            result = callback.fn("Chapter", "Question", "Original notes", False, False, False, "Truffle Hound", *scope)
            self.assertIn("first publication year", result[0])
            run.assert_not_called()
            callback.fn("Chapter", "Question", "Original notes", False, False, False, "Standard", *scope)
            self.assertEqual(run.call_args.kwargs["additional_directions"], "Original notes")

    def test_ui_rejects_an_empty_required_source_selection_before_research(self):
        app = app_ui.build_app()
        callback = next(function for function in app.fns.values() if function.fn.__name__ == "handle_run_mission")
        with patch.object(app_ui, "run_mission_backend") as run:
            result = callback.fn("Chapter", "Question", "", False, False, False, "Truffle Hound",
                                 "Work psychology", "France", "French", None, None, [], ["Source types"])
        self.assertIn("Fill in or untick these required settings: Source types", result[0])
        run.assert_not_called()

    def test_micro_mission_rejects_extra_paid_stages(self):
        with patch.object(harness, "_response") as response:
            with self.assertRaisesRegex(ValueError, "Choose Standard"):
                harness.run_book_mission(topic="Question", truffle_hound=True, enable_research_challenge=True)
        response.assert_not_called()
