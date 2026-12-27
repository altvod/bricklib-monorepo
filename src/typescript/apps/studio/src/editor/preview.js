import { createViewControls } from "../view-controls.js";
import { previewStateKey, saveEditorWorkspace, updateAssetSelection } from "../browser.js";
import { tabSourceReady } from "../editing.js";
import { portPreviewState, selectedPreviewMode, applyAssetSourceMetadata, assetFromRef, assetKey, clearEditorPreviewAutoRefresh, defaultPrimaryViewForAsset, loadAssetContent, loadProjectFileContent, makeElement, previewViewModesForTab, titleCase } from "../foundation.js";
import { createIcon } from "../icons.ts";
import { previewDimensionsForElement, restoreStudioDraft } from "../models.js";
import { rendererPolicy, editorPreviewIsStale, updatePreviewToolbarStatus, currentEditorPreviewSnapshot, editorDraftPreviewSupportedForTab, editorPreviewAutoRefreshEnabled, generatedPreviewShapeForTab, generatedPreviewSupportedForTab, makeTagCloudTab, previewOptionsForElement, previewViewControlsEnabled, previewViewSupportedForTab, resetPreviewStatesForAsset } from "../preview.js";
import { editorPreviewRefreshDelayMs, generatedPreviewAssetTypes, generatedPreviewShapes, state, tagCloudTabId } from "../state.js";
import { loadAssetAnnotations, previewElementAsset, previewViewStateForTab, resetBamsStepInspection, syncSelectionToActiveTab } from "../values.js";

