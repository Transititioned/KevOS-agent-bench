from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from scripts import kevos_book_harness as harness


class BackgroundResponsesTests(unittest.TestCase):
    def _client(self, created, retrieved=()):
        client = SimpleNamespace(responses=SimpleNamespace(
            create=Mock(return_value=created), retrieve=Mock(side_effect=list(retrieved))))
        return client

    def test_background_completion_returns_text_and_usage(self):
        client = self._client(SimpleNamespace(id="resp-1", status="queued"), [
            SimpleNamespace(id="resp-1", status="in_progress"),
            SimpleNamespace(id="resp-1", status="completed", output_text="Done", usage={"total_tokens": 9}),
        ])
        with patch.dict("os.environ", {"OPENAI_BACKGROUND_RESPONSES": "1", "OPENAI_TIMEOUT_SECONDS": "600"}), \
             patch.object(harness, "_client", return_value=(client, "model")), \
             patch.object(harness.time, "sleep", return_value=None):
            text, metadata = harness._response("prompt", web_search=True, include_metadata=True, stage="Research")
        self.assertEqual(text, "Done")
        self.assertEqual(metadata["usage"], {"total_tokens": 9})
        client.responses.create.assert_called_once()
        self.assertTrue(client.responses.create.call_args.kwargs["background"])
        self.assertEqual(client.responses.create.call_args.kwargs["tools"], [{"type": "web_search"}])
        self.assertEqual(client.responses.retrieve.call_count, 2)

    def test_background_terminal_failure_reports_stage_status_and_id(self):
        client = self._client(SimpleNamespace(id="resp-bad", status="failed"))
        with patch.dict("os.environ", {"OPENAI_BACKGROUND_RESPONSES": "1"}), \
             patch.object(harness, "_client", return_value=(client, "model")):
            with self.assertRaisesRegex(RuntimeError, "Research.*status=failed.*resp-bad"):
                harness._response("prompt", stage="Research")
        client.responses.create.assert_called_once()
        client.responses.retrieve.assert_not_called()

    def test_background_timeout_reports_status_and_never_resubmits(self):
        client = self._client(SimpleNamespace(id="resp-slow", status="queued"), [
            SimpleNamespace(id="resp-slow", status="in_progress")])
        with patch.dict("os.environ", {"OPENAI_BACKGROUND_RESPONSES": "1", "OPENAI_TIMEOUT_SECONDS": "1"}), \
             patch.object(harness, "_client", return_value=(client, "model")), \
             patch.object(harness.time, "perf_counter", side_effect=[0, 0, 2, 2]), \
             patch.object(harness.time, "sleep", return_value=None):
            with self.assertRaisesRegex(TimeoutError, "Research.*status=in_progress.*resp-slow"):
                harness._response("prompt", stage="Research")
        client.responses.create.assert_called_once()

    def test_synchronous_path_remains_single_create_without_background_flag(self):
        client = self._client(SimpleNamespace(output_text="Sync"))
        with patch.dict("os.environ", {}, clear=True), \
             patch.object(harness, "_client", return_value=(client, "model")):
            self.assertEqual(harness._response("prompt"), "Sync")
        client.responses.create.assert_called_once_with(model="model", input="prompt")
        client.responses.retrieve.assert_not_called()


if __name__ == "__main__":
    unittest.main()
