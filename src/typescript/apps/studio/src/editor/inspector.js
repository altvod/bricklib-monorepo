import { directionPreview } from "../print-direction.js";
import { renderMaterializations } from "./materializations.js";
import { sendJson } from "../api.ts";
import { previewImageUrl, saveEditorWorkspace, updateAssetSelection } from "../browser.js";
import { closeAssetReferencePickers, renderSetInventoryPreviewPane } from "../controls.js";
import { applyRequestError, structuredEditorAvailableForTab, tabSourceReady, tabTitle, updateEditorPositionStatus } from "../editing.js";
import { renderPageFormatPreviewSvg } from "../exports.js";
import { assetFromRef, clearPendingStructuredDraft, clearStructuredDraftCaches, editorMode, isTagCloudTab, makeElement, nextSourceDraftSequence, previewModesForTab, selectedPreviewMode, setMainPanelMode, titleCase } from "../foundation.js";
import { createIcon } from "../icons.ts";
import { assetCreateCopyPayload, assetCreateCopySubtitle, assetSettingsCopyCandidate, copySettingsModalStillActive, copySettingsSelectedKeys, defaultAssetOperationId, derivedAssetSourcePathName, documentPreviewModalPageIndex, groupReferenceItemsByType, loadCopySettingsPlan, makeDocumentPreviewPageButton, renderAssetCreateCopyValidation, renderEditorPreview, renderMaterialEditorPreview, renderVariablePreviewPane, scrollSelectedBrowserItemIntoView, scrollSelectedTreeNodeIntoView } from "../inspector.js";
import { attachPanelScroller } from "../operations.js";
import { rendererSubject, currentEditorExportSnapshot, previewOptionsForElement, editorDraftPreviewSupportedForTab, editorPreviewAutoRefreshEnabled, editorPreviewIsStale, editorPreviewRenderSnapshot } from "../preview.js";
import { assetIconName, configFileIconName, makeActionButton, makeIconButton } from "../preview-controls.js";
import { assetOwnerLabel } from "../references.js";
import { showError } from "../shell.js";
import { elements, state } from "../state.js";
import { ownerEntityRef, ownerFilterValueForAsset, ownerFilterValueForConfigFile, setupAssetDragSource, setupAssetDropTarget } from "../structure.js";
import { applyAssetTagState, findKnownAsset, knownAssetsOfType, resetBamsStepInspection, syncSelectionToActiveTab, syncTabDirty } from "../values.js";

import { rendererPreview } from "./renderer-preview.js";
import { runStill, stillActions } from "./still-render.js";
import { loadAssetPreview, previewDimensionsForElement } from "../models.js";
import { compositionPreview } from "./composition-preview.js";

