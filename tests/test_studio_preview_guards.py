from __future__ import annotations

import unittest
from pathlib import Path


class StudioPreviewGuardTests(unittest.TestCase):
    """
    Regression checks for Studio preview requests during source loading.
    """

    def setUp(self) -> None:
        self.source = (
            Path(__file__).parents[1] / "src" / "bricklib" / "api" / "ui" / "app.js"
        ).read_text(encoding="utf-8")

    def test_document_preview_waits_for_source_before_snapshot(self) -> None:
        function_source = _function_source(self.source, "renderDocumentPreviewPane")

        self.assertIn("if (!tabSourceReady(tab))", function_source)
        self.assertLess(
            function_source.index("if (!tabSourceReady(tab))"),
            function_source.index("editorPreviewRenderSnapshot(tab)"),
        )

    def test_document_preview_request_is_guarded(self) -> None:
        function_source = _function_source(self.source, "ensureDocumentPreview")

        self.assertIn("if (!tabSourceReady(tab))", function_source)
        self.assertLess(
            function_source.index("if (!tabSourceReady(tab))"),
            function_source.index('sendJson("/api/previews/document/draft"'),
        )

    def test_bams_inspection_and_preview_queue_wait_for_source(self) -> None:
        for function_name in (
            "ensureBamsStepInspection",
            "refreshBamsStepInspection",
            "queueBamsStepPreviews",
        ):
            with self.subTest(function_name=function_name):
                function_source = _function_source(self.source, function_name)
                self.assertIn("if (!tabSourceReady(tab))", function_source)

    def test_bams_inspection_reset_invalidates_pending_requests(self) -> None:
        function_source = _function_source(self.source, "resetBamsStepInspection")

        self.assertIn("bamsInspectionRequestId", function_source)
        self.assertIn("resetBamsStepPreviewQueue()", function_source)


def _function_source(source: str, function_name: str) -> str:
    marker = f"function {function_name}"
    start = source.index(marker)
    next_function = source.find("\nfunction ", start + len(marker))
    if next_function == -1:
        return source[start:]
    return source[start:next_function]


if __name__ == "__main__":
    unittest.main()
