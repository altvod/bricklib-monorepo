import { exportRendererField } from "./still-render.js";
import { studioConfigEditor } from "./studio-config.js";
import { rendererEditor } from "./renderer.js";
import { transitionStyleEditor } from "./arrangements.js";
import { exportSetAsStash } from "../stashes.js";
import { compositionEditor, scatterButton } from "./composition.js";
import { sendJson } from "../api.ts";
import { cloneSetDraft, normalizedSetDraft, setBrickAliases, setBrickErrors, setBrickHasErrors, setDraft, setSourceObject } from "../assets.js";
import { previewImageUrl, saveEditorWorkspace } from "../browser.js";
import { copySetBrick, insertSetBrick, moveSetBrick, setBrickDropMode, setBrickDropPayload } from "../connection-editor.js";
import { makeAssetReferenceAlignedActions, renderSetBrickThumbnail, updateSetInventoryEntry } from "../controls.js";
import { loadOperation, startOperation } from "../drafts.js";
import { structuredEditorAvailableForTab, tabSourceReady } from "../editing.js";
import { clearDocumentExportPoll, clearVideoExportPoll, documentExportFormats, documentExportState, documentPreviewStateKey, pageFormatPreviewPage, pageFormatPreviewPageLabel, pageFormatPreviewPageOptions, renderDocumentExportRunningState, renderVideoExportRunningState, setDocumentExportFormat, setDocumentExportProfileId, setPageFormatPreviewPage, setVideoExportProfileId, setupSetBrickDragSource, videoExportState } from "../exports.js";
import { activeTab, assetDetailData, makeElement } from "../foundation.js";
import { createIcon } from "../icons.ts";
import { downloadOperationArtifact, operationIsActive, subscribeOperation, trackOperation } from "../operations.js";
import { pageFormatDraft } from "../page-format.js";
import { currentEditorExportSnapshot, editorPreviewRenderSnapshot } from "../preview.js";
import { makeActionButton, makeCompanionSection, makeIconButton } from "../preview-controls.js";
import { showError } from "../shell.js";
import { state } from "../state.js";
import { assetDropPayload } from "../structure.js";