export function createInspector({applyStructuredAssetDraft, saveActiveTab, initializeAssetPreviewsIn, scheduleEditorPreviewAutoRefresh, handleSourceEditorInput, loadBrowserItems, openAsset, refreshEditorDraftPreview, reloadProjectData, renderActiveModal, renderAssets, renderBamsCompanion, renderBrickGeometryCompanion, renderDocumentExportPane, renderDocumentPreviewPane, renderEditor, renderEditorTabsOnly, renderPageFormatPreviewControls, renderTree, renderVideoExportPane, setEditorPreviewAutoRefresh, setupModalOverlayDismiss, syncAndRenderSelection}) {
  function renderAssetSettingsCopyTarget(tab) {
    const assetType = tab.asset.asset_type;
    const target = makeElement("div", {
      className: "asset-copy-target asset-settings-copy-target",
      text: `Drop or select ${assetType} to copy settings`,
    });
    target.tabIndex = 0;
    target.setAttribute("role", "button");
    target.dataset.hint = "Choose a compatible asset to review which settings to copy.";
    target.addEventListener("keydown", (event) => {
      if (event.target === target && ["Enter", " "].includes(event.key)) {
        event.preventDefault();
        target.click();
      }
    });
    setupAssetDropTarget(
      target,
      [assetType],
      (payload) => {
        const asset = assetFromRef(payload.asset_ref, payload);
        if (assetSettingsCopyCandidate(tab, asset)) {
          openCopySettingsModal(tab, asset);
        }
      },
      {
        acceptsPayload: (payload) =>
          assetSettingsCopyCandidate(tab, assetFromRef(payload.asset_ref, payload)),
        stopPropagation: true,
      },
    );
    target.addEventListener("click", (event) => {
      event.stopPropagation();
      showSettingsCopySelector(tab, target);
    });
    return target;
  }

  function showSettingsCopySelector(tab, target) {
    closeAssetReferencePickers();
    const picker = makeElement("div", {
      className: "asset-reference-picker asset-settings-copy-picker",
    });
    picker.tabIndex = -1;
    picker.addEventListener("click", (event) => event.stopPropagation());
    picker.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        picker.hidden = true;
      }
    });
    const assets = knownAssetsOfType(tab.asset.asset_type, tab.asset.owner_id).filter(
      (asset) => assetSettingsCopyCandidate(tab, asset),
    );
    if (assets.length === 0) {
      picker.appendChild(
        makeElement("p", {
          className: "asset-reference-picker-empty",
          text: `No other ${titleCase(tab.asset.asset_type)} assets found.`,
        }),
      );
    } else {
      for (const asset of assets) {
        const button = makeElement("button", {
          className: "asset-reference-picker-option",
        });
        button.type = "button";
        button.appendChild(
          createIcon(
            assetIconName(tab.asset.asset_type),
            "asset-reference-picker-icon",
          ),
        );
        button.appendChild(
          makeElement("span", {
            className: "asset-reference-picker-id",
            text: asset.asset_id,
          }),
        );
        button.appendChild(
          makeElement("span", {
            className: "asset-reference-picker-owner",
            text: assetOwnerLabel(asset),
          }),
        );
        button.addEventListener("click", () => {
          picker.remove();
          openCopySettingsModal(tab, asset);
        });
        picker.appendChild(button);
      }
    }
    target.appendChild(picker);
    picker.focus();
  }

  function openCopySettingsModal(targetTab, sourceAsset) {
    const source = assetFromRef(sourceAsset.asset_ref || sourceAsset, sourceAsset);
    state.activeModal = {
      type: "copy-settings",
      targetTabId: targetTab.tabId,
      sourceAsset: source,
      planStatus: "loading",
      planError: null,
      sections: [],
      selectedSectionKeys: [],
    };
    renderActiveModal();
    loadCopySettingsPlan(targetTab, source)
      .then((payload) => {
        if (!copySettingsModalStillActive(targetTab, source)) {
          return;
        }
        const sections = payload.sections || [];
        state.activeModal.sections = sections;
        state.activeModal.selectedSectionKeys = sections
          .filter((section) => section.selected !== false)
          .map((section) => section.key);
        state.activeModal.planStatus = "ready";
        state.activeModal.planError = null;
        renderActiveModal();
      })
      .catch((error) => {
        if (!copySettingsModalStillActive(targetTab, source)) {
          return;
        }
        state.activeModal.planStatus = "error";
        state.activeModal.planError = error.message;
        renderActiveModal();
      });
  }

  function renderCopySettingsModal(modalState) {
    const targetTab = state.openTabs.find((tab) => tab.tabId === modalState.targetTabId);
    if (!targetTab) {
      state.activeModal = null;
      return null;
    }
    const overlay = makeElement("div", { className: "modal-overlay" });
    const dialog = makeElement("section", {
      className: "modal-dialog copy-settings-modal",
    });
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    setupModalOverlayDismiss(overlay, dialog);

    const header = makeElement("header", { className: "modal-header" });
    header.appendChild(makeElement("h2", { text: "Copy Settings?" }));
    header.appendChild(
      makeElement("p", {
        text: `${modalState.sourceAsset.asset_id} -> ${targetTab.asset.asset_id}`,
      }),
    );
    dialog.appendChild(header);

    const body = makeElement("div", { className: "modal-body" });
    body.appendChild(
      makeElement("p", {
        text: `Select ${targetTab.asset.asset_type} sections to copy. The asset ID is never copied.`,
      }),
    );
    body.appendChild(renderCopySettingsSectionList(modalState));
    if (targetTab.dirty) {
      body.appendChild(
        makeElement("p", {
          className: "copy-settings-warning",
          text: "Current unsaved editor changes will be replaced.",
        }),
      );
    }
    dialog.appendChild(body);

    const footer = makeElement("footer", { className: "modal-actions" });
    const cancel = makeActionButton("secondary", "Cancel", "close-tab");
    cancel.type = "button";
    cancel.addEventListener("click", () => {
      state.activeModal = null;
      renderActiveModal();
    });
    const copyButton = makeActionButton("save", "Copy", "plus");
    copyButton.type = "button";
    copyButton.disabled =
      modalState.planStatus !== "ready" ||
      copySettingsSelectedKeys(modalState).length === 0;
    copyButton.addEventListener("click", () => {
      const source = modalState.sourceAsset;
      const sections = copySettingsSelectedKeys(modalState);
      state.activeModal = null;
      renderActiveModal();
      copyAssetSettings(targetTab, source, sections).catch(showError);
    });
    footer.appendChild(cancel);
    footer.appendChild(copyButton);
    dialog.appendChild(footer);
    overlay.appendChild(dialog);
    return overlay;
  }

  function openAssetCreateCopyModal(action) {
    const id = defaultAssetOperationId(action);
    state.activeModal = {
      type: "asset-create-copy",
      mode: action.mode,
      assetType: action.assetType,
      owner: action.owner,
      structuralParent: action.structuralParent || ownerEntityRef(action.owner),
      sourceAsset: action.sourceAsset || null,
      id,
      derivePath: true,
      pathName: derivedAssetSourcePathName(action.assetType, id),
      copyContents: false,
      validationStatus: "idle",
      validationSequence: 0,
      validationResult: null,
      validationError: null,
      saving: false,
    };
    renderActiveModal();
    validateAssetCreateCopyModal();
  }

  function renderAssetCreateCopyModal(modalState) {
    const overlay = makeElement("div", { className: "modal-overlay" });
    const dialog = makeElement("section", {
      className: "modal-dialog asset-create-copy-modal",
    });
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    setupModalOverlayDismiss(overlay, dialog);

    const operation = modalState.mode === "copy" ? "Copy" : "New";
    const header = makeElement("header", { className: "modal-header" });
    header.appendChild(
      makeElement("h2", { text: `${operation} ${modalState.assetType}` }),
    );
    const subtitle = makeElement("p");
    header.appendChild(subtitle);
    dialog.appendChild(header);

    const body = makeElement("div", { className: "modal-body asset-create-copy-body" });
    if (modalState.mode === "copy" && modalState.assetType === "set") {
      body.appendChild(renderSetCopyModeField(modalState));
    }
    const idField = makeElement("label", { className: "structured-field" });
    idField.appendChild(makeElement("span", { text: "ID" }));
    const idInput = makeElement("input", {
      className: "structured-input asset-operation-id-input",
    });
    idInput.value = modalState.id;
    idInput.addEventListener("input", () => {
      modalState.id = idInput.value;
      if (modalState.derivePath) {
        modalState.pathName = derivedAssetSourcePathName(
          modalState.assetType,
          modalState.id.trim(),
        );
      }
      validateAssetCreateCopyModal();
    });
    idField.appendChild(idInput);
    body.appendChild(idField);

    const deriveField = makeElement("label", {
      className: "structured-checkbox-field asset-operation-derived-path",
    });
    const deriveInput = makeElement("input");
    deriveInput.type = "checkbox";
    deriveInput.checked = modalState.derivePath;
    deriveInput.addEventListener("change", () => {
      modalState.derivePath = deriveInput.checked;
      if (modalState.derivePath) {
        modalState.pathName = derivedAssetSourcePathName(
          modalState.assetType,
          modalState.id.trim(),
        );
      }
      renderActiveModal();
      validateAssetCreateCopyModal();
    });
    deriveField.appendChild(deriveInput);
    deriveField.appendChild(makeElement("span", { text: "Derive path from ID" }));
    body.appendChild(deriveField);

    if (!modalState.derivePath) {
      const pathField = makeElement("label", { className: "structured-field" });
      pathField.appendChild(makeElement("span", { text: "Path" }));
      const pathInput = makeElement("input", {
        className: "structured-input asset-operation-path-input",
      });
      pathInput.value = modalState.pathName;
      pathInput.addEventListener("input", () => {
        modalState.pathName = pathInput.value;
        validateAssetCreateCopyModal();
      });
      pathField.appendChild(pathInput);
      body.appendChild(pathField);
    }
    const validation = makeElement("div");
    body.appendChild(validation);
    dialog.appendChild(body);

    const footer = makeElement("footer", { className: "modal-actions" });
    const cancel = makeActionButton("secondary", "Cancel", "close-tab");
    cancel.type = "button";
    cancel.addEventListener("click", () => {
      state.activeModal = null;
      renderActiveModal();
    });
    const actionButton = makeActionButton(
      "save",
      modalState.mode === "copy" ? "Copy" : "Create",
      "plus",
    );
    actionButton.type = "button";
    modalState.refreshValidation = () => {
      subtitle.textContent = assetCreateCopySubtitle(modalState);
      validation.replaceChildren(renderAssetCreateCopyValidation(modalState));
      actionButton.disabled =
        modalState.saving ||
        modalState.validationStatus !== "ready" ||
        modalState.validationResult?.can_save !== true;
    };
    modalState.refreshValidation();
    actionButton.addEventListener("click", () => {
      runAssetCreateCopyModalAction().catch(showError);
    });
    footer.appendChild(cancel);
    footer.appendChild(actionButton);
    dialog.appendChild(footer);
    overlay.appendChild(dialog);
    return overlay;
  }

  function renderSetCopyModeField(modalState) {
    const group = makeElement("div", { className: "asset-set-copy-options" });
    for (const option of [
      ["set-only", "Copy set only"],
      ["with-contents", "Copy set and contents"],
    ]) {
      const label = makeElement("label", { className: "structured-checkbox-field" });
      const input = makeElement("input");
      input.type = "radio";
      input.name = "set-copy-mode";
      input.checked =
        (modalState.copyContents && option[0] === "with-contents") ||
        (!modalState.copyContents && option[0] === "set-only");
      input.addEventListener("change", () => {
        modalState.copyContents = option[0] === "with-contents";
        renderActiveModal();
        validateAssetCreateCopyModal();
      });
      label.appendChild(input);
      label.appendChild(makeElement("span", { text: option[1] }));
      group.appendChild(label);
    }
    return group;
  }

  function validateAssetCreateCopyModal() {
    const modalState = state.activeModal;
    if (modalState?.type !== "asset-create-copy") {
      return;
    }
    const id = modalState.id.trim();
    modalState.validationSequence += 1;
    const sequence = modalState.validationSequence;
    modalState.validationError = null;
    if (!id) {
      modalState.validationStatus = "ready";
      modalState.validationResult = {
        can_save: false,
        diagnostics: [{ severity: "error", message: "ID cannot be empty." }],
      };
      modalState.refreshValidation();
      return;
    }
    modalState.validationStatus = "checking";
    modalState.refreshValidation();
    const endpoint =
      modalState.mode === "copy" ? "/api/assets/check-copy" : "/api/assets/check-create";
    sendJson(endpoint, assetCreateCopyPayload(modalState))
      .then((result) => {
        if (
          state.activeModal !== modalState ||
          modalState.validationSequence !== sequence
        ) {
          return;
        }
        modalState.validationStatus = "ready";
        modalState.validationResult = result;
        modalState.validationError = null;
        modalState.refreshValidation();
      })
      .catch((error) => {
        if (
          state.activeModal !== modalState ||
          modalState.validationSequence !== sequence
        ) {
          return;
        }
        modalState.validationStatus = "error";
        modalState.validationResult = null;
        modalState.validationError = error.message;
        modalState.refreshValidation();
      });
  }

  async function runAssetCreateCopyModalAction() {
    const modalState = state.activeModal;
    if (modalState?.type !== "asset-create-copy" || modalState.saving) {
      return;
    }
    modalState.saving = true;
    renderActiveModal();
    const endpoint =
      modalState.mode === "copy" ? "/api/assets/copy" : "/api/assets/create";
    const result = await sendJson(endpoint, assetCreateCopyPayload(modalState));
    if (!result.can_save) {
      modalState.saving = false;
      modalState.validationStatus = "ready";
      modalState.validationResult = result;
      renderActiveModal();
      return;
    }
    state.activeModal = null;
    renderActiveModal();
    await reloadProjectData();
    const asset = findKnownAsset(result.updated_asset_ref) ||
      assetFromRef(result.updated_asset_ref, {
        source_filename: result.source_filename,
        source_location: null,
        structural_parent: modalState.structuralParent,
        capabilities: null,
        tags: result.updated_asset?.tags || [],
      });
    await openAsset(asset);
  }

  function renderCopySettingsSectionList(modalState) {
    if (modalState.planStatus === "loading") {
      return makeElement("p", {
        className: "status-line",
        text: "Loading copyable sections...",
      });
    }
    if (modalState.planStatus === "error") {
      return makeElement("p", {
        className: "error-line",
        text: modalState.planError || "Could not load copyable sections.",
      });
    }
    const sections = modalState.sections || [];
    if (sections.length === 0) {
      return makeElement("p", {
        className: "status-line",
        text: "No copyable sections found.",
      });
    }
    const list = makeElement("div", { className: "copy-settings-section-list" });
    const selected = new Set(copySettingsSelectedKeys(modalState));
    for (const section of sections) {
      const label = makeElement("label", { className: "copy-settings-section-item" });
      const input = makeElement("input");
      input.type = "checkbox";
      input.checked = selected.has(section.key);
      input.addEventListener("change", () => {
        const keys = new Set(copySettingsSelectedKeys(modalState));
        if (input.checked) {
          keys.add(section.key);
        } else {
          keys.delete(section.key);
        }
        modalState.selectedSectionKeys = [...keys].filter((key) =>
          sections.some((candidate) => candidate.key === key),
        );
        renderActiveModal();
      });
      label.appendChild(input);
      label.appendChild(
        makeElement("span", {
          className: "copy-settings-section-label",
          text: section.label || titleCase(section.key),
        }),
      );
      label.appendChild(
        makeElement("span", {
          className: "copy-settings-section-key",
          text: section.key,
        }),
      );
      list.appendChild(label);
    }
    return list;
  }

  function applyCopiedAssetSettingsResult(tab, result) {
    nextSourceDraftSequence(tab);
    tab.content = result.updated_content;
    if (result.data && typeof result.data === "object") {
      tab.details = {
        ...(tab.details || {}),
        data: {
          ...(tab.details?.data || {}),
          ...result.data,
        },
      };
      tab.detailsStatus = "Details updated.";
    }
    clearStructuredDraftCaches(tab);
    syncTabDirty(tab);
    resetBamsStepInspection(tab);
    handleSourceEditorInput(tab);
    if (Array.isArray(result.updated_asset?.tags)) {
      applyAssetTagState(tab, result.updated_asset.tags, { draft: true });
      renderTree();
      renderAssets();
    }
  }

  async function copyAssetSettings(targetTab, sourceAsset, sections) {
    if (targetTab.busy) {
      return;
    }
    const targetTabId = targetTab.tabId;
    targetTab.busy = true;
    targetTab.status = "Copying settings...";
    renderEditor();
    try {
      const result = await sendJson("/api/assets/copy-settings", {
        target_asset_ref: targetTab.asset.asset_ref,
        source_asset_ref: sourceAsset.asset_ref,
        sections,
      });
      targetTab =
        state.openTabs.find((candidate) => candidate.tabId === targetTabId) ||
        targetTab;
      targetTab.diagnostics = result.diagnostics || [];
      targetTab.lastResult = {
        operation: "copy-settings",
        canSave: result.can_save,
        originalId: result.original_id || null,
        idChanged: Boolean(result.id_changed),
        updatedId: result.updated_id || null,
        sourceFilename: result.source_filename || null,
        targetFilename: result.target_filename || result.target_name || null,
        sourcePathKind: result.path_kind || result.changes?.path?.path_kind || null,
        sourcePathName: result.source_name || result.changes?.path?.source_name || null,
        targetPathName: result.target_name || result.changes?.path?.target_name || null,
        changes: result.changes || null,
        updatedFiles: result.updated_files || [],
        updatedReferences: result.updated_references || [],
        affectedAssets: result.affected_assets || [],
      };
      if (result.can_save && typeof result.updated_content === "string") {
        applyCopiedAssetSettingsResult(targetTab, result);
        targetTab.status = "Settings copied.";
      } else {
        targetTab.status = "Copy blocked.";
        targetTab.primaryView = "diagnostics";
      }
    } catch (error) {
      applyRequestError(targetTab, error, "Copy failed.");
      targetTab.primaryView = "diagnostics";
    } finally {
      targetTab.busy = false;
      renderEditor();
      saveEditorWorkspace();
    }
  }

  function openPageFormatPreviewModal(tab) {
    state.activeModal = {
      type: "page-preview-zoom",
      tabId: tab.tabId,
    };
    renderActiveModal();
  }

  function openDocumentPagePreviewModal(tab, page, previewKey = null, pageIndex = null) {
    state.activeModal = {
      type: "document-page-preview-zoom",
      tabId: tab.tabId,
      previewKey,
      pageIndex,
      pageNumber: page.page_number,
      previewUrl: page.preview_url,
      widthPx: page.width_px,
      heightPx: page.height_px,
    };
    renderActiveModal();
  }

  function openManualStepPreviewModal(tab, step, previewState) {
    state.activeModal = {
      type: "manual-step-preview-zoom",
      tabId: tab.tabId,
      stepLabel: step.label,
      previewUrl: previewState.previewUrl,
      renderWidth: previewState.renderWidth,
      renderHeight: previewState.renderHeight,
    };
    renderActiveModal();
  }

  function renderPageFormatPreviewModal(modalState) {
    const tab = state.openTabs.find((candidate) => candidate.tabId === modalState.tabId);
    if (!tab) {
      state.activeModal = null;
      return null;
    }
    const overlay = makeElement("div", { className: "modal-overlay" });
    const dialog = makeElement("section", {
      className: "modal-dialog page-format-preview-modal",
    });
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-label", "Large page preview");
    setupModalOverlayDismiss(overlay, dialog);

    const header = makeElement("header", {
      className: "modal-header modal-header-with-action",
    });
    const heading = makeElement("div");
    heading.appendChild(makeElement("h2", { text: "Page Preview" }));
    heading.appendChild(makeElement("p", { text: tabTitle(tab) }));
    header.appendChild(heading);
    const close = makeIconButton("close-tab", "Close preview");
    close.addEventListener("click", () => {
      state.activeModal = null;
      renderActiveModal();
    });
    header.appendChild(close);
    dialog.appendChild(header);

    const body = makeElement("div", { className: "modal-body" });
    body.appendChild(
      renderPageFormatPreviewPane(tab, {
        includeZoomButton: false,
        large: true,
      }),
    );
    dialog.appendChild(body);
    overlay.appendChild(dialog);
    return overlay;
  }

  function renderManualStepPreviewModal(modalState) {
    const tab = state.openTabs.find((candidate) => candidate.tabId === modalState.tabId);
    if (!tab || !modalState.previewUrl) {
      state.activeModal = null;
      return null;
    }
    const overlay = makeElement("div", { className: "modal-overlay" });
    const dialog = makeElement("section", {
      className: "modal-dialog manual-preview-modal",
    });
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-label", "Large manual step preview");
    setupModalOverlayDismiss(overlay, dialog);

    const header = makeElement("header", {
      className: "modal-header modal-header-with-action",
    });
    const heading = makeElement("div");
    heading.appendChild(makeElement("h2", { text: "Manual Preview" }));
    heading.appendChild(
      makeElement("p", {
        text: `${tabTitle(tab)}, ${modalState.stepLabel || "step"}`,
      }),
    );
    header.appendChild(heading);
    const close = makeIconButton("close-tab", "Close preview");
    close.addEventListener("click", () => {
      state.activeModal = null;
      renderActiveModal();
    });
    header.appendChild(close);
    dialog.appendChild(header);

    const body = makeElement("div", { className: "modal-body" });
    const frame = makeElement("div", { className: "manual-preview-modal-frame" });
    const image = makeElement("img", {
      className: "manual-preview-modal-image",
    });
    image.src = previewImageUrl(modalState.previewUrl);
    image.alt = modalState.stepLabel || "Manual step preview";
    if (modalState.renderWidth && modalState.renderHeight) {
      image.width = modalState.renderWidth;
      image.height = modalState.renderHeight;
      image.style.aspectRatio = `${modalState.renderWidth} / ${modalState.renderHeight}`;
    }
    frame.appendChild(image);
    body.appendChild(frame);
    dialog.appendChild(body);
    overlay.appendChild(dialog);
    return overlay;
  }

  function renderDocumentPagePreviewModal(modalState) {
    const tab = state.openTabs.find((candidate) => candidate.tabId === modalState.tabId);
    const previewState = state.documentPreviewStates[modalState.previewKey];
    const pages = Array.isArray(previewState?.pages) ? previewState.pages : [];
    const fallbackPage = {
      page_number: modalState.pageNumber,
      preview_url: modalState.previewUrl,
      width_px: modalState.widthPx,
      height_px: modalState.heightPx,
    };
    const pageIndex = documentPreviewModalPageIndex(modalState, pages);
    const page = pages[pageIndex] || fallbackPage;
    if (!tab || !page.preview_url) {
      state.activeModal = null;
      return null;
    }
    const hasPageNavigation = pages.length > 1;
    const overlay = makeElement("div", { className: "modal-overlay" });
    const dialog = makeElement("section", {
      className: "modal-dialog document-preview-modal",
    });
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-label", "Large document page preview");
    setupModalOverlayDismiss(overlay, dialog);

    const header = makeElement("header", {
      className: "modal-header document-preview-modal-header",
    });
    const heading = makeElement("div");
    heading.appendChild(makeElement("h2", { text: "Document Preview" }));
    heading.appendChild(
      makeElement("p", {
        text: `${tabTitle(tab)}, page ${page.page_number || "-"}`,
      }),
    );
    header.appendChild(heading);
    const pageActions = makeElement("div", {
      className: "document-preview-page-actions",
    });
    const previous = makeDocumentPreviewPageButton("<", "Previous page");
    previous.disabled = !hasPageNavigation || pageIndex <= 0;
    previous.addEventListener("click", () => {
      state.activeModal.pageIndex = Math.max(0, pageIndex - 1);
      renderActiveModal();
    });
    pageActions.appendChild(previous);
    const next = makeDocumentPreviewPageButton(">", "Next page");
    next.disabled = !hasPageNavigation || pageIndex >= pages.length - 1;
    next.addEventListener("click", () => {
      state.activeModal.pageIndex = Math.min(pages.length - 1, pageIndex + 1);
      renderActiveModal();
    });
    pageActions.appendChild(next);
    header.appendChild(pageActions);
    const close = makeIconButton("close-tab", "Close preview");
    close.addEventListener("click", () => {
      state.activeModal = null;
      renderActiveModal();
    });
    header.appendChild(close);
    dialog.appendChild(header);

    const body = makeElement("div", { className: "modal-body" });
    const frame = makeElement("div", { className: "document-preview-modal-frame" });
    const image = makeElement("img", {
      className: "document-preview-modal-image",
    });
    image.src = previewImageUrl(page.preview_url);
    image.alt = `Page ${page.page_number || ""}`;
    if (page.width_px && page.height_px) {
      image.width = page.width_px;
      image.height = page.height_px;
      image.style.aspectRatio = `${page.width_px} / ${page.height_px}`;
    }
    frame.appendChild(image);
    body.appendChild(frame);
    dialog.appendChild(body);
    overlay.appendChild(dialog);
    return overlay;
  }

  function renderAssetReferenceMetadata(tab) {
    const section = makeElement("div", { className: "asset-reference-metadata" });
    if (!tab.metadata) {
      section.appendChild(
        makeElement("p", {
          className: "status-line",
          text: tab.metadataStatus || "Metadata unavailable.",
        }),
      );
      return section;
    }
    const dependsOn = renderTopReferenceSection(
      "Depends on",
      tab.metadata.dependencies || {},
    );
    const usedBy = renderTopReferenceSection("Used by", tab.metadata.used_by || {});
    if (dependsOn) {
      section.appendChild(dependsOn);
    }
    if (usedBy) {
      section.appendChild(usedBy);
    }
    const unresolved = tab.metadata.unresolved_references || [];
    if (unresolved.length > 0) {
      const warning = makeElement("p", {
        className: "metadata-warning",
        text: `${unresolved.length} unresolved ${
          unresolved.length === 1 ? "reference" : "references"
        }`,
      });
      section.appendChild(warning);
    }
    if (section.children.length === 0) {
      return null;
    }
    return section;
  }

  function renderTopReferenceSection(label, groups) {
    const direct = groups.direct || [];
    const transitive = groups.transitive || [];
    if (direct.length + transitive.length === 0) {
      return null;
    }
    const section = makeElement("details", { className: "reference-section" });
    section.appendChild(
      makeElement("summary", {
        className: "reference-section-summary",
        text: `${label} (${direct.length + transitive.length})`,
      }),
    );
    const directSection = renderReferenceSubsection("Direct", direct);
    const transitiveSection = renderReferenceSubsection("Transitive", transitive);
    if (directSection) {
      section.appendChild(directSection);
    }
    if (transitiveSection) {
      section.appendChild(transitiveSection);
    }
    return section;
  }

  function renderReferenceSubsection(label, items) {
    if (items.length === 0) {
      return null;
    }
    const section = makeElement("details", { className: "reference-subsection" });
    section.appendChild(
      makeElement("summary", {
        className: "reference-subsection-summary",
        text: `${label} (${items.length})`,
      }),
    );
    const groups = groupReferenceItemsByType(items);
    for (const [groupLabel, groupItems] of groups) {
      const group = makeElement("div", { className: "reference-group" });
      group.appendChild(makeElement("h3", { text: groupLabel }));
      const list = makeElement("div", { className: "reference-list" });
      for (const item of groupItems) {
        list.appendChild(renderReferenceItem(item));
      }
      group.appendChild(list);
      section.appendChild(group);
    }
    return section;
  }

  function renderReferenceItem(item) {
    const button = makeElement("button", { className: "reference-item" });
    button.type = "button";
    const kind = item.asset_type || item.kind;
    const iconName =
      item.scope === "library-asset" || item.scope === "project-asset"
        ? assetIconName(kind)
        : configFileIconName(kind);
    button.appendChild(createIcon(iconName, "reference-item-icon"));
    button.appendChild(
      makeElement("span", {
        text: item.asset_id || item.id || item.title || "-",
      }),
    );
    button.addEventListener("click", () => openReferenceItem(item).catch(showError));
    if (item.asset_ref || item.scope === "library-asset" || item.scope === "project-asset") {
      const ref =
        item.asset_ref ||
        {
          owner: {
            type: item.scope === "project-asset" ? "project" : "library",
            id: item.project_id || item.library_id,
          },
          kind: item.asset_type,
          id: item.asset_id,
        };
      setupAssetDragSource(
        button,
        assetFromRef(ref, {
          source_filename: item.source_filename || null,
          tags: item.tags || [],
        }),
      );
    }
    return button;
  }

  async function openReferenceItem(item) {
    if (item.asset_ref || item.scope === "library-asset" || item.scope === "project-asset") {
      const ref =
        item.asset_ref ||
        {
          owner: {
            type: item.scope === "project-asset" ? "project" : "library",
            id: item.project_id || item.library_id,
          },
          kind: item.asset_type,
          id: item.asset_id,
        };
      const asset =
        findKnownAsset(ref) ||
        assetFromRef(ref, {
          source_filename: item.source_filename || null,
          tags: item.tags || [],
        });
      await openAsset(asset);
    }
  }

  function renderEditorTitle(tab) {
    const title = makeElement("h2", { className: "editor-title" });
    if (isTagCloudTab(tab)) {
      title.appendChild(createIcon("tag-cloud", "editor-title-icon"));
    } else if (tab.scope === "asset") {
      title.appendChild(
        createIcon(assetIconName(tab.asset.asset_type), "editor-title-icon"),
      );
    } else if (tab.scope === "config-file") {
      title.appendChild(
        createIcon(configFileIconName(tab.fileRef?.kind), "editor-title-icon"),
      );
    }
    title.appendChild(makeElement("span", { text: tabTitle(tab) }));
    if (!tab.creation && (tab.scope === "asset" || tab.scope === "config-file")) {
      const actions = makeElement("span", { className: "editor-title-actions" });
      const findStructure = makeElement("button", {
        className: "editor-title-action",
        title: "Find in structure",
      });
      findStructure.type = "button";
      findStructure.setAttribute("aria-label", "Find in structure");
      findStructure.appendChild(createIcon("structure"));
      findStructure.addEventListener("click", (event) => {
        event.stopPropagation();
        locateTabInStructure(tab);
      });
      const findAssets = makeElement("button", {
        className: "editor-title-action",
        title: "Find in assets",
      });
      findAssets.type = "button";
      findAssets.setAttribute("aria-label", "Find in assets");
      findAssets.appendChild(createIcon("assets"));
      findAssets.addEventListener("click", (event) => {
        event.stopPropagation();
        locateTabInAssets(tab).catch(showError);
      });
      actions.appendChild(findStructure);
      actions.appendChild(findAssets);
      title.appendChild(actions);
    }
    return title;
  }

  function locateTabInStructure(tab) {
    state.activeTabId = tab.tabId;
    setMainPanelMode("structure");
    syncAndRenderSelection({ renderTree: true });
    requestAnimationFrame(scrollSelectedTreeNodeIntoView);
  }

  async function locateTabInAssets(tab) {
    state.activeTabId = tab.tabId;
    setMainPanelMode("assets");
    if (tab.scope === "asset") {
      elements.libraryFilter.value = ownerFilterValueForAsset(tab.asset);
      elements.assetTypeFilter.value = tab.asset.asset_type;
    } else {
      const fileRef = tab.fileRef || tab.file_ref || tab.config_ref;
      elements.libraryFilter.value = ownerFilterValueForConfigFile(fileRef);
      elements.assetTypeFilter.value = fileRef?.kind || "";
    }
    elements.tagFilter.value = "";
    await loadBrowserItems({ preserveScroll: false, locate: true });
    syncSelectionToActiveTab();
    updateAssetSelection();
    requestAnimationFrame(scrollSelectedBrowserItemIntoView);
  }

  function renderSourcePanel(tab) {
    return renderSourceEditor(tab);
  }

  function renderSourceEditor(tab) {
    const editorShell = makeElement("div", {
      className: `source-editor-shell source-editor-mode-${editorMode(tab)}`,
    });
    const editor = makeElement("textarea", { className: "source-editor" });
    editor.readOnly = !tabSourceReady(tab);
    editor.setAttribute("aria-label", "Source");
    editor.value = tab.content;
    editor.spellcheck = false;
    const editorStatus = makeElement("div", { className: "source-editor-status" });
    updateEditorPositionStatus(editor, editorStatus);
    editorShell.appendChild(editor);
    const parseError = makeElement("div", { className: "error-line" });
    parseError.setAttribute("role", "alert");
    if (tab.sourceParseError) {
      parseError.textContent = tab.sourceParseError;
      editorShell.appendChild(parseError);
    }
    editor.addEventListener("input", () => {
      delete tab.sourceParseError;
      parseError.remove();
      nextSourceDraftSequence(tab);
      tab.content = editor.value;
      if (tab.creation) {
        tab.geometryRaw = true;
      } else if (structuredEditorAvailableForTab(tab)) {
        tab.sourceNeedsParsing = true;
        delete tab.tagDraft;
      }
      clearPendingStructuredDraft(tab);
      syncTabDirty(tab);
      updateEditorPositionStatus(editor, editorStatus);
      handleSourceEditorInput(tab);
      renderEditorTabsOnly();
      saveEditorWorkspace();
    });
    editor.addEventListener("selectionchange", () =>
      updateEditorPositionStatus(editor, editorStatus),
    );
    editor.addEventListener("keyup", () => updateEditorPositionStatus(editor, editorStatus));
    editor.addEventListener("click", () => updateEditorPositionStatus(editor, editorStatus));
    editor.addEventListener("select", () => updateEditorPositionStatus(editor, editorStatus));
    editorShell.appendChild(editorStatus);
    return editorShell;
  }

  function renderPreviewPane(tab) {
    const modes = editorMode(tab) === "bams-script" ? [] : previewModesForTab(tab);
    const panel = makeElement("aside", {
      className: `editor-subpanel editor-preview-pane preview-companion preview-companion-mode-${editorMode(tab)}`,
    });
    if (editorMode(tab) === "bams-script") {
      panel.appendChild(renderBamsCompanion(tab));
    } else {
      if (modes.length > 0) {
        panel.appendChild(renderPreviewModeTabs(tab, modes));
      }
      const toolbar = renderPreviewToolbar(tab);
      if (toolbar) {
        panel.classList.add("has-preview-toolbar");
        panel.appendChild(toolbar);
      }
      const content = makeElement("div", { className: "preview-pane-content" });
      attachPanelScroller(
        `preview:${tab.tabId}:${selectedPreviewMode(tab) || "default"}`,
        content,
      );
      content.appendChild(renderPreviewModeContent(tab, selectedPreviewMode(tab)));
      panel.appendChild(content);
    }
    if (panel.children.length === 0) {
      panel.hidden = true;
    }
    return panel;
  }

  // Refresh only the companion. Rebuilding the primary pane loses the typing cursor.
  function redrawPreviewContent(tab) {
    if (state.activeTabId !== tab.tabId) return;
    const pane = document.querySelector(".editor-preview-pane .preview-pane-content");
    if (!pane) return;
    pane.replaceChildren(renderPreviewModeContent(tab, selectedPreviewMode(tab)));
    initializeAssetPreviewsIn(pane);
  }

  function renderPreviewToolbar(tab) {
    if (!editorDraftPreviewSupportedForTab(tab)) {
      return null;
    }
    const toolbar = makeElement("div", { className: "preview-toolbar" });
    toolbar.dataset.previewToolbarTabId = tab.tabId;
    if (tabSourceReady(tab) && (tab.asset.asset_type === "renderer-preset" || ["ports", "pages"].includes(selectedPreviewMode(tab)))) {
      editorPreviewRenderSnapshot(tab);
    }
    const refresh = makeActionButton("reload compact", "Refresh", "refresh");
    refresh.type = "button";
    refresh.disabled = !tabSourceReady(tab);
    refresh.dataset.hint = "Preview the current draft once without saving or changing refresh mode.";
    refresh.addEventListener("click", () => {
      refreshEditorDraftPreview(tab);
    });
    const autoRefresh = makeElement("label", { className: "preview-auto-refresh" });
    const checkbox = makeElement("input");
    checkbox.type = "checkbox";
    autoRefresh.dataset.hint = "Refresh this preview after edits. Turn off to refresh by hand.";
    checkbox.checked = editorPreviewAutoRefreshEnabled(tab);
    checkbox.disabled = !tabSourceReady(tab);
    checkbox.addEventListener("change", () => {
      setEditorPreviewAutoRefresh(tab, checkbox.checked);
    });
    autoRefresh.appendChild(checkbox);
    autoRefresh.appendChild(makeElement("span", { text: "Auto-refresh" }));
    toolbar.appendChild(refresh);
    toolbar.appendChild(autoRefresh);
    if (tab.asset?.asset_type === "brick-geometry" && selectedPreviewMode(tab) === "brick") {
      const original = Boolean(tab.companionState.originalModel);
      const toggle = makeActionButton("compact", original ? "Original" : "Offset", "models");
      toggle.type = "button";
      toggle.setAttribute("aria-pressed", String(original));
      toggle.dataset.hint = original
        ? "Showing the original model. Click to apply the geometry offset."
        : "Showing the offset geometry. Click to see the original model.";
      toggle.onclick = () => {
        tab.companionState.originalModel = !original;
        renderEditor();
      };
      toolbar.append(toggle);
    }
    if (!["ports", "pages"].includes(selectedPreviewMode(tab))) {
      const request = async (rendererSelection, _all, signal) => {
        const snapshot = await currentEditorExportSnapshot(tab);
        signal.throwIfAborted();
        const element = toolbar.closest(".editor-preview-pane")?.querySelector(".editor-preview");
        if (!element) throw new Error("Reopen the asset preview to render this draft.");
        const result = await loadAssetPreview(tab.asset, previewDimensionsForElement(element), {
          ...previewOptionsForElement(element),
          draftContent: snapshot.content,
          rendererSelection,
          signal,
        });
        if (!result.preview_url) throw new Error(result.message || "Preview unavailable.");
        return { url: previewImageUrl(result.preview_url), filename: tab.asset.asset_id + ".png" };
      };
      if (tab.asset.asset_type === "renderer-preset") {
        const download = makeActionButton("compact", "Download PNG", "download");
        download.type = "button";
        download.disabled = !tabSourceReady(tab);
        download.onclick = () => runStill(request, { ...rendererSubject(tab), render_role: "preview" },
          tab.asset.asset_id, false, false);
        toolbar.append(download);
      } else {
        const still = stillActions(tab, request);
        still.setAvailable(tabSourceReady(tab));
        toolbar.append(still.button, still.menu);
      }
    }
    const status = makeElement("span", {
      className: "preview-toolbar-status",
      text: editorPreviewIsStale(tab) ? "Stale" : "",
    });
    status.setAttribute("role", "status");
    status.dataset.hint = "The draft has changed. Choose Refresh to update this preview.";
    toolbar.appendChild(status);
    if ((tab.asset?.asset_type === "brick-geometry" && selectedPreviewMode(tab) === "brick") ||
        tab.asset?.asset_type === "material") {
      toolbar.append(directionPreview(tab));
    }
    return toolbar;
  }

  function renderPreviewModeTabs(tab, modes) {
    const tabs = makeElement("div", { className: "preview-mode-tabs" });
    const selected = selectedPreviewMode(tab);
    for (const [mode, label] of modes) {
      const button = makeElement("button", {
        className: `preview-mode-tab${selected === mode ? " active" : ""}`,
        text: label,
      });
      button.type = "button";
      button.addEventListener("click", () => {
        tab.companionState ||= {};
        tab.companionState.previewMode = mode;
        if (editorPreviewIsStale(tab)) scheduleEditorPreviewAutoRefresh(tab);
        renderEditor();
        saveEditorWorkspace();
      });
      tabs.appendChild(button);
    }
    return tabs;
  }

  function renderPreviewModeContent(tab, mode) {
    if (mode === "composition") return compositionPreview(tab, applyStructuredAssetDraft, renderEditor);
    if (mode === "materializations") {
      return renderMaterializations(tab, {
        initializeAssetPreviewsIn, loadBrowserItems, openAsset,
        redrawPreviewContent, reloadProjectData, saveActiveTab,
      });
    }
    if (mode === "ports") {
      return renderBrickGeometryCompanion(tab);
    }
    if (mode === "material") {
      return renderMaterialEditorPreview(tab);
    }
    if (mode === "value") {
      return renderVariablePreviewPane(tab);
    }
    if (mode === "preview") {
      if (tab.asset.asset_type === "renderer-preset") {
        return rendererPreview(tab, renderEditorPreview(tab), () => refreshEditorDraftPreview(tab));
      }
      return renderEditorPreview(tab);
    }
    if (mode === "page") {
      return renderPageFormatPreviewPane(tab);
    }
    if (mode === "pages") {
      return renderDocumentPreviewPane(tab);
    }
    if (mode === "export") {
      if (tab.asset?.asset_type === "video") {
        return renderVideoExportPane(tab);
      }
      return renderDocumentExportPane(tab);
    }
    if (mode === "inventory") {
      return renderSetInventoryPreviewPane(tab);
    }
    return renderEditorPreview(tab);
  }

  function renderPageFormatPreviewPane(tab, options = {}) {
    const pane = makeElement("div", {
      className: `page-format-preview-pane${
        options.large ? " page-format-preview-pane-large" : ""
      }`,
    });
    pane.dataset.pageFormatPreviewTabId = tab.tabId;
    pane.dataset.pageFormatPreviewLarge = options.large ? "true" : "false";
    pane.dataset.pageFormatPreviewZoomButton =
      options.includeZoomButton === false ? "false" : "true";
    pane.appendChild(renderPageFormatPreviewControls(tab));
    pane.appendChild(renderPageFormatPreviewFrame(tab, options));
    return pane;
  }

  function renderPageFormatPreviewFrame(tab, options = {}) {
    const frame = makeElement("div", {
      className: `page-format-preview-frame${
        options.large ? " page-format-preview-frame-large" : ""
      }`,
    });
    frame.appendChild(renderPageFormatPreviewSvg(tab, options));
    if (options.includeZoomButton !== false) {
      const zoom = makeElement("button", {
        className: "preview-zoom-button page-format-preview-zoom-button",
      });
      zoom.type = "button";
      zoom.title = "Open large preview";
      zoom.setAttribute("aria-label", "Open large page preview");
      zoom.appendChild(createIcon("magnify", "preview-zoom-icon"));
      zoom.addEventListener("click", (event) => {
        event.preventDefault();
        event.stopPropagation();
        openPageFormatPreviewModal(tab);
      });
      frame.appendChild(zoom);
    }
    return frame;
  }

  return { redrawPreviewContent, openAssetCreateCopyModal, openDocumentPagePreviewModal, openManualStepPreviewModal, openReferenceItem, renderAssetCreateCopyModal, renderAssetReferenceMetadata, renderAssetSettingsCopyTarget, renderCopySettingsModal, renderDocumentPagePreviewModal, renderEditorTitle, renderManualStepPreviewModal, renderPageFormatPreviewModal, renderPageFormatPreviewPane, renderPreviewPane, renderReferenceItem, renderSourcePanel };
}
