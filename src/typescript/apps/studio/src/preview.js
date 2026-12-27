import { assetKey, makeElement, previewViewModesForTab, resetBamsStepPreviewQueue, selectedPreviewMode, stableStringHash } from "./foundation.js";
import { portPreviewVariant, reloadTabSource, restoreStudioDraft } from "./models.js";
import { elements, generatedPreviewAssetTypes, generatedPreviewShapes, state, tagCloudTabId } from "./state.js";
import { generatedObjectSize } from "./structure.js";
import { parseSimpleYamlDocument, makeSourceTab, previewViewStateForTab, renderedEditorPreviewSupportedForTab, syncTabDirty } from "./values.js";

function resetPreviewQueue() {
  state.previewGeneration += 1;
  state.previewStates = {};
  state.previewQueue = [];
  state.previewActiveCount = 0;
  state.previewQueuedKeys = new Set();
  state.previewAssetGenerations = {};
}

function previewAssetGeneration(asset) {
  return state.previewAssetGenerations[assetKey(asset)] || 0;
}

function bumpPreviewAssetGeneration(asset) {
  const key = assetKey(asset);
  state.previewAssetGenerations[key] = previewAssetGeneration(asset) + 1;
}

function resetPreviewStatesForAsset(asset) {
  bumpPreviewAssetGeneration(asset);
  const keyPrefix = `${assetKey(asset)}:`;
  for (const key of Object.keys(state.previewStates)) {
    if (key.startsWith(keyPrefix)) {
      delete state.previewStates[key];
      state.previewQueuedKeys.delete(key);
    }
  }
  state.previewQueue = state.previewQueue.filter(
    (job) => !job.key.startsWith(keyPrefix),
  );
}

function resetPortPreviewStatesForAsset(asset) {
  bumpPreviewAssetGeneration(asset);
  const keyPrefix = `${assetKey(asset)}:`;
  for (const key of Object.keys(state.previewStates)) {
    if (key.startsWith(keyPrefix) && key.includes("port=")) {
      delete state.previewStates[key];
      state.previewQueuedKeys.delete(key);
    }
  }
  state.previewQueue = state.previewQueue.filter(
    (job) => !(job.key.startsWith(keyPrefix) && job.key.includes("port=")),
  );
}

function resetDocumentPreviewStates() {
  state.documentPreviewGeneration += 1;
  state.documentPreviewStates = {};
}

function resetAllPreviewStates() {
  resetPreviewQueue();
  resetBamsStepPreviewQueue();
  resetDocumentPreviewStates();
}

function previewOptionsForElement(element) {
  const tab = previewElementTab(element);
  if (!tab) {
    return {};
  }
  const options = {};
  if (element.dataset.portPreview === "true") {
    const previewSnapshot = editorPreviewRenderSnapshot(tab);
    options.tab = tab;
    options.portPreview = true;
    options.draftContent = previewSnapshot.content;
    options.portPreviewVariant =
      previewSnapshot.portPreviewVariant || portPreviewVariant(tab);
    if (previewViewControlsEnabled() && previewViewSupportedForTab(tab)) {
      options.viewState = previewViewStateForTab(tab);
    }
    return options;
  }
  if (tab.asset?.asset_type === "brick-geometry" && tab.companionState.originalModel) {
    options.originalModel = true;
    options.draftContent = editorPreviewDraftContent(tab) ?? tab.originalContent;
  }
  const draftContent = editorPreviewDraftContent(tab);
  if (element.classList.contains("editor-preview") && draftContent !== null) {
    options.draftContent = draftContent;
    options.rendererSelection = {render_role: tab.companionState.navigating ? "navigation" : tab.companionState.explicitPreview ? "preview" : "automatic"};
  }
  if (element.classList.contains("editor-preview") && generatedPreviewSupportedForTab(tab)) {
    options.tab = tab;
    options.generatedObjectShape = generatedPreviewShapeForTab(tab);
    options.generatedObjectSize = generatedObjectSize();
  }
  if (tab.asset?.asset_type === "renderer-preset") {
    options.rendererSelection = {
      render_role: tab.companionState.navigating ? "navigation" : "preview",
      ...rendererSubject(tab),
    };
    options.tab = tab;
  }
  if (previewViewControlsEnabled() && previewViewSupportedForTab(tab)) {
    options.tab = tab;
    options.viewState = previewViewStateForTab(tab);
  }
  return options;
}

