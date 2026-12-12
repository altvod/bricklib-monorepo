import { previewStateKey, saveEditorWorkspace, updateAssetSelection } from "../browser.js";
import { tabSourceReady } from "../editing.js";
import { applyAssetSourceMetadata, assetFromRef, assetKey, clearEditorPreviewAutoRefresh, defaultPrimaryViewForAsset, loadAssetContent, loadProjectFileContent, makeElement, normalizePreviewViewState, previewViewModesForTab, titleCase } from "../foundation.js";
import { createIcon } from "../icons.ts";
import { previewDimensionsForElement } from "../models.js";
import { currentEditorPreviewSnapshot, editorDraftPreviewSupportedForTab, editorPreviewAutoRefreshEnabled, generatedPreviewShapeForTab, generatedPreviewSupportedForTab, makePreviewViewButton, makeTagCloudTab, previewOptionsForElement, previewViewControlsEnabled, previewViewSupportedForTab, resetPreviewStatesForAsset } from "../preview.js";
import { editorPreviewRefreshDelayMs, generatedPreviewAssetTypes, generatedPreviewShapes, previewViewStepDegrees, state, tagCloudTabId } from "../state.js";
import { loadAssetAnnotations, previewElementAsset, previewViewStateForTab, resetBamsStepInspection, syncSelectionToActiveTab } from "../values.js";

export function createPreview({enqueueAssetPreview, renderAssetPreview, renderEditor, renderTree}) {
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
    resetPreviewStatesForAsset(tab.asset);
    renderEditor();
    saveEditorWorkspace();
  }

  function setEditorPreviewAutoRefresh(tab, enabled) {
    tab.companionState ||= {};
    tab.companionState.editorPreviewAutoRefresh = Boolean(enabled);
    if (enabled) {
      refreshEditorDraftPreview(tab);
    } else {
      clearEditorPreviewAutoRefresh(tab);
      renderEditor();
      saveEditorWorkspace();
    }
  }

  function refreshEditorDraftPreview(tab) {
    if (!tabSourceReady(tab) || !editorDraftPreviewSupportedForTab(tab)) {
      return;
    }
    clearEditorPreviewAutoRefresh(tab);
    tab.companionState ||= {};
    tab.companionState.editorPreviewDraft = currentEditorPreviewSnapshot(tab);
    renderEditor();
    saveEditorWorkspace();
  }

  function scheduleEditorPreviewAutoRefresh(tab) {
    if (!editorPreviewAutoRefreshEnabled(tab) || !editorDraftPreviewSupportedForTab(tab)) {
      return;
    }
    tab.companionState ||= {};
    clearEditorPreviewAutoRefresh(tab);
    tab.companionState.editorPreviewAutoRefreshTimer = setTimeout(() => {
      refreshEditorDraftPreview(tab);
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
    container.appendChild(renderPreviewViewControls(tab));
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
    button.title = `Preview shape: ${titleCase(shape)}`;
    button.appendChild(
      createIcon(`preview-shape-${shape}`, "preview-shape-icon"),
    );
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      cycleGeneratedPreviewShape(tab);
    });
    return button;
  }

  function renderPreviewViewControls(tab) {
    const viewState = previewViewStateForTab(tab);
    const modes = previewViewModesForTab(tab);
    const controls = makeElement("div", { className: "preview-view-controls" });
    const pad = makeElement("div", { className: "preview-view-pad" });
    pad.appendChild(makePreviewViewButton("up", "Tilt up", "view-up", () =>
      updatePreviewView(tab, { pitch: viewState.pitch + previewViewStepDegrees }),
    ));
    pad.appendChild(makePreviewViewButton("left", "Rotate left", "view-left", () =>
      updatePreviewView(tab, { yaw: viewState.yaw - previewViewStepDegrees }),
    ));
    pad.appendChild(makePreviewViewButton("reset", "Reset view", "refresh", () =>
      updatePreviewView(tab, { yaw: 0, pitch: 0 }),
    ));
    pad.appendChild(makePreviewViewButton("right", "Rotate right", "view-right", () =>
      updatePreviewView(tab, { yaw: viewState.yaw + previewViewStepDegrees }),
    ));
    pad.appendChild(makePreviewViewButton("down", "Tilt down", "view-down", () =>
      updatePreviewView(tab, { pitch: viewState.pitch - previewViewStepDegrees }),
    ));
    controls.appendChild(pad);
    if (modes.length > 1) {
      controls.appendChild(makePreviewViewModeButton(tab));
    }
    return controls;
  }

  function makePreviewViewModeButton(tab) {
    const viewState = previewViewStateForTab(tab);
    const nextMode = viewState.mode === "camera" ? "object" : "camera";
    const iconName = viewState.mode === "camera" ? "camera-preset" : "brick-geometry";
    const label =
      viewState.mode === "camera"
        ? "Switch to object rotation"
        : "Switch to camera rotation";
    const button = makeElement("button", { className: "preview-view-mode-button" });
    button.type = "button";
    button.title = label;
    button.setAttribute("aria-label", label);
    button.appendChild(createIcon(iconName, "preview-view-mode-icon"));
    button.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      updatePreviewView(tab, { mode: nextMode });
    });
    return button;
  }

  function updatePreviewView(tab, patch) {
    tab.companionState ||= {};
    tab.companionState.previewView = normalizePreviewViewState({
      ...previewViewStateForTab(tab),
      ...patch,
    });
    renderEditor();
    saveEditorWorkspace();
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
        primaryView: "source",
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
    }
    state.activeTabId = tabId;
    syncAndRenderSelection();
    renderEditor();
    saveEditorWorkspace();
  }

  return { appendPreviewOverlayControls, observePreviewElement, openAsset, openProjectFile, openTagCloud, refreshAssetPreviewDisplays, refreshEditorDraftPreview, scheduleEditorPreviewAutoRefresh, setEditorPreviewAutoRefresh, syncAndRenderSelection };
}
