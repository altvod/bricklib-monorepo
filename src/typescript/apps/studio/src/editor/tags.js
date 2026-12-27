import { readGeometrySource } from "../model-browser.js";
import { setCalculator } from "./set-calculator.js";
import { manualEditor } from "./manual-editor.js";
import { sendJson } from "../api.ts";
import { saveEditorWorkspace } from "../browser.js";
import { closeAssetReferencePickers } from "../controls.js";
import { readStructuredSource } from "../models.js";
import { sourceDraftSequence, waitForPendingStructuredSource } from "../drafts.js";
import { applyEditResult, hasMeaningfulDiagnostics, normalizedPrimaryView, primaryEditorViewsForTab, showDiagnosticsIfMeaningful, tabTitle } from "../editing.js";
import { addDetail, assetFromRef, assetIdDraft, assetSourceLocation, editorMode, loadAssetMetadata, makeElement, nextSourceDraftSequence, setMainPanelMode, sourcePathDraftName } from "../foundation.js";
import { createIcon } from "../icons.ts";
import { attachPanelScroller } from "../operations.js";
import { assetIconName, makeActionButton } from "../preview-controls.js";
import { assetOwnerLabel } from "../references.js";
import { showError } from "../shell.js";
import { elements, state } from "../state.js";
import { assetMetadataCapabilities, assetSupportsTags, assetTagDraft, dragAssetFromEvent, editorLeftScrollKey, renderTagChips, stagedActionButtonStyle, stagedActionIcon, stagedActionLabel, tagCloudFontSize, tagHashColor, validateAssetTagText } from "../tags.js";
import { applyAssetTagState, dirtyCategories, knownAssets, previewElementAsset, syncTabDirty } from "../values.js";

