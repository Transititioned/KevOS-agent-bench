"""Both research modes apply and display the same two research principles. No live API calls."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from scripts import kevos_book_harness as harness
from ui import app_ui, bridge

STANDARD_OUTPUT = """# Research brief

## Practitioner Viewpoints
General practitioner colour.

## Contrarian Perspectives
- Standard challenge. https://example.org/standard

## Perspective Map
- Nursing, Japan, Japanese: ward report.

## Research Gaps
Standard gap.
"""
TRUFFLE_OUTPUT = """# Truffle Hound

## Findings
No finding earns space yet.

## Contrarian Perspectives
- Truffle challenge. https://example.org/truffle

Research by one municipal team points the other way.

## Perspective Map
- Payroll clerks, France, French: trade journal.
"""


class ResearchPrinciplesTests(unittest.TestCase):
    def run_mission(self, tmp: str, output: str, **options):
        """Run a real mission through the UI callback with only the API client mocked."""
        create = Mock(return_value=SimpleNamespace(status="completed", output_text=output, usage=None, output=[]))
        client = SimpleNamespace(responses=SimpleNamespace(create=create))
        real_run_dir = lambda run_id: Path(tmp) / "runs" / run_id / "kevos-book"
        callbacks = {fn.fn.__name__: fn.fn for fn in app_ui.build_app().fns.values()}
        with patch.object(harness, "_client", return_value=(client, "test-model")), \
                patch.object(harness, "_run_dir", side_effect=real_run_dir), \
                patch.object(bridge, "ROOT", Path(tmp)), \
                patch.dict("os.environ", {"OPENAI_BACKGROUND_RESPONSES": "0"}):
            mode = "Truffle Hound" if options.get("truffle_hound") else "Standard"
            # Challenge toggles are left on for Truffle Hound to prove they are ignored there.
            toggles = (True, True) if options.get("truffle_hound") else (False, False)
            shown = callbacks["handle_run_mission"]("Chapter", "Question", "", False, *toggles, mode)
            loaded = callbacks["handle_load_run"](shown[9])
        return create, shown, loaded

    def test_both_modes_send_the_same_principles_and_exact_headings(self):
        prompts = {}
        with tempfile.TemporaryDirectory() as tmp:
            for name, output, truffle in (("standard", STANDARD_OUTPUT, False), ("truffle", TRUFFLE_OUTPUT, True)):
                create, _, _ = self.run_mission(tmp, output, truffle_hound=truffle)
                prompts[name] = [call.kwargs["input"] for call in create.call_args_list]
        # Call counts are unchanged: four standard stages, one Truffle Hound pass.
        self.assertEqual(len(prompts["standard"]), 4)
        self.assertEqual(len(prompts["truffle"]), 1)
        for name in prompts:
            with self.subTest(mode=name):
                self.assertEqual(prompts[name][0].count(harness.RESEARCH_PRINCIPLES), 1)
        for later_stage in prompts["standard"][1:]:
            self.assertNotIn(harness.RESEARCH_PRINCIPLES, later_stage)
        for phrase in ("counterexamples, implementation failures", "Never manufacture disagreement", "false balance",
                       "disciplines, countries, languages, frontline practitioners, independent experts",
                       "less visible professional communities", "count as one perspective",
                       "`## Contrarian Perspectives`", "`## Perspective Map`"):
            self.assertIn(phrase, harness.RESEARCH_PRINCIPLES)

    def test_truffle_hound_stays_bounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            create, _, _ = self.run_mission(tmp, TRUFFLE_OUTPUT, truffle_hound=True)
        create.assert_called_once()
        request = create.call_args.kwargs
        self.assertEqual((request["max_tool_calls"], request["max_output_tokens"]), (8, 5000))
        self.assertIn("including both sections, under 600 words", request["input"])
        self.assertNotIn("Selective Re-Research Decision", request["input"])

    def test_contrarian_tab_and_perspective_map_show_for_both_modes_when_run_and_reloaded(self):
        for truffle, output, challenge, perspective in (
                (False, STANDARD_OUTPUT, "Standard challenge.", "Nursing, Japan"),
                (True, TRUFFLE_OUTPUT, "Truffle challenge.", "Payroll clerks, France")):
            with self.subTest(truffle=truffle), tempfile.TemporaryDirectory() as tmp:
                _, shown, loaded = self.run_mission(tmp, output, truffle_hound=truffle)
                for result in (shown, loaded):
                    self.assertIn(perspective, result[1])
                    self.assertIn(challenge, result[3])
                    self.assertNotIn(perspective, result[3])
                    self.assertNotIn("General practitioner colour", result[3])
                    self.assertNotIn("Search trace", result[3])
                if truffle:
                    self.assertIn("points the other way", shown[3])

    def test_test_mode_shows_both_sections_in_both_modes(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(harness, "ROOT", Path(tmp)), \
                patch.object(bridge, "ROOT", Path(tmp)):
            for truffle in (False, True):
                with self.subTest(truffle=truffle):
                    result = bridge.run_mission_backend("", topic="Q", mock_mode=True, truffle_hound=truffle)
                    content = result["artifacts"]["research"]["content"]
                    self.assertIn("## Perspective Map", content)
                    tab = bridge.extract_contrarian_perspectives(content)
                    self.assertIn("## Contrarian Perspectives", tab)
                    self.assertNotIn("Perspective Map", tab)

    def test_extractor_keeps_prose_and_labels_but_stops_at_plain_perspective_map(self):
        tab = bridge.extract_contrarian_perspectives(
            "**Contrarian Perspectives**\nResearch by Tanaka found the opposite.\n**Limitations:** one site.\n"
            "Last challenge.\n\n**Perspective Map**\nMap line.\n")
        for kept in ("Research by Tanaka", "one site", "Last challenge."):
            self.assertIn(kept, tab)
        self.assertNotIn("Map line", tab)


if __name__ == "__main__":
    unittest.main()
