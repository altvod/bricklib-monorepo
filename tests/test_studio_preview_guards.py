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
        self.index = (
            Path(__file__).parents[1] / "src" / "bricklib" / "api" / "ui" / "index.html"
        ).read_text(encoding="utf-8")
        self.styles = (
            Path(__file__).parents[1] / "src" / "bricklib" / "api" / "ui" / "styles.css"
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

    def test_document_export_preview_tab_uses_async_operations(self) -> None:
        modes_source = _function_source(self.source, "previewModesForTab")
        content_source = _function_source(self.source, "renderPreviewModeContent")
        start_source = _function_source(self.source, "startDocumentExportOperation")
        poll_source = _function_source(self.source, "pollDocumentExportOperation")

        self.assertIn('["export", "Export"]', modes_source)
        self.assertIn('mode === "export"', content_source)
        self.assertIn("renderDocumentExportPane", content_source)
        self.assertIn("startOperation", start_source)
        self.assertIn("/api/operations", self.source)
        self.assertIn("loadOperation", poll_source)
        self.assertIn("downloadOperationArtifact", poll_source)

    def test_video_export_preview_tab_uses_async_operations(self) -> None:
        modes_source = _function_source(self.source, "previewModesForTab")
        content_source = _function_source(self.source, "renderPreviewModeContent")
        start_source = _function_source(self.source, "startVideoExportOperation")
        poll_source = _function_source(self.source, "pollVideoExportOperation")

        self.assertIn('case "video"', modes_source)
        self.assertIn('["export", "Export"]', modes_source)
        self.assertIn("renderVideoExportPane", content_source)
        self.assertIn("startOperation", start_source)
        self.assertIn('kind: "video-draft"', start_source)
        self.assertIn("export_profile_id", start_source)
        self.assertIn("loadOperation", poll_source)
        self.assertIn("downloadOperationArtifact", poll_source)

    def test_export_operation_polling_refreshes_only_export_panes(self) -> None:
        document_render_source = _function_source(
            self.source,
            "renderDocumentExportPane",
        )
        document_refresh_source = _function_source(
            self.source,
            "refreshDocumentExportPane",
        )
        document_poll_source = _function_source(
            self.source,
            "pollDocumentExportOperation",
        )
        video_render_source = _function_source(self.source, "renderVideoExportPane")
        video_refresh_source = _function_source(self.source, "refreshVideoExportPane")
        video_poll_source = _function_source(self.source, "pollVideoExportOperation")

        self.assertIn(
            "pane.dataset.documentExportTabId = tab.tabId",
            document_render_source,
        )
        self.assertIn("data-document-export-tab-id", document_refresh_source)
        self.assertIn(
            "pane.replaceWith(renderDocumentExportPane(tab))",
            document_refresh_source,
        )
        self.assertIn("refreshDocumentExportPane(tab)", document_poll_source)
        self.assertNotIn("renderEditor()", document_poll_source)

        self.assertIn("pane.dataset.videoExportTabId = tab.tabId", video_render_source)
        self.assertIn("data-video-export-tab-id", video_refresh_source)
        self.assertIn(
            "pane.replaceWith(renderVideoExportPane(tab))",
            video_refresh_source,
        )
        self.assertIn("refreshVideoExportPane(tab)", video_poll_source)
        self.assertNotIn("renderEditor()", video_poll_source)

    def test_operations_main_panel_tab_is_registered(self) -> None:
        elements_source = self.source[
            self.source.index("const elements = {") : self.source.index(
                "function makeElement"
            )
        ]
        mode_source = _function_source(self.source, "setMainPanelMode")
        bind_source = _function_source(self.source, "bindEvents")

        self.assertIn('id="operations-tab"', self.index)
        self.assertIn('id="operations-panel"', self.index)
        self.assertIn("#operations-tab", elements_source)
        self.assertIn("#operations-panel", elements_source)
        self.assertIn("operations:", mode_source)
        self.assertIn('setMainPanelMode("operations")', bind_source)

    def test_operations_panel_uses_operation_registry(self) -> None:
        registry_source = self.source[
            self.source.index("const operationRegistry = {") : self.source.index(
                "async function downloadOperationArtifact"
            )
        ]
        render_source = _function_source(self.source, "renderOperationsPanel")
        card_source = _function_source(self.source, "renderOperationCard")
        cancel_source = _function_source(self.source, "cancelOperation")
        can_cancel_source = _function_source(self.source, "operationCanCancel")
        active_source = _function_source(self.source, "operationIsActive")
        status_source = _function_source(self.source, "operationStatusLabel")

        self.assertIn("globalSubscribers", registry_source)
        self.assertIn("subscribeOperations", registry_source)
        self.assertIn("hydrateOperationRegistry", registry_source)
        self.assertIn("operationIsActive", registry_source)
        self.assertIn("notifyOperationRegistrySubscribers", registry_source)
        self.assertIn("scheduleOperationPoll", registry_source)
        self.assertIn("operationRegistrySnapshots()", render_source)
        self.assertIn("renderOperationCard", render_source)
        self.assertIn("operation-card-cancel", card_source)
        self.assertIn("operationCanCancel(operation)", card_source)
        self.assertIn("requestOperationCancel(operationId)", cancel_source)
        self.assertIn('["queued", "running"]', can_cancel_source)
        self.assertIn('["queued", "running", "cancelling"]', active_source)
        self.assertIn('case "cancelling"', status_source)
        self.assertIn('case "cancelled"', status_source)

    def test_operations_panel_loads_backend_operation_list_on_startup(self) -> None:
        api_source = self.source[
            self.source.index("function loadOperation") : self.source.index(
                "const operationRegistry = {"
            )
        ]
        start_marker = "async function start()"
        start_position = self.source.index(start_marker)
        start_call_position = self.source.index(
            "start().catch(showError)",
            start_position,
        )
        start_source = self.source[start_position:start_call_position]
        hydrate_source = _function_source(self.source, "hydrateOperationRegistry")

        self.assertIn('return loadJson("/api/operations")', api_source)
        self.assertIn("subscribeOperations(renderOperationsPanel)", start_source)
        self.assertIn("loadOperations()", start_source)
        self.assertLess(
            start_source.index("subscribeOperations(renderOperationsPanel)"),
            start_source.index("loadOperations()"),
        )
        self.assertIn("hydrateOperationRegistry(payload.operations)", start_source)
        self.assertIn("operationRegistry.snapshots.clear()", hydrate_source)
        self.assertIn("operationRegistry.activeIds.clear()", hydrate_source)
        self.assertIn("scheduleOperationPoll()", hydrate_source)

    def test_operation_progress_widths_are_applied_directly(self) -> None:
        export_progress_source = _function_source(
            self.source, "renderOperationProgress"
        )
        compact_progress_source = _function_source(
            self.source,
            "renderCompactOperationProgressBar",
        )

        self.assertIn("fill.style.width", export_progress_source)
        self.assertIn("fill.style.width", compact_progress_source)
        self.assertNotIn("style: `width", export_progress_source)
        self.assertNotIn("style: `width", compact_progress_source)

    def test_operations_panel_progress_layout_keeps_bar_full_width(self) -> None:
        card_source = _function_source(self.source, "renderOperationCard")
        stage_source = _function_source(self.source, "renderOperationCardStageRow")

        self.assertIn("renderOperationCardStageRow", card_source)
        self.assertIn("renderCompactOperationProgressBar", card_source)
        self.assertIn("operation-card-stage-row", stage_source)
        self.assertIn("font-variant-numeric: tabular-nums", self.styles)
        self.assertIn(".operation-card-progress {\n  display: block;", self.styles)
        self.assertNotIn(
            ".operation-card-progress {\n"
            "  display: grid;\n"
            "  grid-template-columns: minmax(0, 1fr) auto;",
            self.styles,
        )

    def test_operation_cards_expand_task_details_without_nested_cards(self) -> None:
        card_source = _function_source(self.source, "renderOperationCard")
        details_source = _function_source(self.source, "renderOperationTaskDetails")
        row_source = _function_source(self.source, "renderOperationTaskRow")

        self.assertIn("operation-card-expand", card_source)
        self.assertIn('toggle.setAttribute("aria-expanded"', card_source)
        self.assertIn('toggle.setAttribute("aria-controls"', card_source)
        self.assertIn("renderOperationTaskDetails", card_source)
        self.assertIn("operation-card-task-details", details_source)
        self.assertIn('list.setAttribute("role", "list")', details_source)
        self.assertIn('row.setAttribute("role", "listitem")', row_source)
        self.assertNotIn('className: "operation-card"', details_source)
        self.assertNotIn('className: "operation-card"', row_source)

    def test_operation_task_hierarchy_handles_orphans_and_cycles(self) -> None:
        hierarchy_source = _function_source(self.source, "operationTaskRows")

        self.assertIn("parent_task_id", hierarchy_source)
        self.assertIn("const visited = new Set()", hierarchy_source)
        self.assertIn("appendTask(task, 0)", hierarchy_source)
        self.assertIn("compareOperationTasks", hierarchy_source)

    def test_operation_task_view_state_survives_polling_renders(self) -> None:
        registry_source = self.source[
            self.source.index("const operationRegistry = {") : self.source.index(
                "function trackOperation"
            )
        ]
        render_source = _function_source(self.source, "renderOperationsPanel")
        capture_source = _function_source(
            self.source,
            "captureOperationPanelViewState",
        )
        restore_source = _function_source(
            self.source,
            "restoreOperationPanelViewState",
        )
        prune_source = _function_source(self.source, "pruneOperationPanelViewState")

        self.assertIn("expandedIds: new Set()", registry_source)
        self.assertIn("taskScrollPositions: new Map()", registry_source)
        self.assertIn("captureOperationPanelViewState", render_source)
        self.assertIn("restoreOperationPanelViewState", render_source)
        self.assertIn("list.scrollTop", capture_source)
        self.assertIn("list.scrollTop = scrollTop", restore_source)
        self.assertIn("preventScroll: true", restore_source)
        self.assertIn("expandedIds.delete", prune_source)
        self.assertIn("taskScrollPositions.delete", prune_source)

    def test_operation_task_details_are_bounded_and_scrollable(self) -> None:
        self.assertIn(".operation-card-task-list {", self.styles)
        self.assertIn("max-height: min(320px, 42vh);", self.styles)
        self.assertIn("overflow-y: auto;", self.styles)
        self.assertIn("overscroll-behavior: contain;", self.styles)
        self.assertIn("--operation-task-depth", self.styles)

    def test_operation_task_progress_is_accessible(self) -> None:
        task_progress_source = _function_source(
            self.source,
            "renderOperationTaskProgressBar",
        )
        accessibility_source = _function_source(
            self.source,
            "configureProgressBarAccessibility",
        )

        self.assertIn("configureProgressBarAccessibility", task_progress_source)
        self.assertIn('bar.setAttribute("role", "progressbar")', accessibility_source)
        self.assertIn('bar.setAttribute("aria-valuenow"', accessibility_source)
        self.assertIn('bar.setAttribute("aria-valuemax"', accessibility_source)

    def test_structured_editors_update_content_from_current_draft(self) -> None:
        structured_source = _function_source(self.source, "applyStructuredAssetDraft")
        snapshot_source = _function_source(self.source, "currentEditorPreviewSnapshot")
        expected_draft_keys = {
            "applySetDraft": 'draftKey: "set"',
            "applyDocumentDraft": 'draftKey: "document"',
            "applyMaterialDraft": 'draftKey: "material"',
            "applyVariableDraft": 'draftKey: "variable-definition"',
            "applyDocumentExportProfileDraft": 'draftKey: "document-export-profile"',
            "applyVideoExportProfileDraft": 'draftKey: "video-export-profile"',
            "applyManualAnimationStyleDraft": 'draftKey: "manual-animation-style"',
            "applyVideoDraft": 'draftKey: "video"',
            "applyManualStyleDraft": 'draftKey: "manual-style"',
            "applyTransformTemplateDraft": 'draftKey: "transform-template"',
            "applyBrickGeometryDraft": 'draftKey: "brick-geometry"',
            "applyConnectionPrimitiveDraft": 'draftKey: "connection-primitive"',
            "applyConnectionPortDraft": 'draftKey: "connection-port"',
            "applyMaterializedBrickDraft": 'draftKey: "materialized-brick"',
            "applyCameraPresetDraft": 'draftKey: "camera-preset"',
            "applyLightingPresetDraft": 'draftKey: "lighting-preset"',
            "applyScenePresetDraft": 'draftKey: "scene-preset"',
            "applyPageFormatDraft": 'draftKey: "page-format"',
        }

        self.assertIn("setPendingStructuredDraft(tab, draftKey", structured_source)
        self.assertIn(
            'sendJson("/api/assets/render-structured-source"',
            structured_source,
        )
        self.assertIn("tab.content = result.content", structured_source)
        self.assertIn("data: result.data || {}", structured_source)
        self.assertIn("clearPendingStructuredDraft(tab, draftKey)", structured_source)
        self.assertIn("detail_data: sourceDataWithEffectiveTags", structured_source)
        self.assertNotIn("source_data:", structured_source)
        self.assertNotIn("updatedContent", structured_source)
        self.assertLess(
            structured_source.index("setPendingStructuredDraft(tab, draftKey"),
            structured_source.index('sendJson("/api/assets/render-structured-source"'),
        )
        self.assertIn("content: tab.content", snapshot_source)
        self.assertNotIn("documentSourceWithDraft", snapshot_source)

        for function_name, draft_key in expected_draft_keys.items():
            with self.subTest(function_name=function_name):
                function_source = _function_source(self.source, function_name)
                self.assertIn("applyStructuredAssetDraft", function_source)
                self.assertIn(draft_key, function_source)
                self.assertIn("normalizedDraft: normalized", function_source)
                self.assertNotIn("updatedContent:", function_source)

        self.assertIn("/api/assets/render-structured-source", self.source)

    def test_port_preview_drops_stale_match_options(self) -> None:
        ensure_source = _function_source(self.source, "ensurePortMatchOptions")
        helper_source = _function_source(self.source, "portPreviewOptionsAreCurrent")
        selected_source = _function_source(self.source, "portPreviewSelectedMatches")

        self.assertIn("optionsLoadingContentHash", ensure_source)
        self.assertIn(
            "preview.optionsLoadingContentHash === contentHash",
            ensure_source,
        )
        self.assertIn(
            "preview.optionsContentHash === stableStringHash(tab.content)",
            helper_source,
        )
        self.assertIn(
            "if (!portPreviewOptionsAreCurrent(tab, preview))",
            selected_source,
        )
        self.assertLess(
            selected_source.index("if (!portPreviewOptionsAreCurrent(tab, preview))"),
            selected_source.index("const groups = preview.options?.groups || []"),
        )

    def test_tag_edits_use_current_source_draft(self) -> None:
        tag_source = _function_source(self.source, "setAssetTagDraft")
        structured_source = _function_source(self.source, "applyStructuredAssetDraft")

        self.assertIn("waitForPendingStructuredSource(tab)", tag_source)
        self.assertIn("updated_content: targetBeforeRequest.content", tag_source)
        self.assertIn("nextSourceDraftSequence(targetBeforeRequest)", tag_source)
        self.assertIn("sourceDataWithEffectiveTags(tab, sourceData)", structured_source)
        self.assertIn("sourceDraftSequence(tab) !== sourceSequence", structured_source)

    def test_video_editor_canonicalizes_backend_clip_detail_data(self) -> None:
        type_source = _function_source(self.source, "normalizeVideoClipType")
        reference_source = _function_source(self.source, "videoAssetReferenceIdValue")
        from_yaml_source = _function_source(self.source, "videoClipFromYaml")
        normalize_source = _function_source(self.source, "normalizeVideoClipDraft")
        detail_source = _function_source(self.source, "videoClipDetailFromDraft")
        apply_source = _function_source(self.source, "applyVideoDraft")

        for clip_type in (
            "manual-animation-clip",
            "manual-clip",
            "composition-clip",
            "hold-clip",
        ):
            with self.subTest(clip_type=clip_type):
                self.assertIn(clip_type, type_source)

        self.assertIn('return "manual"', type_source)
        self.assertIn('return "hold"', type_source)
        self.assertIn('return "composition"', type_source)
        self.assertIn("value.asset_id || value.id ||", reference_source)
        self.assertIn("normalizeVideoClipType(value.type)", from_yaml_source)
        self.assertIn("videoAssetReferenceIdValue(value.manual", from_yaml_source)
        self.assertIn("normalizeVideoClipType(value?.type)", normalize_source)
        self.assertIn("detail.type = normalized.type", detail_source)
        self.assertIn("applyStructuredAssetDraft", apply_source)
        self.assertNotIn("videoSourceWithDraft", apply_source)

    def test_structure_context_menu_uses_asset_create_copy_modal(self) -> None:
        menu_source = _function_source(self.source, "structureContextMenuActions")
        modal_source = _function_source(self.source, "renderAssetCreateCopyModal")
        payload_source = _function_source(self.source, "assetCreateCopyPayload")

        self.assertIn("New ${assetType}", menu_source)
        self.assertIn("Copy ${asset.asset_type}", menu_source)
        self.assertIn('"Add manual"', menu_source)
        self.assertIn('"Add document"', menu_source)
        self.assertIn("Derive path from ID", modal_source)
        self.assertIn("copy_contents", payload_source)
        self.assertNotIn("gallery", menu_source.lower())

    def test_structure_create_copy_validation_uses_backend_endpoints(self) -> None:
        validate_source = _function_source(self.source, "validateAssetCreateCopyModal")
        run_source = _function_source(self.source, "runAssetCreateCopyModalAction")

        self.assertIn('"/api/assets/check-copy"', validate_source)
        self.assertIn('"/api/assets/check-create"', validate_source)
        self.assertIn('"/api/assets/copy"', run_source)
        self.assertIn('"/api/assets/create"', run_source)

    def test_structure_context_menu_does_not_rebuild_tree_on_open(self) -> None:
        menu_source = _function_source(self.source, "openStructureContextMenu")
        selection_source = _function_source(self.source, "updateStructureTreeSelection")

        self.assertIn("updateStructureTreeSelection()", menu_source)
        self.assertNotIn("renderTree()", menu_source)
        self.assertIn("data-tree-node-key", selection_source)
        self.assertIn("CSS.escape(state.selectedTreeNodeKey)", selection_source)

    def test_modal_overlay_dismiss_requires_pointer_start_on_overlay(self) -> None:
        dismiss_source = _function_source(self.source, "setupModalOverlayDismiss")
        create_copy_source = _function_source(self.source, "renderAssetCreateCopyModal")

        self.assertIn('overlay.addEventListener("pointerdown"', dismiss_source)
        self.assertIn("startedOnOverlay = event.target === overlay", dismiss_source)
        self.assertIn("!startedOnOverlay || event.target !== overlay", dismiss_source)
        self.assertIn("setupModalOverlayDismiss(overlay, dialog)", create_copy_source)

    def test_connection_port_enactments_use_dedicated_layout(self) -> None:
        style_source = (
            Path(__file__).parents[1] / "src" / "bricklib" / "api" / "ui" / "styles.css"
        ).read_text(encoding="utf-8")
        function_source = _function_source(
            self.source,
            "renderConnectionPortEnactmentEditor",
        )

        self.assertIn("connection-port-enactment", function_source)
        self.assertIn("connection-port-enactment-header", function_source)
        self.assertIn("connection-port-enactment-transformation", function_source)
        self.assertNotIn("connection-port-placement", function_source)
        self.assertNotIn("renderEditableAssetReference", function_source)
        self.assertIn(".connection-port-enactment", style_source)
        self.assertIn(".connection-port-enactment-transformation", style_source)

    def test_document_export_waits_for_source_before_snapshot(self) -> None:
        function_source = _function_source(
            self.source,
            "startDocumentExportOperation",
        )

        self.assertIn("if (!tabSourceReady(tab))", function_source)
        self.assertLess(
            function_source.index("if (!tabSourceReady(tab))"),
            function_source.index("currentEditorExportSnapshot(tab)"),
        )
        self.assertNotIn("editorPreviewRenderSnapshot(tab)", function_source)

    def test_exports_wait_for_structured_edits_and_use_current_content(self) -> None:
        function_source = _function_source(
            self.source,
            "currentEditorExportSnapshot",
        )

        self.assertIn("while (tab.pendingStructuredSourcePromise)", function_source)
        self.assertIn("await tab.pendingStructuredSourcePromise", function_source)
        self.assertIn("return currentEditorPreviewSnapshot(tab)", function_source)
        self.assertNotIn("editorPreviewDraft", function_source)

    def test_disabled_video_step_range_ignores_retained_counter_values(self) -> None:
        editor_source = _function_source(
            self.source,
            "renderVideoManualStepRangeEditor",
        )
        normalize_source = _function_source(
            self.source,
            "normalizeVideoStepRangeDraft",
        )
        serialize_source = _function_source(
            self.source,
            "videoStepRangeSourceObject",
        )

        self.assertIn("enabled: checked", editor_source)
        self.assertIn("fromStep: next.stepRange?.fromStep", editor_source)
        self.assertIn("toStep: next.stepRange?.toStep", editor_source)
        self.assertIn("const enabled = Boolean(value?.enabled)", normalize_source)
        self.assertIn("if (!normalized.enabled)", serialize_source)
        self.assertIn("return undefined", serialize_source)

    def test_video_export_waits_for_source_before_snapshot(self) -> None:
        function_source = _function_source(
            self.source,
            "startVideoExportOperation",
        )

        self.assertIn("if (!tabSourceReady(tab))", function_source)
        self.assertLess(
            function_source.index("if (!tabSourceReady(tab))"),
            function_source.index("currentEditorExportSnapshot(tab)"),
        )
        self.assertNotIn("editorPreviewRenderSnapshot(tab)", function_source)

    def test_document_export_panel_offers_single_file_formats_only(self) -> None:
        function_source = _function_source(self.source, "documentExportFormats")

        self.assertIn('"pdf"', function_source)
        self.assertIn('"docx"', function_source)
        self.assertNotIn('"images"', function_source)

    def test_document_export_running_state_uses_large_spinner(self) -> None:
        function_source = _function_source(
            self.source,
            "renderDocumentExportRunningState",
        )
        self.assertIn("document-export-spinner", function_source)
        self.assertIn(".document-export-spinner", self.styles)
        self.assertIn("52px", self.styles)

    def test_preview_image_urls_use_refreshable_seed(self) -> None:
        helper_source = _function_source(self.source, "previewImageUrl")
        settings_source = _function_source(self.source, "bindEvents")
        markup = (
            Path(__file__).parents[1] / "src" / "bricklib" / "api" / "ui" / "index.html"
        ).read_text(encoding="utf-8")

        self.assertIn("preview_seed", helper_source)
        self.assertIn("state.imageUrlSeed", helper_source)
        self.assertIn("refreshPreviewImageSeed", self.source)
        self.assertIn("refreshPreviewImages", settings_source)
        self.assertIn('id="refresh-preview-images"', markup)
        self.assertNotIn("image.src = previewState.previewUrl", self.source)
        self.assertNotIn("image.src = page.preview_url", self.source)
        self.assertIn(
            "image.src = previewImageUrl(previewState.previewUrl)", self.source
        )
        self.assertIn("image.src = previewImageUrl(page.preview_url)", self.source)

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

    def test_bams_preview_requests_are_manual_style_aware(self) -> None:
        key_source = _function_source(self.source, "bamsStepPreviewStateKey")
        load_source = _function_source(self.source, "loadBamsStepPreviews")
        queue_source = _function_source(self.source, "queueBamsStepPreviews")
        controls_source = _function_source(self.source, "renderBamsPreviewControls")

        self.assertIn('assetType: "manual-style"', controls_source)
        self.assertIn("bamsPreviewManualStyleId(tab)", key_source)
        self.assertIn("manualStyleId", queue_source)
        self.assertIn("payload.manual_style_id = job.manualStyleId", load_source)

    def test_bams_preview_images_open_zoom_modal(self) -> None:
        render_source = _function_source(self.source, "renderBamsStepPreviewElement")
        modal_source = _function_source(self.source, "renderManualStepPreviewModal")
        active_modal_source = _function_source(self.source, "renderActiveModal")

        self.assertIn("bams-step-preview-zoom-button", render_source)
        self.assertIn('createIcon("magnify"', render_source)
        self.assertIn("openManualStepPreviewModal", render_source)
        self.assertIn('type === "manual-step-preview-zoom"', active_modal_source)
        self.assertIn("manual-preview-modal-image", modal_source)

    def test_bams_preview_style_selector_has_own_layout_row(self) -> None:
        style_source = (
            Path(__file__).parents[1] / "src" / "bricklib" / "api" / "ui" / "styles.css"
        ).read_text(encoding="utf-8")
        bams_section_start = style_source.index(".bams-companion-section")
        bams_controls_start = style_source.index(".bams-preview-controls")
        bams_section_source = style_source[bams_section_start:bams_controls_start]

        self.assertIn(
            "grid-template-rows: auto auto minmax(0, 1fr);",
            bams_section_source,
        )

    def test_modals_are_viewport_capped_with_scrollable_body(self) -> None:
        style_source = (
            Path(__file__).parents[1] / "src" / "bricklib" / "api" / "ui" / "styles.css"
        ).read_text(encoding="utf-8")

        self.assertIn("max-height: calc(100vh - 48px);", style_source)
        self.assertIn(".modal-body", style_source)
        self.assertIn("overflow: auto;", style_source)
        self.assertIn(".manual-preview-modal", style_source)
        self.assertIn("max-height: calc(100vh - 170px);", style_source)

    def test_document_editor_supports_set_inventory_sections(self) -> None:
        inventory_rendering_source = _function_source(
            self.source,
            "renderDocumentInventoryRenderingEditor",
        )
        inventory_tile_style_source = _function_source(
            self.source,
            "renderDocumentInventoryTileStyleEditor",
        )
        inventory_count_label_source = _function_source(
            self.source,
            "renderDocumentInventoryCountLabelEditor",
        )

        self.assertIn('"set-inventory"', self.source)
        self.assertIn("renderDocumentSetInventoryEditor", self.source)
        self.assertIn("renderDocumentInventoryRenderingEditor", self.source)
        self.assertIn("defaultDocumentInventoryLayout", self.source)
        self.assertIn("defaultDocumentInventoryRendering", self.source)
        self.assertIn('["Add set inventory", "set-inventory"]', self.source)
        self.assertNotIn("Output padding", inventory_rendering_source)
        self.assertIn("Framing margin", inventory_rendering_source)
        self.assertIn("Spacing horizontal", inventory_tile_style_source)
        self.assertIn("Spacing vertical", inventory_tile_style_source)
        self.assertNotIn("Tile background", inventory_tile_style_source)
        self.assertNotIn("Padding top", inventory_tile_style_source)
        self.assertNotIn("Padding right", inventory_tile_style_source)
        self.assertNotIn("Padding bottom", inventory_tile_style_source)
        self.assertNotIn("Padding left", inventory_tile_style_source)
        self.assertIn('!== "square"', inventory_tile_style_source)
        self.assertIn(
            '["count_label", "placement", "anchor"]', inventory_count_label_source
        )
        self.assertIn(
            '["count_label", "placement", "offset_x"]', inventory_count_label_source
        )
        self.assertIn(
            '["count_label", "placement", "offset_y"]', inventory_count_label_source
        )
        self.assertIn('"top-center"', inventory_count_label_source)
        self.assertIn('"center-right"', inventory_count_label_source)

    def test_manual_count_label_editor_supports_all_text_anchors(self) -> None:
        function_source = _function_source(
            self.source, "renderManualTextPlacementEditor"
        )

        self.assertIn('"top-center"', function_source)
        self.assertIn('"center-left"', function_source)
        self.assertIn('"center-right"', function_source)
        self.assertIn('"bottom-center"', function_source)

    def test_manual_text_placement_editor_merges_sequential_field_edits(self) -> None:
        placement_source = _function_source(
            self.source, "renderManualTextPlacementEditor"
        )
        count_label_source = _function_source(
            self.source, "renderManualCountLabelEditor"
        )

        self.assertIn(
            "let current = normalizeManualTextPlacement(placement)",
            placement_source,
        )
        self.assertIn(
            "current = normalizeManualTextPlacement({ ...current, ...patch })",
            placement_source,
        )
        self.assertNotIn("{ ...normalized, offsetXPx: value }", placement_source)
        self.assertNotIn("{ ...normalized, offsetYPx: value }", placement_source)
        self.assertIn(
            "let current = normalizeManualCountLabel(value)",
            count_label_source,
        )
        self.assertIn(
            "current = normalizeManualCountLabel({ ...current, ...patch })",
            count_label_source,
        )

    def test_manual_compound_editors_avoid_stale_render_snapshots(self) -> None:
        text_style_source = _function_source(self.source, "renderManualTextStyleEditor")
        overlay_source = _function_source(
            self.source, "renderManualComplexOverlayEditor"
        )
        padding_source = _function_source(
            self.source, "renderManualPixelPaddingControls"
        )

        self.assertIn(
            "let current = normalizeManualTextStyle(style)", text_style_source
        )
        self.assertIn("emitFont", text_style_source)
        self.assertNotIn("{ ...normalized, fontSizePx: value }", text_style_source)
        self.assertIn(
            "let current = normalizeManualComplexOverlay(overlay)",
            overlay_source,
        )
        self.assertIn("emitPlacement", overlay_source)
        self.assertNotIn(
            "placement: { ...normalized.placement, offsetXPx: value }",
            overlay_source,
        )
        self.assertIn(
            "let current = normalizeManualPixelPadding(padding)", padding_source
        )
        self.assertIn(
            "current = normalizeManualPixelPadding({ ...current, ...patch })",
            padding_source,
        )

    def test_manual_render_output_editor_merges_sequential_field_edits(self) -> None:
        output_source = _function_source(
            self.source,
            "renderManualRenderOutputEditor",
        )
        box_source = _function_source(self.source, "renderManualOutputBoxBox")
        padding_source = _function_source(
            self.source,
            "renderManualOutputPaddingBox",
        )

        self.assertIn(
            "let current = normalizeManualRenderOutput(output)",
            output_source,
        )
        self.assertIn("const applySizePatch", output_source)
        self.assertIn("applySizePatch({ widthPx: value }", box_source)
        self.assertIn("applySizePatch({ heightPx: value }", box_source)
        self.assertNotIn("...output.size", box_source)
        self.assertIn(
            "let current = normalizeManualPhysicalPadding(output.padding)",
            padding_source,
        )
        self.assertIn(
            "let current = normalizeManualPixelPadding(output.padding)",
            padding_source,
        )

    def test_manual_render_style_editors_merge_sequential_field_edits(self) -> None:
        framing_source = _function_source(self.source, "renderManualFramingEditor")
        emphasis_source = _function_source(self.source, "renderManualEmphasisEditor")
        edge_source = _function_source(self.source, "renderManualEdgeStyleEditor")
        common_edge_source = _function_source(
            self.source,
            "renderSceneEdgeCommonFieldsForManual",
        )

        self.assertIn("let current = normalizeManualFraming(framing)", framing_source)
        self.assertNotIn("{ ...normalized, marginRatio: value }", framing_source)
        self.assertIn(
            "let current = normalizeManualEmphasis(emphasis)",
            emphasis_source,
        )
        self.assertNotIn("{ ...normalized, coefficient: value }", emphasis_source)
        self.assertIn(
            "let current = normalizedSceneEdgeStyleDraft(edgeStyle)",
            edge_source,
        )
        self.assertNotIn("{ ...edgeStyle, widthMm", common_edge_source)
        self.assertIn(
            "current = normalizedSceneEdgeStyleDraft({ ...current, ...patch })",
            common_edge_source,
        )

    def test_video_compound_editors_merge_sequential_field_edits(self) -> None:
        connection_styles_source = _function_source(
            self.source,
            "renderVideoConnectionAnimationStylesEditor",
        )
        connection_source = _function_source(
            self.source,
            "renderVideoConnectionAnimationStyleEditor",
        )
        rotation_source = _function_source(
            self.source,
            "renderVideoSubassemblyRotationStyleEditor",
        )
        transition_source = _function_source(
            self.source,
            "renderVideoTransitionAnimationEditor",
        )
        popup_source = _function_source(
            self.source,
            "renderVideoBufferPopupStyleEditor",
        )
        overlay_source = _function_source(
            self.source,
            "renderVideoOverlayTextStyleEditor",
        )
        camera_source = _function_source(
            self.source,
            "renderVideoCameraAnimationStyleEditor",
        )
        framing_source = _function_source(
            self.source,
            "renderVideoCameraFramingStyleEditor",
        )
        target_size_source = _function_source(
            self.source,
            "renderVideoTargetSizeEditor",
        )

        self.assertIn(
            "let current = normalizeVideoConnectionStylesDraft(value)",
            connection_styles_source,
        )
        self.assertIn(
            "let current = normalizeVideoConnectionStyleDraft(value)",
            connection_source,
        )
        self.assertIn("const emitTiming", connection_source)
        self.assertIn(
            "let current = normalizeVideoSubassemblyRotationDraft(value)",
            rotation_source,
        )
        self.assertIn('"Pause after rotation (seconds)"', rotation_source)
        self.assertIn("current.pauseSeconds", rotation_source)
        self.assertIn(
            "let current = normalizeVideoTransitionAnimationDraft(animation)",
            transition_source,
        )
        self.assertIn("const emitTiming", transition_source)
        self.assertIn(
            "let current = normalizeVideoBufferPopupDraft(value)",
            popup_source,
        )
        self.assertIn('"Maximum frame ratio"', popup_source)
        self.assertIn("current.maxFrameRatio", popup_source)
        self.assertIn(
            "let current = normalizeVideoOverlayTextDraft(value)",
            overlay_source,
        )
        self.assertIn('"Visible duration seconds"', overlay_source)
        self.assertIn("current.durationSeconds", overlay_source)
        self.assertIn("let current = normalizeVideoCameraDraft(value)", camera_source)
        self.assertIn(
            "let current = normalizeVideoCameraFramingDraft(value)",
            framing_source,
        )
        self.assertIn(
            "let current = value ? normalizeVideoTargetSizeDraft(value) : null",
            target_size_source,
        )
        self.assertNotIn("...normalized.timing", connection_source)
        self.assertNotIn("...normalized.timing", transition_source)
        self.assertNotIn("{ ...normalized, widthPx: value }", target_size_source)
        self.assertNotIn("{ ...normalized, heightPx: value }", target_size_source)

    def test_video_buffer_popup_ratio_round_trips_through_studio_drafts(self) -> None:
        load_source = _function_source(self.source, "videoBufferPopupFromYaml")
        normalize_source = _function_source(
            self.source,
            "normalizeVideoBufferPopupDraft",
        )
        serialize_source = _function_source(
            self.source,
            "videoBufferPopupSourceObject",
        )

        self.assertIn("value?.max_frame_ratio", load_source)
        self.assertIn(
            'maxFrameRatio: String(value?.maxFrameRatio ?? "0.35")',
            normalize_source,
        )
        self.assertIn(
            "max_frame_ratio: numberValue(normalized.maxFrameRatio, 0.35)",
            serialize_source,
        )

    def test_overlay_text_duration_round_trips_through_studio_drafts(self) -> None:
        load_source = _function_source(self.source, "videoOverlayTextFromYaml")
        normalize_source = _function_source(
            self.source,
            "normalizeVideoOverlayTextDraft",
        )
        serialize_source = _function_source(
            self.source,
            "videoOverlayTextSourceObject",
        )

        self.assertIn("value?.duration_seconds", load_source)
        self.assertIn(
            'durationSeconds: String(value?.durationSeconds ?? "0")',
            normalize_source,
        )
        self.assertIn(
            "duration_seconds: numberValue(normalized.durationSeconds, 0)",
            serialize_source,
        )

    def test_manual_animation_relative_layout_round_trips_through_studio(
        self,
    ) -> None:
        popup_load = _function_source(
            self.source,
            "videoFrameRelativeImagePlacementFromYaml",
        )
        popup_serialize = _function_source(
            self.source,
            "videoFrameRelativeImagePlacementSourceObject",
        )
        text_load = _function_source(
            self.source,
            "videoFrameRelativeTextStyleFromYaml",
        )
        text_serialize = _function_source(
            self.source,
            "videoFrameRelativeTextStyleSourceObject",
        )
        transition_load = _function_source(
            self.source,
            "videoTransitionAnimationFromYaml",
        )
        transition_serialize = _function_source(
            self.source,
            "videoTransitionAnimationSourceObject",
        )
        transition_editor = _function_source(
            self.source,
            "renderVideoTransitionAnimationEditor",
        )

        self.assertIn("value?.offset_x_ratio", popup_load)
        self.assertIn("offset_x_ratio: percentValueToRatio", popup_serialize)
        self.assertIn("value?.font_size_ratio", text_load)
        self.assertIn("font_size_ratio: percentValueToRatio", text_serialize)
        self.assertIn("value?.slide_distance_ratio", transition_load)
        self.assertIn("slide_distance_ratio: percentValueToRatio", transition_serialize)
        self.assertIn("Slide distance (% of short edge)", transition_editor)
        self.assertIn("Font size (% of short edge)", self.source)
        self.assertIn("Offset X (% of short edge)", self.source)

    def test_subassembly_rotation_pause_round_trips_through_studio_drafts(
        self,
    ) -> None:
        load_source = _function_source(
            self.source,
            "videoSubassemblyRotationFromYaml",
        )
        normalize_source = _function_source(
            self.source,
            "normalizeVideoSubassemblyRotationDraft",
        )
        serialize_source = _function_source(
            self.source,
            "videoSubassemblyRotationSourceObject",
        )

        self.assertIn("value?.pause_seconds", load_source)
        self.assertIn(
            'pauseSeconds: String(value?.pauseSeconds ?? "0")',
            normalize_source,
        )
        self.assertIn(
            "pause_seconds: numberValue(normalized.pauseSeconds, 0)",
            serialize_source,
        )

    def test_manual_style_numeric_detail_loaders_preserve_zero(self) -> None:
        placement_source = _function_source(self.source, "manualTextPlacementFromYaml")
        buffer_layout_source = _function_source(
            self.source, "manualBufferLayoutFromYaml"
        )
        framed_layout_source = _function_source(
            self.source, "manualFramedTileLayoutFromYaml"
        )
        padding_source = _function_source(self.source, "manualPixelPaddingFromYaml")

        self.assertIn('offsetXPx: value?.offset_x_px ?? "-12"', placement_source)
        self.assertIn('offsetYPx: value?.offset_y_px ?? "-10"', placement_source)
        self.assertIn('spacingPx: value.spacing_px ?? "24"', buffer_layout_source)
        self.assertIn('spacingPx: value?.spacing_px ?? "24"', framed_layout_source)
        self.assertIn('topPx: value?.top_px ?? "0"', padding_source)
        self.assertIn('leftPx: value?.left_px ?? "0"', padding_source)

    def test_manual_framed_tile_editor_exposes_two_axis_stretch_alignment(self) -> None:
        layout_editor_source = _function_source(
            self.source,
            "renderManualBufferPresentationLayoutEditor",
        )
        default_layout_source = _function_source(
            self.source,
            "defaultManualFramedTileLayout",
        )
        source_object_source = _function_source(
            self.source,
            "manualFramedTileLayoutSourceObject",
        )

        self.assertIn('"Horizontal align"', layout_editor_source)
        self.assertIn('"Vertical align"', layout_editor_source)
        self.assertIn('"stretch"', layout_editor_source)
        self.assertNotIn('layout.type === "horizontal"', layout_editor_source)
        self.assertNotIn('layout.type === "vertical"', layout_editor_source)
        self.assertIn('"right", "stretch"', default_layout_source)
        self.assertIn('"bottom", "stretch"', default_layout_source)
        self.assertIn(
            "result.horizontal_alignment = normalized.horizontalAlignment",
            source_object_source,
        )
        self.assertIn(
            "result.vertical_alignment = normalized.verticalAlignment",
            source_object_source,
        )

    def test_document_editor_separates_manual_and_gallery_sources(self) -> None:
        section_editor_source = _function_source(
            self.source,
            "renderDocumentSectionEditor",
        )
        image_source_selector_source = _function_source(
            self.source,
            "renderDocumentImageSourceTypeSelector",
        )
        gallery_source_editor_source = _function_source(
            self.source,
            "renderDocumentGallerySourceEditor",
        )
        manual_section_editor_source = _function_source(
            self.source,
            "renderDocumentManualSectionEditor",
        )

        self.assertIn('"manual"', section_editor_source)
        self.assertIn('"gallery"', section_editor_source)
        self.assertIn("renderDocumentManualSectionEditor", self.source)
        self.assertIn('["Add manual", "manual"]', self.source)
        self.assertIn('["Add gallery", "gallery"]', self.source)
        self.assertNotIn("renderDocumentImageSourceTypeSelector", section_editor_source)
        self.assertIn('text: "Manual"', manual_section_editor_source)
        self.assertIn('assetType: "manual-style"', manual_section_editor_source)
        self.assertIn("manual_style", manual_section_editor_source)
        self.assertIn('["image-directory", "image-list"]', image_source_selector_source)
        self.assertNotIn('"manual"', image_source_selector_source)
        self.assertIn(
            "renderDocumentImageSourceTypeSelector",
            gallery_source_editor_source,
        )

    def test_document_grid_sections_have_matching_layout_css(self) -> None:
        style_source = (
            Path(__file__).parents[1] / "src" / "bricklib" / "api" / "ui" / "styles.css"
        ).read_text(encoding="utf-8")

        self.assertIn(".document-section-header-gallery", style_source)
        self.assertIn(".document-section-details-gallery", style_source)
        self.assertIn(
            ".document-section-details-gallery > .document-section-source-editor",
            style_source,
        )
        self.assertIn(
            ".document-section-details-gallery > .document-section-grid-layout-editor",
            style_source,
        )
        self.assertNotIn(".document-section-header-images", style_source)
        self.assertNotIn(".document-section-details-images", style_source)
        self.assertIn(".document-section-header-manual", style_source)
        self.assertIn(".document-section-details-manual", style_source)
        self.assertIn(
            ".document-section-details-manual > .document-section-source-editor",
            style_source,
        )
        self.assertIn(
            ".document-section-details-manual > .document-section-grid-layout-editor",
            style_source,
        )

    def test_document_stretch_pagination_is_compact(self) -> None:
        function_source = _function_source(
            self.source,
            "renderDocumentSectionPaginationEditor",
        )

        self.assertIn("document-section-stretch-row", function_source)
        self.assertNotIn('className: "manual-style-inline-section"', function_source)

    def test_document_end_drop_targets_use_add_controls(self) -> None:
        section_source = _function_source(self.source, "renderDocumentSectionsEditor")
        layer_source = _function_source(self.source, "renderDocumentLayerList")
        section_add_source = _function_source(
            self.source,
            "renderDocumentSectionAddBox",
        )
        trailing_section_zone = (
            "renderDocumentSectionInsertZone(\n"
            "      tab,\n"
            "      draft,\n"
            "      sections.length"
        )
        trailing_layer_zone = (
            "renderDocumentLayerInsertZone(\n"
            "      tab,\n"
            "      sectionIndex,\n"
            "      layers.length"
        )

        self.assertNotIn("sections.length === 0", section_source)
        self.assertNotIn("layers.length === 0", layer_source)
        self.assertNotIn(trailing_section_zone, section_source)
        self.assertNotIn(trailing_layer_zone, layer_source)
        self.assertIn("setupDocumentSectionDropTarget(box", section_add_source)
        self.assertIn("setupDocumentLayerDropTarget(actions", layer_source)

    def test_connection_port_placement_end_drop_targets_use_add_controls(self) -> None:
        section_source = _function_source(
            self.source,
            "renderConnectionPortPlacementSection",
        )
        add_source = _function_source(
            self.source,
            "renderConnectionPortPlacementAddBox",
        )
        trailing_zone = (
            "renderConnectionPortPlacementInsertZone(\n"
            "      tab,\n"
            "      draft,\n"
            "      listKey,\n"
            "      placements.length"
        )

        self.assertNotIn("placements.length === 0", section_source)
        self.assertNotIn(trailing_zone, section_source)
        self.assertIn("renderConnectionPortPlacementAddBox(", section_source)
        self.assertIn("setupConnectionPortPlacementDropTarget(\n    box", add_source)

    def test_add_drop_targets_match_list_item_spacing(self) -> None:
        style_source = (
            Path(__file__).parents[1] / "src" / "bricklib" / "api" / "ui" / "styles.css"
        ).read_text(encoding="utf-8")
        expected_rules = (
            (
                "set bricks",
                r"\.set-brick-list\s*>\s*\.set-brick-editor"
                r"\s*\+\s*\.set-brick-add-box\s*\{\s*margin-top: 6px;",
            ),
            (
                "brick geometry connections",
                r"\.brick-geometry-connection-list\s*"
                r">\s*\.brick-geometry-connection-editor\s*"
                r"\+\s*\.brick-geometry-connection-add-box\s*"
                r"\{\s*margin-top: 6px;",
            ),
            (
                "transformation steps",
                r"\.transformation-step-list\s*>\s*\.transformation-step-editor"
                r"\s*\+\s*\.transformation-step-add-box\s*\{\s*margin-top: 6px;",
            ),
            (
                "lighting preset lights",
                r"\.lighting-preset-light-list\s*"
                r">\s*\.lighting-preset-light-editor\s*"
                r"\+\s*\.lighting-preset-light-add-box\s*"
                r"\{\s*margin-top: 6px;",
            ),
            (
                "connection port placements",
                r"\.connection-port-placement-list\s*"
                r">\s*\.connection-port-placement\s*"
                r"\+\s*\.connection-port-placement-add-box\s*"
                r"\{\s*margin-top: 6px;",
            ),
            (
                "document sections",
                r"\.document-section-list\s*>\s*\.document-section-editor"
                r"\s*\+\s*\.document-section-add-box\s*\{\s*margin-top: 13px;",
            ),
            (
                "document layers",
                r"\.document-layer-list\s*>\s*\.document-layer-item"
                r"\s*\+\s*\.transformation-step-add-actions"
                r"\s*\{\s*margin-top: 11px;",
            ),
        )

        for label, pattern in expected_rules:
            with self.subTest(label=label):
                self.assertRegex(style_source, pattern)

    def test_add_drop_targets_copy_internal_drags(self) -> None:
        add_targets = (
            ("set bricks", "renderSetBrickAddBox"),
            ("brick geometry connections", "renderBrickGeometryConnectionAddBox"),
            ("connection port placements", "renderConnectionPortPlacementAddBox"),
            ("transformation steps", "renderTransformationStepAddBox"),
            ("lighting preset lights", "renderLightingPresetLightAddBox"),
            ("document sections", "renderDocumentSectionAddBox"),
        )
        insert_zones = (
            ("set bricks", "renderSetBrickInsertZone"),
            ("brick geometry connections", "renderBrickGeometryConnectionInsertZone"),
            ("connection port placements", "renderConnectionPortPlacementInsertZone"),
            ("transformation steps", "renderTransformationStepInsertZone"),
            ("lighting preset lights", "renderLightingPresetLightInsertZone"),
            ("document sections", "renderDocumentSectionInsertZone"),
            ("document layers", "renderDocumentLayerInsertZone"),
        )
        layer_list_source = _function_source(self.source, "renderDocumentLayerList")

        for label, function_name in add_targets:
            with self.subTest(label=label):
                function_source = _function_source(self.source, function_name)
                self.assertIn('internalDropBehavior: "copy"', function_source)

        self.assertIn("setupDocumentLayerDropTarget(actions", layer_list_source)
        self.assertIn('internalDropBehavior: "copy"', layer_list_source)

        for label, function_name in insert_zones:
            with self.subTest(label=label):
                function_source = _function_source(self.source, function_name)
                self.assertNotIn('internalDropBehavior: "copy"', function_source)

    def test_copied_list_items_use_current_draft_and_copy_names(self) -> None:
        set_drop_source = _function_source(self.source, "setupSetBrickDropTarget")
        brick_drop_source = _function_source(
            self.source,
            "setupBrickGeometryConnectionDropTarget",
        )
        transform_drop_source = _function_source(
            self.source,
            "setupTransformationStepDropTarget",
        )
        connection_drop_source = _function_source(
            self.source,
            "setupConnectionPortPlacementDropTarget",
        )
        light_drop_source = _function_source(
            self.source,
            "setupLightingPresetLightDropTarget",
        )
        layer_drop_source = _function_source(
            self.source,
            "setupDocumentLayerDropTarget",
        )
        section_drop_source = _function_source(
            self.source,
            "setupDocumentSectionDropTarget",
        )
        copy_name_source = _function_source(self.source, "uniqueCopiedName")
        set_copy_source = _function_source(self.source, "copySetBrick")
        brick_copy_source = _function_source(
            self.source,
            "copyBrickGeometryConnection",
        )
        connection_copy_source = _function_source(
            self.source,
            "copyConnectionPortPlacement",
        )

        self.assertIn("const copyBase = `${base}-copy`", copy_name_source)
        self.assertIn("`${copyBase}-${suffix}`", copy_name_source)
        self.assertIn("uniqueSetBrickCopyAlias", set_copy_source)
        self.assertIn("uniqueBrickGeometryConnectionCopyName", brick_copy_source)
        self.assertIn("nextBrickGeometryConnectionKey()", brick_copy_source)

        self.assertIn("const currentDraft = setDraft(tab)", set_drop_source)
        self.assertIn("copySetBrick(currentDraft", set_drop_source)
        self.assertIn(
            "const currentDraft = brickGeometryDraft(tab)",
            brick_drop_source,
        )
        self.assertIn("copyBrickGeometryConnection(currentDraft", brick_drop_source)
        self.assertIn(
            "const currentDraft = connectionPortDraft(tab)",
            connection_drop_source,
        )
        self.assertIn(
            "copyConnectionPortPlacement(\n              currentDraft,",
            connection_drop_source,
        )
        self.assertIn("normalizeConnectionPortPlacement", connection_copy_source)
        self.assertIn(
            "currentTransformationDropSteps(steps, options)",
            transform_drop_source,
        )
        self.assertIn("copyTransformationStep(currentSteps", transform_drop_source)
        self.assertIn(
            "const currentLights = lightingPresetDraft(tab).lights",
            light_drop_source,
        )
        self.assertIn("copyLightingPresetLight(currentLights", light_drop_source)
        self.assertIn("const currentDraft = documentDraft(tab)", layer_drop_source)
        self.assertIn("copyDocumentLayer", layer_drop_source)
        self.assertIn("const currentDraft = documentDraft(tab)", section_drop_source)
        self.assertIn("copyDocumentSection", section_drop_source)

    def test_transformation_structural_controls_use_current_steps(self) -> None:
        add_source = _function_source(
            self.source,
            "renderTransformationStepAddBox",
        )
        editor_source = _function_source(
            self.source,
            "renderTransformationStepEditor",
        )
        replacement_source = _function_source(
            self.source,
            "setupTransformationStepReplacementDropTarget",
        )

        self.assertIn("currentTransformationDropSteps(steps, options)", add_source)
        self.assertIn("[...currentSteps, defaultTransformationStep(type)]", add_source)
        self.assertGreaterEqual(
            editor_source.count("currentTransformationDropSteps(steps, options)"),
            2,
        )
        self.assertIn("options.onChange,\n    options,", editor_source)
        self.assertIn(
            "currentTransformationDropSteps(steps, options)",
            replacement_source,
        )
        self.assertNotIn("cloneTransformationSteps(steps)", editor_source)
        self.assertNotIn("cloneTransformationSteps(steps)", replacement_source)

    def test_list_structural_controls_use_current_drafts(self) -> None:
        set_add_source = _function_source(self.source, "renderSetBrickAddBox")
        set_editor_source = _function_source(self.source, "renderSetBrickEditor")
        set_update_source = _function_source(self.source, "updateSetDraft")
        connection_enactments_source = _function_source(
            self.source,
            "renderConnectionPortEnactmentsSection",
        )
        connection_enactment_source = _function_source(
            self.source,
            "renderConnectionPortEnactmentEditor",
        )
        connection_placement_source = _function_source(
            self.source,
            "renderConnectionPortPlacementEditor",
        )
        connection_placement_add_source = _function_source(
            self.source,
            "renderConnectionPortPlacementAddBox",
        )
        connection_placement_update_source = _function_source(
            self.source,
            "updateConnectionPortPlacement(",
        )
        connection_enactment_update_source = _function_source(
            self.source,
            "updateConnectionPortEnactment",
        )
        connection_update_source = _function_source(
            self.source,
            "updateConnectionPortDraft",
        )
        connection_drop_source = _function_source(
            self.source,
            "setupConnectionPortPlacementDropTarget",
        )
        brick_add_source = _function_source(
            self.source,
            "renderBrickGeometryConnectionAddBox",
        )
        brick_editor_source = _function_source(
            self.source,
            "renderBrickGeometryConnectionEditor",
        )
        brick_row_drop_source = _function_source(
            self.source,
            "setupBrickGeometryConnectionRowDropTarget",
        )
        light_add_source = _function_source(
            self.source,
            "renderLightingPresetLightAddBox",
        )
        light_editor_source = _function_source(
            self.source,
            "renderLightingPresetLightEditor",
        )

        self.assertIn("const currentDraft = setDraft(tab)", set_add_source)
        self.assertIn("cloneSetDraft(setDraft(tab))", set_update_source)
        self.assertIn("updateSetDraft(", set_editor_source)
        self.assertNotIn("cloneSetDraft(draft)", set_editor_source)

        for function_source in (
            connection_enactments_source,
            connection_enactment_source,
            connection_placement_source,
        ):
            with self.subTest(function_source=function_source[:60]):
                self.assertIn("updateConnectionPortDraft(", function_source)
                self.assertNotIn("cloneConnectionPortDraft(draft)", function_source)
        self.assertIn(
            "const currentDraft = connectionPortDraft(tab)",
            connection_placement_add_source,
        )
        self.assertIn("applyConnectionPortDraft(", connection_placement_add_source)
        self.assertNotIn(
            "cloneConnectionPortDraft(draft)",
            connection_placement_add_source,
        )

        self.assertIn(
            "cloneConnectionPortDraft(connectionPortDraft(tab))",
            connection_placement_update_source,
        )
        self.assertIn(
            "cloneConnectionPortDraft(connectionPortDraft(tab))",
            connection_enactment_update_source,
        )
        self.assertIn(
            "cloneConnectionPortDraft(connectionPortDraft(tab))",
            connection_update_source,
        )
        self.assertIn(
            "moveConnectionPortPlacement(\n              currentDraft,",
            connection_drop_source,
        )
        self.assertIn(
            "copyConnectionPortPlacement(\n              currentDraft,",
            connection_drop_source,
        )
        self.assertIn(
            "insertConnectionPortPrimitivePlacement(\n"
            "        connectionPortDraft(tab),",
            connection_drop_source,
        )

        self.assertIn("const currentDraft = brickGeometryDraft(tab)", brick_add_source)
        self.assertIn("updateBrickGeometryDraft(", brick_editor_source)
        self.assertNotIn("cloneBrickGeometryDraft(draft)", brick_editor_source)
        self.assertIn(
            "moveBrickGeometryConnection(\n          brickGeometryDraft(tab),",
            brick_row_drop_source,
        )
        self.assertIn(
            "insertBrickGeometryConnection(\n        brickGeometryDraft(tab),",
            brick_row_drop_source,
        )

        self.assertIn(
            "cloneLightingPresetLights(lightingPresetDraft(tab).lights)",
            light_add_source,
        )
        self.assertIn(
            "cloneLightingPresetLights(lightingPresetDraft(tab).lights)",
            light_editor_source,
        )
        self.assertIn(
            "defaultLightingPresetLight(typeSelect.value, next[index] || light)",
            light_editor_source,
        )
        self.assertNotIn("cloneLightingPresetLights(lights)", light_editor_source)

    def test_brick_geometry_connection_header_stays_aligned_when_expanded(
        self,
    ) -> None:
        style_source = (
            Path(__file__).parents[1] / "src" / "bricklib" / "api" / "ui" / "styles.css"
        ).read_text(encoding="utf-8")
        editor_source = _function_source(
            self.source,
            "renderBrickGeometryConnectionEditor",
        )

        self.assertIn("brick-geometry-connection-header", editor_source)
        self.assertLess(
            editor_source.index("brick-geometry-connection-header"),
            editor_source.index("brick-geometry-connection-transformation"),
        )
        self.assertIn(".brick-geometry-connection-header", style_source)
        self.assertRegex(
            style_source,
            r"\.brick-geometry-connection-header\s*\{[^}]*align-items: end;",
        )
        self.assertNotIn(
            ".brick-geometry-connection-editor.expanded",
            style_source,
        )

    def test_asset_reference_row_actions_align_to_reference_icons(self) -> None:
        style_source = (
            Path(__file__).parents[1] / "src" / "bricklib" / "api" / "ui" / "styles.css"
        ).read_text(encoding="utf-8")
        helper_source = _function_source(
            self.source,
            "makeAssetReferenceAlignedActions",
        )
        row_sources = (
            _function_source(self.source, "renderSetBrickEditor"),
            _function_source(self.source, "renderConnectionPortPlacementEditor"),
            _function_source(self.source, "renderBrickGeometryConnectionEditor"),
        )

        self.assertIn("asset-reference-aligned-actions", helper_source)
        self.assertRegex(
            style_source,
            r"\.asset-reference-aligned-actions\s*\{[^}]*align-items: center;",
        )
        self.assertRegex(
            style_source,
            r"\.asset-reference-aligned-actions\s*\{[^}]*min-height: 38px;",
        )
        for function_source in row_sources:
            with self.subTest(function_source=function_source[:60]):
                self.assertIn("makeAssetReferenceAlignedActions(", function_source)

    def test_document_sections_are_collapsible(self) -> None:
        section_editor_source = _function_source(
            self.source,
            "renderDocumentSectionEditor",
        )

        self.assertIn("documentSectionExpanded", section_editor_source)
        self.assertIn("document-section-toggle", section_editor_source)
        self.assertIn("setDocumentSectionExpanded", self.source)

    def test_video_asset_types_have_visual_editors(self) -> None:
        markup = (
            Path(__file__).parents[1] / "src" / "bricklib" / "api" / "ui" / "index.html"
        ).read_text(encoding="utf-8")
        style_source = (
            Path(__file__).parents[1] / "src" / "bricklib" / "api" / "ui" / "styles.css"
        ).read_text(encoding="utf-8")
        panel_source = _function_source(self.source, "renderStructuredEditorPanel")
        manual_clip_source = _function_source(
            self.source,
            "renderVideoManualClipFields",
        )

        for asset_type in (
            "video-export-profile",
            "manual-animation-style",
            "video",
        ):
            with self.subTest(asset_type=asset_type):
                self.assertIn(f'"{asset_type}"', self.source)
                self.assertIn(f'id="icon-{asset_type}"', markup)
                self.assertIn(f'case "{asset_type}"', panel_source)

        self.assertIn("renderVideoExportProfileEditor", panel_source)
        self.assertIn("renderManualAnimationStyleEditor", panel_source)
        self.assertIn("renderVideoEditor", panel_source)
        self.assertIn("videoExportProfileSourceWithDraft", self.source)
        self.assertIn("manualAnimationStyleSourceWithDraft", self.source)
        self.assertIn("subassembly_rotation", self.source)
        self.assertIn("renderVideoSubassemblyRotationStyleEditor", self.source)
        self.assertIn("videoSourceWithDraft", self.source)
        self.assertIn("renderVideoLayersEditor", self.source)
        self.assertIn("video-manual-reference-list", manual_clip_source)
        self.assertIn("video-manual-reference-row", manual_clip_source)
        self.assertIn("Exclude step tags", manual_clip_source)
        self.assertNotIn("Include tags", manual_clip_source)
        self.assertIn(".video-clip-list", style_source)
        self.assertIn(".video-layer-editor", style_source)
        self.assertIn(".video-manual-reference-list", style_source)
        self.assertIn(".video-manual-reference-row", style_source)


def _function_source(source: str, function_name: str) -> str:
    marker = f"function {function_name}"
    start = source.index(marker)
    next_function = source.find("\nfunction ", start + len(marker))
    if next_function == -1:
        return source[start:]
    return source[start:next_function]


if __name__ == "__main__":
    unittest.main()