function previewElementTab(element) {
  const tabId = element.dataset.previewTabId;
  if (!tabId) {
    return null;
  }
  return state.openTabs.find((tab) => tab.tabId === tabId) || null;
}

function previewViewSupportedForTab(tab) {
  return previewViewModesForTab(tab).length > 0;
}

export function rendererSubject(tab) {
  return {
    scene_preset_id: tab.companionState.rendererScene || state.project.studio?.renderer_preset?.scene_preset_id || state.project.default_scene_preset_id,
    materialized_brick_id: tab.companionState.rendererBrick || undefined,
  };
}

function generatedPreviewSupportedForTab(tab) {
  return (
    tab.scope === "asset" &&
    generatedPreviewAssetTypes.has(tab.asset.asset_type) &&
    !tab.companionState?.rendererBrick &&
    selectedPreviewMode(tab) !== null
  );
}

function generatedPreviewShapeForTab(tab) {
  tab.companionState ||= {};
  const selected = tab.companionState.generatedObjectShape;
  if (generatedPreviewShapes.includes(selected)) {
    return selected;
  }
  tab.companionState.generatedObjectShape = "cube";
  return tab.companionState.generatedObjectShape;
}

function editorDraftPreviewSupportedForTab(tab) {
  return renderedEditorPreviewSupportedForTab(tab);
}

function editorPreviewDraftContent(tab) {
  if (!editorDraftPreviewSupportedForTab(tab)) {
    return null;
  }
  const draft = tab.companionState?.editorPreviewDraft;
  return typeof draft?.content === "string" ? draft.content : null;
}

function editorPreviewRenderSnapshot(tab) {
  tab.companionState ||= {};
  let snapshot = tab.companionState.editorPreviewDraft;
  if (!snapshot || typeof snapshot.content !== "string") {
    snapshot = currentEditorPreviewSnapshot(tab);
    tab.companionState.editorPreviewDraft = snapshot;
  }
  if (
    tab.scope === "asset" &&
    tab.asset.asset_type === "brick-geometry" &&
    !snapshot.portPreviewVariant
  ) {
    snapshot.portPreviewVariant = portPreviewVariant(tab);
  }
  return snapshot;
}

async function currentEditorExportSnapshot(tab) {
  // Preview snapshots may intentionally be stale until the user refreshes them.
  // Exports must instead wait for structured edits and use current source content.
  while (tab.pendingStructuredSourcePromise) {
    await tab.pendingStructuredSourcePromise;
  }
  return currentEditorPreviewSnapshot(tab);
}

function currentEditorPreviewSnapshot(tab) {
  const snapshot = {
    content: tab.content,
    refreshedAt: Date.now(),
  };
  if (tab.scope === "asset" && tab.asset.asset_type === "brick-geometry") {
    snapshot.portPreviewVariant = portPreviewVariant(tab);
  }
  return snapshot;
}

export function rendererPolicy(tab, source = tab.content) {
  let draft;
  try {
    draft = parseSimpleYamlDocument(source || "");
  } catch {
    return {};
  }
  const engine = state.project.render_engines.find(item => item.id === draft.engine);
  const automatic = engine?.automatic && !engine.settings.some(field =>
    field.manual_only.includes(draft.settings?.[field.key] ?? field.default));
  return { engine, automatic: !!automatic };
}

function editorPreviewAutoRefreshEnabled(tab) {
  if (tab.asset?.asset_type === "renderer-preset") {
    const { engine, automatic } = rendererPolicy(tab);
    const key = engine?.id + "/" + automatic;
    return tab.companionState.refreshChoices?.[key] ?? automatic;
  }
  return Boolean(tab.companionState?.editorPreviewAutoRefresh);
}

function editorPreviewIsStale(tab) {
  if (tab.companionState?.navigating) return true;
  const draft = tab.companionState?.editorPreviewDraft || null;
  if (!draft) {
    // Until the first refresh, the ordinary asset renderer shows the saved file.
    return typeof tab.originalContent === "string" && tab.content !== tab.originalContent;
  }
  if (draft.content !== tab.content) {
    return true;
  }
  if (selectedPreviewMode(tab) === "ports" && draft.portPreviewVariant) {
    return (
      stableStringHash(JSON.stringify(draft.portPreviewVariant)) !==
      stableStringHash(JSON.stringify(portPreviewVariant(tab)))
    );
  }
  return false;
}