export function createPreview({redrawPreviewContent, enqueueAssetPreview, renderAssetPreview, renderEditor, renderTree}) {
  function refreshAssetPreviewDisplays(key) {
    document
      .querySelectorAll(`[data-preview-state-key="${CSS.escape(key)}"]`)
      .forEach((element) => {
        const asset = previewElementAsset(element);
        if (asset) {
          renderAssetPreview(asset, element);
        }
      });
  }

  function observePreviewElement(element) {
    if (!("ResizeObserver" in window)) {
      return;
    }
    if (!state.previewResizeObserver) {
      state.previewResizeObserver = new ResizeObserver(handlePreviewResize);
    }
    state.previewResizeObserver.observe(element);
  }

  function handlePreviewResize(entries) {
    for (const entry of entries) {
      const element = entry.target;
      const asset = previewElementAsset(element);
      if (!asset || asset.asset_type === "variable") {
        continue;
      }
      const dimensions = previewDimensionsForElement(element);
      const nextKey = previewStateKey(
        asset,
        dimensions,
        previewOptionsForElement(element),
      );
      if (element.dataset.previewStateKey !== nextKey) {
        state.previewResizeElements.add(element);
      }
    }
    if (state.previewResizeElements.size === 0) {
      return;
    }
    clearTimeout(state.previewResizeTimer);
    state.previewResizeTimer = setTimeout(refreshResizedPreviews, 120);
  }

  function refreshResizedPreviews() {
    const elements = [...state.previewResizeElements];
    state.previewResizeElements.clear();
    for (const element of elements) {
      if (!element.isConnected) {
        continue;
      }
      const asset = previewElementAsset(element);
      if (!asset) {
        continue;
      }
      const options = previewOptionsForElement(element);
      renderAssetPreview(asset, element, options);
      enqueueAssetPreview(asset, element, options);
    }
  }

  function cycleGeneratedPreviewShape(tab) {
    const current = generatedPreviewShapeForTab(tab);
    const currentIndex = generatedPreviewShapes.indexOf(current);
    const next =
      generatedPreviewShapes[(currentIndex + 1) % generatedPreviewShapes.length];
    tab.companionState.generatedObjectShape = next;
    if (tab.asset.asset_type === "renderer-preset") {
      refreshEditorDraftPreview(tab);
      return;
    }
    resetPreviewStatesForAsset(tab.asset);
    renderEditor();
    saveEditorWorkspace();
  }

  function setEditorPreviewAutoRefresh(tab, enabled) {
    tab.companionState ||= {};
    if (tab.asset?.asset_type === "renderer-preset") {
      const { engine, automatic } = rendererPolicy(tab);
      tab.companionState.refreshChoices ||= {};
      tab.companionState.refreshChoices[engine?.id + "/" + automatic] = enabled;
    } else {
      tab.companionState.editorPreviewAutoRefresh = Boolean(enabled);
    }
    if (enabled) {
      refreshEditorDraftPreview(tab);
    } else {
      clearEditorPreviewAutoRefresh(tab);
    }
  }

  async function refreshEditorDraftPreview(tab, automatic = false) {
    // A visual change may still be serializing when the user presses Refresh.
    while (tab.pendingStructuredSourcePromise) {
      const pending = tab.pendingStructuredSourcePromise;
      try {
        await pending;
      } catch {
        if (!tab.pendingStructuredSourcePromise || tab.pendingStructuredSourcePromise === pending) return;
      }
    }
    if (!state.openTabs.includes(tab)) return;
    if (automatic && !editorPreviewAutoRefreshEnabled(tab)) return;
    if (!tabSourceReady(tab) || !editorDraftPreviewSupportedForTab(tab)) {
      return;
    }
    clearEditorPreviewAutoRefresh(tab);
    tab.companionState ||= {};
    if (selectedPreviewMode(tab) === "ports") {
      const port = portPreviewState(tab);
      if (port.optionsStatus === "error") port.optionsContentHash = null;
    }
    // A one-shot retry of identical input must not reuse a failed response.
    if (!automatic && state.activeTabId === tab.tabId) {
      const pane = document.querySelector(".editor-preview-pane");
      const key = pane?.querySelector("[data-preview-state-key]")?.dataset.previewStateKey;
      const pages = pane?.querySelector("[data-document-preview-state-key]")?.dataset.documentPreviewStateKey;
      if (key && state.previewStates[key]?.status === "error") delete state.previewStates[key];
      if (pages && state.documentPreviewStates[pages]?.status === "error") delete state.documentPreviewStates[pages];
    }
    tab.companionState.editorPreviewDraft = currentEditorPreviewSnapshot(tab);
    tab.companionState.navigating = false;
    tab.companionState.explicitPreview = !automatic;
    updatePreviewToolbarStatus(tab);
    redrawPreviewContent(tab);
    saveEditorWorkspace();
  }

  function scheduleEditorPreviewAutoRefresh(tab) {
    if (!editorPreviewAutoRefreshEnabled(tab) || !editorDraftPreviewSupportedForTab(tab)) {
      return;
    }
    tab.companionState ||= {};
    clearEditorPreviewAutoRefresh(tab);
    tab.companionState.editorPreviewAutoRefreshTimer = setTimeout(() => {
      refreshEditorDraftPreview(tab, true);
    }, editorPreviewRefreshDelayMs);
  }

  function appendPreviewOverlayControls(asset, container, options) {
    appendPreviewViewControls(asset, container, options);
    appendGeneratedObjectShapeControl(asset, container, options);
  }

  function appendPreviewViewControls(asset, container, options) {
    const tab = options.tab;
    if (!tab || !previewViewSupportedForTab(tab) || !previewViewControlsEnabled()) {
      return;
    }
    container.append(createViewControls({
      view: previewViewStateForTab(tab),
      modes: previewViewModesForTab(tab),
      onChange(view) {
        tab.companionState.explicitPreview = false;
        tab.companionState.previewView = view;
        if (asset.asset_type === "renderer-preset") {
          const ui = tab.companionState;
          ui.navigating = !rendererPolicy(tab, ui.editorPreviewDraft?.content).automatic;
          if (ui.navigating || editorPreviewIsStale(tab)) scheduleEditorPreviewAutoRefresh(tab);
        }
        renderEditor();
        saveEditorWorkspace();
      },
    }));
  }

  function appendGeneratedObjectShapeControl(asset, container, options) {
    const tab = options.tab;
    if (
      !tab ||
      container.classList.contains("asset-card-preview") ||
      !generatedPreviewSupportedForTab(tab) ||
      !generatedPreviewAssetTypes.has(asset.asset_type)
    ) {
      return;
    }
    container.appendChild(renderGeneratedObjectShapeControl(tab));
  }

  function renderGeneratedObjectShapeControl(tab) {
    const shape = generatedPreviewShapeForTab(tab);
    const button = makeElement("button", {
      className: "preview-shape-button",
    });
    button.type = "button";
    const next = generatedPreviewShapes[(generatedPreviewShapes.indexOf(shape) + 1) % generatedPreviewShapes.length];
    button.dataset.hint = `Preview shape: ${titleCase(shape)}. Switch to ${next}.`;
    button.setAttribute("aria-label", button.dataset.hint);
    button.appendChild(
      createIcon(`preview-shape-${shape}`, "preview-shape-icon"),
    );
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      cycleGeneratedPreviewShape(tab);
    });
    return button;
  }

  async function openAsset(asset) {
    asset = assetFromRef(asset.asset_ref || asset, asset);
    const tabId = assetKey(asset);
    let tab = state.openTabs.find((candidate) => candidate.tabId === tabId);
    if (!tab) {
      tab = {
        tabId,
        scope: "asset",
        asset,
        content: "",
        originalContent: "",
        diagnostics: [],
        status: "Loading source...",
        busy: false,
        lastResult: null,
        primaryView: defaultPrimaryViewForAsset(asset),
        dirty: false,
        sourceFile: null,
        sourceFilename: asset.source_filename,
        sourceLocation: asset.source_location || null,
        structuralParent: asset.structural_parent || null,
        capabilities: asset.capabilities || null,
        metadata: null,
        metadataStatus: "Loading metadata...",
        details: null,
        detailsStatus: "Loading details...",
        companionState: {},
      };
      state.openTabs.push(tab);
      state.activeTabId = tabId;
      renderEditor();
      const source = await loadAssetContent(asset);
      tab.content = source.content;
      tab.originalContent = source.content;
      tab.sourceFile = source.source_file;
      tab.sourceFilename = source.source_filename;
      applyAssetSourceMetadata(tab, source);
      resetBamsStepInspection(tab);
      await loadAssetAnnotations(tab);
      tab.status = "Source loaded.";
      tab.diagnostics = [];
    }
    state.activeTabId = tabId;
    syncAndRenderSelection();
    renderEditor();
    saveEditorWorkspace();
  }

  function openTagCloud() {
    let tab = state.openTabs.find((candidate) => candidate.tabId === tagCloudTabId);
    if (!tab) {
      tab = makeTagCloudTab();
      state.openTabs.push(tab);
    }
    state.activeTabId = tab.tabId;
    syncAndRenderSelection();
    renderEditor();
    saveEditorWorkspace();
  }

  function syncAndRenderSelection(options = {}) {
    const previousTreeNodeKey = state.selectedTreeNodeKey;
    const expansionChanged = syncSelectionToActiveTab();
    const selectionChanged = previousTreeNodeKey !== state.selectedTreeNodeKey;
    const shouldRenderTree =
      options.renderTree !== false || expansionChanged || selectionChanged;
    if (shouldRenderTree) {
      renderTree();
    }
    if (expansionChanged) {
      syncSelectionToActiveTab();
      renderTree();
    }
    updateAssetSelection();
  }

  async function openProjectFile(fileRef, title) {
    const tabId = `config-file:${fileRef.kind}:${fileRef.id}`;
    let tab = state.openTabs.find((candidate) => candidate.tabId === tabId);
    if (!tab) {
      tab = {
        tabId,
        scope: "config-file",
        title,
        fileRef,
        content: "",
        originalContent: "",
        diagnostics: [],
        status: "Loading source...",
        busy: false,
        lastResult: null,
        primaryView: ["studio-config", "cli-config"].includes(fileRef.kind) ? "editor" : "source",
        dirty: false,
        sourceFile: null,
        sourceFilename: title,
        metadata: null,
        metadataStatus: null,
        details: null,
        detailsStatus: null,
        companionState: {},
      };
      state.openTabs.push(tab);
      state.activeTabId = tabId;
      renderEditor();
      const source = await loadProjectFileContent(fileRef);
      tab.content = source.content;
      tab.originalContent = source.content;
      tab.sourceFile = source.source_file;
      tab.sourceFilename = source.source_filename;
      tab.status = "Source loaded.";
      tab.diagnostics = [];
      await restoreStudioDraft(tab);
    }
    state.activeTabId = tabId;
    syncAndRenderSelection();
    renderEditor();
    saveEditorWorkspace();
  }

  return { appendPreviewOverlayControls, observePreviewElement, openAsset, openProjectFile, openTagCloud, refreshAssetPreviewDisplays, refreshEditorDraftPreview, scheduleEditorPreviewAutoRefresh, setEditorPreviewAutoRefresh, syncAndRenderSelection };
}