export function createTags({openAsset, reloadProjectData, applyStructuredAssetDraft, redrawPreviewContent, handleSourceEditorInput, initializeAssetPreview, loadBrowserItems, performCheckActiveTab, performReloadActiveTab, performRevertActiveTab, performSaveActiveTab, queueBamsStepPreviews, renderAssetCreateCopyModal, renderAssetReferenceMetadata, renderAssets, renderCopySettingsModal, renderDiagnostics, renderDocumentPagePreviewModal, renderEditor, renderEditorTabsOnly, renderManualStepPreviewModal, renderPageFormatPreviewModal, renderPreviewPane, renderSourcePanel, renderStructuredEditorPanel, renderTree}) {
  function renderTagCloudPanel(entries) {
    const panel = makeElement("section", { className: "tag-cloud-panel" });
    if (entries.length === 0) {
      panel.appendChild(makeElement("p", { className: "status-line", text: "No tags found." }));
      return panel;
    }

    const maxCount = Math.max(...entries.map((entry) => entry.count));
    const minCount = Math.min(...entries.map((entry) => entry.count));
    const list = makeElement("div", { className: "tag-cloud-canvas" });
    list.dataset.tagCloudCanvas = "true";
    list.dataset.layoutReady = "false";
    for (const entry of entries) {
      list.appendChild(renderTagCloudTag(entry, minCount, maxCount));
    }
    panel.appendChild(list);
    return panel;
  }

  function renderTagCloudTag(entry, minCount, maxCount) {
    const button = makeElement("button", { className: "tag-cloud-tag" });
    button.type = "button";
    button.dataset.tagCloudItem = "true";
    button.title = `${entry.tag}: ${entry.count} ${
      entry.count === 1 ? "usage" : "usages"
    }`;
    button.style.setProperty("--tag-cloud-size", tagCloudFontSize(entry.count, minCount, maxCount));
    button.style.setProperty("--tag-cloud-fg", tagHashColor(entry.tag));
    button.appendChild(makeElement("span", { className: "tag-cloud-name", text: entry.tag }));
    button.appendChild(
      makeElement("span", {
        className: "tag-cloud-count",
        text: String(entry.count),
      }),
    );
    button.addEventListener("click", () => applyTagCloudFilter(entry.tag).catch(showError));
    return button;
  }

  async function applyTagCloudFilter(tag) {
    const tags = elements.tagFilter.value.split(/[,\s]+/).filter(Boolean);
    if (!tags.includes(tag)) {
      tags.push(tag);
    }
    elements.tagFilter.value = tags.join(" ");
    setMainPanelMode("assets");
    await loadBrowserItems();
    elements.assetsPanel
      .querySelector(".main-section-content")
      ?.scrollTo({ top: 0, left: 0 });
  }

  function renderPrimaryEditorView(tab, viewName) {
    if (viewName === "editor") {
      if (tab.asset?.asset_type === "manual") return manualEditor(tab, {renderEditor, handleSourceEditorInput, openAsset, reloadProjectData, applyStructuredAssetDraft});
      return renderStructuredEditorPanel(tab);
    }
    if (viewName === "calculator") return setCalculator(tab, { openAsset, applyStructuredAssetDraft, initializeAssetPreviewsIn });
    if (viewName === "metadata") {
      return renderMetadataPanel(tab);
    }
    if (viewName === "diagnostics") {
      return renderDiagnostics(tab);
    }
    return renderSourcePanel(tab);
  }

  function renderEditorWorkspace(tab, primaryPanel, hasPreviewPane, companion = null) {
    const workspace = makeElement("div", {
      className: `editor-workspace editor-workspace-mode-${editorMode(tab)}${
        hasPreviewPane ? " has-preview-pane" : ""
      }`,
    });
    const left = makeElement("div", {
      className: "editor-subpanel editor-left-pane",
    });
    left.appendChild(renderPrimaryEditorTabs(tab));
    if (tab.creation && tab.busy) left.inert = true;
    const leftContent = makeElement("div", {
      className: "editor-subpanel-content editor-left-content",
    });
    leftContent.appendChild(primaryPanel);
    attachPanelScroller(editorLeftScrollKey(tab), leftContent);
    left.appendChild(leftContent);
    workspace.appendChild(left);
    if (hasPreviewPane) {
      if (companion?.resizable || ["composition", "renderer-preset"].includes(tab.asset?.asset_type)) {
        const defaultWidth = tab.asset?.asset_type === "composition" ? 55 : 48;
        workspace.classList.add("composition-workspace");
        const divider = makeElement("div", { className: "composition-divider" });
        const resize = (width) => {
          tab.companionState.compositionWidth = Math.max(38, Math.min(68, width));
          workspace.style.setProperty("--editor-width", tab.companionState.compositionWidth + "%");
        };
        resize(tab.companionState.compositionWidth ?? defaultWidth);
        divider.onpointerdown = (event) => divider.setPointerCapture(event.pointerId);
        divider.onpointermove = (event) => {
          if (divider.hasPointerCapture(event.pointerId)) {
            resize(100 * (event.clientX - workspace.getBoundingClientRect().left) / workspace.clientWidth);
          }
        };
        divider.ondblclick = () => resize(defaultWidth);
        workspace.append(divider);
      }
      workspace.appendChild(renderPreviewPane(tab, companion));
    }
    return workspace;
  }

  function initializeAssetPreviewsIn(root) {
    const lazy = root.querySelectorAll("[data-lazy-preview-asset-key]");
    if (lazy.length) {
      const observer = new IntersectionObserver((entries) => {
        if (!root.isConnected) return observer.disconnect();
        for (const { target, isIntersecting } of entries) {
          if (!target.isConnected) observer.unobserve(target);
          if (!isIntersecting || !target.isConnected) continue;
          observer.unobserve(target);
          target.dataset.previewAssetKey = target.dataset.lazyPreviewAssetKey;
          delete target.dataset.lazyPreviewAssetKey;
          const asset = previewElementAsset(target);
          if (asset) initializeAssetPreview(asset, target);
        }
      });
      lazy.forEach((element) => observer.observe(element));
    }
    root.querySelectorAll("[data-preview-asset-key]").forEach((element) => {
      const asset = previewElementAsset(element);
      if (asset) {
        initializeAssetPreview(asset, element);
      }
    });
  }

  function initializeBamsStepPreviewsIn(root) {
    const tabIds = new Set(
      [...root.querySelectorAll("[data-bams-step-preview-tab-id]")].map(
        (element) => element.dataset.bamsStepPreviewTabId,
      ),
    );
    for (const tabId of tabIds) {
      const tab = state.openTabs.find((candidate) => candidate.tabId === tabId);
      if (tab) {
        queueBamsStepPreviews(tab);
      }
    }
  }

  function renderPrimaryEditorTabs(tab) {
    const tabs = makeElement("div", { className: "primary-editor-tabs" });
    for (const [viewName, label] of primaryEditorViewsForTab(tab)) {
      const button = makeElement("button", {
        className: `primary-editor-tab${
          normalizedPrimaryView(tab) === viewName ? " active" : ""
        }${viewName === "diagnostics" && hasMeaningfulDiagnostics(tab) ? " attention" : ""}`,
        text: label,
      });
      button.type = "button";
      button.addEventListener("click", async () => {
        if (tab.idChange) await tab.idChange;
        if (tab.pendingStructuredSourcePromise) {
          try {
            await waitForPendingStructuredSource(tab);
          } catch {
            return; // The draft handler displays diagnostics.
          }
        }
        if ((tab.geometryRaw || tab.sourceNeedsParsing) && ["editor", "calculator", "metadata"].includes(viewName)) {
          try {
            if (tab.creation) await readGeometrySource(tab);
            else await readStructuredSource(tab);
          } catch (error) {
            tab.sourceParseError = error.message;
            tab.primaryView = "source";
            renderEditor();
            return;
          }
          delete tab.sourceParseError;
        }
        tab.primaryView = viewName;
        renderEditor();
        saveEditorWorkspace();
      });
      tabs.appendChild(button);
    }
    return tabs;
  }

  function renderMetadataPanel(tab) {
    const card = makeElement("section", { className: "asset-editor-card metadata-panel" });
    const details = makeElement("dl", { className: "info-table" });
    if (tab.scope === "config-file") {
      addDetail(details, "Scope", "Config file");
      addDetail(details, "Kind", tab.fileRef.kind);
      addDetail(details, "ID", tab.fileRef.id);
      addDetail(details, "Source file", tab.sourceFilename);
    } else {
      addDetail(
        details,
        tab.asset.owner_type === "project" ? "Project" : "Library",
        assetOwnerLabel(tab.asset),
      );
      addDetail(details, "Asset type", tab.asset.asset_type);
    }
    card.appendChild(details);
    if (tab.creation) {
      addDetail(details,"New geometry",tab.asset.asset_id);
      addDetail(details,"Source file", "brick-geometries/" + tab.asset.asset_id + ".yaml");
      card.appendChild(renderAssetTagsEditor(tab));
      return card;
    }
    if (tab.scope === "asset") {
      const capabilities = assetMetadataCapabilities(tab);
      if (capabilities.source_path_rename) {
        card.appendChild(renderAssetSourcePathActions(tab));
      }
      if (capabilities.asset_id_rename) {
        card.appendChild(renderAssetIdActions(tab));
      }
      if (capabilities.tags) {
        card.appendChild(renderAssetTagsEditor(tab));
      }
    }
    if (tab.scope === "asset") {
      const referenceMetadata = renderAssetReferenceMetadata(tab);
      if (referenceMetadata) {
        card.appendChild(referenceMetadata);
      }
    }
    return card;
  }

  function renderAssetSourcePathActions(tab) {
    const sourceLocation = assetSourceLocation(tab);
    const section = makeElement("div", { className: "asset-metadata-edit-section" });
    section.appendChild(
      makeElement("h3", {
        text:
          sourceLocation?.path_kind === "directory"
            ? "Source directory name"
            : "Source filename",
      }),
    );
    const form = makeElement("div", { className: "asset-metadata-edit-row" });
    const input = makeElement("input", { className: "asset-metadata-text-input" });
    input.type = "text";
    input.value = sourcePathDraftName(tab);
    input.spellcheck = false;
    input.addEventListener("input", () => {
      tab.sourcePathRenameName = input.value;
      syncTabDirty(tab);
      renderEditorTabsOnly();
      saveEditorWorkspace();
    });
    form.appendChild(input);
    section.appendChild(form);
    return section;
  }

  function renderAssetIdActions(tab) {
    const section = makeElement("div", { className: "asset-metadata-edit-section" });
    section.appendChild(makeElement("h3", { text: "Asset ID" }));
    const form = makeElement("div", { className: "asset-metadata-edit-row" });
    const input = makeElement("input", { className: "asset-metadata-text-input" });
    input.type = "text";
    input.value = assetIdDraft(tab);
    input.spellcheck = false;
    input.addEventListener("input", () => {
      tab.assetIdRenameName = input.value;
      syncTabDirty(tab);
      if (tab.companionState.previewMode === "materializations") redrawPreviewContent(tab);
      renderEditorTabsOnly();
      saveEditorWorkspace();
    });
    form.appendChild(input);
    section.appendChild(form);
    return section;
  }

  function renderAssetTagsEditor(tab) {
    const section = makeElement("div", { className: "asset-metadata-edit-section" });
    section.appendChild(makeElement("h3", { text: "Tags" }));
    const body = makeElement("div", { className: "asset-tags-editor" });
    const left = makeElement("div", { className: "asset-tags-editor-left" });
    const form = makeElement("div", { className: "asset-metadata-edit-row" });
    const input = makeElement("input", { className: "asset-metadata-text-input" });
    input.type = "text";
    input.placeholder = "new_tag";
    input.spellcheck = false;
    const addButton = makeActionButton("check", "Add", "plus");
    addButton.type = "button";
    const status = makeElement("div", { className: "asset-tag-validation" });
    const addTag = async () => {
      const tag = input.value.trim();
      const message = validateAssetTagText(tag, assetTagDraft(tab));
      if (message) {
        status.textContent = message;
        return;
      }
      await setAssetTagDraft(tab, [...assetTagDraft(tab), tag]);
      input.value = "";
      status.textContent = "";
    };
    addButton.addEventListener("click", () => addTag().catch(showError));
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        addTag().catch(showError);
      }
    });
    form.appendChild(input);
    form.appendChild(addButton);
    left.appendChild(form);
    left.appendChild(status);
    left.appendChild(
      renderTagChips(assetTagDraft(tab), (tag) => {
        setAssetTagDraft(
          tab,
          assetTagDraft(tab).filter((item) => item !== tag),
        ).catch(showError);
      }),
    );

    const right = renderTagCopyTarget(tab);
    body.appendChild(left);
    body.appendChild(right);
    section.appendChild(body);
    return section;
  }

  function renderTagCopyTarget(tab) {
    const target = makeElement("div", {
      className: "asset-tag-copy-target",
      text: "Drop or select asset to copy tags",
    });
    target.tabIndex = 0;
    target.addEventListener("dragover", (event) => {
      const asset = dragAssetFromEvent(event);
      if (!asset || !assetSupportsTags(asset)) {
        return;
      }
      event.preventDefault();
      target.classList.add("drag-over");
    });
    target.addEventListener("dragleave", () => target.classList.remove("drag-over"));
    target.addEventListener("drop", async (event) => {
      target.classList.remove("drag-over");
      const asset = dragAssetFromEvent(event);
      if (!asset || !assetSupportsTags(asset)) {
        return;
      }
      event.preventDefault();
      await openCopyTagsModal(tab, asset);
    });
    target.addEventListener("click", (event) => {
      event.stopPropagation();
      showTagCopySelector(tab, target);
    });
    return target;
  }

  async function setAssetTagDraft(tab, tags) {
    const tabId = tab.tabId;
    await waitForPendingStructuredSource(tab);
    const targetBeforeRequest =
      state.openTabs.find((candidate) => candidate.tabId === tabId) || tab;
    const sourceSequence = nextSourceDraftSequence(targetBeforeRequest);
    if (tab.creation) {
      const pending = sendJson("/api/assets/geometry-draft", {
        library_id:tab.asset.library_id, content:tab.content, tags,
      });
      tab.tagChange = pending;
      let parsed;
      try {
        parsed = await pending;
      } finally {
        if (tab.tagChange === pending) tab.tagChange = null;
      }
      if (sourceDraftSequence(tab) !== sourceSequence) return tab;
      tab.content=parsed.content;
      tab.details={data:parsed.data};
      tab.tagDraft=tags;
      handleSourceEditorInput(tab);
      renderEditor();
      saveEditorWorkspace();
      return tab;
    }
    const result = await sendJson("/api/assets/check-tags-update", {
      asset_ref: targetBeforeRequest.asset.asset_ref,
      updated_content: targetBeforeRequest.content,
      tags,
    });
    const targetTab =
      state.openTabs.find((candidate) => candidate.tabId === tabId) ||
      targetBeforeRequest;
    if (sourceDraftSequence(targetTab) !== sourceSequence) {
      return targetTab;
    }
    applyEditResult(
      targetTab,
      result,
      result.can_save ? "Tags updated." : "Tags blocked.",
      "check",
    );
    applyAssetTagState(targetTab, tags, { draft: true });
    handleSourceEditorInput(targetTab);
    if (!result.can_save) {
      showDiagnosticsIfMeaningful(targetTab);
    }
    renderTree();
    renderAssets();
    renderEditor();
    renderEditorTabsOnly();
    saveEditorWorkspace();
    return targetTab;
  }

  function showTagCopySelector(tab, target) {
    closeAssetReferencePickers();
    const picker = makeElement("div", {
      className: "asset-reference-picker asset-tag-copy-picker",
    });
    picker.tabIndex = -1;
    picker.addEventListener("click", (event) => event.stopPropagation());
    const assets = knownAssets()
      .filter(assetSupportsTags)
      .sort((left, right) => {
        const typeCompare = left.asset_type.localeCompare(right.asset_type);
        if (typeCompare !== 0) {
          return typeCompare;
        }
        return left.asset_id.localeCompare(right.asset_id);
      });
    if (assets.length === 0) {
      picker.appendChild(
        makeElement("p", {
          className: "asset-reference-picker-empty",
          text: "No tag-capable assets found.",
        }),
      );
    } else {
      for (const asset of assets) {
        const button = makeElement("button", {
          className: "asset-reference-picker-option",
        });
        button.type = "button";
        button.appendChild(
          createIcon(assetIconName(asset.asset_type), "asset-reference-picker-icon"),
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
        button.addEventListener("click", async () => {
          picker.remove();
          await openCopyTagsModal(tab, asset);
        });
        picker.appendChild(button);
      }
    }
    target.appendChild(picker);
    picker.focus();
  }

  async function openCopyTagsModal(targetTab, sourceAsset) {
    const source = assetFromRef(sourceAsset.asset_ref || sourceAsset, sourceAsset);
    let sourceTags = source.tags || [];
    try {
      const metadata = await loadAssetMetadata(source);
      sourceTags = metadata.tags || sourceTags;
    } catch (_error) {
      // The picker already has cached tags; keep the modal usable if metadata reload fails.
    }
    state.activeModal = {
      type: "copy-tags",
      targetTabId: targetTab.tabId,
      sourceAsset: source,
      selectedTags: [...sourceTags],
    };
    renderActiveModal();
  }

  function openStagedActionModal(tab, action) {
    state.activeModal = {
      type: "staged-action",
      tabId: tab.tabId,
      action,
      categories: dirtyCategories(tab),
    };
    renderActiveModal();
  }

  function renderActiveModal() {
    document.querySelectorAll(".modal-overlay").forEach((element) => element.remove());
    if (!state.activeModal) {
      return;
    }
    let modal = null;
    if (state.activeModal.type === "staged-action") {
      modal = renderStagedActionModal(state.activeModal);
    } else if (state.activeModal.type === "copy-tags") {
      modal = renderCopyTagsModal(state.activeModal);
    } else if (state.activeModal.type === "copy-settings") {
      modal = renderCopySettingsModal(state.activeModal);
    } else if (state.activeModal.type === "asset-create-copy") {
      modal = renderAssetCreateCopyModal(state.activeModal);
    } else if (state.activeModal.type === "page-preview-zoom") {
      modal = renderPageFormatPreviewModal(state.activeModal);
    } else if (state.activeModal.type === "document-page-preview-zoom") {
      modal = renderDocumentPagePreviewModal(state.activeModal);
    } else if (state.activeModal.type === "manual-step-preview-zoom") {
      modal = renderManualStepPreviewModal(state.activeModal);
    }
    if (modal) {
      document.body.appendChild(modal);
    }
  }

  function setupModalOverlayDismiss(overlay, dialog) {
    let startedOnOverlay = false;
    overlay.addEventListener("pointerdown", (event) => {
      startedOnOverlay = event.target === overlay;
    });
    overlay.addEventListener("click", (event) => {
      if (!startedOnOverlay || event.target !== overlay) {
        startedOnOverlay = false;
        return;
      }
      startedOnOverlay = false;
      state.activeModal = null;
      renderActiveModal();
    });
    dialog.addEventListener("click", (event) => event.stopPropagation());
  }

  function renderStagedActionModal(modalState) {
    const tab = state.openTabs.find((candidate) => candidate.tabId === modalState.tabId);
    if (!tab) {
      state.activeModal = null;
      return null;
    }
    const overlay = makeElement("div", { className: "modal-overlay" });
    const dialog = makeElement("section", {
      className: "modal-dialog staged-action-modal",
    });
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    setupModalOverlayDismiss(overlay, dialog);

    const header = makeElement("header", { className: "modal-header" });
    header.appendChild(
      makeElement("h2", { text: `${stagedActionLabel(modalState.action)} changes?` }),
    );
    header.appendChild(
      makeElement("p", { text: `${tabTitle(tab)} has staged changes in:` }),
    );
    dialog.appendChild(header);

    const body = makeElement("div", { className: "modal-body" });
    const list = makeElement("ul", { className: "staged-change-list" });
    for (const category of modalState.categories) {
      list.appendChild(makeElement("li", { text: category.label }));
    }
    body.appendChild(list);
    dialog.appendChild(body);

    const footer = makeElement("footer", { className: "modal-actions" });
    const cancel = makeActionButton("secondary", "Cancel", "close-tab");
    cancel.type = "button";
    cancel.addEventListener("click", () => {
      state.activeModal = null;
      renderActiveModal();
    });
    const actionButton = makeActionButton(
      stagedActionButtonStyle(modalState.action),
      stagedActionLabel(modalState.action),
      stagedActionIcon(modalState.action),
    );
    actionButton.type = "button";
    actionButton.addEventListener("click", () => {
      state.activeModal = null;
      renderActiveModal();
      runConfirmedStagedAction(tab, modalState.action).catch(showError);
    });
    footer.appendChild(cancel);
    footer.appendChild(actionButton);
    dialog.appendChild(footer);
    overlay.appendChild(dialog);
    return overlay;
  }

  async function runConfirmedStagedAction(tab, action) {
    if (action === "reload") {
      await performReloadActiveTab(tab);
    } else if (action === "revert") {
      await performRevertActiveTab(tab);
    } else if (action === "check") {
      await performCheckActiveTab(tab);
    } else if (action === "save") {
      await performSaveActiveTab(tab);
    }
  }

  function renderCopyTagsModal(modalState) {
    const targetTab = state.openTabs.find((tab) => tab.tabId === modalState.targetTabId);
    if (!targetTab) {
      state.activeModal = null;
      return null;
    }
    const overlay = makeElement("div", { className: "modal-overlay" });
    const dialog = makeElement("section", {
      className: "modal-dialog tag-copy-modal",
    });
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    setupModalOverlayDismiss(overlay, dialog);

    const header = makeElement("header", { className: "modal-header" });
    header.appendChild(makeElement("h2", { text: "Copy Tags" }));
    header.appendChild(
      makeElement("p", {
        text: `${modalState.sourceAsset.asset_id} -> ${targetTab.asset.asset_id}`,
      }),
    );
    dialog.appendChild(header);

    const body = makeElement("div", { className: "modal-body" });
    body.appendChild(
      renderTagChips(modalState.selectedTags, (tag) => {
        modalState.selectedTags = modalState.selectedTags.filter((item) => item !== tag);
        renderActiveModal();
      }),
    );
    if (modalState.selectedTags.length === 0) {
      body.appendChild(
        makeElement("p", {
          className: "status-line",
          text: "No tags selected.",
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
    const copy = makeActionButton("save", "Copy", "plus");
    copy.type = "button";
    copy.disabled = modalState.selectedTags.length === 0;
    copy.addEventListener("click", () => {
      const existing = assetTagDraft(targetTab);
      const copiedTags = [
        ...existing,
        ...modalState.selectedTags.filter((tag) => !existing.includes(tag)),
      ];
      setAssetTagDraft(targetTab, copiedTags)
        .then((updatedTab) => {
          applyAssetTagState(updatedTab, copiedTags, { draft: true });
          state.activeModal = null;
          renderEditor();
          renderEditorTabsOnly();
          saveEditorWorkspace();
        })
        .catch(showError);
    });
    footer.appendChild(cancel);
    footer.appendChild(copy);
    dialog.appendChild(footer);
    overlay.appendChild(dialog);
    return overlay;
  }

  return { initializeAssetPreviewsIn, initializeBamsStepPreviewsIn, openStagedActionModal, renderActiveModal, renderEditorWorkspace, renderPrimaryEditorView, renderTagCloudPanel, setupModalOverlayDismiss };
}