function updatePreviewToolbarStatus(tab) {
  const toolbar = document.querySelector(
    `[data-preview-toolbar-tab-id="${CSS.escape(tab.tabId)}"]`,
  );
  if (!toolbar) {
    return;
  }
  if (tab.asset?.asset_type === "renderer-preset") {
    toolbar.querySelector(".preview-auto-refresh input").checked = editorPreviewAutoRefreshEnabled(tab);
  }
  const status = toolbar.querySelector(".preview-toolbar-status");
  status.textContent = editorPreviewIsStale(tab) ? "Stale" : "";
}

function previewViewControlsEnabled() {
  return elements.previewViewControls?.checked !== false;
}

function showAssetDetails(details, event = null, anchor = null) {
  clearTimeout(state.assetTooltipHideTimer);
  if (state.activeAssetDetails && state.activeAssetDetails !== details) {
    hideAssetDetails(state.activeAssetDetails);
  }
  state.activeAssetDetails = details;
  details.classList.add("visible");
  positionAssetDetails(details, event, anchor);
  state.assetTooltipHideTimer = setTimeout(() => hideAssetDetails(details), 3000);
}

function positionAssetDetails(details, event = null, anchor = null) {
  const offset = 10;
  const anchorRect = anchor?.getBoundingClientRect();
  const desiredLeft = event?.clientX ?? (anchorRect ? anchorRect.right + offset : offset);
  const desiredTop = event?.clientY ?? (anchorRect ? anchorRect.top : offset);
  details.style.left = `${desiredLeft + offset}px`;
  details.style.top = `${desiredTop + offset}px`;
  const rect = details.getBoundingClientRect();
  const left = Math.max(8, Math.min(desiredLeft + offset, window.innerWidth - rect.width - 8));
  const top = Math.max(8, Math.min(desiredTop + offset, window.innerHeight - rect.height - 8));
  details.style.left = `${left}px`;
  details.style.top = `${top}px`;
}

function scheduleHideAssetDetails(details) {
  clearTimeout(state.assetTooltipHideTimer);
  state.assetTooltipHideTimer = setTimeout(() => hideAssetDetails(details), 3000);
}

function hideAssetDetails(details) {
  clearTimeout(state.assetTooltipHideTimer);
  details.classList.remove("visible");
  if (state.activeAssetDetails === details) {
    state.activeAssetDetails = null;
  }
}

function restoreTagCloudTab() {
  if (state.openTabs.some((candidate) => candidate.tabId === tagCloudTabId)) {
    return;
  }
  state.openTabs.push(makeTagCloudTab());
}

function makeTagCloudTab() {
  return {
    tabId: tagCloudTabId,
    scope: "tag-cloud",
    dirty: false,
    busy: false,
  };
}

async function restoreProjectFileTab(
  fileRef,
  title,
  primaryView = "source",
  fallback = {},
) {
  const tabId = `config-file:${fileRef.kind}:${fileRef.id}`;
  if (state.openTabs.some((candidate) => candidate.tabId === tabId)) {
    return;
  }
  const tab = makeSourceTab({
    tabId,
    scope: "config-file",
    title,
    fileRef,
    sourceFilename: title,
    primaryView,
  });
  state.openTabs.push(tab);
  await reloadTabSource(tab);
  if (typeof fallback.content === "string") {
    tab.content = fallback.content;
    await restoreStudioDraft(tab);
  }
  syncTabDirty(tab);
}

export { currentEditorExportSnapshot, currentEditorPreviewSnapshot, editorDraftPreviewSupportedForTab, editorPreviewAutoRefreshEnabled, editorPreviewIsStale, editorPreviewRenderSnapshot, generatedPreviewShapeForTab, generatedPreviewSupportedForTab, hideAssetDetails, makeTagCloudTab, previewAssetGeneration, previewOptionsForElement, previewViewControlsEnabled, previewViewSupportedForTab, resetAllPreviewStates, resetPortPreviewStatesForAsset, resetPreviewQueue, resetPreviewStatesForAsset, restoreProjectFileTab, restoreTagCloudTab, scheduleHideAssetDetails, showAssetDetails, updatePreviewToolbarStatus };
