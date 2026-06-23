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

    def test_document_editor_supports_set_inventory_sections(self) -> None:
        self.assertIn('"set-inventory"', self.source)
        self.assertIn("renderDocumentSetInventoryEditor", self.source)
        self.assertIn("renderDocumentInventoryRenderingEditor", self.source)
        self.assertIn("defaultDocumentInventoryLayout", self.source)
        self.assertIn("defaultDocumentInventoryRendering", self.source)
        self.assertIn('["Add set inventory", "set-inventory"]', self.source)

    def test_document_editor_separates_manual_and_image_sources(self) -> None:
        section_editor_source = _function_source(
            self.source,
            "renderDocumentSectionEditor",
        )
        image_source_selector_source = _function_source(
            self.source,
            "renderDocumentImageSourceTypeSelector",
        )
        image_source_editor_source = _function_source(
            self.source,
            "renderDocumentSectionSourceEditor",
        )

        self.assertIn('"manual"', section_editor_source)
        self.assertIn("renderDocumentManualSectionEditor", self.source)
        self.assertIn('["Add manual", "manual"]', self.source)
        self.assertNotIn("renderDocumentImageSourceTypeSelector", section_editor_source)
        self.assertIn('["image-directory", "image-list"]', image_source_selector_source)
        self.assertNotIn('"manual"', image_source_selector_source)
        self.assertIn(
            "renderDocumentImageSourceTypeSelector",
            image_source_editor_source,
        )

    def test_document_final_drop_zones_are_only_empty_for_empty_lists(self) -> None:
        section_source = _function_source(self.source, "renderDocumentSectionsEditor")
        layer_source = _function_source(self.source, "renderDocumentLayerList")

        self.assertIn("sections.length === 0", section_source)
        self.assertIn("layers.length === 0", layer_source)
        self.assertNotIn("sections.length, true", section_source)
        self.assertNotIn("layers.length, true", layer_source)

    def test_document_sections_are_collapsible(self) -> None:
        section_editor_source = _function_source(
            self.source,
            "renderDocumentSectionEditor",
        )

        self.assertIn("documentSectionExpanded", section_editor_source)
        self.assertIn("document-section-toggle", section_editor_source)
        self.assertIn("setDocumentSectionExpanded", self.source)


def _function_source(source: str, function_name: str) -> str:
    marker = f"function {function_name}"
    start = source.index(marker)
    next_function = source.find("\nfunction ", start + len(marker))
    if next_function == -1:
        return source[start:]
    return source[start:next_function]


if __name__ == "__main__":
    unittest.main()