export function createExports({initializeAssetPreviewsIn, openAsset, reloadProjectData, redrawPreviewContent, applyStructuredAssetDraft, openDocumentPagePreviewModal, renderAssetSettingsCopyTarget, renderBrickGeometryEditor, renderCameraPresetEditor, renderConnectionPortEditor, renderConnectionPrimitiveEditor, renderDocumentEditor, renderDocumentExportProfileEditor, renderEditableAssetReference, renderEditor, renderLightingPresetEditor, renderManualAnimationStyleEditor, renderManualStyleEditor, renderMaterialEditor, renderMaterializedBrickCompanion, renderPageFormatEditor, renderPageFormatPreviewPane, renderScenePresetEditor, renderTransformTemplateEditor, renderVariableEditor, renderVideoEditor, renderVideoExportProfileEditor}) {
  function renderPageFormatPreviewControls(tab) {
    const draft = pageFormatDraft(tab);
    const controls = makeElement("div", { className: "page-format-preview-controls" });
    const available = pageFormatPreviewPageOptions(draft);
    if (available.length > 1) {
      const field = makeElement("label", { className: "structured-field" });
      field.appendChild(makeElement("span", { text: "Margins" }));
      const select = makeElement("select", {
        className: "structured-select page-format-preview-page-select",
      });
      for (const option of available) {
        select.appendChild(new Option(pageFormatPreviewPageLabel(option), option));
      }
      select.value = pageFormatPreviewPage(tab, draft);
      select.addEventListener("change", () => {
        setPageFormatPreviewPage(tab, select.value);
        refreshPageFormatPreviews(tab);
        saveEditorWorkspace();
      });
      field.appendChild(select);
      controls.appendChild(field);
    } else {
      controls.appendChild(
        makeElement("span", {
          className: "page-format-preview-mode-label",
          text: "Default margins",
        }),
      );
    }
    controls.appendChild(
      makeElement("span", {
        className: "page-format-preview-dpi",
        text: `${pageFormatDraft(tab).resolutionDpi} dpi`,
      }),
    );
    return controls;
  }

  function renderDocumentPreviewPane(tab) {
    const pane = makeElement("div", { className: "document-preview-pane" });
    if (!tabSourceReady(tab)) {
      const status = makeElement("div", { className: "document-preview-status" });
      status.appendChild(makeElement("span", { className: "preview-spinner" }));
      status.appendChild(makeElement("span", { text: "Loading source..." }));
      pane.appendChild(status);
      return pane;
    }
    const snapshot = editorPreviewRenderSnapshot(tab);
    const key = documentPreviewStateKey(tab, snapshot);
    const stateEntry = state.documentPreviewStates[key] || { status: "queued" };
    ensureDocumentPreview(tab, snapshot, key);
    pane.dataset.documentPreviewStateKey = key;
    pane.appendChild(renderDocumentPreviewActions(tab, snapshot, key));
    if (stateEntry.status === "ready") {
      const ribbon = makeElement("div", { className: "document-page-ribbon" });
      const pages = Array.isArray(stateEntry.pages) ? stateEntry.pages : [];
      if (pages.length === 0) {
        ribbon.appendChild(
          makeElement("p", { className: "status-line", text: "Document has no pages." }),
        );
      }
      for (const [index, page] of pages.entries()) {
        ribbon.appendChild(renderDocumentPreviewPage(tab, page, key, index));
      }
      pane.appendChild(ribbon);
      return pane;
    }
    const status = makeElement("div", {
      className: `document-preview-status${
        stateEntry.status === "error" ? " error" : ""
      }`,
    });
    if (stateEntry.status !== "error") {
      status.appendChild(makeElement("span", { className: "preview-spinner" }));
    }
    status.appendChild(
      makeElement("span", {
        text:
          stateEntry.status === "error"
            ? stateEntry.message || "Document preview failed."
            : stateEntry.status === "rendering"
              ? "Rendering document..."
              : "Queued",
      }),
    );
    pane.appendChild(status);
    return pane;
  }

  function renderDocumentPreviewActions(tab, snapshot, key) {
    const actions = makeElement("div", { className: "document-preview-actions" });
    const clear = makeActionButton("compact", "Clear document cache", "trash");
    clear.type = "button";
    clear.disabled = state.documentCacheClearingKeys.has(key);
    clear.addEventListener("click", () => {
      clearDocumentCache(tab, snapshot, key);
    });
    actions.appendChild(clear);
    return actions;
  }

  function renderDocumentExportPane(tab) {
    const pane = makeElement("div", { className: "document-export-pane" });
    pane.dataset.documentExportTabId = tab.tabId;
    if (!tabSourceReady(tab)) {
      const status = makeElement("div", { className: "document-preview-status" });
      status.appendChild(makeElement("span", { className: "preview-spinner" }));
      status.appendChild(makeElement("span", { text: "Loading source..." }));
      pane.appendChild(status);
      return pane;
    }
    const exportState = documentExportState(tab);
    const running = ["queued", "running", "cancelling", "starting"].includes(
      exportState.status,
    );
    const controls = makeElement("div", { className: "document-export-controls" });
    const formatField = makeElement("label", { className: "structured-field" });
    formatField.appendChild(makeElement("span", { text: "Document type" }));
    const formatSelect = makeElement("select", {
      className: "structured-select document-export-format-select",
    });
    for (const [value, label] of documentExportFormats()) {
      formatSelect.appendChild(new Option(label, value));
    }
    formatSelect.value = exportState.format;
    formatSelect.disabled = running;
    formatSelect.addEventListener("change", () => {
      setDocumentExportFormat(tab, formatSelect.value);
      renderEditor();
      saveEditorWorkspace();
    });
    formatField.appendChild(formatSelect);
    controls.append(formatField, exportRendererField("document",exportState));
    if (exportState.format === "pdf") {
      controls.appendChild(
        renderEditableAssetReference(tab, {
          assetType: "document-export-profile",
          value: exportState.exportProfileId,
          placeholder: "Select export profile",
          onChange: (assetId) => {
            setDocumentExportProfileId(tab, assetId);
            renderEditor();
            saveEditorWorkspace();
          },
          onClear: () => {
            setDocumentExportProfileId(tab, "");
            renderEditor();
            saveEditorWorkspace();
          },
        }),
      );
    }
    const download = makeActionButton("save", "Download", "download");
    download.type = "button";
    download.disabled = running;
    download.addEventListener("click", () => {
      startDocumentExportOperation(tab).catch(showError);
    });
    controls.appendChild(download);
    pane.appendChild(controls);
    if (running) {
      pane.appendChild(renderDocumentExportRunningState(exportState));
    } else if (exportState.status === "failed") {
      pane.appendChild(
        makeElement("p", {
          className: "document-export-status error",
          text: exportState.message || "Export failed.",
        }),
      );
    } else if (exportState.status === "cancelled") {
      pane.appendChild(
        makeElement("p", {
          className: "document-export-status",
          text: exportState.message || "Export cancelled.",
        }),
      );
    } else if (exportState.status === "succeeded") {
      pane.appendChild(
        makeElement("p", {
          className: "document-export-status",
          text: exportState.message || "Download started.",
        }),
      );
    }
    return pane;
  }

  function refreshDocumentExportPane(tab) {
    const pane = document.querySelector(
      `[data-document-export-tab-id="${CSS.escape(tab.tabId)}"]`,
    );
    if (!pane) {
      return false;
    }
    pane.replaceWith(renderDocumentExportPane(tab));
    return true;
  }

  async function startDocumentExportOperation(tab) {
    if (!tabSourceReady(tab)) {
      return;
    }
    const snapshot = await currentEditorExportSnapshot(tab);
    const exportState = documentExportState(tab);
    const format = exportState.format;
    const exportProfileId =
      format === "pdf" && exportState.exportProfileId ? exportState.exportProfileId : null;
    clearDocumentExportPoll(tab);
    Object.assign(exportState, {
      status: "starting",
      operationId: null,
      label: `Exporting ${format.toUpperCase()}`,
      message: `Starting ${format.toUpperCase()} export...`,
      artifact: null,
      progress: null,
      downloaded: false,
    });
    renderEditor();
    const operation = await startOperation({
      type: "file-export",
      export: {
        kind: "document-draft",
        asset_ref: tab.asset.asset_ref,
        updated_content: snapshot.content,
        format,
        renderer_preset_id: exportState.rendererPresetId,
        export_profile_id: exportProfileId,
      },
    });
    delete exportState.rendererPresetId;
    if (documentExportState(tab) !== exportState) {
      return;
    }
    Object.assign(exportState, {
      status: operation.status || "queued",
      operationId: operation.operation_id,
      label: operation.label || `Exporting ${format.toUpperCase()}`,
      message: operation.label || `Exporting ${format.toUpperCase()}...`,
      artifact: operation.artifact || null,
      progress: operation.progress || null,
    });
    trackOperation(operation);
    exportState.unsubscribeOperation = subscribeOperation(operation.operation_id, (next) =>
      pollDocumentExportOperation(tab, operation.operation_id, next),
    );
    if (activeTab()?.tabId === tab.tabId) {
      renderEditor();
    }
  }

  function updateDocumentExportFromOperation(tab, operationId, operation) {
    const exportState = documentExportState(tab);
    if (exportState.operationId !== operationId) {
      return;
    }
    Object.assign(exportState, {
      status: operation.status || "failed",
      label: operation.label || exportState.label,
      message:
        operation.status === "failed"
          ? operation.error || "Export failed."
          : operation.status === "cancelled"
            ? "Export cancelled."
          : operation.progress?.message || operation.label || exportState.message,
      artifact:
        operation.status === "cancelled"
          ? null
          : operation.artifact || exportState.artifact || null,
      progress: operation.progress || exportState.progress || null,
    });
    if (exportState.status === "succeeded" && !exportState.downloaded) {
      exportState.downloaded = true;
      downloadOperationArtifact(operationId)
        .then(() => {
          exportState.message = "Download started.";
          refreshDocumentExportPane(tab);
        })
        .catch((error) => {
          exportState.status = "failed";
          exportState.message = error.message;
          refreshDocumentExportPane(tab);
        });
    }
    if (!operationIsActive(exportState)) {
      clearDocumentExportPoll(tab);
    }
    refreshDocumentExportPane(tab);
  }

  function pollDocumentExportOperation(tab, operationId, operation) {
    // loadOperation is superseded by batched registry polling.
    // downloadOperationArtifact and refreshDocumentExportPane(tab) are handled below.
    void loadOperation;
    updateDocumentExportFromOperation(tab, operationId, operation);
  }

  function renderVideoExportPane(tab) {
    const pane = makeElement("div", {
      className: "document-export-pane video-export-pane",
    });
    pane.dataset.videoExportTabId = tab.tabId;
    if (!tabSourceReady(tab)) {
      const status = makeElement("div", { className: "document-preview-status" });
      status.appendChild(makeElement("span", { className: "preview-spinner" }));
      status.appendChild(makeElement("span", { text: "Loading source..." }));
      pane.appendChild(status);
      return pane;
    }
    const exportState = videoExportState(tab);
    const running = ["queued", "running", "cancelling", "starting"].includes(
      exportState.status,
    );
    const controls = makeElement("div", { className: "document-export-controls" });
    controls.appendChild(
      renderEditableAssetReference(tab, {
        assetType: "video-export-profile",
        value: exportState.exportProfileId,
        placeholder: "Select export profile",
        onChange: (assetId) => {
          setVideoExportProfileId(tab, assetId);
          renderEditor();
          saveEditorWorkspace();
        },
      }),
    );
    const download = makeActionButton("save", "Download", "download");
    download.type = "button";
    controls.append(exportRendererField("video",exportState));
    download.disabled = running || !exportState.exportProfileId;
    download.addEventListener("click", () => {
      startVideoExportOperation(tab).catch(showError);
    });
    controls.appendChild(download);
    pane.appendChild(controls);
    if (running) {
      pane.appendChild(renderVideoExportRunningState(exportState));
    } else if (exportState.status === "failed") {
      pane.appendChild(
        makeElement("p", {
          className: "document-export-status error",
          text: exportState.message || "Export failed.",
        }),
      );
    } else if (exportState.status === "cancelled") {
      pane.appendChild(
        makeElement("p", {
          className: "document-export-status",
          text: exportState.message || "Export cancelled.",
        }),
      );
    } else if (exportState.status === "succeeded") {
      pane.appendChild(
        makeElement("p", {
          className: "document-export-status",
          text: exportState.message || "Download started.",
        }),
      );
    }
    return pane;
  }

  function refreshVideoExportPane(tab) {
    const pane = document.querySelector(
      `[data-video-export-tab-id="${CSS.escape(tab.tabId)}"]`,
    );
    if (!pane) {
      return false;
    }
    pane.replaceWith(renderVideoExportPane(tab));
    return true;
  }

  async function startVideoExportOperation(tab) {
    if (!tabSourceReady(tab)) {
      return;
    }
    const snapshot = await currentEditorExportSnapshot(tab);
    const exportState = videoExportState(tab);
    if (!exportState.exportProfileId) {
      throw new Error("Select a video export profile before exporting.");
    }
    clearVideoExportPoll(tab);
    Object.assign(exportState, {
      status: "starting",
      operationId: null,
      label: "Exporting video",
      message: "Starting video export...",
      artifact: null,
      progress: null,
      downloaded: false,
    });
    renderEditor();
    const operation = await startOperation({
      type: "file-export",
      export: {
        kind: "video-draft",
        asset_ref: tab.asset.asset_ref,
        updated_content: snapshot.content,
        renderer_preset_id: exportState.rendererPresetId,
        export_profile_id: exportState.exportProfileId,
      },
    });
    delete exportState.rendererPresetId;
    if (videoExportState(tab) !== exportState) {
      return;
    }
    Object.assign(exportState, {
      status: operation.status || "queued",
      operationId: operation.operation_id,
      label: operation.label || "Exporting video",
      message: operation.label || "Exporting video...",
      artifact: operation.artifact || null,
      progress: operation.progress || null,
    });
    trackOperation(operation);
    exportState.unsubscribeOperation = subscribeOperation(operation.operation_id, (next) =>
      pollVideoExportOperation(tab, operation.operation_id, next),
    );
    if (activeTab()?.tabId === tab.tabId) {
      renderEditor();
    }
  }

  function updateVideoExportFromOperation(tab, operationId, operation) {
    const exportState = videoExportState(tab);
    if (exportState.operationId !== operationId) {
      return;
    }
    Object.assign(exportState, {
      status: operation.status || "failed",
      label: operation.label || exportState.label,
      message:
        operation.status === "failed"
          ? operation.error || "Export failed."
          : operation.status === "cancelled"
            ? "Export cancelled."
          : operation.progress?.message || operation.label || exportState.message,
      artifact:
        operation.status === "cancelled"
          ? null
          : operation.artifact || exportState.artifact || null,
      progress: operation.progress || exportState.progress || null,
    });
    if (exportState.status === "succeeded" && !exportState.downloaded) {
      exportState.downloaded = true;
      downloadOperationArtifact(operationId)
        .then(() => {
          exportState.message = "Download started.";
          refreshVideoExportPane(tab);
        })
        .catch((error) => {
          exportState.status = "failed";
          exportState.message = error.message;
          refreshVideoExportPane(tab);
        });
    }
    if (!operationIsActive(exportState)) {
      clearVideoExportPoll(tab);
    }
    refreshVideoExportPane(tab);
  }

  function pollVideoExportOperation(tab, operationId, operation) {
    // loadOperation is superseded by batched registry polling.
    // downloadOperationArtifact and refreshVideoExportPane(tab) are handled below.
    void loadOperation;
    updateVideoExportFromOperation(tab, operationId, operation);
  }

  function renderDocumentPreviewPage(tab, page, previewKey, pageIndex) {
    const item = makeElement("figure", { className: "document-preview-page" });
    const frame = makeElement("div", { className: "document-preview-page-frame" });
    const image = makeElement("img", { className: "document-preview-page-image" });
    image.src = previewImageUrl(page.preview_url);
    image.alt = `Page ${page.page_number}`;
    if (page.width_px && page.height_px) {
      image.style.aspectRatio = `${page.width_px} / ${page.height_px}`;
    }
    frame.appendChild(image);
    const zoom = makeElement("button", {
      className: "preview-zoom-button document-preview-zoom-button",
    });
    zoom.type = "button";
    zoom.title = "Open large preview";
    zoom.setAttribute("aria-label", `Open large preview for page ${page.page_number}`);
    zoom.appendChild(createIcon("magnify", "preview-zoom-icon"));
    zoom.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      openDocumentPagePreviewModal(tab, page, previewKey, pageIndex);
    });
    frame.appendChild(zoom);
    item.appendChild(frame);
    item.appendChild(
      makeElement("figcaption", {
        className: "document-preview-page-label",
        text: `Page ${page.page_number}`,
      }),
    );
    return item;
  }

  async function clearDocumentCache(tab, snapshot, key) {
    if (state.documentCacheClearingKeys.has(key)) {
      return;
    }
    state.documentCacheClearingKeys.add(key);
    renderEditor();
    try {
      await sendJson("/api/previews/document/cache/clear", {
        asset_ref: tab.asset.asset_ref,
        updated_content: snapshot.content,
      });
      delete state.documentPreviewStates[key];
      state.documentPreviewGeneration += 1;
    } catch (error) {
      state.documentPreviewStates[key] = {
        status: "error",
        message: `Could not clear document cache: ${error.message}`,
      };
    } finally {
      state.documentCacheClearingKeys.delete(key);
      if (activeTab()?.tabId === tab.tabId) {
        renderEditor();
      }
    }
  }

  function ensureDocumentPreview(tab, snapshot, key) {
    if (!tabSourceReady(tab)) {
      return;
    }
    const existing = state.documentPreviewStates[key];
    if (existing && existing.status !== "queued") {
      return;
    }
    state.documentPreviewStates[key] = { status: "rendering" };
    const generation = state.documentPreviewGeneration;
    sendJson("/api/previews/document/draft", {
      render_role: tab.companionState.explicitPreview ? "preview" : "automatic",
      asset_ref: tab.asset.asset_ref,
      updated_content: snapshot.content,
    })
      .then((payload) => {
        if (generation !== state.documentPreviewGeneration) {
          return;
        }
        state.documentPreviewStates[key] =
          payload.status === "ready"
            ? {
                status: "ready",
                pages: payload.pages || [],
                pageCount: payload.page_count || 0,
              }
            : {
                status: "error",
                message: payload.message || "Document preview unavailable.",
              };
      })
      .catch((error) => {
        if (generation !== state.documentPreviewGeneration) {
          return;
        }
        state.documentPreviewStates[key] = {
          status: "error",
          message: error.message,
        };
      })
      .finally(() => {
        if (generation !== state.documentPreviewGeneration) {
          return;
        }
        const current = document.querySelector(".document-preview-pane");
        if (activeTab() === tab && current?.dataset.documentPreviewStateKey === key) {
          redrawPreviewContent(tab);
        }
      });
  }

  function refreshPageFormatPreviews(tab) {
    document
      .querySelectorAll(`[data-page-format-preview-tab-id="${CSS.escape(tab.tabId)}"]`)
      .forEach((element) => {
        element.replaceWith(
          renderPageFormatPreviewPane(tab, {
            includeZoomButton: element.dataset.pageFormatPreviewZoomButton !== "false",
            large: element.dataset.pageFormatPreviewLarge === "true",
          }),
        );
      });
  }

  function renderStructuredEditorPanel(tab) {
    if (["studio-config", "cli-config"].includes(tab.fileRef?.kind)) {
      return studioConfigEditor(tab, renderEditableAssetReference, renderEditor);
    }
    const card = makeElement("section", {
      className: "asset-editor-card structured-editor-panel",
    });
    if (!structuredEditorAvailableForTab(tab)) {
      card.appendChild(
        makeElement("p", { className: "status-line", text: "Editor unavailable." }),
      );
      return card;
    }
    const data = assetDetailData(tab);
    if (!data) {
      card.appendChild(
        makeElement("p", {
          className: "status-line",
          text: tab.detailsStatus || "Loading editor...",
        }),
      );
      return card;
    }
    if (!tab.creation) card.appendChild(renderAssetSettingsCopyTarget(tab));
    switch (tab.asset.asset_type) {
      case "connection-primitive":
        card.appendChild(renderConnectionPrimitiveEditor(tab));
        break;
      case "connection-port":
        for (const section of renderConnectionPortEditor(tab)) {
          card.appendChild(section);
        }
        break;
      case "brick-geometry":
        card.appendChild(renderBrickGeometryEditor(tab));
        break;
      case "materialized-brick":
        for (const section of renderMaterializedBrickCompanion(tab)) {
          card.appendChild(section);
        }
        break;
      case "material":
        card.appendChild(renderMaterialEditor(tab));
        break;
      case "variable":
        card.appendChild(renderVariableEditor(tab));
        break;
      case "document":
        card.appendChild(renderDocumentEditor(tab));
        break;
      case "set":
        card.appendChild(renderSetEditor(tab));
        break;
      case "transform-template":
        card.appendChild(renderTransformTemplateEditor(tab));
        break;
      case "camera-preset":
        card.appendChild(renderCameraPresetEditor(tab));
        break;
      case "renderer-preset":
        card.appendChild(rendererEditor(tab, applyStructuredAssetDraft));
        break;
      case "lighting-preset":
        card.appendChild(renderLightingPresetEditor(tab));
        break;
      case "scene-preset":
        card.appendChild(renderScenePresetEditor(tab));
        break;
      case "page-format":
        card.appendChild(renderPageFormatEditor(tab));
        break;
      case "document-export-profile":
        card.appendChild(renderDocumentExportProfileEditor(tab));
        break;
      case "video-export-profile":
        card.appendChild(renderVideoExportProfileEditor(tab));
        break;
      case "transition-style":
        card.appendChild(transitionStyleEditor(tab, data, applyStructuredAssetDraft));
        break;
      case "manual-animation-style":
        card.appendChild(renderManualAnimationStyleEditor(tab));
        break;
      case "manual-style":
        card.appendChild(renderManualStyleEditor(tab));
        break;
      case "composition":
        card.appendChild(compositionEditor(tab, data, applyStructuredAssetDraft, initializeAssetPreviewsIn));
        break;
      case "video":
        card.appendChild(renderVideoEditor(tab));
        break;
      default:
        card.appendChild(
          makeElement("p", { className: "status-line", text: "Editor unavailable." }),
        );
    }
    return card;
  }

  function renderSetEditor(tab) {
    const draft = setDraft(tab);
    const fragment = document.createDocumentFragment();

    const details = makeCompanionSection("Set details");
    const controls = makeElement("div", {
      className: "structured-editor-controls",
    });

    const descriptionField = makeElement("label", {
      className: "structured-field",
    });
    descriptionField.appendChild(makeElement("span", { text: "Description" }));
    const descriptionInput = makeElement("textarea", {
      className: "structured-input structured-textarea set-description-input",
    });
    descriptionInput.value = draft.description;
    descriptionInput.addEventListener("input", () => {
      updateSetDraft(
        tab,
        draft,
        (next) => {
          next.description = descriptionInput.value;
        },
        "Set description updated.",
        { rerender: false },
      );
    });
    descriptionField.appendChild(descriptionInput);
    controls.appendChild(descriptionField);
    details.appendChild(controls);
    fragment.appendChild(details);

    const bricks = makeCompanionSection("Bricks");
    bricks.appendChild(scatterButton(tab, { openAsset, reloadProjectData, applyStructuredAssetDraft }));
    const stash = makeElement("button", { className: "action-button", text: "Export as stash" });
    stash.type = "button";
    stash.onclick = () => exportSetAsStash(tab);
    bricks.append(stash, renderSetBrickList(tab, draft));
    fragment.appendChild(bricks);
    return fragment;
  }

  function renderSetBrickList(tab, draft) {
    const list = makeElement("div", { className: "set-brick-list" });
    const aliases = setBrickAliases(draft);
    for (const [index, brick] of draft.bricks.entries()) {
      list.appendChild(renderSetBrickInsertZone(tab, draft, index));
      list.appendChild(renderSetBrickEditor(tab, draft, brick, index, aliases));
    }
    list.appendChild(renderSetBrickAddBox(tab, draft));
    return list;
  }

  function renderSetBrickEditor(tab, draft, brick, index, aliases) {
    const row = makeElement("section", {
      className: `set-brick-editor${setBrickHasErrors(brick, aliases) ? " has-errors" : ""}`,
    });
    const handle = makeIconButton("drag-handle", "Drag to reorder");
    handle.classList.add("set-brick-drag-handle");
    setupSetBrickDragSource(handle, tab, index);
    row.append(handle, renderSetBrickThumbnail(tab, brick));

    const aliasField = makeElement("label", {
      className: "structured-field set-brick-alias-field",
    });
    aliasField.appendChild(makeElement("span", { text: "Alias" }));
    const aliasInput = makeElement("input", {
      className: "structured-input set-brick-alias-input",
    });
    aliasInput.type = "text";
    aliasInput.value = brick.alias;
    aliasInput.addEventListener("input", () => {
      updateSetBrick(
        tab,
        draft,
        index,
        (nextBrick) => {
          nextBrick.alias = aliasInput.value;
        },
        "Set brick alias updated.",
        { rerender: false },
      );
    });
    aliasField.appendChild(aliasInput);
    row.appendChild(aliasField);

    row.appendChild(
      renderEditableAssetReference(tab, {
        assetType: "materialized-brick",
        value: brick.materializedBrickId,
        required: true,
        placeholder: "Select materialized brick",
        onChange: (assetId) => {
          updateSetBrick(
            tab,
            draft,
            index,
            (nextBrick) => {
              nextBrick.materializedBrickId = assetId;
            },
            "Set brick reference updated.",
          );
        },
      }),
    );

    for (const [key, label, name] of [["count", "Count", "count"], ["extraCount", "Extra", "extra"]]) {
      const field = makeElement("label", { className: "structured-field set-brick-count-field" });
      const input = makeElement("input", { className: `structured-input set-brick-${name}-input` });
      input.type = "number";
      input.min = "0";
      input.step = "1";
      input.value = brick[key];
      input.addEventListener("input", () => {
        updateSetBrick(tab, draft, index, (next) => {
          next[key] = input.value === "" && !input.validity.badInput ? "0" : input.value;
        }, "Set brick count updated.", { rerender: false });
      });
      input.onblur = () => {
        if (input.value === "" && !input.validity.badInput) input.value = "0";
      };
      field.append(makeElement("span", { text: label }), input);
      row.appendChild(field);
    }

    const removeButton = makeIconButton("trash", "Remove brick");
    removeButton.classList.add("danger");
    removeButton.addEventListener("click", () => {
      updateSetDraft(
        tab,
        draft,
        (next) => {
          next.bricks.splice(index, 1);
        },
        "Set brick removed.",
      );
    });
    row.appendChild(makeAssetReferenceAlignedActions(removeButton));

    const errors = setBrickErrors(brick, aliases);
    if (errors.length > 0) {
      const warning = makeElement("div", {
        className: "structured-editor-warning set-brick-warning",
        text: errors.join(" "),
      });
      row.appendChild(warning);
    }
    return row;
  }

  function renderSetBrickInsertZone(tab, draft, index) {
    const zone = makeElement("div", {
      className: "set-brick-insert-zone",
    });
    setupSetBrickDropTarget(zone, tab, draft, index);
    return zone;
  }

  function renderSetBrickAddBox(tab, draft) {
    const box = makeElement("section", {
      className: "set-brick-editor set-brick-add-box",
    });
    const actions = makeElement("div", { className: "transformation-step-add-actions" });
    const button = makeElement("button", { className: "transformation-add-button" });
    button.type = "button";
    button.appendChild(createIcon("materialized-brick", "transformation-add-button-icon"));
    button.appendChild(makeElement("span", { text: "Add brick" }));
    button.addEventListener("click", () => {
      const currentDraft = setDraft(tab);
      applySetDraft(
        tab,
        insertSetBrick(currentDraft, currentDraft.bricks.length, null),
        "Set brick added.",
      );
    });
    actions.appendChild(button);
    box.appendChild(actions);
    setupSetBrickDropTarget(box, tab, draft, draft.bricks.length, {
      internalDropBehavior: "copy",
    });
    return box;
  }

  function updateSetBrick(tab, draft, index, updater, status, options = {}) {
    updateSetDraft(
      tab,
      draft,
      (next) => {
        const brick = next.bricks[index];
        if (brick) {
          updater(brick);
        }
      },
      status,
      options,
    );
    if (options.rerender === false) updateSetInventoryEntry(setDraft(tab), index);
  }

  function updateSetDraft(tab, draft, updater, status, options = {}) {
    const next = cloneSetDraft(setDraft(tab));
    updater(next);
    applySetDraft(tab, next, status, options);
  }

  function applySetDraft(tab, draft, status, options = {}) {
    const normalized = normalizedSetDraft(draft);
    applyStructuredAssetDraft(
      tab,
      setSourceObject(normalized),
      status,
      { ...options, draftKey: "set", normalizedDraft: normalized },
    );
  }

  function setupSetBrickDropTarget(zone, tab, draft, index, options = {}) {
    const leaveTarget = () => {
      zone.classList.remove("drag-over", "drag-rejected");
    };
    const dropMode = (event) => setBrickDropMode(event, tab);
    const internalDropBehavior = options.internalDropBehavior || "move";
    zone.addEventListener("dragenter", (event) => {
      const mode = dropMode(event);
      if (!mode) {
        return;
      }
      zone.classList.toggle("drag-over", mode !== "rejected");
      zone.classList.toggle("drag-rejected", mode === "rejected");
    });
    zone.addEventListener("dragover", (event) => {
      const mode = dropMode(event);
      if (!mode) {
        return;
      }
      if (mode !== "rejected") {
        event.preventDefault();
        event.dataTransfer.dropEffect =
          mode === "move" && internalDropBehavior === "copy" ? "copy" : mode;
      } else {
        event.dataTransfer.dropEffect = "none";
      }
      zone.classList.toggle("drag-over", mode !== "rejected");
      zone.classList.toggle("drag-rejected", mode === "rejected");
    });
    zone.addEventListener("dragleave", (event) => {
      if (!zone.contains(event.relatedTarget)) {
        leaveTarget();
      }
    });
    zone.addEventListener("drop", (event) => {
      const mode = dropMode(event);
      leaveTarget();
      if (!mode || mode === "rejected") {
        return;
      }
      event.preventDefault();
      event.stopPropagation();
      if (mode === "move") {
        const payload = setBrickDropPayload(event);
        if (!payload || payload.tabId !== tab.tabId) {
          return;
        }
        const currentDraft = setDraft(tab);
        const targetIndex =
          internalDropBehavior === "copy" ? currentDraft.bricks.length : index;
        applySetDraft(
          tab,
          internalDropBehavior === "copy"
            ? copySetBrick(currentDraft, payload.index, targetIndex)
            : moveSetBrick(currentDraft, payload.index, targetIndex),
          internalDropBehavior === "copy" ? "Set brick copied." : "Set brick moved.",
        );
        return;
      }
      const payload = assetDropPayload(event);
      if (!payload || payload.asset_type !== "materialized-brick") {
        return;
      }
      const currentDraft = setDraft(tab);
      applySetDraft(
        tab,
        insertSetBrick(currentDraft, index, payload.asset_id),
        "Materialized brick added to set.",
      );
    });
  }

  return { refreshPageFormatPreviews, renderDocumentExportPane, renderDocumentPreviewPane, renderPageFormatPreviewControls, renderStructuredEditorPanel, renderVideoExportPane };
}
