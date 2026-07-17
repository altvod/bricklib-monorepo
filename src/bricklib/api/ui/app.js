const libraryAssetTypes = [
  "connection-primitive",
  "connection-port",
  "brick-geometry",
  "material",
  "materialized-brick",
  "camera-preset",
  "lighting-preset",
  "scene-preset",
  "transform-template",
  "variable",
];

const projectAssetTypes = [
  "manual",
  "document",
  "set",
  "manual-style",
  "page-format",
  "document-export-profile",
  "video-export-profile",
  "manual-animation-style",
  "video",
];

const allAssetTypes = [...libraryAssetTypes, ...projectAssetTypes];
const configFileTypes = ["project-config", "cli-config"];
const browserItemTypes = [...allAssetTypes, ...configFileTypes];

const themes = ["light", "dark", "autumn"];
const genericPreviewAssetTypes = new Set(["brick-geometry", "materialized-brick"]);
const connectionPreviewAssetTypes = new Set([
  "brick-geometry",
  "materialized-brick",
]);
const structuredEditorAssetTypes = new Set([
  "connection-primitive",
  "connection-port",
  "brick-geometry",
  "materialized-brick",
  "material",
  "transform-template",
  "camera-preset",
  "lighting-preset",
  "scene-preset",
  "variable",
  "document",
  "page-format",
  "document-export-profile",
  "video-export-profile",
  "manual-animation-style",
  "manual-style",
  "video",
  "set",
]);

const assetTypeIconNames = {
  "connection-primitive": "connection-primitive",
  "connection-port": "connection-port",
  "brick-geometry": "brick-geometry",
  material: "material",
  "materialized-brick": "materialized-brick",
  "camera-preset": "camera-preset",
  "lighting-preset": "lighting-preset",
  "scene-preset": "scene-preset",
  "transform-template": "transform-template",
  variable: "variable",
  manual: "manual",
  document: "document",
  set: "set",
  "manual-style": "manual-style",
  "page-format": "page-format",
  "document-export-profile": "document-export-profile",
  "video-export-profile": "video-export-profile",
  "manual-animation-style": "manual-animation-style",
  video: "video",
};

const editorModeRegistry = {
  "brick-geometry": "brick-geometry",
  "materialized-brick": "materialized-brick",
  material: "material",
  "transform-template": "transform-template",
  variable: "variable",
  document: "document",
  manual: "bams-script",
  "camera-preset": "camera",
  "lighting-preset": "lighting",
  "scene-preset": "scene",
  "page-format": "page-format",
  "document-export-profile": "document-export-profile",
  "video-export-profile": "video-export-profile",
  "manual-animation-style": "manual-animation-style",
  "manual-style": "manual-style",
  video: "video",
  set: "set",
};

const state = {
  project: null,
  tree: null,
  previewCapabilities: {},
  previewCapabilitiesError: null,
  previewStates: {},
  previewQueue: [],
  previewActiveCount: 0,
  previewGeneration: 0,
  previewAssetGenerations: {},
  previewQueuedKeys: new Set(),
  bamsStepPreviewStates: {},
  bamsStepPreviewQueue: [],
  bamsStepPreviewActiveCount: 0,
  bamsStepPreviewQueuedKeys: new Set(),
  bamsStepPreviewGeneration: 0,
  documentPreviewStates: {},
  documentPreviewGeneration: 0,
  documentCacheClearingKeys: new Set(),
  imageUrlSeed: null,
  assets: [],
  allBrowserItems: [],
  openTabs: [],
  activeTabId: null,
  treeExpansion: {},
  selectedTreeNodeKey: null,
  selectedAssetKey: null,
  selectedBrowserItemKey: null,
  assetTreeKeys: {},
  projectFileTreeKeys: {},
  assetsLoading: false,
  assetsError: null,
  restoringWorkspace: false,
  panelScroll: {},
  activeAssetDetails: null,
  assetTooltipHideTimer: null,
  previewResizeObserver: null,
  previewResizeElements: new Set(),
  previewResizeTimer: null,
  editorTabContextMenu: null,
  editorTabContextMenuElement: null,
  structureContextMenu: null,
  structureContextMenuElement: null,
  activeDragAsset: null,
  activeTransformationStepDrag: null,
  activeConnectionPortPlacementDrag: null,
  activeBrickGeometryConnectionDrag: null,
  activeLightingPresetLightDrag: null,
  activeDocumentSectionDrag: null,
  activeDocumentLayerDrag: null,
  activeSetBrickDrag: null,
  activeModal: null,
  tagCloudResizeObserver: null,
  tagCloudLayoutFrame: null,
  tagCloudObservedWidth: null,
};

const themeStorageKey = "bricklib-theme";
const mainPanelModeStorageKey = "bricklib-main-panel-mode";
const assetFiltersStorageKey = "bricklib-asset-filters";
const treeExpansionStorageKey = "bricklib-tree-expansion";
const editorWorkspaceStorageKey = "bricklib-editor-workspace";
const tagCloudTabId = "tool:tag-cloud";
const assetPreviewHeightStorageKey = "bricklib-asset-preview-height";
const previewRenderScaleStorageKey = "bricklib-preview-render-scale";
const brickGeometryPreviewColorStorageKey = "bricklib-brick-geometry-preview-color";
const bamsAutoRefreshStorageKey = "bricklib-bams-step-auto-refresh";
const previewViewControlsStorageKey = "bricklib-preview-view-controls";
const generatedObjectSizeStorageKey = "bricklib-generated-object-size";
const imageUrlSeedStorageKey = "bricklib-image-url-seed";
const assetDragMimeType = "application/x-bricklib-asset-ref";
const transformationStepDragMimeType = "application/x-bricklib-transformation-step";
const connectionPortPlacementDragMimeType =
  "application/x-bricklib-connection-port-placement";
const brickGeometryConnectionDragMimeType =
  "application/x-bricklib-brick-geometry-connection";
const lightingPresetLightDragMimeType =
  "application/x-bricklib-lighting-preset-light";
const documentLayerDragMimeType = "application/x-bricklib-document-layer";
const setBrickDragMimeType = "application/x-bricklib-set-brick";
const maxConcurrentPreviewRequests = 6;
const maxConcurrentBamsStepPreviewRequests = 1;
const defaultAssetPreviewHeight = 112;
const minAssetPreviewHeight = 72;
const maxAssetPreviewHeight = 192;
const defaultBrickGeometryPreviewColor = "#E19F5A";
const defaultGeneratedObjectSize = 20;
const minGeneratedObjectSize = 1;
const maxGeneratedObjectSize = 200;
const generatedPreviewAssetTypes = new Set([
  "material",
  "transform-template",
  "camera-preset",
  "lighting-preset",
  "scene-preset",
]);
const generatedPreviewShapes = ["cube", "sphere", "dodecahedron"];
const bamsStepRefreshDelayMs = 700;
const editorPreviewRefreshDelayMs = 650;
const previewViewStepDegrees = 15;
const previewViewPitchLimit = 90;
const previewViewSupportedAssetTypes = new Set([
  "brick-geometry",
  "materialized-brick",
  "camera-preset",
  "lighting-preset",
  "scene-preset",
]);

function normalizeAssetRef(ref) {
  if (ref?.owner && ref.kind && ref.id) {
    return ref;
  }
  if (ref?.library_id && ref.asset_type && ref.asset_id) {
    return {
      owner: { type: "library", id: ref.library_id },
      kind: ref.asset_type,
      id: ref.asset_id,
    };
  }
  return ref;
}

function assetFromRef(assetRef, fallback = {}) {
  const normalizedRef = normalizeAssetRef(assetRef);
  const owner = normalizedRef.owner || {};
  return {
    ...fallback,
    asset_ref: normalizedRef,
    owner_type: owner.type,
    owner_id: owner.id,
    library_id: owner.type === "library" ? owner.id : null,
    project_id: owner.type === "project" ? owner.id : null,
    asset_type: normalizedRef.kind,
    asset_id: normalizedRef.id,
    source_filename: fallback.source_filename || fallback.sourceFilename || null,
    source_location: fallback.source_location || fallback.sourceLocation || null,
    structural_parent: fallback.structural_parent || fallback.structuralParent || null,
    capabilities: fallback.capabilities || null,
    tags: fallback.tags || [],
  };
}

function assetRefKey(assetRef) {
  const ref = normalizeAssetRef(assetRef);
  return `${ref.owner.type}:${ref.owner.id}:${ref.kind}:${ref.id}`;
}

function assetRefQuery(assetRef) {
  const ref = normalizeAssetRef(assetRef);
  return {
    owner_type: ref.owner.type,
    owner_id: ref.owner.id,
    kind: ref.kind,
    id: ref.id,
  };
}

function assetOwnerLabel(asset) {
  if (asset.owner_type === "project") {
    return asset.project_id || asset.owner_id || "project";
  }
  return asset.library_id || asset.owner_id || "library";
}

function knownAssets() {
  const assets = new Map();
  for (const asset of [
    ...treeAssets(),
    ...state.allBrowserItems,
    ...state.assets,
    ...state.openTabs
      .filter((tab) => tab.scope === "asset")
      .map((tab) => tab.asset),
  ]) {
    if (isBrowserAsset(asset) || asset?.owner) {
      assets.set(assetKey(asset), assetFromRef(asset.asset_ref || asset, asset));
    }
  }
  return [...assets.values()];
}

function isBrowserAsset(item) {
  return item?.item_type === "asset" || Boolean(item?.asset_ref);
}

function treeAssets() {
  const assets = [];
  const visit = (node) => {
    if (!node) {
      return;
    }
    const asset = assetFromTreeNode(node);
    if (asset) {
      assets.push(asset);
    }
    for (const child of node.children || []) {
      visit(child);
    }
  };
  visit(state.tree);
  return assets;
}

function findKnownAsset(assetRef) {
  const key = assetRefKey(assetRef);
  return knownAssets().find((asset) => assetKey(asset) === key) || null;
}

function findKnownAssetByTypeAndId(assetType, assetId, ownerId = null) {
  const candidates = knownAssets().filter(
    (asset) => asset.asset_type === assetType && asset.asset_id === assetId,
  );
  if (ownerId) {
    return (
      candidates.find(
        (asset) => asset.owner_id === ownerId || asset.library_id === ownerId,
      ) ||
      candidates[0] ||
      null
    );
  }
  return candidates[0] || null;
}

function knownAssetsOfType(assetType, preferredOwnerId = null) {
  return knownAssets()
    .filter((asset) => asset.asset_type === assetType)
    .sort((left, right) => {
      const leftPreferred =
        preferredOwnerId &&
        (left.owner_id === preferredOwnerId || left.library_id === preferredOwnerId);
      const rightPreferred =
        preferredOwnerId &&
        (right.owner_id === preferredOwnerId || right.library_id === preferredOwnerId);
      if (leftPreferred !== rightPreferred) {
        return leftPreferred ? -1 : 1;
      }
      return left.asset_id.localeCompare(right.asset_id);
    });
}

const elements = {
  overviewTab: document.querySelector("#overview-tab"),
  structureTab: document.querySelector("#structure-tab"),
  assetsTab: document.querySelector("#assets-tab"),
  operationsTab: document.querySelector("#operations-tab"),
  settingsTab: document.querySelector("#settings-tab"),
  overviewPanel: document.querySelector("#overview-panel"),
  structurePanel: document.querySelector("#structure-panel"),
  assetsPanel: document.querySelector("#assets-panel"),
  operationsPanel: document.querySelector("#operations-panel"),
  settingsPanel: document.querySelector("#settings-panel"),
  workspace: document.querySelector(".workspace"),
  editorTabs: document.querySelector("#editor-tabs"),
  editorContent: document.querySelector("#editor-content"),
  assetList: document.querySelector("#asset-list"),
  activeAssetFilters: document.querySelector("#active-asset-filters"),
  libraryFilter: document.querySelector("#library-filter"),
  assetTypeFilter: document.querySelector("#asset-type-filter"),
  tagFilter: document.querySelector("#tag-filter"),
  clearAssetFilters: document.querySelector("#clear-asset-filters"),
  clearCompletedOperations: document.querySelector("#clear-completed-operations"),
  refreshAssets: document.querySelector("#refresh-assets"),
  themeSelect: document.querySelector("#theme-select"),
  assetPreviewHeight: document.querySelector("#asset-preview-height"),
  previewRenderScale: document.querySelector("#preview-render-scale"),
  brickGeometryPreviewColor: document.querySelector("#brick-geometry-preview-color"),
  previewViewControls: document.querySelector("#preview-view-controls"),
  generatedObjectSize: document.querySelector("#generated-object-size"),
  previewCacheWarning: document.querySelector("#preview-cache-warning"),
  refreshPreviewImages: document.querySelector("#refresh-preview-images"),
  clearPreviewCache: document.querySelector("#clear-preview-cache"),
  clearAllCaches: document.querySelector("#clear-all-caches"),
  cacheClearStatus: document.querySelector("#cache-clear-status"),
};

async function loadJson(url) {
  const response = await fetch(url);
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.error || `Request failed: ${response.status}`);
  }
  return response.json();
}

async function sendJson(url, payload) {
  const response = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
  const responsePayload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(responsePayload.error || `Request failed: ${response.status}`);
  }
  return responsePayload;
}

function nextSourceDraftSequence(tab) {
  tab.sourceDraftSequence = (tab.sourceDraftSequence || 0) + 1;
  return tab.sourceDraftSequence;
}

function sourceDraftSequence(tab) {
  return tab.sourceDraftSequence || 0;
}

async function waitForPendingStructuredSource(tab) {
  if (!tab.pendingStructuredSourcePromise) {
    return;
  }
  await tab.pendingStructuredSourcePromise.catch(() => {});
}

function assetCanHaveEditableTags(tab) {
  return tab.scope === "asset" && assetMetadataCapabilities(tab).tags === true;
}

function effectiveAssetTags(tab) {
  if (Array.isArray(tab.tagDraft)) {
    return [...tab.tagDraft];
  }
  return [...(tab.asset?.tags || [])];
}

function sourceDataWithEffectiveTags(tab, sourceData) {
  if (!assetCanHaveEditableTags(tab)) {
    return sourceData;
  }
  const tags = effectiveAssetTags(tab);
  if (
    !Array.isArray(tab.tagDraft) &&
    tags.length === 0 &&
    !sourceHasTopLevelTags(tab)
  ) {
    return sourceData;
  }
  return {
    ...sourceData,
    tags,
  };
}

function sourceHasTopLevelTags(tab) {
  return String(tab.content || "")
    .replaceAll("\r\n", "\n")
    .split("\n")
    .some((line) => /^tags\s*:/.test(line));
}

function cloneStructuredDraft(draft) {
  if (draft === null || draft === undefined) {
    return null;
  }
  return JSON.parse(JSON.stringify(draft));
}

function pendingStructuredDraft(tab, key) {
  return tab.companionState?.structuredDrafts?.[key] || null;
}

function setPendingStructuredDraft(tab, key, draft) {
  if (!key) {
    return;
  }
  tab.companionState = tab.companionState || {};
  tab.companionState.structuredDrafts = tab.companionState.structuredDrafts || {};
  tab.companionState.structuredDrafts[key] = cloneStructuredDraft(draft);
}

function clearPendingStructuredDraft(tab, key = null) {
  if (!tab.companionState?.structuredDrafts) {
    return;
  }
  if (key) {
    delete tab.companionState.structuredDrafts[key];
    if (Object.keys(tab.companionState.structuredDrafts).length === 0) {
      delete tab.companionState.structuredDrafts;
    }
    return;
  }
  delete tab.companionState.structuredDrafts;
}

function applyStructuredAssetDraft(
  tab,
  sourceData,
  detailData,
  status,
  options = {},
) {
  tab.structuredRenderSequence = (tab.structuredRenderSequence || 0) + 1;
  const sequence = tab.structuredRenderSequence;
  const sourceSequence = nextSourceDraftSequence(tab);
  const draftKey = options.draftKey || null;
  if (draftKey) {
    setPendingStructuredDraft(tab, draftKey, options.normalizedDraft || sourceData);
  }
  tab.status = status;
  tab.lastResult = null;
  const renderPromise = sendJson("/api/assets/render-structured-source", {
    asset_ref: tab.asset.asset_ref,
    detail_data: sourceDataWithEffectiveTags(tab, sourceData),
  });
  tab.pendingStructuredSourcePromise = renderPromise;
  renderPromise
    .then((result) => {
      if (
        tab.structuredRenderSequence !== sequence ||
        sourceDraftSequence(tab) !== sourceSequence
      ) {
        return;
      }
      tab.content = result.content;
      tab.details = {
        ...(tab.details || {}),
        data: result.data || {},
      };
      clearPendingStructuredDraft(tab, draftKey);
      syncTabDirty(tab);
      handleSourceEditorInput(tab);
      if (typeof options.onApplied === "function") {
        options.onApplied(result);
      }
      if (options.rerender !== false) {
        renderEditor();
      }
      renderEditorTabsOnly();
      saveEditorWorkspace();
    })
    .catch((error) => {
      if (
        tab.structuredRenderSequence !== sequence ||
        sourceDraftSequence(tab) !== sourceSequence
      ) {
        return;
      }
      clearPendingStructuredDraft(tab, draftKey);
      applyRequestError(tab, error, "Structured source update failed.");
      tab.primaryView = "diagnostics";
      renderEditor();
    })
    .finally(() => {
      if (tab.pendingStructuredSourcePromise === renderPromise) {
        tab.pendingStructuredSourcePromise = null;
      }
    });
  if (options.rerender !== false) {
    renderEditor();
  }
  renderEditorTabsOnly();
  saveEditorWorkspace();
}

function startOperation(payload) {
  return sendJson("/api/operations", payload);
}

function loadOperation(operationId) {
  return loadJson(`/api/operations/${encodeURIComponent(operationId)}`);
}

function loadOperations() {
  return loadJson("/api/operations");
}

function loadOperationsStatus(operationIds) {
  return sendJson("/api/operations/status", { operation_ids: operationIds });
}

function requestOperationCancel(operationId) {
  return sendJson(`/api/operations/${encodeURIComponent(operationId)}/cancel`, {});
}

const operationRegistry = {
  snapshots: new Map(),
  activeIds: new Set(),
  subscribers: new Map(),
  globalSubscribers: new Set(),
  expandedIds: new Set(),
  taskScrollPositions: new Map(),
  pollTimer: null,
};

function trackOperation(operation) {
  updateOperationSnapshot(operation);
  scheduleOperationPoll();
}

function subscribeOperation(operationId, callback) {
  let subscribers = operationRegistry.subscribers.get(operationId);
  if (!subscribers) {
    subscribers = new Set();
    operationRegistry.subscribers.set(operationId, subscribers);
  }
  subscribers.add(callback);
  const snapshot = operationRegistry.snapshots.get(operationId);
  if (snapshot) {
    callback(snapshot);
  }
  return () => {
    const current = operationRegistry.subscribers.get(operationId);
    if (!current) {
      return;
    }
    current.delete(callback);
    if (current.size === 0) {
      operationRegistry.subscribers.delete(operationId);
    }
  };
}

function subscribeOperations(callback) {
  operationRegistry.globalSubscribers.add(callback);
  callback();
  return () => {
    operationRegistry.globalSubscribers.delete(callback);
  };
}

function updateOperationSnapshot(operation) {
  if (!operation?.operation_id) {
    return;
  }
  operationRegistry.snapshots.set(operation.operation_id, operation);
  if (operationIsActive(operation)) {
    operationRegistry.activeIds.add(operation.operation_id);
  } else {
    operationRegistry.activeIds.delete(operation.operation_id);
  }
  const subscribers = operationRegistry.subscribers.get(operation.operation_id);
  if (subscribers) {
    for (const callback of [...subscribers]) {
      callback(operation);
    }
  }
  notifyOperationRegistrySubscribers();
}

function hydrateOperationRegistry(operations) {
  operationRegistry.snapshots.clear();
  operationRegistry.activeIds.clear();
  for (const operation of operations || []) {
    if (!operation?.operation_id) {
      continue;
    }
    operationRegistry.snapshots.set(operation.operation_id, operation);
    if (operationIsActive(operation)) {
      operationRegistry.activeIds.add(operation.operation_id);
    }
  }
  notifyOperationRegistrySubscribers();
  scheduleOperationPoll();
}

function notifyOperationRegistrySubscribers() {
  for (const callback of [...operationRegistry.globalSubscribers]) {
    callback();
  }
}

function operationIsActive(operation) {
  return ["queued", "running", "cancelling"].includes(operation?.status);
}

function operationRegistrySnapshots() {
  return [...operationRegistry.snapshots.values()].sort(compareOperationSnapshots);
}

function compareOperationSnapshots(left, right) {
  const statusOrder = {
    running: 0,
    queued: 1,
    cancelling: 2,
    failed: 3,
    cancelled: 4,
    succeeded: 5,
  };
  const leftOrder = statusOrder[left.status] ?? 4;
  const rightOrder = statusOrder[right.status] ?? 4;
  if (leftOrder !== rightOrder) {
    return leftOrder - rightOrder;
  }
  return (right.created_at || 0) - (left.created_at || 0);
}

function clearCompletedOperations() {
  for (const [operationId, operation] of operationRegistry.snapshots) {
    if (!operationIsActive(operation)) {
      operationRegistry.snapshots.delete(operationId);
      operationRegistry.activeIds.delete(operationId);
    }
  }
  notifyOperationRegistrySubscribers();
  renderOperationsPanel();
}

function scheduleOperationPoll() {
  if (operationRegistry.pollTimer || operationRegistry.activeIds.size === 0) {
    return;
  }
  operationRegistry.pollTimer = setTimeout(pollOperationsNow, 800);
}

function pollOperationsNow() {
  clearTimeout(operationRegistry.pollTimer);
  operationRegistry.pollTimer = null;
  const operationIds = [...operationRegistry.activeIds];
  if (operationIds.length === 0) {
    return;
  }
  loadOperationsStatus(operationIds)
    .then((payload) => {
      for (const operation of payload.operations || []) {
        updateOperationSnapshot(operation);
      }
      for (const operationId of payload.missing || []) {
        operationRegistry.activeIds.delete(operationId);
      }
      scheduleOperationPoll();
    })
    .catch(() => {
      scheduleOperationPoll();
    });
}

async function downloadOperationArtifact(operationId) {
  const response = await fetch(
    `/api/operations/${encodeURIComponent(operationId)}/artifact`,
  );
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.error || `Request failed: ${response.status}`);
  }
  const blob = await response.blob();
  const filename = filenameFromContentDisposition(
    response.headers.get("Content-Disposition"),
    "export",
  );
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function filenameFromContentDisposition(header, fallback) {
  const match = /filename="([^"]+)"/.exec(header || "");
  return match ? match[1] : fallback;
}

async function loadPreviewCapabilities() {
  try {
    const payload = await loadJson("/api/previews/capabilities");
    state.previewCapabilities = Object.fromEntries(
      (payload.capabilities || []).map((capability) => [
        capability.editor_mode,
        capability,
      ]),
    );
    state.previewCapabilitiesError = null;
  } catch (error) {
    state.previewCapabilities = {};
    state.previewCapabilitiesError = error.message;
  }
}

function text(value) {
  return value === null || value === undefined || value === "" ? "-" : String(value);
}

function titleCase(value) {
  return value.replaceAll("-", " ").replace(/\b\w/g, (match) => match.toUpperCase());
}

function makeElement(tagName, options = {}) {
  const element = document.createElement(tagName);
  if (options.className) {
    element.className = options.className;
  }
  if (options.text !== undefined) {
    element.textContent = options.text;
  }
  return element;
}

function attachPanelScroller(name, element) {
  if (!element) {
    return;
  }
  const restore = () => {
    const saved = state.panelScroll[name];
    if (!saved) {
      return;
    }
    element.scrollTop = saved.top || 0;
    element.scrollLeft = saved.left || 0;
  };
  restore();
  if (typeof requestAnimationFrame === "function") {
    requestAnimationFrame(restore);
  }
  element.addEventListener("scroll", () => {
    state.panelScroll[name] = {
      top: element.scrollTop,
      left: element.scrollLeft,
    };
  });
}

function mainPanelScrollElement(name) {
  const panels = {
    overview: elements.overviewPanel,
    structure: elements.structurePanel,
    assets: elements.assetsPanel,
    settings: elements.settingsPanel,
  };
  return panels[name]?.querySelector(".main-section-content") || null;
}

function captureMainPanelScroll() {
  return {
    overview: scrollPosition(mainPanelScrollElement("overview")),
    structure: scrollPosition(mainPanelScrollElement("structure")),
    assets: scrollPosition(mainPanelScrollElement("assets")),
    settings: scrollPosition(mainPanelScrollElement("settings")),
  };
}

function restoreMainPanelScroll(snapshot) {
  if (!snapshot) {
    return;
  }
  const restore = () => {
    restoreScrollPosition(mainPanelScrollElement("overview"), snapshot.overview);
    restoreScrollPosition(mainPanelScrollElement("structure"), snapshot.structure);
    restoreScrollPosition(mainPanelScrollElement("assets"), snapshot.assets);
    restoreScrollPosition(mainPanelScrollElement("settings"), snapshot.settings);
  };
  restore();
  if (typeof requestAnimationFrame === "function") {
    requestAnimationFrame(() => {
      restore();
      requestAnimationFrame(restore);
    });
  }
}

function rememberMainPanelScroll(snapshot) {
  if (!snapshot) {
    return;
  }
  for (const [name, position] of Object.entries(snapshot)) {
    if (position) {
      state.panelScroll[name] = { ...position };
    }
  }
}

function setMainPanelMode(mode) {
  const modes = {
    overview: [elements.overviewTab, elements.overviewPanel],
    structure: [elements.structureTab, elements.structurePanel],
    assets: [elements.assetsTab, elements.assetsPanel],
    operations: [elements.operationsTab, elements.operationsPanel],
    settings: [elements.settingsTab, elements.settingsPanel],
  };
  for (const [name, [tab, panel]] of Object.entries(modes)) {
    const active = name === mode;
    tab.classList.toggle("active", active);
    panel.classList.toggle("active", active);
  }
  localStorage.setItem(mainPanelModeStorageKey, mode);
}

function renderOverview() {
  const project = state.project;
  elements.overviewPanel.replaceChildren();

  const actions = makeElement("div", { className: "main-section-actions" });
  const tagCloudButton = makeActionButton("secondary", "Tag cloud", "tag-cloud");
  tagCloudButton.type = "button";
  tagCloudButton.addEventListener("click", openTagCloud);
  actions.appendChild(tagCloudButton);
  elements.overviewPanel.appendChild(makeMainSectionHeading("Overview", actions));
  const grid = makeElement("div", {
    className: "main-section-content overview-grid",
  });
  const details = makeElement("dl", { className: "overview-info" });
  addDetail(details, "Project", project.id);
  addDetail(details, "Description", project.description || "-");
  addDetail(details, "Path", project.project_dir);
  grid.appendChild(details);

  elements.overviewPanel.appendChild(grid);
  attachPanelScroller("overview", grid);
}

function renderOperationsPanel() {
  const content = elements.operationsPanel.querySelector(".operations-content");
  if (!content) {
    return;
  }
  const operations = operationRegistrySnapshots();
  const viewState = captureOperationPanelViewState(content);
  pruneOperationPanelViewState(operations);
  elements.clearCompletedOperations.disabled = !operations.some(
    (operation) => !operationIsActive(operation),
  );
  content.replaceChildren();
  if (operations.length === 0) {
    content.appendChild(
      makeElement("p", {
        className: "operations-empty",
        text: "No operations yet. Exports and background jobs will appear here.",
      }),
    );
    restoreOperationPanelViewState(content, viewState);
    return;
  }
  const list = makeElement("div", { className: "operations-list" });
  for (const operation of operations) {
    list.appendChild(renderOperationCard(operation));
  }
  content.appendChild(list);
  restoreOperationPanelViewState(content, viewState);
}

function captureOperationPanelViewState(content) {
  for (const list of content.querySelectorAll("[data-operation-task-list]")) {
    operationRegistry.taskScrollPositions.set(
      list.dataset.operationTaskList,
      list.scrollTop,
    );
  }
  const active = document.activeElement;
  if (!active?.dataset?.operationId || !active.dataset.operationAction) {
    return null;
  }
  return {
    operationId: active.dataset.operationId,
    action: active.dataset.operationAction,
  };
}

function restoreOperationPanelViewState(content, viewState) {
  const restore = () => {
    for (const list of content.querySelectorAll("[data-operation-task-list]")) {
      const scrollTop = operationRegistry.taskScrollPositions.get(
        list.dataset.operationTaskList,
      );
      if (typeof scrollTop === "number") {
        list.scrollTop = scrollTop;
      }
    }
    if (viewState) {
      const selector =
        `[data-operation-id="${CSS.escape(viewState.operationId)}"]` +
        `[data-operation-action="${CSS.escape(viewState.action)}"]`;
      content.querySelector(selector)?.focus({ preventScroll: true });
    }
  };
  restore();
  if (typeof requestAnimationFrame === "function") {
    requestAnimationFrame(restore);
  }
}

function pruneOperationPanelViewState(operations) {
  const operationIds = new Set(operations.map((operation) => operation.operation_id));
  for (const operationId of operationRegistry.expandedIds) {
    if (!operationIds.has(operationId)) {
      operationRegistry.expandedIds.delete(operationId);
    }
  }
  for (const operationId of operationRegistry.taskScrollPositions.keys()) {
    if (!operationIds.has(operationId)) {
      operationRegistry.taskScrollPositions.delete(operationId);
    }
  }
}

function renderOperationCard(operation) {
  const card = makeElement("article", {
    className: `operation-card operation-card-${operation.status || "unknown"}`,
  });
  card.dataset.operationId = operation.operation_id;
  const header = makeElement("div", { className: "operation-card-header" });
  header.appendChild(
    makeElement("div", {
      className: "operation-card-title",
      text: operation.label || operation.type || "Operation",
    }),
  );
  const actions = makeElement("div", { className: "operation-card-actions" });
  const tasks = Array.isArray(operation.tasks) ? operation.tasks : [];
  const expanded = operationRegistry.expandedIds.has(operation.operation_id);
  if (tasks.length > 0) {
    const detailsId = operationTaskDetailsId(operation.operation_id);
    const toggleLabel = expanded ? "Hide task details" : "Show task details";
    const toggle = makeIconButton(
      expanded ? "chevron-down" : "chevron-right",
      toggleLabel,
    );
    toggle.classList.add("operation-card-expand");
    toggle.dataset.operationId = operation.operation_id;
    toggle.dataset.operationAction = "expand";
    toggle.setAttribute("aria-expanded", String(expanded));
    toggle.setAttribute("aria-controls", detailsId);
    toggle.addEventListener("click", () => toggleOperationTaskDetails(operation.operation_id));
    actions.appendChild(toggle);
  }
  const cancel = makeIconButton("close-tab", "Cancel operation");
  cancel.classList.add("operation-card-cancel");
  cancel.dataset.operationId = operation.operation_id;
  cancel.dataset.operationAction = "cancel";
  cancel.disabled = !operationCanCancel(operation);
  cancel.title =
    operation.status === "cancelling" ? "Cancelling operation..." : "Cancel operation";
  cancel.addEventListener("click", () => cancelOperation(operation.operation_id));
  actions.appendChild(cancel);
  header.appendChild(actions);
  card.appendChild(header);

  card.appendChild(
    makeElement("div", {
      className: "operation-card-meta",
      text: `${operationStatusLabel(operation)} · ${operationDurationLabel(operation)}`,
    }),
  );

  if (operation.status === "failed") {
    card.appendChild(
      makeElement("div", {
        className: "operation-card-error",
        text: operation.error || "Operation failed.",
      }),
    );
  } else {
    card.appendChild(renderOperationCardStageRow(operation));
    card.appendChild(renderCompactOperationProgressBar(operation));
  }

  if (expanded && tasks.length > 0) {
    card.classList.add("operation-card-expanded");
    card.appendChild(renderOperationTaskDetails(operation, tasks));
  }
  if (operation.artifact?.filename) {
    card.appendChild(
      makeElement("div", {
        className: "operation-card-artifact",
        text: operation.artifact.filename,
      }),
    );
  }
  return card;
}

function toggleOperationTaskDetails(operationId) {
  if (operationRegistry.expandedIds.has(operationId)) {
    operationRegistry.expandedIds.delete(operationId);
  } else {
    operationRegistry.expandedIds.add(operationId);
  }
  renderOperationsPanel();
}

function operationTaskDetailsId(operationId) {
  return `operation-task-details-${operationId}`;
}

function renderOperationTaskDetails(operation, tasks) {
  const details = makeElement("section", { className: "operation-card-task-details" });
  details.id = operationTaskDetailsId(operation.operation_id);
  details.setAttribute("aria-label", "Operation tasks");
  const list = makeElement("div", { className: "operation-card-task-list" });
  list.dataset.operationTaskList = operation.operation_id;
  list.setAttribute("role", "list");
  for (const { task, depth } of operationTaskRows(tasks)) {
    list.appendChild(renderOperationTaskRow(task, depth));
  }
  list.addEventListener("scroll", () => {
    operationRegistry.taskScrollPositions.set(operation.operation_id, list.scrollTop);
  });
  details.appendChild(list);
  return details;
}

function operationTaskRows(tasks) {
  const normalized = tasks.filter((task) => task?.task_id);
  const byId = new Map(normalized.map((task) => [task.task_id, task]));
  const children = new Map();
  const roots = [];
  for (const task of normalized) {
    if (!task.parent_task_id || !byId.has(task.parent_task_id)) {
      roots.push(task);
      continue;
    }
    const siblings = children.get(task.parent_task_id) || [];
    siblings.push(task);
    children.set(task.parent_task_id, siblings);
  }
  roots.sort(compareOperationTasks);
  for (const siblings of children.values()) {
    siblings.sort(compareOperationTasks);
  }

  const rows = [];
  const visited = new Set();
  const appendTask = (task, depth) => {
    if (visited.has(task.task_id)) {
      return;
    }
    visited.add(task.task_id);
    rows.push({ task, depth });
    for (const child of children.get(task.task_id) || []) {
      appendTask(child, depth + 1);
    }
  };
  for (const root of roots) {
    appendTask(root, 0);
  }
  for (const task of [...normalized].sort(compareOperationTasks)) {
    appendTask(task, 0);
  }
  return rows;
}

function compareOperationTasks(left, right) {
  const createdDifference = (left.created_at || 0) - (right.created_at || 0);
  if (createdDifference !== 0) {
    return createdDifference;
  }
  return String(left.task_id).localeCompare(String(right.task_id));
}

function renderOperationTaskRow(task, depth) {
  const row = makeElement("div", {
    className: `operation-task-row operation-task-${task.status || "unknown"}`,
  });
  row.setAttribute("role", "listitem");
  row.style.setProperty("--operation-task-depth", String(depth));
  const statusIcon = makeElement("span", {
    className: `operation-task-status-icon operation-task-status-${task.status || "unknown"}`,
    title: operationTaskStatusLabel(task),
  });
  statusIcon.appendChild(
    createIcon(operationTaskStatusIconName(task.status), "operation-task-status-svg"),
  );
  row.appendChild(statusIcon);

  const body = makeElement("div", { className: "operation-task-body" });
  const heading = makeElement("div", { className: "operation-task-heading" });
  heading.appendChild(
    makeElement("div", {
      className: "operation-task-label",
      text: task.label || task.type || "Task",
      title: task.label || task.type || "Task",
    }),
  );
  heading.appendChild(
    makeElement("div", {
      className: "operation-task-duration",
      text: operationDurationLabel(task),
    }),
  );
  body.appendChild(heading);
  body.appendChild(renderOperationTaskMeta(task));
  if (task.progress) {
    body.appendChild(renderOperationTaskStage(task.progress));
    body.appendChild(renderOperationTaskProgressBar(task.progress));
  }
  if (task.error) {
    body.appendChild(
      makeElement("div", { className: "operation-task-error", text: task.error }),
    );
  }
  row.appendChild(body);
  return row;
}

function renderOperationTaskMeta(task) {
  const meta = makeElement("div", { className: "operation-task-meta" });
  const parts = [operationTaskStatusLabel(task)];
  if (task.worker?.worker_id) {
    parts.push(task.worker.worker_id);
  }
  if ((task.max_attempts || 1) > 1) {
    parts.push(`attempt ${task.attempt || 0} / ${task.max_attempts}`);
  }
  meta.appendChild(makeElement("span", { text: parts.join(" · ") }));
  if (task.worker?.pid != null) {
    meta.appendChild(
      makeElement("span", {
        className: "operation-task-pid",
        text: `PID ${task.worker.pid}`,
      }),
    );
  }
  return meta;
}

function renderOperationTaskStage(progress) {
  const row = makeElement("div", { className: "operation-task-stage-row" });
  row.appendChild(
    makeElement("div", {
      className: "operation-task-stage",
      text: progress.stage_label || progress.message || "Working",
      title: progress.message || progress.stage_label || "Working",
    }),
  );
  const count = operationProgressCountText(progress);
  if (count) {
    row.appendChild(
      makeElement("div", { className: "operation-task-progress-count", text: count }),
    );
  }
  return row;
}

function renderOperationTaskProgressBar(progress) {
  const wrapper = makeElement("div", { className: "operation-task-progress" });
  const fraction = operationProgressFraction(progress);
  const bar = makeElement("div", {
    className: `operation-task-progress-bar${fraction == null ? " indeterminate" : ""}`,
  });
  configureProgressBarAccessibility(bar, progress, progress.stage_label || "Task progress");
  if (fraction != null) {
    const fill = makeElement("div", { className: "operation-task-progress-fill" });
    fill.style.width = `${Math.max(0, Math.min(100, fraction * 100))}%`;
    bar.appendChild(fill);
  }
  wrapper.appendChild(bar);
  return wrapper;
}

function operationTaskStatusLabel(task) {
  switch (task?.status) {
    case "queued":
      return "Queued";
    case "running":
      return "Running";
    case "waiting":
      return "Waiting";
    case "retrying":
      return "Retrying";
    case "succeeded":
      return "Complete";
    case "failed":
      return "Failed";
    case "cancelled":
      return "Cancelled";
    default:
      return "Unknown";
  }
}

function operationTaskStatusIconName(status) {
  const icons = {
    queued: "clock",
    running: "activity",
    waiting: "pause",
    retrying: "refresh",
    succeeded: "check",
    failed: "circle-x",
    cancelled: "ban",
  };
  return icons[status] || "operations";
}

function operationStatusLabel(operation) {
  switch (operation.status) {
    case "queued":
      return "Queued";
    case "running":
      return "Running";
    case "cancelling":
      return "Cancelling";
    case "cancelled":
      return "Cancelled";
    case "succeeded":
      return "Complete";
    case "failed":
      return "Failed";
    default:
      return "Unknown";
  }
}

function operationDurationLabel(operation) {
  const start = operation.started_at || operation.created_at;
  if (!start) {
    return "Queued";
  }
  const end = operation.finished_at || Date.now() / 1000;
  return formatOperationDuration(Math.max(0, end - start));
}

function formatOperationDuration(seconds) {
  const totalSeconds = Math.floor(seconds);
  const minutes = Math.floor(totalSeconds / 60);
  const remainingSeconds = totalSeconds % 60;
  return `${String(minutes).padStart(2, "0")}:${String(remainingSeconds).padStart(
    2,
    "0",
  )}`;
}

function renderOperationCardStageRow(operation) {
  const row = makeElement("div", { className: "operation-card-stage-row" });
  row.appendChild(
    makeElement("div", {
      className: "operation-card-stage",
      text: operation.progress?.stage_label || operation.progress?.message || "Waiting",
    }),
  );
  const count = operationProgressCountText(operation.progress);
  if (count) {
    row.appendChild(
      makeElement("div", {
        className: "operation-card-progress-count",
        text: count,
      }),
    );
  }
  return row;
}

function renderCompactOperationProgressBar(operation) {
  const progress = operation.progress;
  const wrapper = makeElement("div", { className: "operation-card-progress" });
  const fraction = operationProgressFraction(progress);
  const bar = makeElement("div", {
    className: `operation-card-progress-bar${fraction == null ? " indeterminate" : ""}`,
  });
  configureProgressBarAccessibility(
    bar,
    progress,
    progress?.stage_label || "Operation progress",
  );
  if (fraction != null) {
    const fill = makeElement("div", {
      className: "operation-card-progress-fill",
    });
    fill.style.width = `${Math.max(0, Math.min(100, fraction * 100))}%`;
    bar.appendChild(fill);
  }
  wrapper.appendChild(bar);
  return wrapper;
}

function configureProgressBarAccessibility(bar, progress, label) {
  bar.setAttribute("role", "progressbar");
  bar.setAttribute("aria-label", label);
  if (!progress) {
    return;
  }
  const completed = progress.stage_completed ?? progress.overall_completed;
  const total = progress.stage_total ?? progress.overall_total;
  if (typeof completed !== "number" || typeof total !== "number" || total <= 0) {
    return;
  }
  bar.setAttribute("aria-valuemin", "0");
  bar.setAttribute("aria-valuenow", String(completed));
  bar.setAttribute("aria-valuemax", String(total));
}

function operationProgressCountText(progress) {
  if (!progress) {
    return "";
  }
  const completed = progress.stage_completed ?? progress.overall_completed;
  const total = progress.stage_total ?? progress.overall_total;
  if (typeof completed !== "number" || typeof total !== "number") {
    return "";
  }
  return `${completed} / ${total}`;
}

function cancelOperation(operationId) {
  requestOperationCancel(operationId)
    .then((operation) => updateOperationSnapshot(operation))
    .catch(showError);
}

function operationCanCancel(operation) {
  return ["queued", "running"].includes(operation?.status);
}

function renderTree() {
  state.assetTreeKeys = {};
  state.projectFileTreeKeys = {};
  elements.structurePanel.replaceChildren();
  const actions = makeElement("div", {
    className: "main-section-actions structure-actions",
  });
  const expandButton = makeElement("button", {
    className: "action-button secondary",
    text: "Expand all",
  });
  expandButton.type = "button";
  expandButton.addEventListener("click", expandAllTreeNodes);
  const collapseButton = makeElement("button", {
    className: "action-button secondary",
    text: "Collapse all",
  });
  collapseButton.type = "button";
  collapseButton.addEventListener("click", collapseAllTreeNodes);
  actions.appendChild(expandButton);
  actions.appendChild(collapseButton);
  elements.structurePanel.appendChild(makeMainSectionHeading("Structure", actions));

  const content = makeElement("div", {
    className: "main-section-content structure-content",
  });
  const tree = makeElement("ul", { className: "tree-list" });
  tree.appendChild(renderTreeNode(state.tree, "", { libraryId: null }));
  content.appendChild(tree);
  elements.structurePanel.appendChild(content);
  attachPanelScroller("structure", content);
}

function makeMainSectionHeading(title, actions = null) {
  const heading = makeElement("header", { className: "main-section-heading" });
  heading.appendChild(
    makeElement("h2", {
      className: "main-section-title",
      text: title,
    }),
  );
  if (actions) {
    heading.classList.add("with-actions");
    heading.appendChild(actions);
  }
  return heading;
}

function renderTreeNode(node, parentKey = "", context = { libraryId: null }) {
  const nodeKey = treeNodeKey(node, parentKey);
  const childContext = {
    ...context,
    libraryId: node.kind === "library" ? node.id : context.libraryId,
  };
  const item = makeElement("li", { className: "tree-node" });
  const row = makeElement("div", { className: "tree-row" });
  row.dataset.treeNodeKey = nodeKey;
  const button = makeElement("button", { className: "tree-button" });
  button.type = "button";
  button.title = node.title || node.id;
  row.classList.toggle("selected", nodeKey === state.selectedTreeNodeKey);

  const marker = makeElement("span", {
    className: "tree-marker",
    text: node.children && node.children.length > 0 ? "-" : "",
  });
  button.appendChild(marker);
  button.appendChild(createTreeIcon(node));
  button.appendChild(makeElement("span", { text: node.title || node.id }));
  row.appendChild(button);
  item.appendChild(row);
  registerTreeNode(node, nodeKey, childContext);
  const asset = assetFromTreeNode(node);
  if (asset) {
    setupAssetDragSource(button, asset);
  }
  row.addEventListener("contextmenu", (event) => {
    event.preventDefault();
    event.stopPropagation();
    openStructureContextMenu(node, childContext, nodeKey, event.clientX, event.clientY);
  });

  if (node.children && node.children.length > 0) {
    const children = makeElement("ul");
    for (const child of node.children) {
      children.appendChild(renderTreeNode(child, nodeKey, childContext));
    }
    const collapsed = isCollapsedTreeNode(node, nodeKey);
    children.hidden = collapsed;
    marker.textContent = collapsed ? "+" : "-";
    item.appendChild(children);
    const toggle = () => {
      const hidden = children.hidden;
      children.hidden = !hidden;
      marker.textContent = hidden ? "-" : "+";
      state.selectedTreeNodeKey = nodeKey;
      state.treeExpansion[nodeKey] = hidden;
      saveTreeExpansion();
      renderTree();
    };
    marker.addEventListener("click", (event) => {
      event.stopPropagation();
      toggle();
    });
    button.addEventListener("click", () => {
      if (node.asset_ref || node.config_ref) {
        openTreeNode(node, childContext).catch(showError);
        renderTree();
        return;
      }
      toggle();
    });
  } else {
    button.addEventListener("click", () => {
      openTreeNode(node, childContext).catch(showError);
      renderTree();
    });
  }

  return item;
}

function registerTreeNode(node, nodeKey, context) {
  if (node.asset_ref) {
    state.assetTreeKeys[assetRefKey(node.asset_ref)] = nodeKey;
  } else if (node.config_ref && node.config_ref.scope === "config-file") {
    state.projectFileTreeKeys[projectFileKey(node.config_ref)] = nodeKey;
  }
}

function isInitiallyCollapsedTreeNode(node) {
  return node.kind === "asset-type" || node.kind === "project-definition-type";
}

function isCollapsedTreeNode(node, nodeKey) {
  if (Object.hasOwn(state.treeExpansion, nodeKey)) {
    return !state.treeExpansion[nodeKey];
  }
  return isInitiallyCollapsedTreeNode(node);
}

function treeNodeKey(node, parentKey) {
  return `${parentKey}/${node.kind}:${node.id}`;
}

function assetFromTreeNode(node) {
  if (!node.asset_ref) {
    return null;
  }
  return assetFromRef(node.asset_ref, {
    source_filename: node.source_filename,
    source_location: node.source_location,
    structural_parent: node.structural_parent,
    capabilities: node.capabilities,
    tags: node.tags || [],
  });
}

function openStructureContextMenu(node, context, nodeKey, x, y) {
  const actions = structureContextMenuActions(node, context);
  if (actions.length === 0) {
    closeStructureContextMenu();
    return;
  }
  state.selectedTreeNodeKey = nodeKey;
  state.structureContextMenu = { x, y, actions };
  updateStructureTreeSelection();
  renderStructureContextMenu();
}

function updateStructureTreeSelection() {
  elements.structurePanel.querySelectorAll(".tree-row.selected").forEach((row) => {
    row.classList.remove("selected");
  });
  if (!state.selectedTreeNodeKey) {
    return;
  }
  const selectedRow = elements.structurePanel.querySelector(
    `.tree-row[data-tree-node-key="${CSS.escape(state.selectedTreeNodeKey)}"]`,
  );
  if (selectedRow) {
    selectedRow.classList.add("selected");
  }
}

function structureContextMenuActions(node, context) {
  const assetType = node.asset_type || (node.kind === "asset-type" ? node.id : null);
  if (node.kind === "asset-type" && allAssetTypes.includes(assetType)) {
    return [
      {
        label: `New ${assetType}`,
        run: () => openAssetCreateCopyModal(newAssetActionFromCategory(node, context)),
      },
    ];
  }
  const asset = assetFromTreeNode(node);
  if (!asset) {
    return [];
  }
  if (asset.asset_type === "set") {
    return [
      {
        label: "New set",
        run: () => openAssetCreateCopyModal(newAssetActionFromAsset(asset, "set")),
      },
      {
        label: "Copy set",
        run: () => openAssetCreateCopyModal(copyAssetAction(asset)),
      },
      {
        label: "Add manual",
        run: () =>
          openAssetCreateCopyModal(setContainedAssetAction(asset, "manual")),
      },
      {
        label: "Add document",
        run: () =>
          openAssetCreateCopyModal(setContainedAssetAction(asset, "document")),
      },
    ];
  }
  return [
    {
      label: `New ${asset.asset_type}`,
      run: () => openAssetCreateCopyModal(newAssetActionFromAsset(asset)),
    },
    {
      label: `Copy ${asset.asset_type}`,
      run: () => openAssetCreateCopyModal(copyAssetAction(asset)),
    },
  ];
}

function newAssetActionFromCategory(node, context) {
  const owner = entityOwnerRef(node.owner) || categoryOwnerFromContext(node, context);
  return {
    mode: "create",
    assetType: node.asset_type || node.id,
    owner,
    structuralParent: node.structural_parent || ownerEntityRef(owner),
  };
}

function newAssetActionFromAsset(asset, forcedType = null) {
  const owner = asset.asset_ref.owner;
  return {
    mode: "create",
    assetType: forcedType || asset.asset_type,
    owner,
    structuralParent: asset.structural_parent || ownerEntityRef(owner),
  };
}

function copyAssetAction(asset) {
  return {
    mode: "copy",
    assetType: asset.asset_type,
    owner: asset.asset_ref.owner,
    structuralParent: asset.structural_parent || ownerEntityRef(asset.asset_ref.owner),
    sourceAsset: asset,
  };
}

function setContainedAssetAction(setAsset, assetType) {
  return {
    mode: "create",
    assetType,
    owner: setAsset.asset_ref.owner,
    structuralParent: { type: "asset", asset_ref: setAsset.asset_ref },
  };
}

function categoryOwnerFromContext(node, context) {
  if (context.libraryId) {
    return { type: "library", id: context.libraryId };
  }
  return { type: "project", id: state.project.id };
}

function entityOwnerRef(entity) {
  if (!entity) {
    return null;
  }
  if (entity.type === "project" || entity.type === "library") {
    return { type: entity.type, id: entity.id };
  }
  return entity.asset_ref?.owner || null;
}

function ownerEntityRef(owner) {
  return owner ? { type: owner.type, id: owner.id } : null;
}

function renderStructureContextMenu() {
  closeStructureContextMenuElement();
  const menuState = state.structureContextMenu;
  if (!menuState) {
    return;
  }
  const menu = makeElement("div", {
    className: "editor-tab-context-menu structure-context-menu",
  });
  menu.setAttribute("role", "menu");
  menu.addEventListener("click", (event) => event.stopPropagation());
  menu.addEventListener("contextmenu", (event) => event.preventDefault());
  for (const action of menuState.actions) {
    const button = makeElement("button", {
      className: "editor-tab-context-menu-item structure-context-menu-item",
      text: action.label,
    });
    button.type = "button";
    button.setAttribute("role", "menuitem");
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      closeStructureContextMenu();
      action.run();
    });
    menu.appendChild(button);
  }
  document.body.appendChild(menu);
  state.structureContextMenuElement = menu;
  positionEditorTabContextMenu(menu, menuState.x, menuState.y);
}

function closeStructureContextMenu() {
  state.structureContextMenu = null;
  closeStructureContextMenuElement();
}

function closeStructureContextMenuElement() {
  if (state.structureContextMenuElement) {
    state.structureContextMenuElement.remove();
    state.structureContextMenuElement = null;
  }
}

function assetDragPayload(asset) {
  const normalized = assetFromRef(asset.asset_ref || asset, asset);
  return {
    asset_ref: normalized.asset_ref,
    owner_type: normalized.owner_type,
    owner_id: normalized.owner_id,
    library_id: normalized.library_id,
    project_id: normalized.project_id,
    asset_type: normalized.asset_type,
    asset_id: normalized.asset_id,
    source_filename: normalized.source_filename || null,
    source_location: normalized.source_location || null,
    structural_parent: normalized.structural_parent || null,
    capabilities: normalized.capabilities || null,
    tags: normalized.tags || [],
  };
}

function setupAssetDragSource(element, asset) {
  if (!asset?.asset_ref) {
    return;
  }
  element.draggable = true;
  element.classList.add("asset-drag-source");
  element.addEventListener("dragstart", (event) => {
    const payload = assetDragPayload(asset);
    state.activeDragAsset = payload;
    event.dataTransfer.effectAllowed = "copy";
    event.dataTransfer.setData(assetDragMimeType, JSON.stringify(payload));
    event.dataTransfer.setData(
      "text/plain",
      `${payload.asset_type}:${payload.asset_id}`,
    );
    element.classList.add("dragging");
  });
  element.addEventListener("dragend", () => {
    element.classList.remove("dragging");
    state.activeDragAsset = null;
  });
}

function assetDropPayload(event) {
  const raw = event.dataTransfer?.getData(assetDragMimeType);
  if (!raw) {
    return state.activeDragAsset;
  }
  try {
    const payload = JSON.parse(raw);
    if (!payload.asset_ref || !payload.asset_type || !payload.asset_id) {
      return null;
    }
    return assetDragPayload(assetFromRef(payload.asset_ref, payload));
  } catch (_error) {
    return state.activeDragAsset;
  }
}

function eventHasAssetDrag(event) {
  return (
    Boolean(state.activeDragAsset) ||
    Array.from(event.dataTransfer?.types || []).includes(assetDragMimeType)
  );
}

function assetDropAccepted(event, acceptedTypes) {
  const payload = assetDropPayload(event);
  return Boolean(payload && acceptedTypes.includes(payload.asset_type));
}

function setupAssetDropTarget(element, acceptedTypes, onDrop, options = {}) {
  const leaveTarget = () => {
    element.classList.remove("drag-over", "drag-rejected");
  };
  const payloadAccepted = (payload) =>
    Boolean(
      payload &&
        acceptedTypes.includes(payload.asset_type) &&
        (!options.acceptsPayload || options.acceptsPayload(payload)),
    );
  element.addEventListener("dragenter", (event) => {
    if (!eventHasAssetDrag(event)) {
      return;
    }
    const accepted = payloadAccepted(assetDropPayload(event));
    element.classList.toggle("drag-over", accepted);
    element.classList.toggle("drag-rejected", !accepted);
  });
  element.addEventListener("dragover", (event) => {
    if (!eventHasAssetDrag(event)) {
      return;
    }
    const accepted = payloadAccepted(assetDropPayload(event));
    if (accepted) {
      event.preventDefault();
      event.dataTransfer.dropEffect = "copy";
    } else {
      event.dataTransfer.dropEffect = "none";
    }
    element.classList.toggle("drag-over", accepted);
    element.classList.toggle("drag-rejected", !accepted);
  });
  element.addEventListener("dragleave", (event) => {
    if (!element.contains(event.relatedTarget)) {
      leaveTarget();
    }
  });
  element.addEventListener("drop", (event) => {
    const payload = assetDropPayload(event);
    leaveTarget();
    if (!payloadAccepted(payload)) {
      return;
    }
    event.preventDefault();
    if (options.stopPropagation) {
      event.stopPropagation();
    }
    onDrop(payload);
  });
}

function expandAllTreeNodes() {
  setAllTreeExpansion(true);
}

function collapseAllTreeNodes() {
  setAllTreeExpansion(false);
}

function setAllTreeExpansion(expanded) {
  state.treeExpansion = {};
  collectExpandableTreeNodes(state.tree, "", state.treeExpansion, expanded);
  saveTreeExpansion();
  renderTree();
}

function collectExpandableTreeNodes(node, parentKey, expansion, expanded) {
  const nodeKey = treeNodeKey(node, parentKey);
  if (node.children && node.children.length > 0) {
    expansion[nodeKey] = expanded;
    for (const child of node.children) {
      collectExpandableTreeNodes(child, nodeKey, expansion, expanded);
    }
  }
}

async function openTreeNode(node, context) {
  if (node.asset_ref) {
    const asset =
      findKnownAsset(node.asset_ref) ||
      assetFromRef(node.asset_ref, {
        source_filename: node.source_filename,
        source_location: node.source_location,
        capabilities: node.capabilities,
        tags: node.tags || [],
      });
    await openAsset(asset);
    return;
  }
  if (node.config_ref && node.config_ref.scope === "config-file") {
    await openProjectFile(node.config_ref, node.title || node.id);
  }
}

function fillFilters() {
  elements.libraryFilter.replaceChildren();
  elements.libraryFilter.appendChild(new Option("All owners", ""));
  if (state.project?.id) {
    elements.libraryFilter.appendChild(
      new Option(`Project: ${state.project.id}`, `project:${state.project.id}`),
    );
  }
  for (const library of state.project.libraries) {
    elements.libraryFilter.appendChild(
      new Option(`Library: ${library.id}`, `library:${library.id}`),
    );
  }

  elements.assetTypeFilter.replaceChildren();
  elements.assetTypeFilter.appendChild(new Option("All item types", ""));
  for (const assetType of browserItemTypes) {
    elements.assetTypeFilter.appendChild(new Option(titleCase(assetType), assetType));
  }
}

async function loadBrowserItems(options = {}) {
  const preserveScroll = options.preserveScroll !== false;
  const scrollSnapshot = preserveScroll ? captureMainPanelScroll() : null;
  if (preserveScroll) {
    rememberMainPanelScroll(scrollSnapshot);
  }
  saveAssetFilters();
  renderAssetFilterChips();
  state.assetsLoading = true;
  state.assetsError = null;
  renderAssets();
  if (preserveScroll) {
    restoreMainPanelScroll(scrollSnapshot);
  }
  const params = new URLSearchParams();
  const ownerFilter = parseOwnerFilterValue(elements.libraryFilter.value);
  if (ownerFilter) {
    params.append("owner_type", ownerFilter.ownerType);
    params.append("owner_id", ownerFilter.ownerId);
  }
  if (elements.assetTypeFilter.value) {
    params.append("asset_type", elements.assetTypeFilter.value);
  }
  for (const tag of elements.tagFilter.value.split(/[,\s]+/).filter(Boolean)) {
    params.append("tag", tag);
  }

  const suffix = params.toString() ? `?${params.toString()}` : "";
  try {
    const payload = await loadJson(`/api/browser/items${suffix}`);
    state.assets = payload.items.map(browserItemFromResponse);
  } catch (error) {
    state.assets = [];
    state.assetsError = error.message;
  } finally {
    state.assetsLoading = false;
    renderAssets();
    if (preserveScroll) {
      rememberMainPanelScroll(scrollSnapshot);
      restoreMainPanelScroll(scrollSnapshot);
    }
  }
}

async function loadAllBrowserItems() {
  try {
    const payload = await loadJson("/api/browser/items");
    state.allBrowserItems = payload.items.map(browserItemFromResponse);
  } catch (_error) {
    state.allBrowserItems = [];
  }
}

function browserItemFromResponse(item) {
  if (item.item_type === "config-file") {
    return { ...item, item_type: "config-file" };
  }
  return assetFromRef(item.asset_ref || item, {
    ...item,
    item_type: "asset",
  });
}

function parseOwnerFilterValue(value) {
  if (!value) {
    return null;
  }
  const separator = value.indexOf(":");
  if (separator === -1) {
    return { ownerType: "library", ownerId: value };
  }
  return {
    ownerType: value.slice(0, separator),
    ownerId: value.slice(separator + 1),
  };
}

function ownerFilterValueForAsset(asset) {
  return `${asset.owner_type}:${
    asset.owner_id || asset.library_id || asset.project_id
  }`;
}

function ownerFilterValueForConfigFile(_fileRef) {
  return state.project?.id ? `project:${state.project.id}` : "";
}

function saveAssetFilters() {
  localStorage.setItem(
    assetFiltersStorageKey,
    JSON.stringify({
      owner: elements.libraryFilter.value,
      assetType: elements.assetTypeFilter.value,
      tags: elements.tagFilter.value,
    }),
  );
}

function renderAssetFilterChips() {
  elements.activeAssetFilters.replaceChildren();
  const filters = activeAssetFilters();
  if (filters.length === 0) {
    elements.activeAssetFilters.hidden = true;
    return;
  }
  elements.activeAssetFilters.hidden = false;
  for (const filter of filters) {
    const chip = makeElement("button", {
      className: "filter-chip",
      text: `${filter.label}: ${filter.value}`,
    });
    chip.type = "button";
    chip.addEventListener("click", () => {
      filter.remove();
      loadBrowserItems().catch(showError);
    });
    elements.activeAssetFilters.appendChild(chip);
  }
}

function activeAssetFilters() {
  const filters = [];
  if (elements.libraryFilter.value) {
    filters.push({
      label: "Owner",
      value: ownerFilterLabel(elements.libraryFilter.value),
      remove: () => {
        elements.libraryFilter.value = "";
      },
    });
  }
  if (elements.assetTypeFilter.value) {
    filters.push({
      label: "Type",
      value: titleCase(elements.assetTypeFilter.value),
      remove: () => {
        elements.assetTypeFilter.value = "";
      },
    });
  }
  for (const tag of elements.tagFilter.value.split(/[,\s]+/).filter(Boolean)) {
    filters.push({
      label: "Tag",
      value: tag,
      remove: () => removeTagFilter(tag),
    });
  }
  return filters;
}

function ownerFilterLabel(value) {
  const filter = parseOwnerFilterValue(value);
  if (!filter) {
    return "";
  }
  return `${titleCase(filter.ownerType)}: ${filter.ownerId}`;
}

function removeTagFilter(tag) {
  elements.tagFilter.value = elements.tagFilter.value
    .split(/[,\s]+/)
    .filter((item) => item && item !== tag)
    .join(" ");
}

function restoreAssetFilters() {
  const value = localStorage.getItem(assetFiltersStorageKey);
  if (!value) {
    return;
  }
  try {
    const filters = JSON.parse(value);
    const owner = filters.owner || filters.library || "";
    elements.libraryFilter.value = normalizeOwnerFilterValue(owner);
    elements.assetTypeFilter.value = filters.assetType || "";
    elements.tagFilter.value = filters.tags || "";
    renderAssetFilterChips();
  } catch (_error) {
    localStorage.removeItem(assetFiltersStorageKey);
  }
}

function clearAssetFilters() {
  elements.libraryFilter.value = "";
  elements.assetTypeFilter.value = "";
  elements.tagFilter.value = "";
  loadBrowserItems().catch(showError);
}

function normalizeOwnerFilterValue(value) {
  if (!value) {
    return "";
  }
  if (value.includes(":")) {
    return value;
  }
  return `library:${value}`;
}

function applyAssetPreviewHeight(value, options = {}) {
  const parsed = Number.parseInt(value, 10);
  const height = Math.min(
    maxAssetPreviewHeight,
    Math.max(
      minAssetPreviewHeight,
      Number.isFinite(parsed) ? parsed : defaultAssetPreviewHeight,
    ),
  );
  const previousHeight =
    Number.parseInt(localStorage.getItem(assetPreviewHeightStorageKey), 10) ||
    defaultAssetPreviewHeight;
  document.documentElement.style.setProperty("--asset-preview-height", `${height}px`);
  elements.assetPreviewHeight.value = String(height);
  localStorage.setItem(assetPreviewHeightStorageKey, String(height));
  if (options.refreshPreviews && previousHeight !== height) {
    refreshPreviewCacheVariant();
  }
}

function restoreAssetPreviewHeight() {
  applyAssetPreviewHeight(
    localStorage.getItem(assetPreviewHeightStorageKey) || String(defaultAssetPreviewHeight),
  );
}

function applyPreviewRenderScale(value, options = {}) {
  const selected = ["auto", "1", "2"].includes(value) ? value : "auto";
  const previous = localStorage.getItem(previewRenderScaleStorageKey) || "auto";
  elements.previewRenderScale.value = selected;
  localStorage.setItem(previewRenderScaleStorageKey, selected);
  if (options.refreshPreviews && previous !== selected) {
    refreshPreviewCacheVariant();
  }
}

function restorePreviewRenderScale() {
  applyPreviewRenderScale(
    localStorage.getItem(previewRenderScaleStorageKey) || "auto",
  );
}

function applyBrickGeometryPreviewColor(value, options = {}) {
  const selected = normalizeHexColor(value) || defaultBrickGeometryPreviewColor;
  const previous =
    localStorage.getItem(brickGeometryPreviewColorStorageKey) ||
    defaultBrickGeometryPreviewColor;
  elements.brickGeometryPreviewColor.value = selected;
  localStorage.setItem(brickGeometryPreviewColorStorageKey, selected);
  if (options.refreshPreviews && previous.toLowerCase() !== selected.toLowerCase()) {
    refreshPreviewCacheVariant();
  }
}

function restoreBrickGeometryPreviewColor() {
  applyBrickGeometryPreviewColor(
    localStorage.getItem(brickGeometryPreviewColorStorageKey) ||
      defaultBrickGeometryPreviewColor,
  );
}

function brickGeometryPreviewColor() {
  return (
    normalizeHexColor(elements.brickGeometryPreviewColor.value) ||
    defaultBrickGeometryPreviewColor
  );
}

function applyGeneratedObjectSize(value, options = {}) {
  const parsed = Number.parseFloat(value);
  const size = Math.min(
    maxGeneratedObjectSize,
    Math.max(
      minGeneratedObjectSize,
      Number.isFinite(parsed) ? parsed : defaultGeneratedObjectSize,
    ),
  );
  const previous =
    Number.parseFloat(localStorage.getItem(generatedObjectSizeStorageKey)) ||
    defaultGeneratedObjectSize;
  elements.generatedObjectSize.value = String(size);
  localStorage.setItem(generatedObjectSizeStorageKey, String(size));
  if (options.refreshPreviews && previous !== size) {
    renderEditor();
    refreshPreviewCacheVariant();
  }
}

function restoreGeneratedObjectSize() {
  applyGeneratedObjectSize(
    localStorage.getItem(generatedObjectSizeStorageKey) ||
      String(defaultGeneratedObjectSize),
  );
}

function generatedObjectSize() {
  const parsed = Number.parseFloat(elements.generatedObjectSize.value);
  return Number.isFinite(parsed) ? parsed : defaultGeneratedObjectSize;
}

function applyPreviewViewControlsEnabled(enabled, options = {}) {
  const selected = Boolean(enabled);
  const previous = localStorage.getItem(previewViewControlsStorageKey) !== "false";
  elements.previewViewControls.checked = selected;
  localStorage.setItem(previewViewControlsStorageKey, selected ? "true" : "false");
  if (options.refreshPreviews && previous !== selected) {
    renderEditor();
    refreshPreviewCacheVariant();
  }
}

function restorePreviewViewControlsEnabled() {
  applyPreviewViewControlsEnabled(
    localStorage.getItem(previewViewControlsStorageKey) !== "false",
  );
}

function bamsAutoRefreshEnabled() {
  return localStorage.getItem(bamsAutoRefreshStorageKey) === "true";
}

function setBamsAutoRefreshEnabled(enabled) {
  localStorage.setItem(bamsAutoRefreshStorageKey, enabled ? "true" : "false");
}

function normalizeHexColor(value) {
  if (typeof value !== "string") {
    return null;
  }
  const match = /^#([0-9a-fA-F]{6})$/.exec(value.trim());
  return match ? `#${match[1].toUpperCase()}` : null;
}

function normalizeRgbHexColor(value) {
  if (typeof value !== "string") {
    return null;
  }
  const match = /^#([0-9a-fA-F]{6})(?:[0-9a-fA-F]{2})?$/.exec(value.trim());
  return match ? `#${match[1].toUpperCase()}` : null;
}

function refreshPreviewCacheVariant() {
  elements.previewCacheWarning.hidden = false;
  resetPreviewQueue();
  resetBamsStepPreviewQueue();
  renderEditor();
  refreshAllAssetPreviews();
  enqueueVisibleAssetPreviews();
  refreshAllBamsStepPreviews();
}

function restoreImageUrlSeed() {
  const stored = localStorage.getItem(imageUrlSeedStorageKey);
  state.imageUrlSeed = stored || newImageUrlSeed();
  localStorage.setItem(imageUrlSeedStorageKey, state.imageUrlSeed);
}

function newImageUrlSeed() {
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function previewImageUrl(url) {
  if (!url) {
    return url;
  }
  const separator = url.includes("?") ? "&" : "?";
  return `${url}${separator}preview_seed=${encodeURIComponent(state.imageUrlSeed || "")}`;
}

function refreshPreviewImageSeed() {
  state.imageUrlSeed = newImageUrlSeed();
  localStorage.setItem(imageUrlSeedStorageKey, state.imageUrlSeed);
  state.previewGeneration += 1;
  state.bamsStepPreviewGeneration += 1;
  state.documentPreviewGeneration += 1;
  renderEditor();
  refreshAllAssetPreviews();
  enqueueVisibleAssetPreviews();
  refreshAllBamsStepPreviews();
  elements.cacheClearStatus.textContent = "Preview image URLs refreshed.";
}

async function clearPreviewCache() {
  elements.clearPreviewCache.disabled = true;
  elements.cacheClearStatus.textContent = "Clearing preview cache...";
  try {
    const result = await sendJson("/api/cache/previews/clear", {});
    resetAllPreviewStates();
    renderEditor();
    refreshAllAssetPreviews();
    enqueueVisibleAssetPreviews();
    refreshAllBamsStepPreviews();
    elements.cacheClearStatus.textContent = `Cleared ${result.deleted_preview_files ?? result.deleted_files} preview files.`;
  } catch (error) {
    elements.cacheClearStatus.textContent = `Could not clear preview cache: ${error.message}`;
  } finally {
    elements.clearPreviewCache.disabled = false;
  }
}

async function clearAllCaches() {
  elements.clearAllCaches.disabled = true;
  elements.cacheClearStatus.textContent = "Clearing all caches...";
  try {
    const result = await sendJson("/api/cache/all/clear", {});
    resetAllPreviewStates();
    renderEditor();
    refreshAllAssetPreviews();
    enqueueVisibleAssetPreviews();
    refreshAllBamsStepPreviews();
    elements.cacheClearStatus.textContent = `Cleared ${result.deleted_files} cache files.`;
  } catch (error) {
    elements.cacheClearStatus.textContent = `Could not clear all caches: ${error.message}`;
  } finally {
    elements.clearAllCaches.disabled = false;
  }
}

function saveTreeExpansion() {
  localStorage.setItem(treeExpansionStorageKey, JSON.stringify(state.treeExpansion));
}

function restoreTreeExpansion() {
  const value = localStorage.getItem(treeExpansionStorageKey);
  if (!value) {
    return;
  }
  try {
    state.treeExpansion = JSON.parse(value);
  } catch (_error) {
    localStorage.removeItem(treeExpansionStorageKey);
    state.treeExpansion = {};
  }
}

function saveEditorWorkspace() {
  if (state.restoringWorkspace) {
    return;
  }
  localStorage.setItem(
    editorWorkspaceStorageKey,
    JSON.stringify({
      activeTabId: state.activeTabId,
      tabs: state.openTabs.map(editorWorkspaceTab),
    }),
  );
}

function editorWorkspaceTab(tab) {
  if (tab.scope === "tag-cloud") {
    return { scope: "tag-cloud" };
  }
  if (tab.scope === "config-file") {
    return {
      scope: "config-file",
      title: tab.title,
      primary_view: tab.primaryView || defaultPrimaryViewForTab(tab),
      config_ref: tab.fileRef,
      content: tab.dirty ? tab.content : null,
    };
  }
  return {
    scope: "asset",
    primary_view: tab.primaryView || defaultPrimaryViewForTab(tab),
    preview_mode: tab.companionState?.previewMode || null,
    preview_view: tab.companionState?.previewView || null,
    generated_object_shape: tab.companionState?.generatedObjectShape || null,
    asset_ref: tab.asset.asset_ref,
    source_filename: tab.asset.source_filename || tab.sourceFilename,
    source_location: tab.asset.source_location || tab.sourceLocation || null,
    structural_parent: tab.asset.structural_parent || null,
    capabilities: tab.asset.capabilities || tab.capabilities || null,
    tags: tab.tagDraft || tab.asset.tags || [],
    content: tab.dirty ? tab.content : null,
    source_path_draft: isSourcePathDirty(tab) ? sourcePathDraftName(tab) : null,
    asset_id_draft: isAssetIdDirty(tab) ? assetIdDraft(tab) : null,
  };
}

async function restoreEditorWorkspace() {
  const value = localStorage.getItem(editorWorkspaceStorageKey);
  if (!value) {
    return;
  }
  let workspace;
  try {
    workspace = JSON.parse(value);
  } catch (_error) {
    localStorage.removeItem(editorWorkspaceStorageKey);
    return;
  }
  if (!Array.isArray(workspace.tabs)) {
    return;
  }

  state.restoringWorkspace = true;
  try {
    for (const tab of workspace.tabs) {
      if (tab.scope === "asset" && tab.asset_ref) {
        await restoreAssetTab(
          tab.asset_ref,
          tab.primary_view,
          {
            preview_mode: tab.preview_mode,
            preview_view: tab.preview_view,
            generated_object_shape: tab.generated_object_shape,
            source_filename: tab.source_filename,
            source_location: tab.source_location,
            structural_parent: tab.structural_parent,
            capabilities: tab.capabilities,
            tags: tab.tags || [],
            content: tab.content,
            source_path_draft: tab.source_path_draft,
            asset_id_draft: tab.asset_id_draft,
          },
        );
      } else if (
        (tab.scope === "config-file" && tab.config_ref) ||
        (tab.scope === "project-file" && tab.file_ref)
      ) {
        await restoreProjectFileTab(
          tab.config_ref || tab.file_ref,
          tab.title,
          tab.primary_view,
          { content: tab.content },
        );
      } else if (tab.scope === "tag-cloud") {
        restoreTagCloudTab();
      }
    }
    const activeTab = state.openTabs.find(
      (tab) => tab.tabId === workspace.activeTabId,
    );
    state.activeTabId =
      activeTab?.tabId || state.openTabs[state.openTabs.length - 1]?.tabId || null;
  } finally {
    state.restoringWorkspace = false;
  }
  syncAndRenderSelection();
  renderEditor();
  saveEditorWorkspace();
}

function renderAssets() {
  elements.assetList.replaceChildren();
  if (state.assetsLoading && state.assets.length === 0) {
    elements.assetList.appendChild(
      makeElement("p", { className: "status-line", text: "Loading assets..." }),
    );
    return;
  }
  if (state.assetsError) {
    elements.assetList.appendChild(
      makeElement("p", { className: "error-line", text: state.assetsError }),
    );
    return;
  }
  if (state.assets.length === 0) {
    elements.assetList.appendChild(
      makeElement("p", { className: "status-line", text: "No matching items." }),
    );
    return;
  }

  for (const item of state.assets) {
    const card = makeElement("button", { className: "asset-card" });
    card.type = "button";
    card.dataset.browserItemKey = browserItemKey(item);
    card.classList.toggle(
      "selected",
      browserItemKey(item) === state.selectedBrowserItemKey,
    );
    if (isBrowserAsset(item)) {
      card.dataset.assetKey = assetKey(item);
      setupAssetDragSource(card, item);
      card.setAttribute(
        "aria-label",
        `${item.asset_id}, ${assetOwnerLabel(item)} ${item.asset_type}`,
      );
    } else {
      card.setAttribute("aria-label", `${item.title || item.id}, ${item.kind}`);
    }
    const previewSupported = isBrowserAsset(item) && assetCardPreviewSupported(item);
    card.classList.toggle("no-preview", !previewSupported);
    let preview = null;
    if (previewSupported) {
      preview = makeElement("div", { className: "asset-card-preview" });
      preview.dataset.previewAssetKey = assetKey(item);
      card.appendChild(preview);
    }

    const title = makeElement("strong", { className: "asset-card-title" });
    title.appendChild(createIcon(browserItemIconName(item), "asset-card-icon"));
    title.appendChild(makeElement("span", { text: browserItemTitle(item) }));
    card.appendChild(title);

    const details = makeElement("dl", { className: "asset-card-details" });
    if (isBrowserAsset(item)) {
      addDetail(details, "Owner", assetOwnerLabel(item));
      addDetail(details, "Asset type", item.asset_type);
      addDetail(details, "Source file", item.source_filename || "-");
      addDetail(details, "Tags", item.tags.join(", ") || "-");
    } else {
      addDetail(details, "Owner", item.project_id || state.project?.id || "project");
      addDetail(details, "Config type", item.kind);
      addDetail(details, "Source file", item.source_filename || "-");
    }
    card.appendChild(details);

    card.addEventListener("mouseenter", (event) => showAssetDetails(details, event));
    card.addEventListener("mousemove", (event) => showAssetDetails(details, event));
    card.addEventListener("focus", () => showAssetDetails(details, null, card));
    card.addEventListener("mouseleave", () => scheduleHideAssetDetails(details));
    card.addEventListener("blur", () => hideAssetDetails(details));
    card.addEventListener("click", () => {
      if (isBrowserAsset(item)) {
        openAsset(item).catch(showError);
      } else {
        openProjectFile(item.config_ref, item.title || item.id).catch(showError);
      }
    });
    elements.assetList.appendChild(card);
    if (preview && isBrowserAsset(item)) {
      initializeAssetPreview(item, preview);
    }
  }
}

function browserItemKey(item) {
  if (isBrowserAsset(item)) {
    return `asset:${assetKey(item)}`;
  }
  if (item?.config_ref) {
    return `config:${projectFileKey(item.config_ref)}`;
  }
  return "";
}

function browserItemTitle(item) {
  if (isBrowserAsset(item)) {
    return item.asset_id;
  }
  return item.title || item.id || item.source_filename || "config";
}

function browserItemIconName(item) {
  if (isBrowserAsset(item)) {
    return assetIconName(item.asset_type);
  }
  return configFileIconName(item.kind);
}

function configFileIconName(_kind) {
  return "file";
}

function assetCardPreviewSupported(asset) {
  if (
    asset.asset_type === "material" ||
    asset.asset_type === "variable" ||
    asset.asset_type === "transform-template"
  ) {
    return true;
  }
  return genericPreviewAvailableForAsset(asset);
}

function updateAssetSelection() {
  elements.assetList.querySelectorAll(".asset-card").forEach((card) => {
    card.classList.toggle(
      "selected",
      card.dataset.browserItemKey === state.selectedBrowserItemKey,
    );
  });
}

function initializeAssetPreview(asset, container) {
  if (!container.classList.contains("asset-card-preview")) {
    observePreviewElement(container);
  }
  const options = previewOptionsForElement(container);
  renderAssetPreview(asset, container, options);
  enqueueAssetPreview(asset, container, options);
}

function renderAssetPreview(asset, container, options = previewOptionsForElement(container)) {
  const isAssetCard = container.classList.contains("asset-card-preview");
  if (isAssetCard && asset.asset_type === "material") {
    renderMaterialPreview(asset, container);
    return;
  }
  if (asset.asset_type === "variable") {
    renderVariablePreview(asset, container);
    return;
  }
  if (isAssetCard && asset.asset_type === "transform-template") {
    renderTransformTemplatePreview(asset, container);
    return;
  }
  const dimensions = previewDimensionsForPreview(asset, container);
  const key = previewStateKey(asset, dimensions, options);
  container.dataset.previewStateKey = key;
  const previewState = state.previewStates[key];
  container.replaceChildren();
  container.dataset.previewStatus = previewState?.status || "placeholder";
  if (previewState?.status === "ready" && previewState.previewUrl) {
    if (
      connectionPreviewAssetTypes.has(asset.asset_type) &&
      container.classList.contains("asset-card-preview")
    ) {
      renderConnectionAssetCardPreview(asset, previewState, container, options);
      return;
    }
    const image = makeElement("img", { className: "asset-preview-image" });
    image.src = previewImageUrl(previewState.previewUrl);
    image.alt = "";
    container.appendChild(image);
    appendPreviewOverlayControls(asset, container, options);
    return;
  }
  if (previewState?.status === "queued" || previewState?.status === "rendering") {
    const status = makeElement("div", { className: "asset-preview-status" });
    status.appendChild(makeElement("span", { className: "preview-spinner" }));
    status.appendChild(
      makeElement("span", {
        text: previewState.status === "queued" ? "Queued" : "Rendering...",
      }),
    );
    container.appendChild(status);
    appendPreviewOverlayControls(asset, container, options);
    return;
  }
  if (previewState?.status === "error") {
    const status = makeElement("div", { className: "asset-preview-status error" });
    status.appendChild(createIcon("file", "asset-card-preview-icon"));
    status.appendChild(
      makeElement("span", {
        text: previewState.message || "Preview error",
      }),
    );
    container.appendChild(status);
    appendPreviewOverlayControls(asset, container, options);
    return;
  }
  container.appendChild(
    createIcon(assetIconName(asset.asset_type), "asset-card-preview-icon"),
  );
  appendPreviewOverlayControls(asset, container, options);
}

function renderConnectionAssetCardPreview(asset, previewState, container, options) {
  const content = makeElement("div", { className: "connection-asset-preview-card" });
  const imageFrame = makeElement("div", {
    className: "connection-asset-preview-image-frame",
  });
  const image = makeElement("img", {
    className: "connection-asset-preview-image",
  });
  image.src = previewImageUrl(previewState.previewUrl);
  image.alt = "";
  imageFrame.appendChild(image);
  content.appendChild(imageFrame);

  const connectionList = makeElement("div", {
    className: "connection-asset-preview-list",
  });
  const connections = asset.preview?.connections || [];
  if (connections.length === 0) {
    connectionList.appendChild(
      makeElement("span", {
        className: "connection-asset-preview-empty",
        text: "No connections",
      }),
    );
  } else {
    for (const connection of connections) {
      const name = text(connection.name);
      const portId = text(connection.connection_port_id);
      const item = makeElement("div", {
        className: "connection-asset-preview-item",
      });
      item.title = portId === "-" ? name : `${name} (${portId})`;
      if (portId !== "-") {
        item.dataset.connectionPortId = portId;
      }
      item.appendChild(createIcon("connection-port", "connection-asset-preview-icon"));
      item.appendChild(makeElement("span", { text: name }));
      connectionList.appendChild(item);
    }
  }
  content.appendChild(connectionList);
  container.appendChild(content);
  appendPreviewOverlayControls(asset, container, options);
}

function renderVariablePreview(asset, container) {
  const preview = asset.preview || {};
  delete container.dataset.previewStateKey;
  container.replaceChildren();
  container.dataset.previewStatus = preview.error ? "error" : "ready";

  const content = makeElement("div", { className: "variable-preview" });
  appendVariablePreviewField(
    content,
    "Value",
    preview.formatted_value || preview.value || "-",
  );
  appendVariablePreviewField(content, "Formula", preview.formula || "-");
  if (preview.error) {
    appendVariablePreviewField(content, "Error", preview.error, "error");
  }
  container.appendChild(content);
}

function renderTransformTemplatePreview(asset, container) {
  const preview = asset.preview || {};
  delete container.dataset.previewStateKey;
  container.replaceChildren();
  container.dataset.previewStatus = "ready";

  const steps = Array.isArray(preview.steps) ? preview.steps : [];
  const content = makeElement("div", { className: "transform-template-preview" });
  if (steps.length === 0) {
    const empty = makeElement("div", {
      className: "transform-template-preview-empty",
      text: "No transformation steps",
    });
    content.appendChild(empty);
  } else {
    for (const step of steps) {
      content.appendChild(renderTransformTemplateStep(step));
    }
  }
  container.appendChild(content);
}

function renderTransformTemplateStep(step) {
  const type = text(step?.type);
  const label = text(step?.label || transformationStepLabel(type));
  const parameters = Array.isArray(step?.parameters) ? step.parameters : [];
  const item = makeElement("div", { className: "transform-template-step" });
  item.appendChild(
    createIcon(transformationStepIconName(type), "transform-template-step-icon"),
  );
  const body = makeElement("div", { className: "transform-template-step-body" });
  body.appendChild(makeElement("strong", { text: label }));
  if (parameters.length > 0) {
    body.appendChild(
      makeElement("span", {
        className: "transform-template-step-parameters",
        text: parameters.map((parameter) => text(parameter)).join(";\n"),
      }),
    );
  }
  item.appendChild(body);
  return item;
}

function transformationStepIconName(type) {
  return (
    {
      identity: "transformation-null",
      translation: "transformation-translation",
      rotation: "transformation-rotation",
    }[type] || "transform-template"
  );
}

function transformationStepLabel(type) {
  return (
    {
      identity: "Identity",
      translation: "Translation",
      rotation: "Rotation",
    }[type] || type
  );
}

function renderMaterialPreview(asset, container) {
  const preview = asset.preview || {};
  delete container.dataset.previewStateKey;
  container.replaceChildren();
  container.dataset.previewStatus = "ready";

  const hex = materialPreviewDisplayHex(preview.hex || preview.color || "-");
  const opacity = Number(preview.opacity);
  const opacityLabel = Number.isFinite(opacity)
    ? `${Math.round(opacity * 100)}%`
    : "-";
  const metallic = Number(preview.metallic);
  const metallicLabel = Number.isFinite(metallic)
    ? `${Math.round(metallic * 100)}%`
    : "-";
  const roughness = Number(preview.roughness);
  const roughnessLabel = Number.isFinite(roughness)
    ? `${Math.round(roughness * 100)}%`
    : "-";
  const content = makeElement("div", { className: "material-preview-card" });
  const visual = makeElement("div", { className: "material-preview-visual" });
  const swatch = makeElement("div", { className: "material-preview-swatch" });
  const fill = makeElement("div", { className: "material-preview-fill" });
  fill.style.backgroundColor = materialPreviewFillColor(hex, opacity);
  swatch.appendChild(fill);
  visual.appendChild(swatch);
  visual.appendChild(makeElement("strong", { text: hex, title: hex }));
  visual.appendChild(makeElement("span", { text: opacityLabel, title: opacityLabel }));
  content.appendChild(visual);

  const details = makeElement("dl", { className: "material-preview-details" });
  appendMaterialPreviewField(details, "Type", preview.type);
  appendMaterialPreviewField(details, "Metallic", metallicLabel);
  appendMaterialPreviewField(details, "Roughness", roughnessLabel);
  appendMaterialPreviewField(details, "Vendor", preview.vendor_name);
  appendMaterialPreviewField(details, "Vendor ID", preview.vendor_material_id);
  appendMaterialPreviewField(details, "Name", preview.vendor_material_name, {
    wrap: true,
  });
  content.appendChild(details);
  container.appendChild(content);
}

function appendMaterialPreviewField(container, label, value, options = {}) {
  const displayValue = text(value);
  container.appendChild(makeElement("dt", { text: label }));
  container.appendChild(
    makeElement("dd", {
      className: options.wrap ? "wrap" : "",
      text: displayValue,
      title: displayValue,
    }),
  );
}

function materialPreviewDisplayHex(hex) {
  const normalizedHex = typeof hex === "string" ? hex.trim() : "";
  const match = normalizedHex.match(/^#?([0-9a-fA-F]{6})$/);
  if (!match) {
    return normalizedHex || "-";
  }
  return `#${match[1].toUpperCase()}`;
}

function materialPreviewFillColor(hex, opacity) {
  const normalizedHex = typeof hex === "string" ? hex.trim() : "";
  const match = normalizedHex.match(/^#?([0-9a-fA-F]{6})$/);
  const safeOpacity = Number.isFinite(opacity)
    ? Math.max(0, Math.min(1, opacity))
    : 1;
  if (!match) {
    return `rgba(0, 0, 0, ${safeOpacity})`;
  }
  const value = match[1];
  const red = parseInt(value.slice(0, 2), 16);
  const green = parseInt(value.slice(2, 4), 16);
  const blue = parseInt(value.slice(4, 6), 16);
  return `rgba(${red}, ${green}, ${blue}, ${safeOpacity})`;
}

function appendVariablePreviewField(container, label, value, variant = "") {
  const field = makeElement("div", {
    className: `variable-preview-field${variant ? ` ${variant}` : ""}`,
  });
  field.appendChild(makeElement("span", { text: label }));
  field.appendChild(makeElement("strong", { text: value }));
  container.appendChild(field);
}

function enqueueAssetPreview(
  asset,
  container = null,
  options = container ? previewOptionsForElement(container) : {},
) {
  const isAssetCard = container?.classList.contains("asset-card-preview");
  if (asset.asset_type === "variable") {
    return;
  }
  if (isAssetCard && generatedPreviewAssetTypes.has(asset.asset_type)) {
    return;
  }
  if (!previewAvailableForAsset(asset)) {
    return;
  }
  const dimensions = container
    ? previewDimensionsForPreview(asset, container)
    : defaultAssetPreviewDimensions(asset);
  const key = previewStateKey(asset, dimensions, options);
  const previewState = state.previewStates[key];
  if (
    previewState?.status === "ready" ||
    previewState?.status === "rendering" ||
    state.previewQueuedKeys.has(key)
  ) {
    return;
  }
  state.previewStates[key] = { status: "queued" };
  state.previewQueuedKeys.add(key);
  state.previewQueue.push({
    asset,
    assetGeneration: previewAssetGeneration(asset),
    dimensions,
    key,
    options,
  });
  refreshAssetPreviewDisplays(key);
  runPreviewQueue();
}

function runPreviewQueue() {
  while (
    state.previewActiveCount < maxConcurrentPreviewRequests &&
    state.previewQueue.length > 0
  ) {
    const job = state.previewQueue.shift();
    const { asset, dimensions, key } = job;
    state.previewQueuedKeys.delete(key);
    state.previewActiveCount += 1;
    const generation = state.previewGeneration;
    const assetGeneration = job.assetGeneration ?? previewAssetGeneration(asset);
    state.previewStates[key] = { status: "rendering" };
    refreshAssetPreviewDisplays(key);
    loadAssetPreview(asset, dimensions, job.options)
      .then((payload) => {
        if (
          generation !== state.previewGeneration ||
          assetGeneration !== previewAssetGeneration(asset)
        ) {
          return;
        }
        state.previewStates[key] =
          payload.status === "ready" && payload.preview_url
            ? { status: "ready", previewUrl: payload.preview_url }
            : { status: "error", message: payload.message || "Preview unavailable" };
      })
      .catch((error) => {
        if (
          generation !== state.previewGeneration ||
          assetGeneration !== previewAssetGeneration(asset)
        ) {
          return;
        }
        state.previewStates[key] = { status: "error", message: error.message };
      })
      .finally(() => {
        if (generation !== state.previewGeneration) {
          return;
        }
        state.previewActiveCount -= 1;
        if (assetGeneration === previewAssetGeneration(asset)) {
          refreshAssetPreviewDisplays(key);
        }
        runPreviewQueue();
      });
  }
}

async function loadAssetPreview(asset, dimensions, options = {}) {
  if (options.portPreview && options.tab) {
    return sendJson(
      "/api/previews/brick-geometry/ports/draft",
      portPreviewRequestPayload(options.tab, dimensions, options),
    );
  }
  if (typeof options.draftContent === "string") {
    const payload = {
      asset_ref: asset.asset_ref,
      updated_content: options.draftContent,
      preview_width: dimensions.width,
      preview_height: dimensions.height,
      preview_scale: dimensions.scale,
    };
    if (asset.asset_type === "brick-geometry") {
      payload.preview_color = brickGeometryPreviewColor();
    }
    if (generatedPreviewAssetTypes.has(asset.asset_type)) {
      payload.preview_color = brickGeometryPreviewColor();
      payload.generated_object_shape = options.generatedObjectShape || "cube";
      payload.generated_object_size =
        options.generatedObjectSize || defaultGeneratedObjectSize;
    }
    const viewState = options.viewState || null;
    if (viewState && !isDefaultPreviewViewState(viewState)) {
      payload.preview_view_mode = viewState.mode;
      payload.preview_yaw = viewState.yaw;
      payload.preview_pitch = viewState.pitch;
    }
    return sendJson("/api/previews/asset/draft", payload);
  }
  const params = new URLSearchParams({
    library_id: asset.library_id,
    asset_type: asset.asset_type,
    asset_id: asset.asset_id,
    preview_width: String(dimensions.width),
    preview_height: String(dimensions.height),
    preview_scale: String(dimensions.scale),
  });
  if (asset.asset_type === "brick-geometry") {
    params.set("preview_color", brickGeometryPreviewColor());
  }
  if (generatedPreviewAssetTypes.has(asset.asset_type)) {
    params.set("preview_color", brickGeometryPreviewColor());
    params.set("generated_object_shape", options.generatedObjectShape || "cube");
    params.set(
      "generated_object_size",
      String(options.generatedObjectSize || defaultGeneratedObjectSize),
    );
  }
  const viewState = options.viewState || null;
  if (viewState && !isDefaultPreviewViewState(viewState)) {
    params.set("preview_view_mode", viewState.mode);
    params.set("preview_yaw", String(viewState.yaw));
    params.set("preview_pitch", String(viewState.pitch));
  }
  return loadJson(`/api/previews/asset?${params.toString()}`);
}

function previewDimensionsForElement(element) {
  if (element.classList.contains("asset-card-preview")) {
    return assetCardPreviewDimensions(previewElementAsset(element));
  }
  const rect = element.getBoundingClientRect();
  const width = Math.round(
    rect.width || element.clientWidth || elements.assetList.clientWidth || 360,
  );
  const height = Math.round(
    rect.height || element.clientHeight || configuredAssetPreviewHeight(),
  );
  return {
    width: Math.max(96, width),
    height: Math.max(minAssetPreviewHeight, height),
    scale: previewRenderScale(),
  };
}

function previewDimensionsForPreview(asset, element) {
  if (element.classList.contains("asset-card-preview")) {
    return assetCardPreviewDimensions(asset);
  }
  return previewDimensionsForElement(element);
}

function assetCardPreviewDimensions(asset) {
  const height = configuredAssetPreviewHeight();
  const width =
    connectionPreviewAssetTypes.has(asset?.asset_type)
      ? height
      : Math.max(96, height * 4);
  return {
    width,
    height,
    scale: previewRenderScale(),
  };
}

function configuredAssetPreviewHeight() {
  return Math.max(
    minAssetPreviewHeight,
    Number.parseInt(elements.assetPreviewHeight.value, 10) ||
      defaultAssetPreviewHeight,
  );
}

function defaultAssetPreviewDimensions(asset) {
  return assetCardPreviewDimensions(asset);
}

function previewStateKey(asset, dimensions, options = {}) {
  return `${assetKey(asset)}:${dimensions.width}x${dimensions.height}@${
    dimensions.scale
  }:${previewVariantForAsset(asset, options)}`;
}

function previewVariantForAsset(asset, options = {}) {
  const parts = [];
  if (typeof options.draftContent === "string") {
    parts.push(`draft=${stableStringHash(options.draftContent)}`);
  }
  if (asset.asset_type === "brick-geometry") {
    parts.push(`color=${brickGeometryPreviewColor()}`);
  }
  if (options.portPreview) {
    parts.push(`port=${stableStringHash(JSON.stringify(options.portPreviewVariant || {}))}`);
  }
  if (generatedPreviewAssetTypes.has(asset.asset_type)) {
    parts.push(`shape=${options.generatedObjectShape || "cube"}`);
    parts.push(`size=${options.generatedObjectSize || defaultGeneratedObjectSize}`);
    parts.push(`color=${brickGeometryPreviewColor()}`);
  }
  const viewState = options.viewState || null;
  if (viewState && !isDefaultPreviewViewState(viewState)) {
    parts.push(
      `view=${viewState.mode}:yaw=${viewState.yaw}:pitch=${viewState.pitch}`,
    );
  }
  return parts.length > 0 ? parts.join(";") : "default";
}

function previewRenderScale() {
  const selected = elements.previewRenderScale.value || "auto";
  if (selected === "1" || selected === "2") {
    return Number.parseInt(selected, 10);
  }
  return Math.min(2, Math.max(1, Math.round(window.devicePixelRatio || 1)));
}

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

function resetBamsStepPreviewQueue() {
  state.bamsStepPreviewGeneration += 1;
  state.bamsStepPreviewStates = {};
  state.bamsStepPreviewQueue = [];
  state.bamsStepPreviewActiveCount = 0;
  state.bamsStepPreviewQueuedKeys = new Set();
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

function refreshAllAssetPreviews() {
  for (const asset of state.assets.filter(isBrowserAsset)) {
    document
      .querySelectorAll(`[data-preview-asset-key="${CSS.escape(assetKey(asset))}"]`)
      .forEach((element) => renderAssetPreview(asset, element));
  }
}

function enqueueVisibleAssetPreviews() {
  for (const asset of state.assets.filter(isBrowserAsset)) {
    document
      .querySelectorAll(`[data-preview-asset-key="${CSS.escape(assetKey(asset))}"]`)
      .forEach((element) => enqueueAssetPreview(asset, element));
  }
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

function previewElementAsset(element) {
  const key = element.dataset.previewAssetKey;
  if (!key) {
    return null;
  }
  if (element.classList.contains("asset-card-preview")) {
    return findBrowserAssetByKey(key) || knownAssetByKey(key);
  }
  return knownAssetByKey(key);
}

function findBrowserAssetByKey(key) {
  return (
    state.assets
      .filter(isBrowserAsset)
      .find((asset) => assetKey(asset) === key) ||
    state.allBrowserItems
      .filter(isBrowserAsset)
      .find((asset) => assetKey(asset) === key) ||
    null
  );
}

function knownAssetByKey(key) {
  return (
    knownAssets().find((asset) => assetKey(asset) === key) ||
    state.assets
      .filter(isBrowserAsset)
      .find((asset) => assetKey(asset) === key) ||
    state.openTabs.find((tab) => tab.scope === "asset" && assetKey(tab.asset) === key)
      ?.asset ||
    null
  );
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
  const draftContent = editorPreviewDraftContent(tab);
  if (element.classList.contains("editor-preview") && draftContent !== null) {
    options.draftContent = draftContent;
  }
  if (element.classList.contains("editor-preview") && generatedPreviewSupportedForTab(tab)) {
    options.tab = tab;
    options.generatedObjectShape = generatedPreviewShapeForTab(tab);
    options.generatedObjectSize = generatedObjectSize();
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

function previewViewModesForTab(tab) {
  if (
    tab.scope !== "asset" ||
    !previewViewSupportedAssetTypes.has(tab.asset.asset_type)
  ) {
    return [];
  }
  if (
    ["brick-geometry", "materialized-brick"].includes(tab.asset.asset_type) &&
    ["brick", "ports"].includes(selectedPreviewMode(tab))
  ) {
    return ["camera", "object"];
  }
  if (tab.asset.asset_type === "lighting-preset" && selectedPreviewMode(tab) === "preview") {
    return ["camera", "object"];
  }
  if (tab.asset.asset_type === "camera-preset" && selectedPreviewMode(tab) === "preview") {
    return ["object"];
  }
  if (tab.asset.asset_type === "scene-preset" && selectedPreviewMode(tab) === "preview") {
    return ["object"];
  }
  return [];
}

function generatedPreviewSupportedForTab(tab) {
  return (
    tab.scope === "asset" &&
    generatedPreviewAssetTypes.has(tab.asset.asset_type) &&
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

function editorDraftPreviewSupportedForTab(tab) {
  return renderedEditorPreviewSupportedForTab(tab);
}

function renderedEditorPreviewSupportedForTab(tab) {
  if (tab.scope !== "asset" || !previewAvailableForTab(tab)) {
    return false;
  }
  if (tab.asset.asset_type === "document") {
    return selectedPreviewMode(tab) === "pages";
  }
  if (generatedPreviewAssetTypes.has(tab.asset.asset_type)) {
    return selectedPreviewMode(tab) !== null;
  }
  return (
    genericPreviewAssetTypes.has(tab.asset.asset_type) &&
    ["brick", "ports"].includes(selectedPreviewMode(tab))
  );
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

function editorPreviewAutoRefreshEnabled(tab) {
  return Boolean(tab.companionState?.editorPreviewAutoRefresh);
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

function clearEditorPreviewAutoRefresh(tab) {
  clearTimeout(tab.companionState?.editorPreviewAutoRefreshTimer);
}

function editorPreviewIsStale(tab) {
  const draft = tab.companionState?.editorPreviewDraft || null;
  if (!draft) {
    return false;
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
  toolbar.querySelectorAll(".preview-toolbar-status").forEach((element) => {
    element.remove();
  });
  if (editorPreviewIsStale(tab)) {
    toolbar.appendChild(
      makeElement("span", { className: "preview-toolbar-status", text: "Stale" }),
    );
  }
}

function previewViewControlsEnabled() {
  return elements.previewViewControls?.checked !== false;
}

function previewViewStateForTab(tab) {
  tab.companionState ||= {};
  const modes = previewViewModesForTab(tab);
  const defaultMode = modes.includes("camera") ? "camera" : modes[0] || "camera";
  tab.companionState.previewView = normalizePreviewViewState(
    tab.companionState.previewView,
    defaultMode,
  );
  if (modes.length > 0 && !modes.includes(tab.companionState.previewView.mode)) {
    tab.companionState.previewView = {
      ...tab.companionState.previewView,
      mode: defaultMode,
    };
  }
  return tab.companionState.previewView;
}

function normalizePreviewViewState(value = {}, defaultMode = "camera") {
  const mode =
    value?.mode === "object" || value?.mode === "camera" ? value.mode : defaultMode;
  return {
    mode,
    yaw: normalizePreviewYaw(value?.yaw ?? value?.yaw_degrees ?? 0),
    pitch: normalizePreviewPitch(value?.pitch ?? value?.pitch_degrees ?? 0),
  };
}

function normalizePreviewYaw(value) {
  const parsed = Number.parseInt(value, 10);
  if (!Number.isFinite(parsed)) {
    return 0;
  }
  const normalized = ((parsed + 180) % 360) - 180;
  return normalized === -180 ? 180 : normalized;
}

function normalizePreviewPitch(value) {
  const parsed = Number.parseInt(value, 10);
  if (!Number.isFinite(parsed)) {
    return 0;
  }
  return Math.max(-previewViewPitchLimit, Math.min(previewViewPitchLimit, parsed));
}

function isDefaultPreviewViewState(viewState) {
  return !viewState || (viewState.yaw === 0 && viewState.pitch === 0);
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

function makePreviewViewButton(gridArea, label, iconName, onClick) {
  const button = makeElement("button", {
    className: `preview-view-button preview-view-${gridArea}`,
  });
  button.type = "button";
  button.title = label;
  button.setAttribute("aria-label", label);
  button.appendChild(createIcon(iconName, "preview-view-icon"));
  button.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();
    onClick();
  });
  return button;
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

function isTagCloudTab(tab) {
  return tab?.scope === "tag-cloud";
}

function assetKey(asset) {
  return assetRefKey(asset.asset_ref || asset);
}

function projectFileKey(fileRef) {
  return `${fileRef.kind}:${fileRef.id}`;
}

function syncSelectionToActiveTab() {
  const tab = activeTab();
  if (!tab) {
    state.selectedAssetKey = null;
    state.selectedBrowserItemKey = null;
    state.selectedTreeNodeKey = null;
    return false;
  }
  if (isTagCloudTab(tab)) {
    state.selectedAssetKey = null;
    state.selectedBrowserItemKey = null;
    state.selectedTreeNodeKey = null;
    return false;
  }
  if (tab.scope === "asset") {
    const key = assetKey(tab.asset);
    state.selectedAssetKey = key;
    state.selectedBrowserItemKey = `asset:${key}`;
    state.selectedTreeNodeKey = state.assetTreeKeys[key] || null;
  } else {
    const fileRef = tab.fileRef || tab.file_ref || tab.config_ref;
    state.selectedAssetKey = null;
    state.selectedBrowserItemKey = fileRef ? `config:${projectFileKey(fileRef)}` : null;
    state.selectedTreeNodeKey = fileRef
      ? state.projectFileTreeKeys[projectFileKey(fileRef)] || null
      : null;
  }
  return expandSelectedTreePath();
}

function expandSelectedTreePath() {
  if (!state.selectedTreeNodeKey) {
    return false;
  }
  const parts = state.selectedTreeNodeKey.split("/").filter(Boolean);
  let key = "";
  let changed = false;
  for (let index = 0; index < parts.length - 1; index += 1) {
    key = `${key}/${parts[index]}`;
    changed = changed || state.treeExpansion[key] !== true;
    state.treeExpansion[key] = true;
  }
  if (changed) {
    saveTreeExpansion();
  }
  return changed;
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

async function restoreAssetTab(assetRef, primaryView = null, fallback = {}) {
  const normalizedRef = normalizeAssetRef(assetRef);
  const asset =
    findKnownAsset(normalizedRef) ||
    assetFromRef(normalizedRef, {
      source_filename: fallback.source_filename || assetRef.source_filename,
      source_location: fallback.source_location || assetRef.source_location,
      structural_parent: fallback.structural_parent || assetRef.structural_parent,
      capabilities: fallback.capabilities || assetRef.capabilities,
      tags: fallback.tags || assetRef.tags || [],
    });
  const tabId = assetKey(asset);
  if (state.openTabs.some((candidate) => candidate.tabId === tabId)) {
    return;
  }
  const tab = makeSourceTab({
    tabId,
    scope: "asset",
    asset,
    sourceFilename: asset.source_filename,
    sourceLocation: asset.source_location,
    structuralParent: asset.structural_parent,
    capabilities: asset.capabilities,
    primaryView,
    previewMode: fallback.preview_mode,
    previewView: fallback.preview_view,
    generatedObjectShape: fallback.generated_object_shape,
  });
  state.openTabs.push(tab);
  await reloadTabSource(tab);
  if (typeof fallback.content === "string") {
    tab.content = fallback.content;
    if (Array.isArray(fallback.tags)) {
      tab.tagDraft = fallback.tags;
    }
  }
  if (typeof fallback.source_path_draft === "string") {
    tab.sourcePathRenameName = fallback.source_path_draft;
  }
  if (typeof fallback.asset_id_draft === "string") {
    tab.assetIdRenameName = fallback.asset_id_draft;
  }
  syncTabDirty(tab);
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
  }
  syncTabDirty(tab);
}

function makeSourceTab(options) {
  const tab = {
    tabId: options.tabId,
    scope: options.scope,
    title: options.title,
    fileRef: options.fileRef,
    asset: options.asset,
    content: "",
    originalContent: "",
    diagnostics: [],
    status: "Loading source...",
    busy: false,
    lastResult: null,
    primaryView: null,
    dirty: false,
    sourceFile: null,
    sourceFilename: options.sourceFilename,
    sourceLocation: options.sourceLocation || null,
    structuralParent: options.structuralParent || null,
    capabilities: options.capabilities || null,
    metadata: null,
    metadataStatus: null,
    details: null,
    detailsStatus: null,
    companionState: {},
  };
  tab.primaryView =
    typeof options.primaryView === "string"
      ? options.primaryView
      : defaultPrimaryViewForTab(tab);
  if (options.previewMode) {
    tab.companionState.previewMode = options.previewMode;
  }
  if (tab.scope === "asset" && tab.asset && tab.structuralParent) {
    tab.asset.structural_parent = tab.structuralParent;
  }
  if (options.previewView) {
    tab.companionState.previewView = normalizePreviewViewState(options.previewView);
  }
  if (generatedPreviewShapes.includes(options.generatedObjectShape)) {
    tab.companionState.generatedObjectShape = options.generatedObjectShape;
  }
  return tab;
}

async function reloadTabSource(tab) {
  try {
    const source =
      tab.scope === "config-file"
        ? await loadProjectFileContent(tab.fileRef)
        : await loadAssetContent(tab.asset);
    tab.content = source.content;
    tab.originalContent = source.content;
    tab.sourceFile = source.source_file;
    tab.sourceFilename = source.source_filename;
    if (tab.scope === "asset") {
      applyAssetSourceMetadata(tab, source);
    }
    resetBamsStepInspection(tab);
    if (tab.scope === "asset") {
      await loadAssetAnnotations(tab);
    }
    tab.status = "Source loaded.";
    tab.diagnostics = [];
  } catch (error) {
    tab.content = "";
    tab.originalContent = "";
    tab.status = "Source restore failed.";
    tab.diagnostics = [
      {
        severity: "error",
        message: error.message,
      },
    ];
    tab.primaryView = "diagnostics";
  }
}

function applyAssetSourceMetadata(tab, source) {
  if (tab.scope !== "asset") {
    return;
  }
  tab.sourceLocation = source.source_location || tab.sourceLocation || null;
  tab.capabilities = source.capabilities || tab.capabilities || null;
  tab.asset.source_location = tab.sourceLocation;
  tab.asset.capabilities = tab.capabilities;
  tab.asset.structural_parent =
    source.structural_parent || tab.asset.structural_parent || null;
  if (Array.isArray(source.tags)) {
    tab.asset.tags = source.tags;
  }
  if (source.data && typeof source.data === "object") {
    tab.details = {
      ...(tab.details || {}),
      asset_ref: source.asset_ref || tab.asset.asset_ref,
      asset_type: tab.asset.asset_type,
      data: source.data,
    };
    tab.detailsStatus = "Details loaded.";
  }
}

async function loadAssetContent(asset) {
  const params = new URLSearchParams(assetRefQuery(asset.asset_ref || asset));
  return loadJson(`/api/assets/content?${params.toString()}`);
}

async function loadAssetMetadata(asset) {
  const params = new URLSearchParams(assetRefQuery(asset.asset_ref || asset));
  return loadJson(`/api/assets/metadata?${params.toString()}`);
}

async function loadAssetDetails(asset) {
  const params = new URLSearchParams(assetRefQuery(asset.asset_ref || asset));
  return loadJson(`/api/assets/details?${params.toString()}`);
}

async function loadAssetModelParts(assetRef) {
  const params = new URLSearchParams(assetRefQuery(assetRef));
  return loadJson(`/api/assets/model-parts?${params.toString()}`);
}

async function loadAssetAnnotations(tab) {
  const [metadata, details] = await Promise.all([
    loadAssetMetadata(tab.asset),
    loadAssetDetails(tab.asset),
  ]);
  tab.metadata = metadata;
  tab.metadataStatus = "Metadata loaded.";
  applyAssetSourceMetadata(tab, metadata);
  tab.details = details;
  tab.detailsStatus = "Details loaded.";
}

function tabRequestPayload(tab) {
  if (tab.scope === "config-file") {
    return {
      config_ref: tab.fileRef,
      updated_content: tab.content,
    };
  }
  return {
    asset_ref: tab.asset.asset_ref,
    updated_content: tab.content,
  };
}

function stagedAssetUpdatesPayload(tab) {
  const updates = {};
  if (isSourceDirty(tab)) {
    updates.source = { content: tab.content };
  }
  if (isSourcePathDirty(tab)) {
    updates.path = { name: sourcePathDraftName(tab) };
  }
  if (isAssetIdDirty(tab)) {
    updates.id = { id: assetIdDraft(tab) };
  }
  return {
    asset_ref: tab.asset.asset_ref,
    updates,
  };
}

function stagedUpdatePayload(tab) {
  if (tab.scope === "asset") {
    return stagedAssetUpdatesPayload(tab);
  }
  return tabRequestPayload(tab);
}

function isSourceDirty(tab) {
  return tab.content !== tab.originalContent;
}

function sourcePathDraftName(tab) {
  if (typeof tab.sourcePathRenameName !== "string") {
    tab.sourcePathRenameName =
      assetSourceLocation(tab)?.source_name || tab.sourceFilename || "";
  }
  return normalizedSourcePathName(tab.sourcePathRenameName);
}

function assetIdDraft(tab) {
  if (typeof tab.assetIdRenameName !== "string") {
    tab.assetIdRenameName = tab.asset?.asset_id || "";
  }
  return normalizedAssetId(tab.assetIdRenameName);
}

function isSourcePathDirty(tab) {
  if (tab.scope !== "asset") {
    return false;
  }
  const sourceName = assetSourceLocation(tab)?.source_name || tab.sourceFilename || "";
  return sourcePathDraftName(tab) !== normalizedSourcePathName(sourceName);
}

function isAssetIdDirty(tab) {
  return tab.scope === "asset" && assetIdDraft(tab) !== tab.asset.asset_id;
}

function dirtyCategories(tab) {
  const categories = [];
  if (isSourceDirty(tab)) {
    categories.push({
      key: "source",
      label: tab.scope === "config-file" ? "Configuration" : "Source/configuration",
    });
  }
  if (isSourcePathDirty(tab)) {
    const location = assetSourceLocation(tab);
    categories.push({
      key: "path",
      label:
        location?.path_kind === "directory"
          ? "Source directory name"
          : "Source filename",
    });
  }
  if (isAssetIdDirty(tab)) {
    categories.push({ key: "id", label: "Asset ID" });
  }
  return categories;
}

function syncTabDirty(tab) {
  tab.dirty = dirtyCategories(tab).length > 0;
  return tab.dirty;
}

function resetMetadataDrafts(tab) {
  if (tab.scope !== "asset") {
    return;
  }
  tab.assetIdRenameName = tab.asset.asset_id;
  tab.sourcePathRenameName = assetSourceLocation(tab)?.source_name || tab.sourceFilename || "";
  delete tab.tagDraft;
  clearPendingStructuredDraft(tab);
}

async function refreshAffectedOpenTabs(result, savedTab) {
  const affectedKeys = new Set(
    (result.affected_assets || [])
      .map((item) => item.asset_ref || item)
      .map((ref) => assetRefKey(ref)),
  );
  affectedKeys.delete(assetKey(savedTab.asset));
  for (const tab of state.openTabs) {
    if (tab === savedTab || tab.scope !== "asset" || tab.dirty) {
      continue;
    }
    if (!affectedKeys.has(assetKey(tab.asset))) {
      continue;
    }
    await reloadTabSource(tab);
    resetMetadataDrafts(tab);
    syncTabDirty(tab);
  }
}

async function loadProjectFileContent(fileRef) {
  const params = new URLSearchParams({
    kind: fileRef.kind,
    id: fileRef.id,
  });
  return loadJson(`/api/config-files/content?${params.toString()}`);
}

async function reloadActiveTab() {
  const tab = activeTab();
  if (!tab || tab.busy) {
    return;
  }
  if (tab.dirty) {
    openStagedActionModal(tab, "reload");
    return;
  }
  await performReloadActiveTab(tab);
}

async function performReloadActiveTab(tab) {
  tab.busy = true;
  tab.status = "Reloading...";
  nextSourceDraftSequence(tab);
  renderEditor();
  try {
    await reloadTabSource(tab);
    handleSourceEditorInput(tab);
  } finally {
    tab.busy = false;
    resetMetadataDrafts(tab);
    syncTabDirty(tab);
    renderEditor();
    saveEditorWorkspace();
  }
}

function revertActiveTab() {
  const tab = activeTab();
  if (!tab || tab.busy || !tab.dirty) {
    return;
  }
  openStagedActionModal(tab, "revert");
}

function performRevertActiveTab(tab) {
  nextSourceDraftSequence(tab);
  tab.content = tab.originalContent;
  resetMetadataDrafts(tab);
  resetBamsStepInspection(tab);
  syncTabDirty(tab);
  tab.status = "Reverted.";
  handleSourceEditorInput(tab);
  renderEditor();
  renderEditorTabsOnly();
}

function updateEditorPositionStatus(editor, statusElement) {
  const textBeforeCursor = editor.value.slice(0, editor.selectionStart);
  const lines = textBeforeCursor.split("\n");
  const line = lines.length;
  const column = lines[lines.length - 1].length + 1;
  statusElement.textContent = `Line ${line}, column ${column}`;
}

async function checkActiveTab() {
  const tab = activeTab();
  if (!tab || tab.busy) {
    return;
  }
  if (tab.dirty) {
    openStagedActionModal(tab, "check");
    return;
  }
  await performCheckActiveTab(tab);
}

async function performCheckActiveTab(tab) {
  tab.busy = true;
  tab.status = "Checking...";
  renderEditor();
  try {
    const endpoint =
      tab.scope === "config-file"
        ? "/api/config-files/check-update"
        : "/api/assets/check-updates";
    const result = await sendJson(endpoint, stagedUpdatePayload(tab));
    applyEditResult(tab, result, "Check complete.", "check");
    showDiagnosticsIfMeaningful(tab);
  } catch (error) {
    applyRequestError(tab, error, "Check failed.");
    tab.primaryView = "diagnostics";
  } finally {
    tab.busy = false;
    renderEditor();
    saveEditorWorkspace();
  }
}

async function saveActiveTab() {
  const tab = activeTab();
  if (!tab || tab.busy) {
    return;
  }
  if (tab.dirty) {
    openStagedActionModal(tab, "save");
    return;
  }
  await performSaveActiveTab(tab);
}

async function performSaveActiveTab(tab) {
  tab.busy = true;
  tab.status = "Saving...";
  renderEditor();
  try {
    const savedTagDraft =
      tab.scope === "asset" && Array.isArray(tab.tagDraft) ? [...tab.tagDraft] : null;
    const endpoint =
      tab.scope === "config-file"
        ? "/api/config-files/save-update"
        : "/api/assets/save-updates";
    const result = await sendJson(endpoint, stagedUpdatePayload(tab));
    applyEditResult(tab, result, result.can_save ? "Saved." : "Save blocked.", "save");
    showDiagnosticsIfMeaningful(tab);
    if (result.can_save) {
      if (tab.scope === "config-file") {
        tab.content = result.updated_content;
        tab.originalContent = result.updated_content;
        nextSourceDraftSequence(tab);
        syncTabDirty(tab);
      } else {
        updateTabAfterAssetMutation(tab, result);
      }
      if (tab.scope === "asset") {
        await refreshAffectedOpenTabs(result, tab);
        await loadAssetAnnotations(tab);
        resetPreviewStatesForAsset(tab.asset);
      }
      await reloadProjectData();
      if (tab.scope === "asset" && savedTagDraft) {
        applyAssetTagState(tab, savedTagDraft);
      }
      syncAndRenderSelection({ renderTree: false });
      saveEditorWorkspace();
    }
  } catch (error) {
    applyRequestError(tab, error, "Save failed.");
    tab.primaryView = "diagnostics";
  } finally {
    tab.busy = false;
    renderEditor();
    saveEditorWorkspace();
  }
}

function normalizedSourcePathName(sourceName) {
  return String(sourceName || "").trim();
}

function updateTabAfterAssetMutation(tab, result) {
  if (typeof result.updated_content === "string") {
    nextSourceDraftSequence(tab);
    tab.content = result.updated_content;
    tab.originalContent = result.updated_content;
    resetBamsStepInspection(tab);
  }
  if (result.updated_asset_ref) {
    tab.asset = assetFromRef(result.updated_asset_ref, {
      ...tab.asset,
      asset_ref: result.updated_asset_ref,
      source_filename: result.source_filename || tab.asset.source_filename,
      tags: tab.tagDraft || result.updated_asset?.tags || tab.asset.tags || [],
    });
    tab.tabId = assetKey(tab.asset);
    state.activeTabId = tab.tabId;
  }
  if (result.updated_asset) {
    applyAssetTagState(
      tab,
      tab.tagDraft || result.updated_asset.tags || tab.asset.tags || [],
    );
    tab.asset.source_filename =
      result.updated_asset.source_filename || tab.asset.source_filename;
  }
  if (result.source_filename) {
    tab.sourceFilename = result.source_filename;
    tab.asset.source_filename = result.source_filename;
  }
  if (result.changes?.path?.target_name) {
    tab.sourceLocation = {
      ...(tab.sourceLocation || tab.asset.source_location || {}),
      path_kind: result.changes.path.path_kind || result.path_kind || "file",
      source_name: result.changes.path.target_name,
      source_path: result.target_path || result.source_path || null,
    };
    tab.asset.source_location = tab.sourceLocation;
    if (tab.sourceLocation.path_kind === "file") {
      tab.sourceFilename = result.changes.path.target_name;
      tab.asset.source_filename = result.changes.path.target_name;
    }
  }
  tab.assetIdRenameName = tab.asset.asset_id;
  tab.sourcePathRenameName = assetSourceLocation(tab)?.source_name || tab.sourceFilename;
  syncTabDirty(tab);
  state.selectedAssetKey = assetKey(tab.asset);
  state.selectedBrowserItemKey = `asset:${state.selectedAssetKey}`;
}

function showDiagnosticsIfMeaningful(tab) {
  if (hasMeaningfulDiagnostics(tab)) {
    tab.primaryView = "diagnostics";
  }
}

function hasMeaningfulDiagnostics(tab) {
  return (
    (tab.diagnostics || []).length > 0 ||
    tab.lastResult?.operation === "check" ||
    hasResultDetails(tab.lastResult) ||
    tab.status === "Save blocked." ||
    Boolean(tab.status?.endsWith("failed."))
  );
}

function applyEditResult(tab, result, status, operation) {
  tab.diagnostics = result.diagnostics || [];
  tab.status = status;
  tab.lastResult = {
    operation,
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
  const contentCanBeApplied =
    typeof result.updated_content === "string" &&
    (!result.changes?.id?.requested || (operation === "save" && result.can_save));
  if (contentCanBeApplied) {
    tab.content = result.updated_content;
    syncTabDirty(tab);
    resetBamsStepInspection(tab);
  }
}

function applyRequestError(tab, error, status) {
  tab.status = status;
  tab.lastResult = {
    operation: "request",
    canSave: false,
    originalId: null,
    idChanged: false,
    updatedId: null,
    sourceFilename: null,
    targetFilename: null,
    sourcePathKind: null,
    sourcePathName: null,
    targetPathName: null,
    updatedFiles: [],
    updatedReferences: [],
    affectedAssets: [],
  };
  tab.diagnostics = [
    {
      severity: "error",
      message: error.message,
    },
  ];
}

function tabTitle(tab) {
  if (isTagCloudTab(tab)) {
    return "Tag cloud";
  }
  if (tab.scope === "config-file") {
    return tab.sourceFilename || tab.title;
  }
  return tab.asset.asset_id;
}

function editorMode(tab) {
  if (isTagCloudTab(tab)) {
    return "tag-cloud";
  }
  if (tab.scope === "config-file") {
    return editorModeRegistry[tab.fileRef.kind] || "yaml";
  }
  return editorModeRegistry[tab.asset.asset_type] || "yaml";
}

function editorModeClass(tab) {
  return `editor-mode-${editorMode(tab)}`;
}

function previewCapabilityForTab(tab) {
  return state.previewCapabilities[editorMode(tab)] || null;
}

function previewAvailableForTab(tab) {
  if (tab.scope === "asset" && tab.asset.asset_type === "variable") {
    return true;
  }
  return previewCapabilityForTab(tab)?.preview_available === true;
}

function tabSourceReady(tab) {
  return (
    tab &&
    tab.status !== "Loading source..." &&
    tab.status !== "Reloading..." &&
    typeof tab.content === "string"
  );
}

function editorModeForAsset(asset) {
  return editorModeRegistry[asset.asset_type] || "yaml";
}

function previewAvailableForAsset(asset) {
  return state.previewCapabilities[editorModeForAsset(asset)]?.preview_available === true;
}

function genericPreviewAvailableForAsset(asset) {
  return (
    genericPreviewAssetTypes.has(asset.asset_type) && previewAvailableForAsset(asset)
  );
}

function structuredEditorAvailableForTab(tab) {
  return tab.scope === "asset" && structuredEditorAvailableForAsset(tab.asset);
}

function structuredEditorAvailableForAsset(asset) {
  return Boolean(asset && structuredEditorAssetTypes.has(asset.asset_type));
}

function defaultPrimaryViewForAsset(asset) {
  return structuredEditorAvailableForAsset(asset) ? "editor" : "source";
}

function defaultPrimaryViewForTab(tab) {
  if (isTagCloudTab(tab)) {
    return "cloud";
  }
  return tab.scope === "asset" ? defaultPrimaryViewForAsset(tab.asset) : "source";
}

function primaryEditorViewsForTab(tab) {
  if (isTagCloudTab(tab)) {
    return [["cloud", "Cloud"]];
  }
  const views = [];
  if (structuredEditorAvailableForTab(tab)) {
    views.push(["editor", "Editor"]);
  }
  views.push(["source", "Source"]);
  views.push(["metadata", "Metadata"]);
  views.push(["diagnostics", "Diagnostics"]);
  return views;
}

function normalizedPrimaryView(tab) {
  const fallback = defaultPrimaryViewForTab(tab);
  const selected = tab.primaryView || fallback;
  const available = new Set(primaryEditorViewsForTab(tab).map(([viewName]) => viewName));
  return available.has(selected) ? selected : fallback;
}

function previewPaneAvailableForTab(tab) {
  if (editorMode(tab) === "bams-script") {
    return true;
  }
  if (tab.scope !== "asset") {
    return false;
  }
  return previewModesForTab(tab).length > 0;
}

function previewModesForTab(tab) {
  if (tab.scope !== "asset") {
    return [];
  }
  switch (tab.asset.asset_type) {
    case "brick-geometry":
      return [
        ["brick", "Brick"],
        ["ports", "Ports"],
      ];
    case "materialized-brick":
      return [["brick", "Brick"]];
    case "material":
      return [["material", "Material"]];
    case "transform-template":
      return [["transformation", "Transformation"]];
    case "variable":
      return [["value", "Value"]];
    case "document":
      return [
        ["pages", "Pages"],
        ["export", "Export"],
      ];
    case "video":
      return [["export", "Export"]];
    case "set":
      return [["inventory", "Inventory"]];
    case "camera-preset":
    case "lighting-preset":
    case "scene-preset":
      return [["preview", "Preview"]];
    case "page-format":
      return [["page", "Page"]];
    default:
      return [];
  }
}

function selectedPreviewMode(tab) {
  const modes = previewModesForTab(tab);
  if (modes.length === 0) {
    return null;
  }
  const selected = tab.companionState?.previewMode;
  if (modes.some(([mode]) => mode === selected)) {
    return selected;
  }
  return modes[0][0];
}

function activeTab() {
  return state.openTabs.find((tab) => tab.tabId === state.activeTabId);
}

function renderEditor() {
  const scrollSnapshot = captureActiveEditorScroll();
  elements.editorTabs.replaceChildren();
  for (const tab of state.openTabs) {
    elements.editorTabs.appendChild(renderEditorTab(tab));
  }

  const active = state.openTabs.find((tab) => tab.tabId === state.activeTabId);
  if (!active) {
    elements.editorContent.innerHTML = "";
    const empty = makeElement("div", { className: "empty-editor" });
    empty.appendChild(makeElement("h2", { text: "No asset selected" }));
    elements.editorContent.appendChild(empty);
    renderActiveModal();
    return;
  }
  if (isTagCloudTab(active)) {
    renderTagCloudEditor(active, scrollSnapshot);
    return;
  }
  clearTagCloudLayoutObserver();

  const activePrimaryView = normalizedPrimaryView(active);
  active.primaryView = activePrimaryView;
  const hasPreviewPane = previewPaneAvailableForTab(active);
  const view = makeElement("div", {
    className: `asset-editor-view ${editorModeClass(active)} editor-primary-${activePrimaryView}${
      hasPreviewPane ? " has-preview-pane" : ""
    }`,
  });
  const activeEditorMode = editorMode(active);
  const previewCapability = previewCapabilityForTab(active);
  view.dataset.editorMode = activeEditorMode;
  view.dataset.previewStatus =
    previewCapability?.status ||
    (state.previewCapabilitiesError ? "capability-error" : "unavailable");
  const header = makeElement("div", { className: "editor-header" });
  const title = makeElement("div");
  title.appendChild(renderEditorTitle(active));
  title.appendChild(
    makeElement("p", {
      text:
        active.scope === "config-file"
          ? `config / ${active.fileRef.kind}`
          : `${assetOwnerLabel(active.asset)} / ${active.asset.asset_type}`,
    }),
  );
  const actions = makeElement("div", { className: "editor-actions" });
  const reloadButton = makeActionButton("reload", "Reload", "refresh");
  reloadButton.type = "button";
  reloadButton.disabled = active.busy;
  reloadButton.addEventListener("click", () => reloadActiveTab().catch(showError));
  const revertButton = makeActionButton("danger", "Revert", "revert");
  revertButton.type = "button";
  revertButton.disabled = active.busy || !active.dirty;
  revertButton.addEventListener("click", revertActiveTab);
  const checkButton = makeActionButton(
    "check",
    active.busy && active.status === "Checking..." ? "Checking..." : "Check",
    "check",
  );
  checkButton.type = "button";
  checkButton.disabled = active.busy;
  checkButton.addEventListener("click", () => checkActiveTab().catch(showError));
  const saveButton = makeActionButton(
    "save",
    active.busy && active.status === "Saving..." ? "Saving..." : "Save",
    "save",
  );
  saveButton.type = "button";
  saveButton.disabled = active.busy;
  saveButton.addEventListener("click", () => saveActiveTab().catch(showError));
  actions.appendChild(reloadButton);
  actions.appendChild(revertButton);
  actions.appendChild(checkButton);
  actions.appendChild(saveButton);
  header.appendChild(title);
  header.appendChild(actions);
  view.appendChild(header);
  const primaryPanel = renderPrimaryEditorView(active, activePrimaryView);
  view.appendChild(renderEditorWorkspace(active, primaryPanel, hasPreviewPane));
  elements.editorContent.replaceChildren(view);
  restoreActiveEditorScroll(scrollSnapshot);
  initializeAssetPreviewsIn(view);
  initializeBamsStepPreviewsIn(view);
  renderActiveModal();
}

function renderTagCloudEditor(tab, scrollSnapshot) {
  const view = makeElement("div", {
    className: "asset-editor-view tag-cloud-view editor-mode-tag-cloud",
  });
  view.dataset.editorMode = "tag-cloud";
  const header = makeElement("div", { className: "editor-header tag-cloud-header" });
  const title = makeElement("div");
  title.appendChild(renderEditorTitle(tab));
  const entries = tagCloudEntries();
  const assetCount = taggableAssetCount();
  title.appendChild(
    makeElement("p", {
      text: `${entries.length} ${entries.length === 1 ? "tag" : "tags"} across ${
        assetCount
      } ${assetCount === 1 ? "asset" : "assets"}`,
    }),
  );
  header.appendChild(title);
  view.appendChild(header);
  view.appendChild(renderTagCloudPanel(entries));
  elements.editorContent.replaceChildren(view);
  restoreScrollPosition(elements.editorContent, scrollSnapshot?.editorContent);
  scheduleTagCloudLayout(view);
  renderActiveModal();
}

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

function scheduleTagCloudLayout(root) {
  const canvas = root.querySelector("[data-tag-cloud-canvas]");
  if (!canvas) {
    return;
  }
  queueTagCloudLayout(canvas);
  clearTagCloudLayoutObserver();
  state.tagCloudObservedWidth = null;
  if (typeof ResizeObserver !== "function") {
    return;
  }
  state.tagCloudResizeObserver = new ResizeObserver((entries) => {
    const width = Math.round(entries[0]?.contentRect?.width || 0);
    if (width === state.tagCloudObservedWidth) {
      return;
    }
    state.tagCloudObservedWidth = width;
    queueTagCloudLayout(canvas);
  });
  state.tagCloudResizeObserver.observe(canvas);
}

function clearTagCloudLayoutObserver() {
  if (state.tagCloudResizeObserver) {
    state.tagCloudResizeObserver.disconnect();
    state.tagCloudResizeObserver = null;
  }
}

function queueTagCloudLayout(canvas) {
  if (state.tagCloudLayoutFrame) {
    cancelAnimationFrame(state.tagCloudLayoutFrame);
  }
  state.tagCloudLayoutFrame = requestAnimationFrame(() => {
    state.tagCloudLayoutFrame = null;
    layoutTagCloud(canvas);
  });
}

function layoutTagCloud(canvas) {
  const elements = [...canvas.querySelectorAll("[data-tag-cloud-item]")];
  if (elements.length === 0) {
    return;
  }
  const width = Math.floor(canvas.clientWidth || canvas.parentElement?.clientWidth || 0);
  if (width <= 0) {
    queueTagCloudLayout(canvas);
    return;
  }

  canvas.dataset.layoutReady = "false";
  canvas.style.height = "";
  const items = elements.map((element) => {
    element.style.left = "0px";
    element.style.top = "0px";
    return {
      element,
      width: element.offsetWidth,
      height: element.offsetHeight,
    };
  });
  const placed = placeTagCloudItems(items, width);
  applyTagCloudPlacement(canvas, placed, width);
}

function placeTagCloudItems(items, width) {
  const padding = 14;
  const collisionPadding = 4;
  const halfWidth = Math.max(120, width / 2 - padding);
  const placed = [];
  for (const item of items) {
    const placement =
      placed.length === 0
        ? tagCloudCandidateBox(item, 0, 0)
        : findTagCloudPlacement(item, placed, halfWidth, collisionPadding);
    placed.push(placement);
  }
  return placed;
}

function findTagCloudPlacement(item, placed, halfWidth, collisionPadding) {
  const maxSteps = 7000;
  for (let step = 1; step <= maxSteps; step += 1) {
    const angle = step * 0.41;
    const radius = 3.7 * Math.sqrt(step);
    const x = Math.cos(angle) * radius;
    const y = Math.sin(angle) * radius * 0.72;
    const candidate = tagCloudCandidateBox(item, x, y);
    if (candidate.left < -halfWidth || candidate.right > halfWidth) {
      continue;
    }
    if (!placed.some((box) => tagCloudBoxesOverlap(candidate, box, collisionPadding))) {
      return candidate;
    }
  }
  return tagCloudFallbackPlacement(item, placed);
}

function tagCloudCandidateBox(item, x, y) {
  const halfWidth = item.width / 2;
  const halfHeight = item.height / 2;
  return {
    ...item,
    x,
    y,
    left: x - halfWidth,
    right: x + halfWidth,
    top: y - halfHeight,
    bottom: y + halfHeight,
  };
}

function tagCloudBoxesOverlap(left, right, padding) {
  return !(
    left.right + padding <= right.left ||
    left.left - padding >= right.right ||
    left.bottom + padding <= right.top ||
    left.top - padding >= right.bottom
  );
}

function tagCloudFallbackPlacement(item, placed) {
  const bottom = Math.max(...placed.map((box) => box.bottom), 0);
  return tagCloudCandidateBox(item, 0, bottom + item.height);
}

function applyTagCloudPlacement(canvas, placed, width) {
  const padding = 14;
  const minLeft = Math.min(...placed.map((box) => box.left));
  const maxRight = Math.max(...placed.map((box) => box.right));
  const minTop = Math.min(...placed.map((box) => box.top));
  const maxBottom = Math.max(...placed.map((box) => box.bottom));
  const horizontalOffset = width / 2 - (minLeft + maxRight) / 2;
  for (const box of placed) {
    const left = Math.round(box.left + horizontalOffset);
    const top = Math.round(box.top - minTop + padding);
    box.element.style.left = `${left}px`;
    box.element.style.top = `${top}px`;
  }
  canvas.style.height = `${Math.ceil(maxBottom - minTop + padding * 2)}px`;
  canvas.dataset.layoutReady = "true";
}

function tagCloudEntries() {
  const counts = new Map();
  for (const item of state.allBrowserItems) {
    if (!isBrowserAsset(item) || !Array.isArray(item.tags)) {
      continue;
    }
    for (const tag of new Set(item.tags.filter(Boolean))) {
      counts.set(tag, (counts.get(tag) || 0) + 1);
    }
  }
  return [...counts.entries()]
    .map(([tag, count]) => ({ tag, count }))
    .sort((left, right) => right.count - left.count || left.tag.localeCompare(right.tag));
}

function taggableAssetCount() {
  return state.allBrowserItems.filter(
    (item) => isBrowserAsset(item) && Array.isArray(item.tags) && item.tags.length > 0,
  ).length;
}

function tagCloudFontSize(count, minCount, maxCount) {
  if (maxCount === minCount) {
    return "20px";
  }
  const ratio = (count - minCount) / (maxCount - minCount);
  const eased = Math.sqrt(ratio);
  return `${Math.round(14 + eased * 22)}px`;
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

function captureActiveEditorScroll() {
  const snapshot = {
    editorContent: scrollPosition(elements.editorContent),
    leftContent: scrollPosition(
      elements.editorContent.querySelector(".editor-left-content"),
    ),
    previewContent: scrollPosition(
      elements.editorContent.querySelector(".preview-pane-content"),
    ),
    sourceEditor: null,
  };
  const sourceEditor = elements.editorContent.querySelector(".source-editor");
  if (sourceEditor) {
    snapshot.sourceEditor = {
      ...scrollPosition(sourceEditor),
      selectionStart: sourceEditor.selectionStart,
      selectionEnd: sourceEditor.selectionEnd,
      selectionDirection: sourceEditor.selectionDirection,
      focused: document.activeElement === sourceEditor,
    };
  }
  return snapshot;
}

function restoreActiveEditorScroll(snapshot) {
  if (!snapshot) {
    return;
  }
  const restore = () => {
    restoreScrollPosition(elements.editorContent, snapshot.editorContent);
    restoreScrollPosition(
      elements.editorContent.querySelector(".editor-left-content"),
      snapshot.leftContent,
    );
    restoreScrollPosition(
      elements.editorContent.querySelector(".preview-pane-content"),
      snapshot.previewContent,
    );
    const sourceEditor = elements.editorContent.querySelector(".source-editor");
    if (sourceEditor && snapshot.sourceEditor) {
      restoreScrollPosition(sourceEditor, snapshot.sourceEditor);
      restoreSourceEditorSelection(sourceEditor, snapshot.sourceEditor);
    }
  };
  restore();
  if (typeof requestAnimationFrame === "function") {
    requestAnimationFrame(restore);
  }
}

function scrollPosition(element) {
  if (!element) {
    return null;
  }
  return {
    top: element.scrollTop,
    left: element.scrollLeft,
  };
}

function restoreScrollPosition(element, position) {
  if (!element || !position) {
    return;
  }
  element.scrollTop = position.top || 0;
  element.scrollLeft = position.left || 0;
}

function restoreSourceEditorSelection(editor, snapshot) {
  if (
    typeof snapshot.selectionStart !== "number" ||
    typeof snapshot.selectionEnd !== "number"
  ) {
    return;
  }
  const selectionStart = Math.min(snapshot.selectionStart, editor.value.length);
  const selectionEnd = Math.min(snapshot.selectionEnd, editor.value.length);
  editor.setSelectionRange(
    selectionStart,
    selectionEnd,
    snapshot.selectionDirection || "none",
  );
  if (snapshot.focused) {
    editor.focus();
  }
}

function renderPrimaryEditorView(tab, viewName) {
  if (viewName === "editor") {
    return renderStructuredEditorPanel(tab);
  }
  if (viewName === "metadata") {
    return renderMetadataPanel(tab);
  }
  if (viewName === "diagnostics") {
    return renderDiagnostics(tab);
  }
  return renderSourcePanel(tab);
}

function renderEditorWorkspace(tab, primaryPanel, hasPreviewPane) {
  const workspace = makeElement("div", {
    className: `editor-workspace editor-workspace-mode-${editorMode(tab)}${
      hasPreviewPane ? " has-preview-pane" : ""
    }`,
  });
  const left = makeElement("div", {
    className: "editor-subpanel editor-left-pane",
  });
  left.appendChild(renderPrimaryEditorTabs(tab));
  const leftContent = makeElement("div", {
    className: "editor-subpanel-content editor-left-content",
  });
  leftContent.appendChild(primaryPanel);
  attachPanelScroller(editorLeftScrollKey(tab), leftContent);
  left.appendChild(leftContent);
  workspace.appendChild(left);
  if (hasPreviewPane) {
    workspace.appendChild(renderPreviewPane(tab));
  }
  return workspace;
}

function editorLeftScrollKey(tab) {
  return `editor-left:${tab.tabId}:${normalizedPrimaryView(tab)}`;
}

function captureEditorLeftScroll(tab) {
  const leftContent = elements.editorContent.querySelector(".editor-left-content");
  if (!tab || !leftContent) {
    return;
  }
  state.panelScroll[editorLeftScrollKey(tab)] = {
    top: leftContent.scrollTop,
    left: leftContent.scrollLeft,
  };
}

function initializeAssetPreviewsIn(root) {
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
    button.addEventListener("click", () => {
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

function assetMetadataCapabilities(tab) {
  return (
    tab.metadata?.capabilities ||
    tab.capabilities ||
    tab.asset?.capabilities || {
      source_path_rename: false,
      asset_id_rename: false,
      tags: false,
    }
  );
}

function assetSourceLocation(tab) {
  return (
    tab.metadata?.source_location ||
    tab.sourceLocation ||
    tab.asset?.source_location || {
      path_kind: "file",
      source_name: tab.sourceFilename,
      source_path: tab.sourceFile,
    }
  );
}

function normalizedAssetId(value) {
  return String(value || "").trim();
}

function assetTagDraft(tab) {
  if (Array.isArray(tab.tagDraft)) {
    return [...tab.tagDraft];
  }
  return [...(tab.asset.tags || [])];
}

async function setAssetTagDraft(tab, tags) {
  const tabId = tab.tabId;
  await waitForPendingStructuredSource(tab);
  const targetBeforeRequest =
    state.openTabs.find((candidate) => candidate.tabId === tabId) || tab;
  const sourceSequence = nextSourceDraftSequence(targetBeforeRequest);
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

function applyAssetTagState(tab, tags, options = {}) {
  const normalizedTags = [...(tags || [])];
  if (options.draft) {
    tab.tagDraft = normalizedTags;
  } else {
    delete tab.tagDraft;
  }
  tab.asset.tags = normalizedTags;
  if (tab.metadata) {
    tab.metadata = {
      ...tab.metadata,
      tags: normalizedTags,
    };
  }
  if (tab.details?.data) {
    tab.details = {
      ...tab.details,
      data: {
        ...tab.details.data,
        tags: normalizedTags,
      },
    };
  }
  updateKnownAssetTags(tab.asset.asset_ref, normalizedTags);
}

function updateKnownAssetTags(assetRef, tags) {
  const key = assetRefKey(assetRef);
  for (const collection of [state.assets, state.allBrowserItems]) {
    const asset = collection
      .filter(isBrowserAsset)
      .find((item) => assetKey(item) === key);
    if (asset) {
      asset.tags = [...tags];
    }
  }
  updateTreeAssetTags(state.tree, key, tags);
}

function updateTreeAssetTags(node, assetKeyValue, tags) {
  if (!node) {
    return;
  }
  if (node.asset_ref && assetRefKey(node.asset_ref) === assetKeyValue) {
    node.tags = [...tags];
  }
  for (const child of node.children || []) {
    updateTreeAssetTags(child, assetKeyValue, tags);
  }
}

function validateAssetTagText(tag, existingTags = []) {
  if (!tag) {
    return "Tag cannot be empty.";
  }
  if (!/^[a-z0-9_]+$/.test(tag)) {
    return "Use only lowercase letters, numbers, and underscores.";
  }
  if (existingTags.includes(tag)) {
    return "Tag already exists.";
  }
  return null;
}

function renderTagChips(tags, removeTag = null) {
  const list = makeElement("div", { className: "tag-chip-list" });
  for (const tag of tags) {
    const chip = makeElement("span", { className: "tag-chip" });
    const colors = tagChipColors(tag);
    chip.style.setProperty("--tag-chip-bg", colors.background);
    chip.style.setProperty("--tag-chip-fg", colors.foreground);
    chip.textContent = tag;
    if (removeTag) {
      const button = makeElement("button", { className: "tag-chip-remove", text: "x" });
      button.type = "button";
      button.addEventListener("click", () => removeTag(tag));
      chip.appendChild(button);
    }
    list.appendChild(chip);
  }
  if (tags.length === 0) {
    list.appendChild(makeElement("span", { className: "tag-chip-empty", text: "-" }));
  }
  return list;
}

function tagChipColors(tag) {
  const color = tagHashColor(tag);
  const lightness = Number.parseInt(color.match(/(\d+)%\)$/)?.[1] || "50", 10);
  return {
    background: color,
    foreground: lightness > 56 ? "#171717" : "#ffffff",
  };
}

function tagHashColor(tag) {
  const hash = fnv1aHash(tag);
  const hue = hash % 360;
  const saturation = 48 + ((hash >> 8) % 18);
  const lightness = 50 + ((hash >> 16) % 12);
  return `hsl(${hue} ${saturation}% ${lightness}%)`;
}

function fnv1aHash(value) {
  let hash = 0x811c9dc5;
  for (let index = 0; index < value.length; index += 1) {
    hash ^= value.charCodeAt(index);
    hash = Math.imul(hash, 0x01000193);
  }
  return hash >>> 0;
}

function dragAssetFromEvent(event) {
  return assetDropPayload(event);
}

function assetSupportsTags(asset) {
  const normalized = assetFromRef(asset.asset_ref || asset, asset);
  if (normalized.capabilities) {
    return normalized.capabilities.tags === true;
  }
  return normalized.asset_type !== "manual";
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

function stagedActionLabel(action) {
  return {
    reload: "Reload",
    revert: "Revert",
    check: "Check",
    save: "Save",
  }[action];
}

function stagedActionButtonStyle(action) {
  return {
    reload: "reload",
    revert: "danger",
    check: "check",
    save: "save",
  }[action];
}

function stagedActionIcon(action) {
  return {
    reload: "reload",
    revert: "revert",
    check: "check",
    save: "save",
  }[action];
}

async function runConfirmedStagedAction(tab, action) {
  if (action === "reload") {
    await performReloadActiveTab(tab);
  } else if (action === "revert") {
    performRevertActiveTab(tab);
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

function renderAssetSettingsCopyTarget(tab) {
  const assetType = tab.asset.asset_type;
  const target = makeElement("div", {
    className: "asset-copy-target asset-settings-copy-target",
    text: `Drop or select ${assetType} to copy settings`,
  });
  target.tabIndex = 0;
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

function assetSettingsCopyCandidate(tab, asset) {
  if (!tab?.asset || !asset?.asset_ref) {
    return false;
  }
  return (
    asset.asset_type === tab.asset.asset_type &&
    assetKey(asset) !== assetKey(tab.asset)
  );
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

async function loadCopySettingsPlan(targetTab, sourceAsset) {
  return sendJson("/api/assets/copy-settings-plan", {
    target_asset_ref: targetTab.asset.asset_ref,
    source_asset_ref: sourceAsset.asset_ref,
  });
}

function copySettingsModalStillActive(targetTab, sourceAsset) {
  return (
    state.activeModal?.type === "copy-settings" &&
    state.activeModal.targetTabId === targetTab.tabId &&
    assetKey(state.activeModal.sourceAsset) === assetKey(sourceAsset)
  );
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

function defaultAssetOperationId(action) {
  if (action.mode === "copy" && action.sourceAsset) {
    return nextAvailableAssetId(
      action.assetType,
      action.owner,
      `${action.sourceAsset.asset_id}-copy`,
    );
  }
  return nextAvailableAssetId(
    action.assetType,
    action.owner,
    `new-${action.assetType}`,
  );
}

function nextAvailableAssetId(assetType, owner, baseId) {
  const existing = new Set(
    (state.allBrowserItems || [])
      .filter(
        (item) =>
          item.item_type !== "config-file" &&
          item.asset_type === assetType &&
          item.owner_type === owner?.type &&
          item.owner_id === owner?.id,
      )
      .map((item) => item.asset_id),
  );
  if (!existing.has(baseId)) {
    return baseId;
  }
  for (let index = 2; index < 1000; index += 1) {
    const candidate = `${baseId}-${index}`;
    if (!existing.has(candidate)) {
      return candidate;
    }
  }
  return `${baseId}-${Date.now()}`;
}

function derivedAssetSourcePathName(assetType, assetId) {
  if (assetType === "manual") {
    return `${assetId}.bams`;
  }
  if (assetType === "set") {
    return assetId;
  }
  return `${assetId}.yaml`;
}

function assetCreateCopyPayload(modalState) {
  const id = modalState.id.trim();
  const pathName = modalState.derivePath
    ? derivedAssetSourcePathName(modalState.assetType, id)
    : modalState.pathName.trim();
  const targetRef = {
    owner: modalState.owner,
    kind: modalState.assetType,
    id,
  };
  const payload = {
    source_path_name: pathName,
    structural_parent: modalState.structuralParent,
  };
  if (modalState.mode === "copy") {
    payload.source_asset_ref = modalState.sourceAsset.asset_ref;
    payload.target_asset_ref = targetRef;
    payload.copy_contents = Boolean(modalState.copyContents);
  } else {
    payload.asset_ref = targetRef;
  }
  return payload;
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
  header.appendChild(
    makeElement("p", {
      text: assetCreateCopySubtitle(modalState),
    }),
  );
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
  body.appendChild(renderAssetCreateCopyValidation(modalState));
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
  actionButton.disabled =
    modalState.saving ||
    modalState.validationStatus !== "ready" ||
    modalState.validationResult?.can_save !== true;
  actionButton.addEventListener("click", () => {
    runAssetCreateCopyModalAction().catch(showError);
  });
  footer.appendChild(cancel);
  footer.appendChild(actionButton);
  dialog.appendChild(footer);
  overlay.appendChild(dialog);
  return overlay;
}

function assetCreateCopySubtitle(modalState) {
  if (modalState.mode === "copy" && modalState.sourceAsset) {
    return `${modalState.sourceAsset.asset_id} -> ${modalState.id || ""}`;
  }
  return assetOwnerText(modalState.owner);
}

function assetOwnerText(owner) {
  if (!owner) {
    return "";
  }
  return `${titleCase(owner.type)}: ${owner.id}`;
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

function renderAssetCreateCopyValidation(modalState) {
  const container = makeElement("div", { className: "asset-operation-validation" });
  if (modalState.validationStatus === "checking") {
    container.appendChild(makeElement("p", { className: "status-line", text: "Checking..." }));
    return container;
  }
  if (modalState.validationError) {
    container.appendChild(
      makeElement("p", { className: "error-line", text: modalState.validationError }),
    );
    return container;
  }
  const diagnostics = modalState.validationResult?.diagnostics || [];
  if (diagnostics.length === 0 && modalState.validationStatus === "ready") {
    container.appendChild(makeElement("p", { className: "status-line", text: "Ready." }));
    return container;
  }
  for (const diagnostic of diagnostics) {
    container.appendChild(
      makeElement("p", {
        className:
          diagnostic.severity === "error" ? "error-line" : "status-line",
        text: diagnostic.message || "Diagnostic",
      }),
    );
  }
  return container;
}

function validateAssetCreateCopyModal() {
  const modalState = state.activeModal;
  if (modalState?.type !== "asset-create-copy") {
    return;
  }
  const id = modalState.id.trim();
  modalState.validationSequence += 1;
  const sequence = modalState.validationSequence;
  if (!id) {
    modalState.validationStatus = "ready";
    modalState.validationResult = {
      can_save: false,
      diagnostics: [{ severity: "error", message: "ID cannot be empty." }],
    };
    renderActiveModal();
    return;
  }
  modalState.validationStatus = "checking";
  modalState.validationError = null;
  const endpoint =
    modalState.mode === "copy" ? "/api/assets/check-copy" : "/api/assets/check-create";
  sendJson(endpoint, assetCreateCopyPayload(modalState))
    .then((result) => {
      if (
        state.activeModal?.type !== "asset-create-copy" ||
        state.activeModal.validationSequence !== sequence
      ) {
        return;
      }
      state.activeModal.validationStatus = "ready";
      state.activeModal.validationResult = result;
      state.activeModal.validationError = null;
      renderActiveModal();
    })
    .catch((error) => {
      if (
        state.activeModal?.type !== "asset-create-copy" ||
        state.activeModal.validationSequence !== sequence
      ) {
        return;
      }
      state.activeModal.validationStatus = "error";
      state.activeModal.validationResult = null;
      state.activeModal.validationError = error.message;
      renderActiveModal();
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

function copySettingsSelectedKeys(modalState) {
  return Array.isArray(modalState.selectedSectionKeys)
    ? modalState.selectedSectionKeys
    : [];
}

function clearStructuredDraftCaches(tab) {
  if (!tab.companionState) {
    return;
  }
  delete tab.companionState.documentDraft;
  delete tab.companionState.brickGeometryDraft;
  delete tab.companionState.videoExportProfileDraft;
  delete tab.companionState.manualAnimationStyleDraft;
  delete tab.companionState.videoDraft;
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

function documentPreviewModalPageIndex(modalState, pages) {
  if (pages.length === 0) {
    return -1;
  }
  if (
    Number.isInteger(modalState.pageIndex) &&
    modalState.pageIndex >= 0 &&
    modalState.pageIndex < pages.length
  ) {
    return modalState.pageIndex;
  }
  const index = pages.findIndex(
    (page) =>
      page.preview_url === modalState.previewUrl ||
      page.page_number === modalState.pageNumber,
  );
  return index >= 0 ? index : 0;
}

function makeDocumentPreviewPageButton(text, label) {
  const button = makeElement("button", {
    className: "document-preview-page-nav-button",
    text,
    title: label,
  });
  button.type = "button";
  button.setAttribute("aria-label", label);
  return button;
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

function groupReferenceItemsByType(items) {
  const groups = new Map();
  for (const item of items) {
    const label = item.asset_type || item.kind || item.scope || "reference";
    if (!groups.has(label)) {
      groups.set(label, []);
    }
    groups.get(label).push(item);
  }
  return [...groups.entries()].sort(([left], [right]) => left.localeCompare(right));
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
  if (tab.scope === "asset" || tab.scope === "config-file") {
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
  await loadBrowserItems({ preserveScroll: false });
  syncSelectionToActiveTab();
  updateAssetSelection();
  requestAnimationFrame(scrollSelectedBrowserItemIntoView);
}

function scrollSelectedTreeNodeIntoView() {
  if (!state.selectedTreeNodeKey) {
    return;
  }
  const row = elements.structurePanel.querySelector(
    `[data-tree-node-key="${CSS.escape(state.selectedTreeNodeKey)}"]`,
  );
  row?.scrollIntoView({ block: "center", inline: "nearest" });
}

function scrollSelectedBrowserItemIntoView() {
  if (!state.selectedBrowserItemKey) {
    return;
  }
  const card = elements.assetList.querySelector(
    `[data-browser-item-key="${CSS.escape(state.selectedBrowserItemKey)}"]`,
  );
  card?.scrollIntoView({ block: "center", inline: "nearest" });
}

function renderSourcePanel(tab) {
  return renderSourceEditor(tab);
}

function renderSourceEditor(tab) {
  const editorShell = makeElement("div", {
    className: `source-editor-shell source-editor-mode-${editorMode(tab)}`,
  });
  const editor = makeElement("textarea", { className: "source-editor" });
  editor.value = tab.content;
  editor.spellcheck = false;
  const editorStatus = makeElement("div", { className: "source-editor-status" });
  updateEditorPositionStatus(editor, editorStatus);
  editor.addEventListener("input", () => {
    nextSourceDraftSequence(tab);
    tab.content = editor.value;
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
  editorShell.appendChild(editor);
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

function renderPreviewToolbar(tab) {
  if (!editorDraftPreviewSupportedForTab(tab)) {
    return null;
  }
  const toolbar = makeElement("div", { className: "preview-toolbar" });
  toolbar.dataset.previewToolbarTabId = tab.tabId;
  if (selectedPreviewMode(tab) === "ports") {
    editorPreviewRenderSnapshot(tab);
  }
  const refresh = makeActionButton("reload compact", "Refresh", "refresh");
  refresh.type = "button";
  refresh.addEventListener("click", () => {
    refreshEditorDraftPreview(tab);
  });
  const autoRefresh = makeElement("label", { className: "preview-auto-refresh" });
  const checkbox = makeElement("input");
  checkbox.type = "checkbox";
  checkbox.checked = editorPreviewAutoRefreshEnabled(tab);
  checkbox.addEventListener("change", () => {
    setEditorPreviewAutoRefresh(tab, checkbox.checked);
  });
  autoRefresh.appendChild(checkbox);
  autoRefresh.appendChild(makeElement("span", { text: "Auto-refresh" }));
  toolbar.appendChild(refresh);
  toolbar.appendChild(autoRefresh);
  if (editorPreviewIsStale(tab)) {
    toolbar.appendChild(
      makeElement("span", { className: "preview-toolbar-status", text: "Stale" }),
    );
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
      renderEditor();
      saveEditorWorkspace();
    });
    tabs.appendChild(button);
  }
  return tabs;
}

function renderPreviewModeContent(tab, mode) {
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

function renderEditorPreview(tab) {
  const preview = makeElement("div", { className: "editor-preview" });
  preview.dataset.previewAssetKey = assetKey(tab.asset);
  preview.dataset.previewTabId = tab.tabId;
  return preview;
}

function renderMaterialEditorPreview(tab) {
  const preview = makeElement("div", { className: "material-editor-preview-pane" });
  preview.appendChild(renderEditorPreview(tab));
  preview.appendChild(renderMaterialPreviewSummary(tab));
  return preview;
}

function renderMaterialPreviewSummary(tab) {
  const draft = materialDraft(tab);
  const summary = makeElement("div", { className: "material-preview-summary" });
  summary.dataset.materialPreviewSummaryTabId = tab.tabId;
  summary.appendChild(renderMaterialSwatch(draft.color, draft.opacity));
  const hex = materialPreviewDisplayHex(draft.color);
  summary.appendChild(makeElement("strong", { text: hex, title: hex }));
  const opacity = `${materialOpacityToPercent(draft.opacity)}%`;
  summary.appendChild(makeElement("span", { text: opacity, title: opacity }));
  const metallic = `M ${materialCoefficientToPercent(draft.metallic, 0)}%`;
  summary.appendChild(makeElement("span", { text: metallic, title: "Metallic" }));
  const roughness = `R ${materialCoefficientToPercent(draft.roughness, 0.65)}%`;
  summary.appendChild(makeElement("span", { text: roughness, title: "Roughness" }));
  return summary;
}

function renderVariablePreviewPane(tab) {
  const preview = makeElement("div", {
    className: "editor-preview variable-editor-preview",
  });
  const data = assetDetailData(tab);
  if (!data?.preview) {
    preview.appendChild(
      makeElement("p", {
        className: "status-line",
        text: tab.detailsStatus || "Loading variable preview...",
      }),
    );
    return preview;
  }
  renderVariablePreview({ preview: data.preview }, preview);
  return preview;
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

function renderPageFormatPreviewSvg(tab, options = {}) {
  const draft = pageFormatDraft(tab);
  const marginSet = pageFormatPreviewMargins(tab, draft);
  const metrics = pageFormatPreviewMetrics(draft, marginSet);
  const svg = makeSvgElement("svg", {
    className: `page-format-preview-svg${
      options.large ? " page-format-preview-svg-large" : ""
    }`,
    viewBox: "0 0 760 520",
    role: "img",
    "aria-label": "Page format preview",
  });
  const defs = makeSvgElement("defs");
  const marker = makeSvgElement("marker", {
    id: `page-format-arrow-${tab.tabId}`,
    viewBox: "0 0 8 8",
    refX: "4",
    refY: "4",
    markerWidth: "6",
    markerHeight: "6",
    orient: "auto-start-reverse",
  });
  marker.appendChild(makeSvgElement("path", { d: "M 0 0 L 8 4 L 0 8 z" }));
  defs.appendChild(marker);
  svg.appendChild(defs);

  svg.appendChild(
    pageFormatPreviewRect(metrics.bleedRect, "page-format-preview-bleed"),
  );
  svg.appendChild(
    pageFormatPreviewRect(metrics.pageRect, "page-format-preview-page"),
  );
  svg.appendChild(
    pageFormatPreviewRect(metrics.marginRect, "page-format-preview-margin"),
  );
  svg.appendChild(
    pageFormatPreviewRect(metrics.safeRect, "page-format-preview-safe"),
  );

  const arrowId = `url(#page-format-arrow-${tab.tabId})`;
  appendPageFormatMeasurements(svg, draft, marginSet, metrics, arrowId);
  appendPageFormatPreviewLegend(svg);
  return svg;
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
  controls.appendChild(formatField);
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

function renderDocumentExportRunningState(exportState) {
  const status = makeElement("div", { className: "document-export-running" });
  // document-export-spinner is rendered by renderOperationProgress when progress is unknown.
  status.appendChild(
    renderOperationProgress(
      exportState.progress,
      exportState.message || exportState.label || "Exporting document...",
    ),
  );
  return status;
}

function renderOperationProgress(progress, fallbackLabel) {
  const container = makeElement("div", { className: "operation-progress" });
  const label = progress?.stage_label || progress?.message || fallbackLabel;
  container.appendChild(
    makeElement("div", {
      className: "operation-progress-label",
      text: label,
    }),
  );
  const fraction = operationProgressFraction(progress);
  if (fraction == null) {
    container.appendChild(
      makeElement("span", {
        className: "preview-spinner document-export-spinner",
      }),
    );
    return container;
  }
  const bar = makeElement("div", { className: "operation-progress-bar" });
  const fill = makeElement("div", {
    className: "operation-progress-bar-fill",
  });
  fill.style.width = `${Math.max(0, Math.min(100, fraction * 100))}%`;
  bar.appendChild(fill);
  container.appendChild(bar);
  const completed = progress.stage_completed ?? progress.overall_completed;
  const total = progress.stage_total ?? progress.overall_total;
  if (completed != null && total != null) {
    container.appendChild(
      makeElement("div", {
        className: "operation-progress-meta",
        text: `${completed} / ${total}`,
      }),
    );
  }
  return container;
}

function operationProgressFraction(progress) {
  if (!progress) {
    return null;
  }
  const completed = progress.stage_completed ?? progress.overall_completed;
  const total = progress.stage_total ?? progress.overall_total;
  if (typeof completed !== "number" || typeof total !== "number" || total <= 0) {
    return null;
  }
  return completed / total;
}

function documentExportFormats() {
  return [
    ["pdf", "PDF"],
    ["docx", "DOCX"],
  ];
}

function documentExportState(tab) {
  tab.companionState ||= {};
  tab.companionState.documentExport ||= {};
  const exportState = tab.companionState.documentExport;
  exportState.format = documentExportFormat(tab);
  exportState.exportProfileId = documentExportProfileId(tab);
  exportState.status ||= "idle";
  return exportState;
}

function documentExportFormat(tab) {
  const value = tab.companionState?.documentExport?.format;
  return documentExportFormats().some(([format]) => format === value) ? value : "pdf";
}

function setDocumentExportFormat(tab, format) {
  tab.companionState ||= {};
  tab.companionState.documentExport ||= {};
  tab.companionState.documentExport.format = documentExportFormats().some(
    ([value]) => value === format,
  )
    ? format
    : "pdf";
}

function documentExportProfileId(tab) {
  const value = tab.companionState?.documentExport?.exportProfileId;
  return typeof value === "string" ? value : "";
}

function setDocumentExportProfileId(tab, profileId) {
  tab.companionState ||= {};
  tab.companionState.documentExport ||= {};
  tab.companionState.documentExport.exportProfileId = profileId || "";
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
      export_profile_id: exportProfileId,
    },
  });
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

function clearDocumentExportPoll(tab) {
  tab.companionState?.documentExport?.unsubscribeOperation?.();
  if (tab.companionState?.documentExport) {
    delete tab.companionState.documentExport.unsubscribeOperation;
  }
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

function renderVideoExportRunningState(exportState) {
  const status = makeElement("div", { className: "document-export-running" });
  // document-export-spinner is rendered by renderOperationProgress when progress is unknown.
  status.appendChild(
    renderOperationProgress(
      exportState.progress,
      exportState.message || exportState.label || "Exporting video...",
    ),
  );
  return status;
}

function videoExportState(tab) {
  tab.companionState ||= {};
  tab.companionState.videoExport ||= {};
  const exportState = tab.companionState.videoExport;
  exportState.exportProfileId = videoExportProfileId(tab);
  exportState.status ||= "idle";
  return exportState;
}

function videoExportProfileId(tab) {
  const value = tab.companionState?.videoExport?.exportProfileId;
  if (typeof value === "string" && value) {
    return value;
  }
  const assets = knownAssetsOfType("video-export-profile", tab.asset.owner_id);
  return assets[0]?.asset_id || "";
}

function setVideoExportProfileId(tab, profileId) {
  tab.companionState ||= {};
  tab.companionState.videoExport ||= {};
  tab.companionState.videoExport.exportProfileId = profileId || "";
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
      export_profile_id: exportState.exportProfileId,
    },
  });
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

function clearVideoExportPoll(tab) {
  tab.companionState?.videoExport?.unsubscribeOperation?.();
  if (tab.companionState?.videoExport) {
    delete tab.companionState.videoExport.unsubscribeOperation;
  }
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
      if (activeTab()?.tabId === tab.tabId) {
        renderEditor();
      }
    });
}

function documentPreviewStateKey(tab, snapshot) {
  return `${assetKey(tab.asset)}:document-pages:${stableStringHash(
    snapshot.content,
  )}`;
}

function pageFormatPreviewMetrics(draft, margins) {
  const viewWidth = 760;
  const viewHeight = 520;
  const pageWidth = Math.max(1, pageFormatDistanceToMillimeters(draft.pageSize.width));
  const pageHeight = Math.max(1, pageFormatDistanceToMillimeters(draft.pageSize.height));
  const bleed = pageFormatPaddingMillimeters(draft.bleed);
  const margin = pageFormatPaddingMillimeters(margins);
  const safe = pageFormatPaddingMillimeters(draft.safeArea);
  const outerWidth = Math.max(1, pageWidth + bleed.left + bleed.right);
  const outerHeight = Math.max(1, pageHeight + bleed.top + bleed.bottom);
  const lane = { left: 132, right: 132, top: 74, bottom: 96 };
  const scale = Math.min(
    (viewWidth - lane.left - lane.right) / outerWidth,
    (viewHeight - lane.top - lane.bottom) / outerHeight,
  );
  const outer = {
    x: (viewWidth - outerWidth * scale) / 2,
    y: (viewHeight - outerHeight * scale) / 2,
    width: outerWidth * scale,
    height: outerHeight * scale,
  };
  const page = {
    x: outer.x + bleed.left * scale,
    y: outer.y + bleed.top * scale,
    width: pageWidth * scale,
    height: pageHeight * scale,
  };
  return {
    viewWidth,
    viewHeight,
    scale,
    pageSize: { width: pageWidth, height: pageHeight },
    bleed,
    margin,
    safe,
    bleedRect: outer,
    pageRect: page,
    marginRect: insetRect(page, margin, scale),
    safeRect: insetRect(page, safe, scale),
  };
}

function insetRect(rect, padding, scale) {
  return {
    x: rect.x + padding.left * scale,
    y: rect.y + padding.top * scale,
    width: Math.max(0, rect.width - (padding.left + padding.right) * scale),
    height: Math.max(0, rect.height - (padding.top + padding.bottom) * scale),
  };
}

function appendPageFormatMeasurements(svg, draft, margins, metrics, arrowId) {
  const page = metrics.pageRect;
  const bleed = metrics.bleedRect;
  const safe = metrics.safeRect;
  const margin = metrics.marginRect;
  const xMid = page.x + page.width / 2;
  const yMid = page.y + page.height / 2;

  appendMeasurementLine(svg, {
    x1: page.x,
    y1: page.y + page.height + 34,
    x2: page.x + page.width,
    y2: page.y + page.height + 34,
    label: pageFormatMeasurementLabel("Width", draft.pageSize.width),
    labelX: xMid,
    labelY: page.y + page.height + 52,
    arrowId,
  });
  appendMeasurementLine(svg, {
    x1: page.x + page.width + 34,
    y1: page.y,
    x2: page.x + page.width + 34,
    y2: page.y + page.height,
    label: pageFormatMeasurementLabel("Height", draft.pageSize.height),
    labelX: page.x + page.width + 74,
    labelY: yMid,
    arrowId,
    vertical: true,
  });

  appendVerticalSideMeasurement(svg, page.x - 24, bleed.y, page.y, draft.bleed.top, "Bleed top", arrowId);
  appendVerticalSideMeasurement(svg, page.x - 24, page.y + page.height, bleed.y + bleed.height, draft.bleed.bottom, "Bleed bottom", arrowId);
  appendHorizontalSideMeasurement(svg, bleed.x, page.x, page.y - 24, draft.bleed.left, "Bleed left", arrowId);
  appendHorizontalSideMeasurement(svg, page.x + page.width, bleed.x + bleed.width, page.y - 24, draft.bleed.right, "Bleed right", arrowId);

  appendVerticalSideMeasurement(svg, page.x + page.width * 0.18, page.y, margin.y, margins.top, "Margin top", arrowId);
  appendVerticalSideMeasurement(svg, page.x + page.width * 0.18, margin.y + margin.height, page.y + page.height, margins.bottom, "Margin bottom", arrowId);
  appendHorizontalSideMeasurement(svg, page.x, margin.x, yMid - 12, margins.left, "Margin left", arrowId);
  appendHorizontalSideMeasurement(svg, margin.x + margin.width, page.x + page.width, yMid - 12, margins.right, "Margin right", arrowId);

  appendVerticalSideMeasurement(svg, page.x + page.width * 0.82, page.y, safe.y, draft.safeArea.top, "Safe top", arrowId);
  appendVerticalSideMeasurement(svg, page.x + page.width * 0.82, safe.y + safe.height, page.y + page.height, draft.safeArea.bottom, "Safe bottom", arrowId);
  appendHorizontalSideMeasurement(svg, page.x, safe.x, yMid + 18, draft.safeArea.left, "Safe left", arrowId);
  appendHorizontalSideMeasurement(svg, safe.x + safe.width, page.x + page.width, yMid + 18, draft.safeArea.right, "Safe right", arrowId);
}

function appendVerticalSideMeasurement(svg, x, y1, y2, distance, label, arrowId) {
  appendMeasurementLine(svg, {
    x1: x,
    y1,
    x2: x,
    y2,
    label: pageFormatMeasurementLabel(label, distance),
    labelX: x - 12,
    labelY: (y1 + y2) / 2,
    arrowId,
    vertical: true,
    anchor: "end",
  });
}

function appendHorizontalSideMeasurement(svg, x1, x2, y, distance, label, arrowId) {
  appendMeasurementLine(svg, {
    x1,
    y1: y,
    x2,
    y2: y,
    label: pageFormatMeasurementLabel(label, distance),
    labelX: (x1 + x2) / 2,
    labelY: y - 8,
    arrowId,
  });
}

function appendMeasurementLine(svg, options) {
  const group = makeSvgElement("g", { className: "page-format-measurement" });
  group.appendChild(
    makeSvgElement("line", {
      x1: options.x1,
      y1: options.y1,
      x2: options.x2,
      y2: options.y2,
      "marker-start": options.arrowId,
      "marker-end": options.arrowId,
    }),
  );
  const textEl = makeSvgElement("text", {
    x: options.labelX,
    y: options.labelY,
    "text-anchor": options.anchor || "middle",
  });
  if (options.vertical) {
    textEl.setAttribute(
      "transform",
      `rotate(-90 ${options.labelX} ${options.labelY})`,
    );
  }
  textEl.textContent = options.label;
  group.appendChild(textEl);
  svg.appendChild(group);
}

function appendPageFormatPreviewLegend(svg) {
  const items = [
    ["Trim", "page-format-preview-page"],
    ["Bleed", "page-format-preview-bleed"],
    ["Margins", "page-format-preview-margin"],
    ["Safe", "page-format-preview-safe"],
  ];
  const group = makeSvgElement("g", { className: "page-format-preview-legend" });
  items.forEach(([label, className], index) => {
    const y = 24 + index * 18;
    group.appendChild(
      makeSvgElement("line", {
        class: className,
        x1: 608,
        y1: y - 4,
        x2: 638,
        y2: y - 4,
      }),
    );
    const textEl = makeSvgElement("text", { x: 646, y });
    textEl.textContent = label;
    group.appendChild(textEl);
  });
  svg.appendChild(group);
}

function pageFormatPreviewRect(rect, className) {
  return makeSvgElement("rect", {
    class: className,
    x: rect.x,
    y: rect.y,
    width: rect.width,
    height: rect.height,
  });
}

function pageFormatPaddingMillimeters(padding) {
  const normalized = normalizePageFormatPadding(padding);
  return {
    top: pageFormatDistanceToMillimeters(normalized.top),
    right: pageFormatDistanceToMillimeters(normalized.right),
    bottom: pageFormatDistanceToMillimeters(normalized.bottom),
    left: pageFormatDistanceToMillimeters(normalized.left),
  };
}

function pageFormatMeasurementLabel(label, distance) {
  const normalized = normalizePageFormatDistance(distance);
  return `${label}: ${normalized.value} ${pageFormatDistanceUnitLabel(normalized.unit)}`;
}

function pageFormatPreviewPageOptions(draft) {
  const options = ["default"];
  if (draft.margins.odd) {
    options.push("odd");
  }
  if (draft.margins.even) {
    options.push("even");
  }
  return options;
}

function pageFormatPreviewPageLabel(value) {
  return {
    default: "Default",
    odd: "Odd pages",
    even: "Even pages",
  }[value] || "Default";
}

function pageFormatPreviewPage(tab, draft = pageFormatDraft(tab)) {
  tab.companionState ||= {};
  const available = pageFormatPreviewPageOptions(draft);
  if (available.includes(tab.companionState.pageFormatPreviewPage)) {
    return tab.companionState.pageFormatPreviewPage;
  }
  tab.companionState.pageFormatPreviewPage = available[0];
  return tab.companionState.pageFormatPreviewPage;
}

function setPageFormatPreviewPage(tab, value) {
  tab.companionState ||= {};
  tab.companionState.pageFormatPreviewPage = value;
}

function pageFormatPreviewMargins(tab, draft = pageFormatDraft(tab)) {
  const selected = pageFormatPreviewPage(tab, draft);
  return draft.margins[selected] || draft.margins.default;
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

function makeSvgElement(tagName, attributes = {}) {
  const element = document.createElementNS("http://www.w3.org/2000/svg", tagName);
  for (const [name, value] of Object.entries(attributes)) {
    element.setAttribute(name === "className" ? "class" : name, String(value));
  }
  return element;
}

function renderPresetPreviewPlaceholder(tab) {
  const preview = makeElement("div", {
    className: "editor-preview preset-preview-placeholder",
  });
  const iconName = tab.scope === "asset" ? assetIconName(tab.asset.asset_type) : "scene-preset";
  preview.appendChild(createIcon(iconName, "asset-card-preview-icon"));
  preview.appendChild(
    makeElement("p", {
      className: "status-line",
      text: "Simulated preset preview pending.",
    }),
  );
  return preview;
}

function renderStructuredEditorPanel(tab) {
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
  card.appendChild(renderAssetSettingsCopyTarget(tab));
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
    case "manual-animation-style":
      card.appendChild(renderManualAnimationStyleEditor(tab));
      break;
    case "manual-style":
      card.appendChild(renderManualStyleEditor(tab));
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
    className: "structured-editor-controls set-details-editor",
  });

  const slugField = makeElement("label", { className: "structured-field" });
  slugField.appendChild(makeElement("span", { text: "Slug" }));
  const slugInput = makeElement("input", {
    className: "structured-input set-slug-input",
  });
  slugInput.type = "text";
  slugInput.value = draft.slug;
  slugInput.addEventListener("input", () => {
    updateSetDraft(
      tab,
      draft,
      (next) => {
        next.slug = slugInput.value;
      },
      "Set slug updated.",
      { rerender: false },
    );
  });
  slugField.appendChild(slugInput);
  controls.appendChild(slugField);

  const descriptionField = makeElement("label", {
    className: "structured-field set-description-field",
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
  bricks.appendChild(renderSetBrickList(tab, draft));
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
  row.appendChild(handle);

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

  const countField = makeElement("label", {
    className: "structured-field set-brick-count-field",
  });
  countField.appendChild(makeElement("span", { text: "Count" }));
  const countInput = makeElement("input", {
    className: "structured-input set-brick-count-input",
  });
  countInput.type = "number";
  countInput.min = "1";
  countInput.step = "1";
  countInput.value = brick.count;
  countInput.addEventListener("input", () => {
    updateSetBrick(
      tab,
      draft,
      index,
      (nextBrick) => {
        nextBrick.count = countInput.value;
      },
      "Set brick count updated.",
      { rerender: false },
    );
  });
  countField.appendChild(countInput);
  row.appendChild(countField);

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
    setDetailDataFromDraft(tab, normalized),
    status,
    { ...options, draftKey: "set", normalizedDraft: normalized },
  );
}

function setupSetBrickDragSource(element, tab, index) {
  element.draggable = true;
  element.addEventListener("dragstart", (event) => {
    const row = element.closest(".set-brick-editor");
    if (row) {
      const rect = row.getBoundingClientRect();
      event.dataTransfer.setDragImage(
        row,
        event.clientX - rect.left,
        event.clientY - rect.top,
      );
    }
    const payload = { tabId: tab.tabId, index };
    state.activeSetBrickDrag = payload;
    event.dataTransfer.effectAllowed = "copyMove";
    event.dataTransfer.setData(setBrickDragMimeType, JSON.stringify(payload));
    row?.classList.add("dragging");
  });
  element.addEventListener("dragend", () => {
    element.closest(".set-brick-editor")?.classList.remove("dragging");
    state.activeSetBrickDrag = null;
  });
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

function setBrickDropMode(event, tab) {
  if (eventHasSetBrickDrag(event)) {
    const payload = setBrickDropPayload(event);
    return payload?.tabId === tab.tabId ? "move" : "rejected";
  }
  if (eventHasAssetDrag(event)) {
    return assetDropAccepted(event, ["materialized-brick"]) ? "copy" : "rejected";
  }
  return null;
}

function eventHasSetBrickDrag(event) {
  return (
    Boolean(state.activeSetBrickDrag) ||
    Array.from(event.dataTransfer?.types || []).includes(setBrickDragMimeType)
  );
}

function setBrickDropPayload(event) {
  const raw = event.dataTransfer?.getData(setBrickDragMimeType);
  if (!raw) {
    return state.activeSetBrickDrag;
  }
  try {
    const payload = JSON.parse(raw);
    return payload.tabId && Number.isInteger(payload.index)
      ? payload
      : state.activeSetBrickDrag;
  } catch (_error) {
    return state.activeSetBrickDrag;
  }
}

function moveSetBrick(draft, fromIndex, targetIndex) {
  const next = cloneSetDraft(draft);
  if (fromIndex < 0 || fromIndex >= next.bricks.length) {
    return next;
  }
  const [brick] = next.bricks.splice(fromIndex, 1);
  const adjustedIndex = fromIndex < targetIndex ? targetIndex - 1 : targetIndex;
  next.bricks.splice(
    Math.max(0, Math.min(adjustedIndex, next.bricks.length)),
    0,
    brick,
  );
  return next;
}

function copySetBrick(draft, fromIndex, targetIndex) {
  const next = cloneSetDraft(draft);
  if (fromIndex < 0 || fromIndex >= next.bricks.length) {
    return next;
  }
  const brick = JSON.parse(JSON.stringify(next.bricks[fromIndex]));
  brick.alias = uniqueSetBrickCopyAlias(
    brick.alias || brick.materializedBrickId,
    setBrickAliases(next),
  );
  next.bricks.splice(
    Math.max(0, Math.min(targetIndex, next.bricks.length)),
    0,
    brick,
  );
  return next;
}

function insertSetBrick(draft, index, materializedBrickId) {
  const next = cloneSetDraft(draft);
  next.bricks.splice(
    Math.max(0, Math.min(index, next.bricks.length)),
    0,
    defaultSetBrick(materializedBrickId, setBrickAliases(next)),
  );
  return next;
}

function defaultSetBrick(materializedBrickId, aliases = []) {
  return {
    alias: uniqueSetBrickAlias(setBrickAliasBase(materializedBrickId), aliases),
    materializedBrickId: materializedBrickId || "",
    count: "1",
  };
}

function renderConnectionPrimitiveEditor(tab) {
  const section = makeCompanionSection("Rotation symmetry");
  const draft = connectionPrimitiveDraft(tab);
  const controls = makeElement("div", {
    className: "structured-editor-controls connection-primitive-editor",
  });

  const typeField = makeElement("label", { className: "structured-field" });
  typeField.appendChild(makeElement("span", { text: "Type" }));
  const typeSelect = makeElement("select", {
    className: "structured-select rotation-symmetry-type-select",
  });
  for (const type of ["continuous", "discrete"]) {
    const option = makeElement("option", { text: titleCase(type) });
    option.value = type;
    option.selected = draft.rotationSymmetryType === type;
    typeSelect.appendChild(option);
  }
  typeSelect.addEventListener("change", () => {
    applyConnectionPrimitiveDraft(
      tab,
      {
        ...connectionPrimitiveDraft(tab),
        rotationSymmetryType: typeSelect.value,
      },
      "Rotation symmetry updated.",
    );
  });
  typeField.appendChild(typeSelect);
  controls.appendChild(typeField);

  if (draft.rotationSymmetryType === "discrete") {
    const countField = makeElement("label", { className: "structured-field" });
    countField.appendChild(makeElement("span", { text: "Rotation count" }));
    const countInput = makeElement("input", {
      className: "structured-input rotation-count-input",
    });
    countInput.type = "number";
    countInput.min = "1";
    countInput.step = "1";
    countInput.value = String(draft.rotationCount);
    countInput.addEventListener("change", () => {
      applyConnectionPrimitiveDraft(
        tab,
        {
          ...connectionPrimitiveDraft(tab),
          rotationSymmetryType: "discrete",
          rotationCount: countInput.value,
        },
        "Rotation count updated.",
      );
    });
    countField.appendChild(countInput);
    controls.appendChild(countField);
  }

  section.appendChild(controls);
  return section;
}

function renderConnectionPortEditor(tab) {
  const draft = connectionPortDraft(tab);
  return [
    renderConnectionPortPlacementSection(
      tab,
      draft,
      "provided",
      "Provided primitives",
    ),
    renderConnectionPortPlacementSection(
      tab,
      draft,
      "accepted",
      "Accepted primitives",
    ),
    renderConnectionPortEnactmentsSection(tab, draft),
  ];
}

function renderConnectionPortEnactmentsSection(tab, draft) {
  const section = makeCompanionSection("Enactments");
  const list = makeElement("div", {
    className: "connection-port-placement-list connection-port-enactment-list",
  });
  for (const [index, enactment] of (draft.enactments || []).entries()) {
    list.appendChild(
      renderConnectionPortEnactmentEditor(tab, draft, enactment, index),
    );
  }
  const addBox = makeElement("section", {
    className: "connection-port-enactment-add-box transformation-step-add-box",
  });
  const actions = makeElement("div", { className: "transformation-step-add-actions" });
  const button = makeElement("button", { className: "transformation-add-button" });
  button.type = "button";
  button.appendChild(createIcon("connection-port", "transformation-add-button-icon"));
  button.appendChild(makeElement("span", { text: "Add enactment" }));
  button.addEventListener("click", () => {
    updateConnectionPortDraft(
      tab,
      (next) => {
        next.enactments.push(defaultConnectionPortEnactment());
      },
      "Connection enactment added.",
    );
  });
  actions.appendChild(button);
  addBox.appendChild(actions);
  list.appendChild(addBox);
  section.appendChild(list);
  return section;
}

function renderConnectionPortEnactmentEditor(tab, draft, enactment, index) {
  const row = makeElement("section", { className: "connection-port-enactment" });
  const header = makeElement("div", { className: "connection-port-enactment-header" });
  const nameField = makeElement("label", { className: "structured-field" });
  nameField.appendChild(makeElement("span", { text: "Name" }));
  const nameInput = makeElement("input", {
    className: "structured-input connection-port-enactment-name-input",
  });
  nameInput.value = enactment.name || "";
  nameInput.placeholder = "Default";
  nameInput.addEventListener("change", () => {
    updateConnectionPortEnactment(
      tab,
      draft,
      index,
      (nextEnactment) => {
        nextEnactment.name = nameInput.value.trim();
      },
      "Connection enactment name updated.",
    );
  });
  nameField.appendChild(nameInput);
  header.appendChild(nameField);
  const roleField = makeElement("label", { className: "structured-field" });
  roleField.appendChild(makeElement("span", { text: "Role" }));
  const roleSelect = makeElement("select", { className: "structured-select" });
  for (const role of ["provider", "acceptor"]) {
    const option = makeElement("option", { text: titleCase(role) });
    option.value = role;
    option.selected = enactment.subjectRole === role;
    roleSelect.appendChild(option);
  }
  roleSelect.addEventListener("change", () => {
    updateConnectionPortEnactment(
      tab,
      draft,
      index,
      (nextEnactment) => {
        nextEnactment.subjectRole = roleSelect.value;
      },
      "Connection enactment role updated.",
    );
  });
  roleField.appendChild(roleSelect);
  header.appendChild(roleField);
  const removeButton = makeIconButton("trash", "Remove enactment");
  removeButton.classList.add("danger");
  removeButton.addEventListener("click", () => {
    updateConnectionPortDraft(
      tab,
      (next) => {
        next.enactments.splice(index, 1);
      },
      "Connection enactment removed.",
    );
  });
  header.appendChild(removeButton);
  row.appendChild(header);
  const steps = renderTransformationEditor(tab, {
    scopeKey: `${tab.tabId}:connection-port-enactment:${index}`,
    steps: enactment.steps,
    getSteps: () => connectionPortDraft(tab).enactments[index]?.steps || [],
    onChange: (steps, status, options = {}) => {
      updateConnectionPortEnactment(
        tab,
        draft,
        index,
        (nextEnactment) => {
          nextEnactment.steps = steps;
        },
        status,
        options,
      );
    },
  });
  const transformation = makeElement("div", {
    className: "connection-port-enactment-transformation",
  });
  transformation.appendChild(steps);
  row.appendChild(transformation);
  return row;
}

function renderConnectionPortPlacementSection(tab, draft, listKey, title) {
  const section = makeCompanionSection(title);
  const placements = draft[connectionPortListProperty(listKey)] || [];
  const list = makeElement("div", {
    className: `connection-port-placement-list connection-port-placement-list-${listKey}`,
  });
  for (const [index, placement] of placements.entries()) {
    list.appendChild(
      renderConnectionPortPlacementInsertZone(tab, draft, listKey, index),
    );
    list.appendChild(
      renderConnectionPortPlacementEditor(tab, draft, listKey, placement, index),
    );
  }
  list.appendChild(renderConnectionPortPlacementAddBox(tab, draft, listKey, placements));
  section.appendChild(list);
  return section;
}

function renderConnectionPortPlacementAddBox(tab, draft, listKey, placements) {
  const box = makeElement("section", {
    className: "connection-port-placement connection-port-placement-add-box",
  });
  const actions = makeElement("div", { className: "transformation-step-add-actions" });
  const button = makeElement("button", { className: "transformation-add-button" });
  button.type = "button";
  button.appendChild(
    createIcon("connection-primitive", "transformation-add-button-icon"),
  );
  button.appendChild(makeElement("span", { text: "Add primitive" }));
  button.addEventListener("click", () => {
    const currentDraft = connectionPortDraft(tab);
    applyConnectionPortDraft(
      tab,
      insertConnectionPortPrimitivePlacement(
        currentDraft,
        listKey,
        currentDraft[connectionPortListProperty(listKey)].length,
        "",
      ),
      "Connection primitive placement added.",
    );
  });
  actions.appendChild(button);
  box.appendChild(actions);
  setupConnectionPortPlacementDropTarget(
    box,
    tab,
    draft,
    listKey,
    placements.length,
    { internalDropBehavior: "copy" },
  );
  return box;
}

function renderConnectionPortPlacementEditor(tab, draft, listKey, placement, index) {
  const row = makeElement("section", { className: "connection-port-placement" });
  const handle = makeIconButton("drag-handle", "Drag to reorder");
  handle.classList.add("connection-port-placement-drag-handle");
  setupConnectionPortPlacementDragSource(handle, tab, listKey, index);
  row.appendChild(handle);

  row.appendChild(
    renderEditableAssetReference(tab, {
      assetType: "connection-primitive",
      value: placement.primitiveId,
      required: true,
      placeholder: "Select connection primitive",
      onChange: (assetId) => {
        updateConnectionPortPlacement(
          tab,
          draft,
          listKey,
          index,
          (nextPlacement) => {
            nextPlacement.primitiveId = assetId;
          },
          "Connection primitive reference updated.",
        );
      },
    }),
  );
  row.appendChild(makeElement("div", { className: "connection-port-placement-separator" }));
  row.appendChild(
    renderFormulaGroup("Frame origin", [
      ["x", placement.frame.origin.x, (value) =>
        updateConnectionPortPlacementFormula(
          tab,
          draft,
          listKey,
          index,
          ["frame", "origin", "x"],
          value,
        )],
      ["y", placement.frame.origin.y, (value) =>
        updateConnectionPortPlacementFormula(
          tab,
          draft,
          listKey,
          index,
          ["frame", "origin", "y"],
          value,
        )],
      ["z", placement.frame.origin.z, (value) =>
        updateConnectionPortPlacementFormula(
          tab,
          draft,
          listKey,
          index,
          ["frame", "origin", "z"],
          value,
        )],
    ]),
  );
  row.appendChild(makeElement("div", { className: "connection-port-placement-separator" }));
  row.appendChild(
    renderFormulaGroup("Frame direction", [
      ["dx", placement.frame.direction.dx, (value) =>
        updateConnectionPortPlacementFormula(
          tab,
          draft,
          listKey,
          index,
          ["frame", "direction", "dx"],
          value,
        )],
      ["dy", placement.frame.direction.dy, (value) =>
        updateConnectionPortPlacementFormula(
          tab,
          draft,
          listKey,
          index,
          ["frame", "direction", "dy"],
          value,
        )],
      ["dz", placement.frame.direction.dz, (value) =>
        updateConnectionPortPlacementFormula(
          tab,
          draft,
          listKey,
          index,
          ["frame", "direction", "dz"],
          value,
        )],
    ]),
  );
  row.appendChild(makeElement("div", { className: "connection-port-placement-separator" }));
  row.appendChild(
    renderFormulaGroup("Reference direction", [
      ["dx", placement.frame.referenceDirection.dx, (value) =>
        updateConnectionPortPlacementFormula(
          tab,
          draft,
          listKey,
          index,
          ["frame", "referenceDirection", "dx"],
          value,
        )],
      ["dy", placement.frame.referenceDirection.dy, (value) =>
        updateConnectionPortPlacementFormula(
          tab,
          draft,
          listKey,
          index,
          ["frame", "referenceDirection", "dy"],
          value,
        )],
      ["dz", placement.frame.referenceDirection.dz, (value) =>
        updateConnectionPortPlacementFormula(
          tab,
          draft,
          listKey,
          index,
          ["frame", "referenceDirection", "dz"],
          value,
        )],
    ]),
  );
  row.appendChild(makeElement("div", { className: "connection-port-placement-separator" }));
  row.appendChild(
    renderFormulaGroup("Rotation", [
      ["angle", placement.rotationOffset, (value) =>
        updateConnectionPortPlacementFormula(
          tab,
          draft,
          listKey,
          index,
          ["rotationOffset"],
          value,
        )],
    ]),
  );

  const removeButton = makeIconButton("trash", "Remove primitive placement");
  removeButton.classList.add("danger");
  removeButton.addEventListener("click", () => {
    updateConnectionPortDraft(
      tab,
      (next) => {
        next[connectionPortListProperty(listKey)].splice(index, 1);
      },
      "Connection primitive placement removed.",
    );
  });
  row.appendChild(makeAssetReferenceAlignedActions(removeButton));
  return row;
}

function updateConnectionPortPlacementFormula(
  tab,
  draft,
  listKey,
  index,
  path,
  value,
) {
  updateConnectionPortPlacement(
    tab,
    draft,
    listKey,
    index,
    (placement) => setConnectionPortPlacementValue(placement, path, value),
    "Connection primitive placement updated.",
    { rerender: false },
  );
}

function updateConnectionPortPlacement(
  tab,
  draft,
  listKey,
  index,
  updater,
  status,
  options = {},
) {
  const next = cloneConnectionPortDraft(connectionPortDraft(tab));
  const placement = next[connectionPortListProperty(listKey)]?.[index];
  if (!placement) {
    return;
  }
  updater(placement);
  applyConnectionPortDraft(tab, next, status, options);
}

function updateConnectionPortEnactment(
  tab,
  draft,
  index,
  updater,
  status,
  options = {},
) {
  const next = cloneConnectionPortDraft(connectionPortDraft(tab));
  const enactment = next.enactments?.[index];
  if (!enactment) {
    return;
  }
  updater(enactment);
  applyConnectionPortDraft(tab, next, status, options);
}

function updateConnectionPortDraft(tab, updater, status, options = {}) {
  const next = cloneConnectionPortDraft(connectionPortDraft(tab));
  updater(next);
  applyConnectionPortDraft(tab, next, status, options);
}

function setConnectionPortPlacementValue(placement, path, value) {
  let target = placement;
  for (const segment of path.slice(0, -1)) {
    target = target?.[segment];
  }
  if (target) {
    target[path.at(-1)] = value;
  }
}

function renderConnectionPortPlacementInsertZone(
  tab,
  draft,
  listKey,
  index,
) {
  const zone = makeElement("div", {
    className: "connection-port-placement-insert-zone",
  });
  setupConnectionPortPlacementDropTarget(zone, tab, draft, listKey, index);
  return zone;
}

function setupConnectionPortPlacementDragSource(element, tab, listKey, index) {
  element.draggable = true;
  element.addEventListener("dragstart", (event) => {
    const row = element.closest(".connection-port-placement");
    if (row) {
      const rect = row.getBoundingClientRect();
      event.dataTransfer.setDragImage(
        row,
        event.clientX - rect.left,
        event.clientY - rect.top,
      );
    }
    const payload = { tabId: tab.tabId, listKey, index };
    state.activeConnectionPortPlacementDrag = payload;
    event.dataTransfer.effectAllowed = "copyMove";
    event.dataTransfer.setData(
      connectionPortPlacementDragMimeType,
      JSON.stringify(payload),
    );
    row?.classList.add("dragging");
  });
  element.addEventListener("dragend", () => {
    element.closest(".connection-port-placement")?.classList.remove("dragging");
    state.activeConnectionPortPlacementDrag = null;
  });
}

function setupConnectionPortPlacementDropTarget(
  zone,
  tab,
  draft,
  listKey,
  index,
  options = {},
) {
  const leaveTarget = () => {
    zone.classList.remove("drag-over", "drag-rejected");
  };
  const dropMode = (event) => connectionPortPlacementDropMode(event, tab);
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
      const payload = connectionPortPlacementDropPayload(event);
      if (!payload || payload.tabId !== tab.tabId) {
        return;
      }
      const currentDraft = connectionPortDraft(tab);
      const targetIndex =
        internalDropBehavior === "copy"
          ? currentDraft[connectionPortListProperty(listKey)].length
          : index;
      applyConnectionPortDraft(
        tab,
        internalDropBehavior === "copy"
          ? copyConnectionPortPlacement(
              currentDraft,
              payload.listKey,
              payload.index,
              listKey,
              targetIndex,
            )
          : moveConnectionPortPlacement(
              currentDraft,
              payload.listKey,
              payload.index,
              listKey,
              targetIndex,
            ),
        internalDropBehavior === "copy"
          ? "Connection primitive placement copied."
          : "Connection primitive placement moved.",
      );
      return;
    }
    const payload = assetDropPayload(event);
    if (!payload || payload.asset_type !== "connection-primitive") {
      return;
    }
    applyConnectionPortDraft(
      tab,
      insertConnectionPortPrimitivePlacement(
        connectionPortDraft(tab),
        listKey,
        index,
        payload.asset_id,
      ),
      "Connection primitive placement added.",
    );
  });
}

function connectionPortPlacementDropMode(event, tab) {
  if (eventHasConnectionPortPlacementDrag(event)) {
    const payload = connectionPortPlacementDropPayload(event);
    return payload?.tabId === tab.tabId ? "move" : "rejected";
  }
  if (eventHasAssetDrag(event)) {
    return assetDropAccepted(event, ["connection-primitive"]) ? "copy" : "rejected";
  }
  return null;
}

function eventHasConnectionPortPlacementDrag(event) {
  return (
    Boolean(state.activeConnectionPortPlacementDrag) ||
    Array.from(event.dataTransfer?.types || []).includes(
      connectionPortPlacementDragMimeType,
    )
  );
}

function connectionPortPlacementDropPayload(event) {
  const raw = event.dataTransfer?.getData(connectionPortPlacementDragMimeType);
  if (!raw) {
    return state.activeConnectionPortPlacementDrag;
  }
  try {
    const payload = JSON.parse(raw);
    return payload.tabId &&
      ["provided", "accepted"].includes(payload.listKey) &&
      Number.isInteger(payload.index)
      ? payload
      : state.activeConnectionPortPlacementDrag;
  } catch (_error) {
    return state.activeConnectionPortPlacementDrag;
  }
}

function moveConnectionPortPlacement(
  draft,
  sourceListKey,
  sourceIndex,
  targetListKey,
  targetIndex,
) {
  const next = cloneConnectionPortDraft(draft);
  const source = next[connectionPortListProperty(sourceListKey)];
  const target = next[connectionPortListProperty(targetListKey)];
  if (!source || !target || sourceIndex < 0 || sourceIndex >= source.length) {
    return next;
  }
  const [placement] = source.splice(sourceIndex, 1);
  const adjustedIndex =
    sourceListKey === targetListKey && sourceIndex < targetIndex
      ? targetIndex - 1
      : targetIndex;
  target.splice(Math.max(0, Math.min(adjustedIndex, target.length)), 0, placement);
  return next;
}

function copyConnectionPortPlacement(
  draft,
  sourceListKey,
  sourceIndex,
  targetListKey,
  targetIndex,
) {
  const next = cloneConnectionPortDraft(draft);
  const source = next[connectionPortListProperty(sourceListKey)];
  const target = next[connectionPortListProperty(targetListKey)];
  if (!source || !target || sourceIndex < 0 || sourceIndex >= source.length) {
    return next;
  }
  target.splice(
    Math.max(0, Math.min(targetIndex, target.length)),
    0,
    normalizeConnectionPortPlacement(source[sourceIndex]),
  );
  return next;
}

function insertConnectionPortPrimitivePlacement(draft, listKey, index, primitiveId) {
  const next = cloneConnectionPortDraft(draft);
  const placements = next[connectionPortListProperty(listKey)];
  placements.splice(
    Math.max(0, Math.min(index, placements.length)),
    0,
    defaultConnectionPortPlacement(primitiveId),
  );
  return next;
}

function renderBrickGeometryEditor(tab) {
  const draft = brickGeometryDraft(tab);
  const fragment = document.createDocumentFragment();

  const modelSection = makeCompanionSection("Model");
  const filenameField = makeElement("label", { className: "structured-field" });
  filenameField.appendChild(makeElement("span", { text: "Filename" }));
  const filenameInput = makeElement("input", {
    className: "structured-input brick-geometry-filename-input",
  });
  filenameInput.type = "text";
  filenameInput.value = draft.filename;
  filenameInput.addEventListener("input", () => {
    updateBrickGeometryDraft(tab, draft, (next) => {
      next.filename = filenameInput.value;
    }, "Model filename updated.", { rerender: false });
  });
  filenameField.appendChild(filenameInput);
  modelSection.appendChild(filenameField);
  fragment.appendChild(modelSection);

  const offsetSection = makeCompanionSection("Offset");
  offsetSection.appendChild(
    renderTransformationEditor(tab, {
      scopeKey: `${tab.tabId}:brick-geometry-offset`,
      steps: draft.offsetSteps,
      getSteps: () => brickGeometryDraft(tab).offsetSteps,
      onChange: (steps, status, options = {}) =>
        updateBrickGeometryDraft(
          tab,
          draft,
          (next) => {
            next.offsetSteps = steps;
          },
          status,
          options,
        ),
    }),
  );
  fragment.appendChild(offsetSection);

  const portsSection = makeCompanionSection("Connection ports");
  portsSection.appendChild(renderBrickGeometryConnectionList(tab, draft));
  fragment.appendChild(portsSection);
  return fragment;
}

function renderBrickGeometryConnectionList(tab, draft) {
  const list = makeElement("div", { className: "brick-geometry-connection-list" });
  for (const [index, connection] of draft.connections.entries()) {
    list.appendChild(renderBrickGeometryConnectionInsertZone(tab, draft, index));
    list.appendChild(renderBrickGeometryConnectionEditor(tab, draft, connection, index));
  }
  list.appendChild(renderBrickGeometryConnectionAddBox(tab, draft));
  return list;
}

function renderBrickGeometryConnectionAddBox(tab, draft) {
  const box = makeElement("section", {
    className: "brick-geometry-connection-editor brick-geometry-connection-add-box",
  });
  const actions = makeElement("div", { className: "transformation-step-add-actions" });
  const button = makeElement("button", { className: "transformation-add-button" });
  button.type = "button";
  button.appendChild(createIcon("connection-port", "transformation-add-button-icon"));
  button.appendChild(makeElement("span", { text: "Add connection port" }));
  button.addEventListener("click", () => {
    const currentDraft = brickGeometryDraft(tab);
    applyBrickGeometryDraft(
      tab,
      insertBrickGeometryConnection(currentDraft, currentDraft.connections.length, ""),
      "Connection port added.",
    );
  });
  actions.appendChild(button);
  box.appendChild(actions);
  setupBrickGeometryConnectionDropTarget(box, tab, draft, draft.connections.length, {
    internalDropBehavior: "copy",
  });
  return box;
}

function renderBrickGeometryConnectionEditor(tab, draft, connection, index) {
  const expanded = brickGeometryConnectionExpanded(tab, connection);
  const row = makeElement("section", {
    className: `brick-geometry-connection-editor${expanded ? " expanded" : ""}`,
  });
  const header = makeElement("div", {
    className: "brick-geometry-connection-header",
  });

  const handle = makeIconButton("drag-handle", "Drag to reorder");
  handle.classList.add("brick-geometry-connection-drag-handle");
  setupBrickGeometryConnectionDragSource(handle, tab, index);
  header.appendChild(handle);

  const nameField = makeElement("label", {
    className: "structured-field brick-geometry-connection-name-field",
  });
  nameField.appendChild(makeElement("span", { text: "Name" }));
  const nameInput = makeElement("input", {
    className: "structured-input brick-geometry-connection-name-input",
  });
  nameInput.type = "text";
  nameInput.value = connection.name;
  nameInput.addEventListener("input", () => {
    updateBrickGeometryConnection(
      tab,
      draft,
      index,
      (nextConnection) => {
        nextConnection.name = nameInput.value;
      },
      "Connection name updated.",
      { rerender: false },
    );
  });
  nameField.appendChild(nameInput);
  header.appendChild(nameField);

  header.appendChild(
    renderEditableAssetReference(tab, {
      assetType: "connection-port",
      value: connection.connectionPortId,
      required: true,
      placeholder: "Select connection port",
      onChange: (assetId) => {
        updateBrickGeometryConnection(
          tab,
          draft,
          index,
          (nextConnection) => {
            nextConnection.connectionPortId = assetId;
          },
          "Connection port reference updated.",
        );
      },
    }),
  );

  const expandButton = makeIconButton(
    "transform-template",
    expanded ? "Collapse transformation" : "Expand transformation",
  );
  expandButton.classList.add("brick-geometry-connection-transform-toggle");
  expandButton.classList.toggle("active", expanded);
  expandButton.setAttribute("aria-pressed", expanded ? "true" : "false");
  expandButton.addEventListener("click", () => {
    setBrickGeometryConnectionExpanded(tab, connection.uiKey, !expanded);
    renderEditor();
    saveEditorWorkspace();
  });

  const removeButton = makeIconButton("trash", "Remove connection port");
  removeButton.classList.add("danger");
  removeButton.addEventListener("click", () => {
    updateBrickGeometryDraft(
      tab,
      draft,
      (next) => {
        next.connections.splice(index, 1);
      },
      "Connection port removed.",
    );
  });
  header.appendChild(makeAssetReferenceAlignedActions(expandButton, removeButton));
  row.appendChild(header);

  if (expanded) {
    const transform = makeElement("div", {
      className: "brick-geometry-connection-transformation",
    });
    transform.appendChild(
      renderTransformationEditor(tab, {
        scopeKey: `${tab.tabId}:brick-geometry-connection:${connection.uiKey}`,
        steps: connection.offsetSteps,
        getSteps: () => brickGeometryDraft(tab).connections[index]?.offsetSteps || [],
        onChange: (steps, status, options = {}) =>
          updateBrickGeometryConnection(
            tab,
            draft,
            index,
            (nextConnection) => {
              nextConnection.offsetSteps = steps;
            },
            status,
            options,
          ),
      }),
    );
    row.appendChild(transform);
  }

  setupBrickGeometryConnectionRowDropTarget(row, tab, draft, index);
  return row;
}

function renderBrickGeometryConnectionInsertZone(tab, draft, index) {
  const zone = makeElement("div", {
    className: "brick-geometry-connection-insert-zone",
  });
  setupBrickGeometryConnectionDropTarget(zone, tab, draft, index);
  return zone;
}

function updateBrickGeometryConnection(tab, draft, index, updater, status, options = {}) {
  updateBrickGeometryDraft(
    tab,
    draft,
    (next) => {
      const connection = next.connections[index];
      if (connection) {
        updater(connection);
      }
    },
    status,
    options,
  );
}

function updateBrickGeometryDraft(tab, draft, updater, status, options = {}) {
  const next = cloneBrickGeometryDraft(brickGeometryDraft(tab));
  updater(next);
  applyBrickGeometryDraft(tab, next, status, options);
}

function brickGeometryConnectionExpanded(tab, connection) {
  tab.companionState ||= {};
  tab.companionState.brickGeometryConnectionExpansion ||= {};
  return Boolean(tab.companionState.brickGeometryConnectionExpansion[connection.uiKey]);
}

function setBrickGeometryConnectionExpanded(tab, uiKey, expanded) {
  tab.companionState ||= {};
  tab.companionState.brickGeometryConnectionExpansion ||= {};
  tab.companionState.brickGeometryConnectionExpansion[uiKey] = Boolean(expanded);
}

function renderMaterialEditor(tab) {
  const section = makeCompanionSection("Material");
  const draft = materialDraft(tab);
  const editor = makeElement("div", {
    className: "structured-editor-controls material-editor",
  });

  editor.appendChild(
    renderStructuredTextInput("Type", draft.type, (value) => {
      updateMaterialDraft(
        tab,
        (next) => {
          next.type = value;
        },
        "Material type updated.",
        { rerender: false },
      );
    }),
  );

  const colorField = makeElement("label", {
    className: "structured-field material-color-field",
  });
  colorField.appendChild(makeElement("span", { text: "Color" }));
  const colorControls = makeElement("div", { className: "material-color-controls" });
  const colorInput = makeElement("input", { className: "material-color-picker" });
  colorInput.type = "color";
  colorInput.value = draft.color;
  colorInput.addEventListener("input", () => {
    updateMaterialDraft(
      tab,
      (next) => {
        next.color = normalizeRgbHexColor(colorInput.value) || "#FFFFFF";
      },
      "Material color updated.",
      { rerender: false },
    );
  });
  colorControls.appendChild(colorInput);
  colorField.appendChild(colorControls);
  editor.appendChild(colorField);

  editor.appendChild(renderMaterialOpacityEditor(tab, draft));
  editor.appendChild(
    renderMaterialCoefficientEditor(tab, draft, {
      label: "Metallic",
      field: "metallic",
      fallback: 0,
      status: "Material metallic coefficient updated.",
    }),
  );
  editor.appendChild(
    renderMaterialCoefficientEditor(tab, draft, {
      label: "Roughness",
      field: "roughness",
      fallback: 0.65,
      status: "Material roughness coefficient updated.",
    }),
  );
  section.appendChild(editor);

  const vendor = makeCompanionSection("Vendor info");
  const vendorEditor = makeElement("div", {
    className: "structured-editor-controls material-vendor-editor",
  });
  vendorEditor.appendChild(
    renderStructuredTextInput(
      "Vendor name",
      draft.vendorInfo.vendorName,
      (value) => {
        updateMaterialDraft(
          tab,
          (next) => {
            next.vendorInfo.vendorName = value;
          },
          "Vendor name updated.",
          { rerender: false },
        );
      },
    ),
  );
  vendorEditor.appendChild(
    renderStructuredTextInput(
      "Material ID",
      draft.vendorInfo.vendorMaterialId,
      (value) => {
        updateMaterialDraft(
          tab,
          (next) => {
            next.vendorInfo.vendorMaterialId = value;
          },
          "Vendor material ID updated.",
          { rerender: false },
        );
      },
    ),
  );
  vendorEditor.appendChild(
    renderStructuredTextInput(
      "Material name",
      draft.vendorInfo.vendorMaterialName,
      (value) => {
        updateMaterialDraft(
          tab,
          (next) => {
            next.vendorInfo.vendorMaterialName = value;
          },
          "Vendor material name updated.",
          { rerender: false },
        );
      },
    ),
  );
  vendor.appendChild(vendorEditor);
  const fragment = document.createDocumentFragment();
  fragment.appendChild(section);
  fragment.appendChild(vendor);
  return fragment;
}

function renderMaterialOpacityEditor(tab, draft) {
  const field = makeElement("label", {
    className: "structured-field material-opacity-field",
  });
  field.appendChild(makeElement("span", { text: "Opacity" }));
  const controls = makeElement("div", { className: "material-opacity-controls" });
  const percent = materialOpacityToPercent(draft.opacity);
  const slider = makeElement("input", { className: "material-opacity-slider" });
  slider.type = "range";
  slider.min = "0";
  slider.max = "100";
  slider.step = "1";
  slider.value = String(percent);
  const number = makeElement("input", { className: "structured-input material-opacity-number" });
  number.type = "number";
  number.min = "0";
  number.max = "100";
  number.step = "1";
  number.value = String(percent);
  const updateOpacity = (rawValue) => {
    const nextPercent = normalizedOpacityPercent(rawValue);
    slider.value = String(nextPercent);
    number.value = String(nextPercent);
    updateMaterialDraft(
      tab,
      (next) => {
        next.opacity = opacityPercentToMaterialValue(nextPercent);
      },
      "Material opacity updated.",
      { rerender: false },
    );
  };
  slider.addEventListener("input", () => updateOpacity(slider.value));
  number.addEventListener("input", () => updateOpacity(number.value));
  controls.appendChild(slider);
  controls.appendChild(number);
  controls.appendChild(makeElement("span", { className: "material-opacity-percent", text: "%" }));
  field.appendChild(controls);
  return field;
}

function renderMaterialCoefficientEditor(tab, draft, config) {
  const field = makeElement("label", {
    className: "structured-field material-coefficient-field",
  });
  field.appendChild(makeElement("span", { text: config.label }));
  const controls = makeElement("div", { className: "material-opacity-controls" });
  const percent = materialCoefficientToPercent(draft[config.field], config.fallback);
  const slider = makeElement("input", { className: "material-opacity-slider" });
  slider.type = "range";
  slider.min = "0";
  slider.max = "100";
  slider.step = "1";
  slider.value = String(percent);
  const number = makeElement("input", {
    className: "structured-input material-opacity-number",
  });
  number.type = "number";
  number.min = "0";
  number.max = "100";
  number.step = "1";
  number.value = String(percent);
  const updateCoefficient = (rawValue) => {
    const nextPercent = normalizedOpacityPercent(rawValue);
    slider.value = String(nextPercent);
    number.value = String(nextPercent);
    updateMaterialDraft(
      tab,
      (next) => {
        next[config.field] = coefficientPercentToMaterialValue(nextPercent);
      },
      config.status,
      { rerender: false },
    );
  };
  slider.addEventListener("input", () => updateCoefficient(slider.value));
  number.addEventListener("input", () => updateCoefficient(number.value));
  controls.appendChild(slider);
  controls.appendChild(number);
  controls.appendChild(makeElement("span", { className: "material-opacity-percent", text: "%" }));
  field.appendChild(controls);
  return field;
}

function renderVariableEditor(tab) {
  const section = makeCompanionSection("Variable");
  const draft = variableDraft(tab);
  const editor = makeElement("div", {
    className: "structured-editor-controls variable-editor",
  });
  editor.appendChild(
    renderFormulaInput("Formula", draft.value, (value) => {
      applyVariableDraft(tab, { value }, "Variable formula updated.", {
        rerender: false,
      });
    }),
  );
  section.appendChild(editor);
  return section;
}

function renderDocumentExportProfileEditor(tab) {
  const draft = documentExportProfileDraft(tab);
  const fragment = document.createDocumentFragment();

  const profileSection = makeCompanionSection("Profile");
  const profileEditor = makeElement("div", {
    className:
      "structured-editor-controls document-export-profile-profile-editor",
  });
  const formatField = makeElement("label", { className: "structured-field" });
  formatField.appendChild(makeElement("span", { text: "Format" }));
  const formatSelect = makeElement("select", {
    className: "structured-select",
  });
  formatSelect.appendChild(new Option("PDF", "pdf"));
  formatSelect.value = "pdf";
  formatSelect.disabled = true;
  formatField.appendChild(formatSelect);
  profileEditor.appendChild(formatField);
  profileEditor.appendChild(
    renderStructuredTextarea("Description", draft.description, (value) => {
      updateDocumentExportProfileDraft(
        tab,
        (next) => {
          next.description = value;
        },
        "Description updated.",
        { rerender: false },
      );
    }),
  );
  profileSection.appendChild(profileEditor);
  fragment.appendChild(profileSection);

  const pdfSection = makeCompanionSection("PDF");
  const pdfEditor = makeElement("div", {
    className: "structured-editor-controls document-export-profile-pdf-editor",
  });
  const conformanceField = makeElement("label", { className: "structured-field" });
  conformanceField.appendChild(makeElement("span", { text: "Conformance" }));
  const conformanceSelect = makeElement("select", {
    className: "structured-select",
  });
  conformanceSelect.appendChild(new Option("Standard", "standard"));
  conformanceSelect.appendChild(new Option("PDF/X-1a:2003", "pdf-x-1a-2003"));
  conformanceSelect.value = draft.conformance;
  conformanceSelect.addEventListener("change", () => {
    updateDocumentExportProfileDraft(
      tab,
      (next) => {
        next.conformance = conformanceSelect.value;
        if (next.conformance === "pdf-x-1a-2003") {
          next.outputIntent ||= defaultDocumentExportOutputIntent();
          if (
            next.outputIntent.source === "registered" &&
            !next.outputIntent.registered
          ) {
            next.outputIntent.registered = "FOGRA27";
          }
        }
      },
      "PDF conformance updated.",
    );
  });
  conformanceField.appendChild(conformanceSelect);
  pdfEditor.appendChild(conformanceField);
  pdfSection.appendChild(pdfEditor);
  fragment.appendChild(pdfSection);

  if (draft.conformance === "pdf-x-1a-2003") {
    const outputIntentSection = makeCompanionSection("Output intent");
    const outputIntentEditor = makeElement("div", {
      className:
        "structured-editor-controls document-export-profile-output-intent-editor",
    });
    const sourceField = makeElement("label", { className: "structured-field" });
    sourceField.appendChild(makeElement("span", { text: "Source" }));
    const sourceSelect = makeElement("select", {
      className: "structured-select",
    });
    sourceSelect.appendChild(new Option("Registered condition", "registered"));
    sourceSelect.appendChild(new Option("ICC profile path", "icc-profile"));
    sourceSelect.value = draft.outputIntent.source;
    sourceSelect.addEventListener("change", () => {
      updateDocumentExportProfileDraft(
        tab,
        (next) => {
          next.outputIntent.source = sourceSelect.value;
          if (
            next.outputIntent.source === "registered" &&
            !next.outputIntent.registered
          ) {
            next.outputIntent.registered = "FOGRA27";
          }
        },
        "Output intent source updated.",
      );
    });
    sourceField.appendChild(sourceSelect);
    outputIntentEditor.appendChild(sourceField);

    if (draft.outputIntent.source === "icc-profile") {
      outputIntentEditor.appendChild(
        renderStructuredTextInput(
          "ICC profile",
          draft.outputIntent.iccProfile,
          (value) => {
            updateDocumentExportProfileDraft(
              tab,
              (next) => {
                next.outputIntent.iccProfile = value;
              },
              "ICC profile updated.",
              { rerender: false },
            );
          },
        ),
      );
    } else {
      outputIntentEditor.appendChild(
        renderStructuredTextInput(
          "Registered condition",
          draft.outputIntent.registered,
          (value) => {
            updateDocumentExportProfileDraft(
              tab,
              (next) => {
                next.outputIntent.registered = value;
              },
              "Registered condition updated.",
              { rerender: false },
            );
          },
        ),
      );
    }
    outputIntentSection.appendChild(outputIntentEditor);
    fragment.appendChild(outputIntentSection);
  }

  return fragment;
}

function renderVideoExportProfileEditor(tab) {
  const draft = videoExportProfileDraft(tab);
  const fragment = document.createDocumentFragment();

  const profileSection = makeCompanionSection("Profile");
  const profileEditor = makeElement("div", {
    className: "structured-editor-controls video-export-profile-editor",
  });
  profileEditor.appendChild(
    renderStructuredTextarea("Description", draft.description, (value) => {
      updateVideoExportProfileDraft(
        tab,
        (next) => {
          next.description = value;
        },
        "Description updated.",
        { rerender: false },
      );
    }),
  );
  for (const [label, key, status] of [
    ["Container", "container", "Container updated."],
    ["Codec", "codec", "Codec updated."],
    ["Bitrate", "bitrate", "Bitrate updated."],
    ["Pixel format", "pixelFormat", "Pixel format updated."],
  ]) {
    profileEditor.appendChild(
      renderStructuredTextInput(label, draft[key], (value) => {
        updateVideoExportProfileDraft(
          tab,
          (next) => {
            next[key] = value;
          },
          status,
          { rerender: false },
        );
      }),
    );
  }
  profileSection.appendChild(profileEditor);
  fragment.appendChild(profileSection);

  const frameSection = makeCompanionSection("Frame");
  const frameEditor = makeElement("div", {
    className: "structured-editor-controls video-export-frame-editor",
  });
  const frameSize = normalizeVideoFrameSizeDraft(draft.frameSize);
  frameEditor.appendChild(
    renderManualEnumSelect(
      "Frame size",
      ["height", "width", "fixed"],
      frameSize.type,
      (value) => {
        updateVideoExportProfileDraft(
          tab,
          (next) => {
            next.frameSize = defaultVideoFrameSizeDraft(value, frameSize);
          },
          "Frame size mode updated.",
        );
      },
    ),
  );
  if (frameSize.type === "height" || frameSize.type === "fixed") {
    frameEditor.appendChild(
      renderStructuredNumberInput(
        "Height px",
        frameSize.heightPx,
        { min: "1", step: "1" },
        (value) => {
          updateVideoExportProfileDraft(
            tab,
            (next) => {
              next.frameSize.heightPx = value;
            },
            "Frame height updated.",
            { rerender: false },
          );
        },
      ),
    );
  }
  if (frameSize.type === "width" || frameSize.type === "fixed") {
    frameEditor.appendChild(
      renderStructuredNumberInput(
        "Width px",
        frameSize.widthPx,
        { min: "1", step: "1" },
        (value) => {
          updateVideoExportProfileDraft(
            tab,
            (next) => {
              next.frameSize.widthPx = value;
            },
            "Frame width updated.",
            { rerender: false },
          );
        },
      ),
    );
  }
  frameEditor.appendChild(
    renderStructuredNumberInput(
      "Frame rate",
      draft.frameRate,
      { min: "0.01", step: "0.01" },
      (value) => {
        updateVideoExportProfileDraft(
          tab,
          (next) => {
            next.frameRate = value;
          },
          "Frame rate updated.",
          { rerender: false },
        );
      },
    ),
  );
  frameSection.appendChild(frameEditor);
  fragment.appendChild(frameSection);

  return fragment;
}

function renderManualAnimationStyleEditor(tab) {
  const draft = manualAnimationStyleDraft(tab);
  const fragment = document.createDocumentFragment();

  const styleSection = makeCompanionSection("Style");
  const styleEditor = makeElement("div", {
    className: "structured-editor-controls manual-animation-style-editor",
  });
  styleEditor.appendChild(
    renderStructuredTextarea("Description", draft.description, (value) => {
      updateManualAnimationStyleDraft(
        tab,
        (next) => {
          next.description = value;
        },
        "Description updated.",
        { rerender: false },
      );
    }),
  );
  styleEditor.appendChild(
    renderEditableAssetReference(tab, {
      assetType: "manual-style",
      value: draft.manualStyleId,
      placeholder: "Select manual style",
      onChange: (assetId) => {
        updateManualAnimationStyleDraft(
          tab,
          (next) => {
            next.manualStyleId = assetId;
          },
          "Manual style updated.",
        );
      },
      onClear: () => {
        updateManualAnimationStyleDraft(
          tab,
          (next) => {
            next.manualStyleId = "";
          },
          "Manual style cleared.",
        );
      },
    }),
  );
  styleSection.appendChild(styleEditor);
  fragment.appendChild(styleSection);

  fragment.appendChild(
    renderVideoConnectionAnimationStylesEditor(
      tab,
      "Connections",
      draft.connections,
      (connections, status, options) =>
        updateManualAnimationStyleDraft(
          tab,
          (next) => {
            next.connections = connections;
          },
          status,
          options,
        ),
    ),
  );
  fragment.appendChild(
    renderVideoSubassemblyRotationStyleEditor(
      draft.subassemblyRotation,
      (subassemblyRotation, status, options) =>
        updateManualAnimationStyleDraft(
          tab,
          (next) => {
            next.subassemblyRotation = subassemblyRotation;
          },
          status,
          options,
        ),
    ),
  );
  fragment.appendChild(
    renderVideoBufferPopupStyleEditor(tab, draft.bufferPopup, (bufferPopup, status, options) =>
      updateManualAnimationStyleDraft(
        tab,
        (next) => {
          next.bufferPopup = bufferPopup;
        },
        status,
        options,
      ),
    ),
  );
  fragment.appendChild(
    renderVideoOverlayTextStyleEditor(tab, draft.overlayText, (overlayText, status, options) =>
      updateManualAnimationStyleDraft(
        tab,
        (next) => {
          next.overlayText = overlayText;
        },
        status,
        options,
      ),
    ),
  );
  fragment.appendChild(
    renderVideoCameraAnimationStyleEditor(tab, draft.camera, (camera, status, options) =>
      updateManualAnimationStyleDraft(
        tab,
        (next) => {
          next.camera = camera;
        },
        status,
        options,
      ),
    ),
  );
  fragment.appendChild(renderManualAnimationTagOverridesEditor(tab, draft));
  return fragment;
}

function renderVideoConnectionAnimationStylesEditor(tab, title, value, onChange) {
  let current = normalizeVideoConnectionStylesDraft(value);
  const emit = (patch, status, options = {}) => {
    current = normalizeVideoConnectionStylesDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const section = makeCompanionSection(title);
  const editor = makeElement("div", {
    className: "manual-style-block-editor video-animation-connections-editor",
  });
  for (const [key, label] of [
    ["direct", "Direct"],
    ["enacted", "Enacted"],
  ]) {
    editor.appendChild(
      renderVideoConnectionAnimationStyleEditor(
        `${label} connection`,
        current[key],
        (connection, status, options) =>
          emit({ [key]: connection }, status, options),
      ),
    );
  }
  section.appendChild(editor);
  return section;
}

function renderVideoSubassemblyRotationStyleEditor(value, onChange) {
  let current = normalizeVideoSubassemblyRotationDraft(value);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeVideoSubassemblyRotationDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const section = makeCompanionSection("Subassembly rotation");
  const editor = makeElement("div", {
    className: "manual-style-block-editor video-subassembly-rotation-editor",
  });
  editor.appendChild(
    renderVideoConnectionAnimationStyleEditor(
      "Rotation",
      current,
      (rotation, status, options) => emit(rotation, status, options),
    ),
  );
  editor.appendChild(
    renderStructuredNumberInput(
      "Pause after rotation (seconds)",
      current.pauseSeconds,
      { min: "0", step: "0.01" },
      (pauseSeconds) =>
        emit(
          { pauseSeconds },
          "Subassembly rotation pause updated.",
          { rerender: false },
        ),
    ),
  );
  section.appendChild(editor);
  return section;
}

function renderVideoConnectionAnimationStyleEditor(title, value, onChange) {
  let current = normalizeVideoConnectionStyleDraft(value);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeVideoConnectionStyleDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const emitTiming = (patch, status, options = { rerender: false }) => {
    emit({ timing: { ...current.timing, ...patch } }, status, options);
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: title }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualEnumSelect(
      "Motion",
      ["static", "animated"],
      current.motion,
      (value) =>
        emit({ motion: value }, `${title} motion updated.`),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Duration seconds",
      current.timing.durationSeconds,
      { min: "0", step: "0.01" },
      (value) =>
        emitTiming({ durationSeconds: value }, `${title} duration updated.`),
    ),
  );
  controls.appendChild(
    renderManualEnumSelect(
      "Easing",
      ["linear", "ease-in", "ease-out", "ease-in-out"],
      current.timing.easing,
      (value) =>
        emitTiming({ easing: value }, `${title} easing updated.`),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderVideoTransitionAnimationEditor(title, animation, onChange) {
  let current = normalizeVideoTransitionAnimationDraft(animation);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeVideoTransitionAnimationDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const emitTiming = (patch, status, options = { rerender: false }) => {
    emit({ timing: { ...current.timing, ...patch } }, status, options);
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: title }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualEnumSelect(
      "Enter",
      ["cut", "dissolve", "fade", "slide"],
      current.enter,
      (value) =>
        emit({ enter: value }, `${title} enter transition updated.`),
    ),
  );
  controls.appendChild(
    renderManualEnumSelect(
      "Exit",
      ["cut", "dissolve", "fade", "slide"],
      current.exit,
      (value) =>
        emit({ exit: value }, `${title} exit transition updated.`),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Slide distance (% of short edge)",
      current.slideDistancePercent,
      { min: "0", step: "0.01" },
      (value) =>
        emit(
          { slideDistancePercent: value },
          `${title} slide distance updated.`,
        ),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Duration seconds",
      current.timing.durationSeconds,
      { min: "0", step: "0.01" },
      (value) =>
        emitTiming({ durationSeconds: value }, `${title} duration updated.`),
    ),
  );
  controls.appendChild(
    renderManualEnumSelect(
      "Easing",
      ["linear", "ease-in", "ease-out", "ease-in-out"],
      current.timing.easing,
      (value) =>
        emitTiming({ easing: value }, `${title} easing updated.`),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderVideoBufferPopupStyleEditor(tab, value, onChange) {
  let current = normalizeVideoBufferPopupDraft(value);
  const emit = (patch, status, options = {}) => {
    current = normalizeVideoBufferPopupDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const section = makeCompanionSection("Buffer popup");
  const editor = makeElement("div", {
    className: "manual-style-block-editor video-buffer-popup-editor",
  });
  editor.appendChild(
    renderStructuredNumberInput(
      "Maximum frame ratio",
      current.maxFrameRatio,
      { min: "0.01", max: "1", step: "0.01" },
      (maxFrameRatio) =>
        emit(
          { maxFrameRatio },
          "Buffer popup maximum frame ratio updated.",
          { rerender: false },
        ),
    ),
  );
  editor.appendChild(
    renderVideoFrameRelativeImagePlacementEditor(current.placement, (placement, status, options) =>
      emit({ placement }, status, options),
    ),
  );
  editor.appendChild(
    renderVideoTransitionAnimationEditor("Popup animation", current.animation, (animation, status, options) =>
      emit({ animation }, status, options),
    ),
  );
  editor.appendChild(
    renderManualOptionalRgbaColorEditor(tab, "Popup background", current.background, (background, status, options) =>
      emit({ background }, status, options),
    ),
  );
  section.appendChild(editor);
  return section;
}

function renderVideoFrameRelativeTextStyleEditor(tab, value, onChange) {
  const normalized = normalizeVideoFrameRelativeTextStyleDraft(value);
  return renderManualTextStyleEditor(
    tab,
    {
      color: normalized.color,
      fontSizePx: normalized.fontSizePercent,
      font: normalized.font,
    },
    (style, status, options) =>
      onChange(
        normalizeVideoFrameRelativeTextStyleDraft({
          color: style.color,
          fontSizePercent: style.fontSizePx,
          font: style.font,
        }),
        status,
        options,
      ),
    {
      fontSizeLabel: "Font size (% of short edge)",
      fontSizeMin: "0.01",
      fontSizeStep: "0.01",
    },
  );
}

function renderVideoFrameRelativeTextPlacementEditor(value, onChange) {
  const normalized = normalizeVideoFrameRelativeTextPlacementDraft(value);
  return renderManualTextPlacementEditor(
    {
      anchor: normalized.anchor,
      offsetXPx: normalized.offsetXPercent,
      offsetYPx: normalized.offsetYPercent,
    },
    (placement, status, options) =>
      onChange(
        normalizeVideoFrameRelativeTextPlacementDraft({
          anchor: placement.anchor,
          offsetXPercent: placement.offsetXPx,
          offsetYPercent: placement.offsetYPx,
        }),
        status,
        options,
      ),
    {
      offsetXLabel: "Offset X (% of short edge)",
      offsetYLabel: "Offset Y (% of short edge)",
      offsetStep: "0.01",
    },
  );
}

function renderVideoOverlayTextStyleEditor(tab, value, onChange) {
  let current = normalizeVideoOverlayTextDraft(value);
  const emit = (patch, status, options = {}) => {
    current = normalizeVideoOverlayTextDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const section = makeCompanionSection("Overlay text");
  const editor = makeElement("div", {
    className: "manual-style-block-editor video-overlay-text-editor",
  });
  editor.appendChild(
    renderStructuredNumberInput(
      "Visible duration seconds",
      current.durationSeconds,
      { min: "0", step: "0.01" },
      (durationSeconds) =>
        emit(
          { durationSeconds },
          "Overlay text visible duration updated.",
          { rerender: false },
        ),
    ),
  );
  editor.appendChild(
    renderVideoFrameRelativeTextStyleEditor(tab, current.style, (style, status, options) =>
      emit({ style }, status, options),
    ),
  );
  editor.appendChild(
    renderVideoFrameRelativeTextPlacementEditor(current.placement, (placement, status, options) =>
      emit({ placement }, status, options),
    ),
  );
  editor.appendChild(
    renderVideoTransitionAnimationEditor("Text animation", current.animation, (animation, status, options) =>
      emit({ animation }, status, options),
    ),
  );
  section.appendChild(editor);
  return section;
}

function renderVideoCameraAnimationStyleEditor(tab, value, onChange) {
  let current = normalizeVideoCameraDraft(value);
  const emit = (patch, status, options = {}) => {
    current = normalizeVideoCameraDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const emitTiming = (patch, status, options = { rerender: false }) => {
    emit({ timing: { ...current.timing, ...patch } }, status, options);
  };
  const section = makeCompanionSection("Camera");
  const editor = makeElement("div", {
    className: "structured-editor-controls video-camera-animation-editor",
  });
  editor.appendChild(
    renderManualEnumSelect(
      "Transition",
      ["cut", "dissolve", "reposition"],
      current.mode,
      (value) => emit({ mode: value }, "Camera mode updated."),
    ),
  );
  editor.appendChild(
    renderStructuredNumberInput(
      "Duration seconds",
      current.timing.durationSeconds,
      { min: "0", step: "0.01" },
      (value) =>
        emitTiming({ durationSeconds: value }, "Camera duration updated."),
    ),
  );
  editor.appendChild(
    renderManualEnumSelect(
      "Easing",
      ["linear", "ease-in", "ease-out", "ease-in-out"],
      current.timing.easing,
      (value) =>
        emitTiming({ easing: value }, "Camera easing updated."),
    ),
  );
  editor.appendChild(
    renderVideoCameraFramingStyleEditor(current.framing, (framing, status, options) =>
      emit({ framing }, status, options),
    ),
  );
  section.appendChild(editor);
  return section;
}

function renderVideoCameraFramingStyleEditor(value, onChange) {
  let current = normalizeVideoCameraFramingDraft(value);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeVideoCameraFramingDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const emitTransition = (patch, status, options = { rerender: false }) => {
    emit({ transition: { ...current.transition, ...patch } }, status, options);
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Framing" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualEnumSelect(
      "Mode",
      ["dynamic-step", "static-step", "key-step"],
      current.mode,
      (value) =>
        emit({ mode: value }, "Camera framing mode updated.", {}),
    ),
  );
  if (current.mode === "key-step") {
    controls.appendChild(
      renderStructuredTextInput(
        "Key tags",
        current.keyTags.join(", "),
        (value) =>
          emit({ keyTags: splitTagList(value) }, "Camera framing key tags updated."),
      ),
    );
  }
  controls.appendChild(
    renderStructuredNumberInput(
      "Margin ratio",
      current.marginRatio,
      { min: "0", step: "0.01" },
      (value) =>
        emit({ marginRatio: value }, "Camera framing margin updated."),
    ),
  );
  controls.appendChild(
    renderStructuredCheckbox(
      "Include motion extents",
      current.includeMotionExtents,
      (value) =>
        emit(
          { includeMotionExtents: value },
          "Camera framing motion extents updated.",
        ),
    ),
  );
  controls.appendChild(
    renderManualEnumSelect(
      "Transition",
      ["cut", "linear"],
      current.transition.mode,
      (value) =>
        emit(
          {
            transition: defaultVideoCameraFramingTransitionDraft(value, current.transition),
          },
          "Camera framing transition updated.",
          {},
        ),
    ),
  );
  if (current.transition.mode === "linear") {
    controls.appendChild(
      renderStructuredNumberInput(
        "Duration seconds",
        current.transition.durationSeconds,
        { min: "0", step: "0.01" },
        (value) =>
          emitTransition(
            { durationSeconds: value },
            "Camera framing transition duration updated.",
          ),
      ),
    );
    controls.appendChild(
      renderStructuredNumberInput(
        "Lead seconds",
        current.transition.leadSeconds,
        { min: "0", step: "0.01" },
        (value) =>
          emitTransition(
            { leadSeconds: value },
            "Camera framing transition lead updated.",
          ),
      ),
    );
  }
  group.appendChild(controls);
  return group;
}

function renderManualAnimationTagOverridesEditor(tab, draft) {
  const section = makeCompanionSection("Tag overrides");
  const list = makeElement("div", { className: "video-tag-override-list" });
  for (const [index, override] of draft.tagOverrides.entries()) {
    list.appendChild(renderManualAnimationTagOverrideEditor(tab, override, index));
  }
  const add = makeElement("button", {
    className: "transformation-add-button",
    text: "Add tag override",
  });
  add.type = "button";
  add.addEventListener("click", () => {
    updateManualAnimationStyleDraft(
      tab,
      (next) => {
        next.tagOverrides.push(defaultManualAnimationTagOverrideDraft());
      },
      "Tag override added.",
    );
  });
  section.appendChild(list);
  section.appendChild(add);
  return section;
}

function renderManualAnimationTagOverrideEditor(tab, override, index) {
  const normalized = normalizeManualAnimationTagOverrideDraft(override);
  const wrapper = makeElement("section", { className: "video-tag-override-editor" });
  const header = makeElement("div", { className: "document-section-header" });
  header.appendChild(createIcon("tag-cloud", "document-section-type-icon"));
  header.appendChild(
    renderStructuredTextInput("Tag", normalized.tag, (value) => {
      updateManualAnimationTagOverride(
        tab,
        index,
        (next) => {
          next.tag = value;
        },
        "Override tag updated.",
        { rerender: false },
      );
    }),
  );
  const remove = makeIconButton("trash", "Remove tag override");
  remove.addEventListener("click", () => {
    updateManualAnimationStyleDraft(
      tab,
      (next) => {
        next.tagOverrides.splice(index, 1);
      },
      "Tag override removed.",
    );
  });
  header.appendChild(remove);
  wrapper.appendChild(header);

  const body = makeElement("div", { className: "video-tag-override-body" });
  for (const [key, label, defaultValue] of [
    ["connections", "Connections", defaultVideoConnectionStylesDraft()],
    ["subassemblyRotation", "Subassembly rotation", defaultVideoSubassemblyRotationDraft()],
    ["bufferPopup", "Buffer popup", defaultVideoBufferPopupDraft()],
    ["overlayText", "Overlay text", defaultVideoOverlayTextDraft()],
    ["camera", "Camera", defaultVideoCameraDraft()],
  ]) {
    body.appendChild(
      renderStructuredCheckbox(label, Boolean(normalized[key]), (checked) => {
        updateManualAnimationTagOverride(
          tab,
          index,
          (next) => {
            next[key] = checked ? defaultValue : null;
          },
          `${label} override ${checked ? "enabled" : "disabled"}.`,
        );
      }),
    );
    if (!normalized[key]) {
      continue;
    }
    if (key === "connections") {
      body.appendChild(
        renderVideoConnectionAnimationStylesEditor(tab, label, normalized[key], (value, status, options) =>
          updateManualAnimationTagOverride(
            tab,
            index,
            (next) => {
              next[key] = value;
            },
            status,
            options,
          ),
        ),
      );
    } else if (key === "subassemblyRotation") {
      body.appendChild(
        renderVideoSubassemblyRotationStyleEditor(normalized[key], (value, status, options) =>
          updateManualAnimationTagOverride(
            tab,
            index,
            (next) => {
              next[key] = value;
            },
            status,
            options,
          ),
        ),
      );
    } else if (key === "bufferPopup") {
      body.appendChild(
        renderVideoBufferPopupStyleEditor(tab, normalized[key], (value, status, options) =>
          updateManualAnimationTagOverride(
            tab,
            index,
            (next) => {
              next[key] = value;
            },
            status,
            options,
          ),
        ),
      );
    } else if (key === "overlayText") {
      body.appendChild(
        renderVideoOverlayTextStyleEditor(tab, normalized[key], (value, status, options) =>
          updateManualAnimationTagOverride(
            tab,
            index,
            (next) => {
              next[key] = value;
            },
            status,
            options,
          ),
        ),
      );
    } else if (key === "camera") {
      body.appendChild(
        renderVideoCameraAnimationStyleEditor(tab, normalized[key], (value, status, options) =>
          updateManualAnimationTagOverride(
            tab,
            index,
            (next) => {
              next[key] = value;
            },
            status,
            options,
          ),
        ),
      );
    }
  }
  wrapper.appendChild(body);
  return wrapper;
}

function renderVideoImagePlacementEditor(placement, onChange) {
  let current = normalizeVideoImagePlacementDraft(placement);
  const emit = (patch, status) => {
    current = normalizeVideoImagePlacementDraft({ ...current, ...patch });
    onChange(current, status, { rerender: false });
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Placement" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualEnumSelect(
      "Anchor",
      ["top-left", "top-right", "bottom-left", "bottom-right", "center"],
      current.anchor,
      (value) => emit({ anchor: value }, "Image anchor updated."),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Offset X px",
      current.offsetXPx,
      { step: "1" },
      (value) => emit({ offsetXPx: value }, "Image X offset updated."),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Offset Y px",
      current.offsetYPx,
      { step: "1" },
      (value) => emit({ offsetYPx: value }, "Image Y offset updated."),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderVideoFrameRelativeImagePlacementEditor(placement, onChange) {
  let current = normalizeVideoFrameRelativeImagePlacementDraft(placement);
  const emit = (patch, status) => {
    current = normalizeVideoFrameRelativeImagePlacementDraft({
      ...current,
      ...patch,
    });
    onChange(current, status, { rerender: false });
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Placement" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualEnumSelect(
      "Anchor",
      ["top-left", "top-right", "bottom-left", "bottom-right", "center"],
      current.anchor,
      (value) => emit({ anchor: value }, "Image anchor updated."),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Offset X (% of short edge)",
      current.offsetXPercent,
      { step: "0.01" },
      (value) => emit({ offsetXPercent: value }, "Image X offset updated."),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Offset Y (% of short edge)",
      current.offsetYPercent,
      { step: "0.01" },
      (value) => emit({ offsetYPercent: value }, "Image Y offset updated."),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderVideoEditor(tab) {
  const draft = videoDraft(tab);
  const fragment = document.createDocumentFragment();
  fragment.appendChild(renderVideoSettingsEditor(tab, draft));
  fragment.appendChild(renderVideoClipsEditor(tab, draft));
  return fragment;
}

function renderVideoSettingsEditor(tab, draft) {
  const section = makeCompanionSection("Video");
  const editor = makeElement("div", {
    className: "manual-style-block-editor video-settings-editor",
  });
  editor.appendChild(
    renderStructuredTextarea("Description", draft.description, (value) => {
      updateVideoDraft(
        tab,
        (next) => {
          next.description = value;
        },
        "Description updated.",
        { rerender: false },
      );
    }),
  );
  const canvas = makeElement("div", { className: "manual-style-inline-section" });
  canvas.appendChild(makeElement("h4", { text: "Canvas" }));
  const fields = makeElement("div", { className: "manual-style-grid" });
  fields.appendChild(
    renderStructuredNumberInput(
      "Aspect width",
      draft.canvas.aspectWidth,
      { min: "1", step: "1" },
      (value) => {
        updateVideoDraft(
          tab,
          (next) => {
            next.canvas.aspectWidth = value;
          },
          "Aspect width updated.",
          { rerender: false },
        );
      },
    ),
  );
  fields.appendChild(
    renderStructuredNumberInput(
      "Aspect height",
      draft.canvas.aspectHeight,
      { min: "1", step: "1" },
      (value) => {
        updateVideoDraft(
          tab,
          (next) => {
            next.canvas.aspectHeight = value;
          },
          "Aspect height updated.",
          { rerender: false },
        );
      },
    ),
  );
  canvas.appendChild(fields);
  canvas.appendChild(
    renderManualOptionalRgbaColorEditor(
      tab,
      "Canvas background",
      draft.canvas.background,
      (background, status, options) => {
        updateVideoDraft(
          tab,
          (next) => {
            next.canvas.background = background;
          },
          status,
          options,
        );
      },
    ),
  );
  editor.appendChild(canvas);
  section.appendChild(editor);
  return section;
}

function renderVideoClipsEditor(tab, draft) {
  const section = makeCompanionSection("Clips");
  const list = makeElement("div", { className: "video-clip-list" });
  for (const [index, clip] of draft.clips.entries()) {
    list.appendChild(renderVideoClipEditor(tab, clip, index, draft.clips.length));
  }
  const add = makeElement("div", {
    className: "document-section-editor document-section-add-box",
  });
  const actions = makeElement("div", { className: "transformation-step-add-actions" });
  for (const [label, type] of [
    ["Add manual", "manual"],
    ["Add composition", "composition"],
    ["Add hold", "hold"],
  ]) {
    const button = makeElement("button", {
      className: "transformation-add-button",
      text: label,
    });
    button.type = "button";
    button.addEventListener("click", () => {
      updateVideoDraft(
        tab,
        (next) => {
          next.clips.push(defaultVideoClipDraft(type));
        },
        "Video clip added.",
      );
    });
    actions.appendChild(button);
  }
  add.appendChild(actions);
  section.appendChild(list);
  section.appendChild(add);
  return section;
}

function renderVideoClipEditor(tab, clip, index, totalCount) {
  const normalized = normalizeVideoClipDraft(clip);
  const wrapper = makeElement("section", {
    className: `document-section-editor video-clip-editor video-clip-${normalized.type}`,
  });
  const header = makeElement("div", {
    className: `document-section-header document-section-header-${normalized.type}`,
  });
  header.appendChild(createIcon("video", "document-section-type-icon"));
  const typeField = makeElement("label", { className: "structured-field" });
  typeField.appendChild(makeElement("span", { text: "Type" }));
  const typeSelect = makeElement("select", { className: "structured-select" });
  for (const type of ["manual", "composition", "hold"]) {
    typeSelect.appendChild(new Option(titleCase(type), type));
  }
  typeSelect.value = normalized.type;
  typeSelect.addEventListener("change", () => {
    updateVideoClip(
      tab,
      index,
      (next) => {
        Object.assign(next, defaultVideoClipDraft(typeSelect.value, next));
      },
      "Clip type updated.",
    );
  });
  typeField.appendChild(typeSelect);
  header.appendChild(typeField);
  header.appendChild(
    renderStructuredTextInput("Name", normalized.name || "", (value) => {
      updateVideoClip(
        tab,
        index,
        (next) => {
          next.name = value;
        },
        "Clip name updated.",
        { rerender: false },
      );
    }),
  );
  const up = makeIconButton("view-up", "Move clip up");
  up.disabled = index === 0;
  up.addEventListener("click", () => {
    updateVideoDraft(
      tab,
      (next) => moveArrayItem(next.clips, index, index - 1),
      "Clip moved.",
    );
  });
  header.appendChild(up);
  const down = makeIconButton("view-down", "Move clip down");
  down.disabled = index >= totalCount - 1;
  down.addEventListener("click", () => {
    updateVideoDraft(
      tab,
      (next) => moveArrayItem(next.clips, index, index + 2),
      "Clip moved.",
    );
  });
  header.appendChild(down);
  const remove = makeIconButton("trash", "Remove clip");
  remove.disabled = totalCount <= 1;
  remove.addEventListener("click", () => {
    updateVideoDraft(
      tab,
      (next) => {
        next.clips.splice(index, 1);
      },
      "Clip removed.",
    );
  });
  header.appendChild(remove);
  wrapper.appendChild(header);

  const body = makeElement("div", {
    className: `document-section-details video-clip-details video-clip-details-${normalized.type}`,
  });
  if (normalized.type === "manual") {
    body.appendChild(renderVideoManualClipFields(tab, normalized, index));
  } else {
    body.appendChild(
      renderStructuredNumberInput(
        "Duration seconds",
        normalized.durationSeconds,
        { min: "0.01", step: "0.01" },
        (value) => {
          updateVideoClip(
            tab,
            index,
            (next) => {
              next.durationSeconds = value;
            },
            "Clip duration updated.",
            { rerender: false },
          );
        },
      ),
    );
  }
  body.appendChild(
    renderManualOptionalRgbaColorEditor(tab, "Clip background", normalized.background, (background, status, options) =>
      updateVideoClip(
        tab,
        index,
        (next) => {
          next.background = background;
        },
        status,
        options,
      ),
    ),
  );
  body.appendChild(renderVideoLayersEditor(tab, normalized.layers, index));
  wrapper.appendChild(body);
  return wrapper;
}

function renderVideoManualClipFields(tab, clip, index) {
  const editor = makeElement("div", {
    className: "manual-style-inline-section video-manual-clip-fields",
  });
  editor.appendChild(makeElement("h4", { text: "Manual clip" }));
  const references = makeElement("div", { className: "video-manual-reference-list" });
  for (const [assetType, key, referenceLabel, placeholder] of [
    ["manual", "manualId", "Manual", "Select manual"],
    ["manual-style", "manualStyleId", "Manual style", "Select manual style"],
    [
      "manual-animation-style",
      "animationStyleId",
      "Animation style",
      "Select animation style",
    ],
  ]) {
    const row = makeElement("div", { className: "video-manual-reference-row" });
    row.appendChild(
      makeElement("span", {
        className: "video-manual-reference-label",
        text: referenceLabel,
      }),
    );
    row.appendChild(
      renderEditableAssetReference(tab, {
        assetType,
        value: clip[key],
        placeholder,
        onChange: (assetId) => {
          updateVideoClip(
            tab,
            index,
            (next) => {
              next[key] = assetId;
            },
            `${titleCase(assetType)} updated.`,
          );
        },
        onClear:
          key === "manualId"
            ? null
            : () => {
                updateVideoClip(
                  tab,
                  index,
                  (next) => {
                    next[key] = "";
                  },
                  `${titleCase(assetType)} cleared.`,
                );
              },
      }),
    );
    references.appendChild(row);
  }
  editor.appendChild(references);
  const filters = makeElement("div", { className: "video-manual-step-filter" });
  filters.appendChild(renderVideoManualStepRangeEditor(tab, clip, index));
  filters.appendChild(
    renderStructuredTextInput("Exclude step tags", clip.excludeTags.join(", "), (value) => {
      updateVideoClip(
        tab,
        index,
        (next) => {
          next.excludeTags = splitCommaSeparatedList(value);
        },
        "Exclude tags updated.",
        { rerender: false },
      );
    }),
  );
  editor.appendChild(filters);
  return editor;
}

function renderVideoManualStepRangeEditor(tab, clip, index) {
  const range = normalizeVideoStepRangeDraft(clip.stepRange);
  const box = makeElement("div", {
    className: "manual-output-subbox video-manual-step-range-box",
  });
  box.appendChild(
    renderStructuredCheckbox("Step range", range.enabled, (checked) => {
      updateVideoClip(
        tab,
        index,
        (next) => {
          next.stepRange = {
            ...(next.stepRange || {}),
            enabled: checked,
            fromStep: next.stepRange?.fromStep || range.fromStep || "1",
            toStep: next.stepRange?.toStep || range.toStep || "1",
          };
        },
        checked ? "Step range enabled." : "Step range disabled.",
      );
    }),
  );
  const fields = makeElement("div", { className: "manual-style-grid" });
  const fromField = renderStructuredNumberInput(
    "From step",
    range.fromStep,
    { min: "1", step: "1" },
    (value) => {
      updateVideoClip(
        tab,
        index,
        (next) => {
          next.stepRange = {
            ...normalizeVideoStepRangeDraft(next.stepRange),
            enabled: true,
            fromStep: value,
          };
        },
        "Step range updated.",
        { rerender: false },
      );
    },
  );
  const toField = renderStructuredNumberInput(
    "To step",
    range.toStep,
    { min: "1", step: "1" },
    (value) => {
      updateVideoClip(
        tab,
        index,
        (next) => {
          next.stepRange = {
            ...normalizeVideoStepRangeDraft(next.stepRange),
            enabled: true,
            toStep: value,
          };
        },
        "Step range updated.",
        { rerender: false },
      );
    },
  );
  for (const field of [fromField, toField]) {
    const input = field.querySelector("input");
    if (input) {
      input.disabled = !range.enabled;
    }
    fields.appendChild(field);
  }
  box.appendChild(fields);
  return box;
}

function renderVideoLayersEditor(tab, layers, clipIndex) {
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Layers" }));
  const list = makeElement("div", { className: "video-layer-list" });
  for (const [layerIndex, layer] of layers.entries()) {
    list.appendChild(renderVideoLayerEditor(tab, layer, clipIndex, layerIndex, layers.length));
  }
  const actions = makeElement("div", { className: "transformation-step-add-actions" });
  for (const [label, type] of [
    ["Add text", "text"],
    ["Add image", "image"],
  ]) {
    const button = makeElement("button", {
      className: "transformation-add-button",
      text: label,
    });
    button.type = "button";
    button.addEventListener("click", () => {
      updateVideoClip(
        tab,
        clipIndex,
        (next) => {
          next.layers.push(defaultVideoLayerDraft(type));
        },
        "Layer added.",
      );
    });
    actions.appendChild(button);
  }
  group.appendChild(list);
  group.appendChild(actions);
  return group;
}

function renderVideoLayerEditor(tab, layer, clipIndex, layerIndex, totalCount) {
  const normalized = normalizeVideoLayerDraft(layer);
  const wrapper = makeElement("section", {
    className: `video-layer-editor video-layer-${normalized.type}`,
  });
  const header = makeElement("div", { className: "video-layer-header" });
  header.appendChild(createIcon(normalized.type === "image" ? "file" : "manual", "document-section-type-icon"));
  const typeField = makeElement("label", { className: "structured-field" });
  typeField.appendChild(makeElement("span", { text: "Type" }));
  const typeSelect = makeElement("select", { className: "structured-select" });
  for (const type of ["text", "image"]) {
    typeSelect.appendChild(new Option(titleCase(type), type));
  }
  typeSelect.value = normalized.type;
  typeSelect.addEventListener("change", () => {
    updateVideoLayer(
      tab,
      clipIndex,
      layerIndex,
      (next) => Object.assign(next, defaultVideoLayerDraft(typeSelect.value, next)),
      "Layer type updated.",
    );
  });
  typeField.appendChild(typeSelect);
  header.appendChild(typeField);
  const up = makeIconButton("view-up", "Move layer up");
  up.disabled = layerIndex === 0;
  up.addEventListener("click", () => {
    updateVideoClip(
      tab,
      clipIndex,
      (next) => moveArrayItem(next.layers, layerIndex, layerIndex - 1),
      "Layer moved.",
    );
  });
  header.appendChild(up);
  const down = makeIconButton("view-down", "Move layer down");
  down.disabled = layerIndex >= totalCount - 1;
  down.addEventListener("click", () => {
    updateVideoClip(
      tab,
      clipIndex,
      (next) => moveArrayItem(next.layers, layerIndex, layerIndex + 2),
      "Layer moved.",
    );
  });
  header.appendChild(down);
  const remove = makeIconButton("trash", "Remove layer");
  remove.addEventListener("click", () => {
    updateVideoClip(
      tab,
      clipIndex,
      (next) => {
        next.layers.splice(layerIndex, 1);
      },
      "Layer removed.",
    );
  });
  header.appendChild(remove);
  wrapper.appendChild(header);

  const body = makeElement("div", { className: "video-layer-body" });
  if (normalized.type === "text") {
    body.appendChild(
      renderStructuredTextarea("Text", normalized.text, (value) => {
        updateVideoLayer(
          tab,
          clipIndex,
          layerIndex,
          (next) => {
            next.text = value;
          },
          "Layer text updated.",
          { rerender: false },
        );
      }),
    );
    body.appendChild(
      renderManualTextPlacementEditor(normalized.placement, (placement, status, options) =>
        updateVideoLayer(
          tab,
          clipIndex,
          layerIndex,
          (next) => {
            next.placement = placement;
          },
          status,
          options,
        ),
      ),
    );
    body.appendChild(
      renderManualTextStyleEditor(tab, normalized.style, (style, status, options) =>
        updateVideoLayer(
          tab,
          clipIndex,
          layerIndex,
          (next) => {
            next.style = style;
          },
          status,
          options,
        ),
      ),
    );
  } else {
    body.appendChild(
      renderStructuredTextInput("Path", normalized.path, (value) => {
        updateVideoLayer(
          tab,
          clipIndex,
          layerIndex,
          (next) => {
            next.path = value;
          },
          "Layer path updated.",
          { rerender: false },
        );
      }),
    );
    body.appendChild(
      renderSceneOpacityEditor(tab, normalized.opacity, (opacity) =>
        updateVideoLayer(
          tab,
          clipIndex,
          layerIndex,
          (next) => {
            next.opacity = opacity;
          },
          "Layer opacity updated.",
          { rerender: false },
        ),
      ),
    );
    body.appendChild(
      renderVideoImagePlacementEditor(normalized.placement, (placement, status, options) =>
        updateVideoLayer(
          tab,
          clipIndex,
          layerIndex,
          (next) => {
            next.placement = placement;
          },
          status,
          options,
        ),
      ),
    );
    body.appendChild(
      renderVideoTargetSizeEditor(normalized.targetSize, (targetSize, status, options) =>
        updateVideoLayer(
          tab,
          clipIndex,
          layerIndex,
          (next) => {
            next.targetSize = targetSize;
          },
          status,
          options,
        ),
      ),
    );
  }
  wrapper.appendChild(body);
  return wrapper;
}

function renderVideoTargetSizeEditor(value, onChange) {
  let current = value ? normalizeVideoTargetSizeDraft(value) : null;
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeVideoTargetSizeDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const group = makeElement("div", { className: "manual-style-optional-section" });
  group.appendChild(
    renderStructuredCheckbox("Target size", Boolean(current), (checked) =>
      onChange(
        checked ? defaultVideoTargetSizeDraft() : null,
        `Target size ${checked ? "enabled" : "disabled"}.`,
      ),
    ),
  );
  if (!current) {
    return group;
  }
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderStructuredNumberInput(
      "Width px",
      current.widthPx,
      { min: "1", step: "1" },
      (value) => emit({ widthPx: value }, "Target width updated."),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Height px",
      current.heightPx,
      { min: "1", step: "1" },
      (value) => emit({ heightPx: value }, "Target height updated."),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderDocumentEditor(tab) {
  const draft = documentDraft(tab);
  const fragment = document.createDocumentFragment();
  fragment.appendChild(renderDocumentSettingsEditor(tab, draft));
  fragment.appendChild(renderDocumentSectionsEditor(tab, draft));
  return fragment;
}

function renderDocumentSettingsEditor(tab, draft) {
  const { section, body, expanded } = makeCollapsibleCompanionSection(
    tab,
    "document:settings",
    "Document",
    true,
  );
  if (!expanded) {
    return section;
  }
  const editor = makeElement("div", { className: "manual-style-block-editor document-editor" });
  editor.appendChild(
    renderManualInlineSection(
      "Description",
      renderStructuredTextarea("Description", draft.description || "", (value) =>
        updateDocumentDraft(
          tab,
          (next) => {
            next.description = value || null;
          },
          "Document description updated.",
          { rerender: false },
        ),
      ),
    ),
  );

  const pageRow = makeElement("div", { className: "manual-style-compact-grid" });
  pageRow.appendChild(renderDocumentPageFormatEditor(tab, draft));
  pageRow.appendChild(renderDocumentBackgroundEditor(tab, draft));
  editor.appendChild(pageRow);

  const policyRow = makeElement("div", { className: "manual-style-compact-grid" });
  policyRow.appendChild(renderDocumentPageCountPolicyEditor(tab, draft));
  policyRow.appendChild(renderDocumentRasterImagePolicyEditor(tab, draft));
  editor.appendChild(policyRow);
  body.appendChild(editor);
  return section;
}

function renderDocumentPageFormatEditor(tab, draft) {
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Page format" }));
  group.appendChild(
    renderEditableAssetReference(tab, {
      assetType: "page-format",
      value: draft.spec.page_format || "",
      required: true,
      placeholder: "Select page format",
      onChange: (assetId) =>
        updateDocumentDraft(
          tab,
          (next) => {
            next.spec.page_format = assetId;
            delete next.spec.page_setup;
          },
          "Page format updated.",
        ),
    }),
  );
  return group;
}

function renderDocumentBackgroundEditor(tab, draft) {
  const background = draft.spec.background || null;
  const color = background?.type === "color" ? background.color : null;
  return renderManualOptionalRgbaColorEditor(
    tab,
    "Background",
    color,
    (nextColor, status, options = {}) =>
      updateDocumentDraft(
        tab,
        (next) => {
          next.spec.background = nextColor
            ? { type: "color", color: nextColor }
            : null;
        },
        status,
        options,
      ),
  );
}

function renderDocumentPageCountPolicyEditor(tab, draft) {
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Page count" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderStructuredNumberInput(
      "Multiple of",
      draft.spec.page_count_policy?.multiple_of || "",
      { min: "1", step: "1" },
      (value) =>
        updateDocumentDraft(
          tab,
          (next) => {
            const normalized = nullableTextValue(value);
            next.spec.page_count_policy = normalized
              ? { multiple_of: normalized }
              : {};
          },
          "Page count policy updated.",
          { rerender: false },
        ),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderDocumentRasterImagePolicyEditor(tab, draft) {
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Raster image policy" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualEnumSelect(
      "Missing physical size",
      ["use-document-resolution", "fail"],
      draft.spec.raster_image_policy?.missing_physical_size ||
        "use-document-resolution",
      (value) =>
        updateDocumentDraft(
          tab,
          (next) => {
            next.spec.raster_image_policy = {
              ...(next.spec.raster_image_policy || {}),
              missing_physical_size: value,
            };
          },
          "Raster image policy updated.",
          { rerender: false },
        ),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderDocumentSectionsEditor(tab, draft) {
  const { section, body, expanded } = makeCollapsibleCompanionSection(
    tab,
    "document:sections",
    "Sections",
    true,
  );
  if (!expanded) {
    return section;
  }
  const list = makeElement("div", { className: "document-section-list" });
  const sections = documentSections(draft);
  for (const [index, documentSection] of sections.entries()) {
    list.appendChild(renderDocumentSectionInsertZone(tab, draft, index));
    list.appendChild(renderDocumentSectionEditor(tab, draft, documentSection, index));
  }
  list.appendChild(renderDocumentSectionAddBox(tab, draft));
  body.appendChild(list);
  return section;
}

function renderDocumentSectionEditor(tab, draft, section, index) {
  const sectionType = ["gallery", "layered-page", "manual", "set-inventory"].includes(section.type)
    ? section.type
    : "gallery";
  const expanded = documentSectionExpanded(tab, index);
  const item = makeElement("section", {
    className: `document-section-editor document-section-${sectionType} ${
      expanded ? "expanded" : "collapsed"
    }`,
  });
  setupDocumentSectionDropTarget(item, tab, draft, index);
  const header = makeElement("div", {
    className: `document-section-header document-section-header-${sectionType}`,
  });
  const handle = makeIconButton("drag-handle", "Drag section to reorder");
  handle.classList.add("document-section-drag-handle");
  setupDocumentSectionDragSource(handle, tab, index);
  header.appendChild(handle);
  const toggle = makeIconButton(
    expanded ? "minus" : "plus",
    `${expanded ? "Collapse" : "Expand"} document section`,
  );
  toggle.classList.add("document-section-toggle");
  toggle.addEventListener("click", () => {
    setDocumentSectionExpanded(tab, index, !expanded);
    captureEditorLeftScroll(tab);
    renderEditor();
    saveEditorWorkspace();
  });
  header.appendChild(toggle);
  header.appendChild(
    renderStructuredTextInput("Name", section.name || "", (value) =>
      updateDocumentSection(
        tab,
        index,
        (nextSection) => {
          nextSection.name = value || null;
        },
        "Section name updated.",
        { rerender: false },
      ),
    ),
  );
  header.appendChild(renderDocumentSectionTypeSelector(tab, section, index));
  const deleteButton = makeIconButton("trash", "Delete section");
  deleteButton.addEventListener("click", () => {
    updateDocumentDraft(
      tab,
      (next) => {
        next.spec.sections.splice(index, 1);
      },
      "Document section deleted.",
    );
  });
  header.appendChild(deleteButton);
  item.appendChild(header);

  if (!expanded) {
    return item;
  }

  const details = makeElement("div", {
    className: `document-section-details document-section-details-${sectionType}`,
  });
  if (section.type === "manual") {
    details.appendChild(renderDocumentManualSectionEditor(tab, section, index));
    details.appendChild(renderDocumentGridLayoutEditor(tab, section.layout || {}, index));
    details.appendChild(renderDocumentSectionPaginationEditor(tab, section, index));
  } else if (section.type === "gallery") {
    details.appendChild(renderDocumentGallerySourceEditor(tab, section, index));
    details.appendChild(renderDocumentGridLayoutEditor(tab, section.layout || {}, index));
    details.appendChild(renderDocumentSectionPaginationEditor(tab, section, index));
  } else if (section.type === "set-inventory") {
    details.appendChild(renderDocumentSetInventoryEditor(tab, section, index));
  } else {
    details.appendChild(renderDocumentLayeredPageEditor(tab, section, index));
  }
  details.appendChild(renderDocumentSectionPageNumberingEditor(tab, section, index));
  item.appendChild(details);
  return item;
}

function renderDocumentSectionTypeSelector(tab, section, index) {
  return renderManualEnumSelect(
    "Type",
    ["manual", "gallery", "layered-page", "set-inventory"],
    section.type || "gallery",
    (value) =>
      updateDocumentSection(
        tab,
        index,
        (nextSection) => {
          const replacement = defaultDocumentSection(value, nextSection);
          Object.keys(nextSection).forEach((key) => delete nextSection[key]);
          Object.assign(nextSection, replacement);
        },
        "Section type updated.",
      ),
  );
}

function renderDocumentSetInventoryEditor(tab, section, sectionIndex) {
  const group = makeElement("div", {
    className: "manual-style-inline-section document-section-inventory-editor",
  });
  group.appendChild(makeElement("h4", { text: "Set inventory" }));
  group.appendChild(
    renderEditableAssetReference(tab, {
      assetType: "set",
      value: section.set_id || "",
      required: false,
      placeholder: "Current set",
      onChange: (assetId) =>
        updateDocumentSection(
          tab,
          sectionIndex,
          (nextSection) => {
            nextSection.set_id = assetId || null;
          },
          "Inventory set updated.",
        ),
    }),
  );
  group.appendChild(
    renderDocumentInventoryLayoutEditor(tab, section.layout || {}, sectionIndex),
  );
  group.appendChild(
    renderDocumentInventoryRenderingEditor(
      tab,
      section.rendering || {},
      sectionIndex,
    ),
  );
  group.appendChild(
    renderDocumentInventoryTileStyleEditor(
      tab,
      section.tile_style || {},
      sectionIndex,
    ),
  );
  group.appendChild(
    renderDocumentInventoryCountLabelEditor(
      tab,
      section.count_label || {},
      sectionIndex,
    ),
  );
  return group;
}

function renderDocumentInventoryRenderingEditor(tab, rendering, sectionIndex) {
  const group = makeElement("div", {
    className: "document-inventory-rendering-editor",
  });
  group.appendChild(makeElement("h5", { text: "Rendering" }));
  const controls = makeElement("div", { className: "document-inventory-grid" });
  controls.appendChild(
    renderEditableAssetReference(tab, {
      assetType: "scene-preset",
      value: rendering.scene_preset_id || "",
      required: false,
      placeholder: "Default scene preset",
      onChange: (assetId) =>
        updateDocumentSectionPath(
          tab,
          sectionIndex,
          ["rendering", "scene_preset_id"],
          assetId || null,
          "Inventory scene preset updated.",
        ),
    }),
  );
  controls.appendChild(
    renderDocumentNumberField(
      tab,
      sectionIndex,
      ["rendering", "output", "size", "width_px"],
      "Output width",
      rendering.output?.size?.width_px || 256,
      { min: "1", step: "1" },
    ),
  );
  controls.appendChild(
    renderDocumentNumberField(
      tab,
      sectionIndex,
      ["rendering", "output", "size", "height_px"],
      "Output height",
      rendering.output?.size?.height_px || 256,
      { min: "1", step: "1" },
    ),
  );
  controls.appendChild(
    renderManualRgbaColorEditor(
      tab,
      "Preview background",
      rendering.background || "#FFFFFF00",
      (color, _status, options = {}) =>
        updateDocumentSectionPath(
          tab,
          sectionIndex,
          ["rendering", "background"],
          color,
          "Preview background updated.",
          options,
        ),
    ),
  );
  controls.appendChild(
    renderDocumentNumberField(
      tab,
      sectionIndex,
      ["rendering", "framing", "margin_ratio"],
      "Framing margin",
      rendering.framing?.margin_ratio ?? 0.08,
      { min: "0", step: "0.01" },
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderDocumentInventoryLayoutEditor(tab, layout, sectionIndex) {
  const group = makeElement("div", {
    className: "document-inventory-layout-editor",
  });
  group.appendChild(makeElement("h5", { text: "Layout" }));
  const controls = makeElement("div", { className: "document-inventory-grid" });
  controls.appendChild(
    renderDocumentDistanceField(
      tab,
      sectionIndex,
      ["layout", "tile_size"],
      "Tile size",
      layout.tile_size,
    ),
  );
  controls.appendChild(
    renderDocumentDistanceField(
      tab,
      sectionIndex,
      ["layout", "min_column_gap"],
      "Min column gap",
      layout.min_column_gap,
    ),
  );
  controls.appendChild(
    renderDocumentDistanceField(
      tab,
      sectionIndex,
      ["layout", "min_row_gap"],
      "Min row gap",
      layout.min_row_gap,
    ),
  );
  controls.appendChild(
    renderDocumentSectionEnumField(
      tab,
      sectionIndex,
      ["layout", "alignment", "horizontal"],
      "Horizontal",
      ["left", "center", "right"],
      layout.alignment?.horizontal || "center",
    ),
  );
  controls.appendChild(
    renderDocumentSectionEnumField(
      tab,
      sectionIndex,
      ["layout", "alignment", "vertical"],
      "Vertical",
      ["top", "center", "bottom"],
      layout.alignment?.vertical || "top",
    ),
  );
  controls.appendChild(
    renderStructuredCheckbox(
      "Outer gutters",
      layout.outer_gutters !== false,
      (checked) =>
        updateDocumentSection(
          tab,
          sectionIndex,
          (nextSection) => {
            nextSection.layout.outer_gutters = checked;
          },
          "Inventory gutters updated.",
        ),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderDocumentInventoryTileStyleEditor(tab, tileStyle, sectionIndex) {
  const group = makeElement("div", {
    className: "document-inventory-tile-style-editor",
  });
  const frame = tileStyle.frame || {};
  const border = frame.border || null;
  group.appendChild(makeElement("h5", { text: "Tile style" }));
  const controls = makeElement("div", { className: "document-inventory-grid" });
  controls.appendChild(
    renderDocumentDistanceField(
      tab,
      sectionIndex,
      ["tile_style", "spacing", "horizontal"],
      "Spacing horizontal",
      tileStyle.spacing?.horizontal,
    ),
  );
  controls.appendChild(
    renderDocumentDistanceField(
      tab,
      sectionIndex,
      ["tile_style", "spacing", "vertical"],
      "Spacing vertical",
      tileStyle.spacing?.vertical,
    ),
  );
  controls.appendChild(
    renderStructuredCheckbox("Border", Boolean(border), (checked) =>
      updateDocumentSection(
        tab,
        sectionIndex,
        (nextSection) => {
          nextSection.tile_style.frame.border = checked
            ? border || defaultDocumentTileBorder()
            : null;
        },
        "Tile border updated.",
      ),
    ),
  );
  if (border) {
    controls.appendChild(
      renderDocumentDistanceField(
        tab,
        sectionIndex,
        ["tile_style", "frame", "border", "width"],
        "Border width",
        border.width,
      ),
    );
    controls.appendChild(
      renderManualRgbaColorEditor(
        tab,
        "Border",
        border.color || "#808080FF",
        (color, _status, options = {}) =>
          updateDocumentSectionPath(
            tab,
            sectionIndex,
            ["tile_style", "frame", "border", "color"],
            color,
            "Border color updated.",
            options,
          ),
      ),
    );
    controls.appendChild(
      renderDocumentSectionEnumField(
        tab,
        sectionIndex,
        ["tile_style", "frame", "border", "style"],
        "Line style",
        ["solid", "dotted", "dashed", "long-dashed", "dash-dot", "dash-dot-dot"],
        border.style || "solid",
      ),
    );
  }
  controls.appendChild(
    renderDocumentSectionEnumField(
      tab,
      sectionIndex,
      ["tile_style", "frame", "corners", "shape"],
      "Corners",
      ["square", "rounded", "cut"],
      frame.corners?.shape || "square",
    ),
  );
  if ((frame.corners?.shape || "square") !== "square") {
    controls.appendChild(
      renderDocumentDistanceField(
        tab,
        sectionIndex,
        ["tile_style", "frame", "corners", "radius"],
        "Corner radius",
        frame.corners?.radius,
      ),
    );
  }
  group.appendChild(controls);
  return group;
}

function renderDocumentInventoryCountLabelEditor(tab, countLabel, sectionIndex) {
  const group = makeElement("div", {
    className: "document-inventory-count-label-editor",
  });
  group.appendChild(makeElement("h5", { text: "Count label" }));
  const controls = makeElement("div", { className: "document-inventory-grid" });
  controls.appendChild(
    renderDocumentSectionEnumField(
      tab,
      sectionIndex,
      ["count_label", "mode"],
      "Mode",
      ["none", "always", "only-multiple"],
      countLabel.mode || "only-multiple",
    ),
  );
  controls.appendChild(
    renderDocumentTextField(
      tab,
      sectionIndex,
      ["count_label", "template"],
      "Template",
      countLabel.template || "x {count}",
    ),
  );
  controls.appendChild(
    renderDocumentSectionEnumField(
      tab,
      sectionIndex,
      ["count_label", "placement", "anchor"],
      "Anchor",
      [
        "top-left",
        "top-center",
        "top-right",
        "center-left",
        "center",
        "center-right",
        "bottom-left",
        "bottom-center",
        "bottom-right",
      ],
      countLabel.placement?.anchor || "bottom-right",
    ),
  );
  controls.appendChild(
    renderDocumentDistanceField(
      tab,
      sectionIndex,
      ["count_label", "placement", "offset_x"],
      "Offset X",
      countLabel.placement?.offset_x,
    ),
  );
  controls.appendChild(
    renderDocumentDistanceField(
      tab,
      sectionIndex,
      ["count_label", "placement", "offset_y"],
      "Offset Y",
      countLabel.placement?.offset_y,
    ),
  );
  controls.appendChild(
    renderManualRgbaColorEditor(
      tab,
      "Label",
      countLabel.style?.color || "#202020FF",
      (color, _status, options = {}) =>
        updateDocumentSectionPath(
          tab,
          sectionIndex,
          ["count_label", "style", "color"],
          color,
          "Label color updated.",
          options,
        ),
    ),
  );
  controls.appendChild(
    renderDocumentNumberField(
      tab,
      sectionIndex,
      ["count_label", "style", "font_size_pt"],
      "Font size",
      countLabel.style?.font_size_pt || "8",
      { min: "1", step: "0.5" },
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderDocumentManualSectionEditor(tab, section, index) {
  const group = makeElement("div", {
    className: "manual-style-inline-section document-section-source-editor",
  });
  group.appendChild(makeElement("h4", { text: "Manual" }));
  group.appendChild(
    renderEditableAssetReference(tab, {
      assetType: "manual",
      value: section.manual?.id || "",
      required: true,
      placeholder: "Select manual",
      onChange: (assetId) =>
        updateDocumentSection(
          tab,
          index,
          (nextSection) => {
            nextSection.manual = { id: assetId };
          },
          "Section manual source updated.",
        ),
    }),
  );
  group.appendChild(
    renderEditableAssetReference(tab, {
      assetType: "manual-style",
      value: section.manual_style?.id || "",
      required: false,
      placeholder: "Default manual style",
      onChange: (assetId) =>
        updateDocumentSection(
          tab,
          index,
          (nextSection) => {
            nextSection.manual_style = assetId ? { id: assetId } : null;
          },
          "Section manual style updated.",
        ),
    }),
  );
  return group;
}

function renderDocumentImageSourceTypeSelector(tab, section, index) {
  return renderManualEnumSelect(
    "Source",
    ["image-directory", "image-list"],
    section.source?.type || "image-directory",
    (value) =>
      updateDocumentSection(
        tab,
        index,
        (nextSection) => {
          nextSection.source = defaultDocumentSectionSource(value, nextSection.source);
        },
        "Section source type updated.",
      ),
  );
}

function renderDocumentGallerySourceEditor(tab, section, index) {
  const source = section.source || { type: "image-directory", path: "" };
  const group = makeElement("div", {
    className: "manual-style-inline-section document-section-source-editor",
  });
  group.appendChild(makeElement("h4", { text: "Gallery source" }));
  group.appendChild(renderDocumentImageSourceTypeSelector(tab, section, index));
  if (source.type === "image-list") {
    group.appendChild(renderDocumentImageListEditor(tab, source.paths || [], index));
  } else {
    group.appendChild(
      renderStructuredTextInput("Path", source.path || "", (value) =>
        updateDocumentSectionSourceField(tab, index, "path", value),
      ),
    );
  }
  return group;
}

function renderDocumentImageListEditor(tab, paths, sectionIndex) {
  const list = makeElement("div", { className: "document-image-path-list" });
  for (const [pathIndex, path] of paths.entries()) {
    const row = makeElement("div", { className: "document-image-path-row" });
    row.appendChild(
      renderStructuredTextInput("Path", path, (value) =>
        updateDocumentSection(
          tab,
          sectionIndex,
          (nextSection) => {
            nextSection.source.paths[pathIndex] = value;
          },
          "Image path updated.",
          { rerender: false },
        ),
      ),
    );
    const remove = makeIconButton("trash", "Remove image path");
    remove.addEventListener("click", () =>
      updateDocumentSection(
        tab,
        sectionIndex,
        (nextSection) => {
          nextSection.source.paths.splice(pathIndex, 1);
        },
        "Image path removed.",
      ),
    );
    row.appendChild(remove);
    list.appendChild(row);
  }
  const add = makeElement("button", { className: "transformation-add-button", text: "Add image" });
  add.type = "button";
  add.addEventListener("click", () =>
    updateDocumentSection(
      tab,
      sectionIndex,
      (nextSection) => {
        nextSection.source.paths ||= [];
        nextSection.source.paths.push("");
      },
      "Image path added.",
    ),
  );
  list.appendChild(add);
  return list;
}

function renderDocumentGridLayoutEditor(tab, layout, sectionIndex) {
  const group = makeElement("div", {
    className: "manual-style-inline-section document-section-grid-layout-editor",
  });
  group.appendChild(makeElement("h4", { text: "Grid layout" }));
  const controls = makeElement("div", { className: "document-layout-grid" });
  controls.appendChild(renderDocumentNumberField(tab, sectionIndex, ["layout", "columns"], "Columns", layout.columns || 1, { min: "1", step: "1" }));
  controls.appendChild(renderDocumentNumberField(tab, sectionIndex, ["layout", "rows"], "Rows", layout.rows || 1, { min: "1", step: "1" }));
  controls.appendChild(renderDocumentDistanceField(tab, sectionIndex, ["layout", "column_gap"], "Column gap", layout.column_gap));
  controls.appendChild(renderDocumentDistanceField(tab, sectionIndex, ["layout", "row_gap"], "Row gap", layout.row_gap));
  controls.appendChild(
    renderDocumentSectionEnumField(
      tab,
      sectionIndex,
      ["layout", "fill_mode"],
      "Fill mode",
      ["sticky", "spaced"],
      layout.fill_mode || "sticky",
    ),
  );
  controls.appendChild(
    renderDocumentSectionEnumField(
      tab,
      sectionIndex,
      ["layout", "image_scaling", "mode"],
      "Image scaling",
      ["fit", "actual-size"],
      layout.image_scaling?.mode || "fit",
    ),
  );
  controls.appendChild(
    renderDocumentSectionEnumField(
      tab,
      sectionIndex,
      ["layout", "alignment", "horizontal"],
      "Horizontal",
      ["left", "center", "right"],
      layout.alignment?.horizontal || "center",
    ),
  );
  controls.appendChild(
    renderDocumentSectionEnumField(
      tab,
      sectionIndex,
      ["layout", "alignment", "vertical"],
      "Vertical",
      ["top", "center", "bottom"],
      layout.alignment?.vertical || "center",
    ),
  );
  controls.appendChild(
    renderStructuredCheckbox("Require aspect match", Boolean(layout.require_aspect_match), (checked) =>
      updateDocumentSection(
        tab,
        sectionIndex,
        (nextSection) => {
          nextSection.layout.require_aspect_match = checked;
        },
        "Aspect matching updated.",
        { rerender: false },
      ),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderDocumentLayeredPageEditor(tab, section, sectionIndex) {
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Layers" }));
  group.appendChild(renderDocumentLayerList(tab, section.layers || [], sectionIndex));
  return group;
}

function renderDocumentLayerList(tab, layers, sectionIndex) {
  const box = makeElement("div", { className: "document-layer-list" });
  for (const [layerIndex, layer] of layers.entries()) {
    box.appendChild(renderDocumentLayerInsertZone(tab, sectionIndex, layerIndex));
    const layerType = (layer.type || "text") === "image" ? "image" : "text";
    const expanded = documentLayerExpanded(tab, sectionIndex, layerIndex);
    const row = makeElement("section", {
      className: `document-layer-item document-layer-item-${layerType} ${
        expanded ? "expanded" : "collapsed"
      }`,
    });
    setupDocumentLayerDropTarget(row, tab, sectionIndex, layerIndex);
    const header = makeElement("div", { className: "document-layer-item-header" });
    const handle = makeIconButton("drag-handle", "Drag layer to reorder");
    handle.classList.add("document-layer-drag-handle");
    setupDocumentLayerDragSource(handle, tab, sectionIndex, layerIndex);
    header.appendChild(handle);
    header.appendChild(makeElement("h4", { text: titleCase(layerType) }));
    header.appendChild(
      makeElement("span", {
        className: "document-layer-summary",
        text: documentLayerSummary(layer),
      }),
    );
    const toggle = makeIconButton(
      expanded ? "minus" : "plus",
      `${expanded ? "Collapse" : "Expand"} ${titleCase(layerType)} layer`,
    );
    toggle.classList.add("document-layer-toggle");
    toggle.addEventListener("click", () => {
      setDocumentLayerExpanded(tab, sectionIndex, layerIndex, !expanded);
      captureEditorLeftScroll(tab);
      renderEditor();
      saveEditorWorkspace();
    });
    header.appendChild(toggle);
    header.appendChild(renderDocumentLayerDeleteButton(tab, sectionIndex, layerIndex));
    row.appendChild(header);
    if (!expanded) {
      box.appendChild(row);
      continue;
    }
    const content = makeElement("div", {
      className: `document-layer-content document-layer-content-${layerType}`,
    });
    if ((layer.type || "text") === "image") {
      const sourceBox = makeElement("div", {
        className: "document-layer-subbox document-layer-source-subbox",
      });
      sourceBox.appendChild(makeElement("h4", { text: "Source" }));
      sourceBox.appendChild(
        renderStructuredTextInput("Path", layer.path || "", (value) =>
          updateDocumentLayer(
            tab,
            sectionIndex,
            layerIndex,
            (nextLayer) => {
              nextLayer.path = value;
            },
            "Image layer path updated.",
            { rerender: false },
          ),
        ),
      );
      sourceBox.appendChild(
        renderDocumentSectionEnumField(
          tab,
          sectionIndex,
          ["layers", layerIndex, "image_scaling", "mode"],
          "Scaling",
          ["fit", "actual-size"],
          layer.image_scaling?.mode || "fit",
        ),
      );
      content.appendChild(sourceBox);
      content.appendChild(renderDocumentImageLayerBoxEditor(tab, sectionIndex, layerIndex, layer));
    } else {
      const textBox = makeElement("div", {
        className: "document-layer-subbox document-layer-text-subbox",
      });
      textBox.appendChild(makeElement("h4", { text: "Content" }));
      textBox.appendChild(
        renderStructuredTextarea("Text", layer.text || "", (value) =>
          updateDocumentLayer(
            tab,
            sectionIndex,
            layerIndex,
            (nextLayer) => {
              nextLayer.text = value;
            },
            "Text layer updated.",
            { rerender: false },
          ),
        ),
      );
      content.appendChild(textBox);
      content.appendChild(renderDocumentTextLayerStyleEditor(tab, sectionIndex, layerIndex, layer));
      content.appendChild(renderDocumentTextLayerPlacementEditor(tab, sectionIndex, layerIndex, layer));
    }
    row.appendChild(content);
    box.appendChild(row);
  }
  const actions = makeElement("div", { className: "transformation-step-add-actions" });
  setupDocumentLayerDropTarget(actions, tab, sectionIndex, layers.length, {
    internalDropBehavior: "copy",
  });
  actions.appendChild(renderDocumentLayerAddButton(tab, sectionIndex, "text", "Add text"));
  actions.appendChild(renderDocumentLayerAddButton(tab, sectionIndex, "image", "Add image"));
  box.appendChild(actions);
  return box;
}

function documentLayerSummary(layer) {
  if ((layer.type || "text") === "image") {
    return layer.path || "No image path";
  }
  const textValue = String(layer.text || "").replace(/\s+/g, " ").trim();
  if (!textValue) {
    return "No text";
  }
  return textValue.length > 72 ? `${textValue.slice(0, 69)}...` : textValue;
}

function documentLayerExpanded(tab, sectionIndex, layerIndex) {
  return collapsibleCompanionSectionExpanded(
    tab,
    documentLayerCollapseKey(sectionIndex, layerIndex),
    false,
  );
}

function setDocumentLayerExpanded(tab, sectionIndex, layerIndex, expanded) {
  setCollapsibleCompanionSectionExpanded(
    tab,
    documentLayerCollapseKey(sectionIndex, layerIndex),
    expanded,
  );
}

function documentLayerCollapseKey(sectionIndex, layerIndex) {
  return `document:section:${sectionIndex}:layer:${layerIndex}`;
}

function renderDocumentImageLayerBoxEditor(tab, sectionIndex, layerIndex, layer) {
  const box = makeElement("div", {
    className: "document-layer-subbox document-layer-image-box-subbox",
  });
  box.appendChild(makeElement("h4", { text: "Box" }));
  const controls = makeElement("div", { className: "document-layout-grid" });
  for (const [field, label] of [
    ["x", "X"],
    ["y", "Y"],
    ["width", "Width"],
    ["height", "Height"],
  ]) {
    controls.appendChild(
      renderDocumentDistanceField(
        tab,
        sectionIndex,
        ["layers", layerIndex, "box", field],
        label,
        layer.box?.[field],
      ),
    );
  }
  controls.appendChild(
    renderStructuredNumberInput(
      "Opacity",
      layer.opacity ?? 1,
      { min: "0", max: "1", step: "0.05" },
      (value) =>
        updateDocumentLayer(
          tab,
          sectionIndex,
          layerIndex,
          (nextLayer) => {
            nextLayer.opacity = value;
          },
          "Image layer opacity updated.",
          { rerender: false },
        ),
    ),
  );
  controls.appendChild(
    renderStructuredCheckbox(
      "Require aspect match",
      Boolean(layer.require_aspect_match),
      (checked) =>
        updateDocumentLayer(
          tab,
          sectionIndex,
          layerIndex,
          (nextLayer) => {
            nextLayer.require_aspect_match = checked;
          },
          "Image layer aspect matching updated.",
          { rerender: false },
        ),
    ),
  );
  box.appendChild(controls);
  return box;
}

function renderDocumentTextLayerPlacementEditor(tab, sectionIndex, layerIndex, layer) {
  const placement = layer.placement || {};
  const box = makeElement("div", {
    className: "document-layer-subbox document-layer-placement-subbox",
  });
  box.appendChild(makeElement("h4", { text: "Placement" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderDocumentSectionEnumField(
      tab,
      sectionIndex,
      ["layers", layerIndex, "placement", "anchor"],
      "Anchor",
      ["top-left", "top-center", "top-right", "center-left", "center", "center-right", "bottom-left", "bottom-center", "bottom-right"],
      placement.anchor || "center",
    ),
  );
  controls.appendChild(renderDocumentDistanceField(tab, sectionIndex, ["layers", layerIndex, "placement", "offset", "x"], "Offset X", placement.offset?.x));
  controls.appendChild(renderDocumentDistanceField(tab, sectionIndex, ["layers", layerIndex, "placement", "offset", "y"], "Offset Y", placement.offset?.y));
  controls.appendChild(renderDocumentDistanceField(tab, sectionIndex, ["layers", layerIndex, "placement", "box", "width"], "Box width", placement.box?.width));
  controls.appendChild(renderDocumentDistanceField(tab, sectionIndex, ["layers", layerIndex, "placement", "box", "height"], "Box height", placement.box?.height));
  controls.appendChild(
    renderDocumentSectionEnumField(
      tab,
      sectionIndex,
      ["layers", layerIndex, "placement", "text_alignment", "horizontal"],
      "Text align X",
      ["left", "center", "right"],
      placement.text_alignment?.horizontal || "center",
    ),
  );
  controls.appendChild(
    renderDocumentSectionEnumField(
      tab,
      sectionIndex,
      ["layers", layerIndex, "placement", "text_alignment", "vertical"],
      "Text align Y",
      ["top", "middle", "bottom"],
      placement.text_alignment?.vertical || "middle",
    ),
  );
  box.appendChild(controls);
  return box;
}

function renderDocumentTextLayerStyleEditor(tab, sectionIndex, layerIndex, layer) {
  const style = layer.style || {};
  const box = makeElement("div", {
    className: "document-layer-subbox document-layer-style-subbox",
  });
  box.appendChild(makeElement("h4", { text: "Style" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualRgbaColorEditor(null, "Text", style.color || "#202020FF", (color, status, options) =>
      updateDocumentLayer(
        tab,
        sectionIndex,
        layerIndex,
        (nextLayer) => {
          nextLayer.style ||= {};
          nextLayer.style.color = color;
        },
        status,
        options,
      ),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput("Font size pt", style.font_size_pt || "12", { min: "1", step: "1" }, (value) =>
      updateDocumentLayer(
        tab,
        sectionIndex,
        layerIndex,
        (nextLayer) => {
          nextLayer.style ||= {};
          nextLayer.style.font_size_pt = value;
        },
        "Text font size updated.",
        { rerender: false },
      ),
    ),
  );
  box.appendChild(controls);
  return box;
}

function renderDocumentLayerDeleteButton(tab, sectionIndex, layerIndex) {
  const button = makeIconButton("trash", "Delete layer");
  button.addEventListener("click", () =>
    updateDocumentSection(
      tab,
      sectionIndex,
      (nextSection) => {
        nextSection.layers.splice(layerIndex, 1);
      },
      "Layer deleted.",
    ),
  );
  return button;
}

function renderDocumentLayerAddButton(tab, sectionIndex, type, label) {
  const button = makeElement("button", { className: "transformation-add-button", text: label });
  button.type = "button";
  button.addEventListener("click", () =>
    updateDocumentSection(
      tab,
      sectionIndex,
      (nextSection) => {
        nextSection.layers ||= [];
        nextSection.layers.push(
          type === "text" ? defaultDocumentTextLayer() : defaultDocumentImageLayer(),
        );
      },
      "Layer added.",
    ),
  );
  return button;
}

function renderDocumentLayerInsertZone(tab, sectionIndex, layerIndex) {
  const zone = makeElement("div", {
    className: "document-layer-insert-zone",
  });
  setupDocumentLayerDropTarget(zone, tab, sectionIndex, layerIndex);
  return zone;
}

function setupDocumentLayerDragSource(handle, tab, sectionIndex, layerIndex) {
  handle.draggable = true;
  handle.addEventListener("dragstart", (event) => {
    const row = handle.closest(".document-layer-item");
    if (row) {
      const rect = row.getBoundingClientRect();
      event.dataTransfer.setDragImage(
        row,
        event.clientX - rect.left,
        event.clientY - rect.top,
      );
    }
    const payload = { tabId: tab.tabId, sectionIndex, layerIndex };
    state.activeDocumentLayerDrag = payload;
    event.dataTransfer.effectAllowed = "copyMove";
    event.dataTransfer.setData(documentLayerDragMimeType, JSON.stringify(payload));
    row?.classList.add("dragging");
  });
  handle.addEventListener("dragend", () => {
    handle.closest(".document-layer-item")?.classList.remove("dragging");
    state.activeDocumentLayerDrag = null;
    document.querySelectorAll(".document-layer-drag-over").forEach((element) => {
      element.classList.remove("document-layer-drag-over");
    });
  });
}

function setupDocumentLayerDropTarget(
  element,
  tab,
  sectionIndex,
  targetLayerIndex,
  options = {},
) {
  const leaveTarget = () => element.classList.remove("document-layer-drag-over");
  const internalDropBehavior = options.internalDropBehavior || "move";
  element.addEventListener("dragenter", (event) => {
    if (!documentLayerDropAccepted(event, tab, sectionIndex)) {
      return;
    }
    element.classList.add("document-layer-drag-over");
  });
  element.addEventListener("dragover", (event) => {
    if (!documentLayerDropAccepted(event, tab, sectionIndex)) {
      return;
    }
    event.preventDefault();
    event.dataTransfer.dropEffect =
      internalDropBehavior === "copy" ? "copy" : "move";
    element.classList.add("document-layer-drag-over");
  });
  element.addEventListener("dragleave", (event) => {
    if (!element.contains(event.relatedTarget)) {
      leaveTarget();
    }
  });
  element.addEventListener("drop", (event) => {
    if (!documentLayerDropAccepted(event, tab, sectionIndex)) {
      return;
    }
    event.preventDefault();
    leaveTarget();
    const payload = documentLayerDropPayload(event);
    if (
      !payload ||
      payload.tabId !== tab.tabId ||
      payload.sectionIndex !== sectionIndex
    ) {
      return;
    }
    if (internalDropBehavior === "copy") {
      const currentDraft = documentDraft(tab);
      const targetSection = documentSections(currentDraft)[sectionIndex];
      applyDocumentDraft(
        tab,
        copyDocumentLayer(
          currentDraft,
          sectionIndex,
          payload.layerIndex,
          targetSection?.layers?.length || targetLayerIndex,
        ),
        "Document layer copied.",
      );
      return;
    }
    updateDocumentSection(
      tab,
      sectionIndex,
      (nextSection) => {
        moveArrayItem(nextSection.layers, payload.layerIndex, targetLayerIndex);
      },
      "Document layer reordered.",
    );
  });
}

function documentLayerDropAccepted(event, tab, sectionIndex) {
  if (!eventHasDocumentLayerDrag(event)) {
    return false;
  }
  const payload = documentLayerDropPayload(event);
  return payload?.tabId === tab.tabId && payload.sectionIndex === sectionIndex;
}

function eventHasDocumentLayerDrag(event) {
  return (
    Boolean(state.activeDocumentLayerDrag) ||
    Array.from(event.dataTransfer?.types || []).includes(documentLayerDragMimeType)
  );
}

function documentLayerDropPayload(event) {
  const raw = event.dataTransfer?.getData(documentLayerDragMimeType);
  if (!raw) {
    return state.activeDocumentLayerDrag;
  }
  try {
    return JSON.parse(raw);
  } catch (_error) {
    return null;
  }
}

function copyDocumentLayer(draft, sectionIndex, fromIndex, targetIndex) {
  const next = cloneDocumentDraft(draft);
  const sections = documentSections(next);
  next.spec.sections = sections;
  const section = sections[sectionIndex];
  if (!section) {
    return next;
  }
  section.layers = documentLayers(section.layers || []);
  if (fromIndex < 0 || fromIndex >= section.layers.length) {
    return next;
  }
  const layer = JSON.parse(JSON.stringify(section.layers[fromIndex]));
  section.layers.splice(
    Math.max(0, Math.min(targetIndex, section.layers.length)),
    0,
    layer,
  );
  return next;
}

function renderDocumentSectionPageNumberingEditor(tab, section, index) {
  const pageNumbering = section.page_numbering || {};
  const wrapper = makeElement("div", {
    className: "manual-style-optional-section document-section-page-numbering-editor",
  });
  wrapper.appendChild(
    renderStructuredCheckbox("Page numbering", Boolean(pageNumbering.enabled), (checked) =>
      updateDocumentSection(
        tab,
        index,
        (nextSection) => {
          nextSection.page_numbering ||= {};
          nextSection.page_numbering.enabled = checked;
        },
        `Page numbering ${checked ? "enabled" : "disabled"}.`,
      ),
    ),
  );
  if (!pageNumbering.enabled) {
    return wrapper;
  }
  const group = makeElement("div", { className: "manual-style-inline-section" });
  const controls = makeElement("div", { className: "document-layout-grid" });
  controls.appendChild(renderDocumentSectionEnumField(tab, index, ["page_numbering", "visibility", "mode"], "Visibility", ["none", "odd", "even", "all"], pageNumbering.visibility?.mode || "all"));
  controls.appendChild(renderDocumentSectionEnumField(tab, index, ["page_numbering", "style"], "Style", ["arabic", "roman-lower", "roman-upper", "alpha"], pageNumbering.style || "arabic"));
  controls.appendChild(renderDocumentSectionEnumField(tab, index, ["page_numbering", "continuity"], "Continuity", ["continuous", "independent"], pageNumbering.continuity || "continuous"));
  controls.appendChild(renderDocumentTextField(tab, index, ["page_numbering", "template"], "Template", pageNumbering.template || "{page}"));
  controls.appendChild(renderDocumentNumberField(tab, index, ["page_numbering", "first_value"], "First value", pageNumbering.first_value || 1, { min: "1", step: "1" }));
  group.appendChild(controls);
  wrapper.appendChild(group);
  return wrapper;
}

function renderDocumentSectionPaginationEditor(tab, section, index) {
  const stretch = section.pagination?.stretch || {};
  const wrapper = makeElement("div", {
    className: "manual-style-optional-section document-section-stretch-editor",
  });
  const row = makeElement("div", { className: "document-section-stretch-row" });
  row.appendChild(
    renderStructuredCheckbox("Stretch pagination", Boolean(stretch.enabled), (checked) =>
      updateDocumentSection(
        tab,
        index,
        (nextSection) => {
          nextSection.pagination ||= {};
          nextSection.pagination.stretch ||= {};
          nextSection.pagination.stretch.enabled = checked;
        },
        `Stretch pagination ${checked ? "enabled" : "disabled"}.`,
      ),
    ),
  );
  if (stretch.enabled) {
    row.appendChild(
      renderStructuredNumberInput("Weight", stretch.weight || 1, { min: "1", step: "1" }, (value) =>
        updateDocumentSection(
          tab,
          index,
          (nextSection) => {
            nextSection.pagination ||= {};
            nextSection.pagination.stretch ||= {};
            nextSection.pagination.stretch.weight = value;
          },
          "Stretch weight updated.",
          { rerender: false },
        ),
      ),
    );
  }
  wrapper.appendChild(row);
  return wrapper;
}

function renderDocumentTextField(tab, sectionIndex, path, label, value) {
  return renderStructuredTextInput(label, value || "", (nextValue) =>
    updateDocumentSectionPath(tab, sectionIndex, path, nextValue, `${label} updated.`, { rerender: false }),
  );
}

function renderDocumentNumberField(tab, sectionIndex, path, label, value, attributes) {
  return renderStructuredNumberInput(label, value, attributes, (nextValue) =>
    updateDocumentSectionPath(tab, sectionIndex, path, nextValue, `${label} updated.`, { rerender: false }),
  );
}

function renderDocumentDistanceField(tab, sectionIndex, path, label, value) {
  const distance = normalizeDocumentDistance(value);
  const field = makeElement("label", { className: "structured-field scene-distance-field" });
  field.appendChild(makeElement("span", { text: label }));
  const controls = makeElement("div", { className: "scene-distance-controls" });
  const input = makeElement("input", { className: "structured-input" });
  input.type = "number";
  input.step = "0.1";
  input.value = distance.value;
  input.addEventListener("input", () =>
    updateDocumentSectionPath(
      tab,
      sectionIndex,
      path,
      { value: input.value, unit: select.value },
      `${label} updated.`,
      { rerender: false },
    ),
  );
  const select = makeElement("select", { className: "structured-select" });
  for (const unit of ["millimeters", "meters"]) {
    select.appendChild(new Option(unit === "millimeters" ? "mm" : "m", unit));
  }
  select.value = distance.unit;
  select.addEventListener("change", () =>
    updateDocumentSectionPath(
      tab,
      sectionIndex,
      path,
      { value: input.value, unit: select.value },
      `${label} unit updated.`,
      { rerender: false },
    ),
  );
  controls.appendChild(input);
  controls.appendChild(select);
  field.appendChild(controls);
  return field;
}

function renderDocumentSectionEnumField(tab, sectionIndex, path, label, values, currentValue) {
  return renderManualEnumSelect(label, values, currentValue, (value) =>
    updateDocumentSectionPath(tab, sectionIndex, path, value, `${label} updated.`),
  );
}

function renderDocumentSectionAddBox(tab, draft) {
  const box = makeElement("section", {
    className: "document-section-editor document-section-add-box",
  });
  const actions = makeElement("div", { className: "transformation-step-add-actions" });
  for (const [label, sectionType] of [
    ["Add manual", "manual"],
    ["Add gallery", "gallery"],
    ["Add layered page", "layered-page"],
    ["Add set inventory", "set-inventory"],
  ]) {
    const button = makeElement("button", { className: "transformation-add-button", text: label });
    button.type = "button";
    button.addEventListener("click", () =>
      updateDocumentDraft(
        tab,
        (next) => {
          next.spec.sections.push(defaultDocumentSection(sectionType));
        },
        "Document section added.",
      ),
    );
    actions.appendChild(button);
  }
  box.appendChild(actions);
  setupDocumentSectionDropTarget(box, tab, draft, documentSections(draft).length, {
    internalDropBehavior: "copy",
  });
  return box;
}

function documentSectionExpanded(tab, sectionIndex) {
  return collapsibleCompanionSectionExpanded(
    tab,
    `document:section:${sectionIndex}`,
    true,
  );
}

function setDocumentSectionExpanded(tab, sectionIndex, expanded) {
  setCollapsibleCompanionSectionExpanded(
    tab,
    `document:section:${sectionIndex}`,
    expanded,
  );
}

function renderDocumentSectionInsertZone(tab, draft, index) {
  const zone = makeElement("div", {
    className: "document-section-insert-zone",
  });
  setupDocumentSectionDropTarget(zone, tab, draft, index);
  return zone;
}

function setupDocumentSectionDragSource(handle, tab, index) {
  handle.draggable = true;
  handle.addEventListener("dragstart", (event) => {
    state.activeDocumentSectionDrag = { tabId: tab.tabId, index };
    event.dataTransfer.effectAllowed = "copyMove";
    event.dataTransfer.setData("text/plain", `document-section:${index}`);
    handle.closest(".document-section-editor")?.classList.add("dragging");
  });
  handle.addEventListener("dragend", () => {
    handle.closest(".document-section-editor")?.classList.remove("dragging");
    state.activeDocumentSectionDrag = null;
    document.querySelectorAll(".document-section-drag-over").forEach((element) => {
      element.classList.remove("document-section-drag-over");
    });
  });
}

function setupDocumentSectionDropTarget(element, tab, draft, targetIndex, options = {}) {
  const internalDropBehavior = options.internalDropBehavior || "move";
  element.addEventListener("dragover", (event) => {
    const drag = state.activeDocumentSectionDrag;
    if (!drag || drag.tabId !== tab.tabId) {
      return;
    }
    event.preventDefault();
    event.dataTransfer.dropEffect =
      internalDropBehavior === "copy" ? "copy" : "move";
    element.classList.add("document-section-drag-over");
  });
  element.addEventListener("dragleave", () => {
    element.classList.remove("document-section-drag-over");
  });
  element.addEventListener("drop", (event) => {
    const drag = state.activeDocumentSectionDrag;
    if (!drag || drag.tabId !== tab.tabId) {
      return;
    }
    event.preventDefault();
    element.classList.remove("document-section-drag-over");
    if (internalDropBehavior === "copy") {
      const currentDraft = documentDraft(tab);
      applyDocumentDraft(
        tab,
        copyDocumentSection(
          currentDraft,
          drag.index,
          documentSections(currentDraft).length,
        ),
        "Document section copied.",
      );
      return;
    }
    updateDocumentDraft(
      tab,
      (next) => {
        moveArrayItem(next.spec.sections, drag.index, targetIndex);
      },
      "Document section reordered.",
    );
  });
}

function copyDocumentSection(draft, fromIndex, targetIndex) {
  const next = cloneDocumentDraft(draft);
  const sections = documentSections(next);
  if (fromIndex < 0 || fromIndex >= sections.length) {
    next.spec.sections = sections;
    return next;
  }
  const section = JSON.parse(JSON.stringify(sections[fromIndex]));
  sections.splice(Math.max(0, Math.min(targetIndex, sections.length)), 0, section);
  next.spec.sections = sections;
  return next;
}

function updateDocumentSectionSourceField(tab, sectionIndex, key, value) {
  updateDocumentSection(
    tab,
    sectionIndex,
    (nextSection) => {
      nextSection.source[key] = value;
    },
    `${titleCase(key.replaceAll("_", " "))} updated.`,
    { rerender: false },
  );
}

function updateDocumentSectionPath(tab, sectionIndex, path, value, status, options = {}) {
  updateDocumentSection(
    tab,
    sectionIndex,
    (nextSection) => {
      ensureNestedPath(nextSection, path);
      setNestedValue(nextSection, path, value);
    },
    status,
    options,
  );
}

function updateDocumentLayer(tab, sectionIndex, layerIndex, updater, status, options = {}) {
  updateDocumentSection(
    tab,
    sectionIndex,
    (nextSection) => {
      nextSection.layers ||= [];
      updater(nextSection.layers[layerIndex]);
    },
    status,
    options,
  );
}

function updateDocumentSection(tab, sectionIndex, updater, status, options = {}) {
  updateDocumentDraft(
    tab,
    (next) => {
      updater(next.spec.sections[sectionIndex]);
    },
    status,
    options,
  );
}

function updateDocumentDraft(tab, updater, status, options = {}) {
  const next = cloneDocumentDraft(documentDraft(tab));
  updater(next);
  applyDocumentDraft(tab, next, status, options);
}

function applyDocumentDraft(tab, draft, status, options = {}) {
  const shouldRerender = options.rerender !== false;
  if (shouldRerender) {
    captureEditorLeftScroll(tab);
  }
  const normalized = normalizeDocumentDraft(draft);
  applyStructuredAssetDraft(
    tab,
    documentSourceObject(normalized),
    {
      description: normalized.description || null,
      sections: normalized.spec.sections,
      page_format: assetReferenceDetail(tab, "page-format", normalized.spec.page_format),
    },
    status,
    {
      ...options,
      rerender: shouldRerender,
      draftKey: "document",
      normalizedDraft: normalized,
    },
  );
}

function documentDraft(tab) {
  const pending = pendingStructuredDraft(tab, "document");
  if (pending) {
    return cloneDocumentDraft(pending);
  }
  const cached = tab.companionState?.documentDraft;
  if (cached?.content === tab.content) {
    return cloneDocumentDraft(cached.draft);
  }
  const data = assetDetailData(tab) || {};
  const draft = normalizeDocumentDraft({
    id: data.id || tab.asset?.asset_id || "document",
    description: data.description || "",
    tags: Array.isArray(data.tags) ? data.tags : tab.asset?.tags || [],
    spec: data.spec || {
      page_format: data.page_format?.asset_id || data.page_format || "",
      sections: data.sections || [],
    },
  });
  tab.companionState ||= {};
  tab.companionState.documentDraft = {
    content: tab.content,
    draft: cloneDocumentDraft(draft),
  };
  return draft;
}

function normalizeDocumentDraft(draft = {}) {
  const spec = draft.spec || {};
  return {
    id: draft.id || "",
    description: draft.description || null,
    tags: Array.isArray(draft.tags) ? draft.tags : [],
    spec: {
      page_format: spec.page_format || "",
      page_setup: spec.page_setup || null,
      page_count_policy: spec.page_count_policy || {},
      raster_image_policy: spec.raster_image_policy || {},
      background: spec.background || null,
      sections: documentSections({ spec }),
    },
  };
}

function documentSections(draft) {
  const sections = draft?.spec?.sections;
  if (!Array.isArray(sections) || sections.length === 0) {
    return [defaultDocumentSection("gallery")];
  }
  return sections.map((section) => normalizeDocumentSection(section));
}

function normalizeDocumentSection(section = {}) {
  const common = {
    name: section.name || null,
    background: section.background || null,
    page_numbering: section.page_numbering || {},
    pagination: section.pagination || {},
  };
  if (section.type === "layered-page") {
    return {
      type: "layered-page",
      ...common,
      layers: documentLayers(section.layers || []),
    };
  }
  if (section.type === "manual") {
    return {
      type: "manual",
      ...common,
      manual: section.manual || { id: "" },
      manual_style: section.manual_style || null,
      layout: defaultDocumentSectionLayout(section.layout || {}),
    };
  }
  if (section.type === "set-inventory") {
    return {
      type: "set-inventory",
      ...common,
      set_id: section.set_id || null,
      layout: defaultDocumentInventoryLayout(section.layout || {}),
      rendering: defaultDocumentInventoryRendering(section.rendering || {}),
      tile_style: defaultDocumentInventoryTileStyle(section.tile_style || {}),
      count_label: defaultDocumentInventoryCountLabel(section.count_label || {}),
    };
  }
  return {
    type: "gallery",
    ...common,
    source: defaultDocumentSectionSource(
      section.source?.type || "image-directory",
      section.source,
    ),
    layout: defaultDocumentSectionLayout(section.layout || {}),
  };
}

function defaultDocumentSection(type = "gallery", previous = {}) {
  if (type === "layered-page") {
    return normalizeDocumentSection({
      name: previous.name || "",
      type: "layered-page",
      layers: Array.isArray(previous.layers) ? previous.layers : [defaultDocumentTextLayer()],
      background: previous.background || null,
      page_numbering: previous.page_numbering || {},
      pagination: previous.pagination || {},
    });
  }
  if (type === "set-inventory") {
    return normalizeDocumentSection({
      name: previous.name || "",
      type: "set-inventory",
      set_id: previous.set_id || null,
      layout: defaultDocumentInventoryLayout(previous.layout || {}),
      rendering: defaultDocumentInventoryRendering(previous.rendering || {}),
      tile_style: defaultDocumentInventoryTileStyle(previous.tile_style || {}),
      count_label: defaultDocumentInventoryCountLabel(previous.count_label || {}),
      background: previous.background || null,
      page_numbering: previous.page_numbering || {},
      pagination: previous.pagination || {},
    });
  }
  if (type === "manual") {
    return normalizeDocumentSection({
      name: previous.name || "",
      type: "manual",
      manual: previous.manual || previous.source?.manual || { id: "" },
      manual_style: previous.manual_style || null,
      layout: defaultDocumentSectionLayout(previous.layout || {}),
      background: previous.background || null,
      page_numbering: previous.page_numbering || {},
      pagination: previous.pagination || {},
    });
  }
  return normalizeDocumentSection({
    name: previous.name || "",
    type: "gallery",
    source: defaultDocumentSectionSource(
      previous.source?.type || "image-directory",
      previous.source,
    ),
    layout: defaultDocumentSectionLayout(previous.layout || {}),
    background: previous.background || null,
    page_numbering: previous.page_numbering || {},
    pagination: previous.pagination || {},
  });
}

function defaultDocumentInventoryLayout(previous = {}) {
  return {
    type: "auto-tile-grid",
    tile_size: documentDistanceOrDefault(previous.tile_size, "20"),
    min_column_gap: documentDistanceOrDefault(previous.min_column_gap, "2"),
    min_row_gap: documentDistanceOrDefault(previous.min_row_gap, "2"),
    outer_gutters: previous.outer_gutters !== false,
    alignment: previous.alignment || { horizontal: "center", vertical: "top" },
    section_padding: previous.section_padding || documentPadding("0"),
  };
}

function documentDistanceOrDefault(value, defaultValue) {
  return value && typeof value === "object" && "value" in value
    ? value
    : documentDistance(defaultValue);
}

function defaultDocumentInventoryRendering(previous = {}) {
  return {
    scene_preset_id: previous.scene_preset_id || null,
    output: {
      type: "pixel",
      size: {
        width_px: previous.output?.size?.width_px || 256,
        height_px: previous.output?.size?.height_px || 256,
      },
    },
    background: previous.background || "#FFFFFF00",
    framing: previous.framing || {
      type: "fit",
      target: { type: "visible-objects" },
      margin_ratio: 0.08,
    },
  };
}

function defaultDocumentInventoryTileStyle(previous = {}) {
  return {
    spacing: defaultDocumentTileSpacing(previous.spacing, previous.padding),
    frame: {
      border: previous.frame?.border || defaultDocumentTileBorder(),
      corners: previous.frame?.corners || {
        shape: "square",
        radius: documentDistance("0"),
      },
    },
  };
}

function defaultDocumentTileSpacing(spacing = null, legacyPadding = null) {
  if (spacing) {
    return {
      horizontal: documentDistanceOrDefault(spacing.horizontal, "1"),
      vertical: documentDistanceOrDefault(spacing.vertical, "1"),
    };
  }
  if (legacyPadding) {
    return {
      horizontal: documentMaxDistance(
        legacyPadding.left,
        legacyPadding.right,
        "1",
      ),
      vertical: documentMaxDistance(
        legacyPadding.top,
        legacyPadding.bottom,
        "1",
      ),
    };
  }
  return {
    horizontal: documentDistance("1"),
    vertical: documentDistance("1"),
  };
}

function documentMaxDistance(first, second, defaultValue) {
  const left = documentDistanceOrDefault(first, defaultValue);
  const right = documentDistanceOrDefault(second, defaultValue);
  if (left.unit === right.unit && Number(left.value) < Number(right.value)) {
    return right;
  }
  return left;
}

function defaultDocumentTileBorder() {
  return {
    width: documentDistance("0.25"),
    color: "#808080FF",
    style: "solid",
  };
}

function defaultDocumentInventoryCountLabel(previous = {}) {
  return {
    mode: previous.mode || "only-multiple",
    template: previous.template || "x {count}",
    placement: defaultDocumentInventoryCountLabelPlacement(previous.placement || {}),
    style: previous.style || {
      color: "#202020FF",
      font_size_pt: "8",
      font: { type: "system", family: "system-sans" },
    },
  };
}

function defaultDocumentInventoryCountLabelPlacement(previous = {}) {
  return {
    anchor: previous.anchor || "bottom-right",
    offset_x: previous.offset_x || documentDistance("-1"),
    offset_y: previous.offset_y || documentDistance("-1"),
  };
}

function defaultDocumentSectionSource(type, previous = {}) {
  if (type === "image-directory") {
    return { type, path: previous.path || "" };
  }
  if (type === "image-list") {
    return { type, paths: Array.isArray(previous.paths) ? previous.paths : [] };
  }
  return { type: "image-directory", path: "" };
}

function defaultDocumentSectionLayout(previous = {}) {
  return {
    type: "grid",
    columns: previous.columns || 1,
    rows: previous.rows || 1,
    image_scaling: previous.image_scaling || { mode: "fit" },
    require_aspect_match: Boolean(previous.require_aspect_match),
    fill_mode: previous.fill_mode || "sticky",
    alignment: previous.alignment || { horizontal: "center", vertical: "center" },
    column_gap: previous.column_gap || documentDistance("0"),
    row_gap: previous.row_gap || documentDistance("0"),
    cell_padding: previous.cell_padding || documentPadding("0"),
    tile_border: previous.tile_border || null,
  };
}

function documentLayers(layers = []) {
  if (!Array.isArray(layers)) {
    return [];
  }
  return layers.map((layer) =>
    (layer.type || "text") === "image"
      ? normalizeDocumentImageLayer(layer)
      : normalizeDocumentTextLayer(layer),
  );
}

function defaultDocumentTextLayer() {
  return normalizeDocumentTextLayer({
    type: "text",
    text: "Text",
    placement: {
      anchor: "center",
      offset: { x: documentDistance("0"), y: documentDistance("0") },
      box: {
        width: documentDistance("40"),
        height: documentDistance("10"),
      },
      text_alignment: { horizontal: "center", vertical: "middle" },
    },
    style: {
      color: "#202020FF",
      font_size_pt: "12",
      font: { type: "system", family: "system-sans" },
    },
  });
}

function defaultDocumentImageLayer() {
  return normalizeDocumentImageLayer({
    type: "image",
    path: "",
    box: {
      x: documentDistance("0"),
      y: documentDistance("0"),
      width: documentDistance("10"),
      height: documentDistance("10"),
    },
    image_scaling: { mode: "fit" },
    opacity: 1,
  });
}

function normalizeDocumentTextLayer(layer = {}) {
  return {
    type: "text",
    text: layer.text || "Text",
    placement: layer.placement || {
      anchor: "center",
      offset: { x: documentDistance("0"), y: documentDistance("0") },
      box: {
        width: documentDistance("40"),
        height: documentDistance("10"),
      },
      text_alignment: { horizontal: "center", vertical: "middle" },
    },
    style: layer.style || {
      color: "#202020FF",
      font_size_pt: "12",
      font: { type: "system", family: "system-sans" },
    },
  };
}

function normalizeDocumentImageLayer(layer = {}) {
  return {
    type: "image",
    path: layer.path || "",
    box: layer.box || {
      x: documentDistance("0"),
      y: documentDistance("0"),
      width: documentDistance("10"),
      height: documentDistance("10"),
    },
    image_scaling: layer.image_scaling || { mode: "fit" },
    require_aspect_match: Boolean(layer.require_aspect_match),
    opacity: layer.opacity ?? 1,
  };
}

function documentDistance(value, unit = "millimeters") {
  return { value: String(value), unit };
}

function normalizeDocumentDistance(value) {
  if (value && typeof value === "object") {
    return {
      value: value.value ?? "0",
      unit: value.unit || "millimeters",
    };
  }
  return documentDistance(value || "0");
}

function documentPadding(value) {
  return {
    top: documentDistance(value),
    right: documentDistance(value),
    bottom: documentDistance(value),
    left: documentDistance(value),
  };
}

function cloneDocumentDraft(draft) {
  return JSON.parse(JSON.stringify(normalizeDocumentDraft(draft)));
}

function documentSourceWithDraft(draft) {
  return `${serializeSimpleYamlDocument(normalizeDocumentDraft(draft)).join("\n")}\n`;
}

function documentSourceObject(draft) {
  return normalizeDocumentDraft(draft);
}

function serializeSimpleYamlDocument(value) {
  return serializeSimpleYamlValue(value, 0, null);
}

function serializeSimpleYamlValue(value, indent, key) {
  const prefix = " ".repeat(indent);
  if (Array.isArray(value)) {
    if (key !== null) {
      if (value.length === 0) {
        return [`${prefix}${key}: []`];
      }
      const lines = [`${prefix}${key}:`];
      for (const item of value) {
        lines.push(...serializeSimpleYamlListItem(item, indent + 2));
      }
      return lines;
    }
    return value.flatMap((item) => serializeSimpleYamlListItem(item, indent));
  }
  if (value && typeof value === "object") {
    const entries = Object.entries(value).filter(([, entryValue]) => entryValue !== undefined);
    if (key !== null) {
      if (entries.length === 0 || value === null) {
        return [`${prefix}${key}: {}`];
      }
      const lines = [`${prefix}${key}:`];
      for (const [entryKey, entryValue] of entries) {
        lines.push(...serializeSimpleYamlValue(entryValue, indent + 2, entryKey));
      }
      return lines;
    }
    return entries.flatMap(([entryKey, entryValue]) =>
      serializeSimpleYamlValue(entryValue, indent, entryKey),
    );
  }
  if (key === null) {
    return [`${prefix}${formatSimpleYamlScalar(value)}`];
  }
  return [`${prefix}${key}: ${formatSimpleYamlScalar(value)}`];
}

function serializeSimpleYamlListItem(value, indent) {
  const prefix = " ".repeat(indent);
  if (value && typeof value === "object" && !Array.isArray(value)) {
    const entries = Object.entries(value).filter(([, entryValue]) => entryValue !== undefined);
    if (entries.length === 0) {
      return [`${prefix}- {}`];
    }
    const [[firstKey, firstValue], ...rest] = entries;
    if (firstValue && typeof firstValue === "object") {
      const lines = [`${prefix}- ${firstKey}:`];
      lines.push(...serializeSimpleYamlValue(firstValue, indent + 4, null));
      for (const [entryKey, entryValue] of rest) {
        lines.push(...serializeSimpleYamlValue(entryValue, indent + 2, entryKey));
      }
      return lines;
    }
    const lines = [`${prefix}- ${firstKey}: ${formatSimpleYamlScalar(firstValue)}`];
    for (const [entryKey, entryValue] of rest) {
      lines.push(...serializeSimpleYamlValue(entryValue, indent + 2, entryKey));
    }
    return lines;
  }
  return [`${prefix}- ${formatSimpleYamlScalar(value)}`];
}

function formatSimpleYamlScalar(value) {
  if (value === null) {
    return "null";
  }
  if (typeof value === "boolean") {
    return formatYamlBoolean(value);
  }
  if (typeof value === "number") {
    return formatYamlNumberScalar(value);
  }
  return formatYamlScalar(value);
}

function ensureNestedPath(target, path) {
  let current = target;
  for (let index = 0; index < path.length - 1; index += 1) {
    const segment = path[index];
    const nextSegment = path[index + 1];
    if (current[segment] === undefined || current[segment] === null) {
      current[segment] = typeof nextSegment === "number" ? [] : {};
    }
    current = current[segment];
  }
}

function moveArrayItem(items, fromIndex, toIndex) {
  if (fromIndex === toIndex || fromIndex < 0 || fromIndex >= items.length) {
    return;
  }
  const [item] = items.splice(fromIndex, 1);
  const adjusted = fromIndex < toIndex ? toIndex - 1 : toIndex;
  items.splice(Math.max(0, Math.min(items.length, adjusted)), 0, item);
}

function renderManualStyleEditor(tab) {
  const draft = manualStyleDraft(tab);
  const fragment = document.createDocumentFragment();
  fragment.appendChild(renderManualSubassemblyEditor(tab, draft));
  fragment.appendChild(renderManualBufferEditor(tab, draft));
  fragment.appendChild(
    renderManualBufferEditor(tab, draft, {
      path: "complex.buffer",
      sectionId: "manual-style:complex-buffer",
      title: "Complex buffer",
      statusPrefix: "Complex buffer",
    }),
  );
  fragment.appendChild(renderManualRepetitionEditor(tab, draft));
  fragment.appendChild(
    renderManualRepetitionEditor(tab, draft, {
      path: "complex.repetition",
      sectionId: "manual-style:complex-repetition",
      title: "Complex repetition",
      statusPrefix: "Complex repetition",
    }),
  );
  fragment.appendChild(renderManualComplexEditor(tab, draft));
  fragment.appendChild(renderManualRenderStyleSetEditor(tab, draft));
  return fragment;
}

function renderManualSubassemblyEditor(tab, draft) {
  const { section, body, expanded } = makeCollapsibleCompanionSection(
    tab,
    "manual-style:subassembly",
    "Subassembly",
    true,
  );
  if (!expanded) {
    return section;
  }
  const editor = makeElement("div", { className: "manual-style-block-editor" });
  const sceneEnvironmentRow = makeElement("div", {
    className: "manual-style-compact-grid",
  });
  sceneEnvironmentRow.appendChild(
    renderManualScenePresetReference(
      tab,
      "Scene preset",
      draft.subassembly.scenePresetId,
      false,
      (assetId) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            next.subassembly.scenePresetId = assetId;
          },
          "Subassembly scene preset updated.",
        ),
    ),
  );
  sceneEnvironmentRow.appendChild(
    renderManualEnvironmentOverrideEditor(
      tab,
      draft.subassembly.environment,
      (environment, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            next.subassembly.environment = environment;
          },
          status,
          options,
        ),
    ),
  );
  editor.appendChild(sceneEnvironmentRow);
  editor.appendChild(
    renderManualRenderOutputEditor(
      tab,
      "Output",
      draft.subassembly.output,
      (output, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            next.subassembly.output = output;
          },
          status,
          options,
        ),
      "subassembly.output",
    ),
  );
  const compact = makeElement("div", { className: "manual-style-compact-grid" });
  compact.appendChild(
    renderManualInlineSection(
      "Background",
      renderManualRgbaColorEditor(
        tab,
        "Background",
        draft.subassembly.background,
        (color, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              next.subassembly.background = color;
            },
            status,
            options,
          ),
      ),
    ),
  );
  compact.appendChild(
    renderManualFramingEditor(
      tab,
      "Framing",
      draft.subassembly.framing,
      false,
      (framing, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            next.subassembly.framing = framing;
          },
          status,
          options,
        ),
    ),
  );
  editor.appendChild(compact);
  body.appendChild(editor);
  return section;
}

function manualBufferAt(draft, path = "buffer") {
  return path === "complex.buffer" ? draft.complex.buffer : draft.buffer;
}

function updateManualBufferAt(next, path, updater) {
  updater(manualBufferAt(next, path), next);
}

function manualRepetitionAt(draft, path = "repetition") {
  return path === "complex.repetition" ? draft.complex.repetition : draft.repetition;
}

function updateManualRepetitionAt(next, path, updater) {
  updater(manualRepetitionAt(next, path), next);
}

function renderManualBufferEditor(tab, draft, options = {}) {
  const bufferPath = options.path || "buffer";
  const buffer = manualBufferAt(draft, bufferPath);
  const title = options.title || "Buffer";
  const statusPrefix = options.statusPrefix || title;
  const sectionId = options.sectionId || "manual-style:buffer";
  const { section, body, expanded } = makeCollapsibleCompanionSection(
    tab,
    sectionId,
    title,
  );
  if (!expanded) {
    return section;
  }
  const editor = makeElement("div", { className: "manual-style-block-editor" });
  editor.appendChild(renderManualBufferViewEditor(tab, draft, options));
  const sceneEnvironmentRow = makeElement("div", {
    className: "manual-style-compact-grid",
  });
  sceneEnvironmentRow.appendChild(
    renderManualScenePresetReference(
      tab,
      "Scene preset override",
      buffer.scenePresetId,
      true,
      (assetId) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualBufferAt(next, bufferPath, (bufferDraft) => {
              bufferDraft.scenePresetId = assetId;
            });
          },
          `${statusPrefix} scene preset override updated.`,
        ),
      () =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualBufferAt(next, bufferPath, (bufferDraft) => {
              bufferDraft.scenePresetId = "";
            });
          },
          `${statusPrefix} scene preset override cleared.`,
        ),
    ),
  );
  sceneEnvironmentRow.appendChild(
    renderManualEnvironmentOverrideEditor(
      tab,
      buffer.environment,
      (environment, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualBufferAt(next, bufferPath, (bufferDraft) => {
              bufferDraft.environment = environment;
            });
          },
          status,
          options,
        ),
    ),
  );
  editor.appendChild(sceneEnvironmentRow);
  editor.appendChild(renderManualBufferPresentationEditor(tab, draft, options));
  editor.appendChild(renderManualBufferPresentationLayoutEditor(tab, draft, options));
  const presentation = buffer.presentation;
  editor.appendChild(
    renderManualCountLabelEditor(tab, "Count label", presentation.countLabel, (value, status, options = {}) =>
      updateManualStyleDraft(
        tab,
        (next) => {
          updateManualBufferAt(next, bufferPath, (bufferDraft) => {
            bufferDraft.presentation.countLabel = value;
          });
        },
        status,
        options,
      ),
    ),
  );
  const compact = makeElement("div", { className: "manual-style-compact-grid" });
  compact.appendChild(
    renderManualOptionalRenderOutputEditor(
      tab,
      "Tile output",
      buffer.tileOutput,
      (output, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualBufferAt(next, bufferPath, (bufferDraft) => {
              bufferDraft.tileOutput = output;
            });
          },
          status,
          options,
        ),
      `${bufferPath}.tile_output`,
    ),
  );
  compact.appendChild(
    renderManualOptionalRgbaColorEditor(
      tab,
      "Tile background",
      buffer.tileBackground,
      (color, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualBufferAt(next, bufferPath, (bufferDraft) => {
              bufferDraft.tileBackground = color;
            });
          },
          status,
          options,
        ),
    ),
  );
  compact.appendChild(
    renderManualFramingEditor(
      tab,
      "Tile framing",
      buffer.tileFraming,
      true,
      (framing, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualBufferAt(next, bufferPath, (bufferDraft) => {
              bufferDraft.tileFraming = framing;
            });
          },
          status,
          options,
        ),
    ),
  );
  compact.appendChild(renderManualBufferTileScaleEditor(tab, draft, options));
  compact.appendChild(
    renderManualOptionalRenderOutputEditor(
      tab,
      "Collage output",
      presentation.collageOutput,
      (output, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualBufferAt(next, bufferPath, (bufferDraft) => {
              bufferDraft.presentation.collageOutput = output;
            });
          },
          status,
          options,
        ),
      `${bufferPath}.presentation.collage_output`,
    ),
  );
  compact.appendChild(
    renderManualCollageContentFitEditor(
      tab,
      "buffer",
      presentation,
      (next, value) => {
        updateManualBufferAt(next, bufferPath, (bufferDraft) => {
          bufferDraft.presentation.collageContentFit = value;
        });
      },
    ),
  );
  compact.appendChild(
    renderManualOptionalRgbaColorEditor(
      tab,
      "Collage background",
      presentation.collageBackground,
      (color, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualBufferAt(next, bufferPath, (bufferDraft) => {
              bufferDraft.presentation.collageBackground = color;
            });
          },
          status,
          options,
        ),
    ),
  );
  compact.appendChild(
    renderManualPixelPaddingEditor(
      "Collage padding",
      presentation.collagePadding,
      (padding, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualBufferAt(next, bufferPath, (bufferDraft) => {
              bufferDraft.presentation.collagePadding = padding;
            });
          },
          status,
          options,
        ),
    ),
  );
  editor.appendChild(compact);
  editor.appendChild(
    renderManualComplexFrameEditor(
      tab,
      "Buffer composition",
      presentation.frame || null,
      (frame, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualBufferAt(next, bufferPath, (bufferDraft) => {
              bufferDraft.presentation.frame = frame;
            });
          },
          status,
          options,
        ),
    ),
  );
  if (presentation.type === "framed-tiles") {
    editor.appendChild(
      renderManualComplexFrameEditor(
        tab,
        "Buffer tile",
        presentation.tile?.frame || null,
        (frame, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.presentation.tile.frame = frame;
              });
            },
            status,
            options,
          ),
      ),
    );
  }
  body.appendChild(editor);
  return section;
}

function renderManualBufferPresentationEditor(tab, draft, options = {}) {
  const bufferPath = options.path || "buffer";
  const statusPrefix = options.statusPrefix || "Buffer";
  const presentation = manualBufferAt(draft, bufferPath).presentation;
  const group = makeElement("div", { className: "manual-style-compact-grid" });
  group.appendChild(
    renderManualEnumSelect(
      "Presentation",
      ["collage", "framed-tiles"],
      presentation.type,
      (value) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualBufferAt(next, bufferPath, (bufferDraft) => {
              bufferDraft.presentation = defaultManualBufferPresentation(
                value,
                bufferDraft.presentation,
              );
            });
          },
          `${statusPrefix} presentation updated.`,
        ),
    ),
  );
  return group;
}

function renderManualBufferPresentationLayoutEditor(tab, draft, options = {}) {
  const bufferPath = options.path || "buffer";
  const statusPrefix = options.statusPrefix || "Buffer";
  const presentation = manualBufferAt(draft, bufferPath).presentation;
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Tile layout" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  const isFramed = presentation.type === "framed-tiles";
  const layout = isFramed
    ? presentation.layout || defaultManualFramedTileLayout("horizontal")
    : presentation.layout || defaultManualBufferLayout("horizontal");
  controls.appendChild(
    renderManualEnumSelect(
      "Layout",
      ["horizontal", "vertical", "grid"],
      layout.type,
      (value) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualBufferAt(next, bufferPath, (bufferDraft) => {
              bufferDraft.presentation.layout = isFramed
                ? defaultManualFramedTileLayout(value, bufferDraft.presentation.layout)
                : defaultManualBufferLayout(value, bufferDraft.presentation.layout);
            });
          },
          `${statusPrefix} tile layout updated.`,
        ),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Spacing px",
      layout.spacingPx,
      { min: "0", step: "1" },
      (value) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualBufferAt(next, bufferPath, (bufferDraft) => {
              bufferDraft.presentation.layout.spacingPx = value;
            });
          },
          `${statusPrefix} tile spacing updated.`,
          { rerender: false },
        ),
    ),
  );
  if (!isFramed && layout.type === "grid") {
    controls.appendChild(
      renderStructuredNumberInput(
        "Columns",
        layout.columns,
        { min: "1", step: "1" },
        (value) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.presentation.layout.columns = value;
              });
            },
            `${statusPrefix} tile column count updated.`,
            { rerender: false },
          ),
      ),
    );
  }
  if (isFramed) {
    controls.appendChild(
      renderManualEnumSelect(
        "Horizontal align",
        ["left", "center", "right", "stretch"],
        layout.horizontalAlignment || "center",
        (value) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.presentation.layout.horizontalAlignment = value;
              });
            },
            `${statusPrefix} framed tile horizontal alignment updated.`,
            { rerender: false },
          ),
      ),
    );
  }
  if (isFramed) {
    controls.appendChild(
      renderManualEnumSelect(
        "Vertical align",
        ["top", "center", "bottom", "stretch"],
        layout.verticalAlignment || "center",
        (value) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.presentation.layout.verticalAlignment = value;
              });
            },
            `${statusPrefix} framed tile vertical alignment updated.`,
            { rerender: false },
          ),
      ),
    );
  }
  group.appendChild(controls);
  return group;
}

function renderManualRepetitionEditor(tab, draft, options = {}) {
  const repetitionPath = options.path || "repetition";
  const repetition = manualRepetitionAt(draft, repetitionPath);
  const title = options.title || "Repetition";
  const statusPrefix = options.statusPrefix || title;
  const sectionId = options.sectionId || "manual-style:repetition";
  const { section, body, expanded } = makeCollapsibleCompanionSection(
    tab,
    sectionId,
    title,
  );
  if (!expanded) {
    return section;
  }
  const editor = makeElement("div", { className: "manual-style-block-editor" });
  editor.appendChild(renderManualRepetitionPresentationEditor(tab, draft, options));
  editor.appendChild(renderManualRepetitionHideOriginalEditor(tab, draft, options));
  const sceneEnvironmentRow = makeElement("div", {
    className: "manual-style-compact-grid",
  });
  sceneEnvironmentRow.appendChild(
    renderManualScenePresetReference(
      tab,
      "Scene preset override",
      repetition.scenePresetId,
      true,
      (assetId) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
              repetitionDraft.scenePresetId = assetId;
            });
          },
          `${statusPrefix} scene preset override updated.`,
        ),
      () =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
              repetitionDraft.scenePresetId = "";
            });
          },
          `${statusPrefix} scene preset override cleared.`,
        ),
    ),
  );
  sceneEnvironmentRow.appendChild(
    renderManualEnvironmentOverrideEditor(
      tab,
      repetition.environment,
      (environment, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
              repetitionDraft.environment = environment;
            });
          },
          status,
          options,
        ),
    ),
  );
  editor.appendChild(sceneEnvironmentRow);
  editor.appendChild(
    renderManualCountLabelEditor(tab, "Count label", repetition.countLabel, (value, status, options = {}) =>
      updateManualStyleDraft(
        tab,
        (next) => {
          updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
            repetitionDraft.countLabel = value;
          });
        },
        status,
        options,
      ),
    ),
  );
  editor.appendChild(
    renderManualAdditionSymbolEditor(tab, repetition.additionSymbol, options),
  );
  const compact = makeElement("div", { className: "manual-style-compact-grid" });
  compact.appendChild(
    renderManualOptionalRenderOutputEditor(
      tab,
      "Tile output",
      repetition.tileOutput,
      (output, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
              repetitionDraft.tileOutput = output;
            });
          },
          status,
          options,
        ),
      `${repetitionPath}.tile_output`,
    ),
  );
  compact.appendChild(
    renderManualOptionalRgbaColorEditor(
      tab,
      "Tile background",
      repetition.tileBackground,
      (color, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
              repetitionDraft.tileBackground = color;
            });
          },
          status,
          options,
        ),
    ),
  );
  compact.appendChild(
    renderManualFramingEditor(
      tab,
      "Tile framing",
      repetition.tileFraming,
      true,
      (framing, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
              repetitionDraft.tileFraming = framing;
            });
          },
          status,
          options,
        ),
    ),
  );
  compact.appendChild(
    renderManualOptionalRenderOutputEditor(
      tab,
      "Collage output",
      repetition.collageOutput,
      (output, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
              repetitionDraft.collageOutput = output;
            });
          },
          status,
          options,
        ),
      `${repetitionPath}.collage_output`,
    ),
  );
  compact.appendChild(
    renderManualCollageContentFitEditor(
      tab,
      "repetition",
      repetition,
      (next, value) => {
        updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
          repetitionDraft.collageContentFit = value;
        });
      },
    ),
  );
  compact.appendChild(
    renderManualOptionalRgbaColorEditor(
      tab,
      "Collage background",
      repetition.collageBackground,
      (color, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
              repetitionDraft.collageBackground = color;
            });
          },
          status,
          options,
        ),
    ),
  );
  compact.appendChild(
    renderManualPixelPaddingEditor(
      "Collage padding",
      repetition.collagePadding,
      (padding, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
              repetitionDraft.collagePadding = padding;
            });
          },
          status,
          options,
        ),
    ),
  );
  editor.appendChild(compact);
  editor.appendChild(
    renderManualComplexFrameEditor(
      tab,
      `${statusPrefix} composition`,
      repetition.frame || null,
      (frame, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
              repetitionDraft.frame = frame;
            });
          },
          status,
          options,
        ),
    ),
  );
  body.appendChild(editor);
  return section;
}

function renderManualComplexEditor(tab, draft) {
  const { section, body, expanded } = makeCollapsibleCompanionSection(
    tab,
    "manual-style:complex",
    "Complex",
  );
  if (!expanded) {
    return section;
  }
  const editor = makeElement("div", { className: "manual-style-block-editor" });
  const compact = makeElement("div", { className: "manual-style-compact-grid" });
  compact.appendChild(
    renderStructuredCheckbox("Allow complex step results", draft.complex.allow, (checked) =>
      updateManualStyleDraft(
        tab,
        (next) => {
          next.complex.allow = checked;
        },
        `Complex step results ${checked ? "enabled" : "disabled"}.`,
      ),
    ),
  );
  compact.appendChild(
    renderStructuredNumberInput(
      "Base margin ratio",
      draft.complex.baseMarginRatio,
      { min: "0", step: "0.01" },
      (value) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            next.complex.baseMarginRatio = value;
          },
          "Complex base margin updated.",
          { rerender: false },
        ),
    ),
  );
  editor.appendChild(compact);
  editor.appendChild(
    renderManualComplexOverlayEditor(
      tab,
      "Buffer overlay",
      draft.complex.bufferOverlay,
      (overlay, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            next.complex.bufferOverlay = overlay;
          },
          status,
          options,
        ),
    ),
  );
  editor.appendChild(
    renderManualComplexOverlayEditor(
      tab,
      "Repetition overlay",
      draft.complex.repetitionOverlay,
      (overlay, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            next.complex.repetitionOverlay = overlay;
          },
          status,
          options,
        ),
    ),
  );
  body.appendChild(editor);
  return section;
}

function renderManualComplexOverlayEditor(tab, title, overlay, onChange) {
  let current = normalizeManualComplexOverlay(overlay);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeManualComplexOverlay({ ...current, ...patch });
    onChange(current, status, options);
  };
  const emitPlacement = (patch, status) => {
    emit(
      { placement: { ...current.placement, ...patch } },
      status,
      { rerender: false },
    );
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: title }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualEnumSelect(
      "Anchor",
      [
        "top-left",
        "top-center",
        "top-right",
        "center-left",
        "center",
        "center-right",
        "bottom-left",
        "bottom-center",
        "bottom-right",
      ],
      current.placement.anchor,
      (value) => emitPlacement({ anchor: value }, `${title} anchor updated.`),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Offset X px",
      current.placement.offsetXPx,
      { step: "1" },
      (value) => emitPlacement({ offsetXPx: value }, `${title} X offset updated.`),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Offset Y px",
      current.placement.offsetYPx,
      { step: "1" },
      (value) => emitPlacement({ offsetYPx: value }, `${title} Y offset updated.`),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Scale",
      current.scale,
      { min: "0.01", step: "0.01" },
      (value) => emit({ scale: value }, `${title} scale updated.`),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Aspect ratio",
      current.aspectRatio ?? "",
      { min: "0.01", step: "0.01", placeholder: "auto" },
      (value) =>
        emit({ aspectRatio: nullableTextValue(value) }, `${title} aspect ratio updated.`),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderManualComplexFrameEditor(tab, title, frame, onChange) {
  const group = makeElement("div", { className: "manual-output-subbox" });
  group.appendChild(makeElement("h4", { text: "Frame" }));
  group.appendChild(
    renderStructuredCheckbox("Enable frame", Boolean(frame), (checked) => {
      onChange(
        checked ? defaultManualComplexFrame() : null,
        `${title} frame ${checked ? "enabled" : "disabled"}.`,
      );
    }),
  );
  if (!frame) {
    return group;
  }
  let current = normalizeManualComplexFrame(frame);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeManualComplexFrame({ ...current, ...patch });
    onChange(current, status, options);
  };
  const emitBorder = (patch, status, options = { rerender: false }) => {
    emit({ border: { ...current.border, ...patch } }, status, options);
  };
  const emitCorners = (patch, status, options = { rerender: false }) => {
    emit({ corners: { ...current.corners, ...patch } }, status, options);
  };
  const controls = makeElement("div", {
    className: "manual-complex-frame-grid",
  });
  controls.appendChild(
    renderStructuredNumberInput(
      "Border px",
      current.border.thicknessPx,
      { min: "0", step: "1" },
      (value) => emitBorder({ thicknessPx: value }, `${title} border thickness updated.`),
    ),
  );
  controls.appendChild(
    renderManualRgbaColorEditor(tab, "Border", current.border.color, (color, status, options) =>
      emitBorder({ color }, status, options),
    ),
  );
  controls.appendChild(
    renderManualEnumSelect(
      "Border style",
      ["solid", "dotted", "dashed", "long-dashed", "dash-dot", "dash-dot-dot"],
      current.border.style,
      (value) => emitBorder({ style: value }, `${title} border style updated.`),
    ),
  );
  controls.appendChild(
    renderManualEnumSelect(
      "Corners",
      ["square", "rounded", "cut"],
      current.corners.shape,
      (value) => emitCorners({ shape: value }, `${title} corners updated.`),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Corner px",
      current.corners.sizePx,
      { min: "0", step: "1" },
      (value) => emitCorners({ sizePx: value }, `${title} corner size updated.`),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderManualScenePresetReference(
  tab,
  label,
  value,
  optional,
  onChange,
  onClear = null,
) {
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: label }));
  group.appendChild(
    renderEditableAssetReference(tab, {
      assetType: "scene-preset",
      value,
      required: !optional,
      placeholder: optional ? "Use default scene preset" : "Select scene preset",
      onChange,
      onClear: optional ? onClear : null,
    }),
  );
  return group;
}

function renderManualInlineSection(title, content) {
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: title }));
  const children = Array.isArray(content) ? content : [content];
  for (const child of children) {
    if (child) {
      group.appendChild(child);
    }
  }
  return group;
}

function renderManualBufferViewEditor(tab, draft, options = {}) {
  const bufferPath = options.path || "buffer";
  const statusPrefix = options.statusPrefix || "Buffer";
  const buffer = manualBufferAt(draft, bufferPath);
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "View" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  const kindField = makeElement("label", { className: "structured-field" });
  kindField.appendChild(makeElement("span", { text: "Kind" }));
  const kindSelect = makeElement("select", { className: "structured-select" });
  for (const value of ["loose", "counted"]) {
    kindSelect.appendChild(new Option(titleCase(value), value));
  }
  kindSelect.value = buffer.view.kind;
  kindSelect.addEventListener("change", () => {
    updateManualStyleDraft(
      tab,
      (next) => {
        updateManualBufferAt(next, bufferPath, (bufferDraft) => {
          bufferDraft.view.kind = kindSelect.value;
        });
      },
      `${statusPrefix} view kind updated.`,
      { rerender: false },
    );
  });
  kindField.appendChild(kindSelect);
  controls.appendChild(kindField);
  group.appendChild(controls);
  return group;
}

function renderManualBufferTileScaleEditor(tab, draft, options = {}) {
  const bufferPath = options.path || "buffer";
  const statusPrefix = options.statusPrefix || "Buffer";
  const buffer = manualBufferAt(draft, bufferPath);
  const field = makeElement("label", { className: "structured-field" });
  field.appendChild(makeElement("span", { text: "Mode" }));
  const select = makeElement("select", { className: "structured-select" });
  for (const value of ["fit-each", "same-scale-step"]) {
    select.appendChild(new Option(titleCase(value.replaceAll("-", " ")), value));
  }
  select.value = buffer.tileScaleMode;
  select.addEventListener("change", () => {
    updateManualStyleDraft(
      tab,
      (next) => {
        updateManualBufferAt(next, bufferPath, (bufferDraft) => {
          bufferDraft.tileScaleMode = select.value;
        });
      },
      `${statusPrefix} tile scale mode updated.`,
      { rerender: false },
    );
  });
  field.appendChild(select);
  return renderManualInlineSection("Tile scale", field);
}

function renderManualCollageContentFitEditor(tab, sectionKey, draftSection, applyValue = null) {
  const field = makeElement("label", { className: "structured-field" });
  field.appendChild(makeElement("span", { text: "Mode" }));
  const select = makeElement("select", { className: "structured-select" });
  for (const value of ["none", "shrink-to-fit", "fit-to-canvas"]) {
    select.appendChild(new Option(titleCase(value.replaceAll("-", " ")), value));
  }
  select.value = draftSection.collageContentFit;
  select.addEventListener("change", () => {
    updateManualStyleDraft(
      tab,
      (next) => {
        if (applyValue) {
          applyValue(next, select.value);
        } else {
          next[sectionKey].collageContentFit = select.value;
        }
      },
      "Collage content fit updated.",
      { rerender: false },
    );
  });
  field.appendChild(select);
  return renderManualInlineSection("Collage content fit", field);
}

function renderManualRepetitionPresentationEditor(tab, draft, options = {}) {
  const repetitionPath = options.path || "repetition";
  const statusPrefix = options.statusPrefix || "Repetition";
  const repetition = manualRepetitionAt(draft, repetitionPath);
  const field = makeElement("label", { className: "structured-field" });
  field.appendChild(makeElement("span", { text: "Mode" }));
  const select = makeElement("select", { className: "structured-select" });
  for (const value of ["multiplication", "counted-addition", "loose-addition"]) {
    select.appendChild(new Option(titleCase(value.replaceAll("-", " ")), value));
  }
  select.value = repetition.presentation;
  select.addEventListener("change", () => {
    updateManualStyleDraft(
      tab,
      (next) => {
        updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
          repetitionDraft.presentation = select.value;
        });
      },
      `${statusPrefix} presentation updated.`,
      { rerender: false },
    );
  });
  field.appendChild(select);
  return renderManualInlineSection("Presentation", field);
}

function renderManualRepetitionHideOriginalEditor(tab, draft, options = {}) {
  const repetitionPath = options.path || "repetition";
  const repetition = manualRepetitionAt(draft, repetitionPath);
  return renderManualInlineSection(
    "Addition modes",
    renderStructuredCheckbox(
      "Hide original",
      repetition.hideOriginal,
      (checked) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
              repetitionDraft.hideOriginal = checked;
            });
          },
          `Hide original ${checked ? "enabled" : "disabled"}.`,
          { rerender: false },
        ),
    ),
  );
}

function renderManualOptionalRenderOutputEditor(tab, title, value, onChange, stateKey = title) {
  const wrapper = makeElement("div", {
    className: "manual-style-optional-section manual-style-optional-output-section",
  });
  wrapper.appendChild(
    renderStructuredCheckbox(title, Boolean(value), (checked) => {
      onChange(
        checked
          ? rememberedManualRenderOutputDraft(tab, stateKey, "pixel") ||
              rememberedManualRenderOutputDraft(tab, stateKey, "physical") ||
              defaultManualRenderOutput(value)
          : null,
        `${title} ${checked ? "enabled" : "disabled"}.`,
      );
    }),
  );
  if (value) {
    wrapper.appendChild(
      renderManualRenderOutputEditor(tab, title, value, onChange, stateKey, {
        showHeading: false,
      }),
    );
  }
  return wrapper;
}

function renderManualRenderOutputEditor(
  tab,
  title,
  output,
  onChange,
  stateKey = title,
  options = {},
) {
  let current = normalizeManualRenderOutput(output);
  rememberManualRenderOutputDraft(tab, stateKey, current);
  const currentOutput = () => current;
  const applyOutput = (nextOutput, status, options = {}) => {
    current = normalizeManualRenderOutput(nextOutput);
    rememberManualRenderOutputDraft(tab, stateKey, current);
    onChange(current, status, options);
  };
  const applyOutputPatch = (patch, status, options = { rerender: false }) => {
    applyOutput({ ...current, ...patch }, status, options);
  };
  const applySizePatch = (patch, status, options = { rerender: false }) => {
    applyOutput(
      { ...current, size: { ...current.size, ...patch } },
      status,
      options,
    );
  };
  const group = makeElement("div", {
    className: "manual-style-inline-section manual-style-output-section",
  });
  if (options.showHeading !== false) {
    group.appendChild(makeElement("h4", { text: title }));
  }
  const controls = makeElement("div", { className: "manual-style-output-editor" });
  const lengthUnit = manualRenderOutputLengthUnit(current);
  controls.appendChild(
    renderManualOutputUnitsBox(
      tab,
      title,
      current,
      lengthUnit,
      stateKey,
      applyOutput,
      currentOutput,
      applyOutputPatch,
    ),
  );
  controls.appendChild(
    renderManualOutputBoxBox(
      title,
      current,
      lengthUnit,
      currentOutput,
      applyOutput,
      applySizePatch,
    ),
  );
  controls.appendChild(
    renderManualOutputPaddingBox(title, current, lengthUnit, (padding, status, options) =>
      applyOutputPatch({ padding }, status, options),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderManualOutputUnitsBox(
  tab,
  title,
  output,
  lengthUnit,
  stateKey,
  applyOutput,
  currentOutput,
  applyOutputPatch,
) {
  const typeSelect = renderManualOutputSelectControl(
    "Type",
    [
      ["pixel", "Pixel"],
      ["physical", "Physical"],
    ],
    output.type,
    (value) =>
      applyOutput(
        rememberedManualRenderOutputDraft(tab, stateKey, value) ||
          defaultManualRenderOutput(null, value),
        `${title} type updated.`,
      ),
  );
  const fields = [{ label: "Type", control: typeSelect }];
  if (output.type === "physical") {
    fields.push({
      label: "Length unit",
      control: renderManualOutputSelectControl(
        "Length unit",
        [
          ["millimeters", "mm"],
          ["meters", "m"],
        ],
        lengthUnit,
        (value) =>
          applyOutput(
            manualRenderOutputWithLengthUnit(currentOutput(), value),
            `${title} length unit updated.`,
          ),
      ),
    });
    fields.push({
      label: "DPI",
      control: renderManualOutputNumberControl(
        "DPI",
        output.resolutionDpi,
        { min: "1", step: "1" },
        (value) =>
          applyOutputPatch({ resolutionDpi: value }, `${title} resolution updated.`),
      ),
    });
  }
  return renderManualOutputSubBox("Units", fields);
}

function renderManualOutputBoxBox(
  title,
  output,
  lengthUnit,
  currentOutput,
  applyOutput,
  applySizePatch,
) {
  if (output.type === "physical") {
    return renderManualOutputSubBox("Box", [
      {
        label: "Width",
        control: renderManualOutputNumberControl(
          "Width",
          output.size.width.value,
          { min: "0", step: "0.1" },
          (value) =>
            applySizePatch(
              {
                width: sceneDistance(
                  value,
                  manualRenderOutputLengthUnit(currentOutput()),
                ),
              },
              `${title} width updated.`,
            ),
        ),
      },
      {
        label: "Height",
        control: renderManualOutputNumberControl(
          "Height",
          output.size.height.value,
          { min: "0", step: "0.1" },
          (value) =>
            applySizePatch(
              {
                height: sceneDistance(
                  value,
                  manualRenderOutputLengthUnit(currentOutput()),
                ),
              },
              `${title} height updated.`,
            ),
        ),
      },
    ]);
  }
  return renderManualOutputSubBox("Box", [
    {
      label: "Width",
      control: renderManualOutputNumberControl(
        "Width",
        output.size.widthPx,
        { min: "1", step: "1" },
        (value) =>
          applySizePatch({ widthPx: value }, `${title} width updated.`),
      ),
    },
    {
      label: "Height",
      control: renderManualOutputNumberControl(
        "Height",
        output.size.heightPx,
        { min: "1", step: "1" },
        (value) =>
          applySizePatch({ heightPx: value }, `${title} height updated.`),
      ),
    },
  ]);
}

function renderManualOutputPaddingBox(title, output, lengthUnit, onChange) {
  if (output.type === "physical") {
    let current = normalizeManualPhysicalPadding(output.padding);
    const emit = (patch) => {
      current = normalizeManualPhysicalPadding({ ...current, ...patch });
      onChange(current, `${title} padding updated.`, { rerender: false });
    };
    return renderManualOutputSubBox("Padding", [
      ...[
        ["Top", "top"],
        ["Right", "right"],
        ["Bottom", "bottom"],
        ["Left", "left"],
      ].map(([label, key]) => ({
        label,
        control: renderManualOutputNumberControl(
          label,
          current[key].value,
          { min: "0", step: "0.1" },
          (value) =>
            emit({ [key]: sceneDistance(value, manualRenderOutputLengthUnit(output)) }),
        ),
      })),
    ]);
  }
  let current = normalizeManualPixelPadding(output.padding);
  const emit = (patch) => {
    current = normalizeManualPixelPadding({ ...current, ...patch });
    onChange(current, `${title} padding updated.`, { rerender: false });
  };
  return renderManualOutputSubBox("Padding", [
    ...[
      ["Top", "topPx"],
      ["Right", "rightPx"],
      ["Bottom", "bottomPx"],
      ["Left", "leftPx"],
    ].map(([label, key]) => ({
        label,
        control: renderManualOutputNumberControl(
          label,
          current[key],
          { min: "0", step: "1" },
          (value) => emit({ [key]: value }),
      ),
    })),
  ]);
}

function renderManualOutputSubBox(title, fields) {
  const box = makeElement("div", { className: "manual-output-subbox" });
  box.appendChild(makeElement("h4", { text: title }));
  const fieldGrid = makeElement("div", {
    className: "manual-output-field-grid",
  });
  fieldGrid.style.setProperty("--manual-output-field-count", String(fields.length));
  const labels = makeElement("div", { className: "manual-output-label-row" });
  const controls = makeElement("div", { className: "manual-output-control-row" });
  labels.style.setProperty("--manual-output-field-count", String(fields.length));
  controls.style.setProperty("--manual-output-field-count", String(fields.length));
  for (const field of fields) {
    labels.appendChild(makeElement("span", { text: field.label }));
    controls.appendChild(field.control);
  }
  fieldGrid.appendChild(labels);
  fieldGrid.appendChild(controls);
  box.appendChild(fieldGrid);
  return box;
}

function renderManualOutputNumberControl(label, value, attributes, onInput) {
  const input = makeElement("input", { className: "structured-input manual-output-control" });
  input.type = "number";
  input.value = value ?? "";
  input.setAttribute("aria-label", label);
  for (const [name, attributeValue] of Object.entries(attributes || {})) {
    input.setAttribute(name, attributeValue);
  }
  input.addEventListener("input", () => onInput(input.value));
  return input;
}

function renderManualOutputSelectControl(label, options, value, onChange) {
  const select = makeElement("select", {
    className: "structured-select manual-output-control",
  });
  select.setAttribute("aria-label", label);
  for (const [optionValue, optionLabel] of options) {
    select.appendChild(new Option(optionLabel, optionValue));
  }
  select.value = value;
  select.addEventListener("change", () => onChange(select.value));
  return select;
}

function manualRenderOutputLengthUnit(output) {
  if (output.type !== "physical") {
    return "millimeters";
  }
  const candidates = [
    output.size?.width,
    output.size?.height,
    output.padding?.top,
    output.padding?.right,
    output.padding?.bottom,
    output.padding?.left,
  ].filter(Boolean);
  return normalizeSceneDistanceUnit(candidates[0]?.unit || "millimeters");
}

function manualRenderOutputWithLengthUnit(output, unit) {
  const normalizedUnit = normalizeSceneDistanceUnit(unit);
  const normalized = normalizeManualRenderOutput(output);
  if (normalized.type !== "physical") {
    return normalized;
  }
  return {
    ...normalized,
    size: {
      width: sceneDistance(normalized.size.width.value, normalizedUnit),
      height: sceneDistance(normalized.size.height.value, normalizedUnit),
    },
    padding: manualPhysicalPaddingWithUnit(normalized.padding, normalizedUnit),
  };
}

function manualPhysicalPaddingWithUnit(padding, unit) {
  const normalizedUnit = normalizeSceneDistanceUnit(unit);
  const normalized = normalizeManualPhysicalPadding(padding);
  return {
    top: sceneDistance(normalized.top.value, normalizedUnit),
    right: sceneDistance(normalized.right.value, normalizedUnit),
    bottom: sceneDistance(normalized.bottom.value, normalizedUnit),
    left: sceneDistance(normalized.left.value, normalizedUnit),
  };
}

function rememberManualRenderOutputDraft(tab, stateKey, output) {
  if (!tab || !stateKey || !output) {
    return;
  }
  const normalized = normalizeManualRenderOutput(output);
  tab.companionState ||= {};
  tab.companionState.manualRenderOutputModes ||= {};
  tab.companionState.manualRenderOutputModes[stateKey] ||= {};
  tab.companionState.manualRenderOutputModes[stateKey][normalized.type] = normalized;
}

function rememberedManualRenderOutputDraft(tab, stateKey, type) {
  return tab?.companionState?.manualRenderOutputModes?.[stateKey]?.[type] || null;
}

function renderManualOptionalRgbaColorEditor(tab, title, value, onChange) {
  const wrapper = makeElement("div", { className: "manual-style-optional-section" });
  wrapper.appendChild(
    renderStructuredCheckbox(title, Boolean(value), (checked) => {
      onChange(
        checked ? normalizeRgbaHexColor(value) || "#FFFFFFFF" : null,
        `${title} ${checked ? "enabled" : "disabled"}.`,
      );
    }),
  );
  if (value) {
    wrapper.appendChild(renderManualRgbaColorEditor(tab, title, value, onChange));
  }
  return wrapper;
}

function renderManualRgbaColorEditor(_tab, title, value, onChange) {
  const normalized = normalizeRgbaHexColor(value) || "#FFFFFFFF";
  const split = splitRgbaHexColor(normalized);
  let currentRgb = split.rgb;
  let currentOpacity = split.opacity;
  const group = makeElement("div", { className: "manual-style-color-editor" });
  const colorField = makeElement("label", { className: "structured-field" });
  colorField.appendChild(makeElement("span", { text: `${title} color` }));
  const colorInput = makeElement("input", { className: "light-color-picker" });
  colorInput.type = "color";
  colorInput.value = split.rgb;
  colorInput.addEventListener("input", () => {
    currentRgb = normalizeRgbHexColor(colorInput.value) || currentRgb;
    onChange(
      rgbaHexFromRgbAndOpacity(currentRgb, currentOpacity),
      `${title} color updated.`,
      { rerender: false },
    );
  });
  colorField.appendChild(colorInput);
  group.appendChild(colorField);
  group.appendChild(
    renderSceneOpacityEditor(_tab, split.opacity, (opacity) => {
      currentOpacity = opacity;
      onChange(
        rgbaHexFromRgbAndOpacity(currentRgb, currentOpacity),
        `${title} opacity updated.`,
        { rerender: false },
      );
    }),
  );
  return group;
}

function renderManualRgbColorEditor(title, value, onChange) {
  const colorField = makeElement("label", { className: "structured-field" });
  colorField.appendChild(makeElement("span", { text: title }));
  const colorInput = makeElement("input", { className: "light-color-picker" });
  colorInput.type = "color";
  colorInput.value = normalizeRgbHexColor(value) || "#F2F2F2";
  colorInput.addEventListener("input", () => {
    onChange(
      normalizeRgbHexColor(colorInput.value) || "#F2F2F2",
      `${title} updated.`,
      { rerender: false },
    );
  });
  colorField.appendChild(colorInput);
  return colorField;
}

function renderManualEnvironmentOverrideEditor(tab, environment, onChange) {
  const normalized = normalizeManualEnvironmentOverride(environment);
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Environment overrides" }));
  group.appendChild(
    renderStructuredCheckbox(
      "Floor color override",
      Boolean(normalized.floorColor),
      (checked) => {
        onChange(
          { floorColor: checked ? normalized.floorColor || "#F2F2F2" : null },
          `Floor color override ${checked ? "enabled" : "disabled"}.`,
        );
      },
    ),
  );
  if (normalized.floorColor) {
    group.appendChild(
      renderManualRgbColorEditor("Floor color", normalized.floorColor, (color, status, options) =>
        onChange({ floorColor: color }, status, options),
      ),
    );
  }
  return group;
}

function renderManualFramingEditor(tab, title, framing, optional, onChange) {
  let current = normalizeManualFraming(framing);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeManualFraming({ ...current, ...patch });
    onChange(current, status, options);
  };
  const wrapper = makeElement("div", { className: "manual-style-inline-section" });
  wrapper.appendChild(makeElement("h4", { text: title }));
  if (optional) {
    wrapper.appendChild(
      renderStructuredCheckbox(title, Boolean(framing), (checked) => {
        onChange(
          checked ? defaultManualFraming() : null,
          `${title} ${checked ? "enabled" : "disabled"}.`,
        );
      }),
    );
    if (!framing) {
      return wrapper;
    }
  }
  const fields = makeElement("div", { className: "manual-style-grid" });
  const targetField = makeElement("label", { className: "structured-field" });
  targetField.appendChild(makeElement("span", { text: "Target" }));
  const targetSelect = makeElement("select", { className: "structured-select" });
  for (const value of ["visible-objects", "whole-scene", "objects"]) {
    targetSelect.appendChild(new Option(titleCase(value.replaceAll("-", " ")), value));
  }
  targetSelect.value = current.target.type;
  targetSelect.addEventListener("change", () => {
    emit(
      {
        target: defaultManualFramingTarget(targetSelect.value, current.target),
      },
      `${title} target updated.`,
      {},
    );
  });
  targetField.appendChild(targetSelect);
  fields.appendChild(targetField);
  fields.appendChild(
    renderStructuredNumberInput(
      "Margin ratio",
      current.marginRatio,
      { min: "0", step: "0.01" },
      (value) => emit({ marginRatio: value }, `${title} margin updated.`),
    ),
  );
  if (current.target.type === "objects") {
    fields.appendChild(
      renderStructuredTextInput("Object IDs", current.target.objectIds.join(", "), (value) =>
        emit(
          {
            target: {
              type: "objects",
              objectIds: value
                .split(",")
                .map((item) => item.trim())
                .filter(Boolean),
            },
          },
          `${title} object IDs updated.`,
        ),
      ),
    );
  }
  wrapper.appendChild(fields);
  return wrapper;
}

function renderManualCountLabelEditor(tab, title, value, onChange) {
  let current = normalizeManualCountLabel(value);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeManualCountLabel({ ...current, ...patch });
    onChange(current, status, options);
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: title }));
  const controls = makeElement("div", { className: "manual-style-count-label-editor" });
  const modeField = makeElement("label", { className: "structured-field" });
  modeField.appendChild(makeElement("span", { text: "Mode" }));
  const modeSelect = makeElement("select", { className: "structured-select" });
  for (const value of ["always", "only-multiple"]) {
    modeSelect.appendChild(new Option(titleCase(value.replaceAll("-", " ")), value));
  }
  modeSelect.value = current.mode;
  modeSelect.addEventListener("change", () => {
    emit({ mode: modeSelect.value }, `${title} mode updated.`);
  });
  modeField.appendChild(modeSelect);
  controls.appendChild(modeField);
  controls.appendChild(
    renderManualTextStyleEditor(tab, current.style, (style, status, options) =>
      emit({ style }, status, options),
    ),
  );
  controls.appendChild(
    renderManualTextPlacementEditor(current.placement, (placement, status, options) =>
      emit({ placement }, status, options),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderManualAdditionSymbolEditor(tab, value, options = {}) {
  const repetitionPath = options.path || "repetition";
  const normalized = normalizeManualAdditionSymbol(value);
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Addition symbol" }));
  const controls = makeElement("div", { className: "manual-style-count-label-editor" });
  controls.appendChild(
    renderStructuredTextInput("Text", normalized.text, (text) => {
      updateManualStyleDraft(
        tab,
        (next) => {
          updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
            repetitionDraft.additionSymbol.text = text;
          });
        },
        "Addition symbol updated.",
        { rerender: false },
      );
    }),
  );
  controls.appendChild(
    renderManualTextStyleEditor(tab, normalized.style, (style, status, options) =>
      updateManualStyleDraft(
        tab,
        (next) => {
          updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
            repetitionDraft.additionSymbol.style = style;
          });
        },
        status,
        options,
      ),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderManualTextStyleEditor(tab, style, onChange, editorOptions = {}) {
  let current = normalizeManualTextStyle(style);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeManualTextStyle({ ...current, ...patch });
    onChange(current, status, options);
  };
  const emitFont = (patch, status, options = { rerender: false }) => {
    emit({ font: { ...current.font, ...patch } }, status, options);
  };
  const group = makeElement("div", { className: "manual-style-inline-section manual-text-style-editor" });
  group.appendChild(makeElement("h4", { text: "Text style" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualRgbaColorEditor(tab, "Text", current.color, (color, status, options) =>
      emit({ color }, status, options),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      editorOptions.fontSizeLabel || "Font size px",
      current.fontSizePx,
      {
        min: editorOptions.fontSizeMin || "1",
        step: editorOptions.fontSizeStep || "1",
      },
      (value) => emit({ fontSizePx: value }, "Font size updated."),
    ),
  );
  const typeField = makeElement("label", { className: "structured-field" });
  typeField.appendChild(makeElement("span", { text: "Font type" }));
  const typeSelect = makeElement("select", { className: "structured-select" });
  for (const value of ["default", "system", "file"]) {
    typeSelect.appendChild(new Option(titleCase(value), value));
  }
  typeSelect.value = current.font.type;
  typeSelect.addEventListener("change", () => {
    emit(
      { font: defaultManualFont(typeSelect.value, current.font) },
      "Font type updated.",
    );
  });
  typeField.appendChild(typeSelect);
  controls.appendChild(typeField);
  if (current.font.type === "system") {
    controls.appendChild(
      renderStructuredTextInput("Family", current.font.family, (value) =>
        emitFont({ family: value }, "Font family updated."),
      ),
    );
    controls.appendChild(
      renderStructuredTextInput("Fallbacks", current.font.fallbacks.join(", "), (value) =>
        emitFont(
          {
            fallbacks: value
              .split(",")
              .map((item) => item.trim())
              .filter(Boolean),
          },
          "Font fallbacks updated.",
        ),
      ),
    );
    controls.appendChild(renderManualEnumSelect("Weight", ["normal", "bold"], current.font.weight, (value) =>
      emitFont({ weight: value }, "Font weight updated."),
    ));
    controls.appendChild(renderManualEnumSelect("Slant", ["roman", "italic", "oblique"], current.font.slant, (value) =>
      emitFont({ slant: value }, "Font slant updated."),
    ));
  } else if (current.font.type === "file") {
    controls.appendChild(
      renderStructuredTextInput("Path", current.font.path, (value) =>
        emitFont({ path: value }, "Font path updated."),
      ),
    );
  }
  group.appendChild(controls);
  return group;
}

function renderManualEnumSelect(label, values, currentValue, onChange) {
  const field = makeElement("label", { className: "structured-field" });
  field.appendChild(makeElement("span", { text: label }));
  const select = makeElement("select", { className: "structured-select" });
  for (const value of values) {
    select.appendChild(new Option(titleCase(value.replaceAll("-", " ")), value));
  }
  select.value = currentValue;
  select.addEventListener("change", () => onChange(select.value));
  field.appendChild(select);
  return field;
}

function renderManualTextPlacementEditor(placement, onChange, editorOptions = {}) {
  let current = normalizeManualTextPlacement(placement);
  const emit = (patch, status) => {
    current = normalizeManualTextPlacement({ ...current, ...patch });
    onChange(current, status, { rerender: false });
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Placement" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(renderManualEnumSelect(
    "Anchor",
    [
      "top-left",
      "top-center",
      "top-right",
      "center-left",
      "center",
      "center-right",
      "bottom-left",
      "bottom-center",
      "bottom-right",
    ],
    current.anchor,
    (value) => emit({ anchor: value }, "Text anchor updated."),
  ));
  controls.appendChild(
    renderStructuredNumberInput(
      editorOptions.offsetXLabel || "Offset X px",
      current.offsetXPx,
      { step: editorOptions.offsetStep || "1" },
      (value) => emit({ offsetXPx: value }, "Text X offset updated."),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      editorOptions.offsetYLabel || "Offset Y px",
      current.offsetYPx,
      { step: editorOptions.offsetStep || "1" },
      (value) => emit({ offsetYPx: value }, "Text Y offset updated."),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderManualPixelPaddingEditor(title, padding, onChange) {
  const normalized = normalizeManualPixelPadding(padding);
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: title }));
  group.appendChild(renderManualPixelPaddingControls(title, normalized, onChange));
  return group;
}

function renderManualPixelPaddingControls(title, padding, onChange) {
  let current = normalizeManualPixelPadding(padding);
  const emit = (patch) => {
    current = normalizeManualPixelPadding({ ...current, ...patch });
    onChange(current, `${title} updated.`, { rerender: false });
  };
  const controls = makeElement("div", { className: "manual-style-padding-row" });
  for (const [label, key] of [
    ["Top", "topPx"],
    ["Right", "rightPx"],
    ["Bottom", "bottomPx"],
    ["Left", "leftPx"],
  ]) {
    controls.appendChild(
      renderStructuredNumberInput(
        `${label} px`,
        current[key],
        { min: "0", step: "1" },
        (value) => emit({ [key]: value }),
      ),
    );
  }
  return controls;
}

function renderManualRenderStyleSetEditor(tab, draft) {
  const { section, body, expanded } = makeCollapsibleCompanionSection(
    tab,
    "manual-style:render-styles",
    "Render styles",
  );
  if (!expanded) {
    return section;
  }
  const list = makeElement("div", { className: "manual-render-style-list" });
  for (const [key, label, optional] of [
    ["default", "Default", false],
    ["new", "New", true],
    ["old", "Old", true],
    ["enactmentBase", "Enactment base", true],
    ["enactmentMoving", "Enactment moving", true],
  ]) {
    list.appendChild(
      renderManualRenderStyleEditor(
        tab,
        key,
        label,
        draft.renderStyle[key],
        optional,
      ),
    );
  }
  body.appendChild(list);
  return section;
}

function renderManualRenderStyleEditor(tab, key, label, style, optional) {
  const wrapper = makeElement("div", { className: "manual-render-style-editor" });
  const heading = makeElement("div", { className: "manual-render-style-heading" });
  heading.appendChild(makeElement("h4", { text: label }));
  if (optional) {
    heading.appendChild(
      renderStructuredCheckbox("Enabled", Boolean(style), (checked) => {
        updateManualStyleDraft(
          tab,
          (next) => {
            next.renderStyle[key] = checked ? defaultManualRenderStyle() : null;
          },
          `${label} render style ${checked ? "enabled" : "disabled"}.`,
        );
      }),
    );
  }
  wrapper.appendChild(heading);
  if (optional && !style) {
    return wrapper;
  }
  const normalized = normalizeManualRenderStyle(style);
  const controls = makeElement("div", {
    className: "manual-render-style-controls",
  });
  controls.appendChild(
    renderManualEmphasisEditor(tab, normalized.emphasis, (emphasis, status, options) =>
      updateManualStyleDraft(
        tab,
        (next) => {
          next.renderStyle[key] = {
            ...normalizeManualRenderStyle(next.renderStyle[key]),
            emphasis,
          };
        },
        status,
        options,
      ),
    ),
  );
  controls.appendChild(
    renderManualEdgeStyleEditor(tab, normalized.edgeStyle, (edgeStyle, status, options) =>
      updateManualStyleDraft(
        tab,
        (next) => {
          next.renderStyle[key] = {
            ...normalizeManualRenderStyle(next.renderStyle[key]),
            edgeStyle,
          };
        },
        status,
        options,
      ),
    ),
  );
  wrapper.appendChild(controls);
  return wrapper;
}

function renderManualEmphasisEditor(tab, emphasis, onChange) {
  let current = normalizeManualEmphasis(emphasis);
  const apply = (next, status, options = {}) => {
    current = normalizeManualEmphasis(next);
    onChange(current, status, options);
  };
  const emit = (patch, status, options = { rerender: false }) => {
    apply({ ...current, ...patch }, status, options);
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Emphasis" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualEnumSelect(
      "Type",
      ["normal", "faded", "transparent", "invisible"],
      current.type,
      (value) => apply(defaultManualEmphasis(value, current), "Emphasis updated."),
    ),
  );
  if (current.type === "faded") {
    controls.appendChild(
      renderManualRgbColorEditor("Target color", current.targetColor, (color, status, options) =>
        emit({ targetColor: color }, status, options),
      ),
    );
    controls.appendChild(
      renderStructuredNumberInput(
        "Coefficient",
        current.coefficient,
        { min: "0", max: "1", step: "0.05" },
        (value) => emit({ coefficient: value }, "Fade coefficient updated."),
      ),
    );
  } else if (current.type === "transparent") {
    controls.appendChild(
      renderSceneOpacityEditor(tab, current.opacity, (opacity) =>
        emit({ opacity }, "Transparency updated."),
      ),
    );
  }
  group.appendChild(controls);
  return group;
}

function renderManualEdgeStyleEditor(tab, edgeStyle, onChange) {
  const wrapper = makeElement("div", { className: "manual-style-inline-section" });
  wrapper.appendChild(makeElement("h4", { text: "Edge style" }));
  wrapper.appendChild(
    renderStructuredCheckbox("Override edges", Boolean(edgeStyle), (checked) => {
      onChange(
        checked ? defaultManualEdgeStyle() : null,
        `Edge override ${checked ? "enabled" : "disabled"}.`,
      );
    }),
  );
  if (!edgeStyle) {
    return wrapper;
  }
  let current = normalizedSceneEdgeStyleDraft(edgeStyle);
  const apply = (next, status, options = {}) => {
    current = normalizedSceneEdgeStyleDraft(next);
    onChange(current, status, options);
  };
  const emit = (patch, status, options = { rerender: false }) => {
    apply({ ...current, ...patch }, status, options);
  };
  const controls = makeElement("div", { className: "scene-edge-editor manual-edge-style-editor" });
  const typeCell = makeElement("div", { className: "preset-type-cell" });
  typeCell.appendChild(
    renderManualEnumSelect(
      "Type",
      sceneEdgeShadingTypes(),
      current.shadingType,
      (value) =>
        apply({ ...current, shadingType: value }, "Edge shading updated."),
    ),
  );
  controls.appendChild(typeCell);
  const detailFields = makeElement("div", { className: "scene-edge-detail-fields" });
  if (current.shadingType === "fixed") {
    detailFields.appendChild(
      renderManualRgbColorEditor("Color", current.fixedColor, (color, status, options) =>
        emit({ fixedColor: color }, status, options),
      ),
    );
    detailFields.appendChild(
      renderSceneOpacityEditor(tab, current.fixedOpacity, (opacity) =>
        emit({ fixedOpacity: opacity }, "Edge opacity updated."),
      ),
    );
  } else if (current.shadingType === "relative") {
    detailFields.appendChild(
      renderStructuredNumberInput(
        "Lightness delta",
        current.lightnessDelta,
        { min: "-1", max: "1", step: "0.05" },
        (value) => emit({ lightnessDelta: value }, "Edge lightness updated."),
      ),
    );
  }
  detailFields.appendChild(renderSceneEdgeCommonFieldsForManual(current, apply));
  controls.appendChild(detailFields);
  wrapper.appendChild(controls);
  return wrapper;
}

function renderSceneEdgeCommonFieldsForManual(edgeStyle, onChange) {
  let current = normalizedSceneEdgeStyleDraft(edgeStyle);
  const emit = (patch, status) => {
    current = normalizedSceneEdgeStyleDraft({ ...current, ...patch });
    onChange(current, status, { rerender: false });
  };
  const fields = makeElement("div", { className: "scene-edge-common-fields" });
  fields.appendChild(
    renderStructuredNumberInput("Crease angle", current.creaseAngleDegrees, { min: "0", max: "180", step: "1" }, (value) =>
      emit({ creaseAngleDegrees: value }, "Edge crease angle updated."),
    ),
  );
  fields.appendChild(
    renderStructuredCheckbox("Boundary edges", current.includeBoundaryEdges, (checked) =>
      emit({ includeBoundaryEdges: checked }, "Boundary edge setting updated."),
    ),
  );
  fields.appendChild(
    renderStructuredNumberInput("Surface offset", current.surfaceOffsetMm, { min: "0", step: "0.01" }, (value) =>
      emit({ surfaceOffsetMm: value }, "Edge surface offset updated."),
    ),
  );
  fields.appendChild(
    renderStructuredNumberInput("Width", current.widthMm ?? "", { min: "0", step: "0.01", placeholder: "none" }, (value) =>
      emit({ widthMm: nullableTextValue(value) }, "Edge width updated."),
    ),
  );
  return fields;
}

function renderStructuredTextInput(label, value, onInput) {
  const field = makeElement("label", { className: "structured-field" });
  field.appendChild(makeElement("span", { text: label }));
  const input = makeElement("input", { className: "structured-input" });
  input.type = "text";
  input.value = value || "";
  input.addEventListener("input", () => onInput(input.value));
  field.appendChild(input);
  return field;
}

function renderStructuredTextarea(label, value, onInput) {
  const field = makeElement("label", { className: "structured-field" });
  field.appendChild(makeElement("span", { text: label }));
  const input = makeElement("textarea", {
    className: "structured-input structured-textarea",
  });
  input.value = value || "";
  input.addEventListener("input", () => onInput(input.value));
  field.appendChild(input);
  return field;
}

function renderCameraPresetEditor(tab) {
  const section = makeCompanionSection("Camera");
  const draft = cameraPresetDraft(tab);
  const editor = makeElement("div", { className: "camera-preset-editor" });

  const typeCell = makeElement("div", { className: "preset-type-cell" });
  typeCell.appendChild(
    createIcon(cameraTypeIconName(draft.type), "preset-type-icon"),
  );
  const typeField = makeElement("label", { className: "structured-field" });
  typeField.appendChild(makeElement("span", { text: "Type" }));
  const typeSelect = makeElement("select", {
    className: "structured-select preset-type-select",
  });
  for (const type of ["directional", "positional"]) {
    typeSelect.appendChild(new Option(cameraTypeLabel(type), type));
  }
  typeSelect.value = draft.type;
  typeSelect.addEventListener("change", () => {
    applyCameraPresetDraft(
      tab,
      defaultCameraPresetDraft(typeSelect.value, cameraPresetDraft(tab)),
      `${cameraTypeLabel(typeSelect.value)} camera selected.`,
    );
  });
  typeField.appendChild(typeSelect);
  typeCell.appendChild(typeField);
  editor.appendChild(typeCell);

  const fields = makeElement("div", {
    className: `camera-preset-fields camera-preset-fields-${draft.type}`,
  });
  if (draft.type === "positional") {
    fields.appendChild(
      renderFormulaGroup("Position", [
        ["x", draft.position.x, (value) =>
          updateCameraPresetFormula(tab, ["position", "x"], value)],
        ["y", draft.position.y, (value) =>
          updateCameraPresetFormula(tab, ["position", "y"], value)],
        ["z", draft.position.z, (value) =>
          updateCameraPresetFormula(tab, ["position", "z"], value)],
      ]),
    );
    fields.appendChild(
      renderFormulaGroup("Target", [
        ["x", draft.target.x, (value) =>
          updateCameraPresetFormula(tab, ["target", "x"], value)],
        ["y", draft.target.y, (value) =>
          updateCameraPresetFormula(tab, ["target", "y"], value)],
        ["z", draft.target.z, (value) =>
          updateCameraPresetFormula(tab, ["target", "z"], value)],
      ]),
    );
  } else {
    fields.appendChild(
      renderFormulaGroup("Direction", [
        ["dx", draft.direction.dx, (value) =>
          updateCameraPresetFormula(tab, ["direction", "dx"], value)],
        ["dy", draft.direction.dy, (value) =>
          updateCameraPresetFormula(tab, ["direction", "dy"], value)],
        ["dz", draft.direction.dz, (value) =>
          updateCameraPresetFormula(tab, ["direction", "dz"], value)],
      ]),
    );
  }
  fields.appendChild(
    renderFormulaGroup("Up", [
      ["dx", draft.up.dx, (value) => updateCameraPresetFormula(tab, ["up", "dx"], value)],
      ["dy", draft.up.dy, (value) => updateCameraPresetFormula(tab, ["up", "dy"], value)],
      ["dz", draft.up.dz, (value) => updateCameraPresetFormula(tab, ["up", "dz"], value)],
    ]),
  );
  if (draft.type === "positional") {
    fields.appendChild(
      renderFormulaGroup("Field of view", [
        ["fov", draft.fieldOfView || "", (value) =>
          updateCameraPresetFormula(tab, ["fieldOfView"], value)],
      ]),
    );
  }
  editor.appendChild(fields);
  section.appendChild(editor);
  return section;
}

function updateCameraPresetFormula(tab, path, value) {
  const next = cloneCameraPresetDraft(cameraPresetDraft(tab));
  setNestedValue(next, path, value);
  applyCameraPresetDraft(tab, next, "Camera field updated.", { rerender: false });
}

function renderLightingPresetEditor(tab) {
  const section = makeCompanionSection("Lights");
  const draft = lightingPresetDraft(tab);
  section.appendChild(renderLightingPresetLightList(tab, draft));
  return section;
}

function renderLightingPresetLightList(tab, draft) {
  const lights = normalizedLightingPresetLights(draft.lights || []);
  const list = makeElement("div", { className: "lighting-preset-light-list" });
  for (const [index, light] of lights.entries()) {
    list.appendChild(renderLightingPresetLightInsertZone(tab, lights, index));
    list.appendChild(renderLightingPresetLightEditor(tab, lights, light, index));
  }
  list.appendChild(renderLightingPresetLightAddBox(tab, lights));
  return list;
}

function renderLightingPresetLightAddBox(tab, lights) {
  const box = makeElement("section", {
    className: "lighting-preset-light-editor lighting-preset-light-add-box",
  });
  const actions = makeElement("div", { className: "transformation-step-add-actions" });
  for (const type of ["ambient", "directional", "point"]) {
    const button = makeElement("button", { className: "transformation-add-button" });
    button.type = "button";
    button.appendChild(
      createIcon(lightTypeIconName(type), "transformation-add-button-icon"),
    );
    button.appendChild(makeElement("span", { text: `Add ${lightTypeLabel(type)}` }));
    button.addEventListener("click", () => {
      const currentLights = cloneLightingPresetLights(lightingPresetDraft(tab).lights);
      applyLightingPresetDraft(
        tab,
        { lights: [...currentLights, defaultLightingPresetLight(type)] },
        `${lightTypeLabel(type)} light added.`,
      );
    });
    actions.appendChild(button);
  }
  box.appendChild(actions);
  setupLightingPresetLightDropTarget(box, tab, lights, lights.length, {
    internalDropBehavior: "copy",
  });
  return box;
}

function renderLightingPresetLightEditor(tab, lights, light, index) {
  const row = makeElement("section", {
    className: `lighting-preset-light-editor lighting-preset-light-${light.type}`,
  });
  const handle = makeIconButton("drag-handle", "Drag to reorder");
  handle.classList.add("lighting-preset-light-drag-handle");
  setupLightingPresetLightDragSource(handle, tab, index);
  row.appendChild(handle);

  const typeCell = makeElement("div", { className: "preset-type-cell" });
  typeCell.appendChild(createIcon(lightTypeIconName(light.type), "preset-type-icon"));
  const typeField = makeElement("label", { className: "structured-field" });
  typeField.appendChild(makeElement("span", { text: "Type" }));
  const typeSelect = makeElement("select", {
    className: "structured-select preset-type-select",
  });
  for (const type of ["ambient", "directional", "point"]) {
    typeSelect.appendChild(new Option(lightTypeLabel(type), type));
  }
  typeSelect.value = light.type;
  typeSelect.addEventListener("change", () => {
    const next = cloneLightingPresetLights(lightingPresetDraft(tab).lights);
    next[index] = defaultLightingPresetLight(typeSelect.value, next[index] || light);
    applyLightingPresetDraft(
      tab,
      { lights: next },
      `${lightTypeLabel(typeSelect.value)} light selected.`,
    );
  });
  typeField.appendChild(typeSelect);
  typeCell.appendChild(typeField);
  row.appendChild(typeCell);

  row.appendChild(renderLightCommonFields(tab, lights, light, index));

  const details = renderLightTypeFields(tab, lights, light, index);
  if (details) {
    row.appendChild(details);
  }

  const removeButton = makeIconButton("trash", "Remove light");
  removeButton.classList.add("danger");
  removeButton.addEventListener("click", () => {
    const next = cloneLightingPresetLights(lightingPresetDraft(tab).lights);
    next.splice(index, 1);
    applyLightingPresetDraft(tab, { lights: next }, "Light removed.");
  });
  row.appendChild(removeButton);
  return row;
}

function renderLightCommonFields(tab, lights, light, index) {
  const fields = makeElement("div", { className: "light-common-fields" });
  const colorField = makeElement("label", {
    className: "structured-field light-color-field",
  });
  colorField.appendChild(makeElement("span", { text: "Color" }));
  const colorControls = makeElement("div", { className: "light-color-controls" });
  const colorInput = makeElement("input", { className: "light-color-picker" });
  colorInput.type = "color";
  colorInput.value = normalizeRgbHexColor(light.color) || "#FFFFFF";
  colorInput.addEventListener("input", () => {
    updateLightingPresetLight(tab, lights, index, (nextLight) => {
      nextLight.color = normalizeRgbHexColor(colorInput.value) || "#FFFFFF";
    }, "Light color updated.", { rerender: false });
  });
  colorControls.appendChild(colorInput);
  colorField.appendChild(colorControls);
  fields.appendChild(colorField);

  const intensityField = makeElement("label", { className: "structured-field" });
  intensityField.appendChild(makeElement("span", { text: "Intensity" }));
  const intensityInput = makeElement("input", { className: "structured-input" });
  intensityInput.type = "number";
  intensityInput.min = "0";
  intensityInput.step = "0.05";
  intensityInput.value = light.intensity;
  intensityInput.addEventListener("input", () => {
    updateLightingPresetLight(tab, lights, index, (nextLight) => {
      nextLight.intensity = intensityInput.value;
    }, "Light intensity updated.", { rerender: false });
  });
  intensityField.appendChild(intensityInput);
  fields.appendChild(intensityField);
  return fields;
}

function renderLightTypeFields(tab, lights, light, index) {
  if (light.type === "ambient") {
    const fields = makeElement("div", {
      className: "light-type-fields light-type-fields-ambient",
    });
    fields.appendChild(
      makeElement("span", {
        className: "transformation-step-no-params",
        text: "No parameters",
      }),
    );
    return fields;
  }
  const fields = makeElement("div", {
    className: `light-type-fields light-type-fields-${light.type}`,
  });
  if (light.type === "directional") {
    fields.appendChild(
      renderFormulaGroup("Direction", [
        ["dx", light.direction.dx, (value) =>
          updateLightingPresetLightFormula(tab, lights, index, ["direction", "dx"], value)],
        ["dy", light.direction.dy, (value) =>
          updateLightingPresetLightFormula(tab, lights, index, ["direction", "dy"], value)],
        ["dz", light.direction.dz, (value) =>
          updateLightingPresetLightFormula(tab, lights, index, ["direction", "dz"], value)],
      ]),
    );
    return fields;
  }
  if (light.type === "point") {
    fields.appendChild(
      renderFormulaGroup("Position", [
        ["x", light.position.x, (value) =>
          updateLightingPresetLightFormula(tab, lights, index, ["position", "x"], value)],
        ["y", light.position.y, (value) =>
          updateLightingPresetLightFormula(tab, lights, index, ["position", "y"], value)],
        ["z", light.position.z, (value) =>
          updateLightingPresetLightFormula(tab, lights, index, ["position", "z"], value)],
      ]),
    );
    return fields;
  }
  return null;
}

function updateLightingPresetLightFormula(tab, lights, index, path, value) {
  updateLightingPresetLight(tab, lights, index, (light) => {
    setNestedValue(light, path, value);
  }, "Light field updated.", { rerender: false });
}

function updateLightingPresetLight(tab, lights, index, updater, status, options = {}) {
  const next = cloneLightingPresetLights(lightingPresetDraft(tab).lights);
  const light = next[index];
  if (!light) {
    return;
  }
  updater(light);
  applyLightingPresetDraft(tab, { lights: next }, status, options);
}

function renderLightingPresetLightInsertZone(tab, lights, index) {
  const zone = makeElement("div", { className: "lighting-preset-light-insert-zone" });
  setupLightingPresetLightDropTarget(zone, tab, lights, index);
  return zone;
}

function setupLightingPresetLightDragSource(element, tab, index) {
  element.draggable = true;
  element.addEventListener("dragstart", (event) => {
    const row = element.closest(".lighting-preset-light-editor");
    if (row) {
      const rect = row.getBoundingClientRect();
      event.dataTransfer.setDragImage(
        row,
        event.clientX - rect.left,
        event.clientY - rect.top,
      );
    }
    const payload = { tabId: tab.tabId, index };
    state.activeLightingPresetLightDrag = payload;
    event.dataTransfer.effectAllowed = "copyMove";
    event.dataTransfer.setData(
      lightingPresetLightDragMimeType,
      JSON.stringify(payload),
    );
    row?.classList.add("dragging");
  });
  element.addEventListener("dragend", () => {
    element.closest(".lighting-preset-light-editor")?.classList.remove("dragging");
    state.activeLightingPresetLightDrag = null;
  });
}

function setupLightingPresetLightDropTarget(zone, tab, lights, index, options = {}) {
  const leaveTarget = () => zone.classList.remove("drag-over", "drag-rejected");
  const dropMode = (event) => lightingPresetLightDropMode(event, tab);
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
    if (mode !== "move") {
      return;
    }
    event.preventDefault();
    const payload = lightingPresetLightDropPayload(event);
    if (!payload || payload.tabId !== tab.tabId) {
      return;
    }
    const currentLights = lightingPresetDraft(tab).lights;
    const targetIndex =
      internalDropBehavior === "copy" ? currentLights.length : index;
    applyLightingPresetDraft(
      tab,
      {
        lights:
          internalDropBehavior === "copy"
            ? copyLightingPresetLight(currentLights, payload.index, targetIndex)
            : moveLightingPresetLight(currentLights, payload.index, targetIndex),
      },
      internalDropBehavior === "copy" ? "Light copied." : "Light moved.",
    );
  });
}

function lightingPresetLightDropMode(event, tab) {
  if (!eventHasLightingPresetLightDrag(event)) {
    return null;
  }
  const payload = lightingPresetLightDropPayload(event);
  return payload?.tabId === tab.tabId ? "move" : "rejected";
}

function eventHasLightingPresetLightDrag(event) {
  return (
    Boolean(state.activeLightingPresetLightDrag) ||
    Array.from(event.dataTransfer?.types || []).includes(lightingPresetLightDragMimeType)
  );
}

function lightingPresetLightDropPayload(event) {
  const raw = event.dataTransfer?.getData(lightingPresetLightDragMimeType);
  if (!raw) {
    return state.activeLightingPresetLightDrag;
  }
  try {
    return JSON.parse(raw);
  } catch (_error) {
    return null;
  }
}

function moveLightingPresetLight(lights, fromIndex, toIndex) {
  const next = cloneLightingPresetLights(lights);
  if (fromIndex < 0 || fromIndex >= next.length) {
    return next;
  }
  const [item] = next.splice(fromIndex, 1);
  const target = fromIndex < toIndex ? toIndex - 1 : toIndex;
  next.splice(Math.max(0, Math.min(target, next.length)), 0, item);
  return next;
}

function copyLightingPresetLight(lights, fromIndex, targetIndex) {
  const next = cloneLightingPresetLights(lights);
  if (fromIndex < 0 || fromIndex >= next.length) {
    return next;
  }
  const item = JSON.parse(JSON.stringify(next[fromIndex]));
  next.splice(Math.max(0, Math.min(targetIndex, next.length)), 0, item);
  return next;
}

function renderScenePresetEditor(tab) {
  const draft = scenePresetDraft(tab);
  const fragment = document.createDocumentFragment();

  fragment.appendChild(
    renderSceneAssetReferenceSection(tab, draft, "Camera", "camera-preset"),
  );
  fragment.appendChild(
    renderSceneAssetReferenceSection(tab, draft, "Lighting", "lighting-preset"),
  );
  fragment.appendChild(renderSceneEnvironmentEditor(tab, draft));
  fragment.appendChild(renderSceneEdgeEditor(tab, draft));
  return fragment;
}

function renderSceneAssetReferenceSection(tab, draft, title, assetType) {
  const section = makeCompanionSection(title);
  const draftKey = assetType === "camera-preset" ? "cameraPresetId" : "lightingPresetId";
  section.appendChild(
    renderEditableAssetReference(tab, {
      assetType,
      value: draft[draftKey],
      required: true,
      placeholder: `Select ${title.toLowerCase()} preset`,
      onChange: (assetId) => {
        updateScenePresetDraft(
          tab,
          (next) => {
            next[draftKey] = assetId;
          },
          `${title} preset updated.`,
        );
      },
    }),
  );
  return section;
}

function renderSceneEnvironmentEditor(tab, draft) {
  const section = makeCompanionSection("Environment");
  const editor = makeElement("div", {
    className: "structured-editor-controls scene-environment-editor",
  });
  editor.appendChild(
    renderStructuredCheckbox(
      "Shadows",
      draft.environment.shadowsEnabled,
      (checked) => {
        updateScenePresetDraft(
          tab,
          (next) => {
            next.environment.shadowsEnabled = checked;
          },
          `Shadows ${checked ? "enabled" : "disabled"}.`,
          { rerender: false },
        );
      },
    ),
  );
  editor.appendChild(
    renderStructuredCheckbox("Floor", draft.environment.floorEnabled, (checked) => {
      updateScenePresetDraft(
        tab,
        (next) => {
          next.environment.floorEnabled = checked;
        },
        `Floor ${checked ? "enabled" : "disabled"}.`,
      );
    }),
  );
  if (draft.environment.floorEnabled) {
    const floorFields = makeElement("div", { className: "scene-floor-fields" });
    floorFields.appendChild(
      renderSceneDistanceInput("Offset Z", draft.environment.floorOffsetZ, (value) => {
        updateScenePresetDraft(
          tab,
          (next) => {
            next.environment.floorOffsetZ = {
              ...next.environment.floorOffsetZ,
              value,
            };
          },
          "Floor offset updated.",
          { rerender: false },
        );
      }),
    );
    floorFields.appendChild(
      renderSceneDistanceInput("Padding", draft.environment.floorPadding, (value) => {
        updateScenePresetDraft(
          tab,
          (next) => {
            next.environment.floorPadding = {
              ...next.environment.floorPadding,
              value,
            };
          },
          "Floor padding updated.",
          { rerender: false },
        );
      }),
    );
    editor.appendChild(floorFields);
  }
  section.appendChild(editor);
  return section;
}

function renderSceneEdgeEditor(tab, draft) {
  const section = makeCompanionSection("Edges");
  const editor = makeElement("div", { className: "scene-edge-editor" });
  const typeCell = makeElement("div", { className: "preset-type-cell" });
  const typeField = makeElement("label", { className: "structured-field" });
  typeField.appendChild(makeElement("span", { text: "Type" }));
  const typeSelect = makeElement("select", {
    className: "structured-select preset-type-select",
  });
  for (const type of sceneEdgeShadingTypes()) {
    typeSelect.appendChild(new Option(sceneEdgeShadingLabel(type), type));
  }
  typeSelect.value = draft.edgeStyle.shadingType;
  typeSelect.addEventListener("change", () => {
    updateScenePresetDraft(
      tab,
      (next) => {
        next.edgeStyle = defaultSceneEdgeStyle(typeSelect.value, next.edgeStyle);
      },
      `${sceneEdgeShadingLabel(typeSelect.value)} edge shading selected.`,
    );
  });
  typeField.appendChild(typeSelect);
  typeCell.appendChild(typeField);
  editor.appendChild(typeCell);

  const detailFields = makeElement("div", {
    className: `scene-edge-detail-fields scene-edge-detail-${draft.edgeStyle.shadingType}`,
  });
  const specific = renderSceneEdgeShadingFields(tab, draft);
  if (specific) {
    detailFields.appendChild(specific);
  }
  if (draft.edgeStyle.shadingType !== "no-lines") {
    detailFields.appendChild(renderSceneEdgeCommonFields(tab, draft));
  }
  editor.appendChild(detailFields);
  section.appendChild(editor);
  return section;
}

function renderSceneEdgeShadingFields(tab, draft) {
  const edge = draft.edgeStyle;
  if (edge.shadingType === "fixed") {
    const fields = makeElement("div", { className: "scene-edge-fixed-fields" });
    const colorField = makeElement("label", {
      className: "structured-field scene-edge-color-field",
    });
    colorField.appendChild(makeElement("span", { text: "Color" }));
    const colorControls = makeElement("div", { className: "scene-edge-color-controls" });
    const colorInput = makeElement("input", { className: "scene-edge-color-picker" });
    colorInput.type = "color";
    colorInput.value = edge.fixedColor;
    colorInput.addEventListener("input", () => {
      updateScenePresetDraft(
        tab,
        (next) => {
          next.edgeStyle.fixedColor = normalizeRgbHexColor(colorInput.value) || "#000000";
        },
        "Edge color updated.",
        { rerender: false },
      );
    });
    colorControls.appendChild(colorInput);
    colorControls.appendChild(renderSceneEdgeFixedSwatch(tab, draft));
    colorField.appendChild(colorControls);
    fields.appendChild(colorField);
    fields.appendChild(
      renderSceneOpacityEditor(tab, edge.fixedOpacity, (opacity) => {
        updateScenePresetDraft(
          tab,
          (next) => {
            next.edgeStyle.fixedOpacity = opacity;
          },
          "Edge opacity updated.",
          { rerender: false },
        );
      }),
    );
    return fields;
  }
  if (edge.shadingType === "relative") {
    return renderStructuredNumberInput(
      "Lightness delta",
      edge.lightnessDelta,
      { min: "-1", max: "1", step: "0.05" },
      (value) => {
        updateScenePresetDraft(
          tab,
          (next) => {
            next.edgeStyle.lightnessDelta = value;
          },
          "Edge lightness updated.",
          { rerender: false },
        );
      },
    );
  }
  if (edge.shadingType === "natural-chamfer") {
    const fields = makeElement("div", {
      className: "scene-edge-no-extra-fields",
    });
    fields.appendChild(
      makeElement("span", {
        className: "transformation-step-no-params",
        text: "Lighting-based edge shading",
      }),
    );
    return fields;
  }
  return makeElement("span", {
    className: "transformation-step-no-params",
    text: "Edges disabled",
  });
}

function renderSceneEdgeCommonFields(tab, draft) {
  const fields = makeElement("div", { className: "scene-edge-common-fields" });
  fields.appendChild(
    renderStructuredNumberInput(
      "Crease angle",
      draft.edgeStyle.creaseAngleDegrees,
      { min: "0", max: "180", step: "1" },
      (value) => {
        updateScenePresetDraft(
          tab,
          (next) => {
            next.edgeStyle.creaseAngleDegrees = value;
          },
          "Edge crease angle updated.",
          { rerender: false },
        );
      },
    ),
  );
  fields.appendChild(
    renderStructuredCheckbox(
      "Boundary edges",
      draft.edgeStyle.includeBoundaryEdges,
      (checked) => {
        updateScenePresetDraft(
          tab,
          (next) => {
            next.edgeStyle.includeBoundaryEdges = checked;
          },
          `Boundary edges ${checked ? "enabled" : "disabled"}.`,
          { rerender: false },
        );
      },
    ),
  );
  fields.appendChild(
    renderStructuredNumberInput(
      "Surface offset",
      draft.edgeStyle.surfaceOffsetMm,
      { min: "0", step: "0.01" },
      (value) => {
        updateScenePresetDraft(
          tab,
          (next) => {
            next.edgeStyle.surfaceOffsetMm = value;
          },
          "Edge surface offset updated.",
          { rerender: false },
        );
      },
    ),
  );
  fields.appendChild(
    renderStructuredNumberInput(
      "Width",
      draft.edgeStyle.widthMm ?? "",
      { min: "0", step: "0.01", placeholder: "none" },
      (value) => {
        updateScenePresetDraft(
          tab,
          (next) => {
            next.edgeStyle.widthMm = nullableTextValue(value);
          },
          "Edge width updated.",
          { rerender: false },
        );
      },
    ),
  );
  return fields;
}

function renderStructuredCheckbox(label, checked, onChange) {
  const field = makeElement("label", { className: "structured-checkbox-field" });
  const input = makeElement("input");
  input.type = "checkbox";
  input.checked = Boolean(checked);
  input.addEventListener("change", () => onChange(input.checked));
  field.appendChild(input);
  field.appendChild(makeElement("span", { text: label }));
  return field;
}

function renderStructuredNumberInput(label, value, attributes, onInput) {
  const field = makeElement("label", { className: "structured-field" });
  field.appendChild(makeElement("span", { text: label }));
  const input = makeElement("input", { className: "structured-input" });
  input.type = "number";
  input.value = value ?? "";
  for (const [name, attributeValue] of Object.entries(attributes || {})) {
    input.setAttribute(name, attributeValue);
  }
  input.addEventListener("input", () => onInput(input.value));
  field.appendChild(input);
  return field;
}

function renderSceneDistanceInput(label, distance, onInput) {
  const field = makeElement("label", { className: "structured-field scene-distance-field" });
  field.appendChild(makeElement("span", { text: label }));
  const controls = makeElement("div", { className: "scene-distance-controls" });
  const input = makeElement("input", { className: "structured-input" });
  input.type = "number";
  input.min = "0";
  input.step = "1";
  input.value = distance.value;
  input.addEventListener("input", () => onInput(input.value));
  controls.appendChild(input);
  controls.appendChild(
    makeElement("span", {
      className: "scene-distance-unit",
      text: sceneDistanceUnitLabel(distance.unit),
    }),
  );
  field.appendChild(controls);
  return field;
}

function renderSceneOpacityEditor(tab, opacity, onChange) {
  const field = makeElement("label", {
    className: "structured-field scene-edge-opacity-field",
  });
  field.appendChild(makeElement("span", { text: "Opacity" }));
  const controls = makeElement("div", { className: "material-opacity-controls" });
  const percent = materialOpacityToPercent(opacity);
  const slider = makeElement("input", { className: "material-opacity-slider" });
  slider.type = "range";
  slider.min = "0";
  slider.max = "100";
  slider.step = "1";
  slider.value = String(percent);
  const number = makeElement("input", { className: "structured-input material-opacity-number" });
  number.type = "number";
  number.min = "0";
  number.max = "100";
  number.step = "1";
  number.value = String(percent);
  const updateOpacity = (rawValue) => {
    const nextPercent = normalizedOpacityPercent(rawValue);
    slider.value = String(nextPercent);
    number.value = String(nextPercent);
    onChange(opacityPercentToMaterialValue(nextPercent));
  };
  slider.addEventListener("input", () => updateOpacity(slider.value));
  number.addEventListener("input", () => updateOpacity(number.value));
  controls.appendChild(slider);
  controls.appendChild(number);
  controls.appendChild(makeElement("span", { className: "material-opacity-percent", text: "%" }));
  field.appendChild(controls);
  return field;
}

function renderPageFormatEditor(tab) {
  const draft = pageFormatDraft(tab);
  const fragment = document.createDocumentFragment();

  const pageSection = makeCompanionSection("Page");
  const pageEditor = makeElement("div", {
    className: "structured-editor-controls page-format-page-editor",
  });
  pageEditor.appendChild(
    renderPageFormatDistanceInput("Width", draft.pageSize.width, (distance) => {
      updatePageFormatDraft(
        tab,
        (next) => {
          next.pageSize.width = distance;
        },
        "Page width updated.",
        { rerender: false },
      );
    }),
  );
  pageEditor.appendChild(
    renderPageFormatDistanceInput("Height", draft.pageSize.height, (distance) => {
      updatePageFormatDraft(
        tab,
        (next) => {
          next.pageSize.height = distance;
        },
        "Page height updated.",
        { rerender: false },
      );
    }),
  );
  pageEditor.appendChild(
    renderStructuredNumberInput(
      "DPI",
      draft.resolutionDpi,
      { min: "1", step: "1" },
      (value) => {
        updatePageFormatDraft(
          tab,
          (next) => {
            next.resolutionDpi = value;
          },
          "Resolution updated.",
          { rerender: false },
        );
      },
    ),
  );
  pageSection.appendChild(pageEditor);
  fragment.appendChild(pageSection);

  const marginsSection = makeCompanionSection("Margins");
  const marginModeField = makeElement("label", {
    className: "structured-field page-format-margin-mode-field",
  });
  marginModeField.appendChild(makeElement("span", { text: "Mode" }));
  const marginModeSelect = makeElement("select", {
    className: "structured-select page-format-margin-mode-select",
  });
  marginModeSelect.appendChild(new Option("Default", "default"));
  marginModeSelect.appendChild(new Option("Odd / even", "odd-even"));
  marginModeSelect.value = pageFormatMarginMode(draft);
  marginModeSelect.addEventListener("change", () => {
    updatePageFormatDraft(
      tab,
      (next) => {
        if (marginModeSelect.value === "odd-even") {
          next.margins.odd ||= clonePageFormatPadding(next.margins.default);
          next.margins.even ||= clonePageFormatPadding(next.margins.default);
        } else {
          next.margins.odd = null;
          next.margins.even = null;
          setPageFormatPreviewPage(tab, "default");
        }
      },
      "Margin mode updated.",
    );
  });
  marginModeField.appendChild(marginModeSelect);
  marginsSection.appendChild(marginModeField);
  marginsSection.appendChild(
    renderPageFormatPaddingEditor(tab, draft, "Default", ["margins", "default"]),
  );
  if (pageFormatMarginMode(draft) === "odd-even") {
    marginsSection.appendChild(
      renderPageFormatPaddingEditor(tab, draft, "Odd pages", ["margins", "odd"]),
    );
    marginsSection.appendChild(
      renderPageFormatPaddingEditor(tab, draft, "Even pages", ["margins", "even"]),
    );
  }
  fragment.appendChild(marginsSection);

  const bleedSection = makeCompanionSection("Bleed");
  bleedSection.appendChild(renderPageFormatPaddingEditor(tab, draft, null, ["bleed"]));
  fragment.appendChild(bleedSection);

  const safeSection = makeCompanionSection("Safe area");
  safeSection.appendChild(
    renderPageFormatPaddingEditor(tab, draft, null, ["safeArea"]),
  );
  fragment.appendChild(safeSection);

  return fragment;
}

function renderPageFormatPaddingEditor(tab, draft, title, path) {
  const padding = getNestedValue(draft, path) || zeroPageFormatPadding();
  const editor = makeElement("div", { className: "page-format-padding-editor" });
  if (title) {
    editor.appendChild(makeElement("h4", { text: title }));
  }
  const grid = makeElement("div", { className: "page-format-padding-grid" });
  for (const side of ["top", "right", "bottom", "left"]) {
    grid.appendChild(
      renderPageFormatDistanceInput(titleCase(side), padding[side], (distance) => {
        updatePageFormatDraft(
          tab,
          (next) => {
            const target = getNestedValue(next, path);
            if (target) {
              target[side] = distance;
            }
          },
          `${title ? `${title} ` : ""}${side} updated.`,
          { rerender: false },
        );
      }),
    );
  }
  editor.appendChild(grid);
  return editor;
}

function renderPageFormatDistanceInput(label, distance, onInput) {
  const normalized = normalizePageFormatDistance(distance);
  const field = makeElement("label", {
    className: "structured-field page-format-distance-field",
  });
  field.appendChild(makeElement("span", { text: label }));
  const controls = makeElement("div", { className: "page-format-distance-controls" });
  const input = makeElement("input", { className: "structured-input" });
  input.type = "number";
  input.min = "0";
  input.step = "0.1";
  input.value = normalized.value;
  const unitSelect = makeElement("select", {
    className: "structured-select page-format-distance-unit",
  });
  for (const unit of ["millimeters", "meters"]) {
    unitSelect.appendChild(new Option(pageFormatDistanceUnitLabel(unit), unit));
  }
  unitSelect.value = normalized.unit;
  const emit = () =>
    onInput(normalizePageFormatDistance({ value: input.value, unit: unitSelect.value }));
  input.addEventListener("input", emit);
  unitSelect.addEventListener("change", emit);
  controls.appendChild(input);
  controls.appendChild(unitSelect);
  field.appendChild(controls);
  return field;
}

function renderTransformTemplateEditor(tab) {
  const section = makeCompanionSection("Transformation");
  const draft = transformTemplateDraft(tab);
  section.appendChild(
    renderTransformationEditor(tab, {
      scopeKey: `${tab.tabId}:transform-template`,
      steps: draft.steps,
      getSteps: () => transformTemplateDraft(tab).steps,
      onChange: (steps, status, options = {}) =>
        applyTransformTemplateDraft(tab, { steps }, status, options),
    }),
  );
  return section;
}

function renderTransformationEditor(tab, options) {
  const steps = normalizedTransformationSteps(options.steps || []);
  const scopeKey = options.scopeKey || `${tab.tabId}:transformation`;
  const editor = makeElement("div", { className: "transformation-editor" });
  const list = makeElement("div", { className: "transformation-step-list" });
  for (const [index, step] of steps.entries()) {
    list.appendChild(
      renderTransformationStepInsertZone(
        tab,
        scopeKey,
        steps,
        index,
        options.onChange,
        options,
      ),
    );
    list.appendChild(
      renderTransformationStepEditor(tab, scopeKey, steps, step, index, options),
    );
  }
  list.appendChild(
    renderTransformationStepAddBox(tab, scopeKey, steps, options.onChange, options),
  );
  editor.appendChild(list);
  return editor;
}

function renderTransformationStepAddBox(tab, scopeKey, steps, onChange, options = {}) {
  const box = makeElement("section", {
    className: "transformation-step-editor transformation-step-add-box",
  });
  const actions = makeElement("div", { className: "transformation-step-add-actions" });
  for (const type of ["identity", "translation", "rotation"]) {
    const button = makeElement("button", { className: "transformation-add-button" });
    button.type = "button";
    button.appendChild(
      createIcon(transformationStepIconName(type), "transformation-add-button-icon"),
    );
    button.appendChild(
      makeElement("span", { text: `Add ${transformationStepLabel(type)}` }),
    );
    button.addEventListener("click", () => {
      const currentSteps = cloneTransformationSteps(
        currentTransformationDropSteps(steps, options),
      );
      onChange(
        [...currentSteps, defaultTransformationStep(type)],
        `${transformationStepLabel(type)} step added.`,
      );
    });
    actions.appendChild(button);
  }
  box.appendChild(actions);
  setupTransformationStepDropTarget(
    box,
    tab,
    scopeKey,
    steps,
    steps.length,
    onChange,
    { ...options, internalDropBehavior: "copy" },
  );
  return box;
}

function renderTransformationStepEditor(tab, scopeKey, steps, step, index, options) {
  const row = makeElement("section", {
    className: `transformation-step-editor transformation-step-${step.type}`,
  });
  const handle = makeIconButton("drag-handle", "Drag to reorder");
  handle.classList.add("transformation-step-drag-handle");
  setupTransformationStepDragSource(handle, tab, scopeKey, index);
  row.appendChild(handle);

  const typeCell = makeElement("div", { className: "transformation-step-type-cell" });
  typeCell.appendChild(
    createIcon(transformationStepIconName(step.type), "transformation-step-editor-icon"),
  );

  const typeSelect = makeElement("select", {
    className: "structured-select transformation-step-type-select",
  });
  for (const type of ["identity", "translation", "rotation"]) {
    typeSelect.appendChild(new Option(transformationStepLabel(type), type));
  }
  typeSelect.value = step.type;
  typeSelect.addEventListener("change", () => {
    const next = cloneTransformationSteps(
      currentTransformationDropSteps(steps, options),
    );
    next[index] = defaultTransformationStep(typeSelect.value);
    options.onChange(
      next,
      `${transformationStepLabel(typeSelect.value)} step selected.`,
    );
  });
  typeCell.appendChild(typeSelect);
  row.appendChild(typeCell);

  const details = renderTransformationStepDetails(tab, steps, step, index, options);
  if (details) {
    row.appendChild(details);
  }

  const removeButton = makeIconButton("trash", "Remove transformation step");
  removeButton.classList.add("danger");
  removeButton.addEventListener("click", () => {
    const next = cloneTransformationSteps(
      currentTransformationDropSteps(steps, options),
    );
    next.splice(index, 1);
    options.onChange(next, "Transformation step removed.");
  });
  row.appendChild(removeButton);
  setupTransformationStepReplacementDropTarget(
    row,
    steps,
    index,
    options.onChange,
    options,
  );
  return row;
}

function renderTransformationStepDetails(tab, steps, step, index, options) {
  if (step.type === "identity") {
    const fields = makeElement("div", {
      className: "transformation-step-fields transformation-step-fields-identity",
    });
    fields.appendChild(
      makeElement("span", {
        className: "transformation-step-no-params",
        text: "No parameters",
      }),
    );
    return fields;
  }
  const fields = makeElement("div", {
    className: `transformation-step-fields transformation-step-fields-${step.type}`,
  });
  const updateField = (path, value) => {
    const currentSteps =
      typeof options.getSteps === "function" ? options.getSteps() : steps;
    const next = cloneTransformationSteps(currentSteps);
    const target = next[index];
    if (!target) {
      return;
    }
    setTransformationStepFormula(target, path, value);
    options.onChange(next, "Transformation step updated.", { rerender: false });
  };
  if (step.type === "translation") {
    fields.appendChild(
      renderFormulaGroup("Offset", [
        ["dx", step.vector.dx, (value) => updateField(["vector", "dx"], value)],
        ["dy", step.vector.dy, (value) => updateField(["vector", "dy"], value)],
        ["dz", step.vector.dz, (value) => updateField(["vector", "dz"], value)],
      ]),
    );
    return fields;
  }
  if (step.type === "rotation") {
    fields.appendChild(
      renderFormulaGroup("Axis point", [
        ["x", step.axis.origin.x, (value) => updateField(["axis", "origin", "x"], value)],
        ["y", step.axis.origin.y, (value) => updateField(["axis", "origin", "y"], value)],
        ["z", step.axis.origin.z, (value) => updateField(["axis", "origin", "z"], value)],
      ]),
    );
    fields.appendChild(
      renderFormulaGroup("Axis direction", [
        ["dx", step.axis.direction.dx, (value) =>
          updateField(["axis", "direction", "dx"], value)],
        ["dy", step.axis.direction.dy, (value) =>
          updateField(["axis", "direction", "dy"], value)],
        ["dz", step.axis.direction.dz, (value) =>
          updateField(["axis", "direction", "dz"], value)],
      ]),
    );
    fields.appendChild(
      renderFormulaGroup("Angle", [
        ["angle", step.angle, (value) => updateField(["angle"], value)],
      ]),
    );
    return fields;
  }
  return null;
}

function renderFormulaGroup(title, fields) {
  const group = makeElement("div", { className: "formula-input-group" });
  group.appendChild(
    makeElement("span", { className: "formula-input-group-title", text: title }),
  );
  for (const [label, value, onInput] of fields) {
    group.appendChild(renderFormulaInput(label, value, onInput));
  }
  return group;
}

function renderFormulaInput(label, value, onInput) {
  const wrapper = makeElement("label", { className: "formula-input" });
  wrapper.appendChild(makeElement("span", { text: label }));
  const input = makeElement("input", { className: "formula-input-control" });
  input.type = "text";
  input.value = value || "";
  input.addEventListener("input", () => onInput(input.value));
  wrapper.appendChild(input);
  return wrapper;
}

function renderTransformationStepInsertZone(
  tab,
  scopeKey,
  steps,
  index,
  onChange,
  options = {},
) {
  const zone = makeElement("div", { className: "transformation-step-insert-zone" });
  setupTransformationStepDropTarget(zone, tab, scopeKey, steps, index, onChange, options);
  return zone;
}

function setupTransformationStepDragSource(element, tab, scopeKey, index) {
  element.draggable = true;
  element.addEventListener("dragstart", (event) => {
    const row = element.closest(".transformation-step-editor");
    if (row) {
      const rect = row.getBoundingClientRect();
      event.dataTransfer.setDragImage(
        row,
        event.clientX - rect.left,
        event.clientY - rect.top,
      );
    }
    const payload = { tabId: tab.tabId, scopeKey, index };
    state.activeTransformationStepDrag = payload;
    event.dataTransfer.effectAllowed = "copyMove";
    event.dataTransfer.setData(
      transformationStepDragMimeType,
      JSON.stringify(payload),
    );
    row?.classList.add("dragging");
  });
  element.addEventListener("dragend", () => {
    element.closest(".transformation-step-editor")?.classList.remove("dragging");
    state.activeTransformationStepDrag = null;
  });
}

function setupTransformationStepDropTarget(
  zone,
  tab,
  scopeKey,
  steps,
  index,
  onChange,
  options = {},
) {
  const leaveTarget = () => {
    zone.classList.remove("drag-over", "drag-rejected");
  };
  const dropMode = (event) => transformationStepDropMode(event, tab, scopeKey);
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
    if (mode === "move") {
      const payload = transformationStepDropPayload(event);
      if (!payload || payload.tabId !== tab.tabId || payload.scopeKey !== scopeKey) {
        return;
      }
      const currentSteps = currentTransformationDropSteps(steps, options);
      const targetIndex =
        internalDropBehavior === "copy" ? currentSteps.length : index;
      const next =
        internalDropBehavior === "copy"
          ? copyTransformationStep(currentSteps, payload.index, targetIndex)
          : moveTransformationStep(currentSteps, payload.index, targetIndex);
      onChange(
        next,
        internalDropBehavior === "copy"
          ? "Transformation step copied."
          : "Transformation step moved.",
      );
      return;
    }
    const payload = assetDropPayload(event);
    if (!payload || payload.asset_type !== "transform-template") {
      return;
    }
    loadTransformTemplateSteps(payload)
      .then((insertedSteps) => {
        if (insertedSteps.length === 0) {
          return;
        }
        const next = cloneTransformationSteps(
          currentTransformationDropSteps(steps, options),
        );
        next.splice(index, 0, ...insertedSteps);
        onChange(
          next,
          `${insertedSteps.length} transformation ${
            insertedSteps.length === 1 ? "step" : "steps"
          } inserted.`,
        );
      })
      .catch(showError);
  });
}

function setupTransformationStepReplacementDropTarget(
  row,
  steps,
  index,
  onChange,
  options = {},
) {
  const leaveTarget = () => {
    row.classList.remove("drag-over", "drag-rejected");
  };
  const acceptsTemplate = (event) =>
    eventHasAssetDrag(event) && assetDropAccepted(event, ["transform-template"]);
  row.addEventListener("dragenter", (event) => {
    if (!eventHasAssetDrag(event)) {
      return;
    }
    const accepted = acceptsTemplate(event);
    row.classList.toggle("drag-over", accepted);
    row.classList.toggle("drag-rejected", !accepted);
  });
  row.addEventListener("dragover", (event) => {
    if (!eventHasAssetDrag(event)) {
      return;
    }
    const accepted = acceptsTemplate(event);
    if (accepted) {
      event.preventDefault();
      event.dataTransfer.dropEffect = "copy";
    } else {
      event.dataTransfer.dropEffect = "none";
    }
    row.classList.toggle("drag-over", accepted);
    row.classList.toggle("drag-rejected", !accepted);
  });
  row.addEventListener("dragleave", (event) => {
    if (!row.contains(event.relatedTarget)) {
      leaveTarget();
    }
  });
  row.addEventListener("drop", (event) => {
    const payload = assetDropPayload(event);
    leaveTarget();
    if (!payload || payload.asset_type !== "transform-template") {
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    loadTransformTemplateSteps(payload)
      .then((replacementSteps) => {
        if (replacementSteps.length === 0) {
          return;
        }
        const next = cloneTransformationSteps(
          currentTransformationDropSteps(steps, options),
        );
        next.splice(index, 1, ...replacementSteps);
        onChange(
          next,
          `Transformation step replaced with ${replacementSteps.length} ${
            replacementSteps.length === 1 ? "step" : "steps"
          }.`,
        );
      })
      .catch(showError);
  });
}

function transformationStepDropMode(event, tab, scopeKey) {
  if (eventHasTransformationStepDrag(event)) {
    const payload = transformationStepDropPayload(event);
    return payload?.tabId === tab.tabId && payload.scopeKey === scopeKey
      ? "move"
      : "rejected";
  }
  if (eventHasAssetDrag(event)) {
    return assetDropAccepted(event, ["transform-template"]) ? "copy" : "rejected";
  }
  return null;
}

function eventHasTransformationStepDrag(event) {
  return (
    Boolean(state.activeTransformationStepDrag) ||
    Array.from(event.dataTransfer?.types || []).includes(transformationStepDragMimeType)
  );
}

function transformationStepDropPayload(event) {
  const raw = event.dataTransfer?.getData(transformationStepDragMimeType);
  if (!raw) {
    return state.activeTransformationStepDrag;
  }
  try {
    const payload = JSON.parse(raw);
    return Number.isInteger(payload.index) && payload.tabId && payload.scopeKey
      ? payload
      : state.activeTransformationStepDrag;
  } catch (_error) {
    return state.activeTransformationStepDrag;
  }
}

function currentTransformationDropSteps(steps, options = {}) {
  return typeof options.getSteps === "function" ? options.getSteps() : steps;
}

function moveTransformationStep(steps, fromIndex, targetIndex) {
  const next = cloneTransformationSteps(steps);
  if (fromIndex < 0 || fromIndex >= next.length) {
    return next;
  }
  const [step] = next.splice(fromIndex, 1);
  const adjustedIndex = fromIndex < targetIndex ? targetIndex - 1 : targetIndex;
  next.splice(Math.max(0, Math.min(adjustedIndex, next.length)), 0, step);
  return next;
}

function copyTransformationStep(steps, fromIndex, targetIndex) {
  const next = cloneTransformationSteps(steps);
  if (fromIndex < 0 || fromIndex >= next.length) {
    return next;
  }
  const step = JSON.parse(JSON.stringify(next[fromIndex]));
  next.splice(Math.max(0, Math.min(targetIndex, next.length)), 0, step);
  return next;
}

async function loadTransformTemplateSteps(payload) {
  const details = await loadAssetDetails(assetFromRef(payload.asset_ref, payload));
  return cloneTransformationSteps(details.data?.transformation_steps || []);
}

function renderBrickGeometryCompanion(tab) {
  ensurePortMatchOptions(tab);
  const pane = makeElement("div", { className: "brick-geometry-port-preview-pane" });
  pane.appendChild(renderBrickGeometryPortRenderedPreview(tab));
  pane.appendChild(renderPortPreviewControls(tab));

  const preview = portPreviewState(tab);
  if (preview.optionsStatus === "loading" || !preview.options) {
    pane.appendChild(
      makeElement("p", {
        className: "status-line",
        text: preview.optionsError || "Loading port matches...",
      }),
    );
    return pane;
  }
  if (preview.options.status === "blocked") {
    pane.appendChild(
      makeElement("p", {
        className: "status-line error",
        text: preview.options.message || "Port match options are unavailable.",
      }),
    );
    return pane;
  }

  const groups = preview.options.groups || [];
  if (groups.length === 0) {
    pane.appendChild(makeElement("p", { className: "status-line", text: "No ports." }));
    return pane;
  }
  pane.appendChild(renderPortMatchSelectors(tab, groups));
  pane.appendChild(renderPortPreviewConnectionList(tab, groups));
  return pane;
}

function renderBrickGeometryPortRenderedPreview(tab) {
  const preview = makeElement("div", {
    className: "editor-preview brick-geometry-port-rendered-preview",
  });
  preview.dataset.previewAssetKey = assetKey(tab.asset);
  preview.dataset.previewTabId = tab.tabId;
  preview.dataset.portPreview = "true";
  return preview;
}

function renderPortPreviewControls(tab) {
  const controls = makeElement("div", { className: "port-preview-controls" });
  controls.appendChild(
    renderPortPreviewOpacitySlider(
      "Main opacity",
      portPreviewMainOpacity(tab),
      (value) => {
        portPreviewState(tab).mainOpacity = value;
        handlePortPreviewSettingsChange(tab, { rerender: false });
      },
    ),
  );
  controls.appendChild(
    renderPortPreviewOpacitySlider(
      "Matching opacity",
      portPreviewMatchingOpacity(tab),
      (value) => {
        portPreviewState(tab).matchingOpacity = value;
        handlePortPreviewSettingsChange(tab, { rerender: false });
      },
    ),
  );
  const enactLabel = makeElement("label", {
    className: "companion-row companion-checkbox-row",
  });
  const enactCheckbox = makeElement("input");
  enactCheckbox.type = "checkbox";
  enactCheckbox.checked = portPreviewEnact(tab);
  enactCheckbox.addEventListener("change", () => {
    portPreviewState(tab).enact = enactCheckbox.checked;
    handlePortPreviewSettingsChange(tab, { rerender: false });
  });
  enactLabel.appendChild(enactCheckbox);
  enactLabel.appendChild(makeElement("span", { text: "Enact" }));
  controls.appendChild(enactLabel);
  const colorLabel = makeElement("label", { className: "port-preview-color-row" });
  colorLabel.appendChild(makeElement("span", { text: "Matching color" }));
  const colorInput = makeElement("input", { className: "structured-color-input" });
  colorInput.type = "color";
  colorInput.value = portPreviewMatchingColor(tab);
  colorInput.addEventListener("input", () => {
    const normalized = normalizeHexColor(colorInput.value);
    if (!normalized) {
      return;
    }
    const preview = portPreviewState(tab);
    preview.matchingColor = normalized;
    preview.matchingColorTouched = true;
    handlePortPreviewSettingsChange(tab, { rerender: false });
  });
  colorLabel.appendChild(colorInput);
  controls.appendChild(colorLabel);
  return controls;
}

function renderPortPreviewOpacitySlider(labelText, value, onChange) {
  const label = makeElement("label", { className: "port-preview-slider-row" });
  label.appendChild(makeElement("span", { text: labelText }));
  const slider = makeElement("input", { className: "companion-slider" });
  slider.type = "range";
  slider.min = "0";
  slider.max = "100";
  slider.step = "5";
  slider.value = String(Math.round(value * 100));
  slider.addEventListener("input", () => {
    onChange(Number.parseInt(slider.value, 10) / 100);
  });
  label.appendChild(slider);
  return label;
}

function handlePortPreviewSettingsChange(tab, options = {}) {
  scheduleEditorPreviewAutoRefresh(tab);
  if (options.rerender === false) {
    updatePreviewToolbarStatus(tab);
    saveEditorWorkspace();
    return;
  }
  renderEditor();
  saveEditorWorkspace();
}

function renderPortMatchSelectors(tab, groups) {
  const list = makeElement("div", { className: "port-match-selector-list" });
  for (const group of groups) {
    const section = makeElement("section", { className: "port-match-selector" });
    const header = makeElement("div", { className: "port-match-selector-header" });
    header.appendChild(createIcon("connection-port", "companion-row-icon"));
    header.appendChild(
      makeElement("span", {
        className: "companion-row-title",
        text: group.connection_port_id || "-",
      }),
    );
    section.appendChild(header);
    if (!group.compatible_geometries?.length) {
      section.appendChild(
        makeElement("p", {
          className: "status-line",
          text: "No compatible ports.",
        }),
      );
      list.appendChild(section);
      continue;
    }

    const selection = portPreviewSelectionForGroup(tab, group);
    section.appendChild(
      renderEditableAssetReference(tab, {
        assetType: "brick-geometry",
        value: selection.geometryId,
        placeholder: "Select matching geometry",
        assets: group.compatible_geometries.map(portPreviewGeometryOptionAsset),
        onChange: (assetId) => {
          const nextGeometry = group.compatible_geometries.find(
            (geometry) => geometry.asset_id === assetId,
          );
          if (!nextGeometry) {
            return;
          }
          const nextConnection = nextGeometry?.connections?.[0]?.name || "";
          portPreviewState(tab).selectedMatches[group.connection_port_id] = {
            geometryId: assetId,
            connectionName: nextConnection,
          };
          handlePortPreviewSettingsChange(tab);
        },
      }),
    );
    section.appendChild(renderPortMatchConnectionSelect(tab, group, selection));
    list.appendChild(section);
  }
  return list;
}

function renderPortMatchConnectionSelect(tab, group, selection) {
  const geometry = group.compatible_geometries.find(
    (candidate) => candidate.asset_id === selection.geometryId,
  );
  const select = makeElement("select", { className: "structured-select port-match-port-select" });
  for (const connection of geometry?.connections || []) {
    const option = makeElement("option", {
      text: connection.name,
      value: connection.name,
    });
    select.appendChild(option);
  }
  select.value = selection.connectionName;
  select.disabled = !geometry?.connections?.length;
  select.addEventListener("change", () => {
    portPreviewState(tab).selectedMatches[group.connection_port_id] = {
      geometryId: selection.geometryId,
      connectionName: select.value,
    };
    handlePortPreviewSettingsChange(tab, { rerender: false });
  });
  return select;
}

function renderPortPreviewConnectionList(tab, groups) {
  const selectedPorts = selectedPortMap(tab);
  const list = makeElement("div", { className: "companion-list port-preview-connection-list" });
  for (const group of groups) {
    const hasMatch = Boolean(portPreviewSelectionForGroup(tab, group).geometryId);
    for (const connection of group.target_connections || []) {
      const key = portPreviewConnectionKey(connection);
      const row = makeElement("label", { className: "companion-row companion-checkbox-row" });
      const checkbox = makeElement("input");
      checkbox.type = "checkbox";
      checkbox.checked = portPreviewConnectionSelected(selectedPorts, key);
      checkbox.disabled = !hasMatch;
      checkbox.addEventListener("change", () => {
        selectedPorts[key] = checkbox.checked;
        handlePortPreviewSettingsChange(tab, { rerender: false });
      });
      row.appendChild(checkbox);
      row.appendChild(createIcon("connection-port", "companion-row-icon"));
      row.appendChild(makeElement("span", { className: "companion-row-title", text: connection.name || "-" }));
      row.appendChild(renderCompanionReferenceButton(connection.port, "connection-port"));
      list.appendChild(row);
    }
  }
  return list;
}

function renderMaterializedBrickCompanion(tab) {
  const draft = materializedBrickDraft(tab);
  return [
    renderMaterializedBrickGeometryEditor(tab, draft),
    renderMaterializedBrickMaterializationEditor(tab, draft),
  ];
}

function renderMaterializedBrickGeometryEditor(tab, draft) {
  const section = makeCompanionSection("Geometry");
  section.appendChild(
    renderEditableAssetReference(tab, {
      assetType: "brick-geometry",
      value: draft.geometryId,
      required: true,
      placeholder: "Select brick geometry",
      onChange: (assetId) => {
        const next = materializedBrickDraft(tab);
        next.geometryId = assetId;
        applyMaterializedBrickDraft(tab, next, "Geometry reference updated.");
      },
    }),
  );
  return section;
}

function renderMaterializedBrickMaterializationEditor(tab, draft) {
  const section = makeCompanionSection("Materialization");
  const controls = makeElement("div", { className: "structured-editor-controls" });
  const typeField = makeElement("label", { className: "structured-field" });
  typeField.appendChild(makeElement("span", { text: "Type" }));
  const typeSelect = makeElement("select", {
    className: "structured-select materialization-type-select",
  });
  typeSelect.appendChild(new Option("Single", "single"));
  typeSelect.appendChild(new Option("Multi", "multi"));
  typeSelect.value = draft.materializationType;
  typeSelect.addEventListener("change", () => {
    const next = materializedBrickDraft(tab);
    next.materializationType = typeSelect.value;
    if (next.materializationType === "single") {
      next.materials = [
        {
          partId: null,
          materialId: next.materials[0]?.materialId || "",
        },
      ];
    } else if (next.materials.length === 0) {
      next.materials = [{ partId: "", materialId: "" }];
    } else {
      next.materials = next.materials.map((assignment) => ({
        partId: assignment.partId || "",
        materialId: assignment.materialId || "",
      }));
    }
    applyMaterializedBrickDraft(tab, next, "Materialization type updated.");
  });
  typeField.appendChild(typeSelect);
  controls.appendChild(typeField);
  section.appendChild(controls);

  if (draft.materializationType === "multi") {
    section.appendChild(renderMultiMaterialEditor(tab, draft));
  } else {
    section.appendChild(renderSingleMaterialEditor(tab, draft));
  }
  return section;
}

function renderSingleMaterialEditor(tab, draft) {
  const container = makeElement("div", { className: "material-assignment-list" });
  const assignment = draft.materials[0] || { partId: null, materialId: "" };
  container.appendChild(
    renderMaterialAssignmentEditor(tab, draft, assignment, 0, {
      showPart: false,
      canRemove: false,
    }),
  );
  return container;
}

function renderMultiMaterialEditor(tab, draft) {
  const container = makeElement("div", { className: "material-assignment-list" });
  const inspection = ensureMaterializedBrickModelParts(tab, draft);
  if (inspection.status === "loading" || inspection.status === "initial") {
    container.appendChild(
      makeElement("p", { className: "status-line", text: "Loading model parts..." }),
    );
    return container;
  }
  if (inspection.status === "error") {
    container.appendChild(
      makeElement("p", {
        className: "status-line error",
        text: inspection.message || "Model part inspection failed.",
      }),
    );
  }
  const assignmentsByPart = new Map(
    (draft.materials || [])
      .filter((assignment) => assignment.partId)
      .map((assignment) => [assignment.partId, assignment]),
  );
  for (const [index, part] of (inspection.parts || []).entries()) {
    const assignment = assignmentsByPart.get(part.id) || {
      partId: part.id,
      materialId: "",
    };
    container.appendChild(
      renderMaterialAssignmentEditor(tab, draft, assignment, index, {
        showPart: true,
        readOnlyPart: true,
        canRemove: false,
      }),
    );
  }
  const knownPartIds = new Set((inspection.parts || []).map((part) => part.id));
  const unknownAssignments = (draft.materials || []).filter(
    (assignment) => assignment.partId && !knownPartIds.has(assignment.partId),
  );
  if (unknownAssignments.length > 0) {
    container.appendChild(
      makeElement("p", {
        className: "structured-editor-warning",
        text: "Assignments for parts not found in the inspected model.",
      }),
    );
    unknownAssignments.forEach((assignment, index) => {
      container.appendChild(
        renderMaterialAssignmentEditor(tab, draft, assignment, index, {
          showPart: true,
          readOnlyPart: true,
          canRemove: true,
        }),
      );
    });
  }
  return container;
}

function renderMaterialAssignmentEditor(tab, draft, assignment, index, options) {
  const row = makeElement("div", { className: "material-assignment-editor" });
  if (options.canRemove) {
    row.classList.add("can-remove");
  }
  if (options.showPart) {
    const partValue = makeElement("div", { className: "material-assignment-part" });
    partValue.appendChild(makeElement("span", { text: "Part" }));
    partValue.appendChild(makeElement("strong", { text: assignment.partId || "-" }));
    row.appendChild(partValue);
  } else {
    row.appendChild(
      makeElement("span", {
        className: "material-assignment-scope",
        text: "Whole brick",
      }),
    );
  }

  row.appendChild(
    renderEditableAssetReference(tab, {
      assetType: "material",
      value: assignment.materialId,
      required: true,
      placeholder: "Select material",
      onChange: (assetId) => {
        const next = materializedBrickDraft(tab);
        next.materials = withMaterialAssignment(
          next.materials,
          assignment.partId,
          assetId,
          index,
        );
        applyMaterializedBrickDraft(tab, next, "Material reference updated.");
      },
      onClear: () => {
        const next = materializedBrickDraft(tab);
        next.materials = withMaterialAssignment(
          next.materials,
          assignment.partId,
          "",
          index,
        );
        applyMaterializedBrickDraft(tab, next, "Material reference cleared.");
      },
    }),
  );

  row.appendChild(renderMaterialAssignmentPreview(tab, assignment.materialId));

  if (options.canRemove) {
    const removeButton = makeIconButton("trash", "Remove material assignment");
    removeButton.classList.add("danger");
    removeButton.addEventListener("click", () => {
      const next = materializedBrickDraft(tab);
      next.materials = (next.materials || []).filter(
        (item) => item.partId !== assignment.partId,
      );
      applyMaterializedBrickDraft(tab, next, "Material assignment removed.");
    });
    row.appendChild(removeButton);
  }
  return row;
}

function ensureMaterializedBrickModelParts(tab, draft) {
  tab.companionState ||= {};
  const geometry = assetReferenceDetail(tab, "brick-geometry", draft.geometryId);
  const geometryRef = geometry?.asset_ref || null;
  const geometryKey = geometryRef ? assetRefKey(geometryRef) : null;
  const current = tab.companionState.modelPartsInspection;
  if (!geometryKey) {
    tab.companionState.modelPartsInspection = {
      geometryKey: null,
      status: "error",
      parts: [],
      message: draft.geometryId
        ? `Brick geometry ${draft.geometryId} is unresolved.`
        : "Select a brick geometry before assigning part materials.",
    };
    return tab.companionState.modelPartsInspection;
  }
  if (current?.geometryKey === geometryKey) {
    return current;
  }
  const loading = {
    geometryKey,
    status: "loading",
    parts: [],
    message: null,
  };
  tab.companionState.modelPartsInspection = loading;
  loadAssetModelParts(geometryRef)
    .then((payload) => {
      const active = tab.companionState?.modelPartsInspection;
      if (active?.geometryKey !== geometryKey) {
        return;
      }
      tab.companionState.modelPartsInspection = {
        geometryKey,
        status: payload.status || "ready",
        parts: payload.parts || [],
        diagnostics: payload.diagnostics || [],
        message:
          payload.message ||
          payload.diagnostics?.[0]?.message ||
          (payload.status === "error" ? "Model part inspection failed." : null),
      };
      renderEditor();
    })
    .catch((error) => {
      const active = tab.companionState?.modelPartsInspection;
      if (active?.geometryKey !== geometryKey) {
        return;
      }
      tab.companionState.modelPartsInspection = {
        geometryKey,
        status: "error",
        parts: [],
        diagnostics: [{ severity: "error", message: error.message }],
        message: error.message,
      };
      renderEditor();
    });
  return loading;
}

function withMaterialAssignment(materials, partId, materialId, fallbackIndex) {
  const next = [...(materials || [])];
  if (!partId) {
    next[fallbackIndex] = {
      ...(next[fallbackIndex] || { partId: null }),
      materialId,
    };
    return next;
  }
  const index = next.findIndex((assignment) => assignment.partId === partId);
  if (index >= 0) {
    next[index] = {
      ...next[index],
      materialId,
    };
    return next;
  }
  next.push({ partId, materialId });
  return next;
}

function renderMaterialAssignmentPreview(tab, materialId) {
  const preview = makeElement("div", { className: "material-assignment-preview" });
  const material = materialPreviewForId(tab, materialId);
  preview.appendChild(renderMaterialSwatch(material.color, material.opacity));
  const hex = materialPreviewDisplayHex(material.color);
  if (Number.isFinite(Number(material.opacity))) {
    preview.title = `${hex}, ${Math.round(Number(material.opacity) * 100)}% opacity`;
  } else if (hex !== "-") {
    preview.title = hex;
  }
  return preview;
}

function renderEditableAssetReference(tab, options) {
  const wrapper = makeElement("div", {
    className: `editable-asset-reference accepts-${options.assetType}`,
  });
  const value = (options.value || "").trim();
  if (options.onClear && value) {
    wrapper.classList.add("can-clear");
  }
  const reference = assetReferenceDetail(
    tab,
    options.assetType,
    options.value,
  );
  wrapper.appendChild(
    createIcon(assetIconName(options.assetType), "editable-asset-reference-icon"),
  );
  const label = makeElement("span", {
    className: `editable-asset-reference-value${
      value ? "" : " placeholder"
    }${reference?.resolved === false ? " unresolved" : ""}`,
    text: value || options.placeholder || `Select ${titleCase(options.assetType)}`,
  });
  wrapper.appendChild(label);

  const picker = renderEditableAssetReferencePicker(tab, options);
  const editButton = makeIconButton("pencil", "Replace asset reference");
  editButton.addEventListener("click", (event) => {
    event.stopPropagation();
    const isHidden = picker.hidden;
    closeAssetReferencePickers();
    picker.hidden = !isHidden;
    if (!picker.hidden) {
      const selected = picker.querySelector(".asset-reference-picker-option.selected");
      const first = picker.querySelector(".asset-reference-picker-option");
      (selected || first || picker).focus();
    }
  });
  wrapper.appendChild(editButton);

  const openButton = makeIconButton("open-in-tab", "Open asset");
  openButton.disabled = !reference || reference.resolved === false;
  if (!openButton.disabled) {
    openButton.addEventListener("click", () =>
      openReferenceItem(reference).catch(showError),
    );
  }
  wrapper.appendChild(openButton);

  if (options.onClear && value) {
    const clearButton = makeIconButton("close-tab", "Clear asset reference");
    clearButton.addEventListener("click", options.onClear);
    wrapper.appendChild(clearButton);
  }
  wrapper.appendChild(picker);
  setupAssetDropTarget(
    wrapper,
    [options.assetType],
    (payload) => {
      options.onChange(payload.asset_id, payload);
    },
    { stopPropagation: true },
  );
  return wrapper;
}

function makeAssetReferenceAlignedActions(...buttons) {
  const wrapper = makeElement("div", {
    className: "asset-reference-aligned-actions",
  });
  for (const button of buttons) {
    wrapper.appendChild(button);
  }
  return wrapper;
}

function renderEditableAssetReferencePicker(tab, options) {
  const picker = makeElement("div", {
    className: "asset-reference-picker",
  });
  picker.hidden = true;
  picker.tabIndex = -1;
  picker.addEventListener("click", (event) => event.stopPropagation());
  picker.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      picker.hidden = true;
    }
  });
  const assets = options.assets || knownAssetsOfType(options.assetType, tab.asset.owner_id);
  if (assets.length === 0) {
    picker.appendChild(
      makeElement("p", {
        className: "asset-reference-picker-empty",
        text: `No ${titleCase(options.assetType)} assets found.`,
      }),
    );
    return picker;
  }
  for (const asset of assets) {
    const button = makeElement("button", {
      className: `asset-reference-picker-option${
        asset.asset_id === options.value ? " selected" : ""
      }`,
    });
    button.type = "button";
    button.appendChild(
      createIcon(assetIconName(options.assetType), "asset-reference-picker-icon"),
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
      picker.hidden = true;
      if (asset.asset_id !== options.value) {
        options.onChange(asset.asset_id, asset);
      }
    });
    picker.appendChild(button);
  }
  return picker;
}

function closeAssetReferencePickers() {
  document
    .querySelectorAll(".asset-reference-picker:not([hidden])")
    .forEach((picker) => {
      picker.hidden = true;
    });
}

function renderSetInventoryPreviewPane(tab) {
  const draft = setDraft(tab);
  const pane = makeElement("div", { className: "set-inventory-preview-pane" });
  const totalCount = draft.bricks.reduce(
    (total, brick) => total + normalizedSetBrickCountNumber(brick.count),
    0,
  );
  const summary = makeElement("div", { className: "set-inventory-summary" });
  summary.appendChild(
    renderSetInventoryStat("Entries", String(draft.bricks.length)),
  );
  summary.appendChild(renderSetInventoryStat("Total bricks", String(totalCount)));
  pane.appendChild(summary);

  const list = makeElement("div", { className: "set-inventory-list" });
  if (draft.bricks.length === 0) {
    list.appendChild(
      makeElement("p", { className: "status-line", text: "Set has no bricks." }),
    );
  }
  for (const brick of draft.bricks) {
    list.appendChild(renderSetInventoryItem(tab, brick));
  }
  pane.appendChild(list);
  return pane;
}

function renderSetInventoryStat(label, value) {
  const stat = makeElement("div", { className: "set-inventory-stat" });
  stat.appendChild(makeElement("span", { text: label }));
  stat.appendChild(makeElement("strong", { text: value }));
  return stat;
}

function renderSetInventoryItem(tab, brick) {
  const item = makeElement("div", {
    className: `set-inventory-item${
      assetReferenceDetail(tab, "materialized-brick", brick.materializedBrickId)
        ?.resolved === false
        ? " unresolved"
        : ""
    }`,
  });
  item.appendChild(createIcon("materialized-brick", "set-inventory-item-icon"));
  const text = makeElement("div", { className: "set-inventory-item-text" });
  text.appendChild(
    makeElement("strong", {
      text: brick.alias || "-",
      title: brick.alias || "-",
    }),
  );
  text.appendChild(
    makeElement("span", {
      text: brick.materializedBrickId || "Missing materialized brick",
      title: brick.materializedBrickId || "Missing materialized brick",
    }),
  );
  item.appendChild(text);
  item.appendChild(
    makeElement("span", {
      className: "set-inventory-count",
      text: `x${brick.count || "0"}`,
    }),
  );
  return item;
}

function setDraft(tab) {
  const pending = pendingStructuredDraft(tab, "set");
  if (pending) {
    return normalizedSetDraft(pending, tab);
  }
  return normalizedSetDraft(assetDetailData(tab) || {}, tab);
}

function parseSetSource(content) {
  const parsed = parseSimpleYamlDocument(content);
  return {
    id: parsed.id,
    slug: parsed.slug,
    description: parsed.description,
    tags: parsed.tags,
    bricks: Array.isArray(parsed.bricks) ? parsed.bricks : [],
  };
}

function normalizedSetDraft(draft = {}, tab = null) {
  return {
    id: String(draft.id || tab?.asset?.asset_id || ""),
    slug: String(draft.slug || ""),
    description:
      draft.description === null || draft.description === undefined
        ? ""
        : String(draft.description),
    tags: Array.isArray(draft.tags)
      ? draft.tags.map((tag) => String(tag)).filter(Boolean)
      : [],
    bricks: Array.isArray(draft.bricks)
      ? draft.bricks.map(normalizedSetBrickDraft)
      : [],
  };
}

function normalizedSetBrickDraft(brick = {}) {
  return {
    alias: String(brick.alias || ""),
    materializedBrickId: String(
      brick.materializedBrickId || brick.materialized_brick_id || "",
    ),
    count:
      brick.count === "" || brick.count === null || brick.count === undefined
        ? ""
        : String(brick.count),
  };
}

function cloneSetDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedSetDraft(draft)));
}

function setSourceWithDraft(draft) {
  const normalized = normalizedSetDraft(draft);
  const lines = [
    `id: ${formatYamlScalar(normalized.id)}`,
    `slug: ${formatYamlScalar(normalized.slug)}`,
  ];
  if (normalized.description.trim()) {
    lines.push(`description: ${formatYamlQuotedScalar(normalized.description)}`);
  }
  if (normalized.tags.length > 0) {
    lines.push("tags:");
    for (const tag of normalized.tags) {
      lines.push(`  - ${formatYamlScalar(tag)}`);
    }
  }
  if (normalized.bricks.length === 0) {
    lines.push("bricks: []");
  } else {
    lines.push("bricks:");
    for (const brick of normalized.bricks) {
      lines.push(`  - alias: ${formatYamlScalar(brick.alias)}`);
      lines.push(
        `    materialized_brick_id: ${formatYamlScalar(
          brick.materializedBrickId,
        )}`,
      );
      lines.push(`    count: ${formatYamlNumberScalar(brick.count)}`);
    }
  }
  return `${lines.join("\n")}\n`;
}

function setSourceObject(draft) {
  const normalized = normalizedSetDraft(draft);
  return {
    id: normalized.id,
    slug: normalized.slug,
    description: nullableTextValue(normalized.description),
    tags: normalized.tags,
    bricks: normalized.bricks.map((brick) => ({
      alias: brick.alias,
      materialized_brick_id: brick.materializedBrickId,
      count: normalizedSetBrickCountNumber(brick.count),
    })),
  };
}

function setDetailDataFromDraft(tab, draft) {
  const normalized = normalizedSetDraft(draft, tab);
  return {
    id: normalized.id,
    slug: normalized.slug,
    description: nullableTextValue(normalized.description),
    tags: normalized.tags,
    bricks: normalized.bricks.map((brick) => ({
      alias: brick.alias,
      materialized_brick: assetReferenceDetail(
        tab,
        "materialized-brick",
        brick.materializedBrickId,
      ),
      count: normalizedSetBrickCountNumber(brick.count),
    })),
  };
}

function setBrickAliases(draft) {
  return (draft.bricks || []).map((brick) => String(brick.alias || "").trim());
}

function setBrickHasErrors(brick, aliases) {
  return setBrickErrors(brick, aliases).length > 0;
}

function setBrickErrors(brick, aliases) {
  const errors = [];
  const alias = String(brick.alias || "").trim();
  if (!alias) {
    errors.push("Alias is required.");
  } else if (aliases.filter((candidate) => candidate === alias).length > 1) {
    errors.push("Alias must be unique.");
  }
  if (!String(brick.materializedBrickId || "").trim()) {
    errors.push("Materialized brick is required.");
  }
  if (normalizedSetBrickCountNumber(brick.count) < 1) {
    errors.push("Count must be positive.");
  }
  return errors;
}

function normalizedSetBrickCountNumber(value) {
  const parsed = Number.parseInt(String(value ?? ""), 10);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : 0;
}

function setBrickAliasBase(materializedBrickId) {
  const base = String(materializedBrickId || "brick")
    .trim()
    .toLowerCase()
    .replaceAll(/[^a-z0-9_-]+/g, "-")
    .replaceAll(/^-+|-+$/g, "");
  return base || "brick";
}

function uniqueCopiedName(baseName, existingNames, fallbackName = "item") {
  const base = String(baseName || fallbackName).trim() || fallbackName;
  const copyBase = `${base}-copy`;
  const existing = new Set(
    (existingNames || []).map((name) => String(name || "").trim()),
  );
  if (!existing.has(copyBase)) {
    return copyBase;
  }
  let suffix = 2;
  while (existing.has(`${copyBase}-${suffix}`)) {
    suffix += 1;
  }
  return `${copyBase}-${suffix}`;
}

function uniqueSetBrickAlias(base, aliases) {
  const normalizedBase = setBrickAliasBase(base);
  const existing = new Set(aliases.map((alias) => String(alias || "").trim()));
  if (!existing.has(normalizedBase)) {
    return normalizedBase;
  }
  let suffix = 2;
  while (existing.has(`${normalizedBase}-${suffix}`)) {
    suffix += 1;
  }
  return `${normalizedBase}-${suffix}`;
}

function uniqueSetBrickCopyAlias(base, aliases) {
  return uniqueCopiedName(setBrickAliasBase(base), aliases, "brick");
}

function materialDraft(tab) {
  const pending = pendingStructuredDraft(tab, "material");
  if (pending) {
    return cloneMaterialDraft(pending);
  }
  return materialFallbackDraft(tab);
}

function materialFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return normalizedMaterialDraft({
    type: data.type || "",
    color: data.color || "#FFFFFF",
    opacity: data.opacity,
    metallic: data.metallic,
    roughness: data.roughness,
    vendorInfo: {
      vendorName: data.vendor_info?.vendor_name || "",
      vendorMaterialId: data.vendor_info?.vendor_material_id || "",
      vendorMaterialName: data.vendor_info?.vendor_material_name || "",
    },
  });
}

function parseMaterialSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  const result = {
    type: rootYamlScalarValue(lines, "type"),
    color: null,
    opacity: null,
    metallic: null,
    roughness: null,
    vendorInfo: null,
  };
  const vendorBlock = rootYamlBlock(lines, "vendor_info");
  if (vendorBlock) {
    const fields = parseIndentedScalarBlock(
      lines.slice(vendorBlock.start + 1, vendorBlock.end),
    );
    result.vendorInfo = {
      vendorName: parseYamlNullableScalar(fields.vendor_name),
      vendorMaterialId: parseYamlNullableScalar(fields.vendor_material_id),
      vendorMaterialName: parseYamlNullableScalar(fields.vendor_material_name),
    };
  }
  const representationBlock = rootYamlBlock(lines, "representation");
  if (representationBlock) {
    const fields = parseIndentedScalarBlock(
      lines.slice(representationBlock.start + 1, representationBlock.end),
    );
    result.color = parseYamlNullableScalar(fields.color);
    result.opacity = parseYamlNullableScalar(fields.opacity);
    result.metallic = parseYamlNullableScalar(fields.metallic);
    result.roughness = parseYamlNullableScalar(fields.roughness);
  }
  return result;
}

function parseIndentedScalarBlock(lines) {
  const fields = {};
  for (const line of lines) {
    const match = line.match(/^\s+([A-Za-z_][A-Za-z0-9_-]*):\s*(.*?)\s*$/);
    if (match) {
      fields[match[1]] = match[2];
    }
  }
  return fields;
}

function parseYamlNullableScalar(value) {
  if (value === null || value === undefined) {
    return null;
  }
  const parsed = parseYamlScalar(value);
  return parsed === "null" ? "" : parsed;
}

function updateMaterialDraft(tab, updater, status, options = {}) {
  const next = cloneMaterialDraft(materialDraft(tab));
  updater(next);
  applyMaterialDraft(tab, next, status, options);
}

function applyMaterialDraft(tab, draft, status, options = {}) {
  const normalized = normalizedMaterialDraft(draft);
  applyStructuredAssetDraft(
    tab,
    materialSourceObject(normalized),
    materialDetailDataFromDraft(normalized),
    status,
    { ...options, draftKey: "material", normalizedDraft: normalized },
  );
  refreshMaterialPreviewSummaries(tab);
}

function refreshMaterialPreviewSummaries(tab) {
  document
    .querySelectorAll(
      `[data-material-preview-summary-tab-id="${CSS.escape(tab.tabId)}"]`,
    )
    .forEach((element) => {
      element.replaceWith(renderMaterialPreviewSummary(tab));
    });
}

function normalizedMaterialDraft(draft) {
  return {
    type: draft.type || "",
    color: normalizeRgbHexColor(draft.color) || "#FFFFFF",
    opacity: normalizeMaterialOpacity(draft.opacity),
    metallic: normalizeMaterialCoefficient(draft.metallic, 0),
    roughness: normalizeMaterialCoefficient(draft.roughness, 0.65),
    vendorInfo: {
      vendorName: draft.vendorInfo?.vendorName || "",
      vendorMaterialId: draft.vendorInfo?.vendorMaterialId || "",
      vendorMaterialName: draft.vendorInfo?.vendorMaterialName || "",
    },
  };
}

function normalizeMaterialOpacity(value) {
  const parsed = Number.parseFloat(String(value ?? ""));
  if (!Number.isFinite(parsed)) {
    return 1;
  }
  return Math.max(0, Math.min(1, parsed));
}

function normalizeMaterialCoefficient(value, fallback) {
  const parsed = Number.parseFloat(String(value ?? ""));
  if (!Number.isFinite(parsed)) {
    return fallback;
  }
  return Math.max(0, Math.min(1, parsed));
}

function materialOpacityToPercent(value) {
  return Math.round(normalizeMaterialOpacity(value) * 100);
}

function materialCoefficientToPercent(value, fallback) {
  return Math.round(normalizeMaterialCoefficient(value, fallback) * 100);
}

function normalizedOpacityPercent(value) {
  const parsed = Number.parseFloat(String(value ?? ""));
  if (!Number.isFinite(parsed)) {
    return 100;
  }
  return Math.max(0, Math.min(100, Math.round(parsed)));
}

function opacityPercentToMaterialValue(percent) {
  return normalizedOpacityPercent(percent) / 100;
}

function coefficientPercentToMaterialValue(percent) {
  return normalizedOpacityPercent(percent) / 100;
}

function formatMaterialOpacity(value) {
  const normalized = normalizeMaterialOpacity(value);
  return String(Number(normalized.toFixed(4)));
}

function formatMaterialCoefficient(value, fallback) {
  const normalized = normalizeMaterialCoefficient(value, fallback);
  return String(Number(normalized.toFixed(4)));
}

function cloneMaterialDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedMaterialDraft(draft)));
}

function materialSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const normalized = normalizedMaterialDraft(draft);
  replaceOrInsertRootScalar(lines, "type", normalized.type, "id");
  replaceOrInsertRootBlock(
    lines,
    "vendor_info",
    serializeMaterialVendorInfoBlock(normalized),
    "type",
  );
  replaceOrInsertRootBlock(
    lines,
    "representation",
    serializeMaterialRepresentationBlock(normalized),
    "vendor_info",
  );
  return `${lines.join("\n")}\n`;
}

function serializeMaterialVendorInfoBlock(draft) {
  const vendorInfo = normalizedMaterialDraft(draft).vendorInfo;
  return [
    "vendor_info:",
    `  vendor_name: ${formatYamlNullableScalar(vendorInfo.vendorName)}`,
    `  vendor_material_id: ${formatYamlNullableScalar(vendorInfo.vendorMaterialId)}`,
    `  vendor_material_name: ${formatYamlNullableScalar(vendorInfo.vendorMaterialName)}`,
  ];
}

function serializeMaterialRepresentationBlock(draft) {
  const normalized = normalizedMaterialDraft(draft);
  return [
    "representation:",
    `  color: ${formatYamlQuotedScalar(normalized.color)}`,
    `  opacity: ${formatMaterialOpacity(normalized.opacity)}`,
    `  metallic: ${formatMaterialCoefficient(normalized.metallic, 0)}`,
    `  roughness: ${formatMaterialCoefficient(normalized.roughness, 0.65)}`,
  ];
}

function materialSourceObject(draft) {
  const normalized = normalizedMaterialDraft(draft);
  return {
    type: normalized.type,
    vendor_info: materialDetailDataFromDraft(normalized).vendor_info,
    representation: {
      color: normalized.color,
      opacity: normalized.opacity,
      metallic: normalized.metallic,
      roughness: normalized.roughness,
    },
  };
}

function materialDetailDataFromDraft(draft) {
  const normalized = normalizedMaterialDraft(draft);
  return {
    type: normalized.type,
    color: normalized.color,
    opacity: normalized.opacity,
    metallic: normalized.metallic,
    roughness: normalized.roughness,
    vendor_info: {
      vendor_name: nullableTextValue(normalized.vendorInfo.vendorName),
      vendor_material_id: nullableTextValue(normalized.vendorInfo.vendorMaterialId),
      vendor_material_name: nullableTextValue(normalized.vendorInfo.vendorMaterialName),
    },
  };
}

function variableDraft(tab) {
  const pending = pendingStructuredDraft(tab, "variable-definition");
  if (pending) {
    return normalizedVariableDraft(pending);
  }
  return variableFallbackDraft(tab);
}

function variableFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return normalizedVariableDraft({
    value: data.formula || data.preview?.formula || "",
  });
}

function parseVariableSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  return {
    value: rootYamlScalarValue(lines, "value"),
  };
}

function applyVariableDraft(tab, draft, status, options = {}) {
  const normalized = normalizedVariableDraft(draft);
  applyStructuredAssetDraft(
    tab,
    variableSourceObject(normalized),
    variableDetailDataFromDraft(normalized),
    status,
    { ...options, draftKey: "variable-definition", normalizedDraft: normalized },
  );
  if (options.rerender !== false) {
    captureEditorLeftScroll(tab);
  }
}

function normalizedVariableDraft(draft) {
  return {
    value: draft.value || "",
  };
}

function variableSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  replaceOrInsertRootScalarWithFormatter(
    lines,
    "value",
    normalizedVariableDraft(draft).value,
    "id",
    formatYamlFormulaScalar,
  );
  return `${lines.join("\n")}\n`;
}

function variableSourceObject(draft) {
  return {
    value: normalizedVariableDraft(draft).value,
  };
}

function variableDetailDataFromDraft(draft) {
  const normalized = normalizedVariableDraft(draft);
  return {
    formula: normalized.value,
    preview: {
      formula: normalized.value,
      value: null,
      unit: null,
      formatted_value: null,
      error: null,
    },
  };
}

function documentExportProfileDraft(tab) {
  const pending = pendingStructuredDraft(tab, "document-export-profile");
  if (pending) {
    return cloneDocumentExportProfileDraft(pending);
  }
  return documentExportProfileFallbackDraft(tab);
}

function documentExportProfileFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return normalizedDocumentExportProfileDraft({
    format: data.format || "pdf",
    description: data.description || "",
    conformance: data.conformance || "standard",
    outputIntent: documentExportOutputIntentFromDetail(data.output_intent),
  });
}

function parseDocumentExportProfileSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  const result = {
    format: rootYamlScalarValue(lines, "format"),
    description: rootYamlScalarValue(lines, "description"),
    conformance: rootYamlScalarValue(lines, "conformance"),
    outputIntent: null,
  };
  const outputIntentBlock = rootYamlBlock(lines, "output-intent");
  if (outputIntentBlock) {
    const fields = parseIndentedScalarBlock(
      lines.slice(outputIntentBlock.start + 1, outputIntentBlock.end),
    );
    const hasIccProfile = Object.hasOwn(fields, "icc-profile");
    const registered = parseYamlNullableScalar(fields.registered);
    const iccProfile = parseYamlNullableScalar(fields["icc-profile"]);
    result.outputIntent = normalizedDocumentExportOutputIntent({
      source: hasIccProfile ? "icc-profile" : "registered",
      registered: registered ?? "",
      iccProfile: iccProfile ?? "",
    });
  }
  return result;
}

function documentExportOutputIntentFromDetail(outputIntent) {
  if (!outputIntent) {
    return defaultDocumentExportOutputIntent();
  }
  const hasIccProfile =
    outputIntent.icc_profile !== undefined && outputIntent.icc_profile !== null;
  return normalizedDocumentExportOutputIntent({
    source: hasIccProfile ? "icc-profile" : "registered",
    registered: outputIntent.registered || "",
    iccProfile: outputIntent.icc_profile || "",
  });
}

function defaultDocumentExportOutputIntent() {
  return {
    source: "registered",
    registered: "FOGRA27",
    iccProfile: "",
  };
}

function normalizedDocumentExportProfileDraft(draft = {}) {
  return {
    format: "pdf",
    description: String(draft.description ?? ""),
    conformance: normalizeDocumentExportConformance(draft.conformance),
    outputIntent: normalizedDocumentExportOutputIntent(draft.outputIntent),
  };
}

function normalizedDocumentExportOutputIntent(outputIntent = {}) {
  const source =
    outputIntent.source === "icc-profile" ? "icc-profile" : "registered";
  return {
    source,
    registered:
      outputIntent.registered === undefined
        ? "FOGRA27"
        : String(outputIntent.registered ?? ""),
    iccProfile:
      outputIntent.iccProfile === undefined
        ? ""
        : String(outputIntent.iccProfile ?? ""),
  };
}

function normalizeDocumentExportConformance(value) {
  return value === "pdf-x-1a-2003" ? "pdf-x-1a-2003" : "standard";
}

function cloneDocumentExportProfileDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedDocumentExportProfileDraft(draft)));
}

function updateDocumentExportProfileDraft(tab, updater, status, options = {}) {
  const next = cloneDocumentExportProfileDraft(documentExportProfileDraft(tab));
  updater(next);
  applyDocumentExportProfileDraft(tab, next, status, options);
}

function applyDocumentExportProfileDraft(tab, draft, status, options = {}) {
  const normalized = normalizedDocumentExportProfileDraft(draft);
  applyStructuredAssetDraft(
    tab,
    documentExportProfileSourceObject(normalized),
    documentExportProfileDetailDataFromDraft(normalized),
    status,
    {
      ...options,
      draftKey: "document-export-profile",
      normalizedDraft: normalized,
    },
  );
}

function documentExportProfileSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const normalized = normalizedDocumentExportProfileDraft(draft);
  replaceOrInsertRootScalarAfterAny(
    lines,
    "format",
    normalized.format,
    ["tags", "id"],
  );
  if (nullableTextValue(normalized.description)) {
    replaceOrInsertRootScalarWithFormatterAfterAny(
      lines,
      "description",
      normalized.description,
      ["format"],
      formatYamlQuotedScalar,
    );
  } else {
    removeRootYamlNode(lines, "description");
  }
  if (normalized.conformance === "pdf-x-1a-2003") {
    replaceOrInsertRootScalarAfterAny(
      lines,
      "conformance",
      normalized.conformance,
      ["description", "format"],
    );
    replaceOrInsertRootBlockAfterAny(
      lines,
      "output-intent",
      serializeDocumentExportOutputIntentBlock(normalized.outputIntent),
      ["conformance"],
    );
  } else {
    removeRootYamlNode(lines, "conformance");
    removeRootYamlNode(lines, "output-intent");
  }
  return `${lines.join("\n")}\n`;
}

function serializeDocumentExportOutputIntentBlock(outputIntent) {
  const normalized = normalizedDocumentExportOutputIntent(outputIntent);
  if (normalized.source === "icc-profile") {
    return [
      "output-intent:",
      `  icc-profile: ${formatYamlQuotedScalar(normalized.iccProfile)}`,
    ];
  }
  return [
    "output-intent:",
    `  registered: ${formatYamlScalar(normalized.registered)}`,
  ];
}

function documentExportProfileSourceObject(draft) {
  const normalized = normalizedDocumentExportProfileDraft(draft);
  const data = {
    format: normalized.format,
    description: nullableTextValue(normalized.description),
  };
  if (normalized.conformance === "pdf-x-1a-2003") {
    data.conformance = normalized.conformance;
    data["output-intent"] = documentExportOutputIntentDetailFromDraft(
      normalized.outputIntent,
    );
  }
  return data;
}

function documentExportProfileDetailDataFromDraft(draft) {
  const normalized = normalizedDocumentExportProfileDraft(draft);
  return {
    format: normalized.format,
    description: nullableTextValue(normalized.description),
    conformance: normalized.conformance,
    output_intent:
      normalized.conformance === "pdf-x-1a-2003"
        ? documentExportOutputIntentDetailFromDraft(normalized.outputIntent)
        : null,
  };
}

function documentExportOutputIntentDetailFromDraft(outputIntent) {
  const normalized = normalizedDocumentExportOutputIntent(outputIntent);
  if (normalized.source === "icc-profile") {
    return {
      registered: null,
      icc_profile: nullableTextValue(normalized.iccProfile),
    };
  }
  return {
    registered: nullableTextValue(normalized.registered),
    icc_profile: null,
  };
}

function videoExportProfileDraft(tab) {
  const pending = pendingStructuredDraft(tab, "video-export-profile");
  if (pending) {
    return cloneVideoExportProfileDraft(pending);
  }
  const cached = tab.companionState?.videoExportProfileDraft;
  if (cached?.content === tab.content) {
    return cloneVideoExportProfileDraft(cached.draft);
  }
  const data = assetDetailData(tab) || {};
  const draft = normalizeVideoExportProfileDraft({
    id: tab.asset?.asset_id || data.id || "video-profile",
    description: data.description ?? "",
    tags: data.tags || tab.asset?.tags || [],
    frameSize: videoFrameSizeDraftFromYaml(data.frame_size),
    frameRate: data.frame_rate ?? "30",
    container: data.container ?? "mp4",
    codec: data.codec ?? "h264",
    bitrate: data.bitrate ?? "",
    pixelFormat: data.pixel_format ?? "",
  });
  tab.companionState ||= {};
  tab.companionState.videoExportProfileDraft = {
    content: tab.content,
    draft: cloneVideoExportProfileDraft(draft),
  };
  return draft;
}

function normalizeVideoExportProfileDraft(draft = {}) {
  return {
    id: draft.id || "",
    description: String(draft.description ?? ""),
    tags: Array.isArray(draft.tags) ? draft.tags : [],
    frameSize: normalizeVideoFrameSizeDraft(draft.frameSize),
    frameRate: String(draft.frameRate ?? "30"),
    container: String(draft.container || "mp4"),
    codec: String(draft.codec || "h264"),
    bitrate: String(draft.bitrate ?? ""),
    pixelFormat: String(draft.pixelFormat ?? ""),
  };
}

function cloneVideoExportProfileDraft(draft) {
  return JSON.parse(JSON.stringify(normalizeVideoExportProfileDraft(draft)));
}

function updateVideoExportProfileDraft(tab, updater, status, options = {}) {
  const next = cloneVideoExportProfileDraft(videoExportProfileDraft(tab));
  updater(next);
  applyVideoExportProfileDraft(tab, next, status, options);
}

function applyVideoExportProfileDraft(tab, draft, status, options = {}) {
  const normalized = normalizeVideoExportProfileDraft(draft);
  applyStructuredAssetDraft(
    tab,
    videoExportProfileSourceObject(normalized),
    videoExportProfileDetailDataFromDraft(normalized),
    status,
    { ...options, draftKey: "video-export-profile", normalizedDraft: normalized },
  );
}

function videoExportProfileSourceWithDraft(draft) {
  return `${serializeSimpleYamlDocument(videoExportProfileSourceObject(draft)).join("\n")}\n`;
}

function videoExportProfileSourceObject(draft) {
  const normalized = normalizeVideoExportProfileDraft(draft);
  return {
    id: normalized.id,
    description: nullableTextValue(normalized.description) || undefined,
    frame_size: videoFrameSizeSourceObject(normalized.frameSize),
    frame_rate: numberValue(normalized.frameRate, 30),
    container: normalized.container,
    codec: normalized.codec,
    bitrate: nullableTextValue(normalized.bitrate) || undefined,
    pixel_format: nullableTextValue(normalized.pixelFormat) || undefined,
    tags: normalized.tags,
  };
}

function videoExportProfileDetailDataFromDraft(draft) {
  const normalized = normalizeVideoExportProfileDraft(draft);
  return {
    id: normalized.id,
    description: nullableTextValue(normalized.description),
    tags: normalized.tags,
    frame_size: videoFrameSizeDetailFromDraft(normalized.frameSize),
    frame_rate: numberValue(normalized.frameRate, 30),
    container: normalized.container,
    codec: normalized.codec,
    bitrate: nullableTextValue(normalized.bitrate),
    pixel_format: nullableTextValue(normalized.pixelFormat),
  };
}

function videoFrameSizeDraftFromYaml(value = {}) {
  if (!value) {
    return defaultVideoFrameSizeDraft();
  }
  return normalizeVideoFrameSizeDraft({
    type: String(value.type || "").replace("-video-frame-size", ""),
    heightPx: value.height_px ?? value.heightPx,
    widthPx: value.width_px ?? value.widthPx,
  });
}

function normalizeVideoFrameSizeDraft(value = {}) {
  const type = ["height", "width", "fixed"].includes(value?.type)
    ? value.type
    : "height";
  return {
    type,
    heightPx: String(value?.heightPx ?? "1080"),
    widthPx: String(value?.widthPx ?? "1920"),
  };
}

function defaultVideoFrameSizeDraft(type = "height", previous = {}) {
  return normalizeVideoFrameSizeDraft({
    type,
    heightPx: previous.heightPx || "1080",
    widthPx: previous.widthPx || "1920",
  });
}

function videoFrameSizeSourceObject(value) {
  const normalized = normalizeVideoFrameSizeDraft(value);
  if (normalized.type === "width") {
    return {
      type: "width",
      width_px: positiveIntegerValue(normalized.widthPx, 1920),
    };
  }
  if (normalized.type === "fixed") {
    return {
      type: "fixed",
      width_px: positiveIntegerValue(normalized.widthPx, 1920),
      height_px: positiveIntegerValue(normalized.heightPx, 1080),
    };
  }
  return {
    type: "height",
    height_px: positiveIntegerValue(normalized.heightPx, 1080),
  };
}

function videoFrameSizeDetailFromDraft(value) {
  const source = videoFrameSizeSourceObject(value);
  return {
    type: `${source.type}-video-frame-size`,
    ...source,
  };
}

function manualAnimationStyleDraft(tab) {
  const pending = pendingStructuredDraft(tab, "manual-animation-style");
  if (pending) {
    return cloneManualAnimationStyleDraft(pending);
  }
  const cached = tab.companionState?.manualAnimationStyleDraft;
  if (cached?.content === tab.content) {
    return cloneManualAnimationStyleDraft(cached.draft);
  }
  const data = assetDetailData(tab) || {};
  const draft = normalizeManualAnimationStyleDraft({
    id: tab.asset?.asset_id || data.id || "animation-style",
    description: data.description ?? "",
    tags: data.tags || tab.asset?.tags || [],
    manualStyleId:
      data.manual_style?.asset_id || data.manual_style || data.manual_style_id || "",
    connections: videoConnectionStylesFromYaml(data.connections),
    subassemblyRotation: videoSubassemblyRotationFromYaml(
      data.subassembly_rotation,
    ),
    bufferPopup: videoBufferPopupFromYaml(data.buffer_popup),
    overlayText: videoOverlayTextFromYaml(data.overlay_text),
    camera: videoCameraFromYaml(data.camera),
    tagOverrides: manualAnimationTagOverridesFromYaml(data.tag_overrides),
  });
  tab.companionState ||= {};
  tab.companionState.manualAnimationStyleDraft = {
    content: tab.content,
    draft: cloneManualAnimationStyleDraft(draft),
  };
  return draft;
}

function normalizeManualAnimationStyleDraft(draft = {}) {
  return {
    id: draft.id || "",
    description: String(draft.description ?? ""),
    tags: Array.isArray(draft.tags) ? draft.tags : [],
    manualStyleId: String(draft.manualStyleId || ""),
    connections: normalizeVideoConnectionStylesDraft(draft.connections),
    subassemblyRotation: normalizeVideoSubassemblyRotationDraft(
      draft.subassemblyRotation,
    ),
    bufferPopup: normalizeVideoBufferPopupDraft(draft.bufferPopup),
    overlayText: normalizeVideoOverlayTextDraft(draft.overlayText),
    camera: normalizeVideoCameraDraft(draft.camera),
    tagOverrides: Array.isArray(draft.tagOverrides)
      ? draft.tagOverrides.map((item) => normalizeManualAnimationTagOverrideDraft(item))
      : [],
  };
}

function cloneManualAnimationStyleDraft(draft) {
  return JSON.parse(JSON.stringify(normalizeManualAnimationStyleDraft(draft)));
}

function updateManualAnimationStyleDraft(tab, updater, status, options = {}) {
  const next = cloneManualAnimationStyleDraft(manualAnimationStyleDraft(tab));
  updater(next);
  applyManualAnimationStyleDraft(tab, next, status, options);
}

function applyManualAnimationStyleDraft(tab, draft, status, options = {}) {
  const normalized = normalizeManualAnimationStyleDraft(draft);
  applyStructuredAssetDraft(
    tab,
    manualAnimationStyleSourceObject(normalized),
    manualAnimationStyleDetailDataFromDraft(tab, normalized),
    status,
    {
      ...options,
      draftKey: "manual-animation-style",
      normalizedDraft: normalized,
    },
  );
}

function manualAnimationStyleSourceWithDraft(draft) {
  return `${serializeSimpleYamlDocument(manualAnimationStyleSourceObject(draft)).join("\n")}\n`;
}

function manualAnimationStyleSourceObject(draft) {
  const normalized = normalizeManualAnimationStyleDraft(draft);
  return {
    id: normalized.id,
    description: nullableTextValue(normalized.description) || undefined,
    manual_style: nullableTextValue(normalized.manualStyleId) || undefined,
    connections: videoConnectionStylesSourceObject(normalized.connections),
    subassembly_rotation: videoSubassemblyRotationSourceObject(
      normalized.subassemblyRotation,
    ),
    buffer_popup: videoBufferPopupSourceObject(normalized.bufferPopup),
    overlay_text: videoOverlayTextSourceObject(normalized.overlayText),
    camera: videoCameraSourceObject(normalized.camera),
    tag_overrides:
      normalized.tagOverrides.length > 0
        ? manualAnimationTagOverridesSourceObject(normalized.tagOverrides)
        : undefined,
    tags: normalized.tags,
  };
}

function manualAnimationStyleDetailDataFromDraft(tab, draft) {
  const normalized = normalizeManualAnimationStyleDraft(draft);
  return {
    id: normalized.id,
    description: nullableTextValue(normalized.description),
    tags: normalized.tags,
    manual_style: normalized.manualStyleId
      ? assetReferenceDetail(tab, "manual-style", normalized.manualStyleId)
      : null,
    connections: videoConnectionStylesSourceObject(normalized.connections),
    subassembly_rotation: videoSubassemblyRotationSourceObject(
      normalized.subassemblyRotation,
    ),
    buffer_popup: videoBufferPopupSourceObject(normalized.bufferPopup),
    overlay_text: videoOverlayTextSourceObject(normalized.overlayText),
    camera: videoCameraSourceObject(normalized.camera),
    tag_overrides: manualAnimationTagOverridesSourceObject(
      normalized.tagOverrides,
    ),
  };
}

function videoConnectionStylesFromYaml(value = {}) {
  return normalizeVideoConnectionStylesDraft({
    direct: videoConnectionStyleFromYaml(value?.direct, "0.75", "static"),
    enacted: videoConnectionStyleFromYaml(value?.enacted, "1.2", "animated"),
  });
}

function videoConnectionStyleFromYaml(
  value = {},
  fallbackDuration = "0.75",
  fallbackMotion = "static",
) {
  return {
    timing: videoTimingFromYaml(value?.timing, fallbackDuration),
    motion: normalizeVideoConnectionMotion(value?.motion, fallbackMotion),
  };
}

function normalizeVideoConnectionStylesDraft(value = {}) {
  return {
    direct: normalizeVideoConnectionStyleDraft(value?.direct, "0.75", "static"),
    enacted: normalizeVideoConnectionStyleDraft(value?.enacted, "1.2", "animated"),
  };
}

function normalizeVideoConnectionStyleDraft(
  value = {},
  fallbackDuration = "0.75",
  fallbackMotion = "static",
) {
  return {
    timing: normalizeVideoAnimationTimingDraft(
      value?.timing,
      fallbackDuration,
    ),
    motion: normalizeVideoConnectionMotion(value?.motion, fallbackMotion),
  };
}

function defaultVideoConnectionStylesDraft() {
  return normalizeVideoConnectionStylesDraft({});
}

function videoConnectionStylesSourceObject(value) {
  const normalized = normalizeVideoConnectionStylesDraft(value);
  return {
    direct: videoConnectionStyleSourceObject(normalized.direct),
    enacted: videoConnectionStyleSourceObject(normalized.enacted),
  };
}

function videoConnectionStyleSourceObject(value) {
  const normalized = normalizeVideoConnectionStyleDraft(value);
  return {
    timing: videoTimingSourceObject(normalized.timing),
    motion: normalized.motion,
  };
}

function videoSubassemblyRotationFromYaml(value = {}) {
  return normalizeVideoSubassemblyRotationDraft({
    timing: videoTimingFromYaml(value?.timing, "0.75"),
    motion: normalizeVideoConnectionMotion(value?.motion, "animated"),
    pauseSeconds: value?.pause_seconds ?? "0",
  });
}

function normalizeVideoSubassemblyRotationDraft(value = {}) {
  return {
    ...normalizeVideoConnectionStyleDraft(value, "0.75", "animated"),
    pauseSeconds: String(value?.pauseSeconds ?? "0"),
  };
}

function defaultVideoSubassemblyRotationDraft() {
  return normalizeVideoSubassemblyRotationDraft({});
}

function videoSubassemblyRotationSourceObject(value) {
  const normalized = normalizeVideoSubassemblyRotationDraft(value);
  return {
    ...videoConnectionStyleSourceObject(normalized),
    pause_seconds: numberValue(normalized.pauseSeconds, 0),
  };
}

function normalizeVideoConnectionMotion(value, fallback = "static") {
  return ["static", "animated"].includes(value) ? value : fallback;
}

function videoTimingFromYaml(value = {}, fallbackDuration = "0.35") {
  return normalizeVideoAnimationTimingDraft({
    durationSeconds: value?.duration_seconds ?? fallbackDuration,
    easing: value?.easing || "ease-in-out",
  });
}

function normalizeVideoAnimationTimingDraft(value = {}, fallbackDuration = "0.35") {
  return {
    durationSeconds: String(value?.durationSeconds ?? fallbackDuration),
    easing: normalizeVideoEasing(value?.easing),
  };
}

function videoTimingSourceObject(value) {
  const normalized = normalizeVideoAnimationTimingDraft(value);
  return {
    duration_seconds: numberValue(normalized.durationSeconds, 0),
    easing: normalized.easing,
  };
}

function normalizeVideoEasing(value) {
  return ["linear", "ease-in", "ease-out", "ease-in-out"].includes(value)
    ? value
    : "ease-in-out";
}

function videoTransitionAnimationFromYaml(value = {}, fallbackDuration = "0.35") {
  return normalizeVideoTransitionAnimationDraft({
    enter: value?.enter || "fade",
    exit: value?.exit || "fade",
    timing: videoTimingFromYaml(value?.timing, fallbackDuration),
    slideDistancePercent: ratioToPercentString(
      value?.slide_distance_ratio,
      40 / 1080,
    ),
  });
}

function normalizeVideoTransitionAnimationDraft(value = {}) {
  return {
    enter: normalizeVideoTransitionKind(value?.enter, "fade"),
    exit: normalizeVideoTransitionKind(value?.exit, "fade"),
    timing: normalizeVideoAnimationTimingDraft(value?.timing),
    slideDistancePercent: String(value?.slideDistancePercent ?? "3.703704"),
  };
}

function videoTransitionAnimationSourceObject(value) {
  const normalized = normalizeVideoTransitionAnimationDraft(value);
  return {
    enter: normalized.enter,
    exit: normalized.exit,
    timing: videoTimingSourceObject(normalized.timing),
    slide_distance_ratio: percentValueToRatio(
      normalized.slideDistancePercent,
      40 / 1080,
    ),
  };
}

function normalizeVideoTransitionKind(value, fallback = "fade") {
  return ["cut", "dissolve", "fade", "slide"].includes(value) ? value : fallback;
}

function videoBufferPopupFromYaml(value = {}) {
  return normalizeVideoBufferPopupDraft({
    maxFrameRatio: value?.max_frame_ratio ?? "0.35",
    placement: videoFrameRelativeImagePlacementFromYaml(value?.placement, {
      anchor: "top-right",
      offsetXPercent: "-2.962963",
      offsetYPercent: "2.962963",
    }),
    animation: videoTransitionAnimationFromYaml(value?.animation, "0.25"),
    background: value?.background || null,
  });
}

function normalizeVideoBufferPopupDraft(value = {}) {
  return {
    maxFrameRatio: String(value?.maxFrameRatio ?? "0.35"),
    placement: normalizeVideoFrameRelativeImagePlacementDraft(value?.placement, {
      anchor: "top-right",
      offsetXPercent: "-2.962963",
      offsetYPercent: "2.962963",
    }),
    animation: normalizeVideoTransitionAnimationDraft(value?.animation),
    background: value?.background
      ? normalizeRgbaHexColor(value.background) || "#FFFFFFFF"
      : null,
  };
}

function defaultVideoBufferPopupDraft() {
  return normalizeVideoBufferPopupDraft({});
}

function videoBufferPopupSourceObject(value) {
  const normalized = normalizeVideoBufferPopupDraft(value);
  return {
    max_frame_ratio: numberValue(normalized.maxFrameRatio, 0.35),
    placement: videoFrameRelativeImagePlacementSourceObject(normalized.placement),
    animation: videoTransitionAnimationSourceObject(normalized.animation),
    background: normalized.background || undefined,
  };
}

function videoOverlayTextFromYaml(value = {}) {
  return normalizeVideoOverlayTextDraft({
    durationSeconds: value?.duration_seconds ?? "0",
    style: videoFrameRelativeTextStyleFromYaml(value?.style),
    placement: videoFrameRelativeTextPlacementFromYaml(
      value?.placement || { anchor: "center" },
    ),
    animation: videoTransitionAnimationFromYaml(value?.animation, "0.35"),
  });
}

function normalizeVideoOverlayTextDraft(value = {}) {
  return {
    durationSeconds: String(value?.durationSeconds ?? "0"),
    style: normalizeVideoFrameRelativeTextStyleDraft(value?.style),
    placement: normalizeVideoFrameRelativeTextPlacementDraft(
      value?.placement || { anchor: "center" },
    ),
    animation: normalizeVideoTransitionAnimationDraft(value?.animation),
  };
}

function defaultVideoOverlayTextDraft() {
  return normalizeVideoOverlayTextDraft({});
}

function videoOverlayTextSourceObject(value) {
  const normalized = normalizeVideoOverlayTextDraft(value);
  return {
    duration_seconds: numberValue(normalized.durationSeconds, 0),
    style: videoFrameRelativeTextStyleSourceObject(normalized.style),
    placement: videoFrameRelativeTextPlacementSourceObject(normalized.placement),
    animation: videoTransitionAnimationSourceObject(normalized.animation),
  };
}

function videoCameraFromYaml(value = {}) {
  return normalizeVideoCameraDraft({
    mode: value?.mode || "reposition",
    timing: videoTimingFromYaml(value?.timing, "0.6"),
    framing: videoCameraFramingFromYaml(value?.framing),
  });
}

function normalizeVideoCameraDraft(value = {}) {
  return {
    mode: ["cut", "dissolve", "reposition"].includes(value?.mode)
      ? value.mode
      : "reposition",
    timing: normalizeVideoAnimationTimingDraft(value?.timing, "0.6"),
    framing: normalizeVideoCameraFramingDraft(value?.framing),
  };
}

function defaultVideoCameraDraft() {
  return normalizeVideoCameraDraft({});
}

function videoCameraSourceObject(value) {
  const normalized = normalizeVideoCameraDraft(value);
  return {
    mode: normalized.mode,
    timing: videoTimingSourceObject(normalized.timing),
    framing: videoCameraFramingSourceObject(normalized.framing),
  };
}

function videoCameraFramingFromYaml(value = {}) {
  return normalizeVideoCameraFramingDraft({
    mode: value?.mode || "dynamic-step",
    keyTags: Array.isArray(value?.key_tags) ? value.key_tags : ["key_step"],
    marginRatio: value?.margin_ratio ?? "0.12",
    includeMotionExtents: value?.include_motion_extents ?? true,
    transition: videoCameraFramingTransitionFromYaml(value?.transition),
  });
}

function normalizeVideoCameraFramingDraft(value = {}) {
  return {
    mode: ["dynamic-step", "static-step", "key-step"].includes(value?.mode)
      ? value.mode
      : "dynamic-step",
    keyTags: Array.isArray(value?.keyTags) && value.keyTags.length > 0
      ? value.keyTags.map((item) => String(item)).filter(Boolean)
      : ["key_step"],
    marginRatio: String(value?.marginRatio ?? "0.12"),
    includeMotionExtents: value?.includeMotionExtents !== false,
    transition: normalizeVideoCameraFramingTransitionDraft(value?.transition),
  };
}

function defaultVideoCameraFramingDraft() {
  return normalizeVideoCameraFramingDraft({});
}

function videoCameraFramingSourceObject(value) {
  const normalized = normalizeVideoCameraFramingDraft(value);
  return {
    mode: normalized.mode,
    key_tags: normalized.keyTags,
    margin_ratio: numberValue(normalized.marginRatio, 0.12),
    include_motion_extents: normalized.includeMotionExtents,
    transition: videoCameraFramingTransitionSourceObject(normalized.transition),
  };
}

function videoCameraFramingTransitionFromYaml(value = {}) {
  return normalizeVideoCameraFramingTransitionDraft({
    mode: value?.mode || "cut",
    durationSeconds: value?.duration_seconds ?? "0",
    leadSeconds: value?.lead_seconds ?? "0",
  });
}

function normalizeVideoCameraFramingTransitionDraft(value = {}) {
  const mode = ["cut", "linear"].includes(value?.mode) ? value.mode : "cut";
  if (mode === "cut") {
    return {
      mode,
      durationSeconds: "0",
      leadSeconds: "0",
    };
  }
  return {
    mode,
    durationSeconds: String(value?.durationSeconds ?? "0"),
    leadSeconds: String(value?.leadSeconds ?? "0"),
  };
}

function defaultVideoCameraFramingTransitionDraft(mode = "cut", previous = {}) {
  return normalizeVideoCameraFramingTransitionDraft({
    mode,
    durationSeconds: previous.durationSeconds || "0",
    leadSeconds: previous.leadSeconds || "0",
  });
}

function videoCameraFramingTransitionSourceObject(value) {
  const normalized = normalizeVideoCameraFramingTransitionDraft(value);
  const result = { mode: normalized.mode };
  if (normalized.mode === "linear") {
    result.duration_seconds = numberValue(normalized.durationSeconds, 0);
    result.lead_seconds = numberValue(normalized.leadSeconds, 0);
  }
  return result;
}

function manualAnimationTagOverridesFromYaml(value = {}) {
  if (!value || typeof value !== "object") {
    return [];
  }
  return Object.entries(value).map(([tag, override]) =>
    normalizeManualAnimationTagOverrideDraft({
      tag,
      connections: override?.connections
        ? videoConnectionStylesFromYaml(override.connections)
        : null,
      subassemblyRotation: override?.subassembly_rotation
        ? videoSubassemblyRotationFromYaml(override.subassembly_rotation)
        : null,
      bufferPopup: override?.buffer_popup
        ? videoBufferPopupFromYaml(override.buffer_popup)
        : null,
      overlayText: override?.overlay_text
        ? videoOverlayTextFromYaml(override.overlay_text)
        : null,
      camera: override?.camera ? videoCameraFromYaml(override.camera) : null,
    }),
  );
}

function normalizeManualAnimationTagOverrideDraft(value = {}) {
  return {
    tag: String(value?.tag || "tag"),
    connections: value?.connections
      ? normalizeVideoConnectionStylesDraft(value.connections)
      : null,
    subassemblyRotation: value?.subassemblyRotation
      ? normalizeVideoSubassemblyRotationDraft(value.subassemblyRotation)
      : null,
    bufferPopup: value?.bufferPopup
      ? normalizeVideoBufferPopupDraft(value.bufferPopup)
      : null,
    overlayText: value?.overlayText
      ? normalizeVideoOverlayTextDraft(value.overlayText)
      : null,
    camera: value?.camera ? normalizeVideoCameraDraft(value.camera) : null,
  };
}

function defaultManualAnimationTagOverrideDraft() {
  return normalizeManualAnimationTagOverrideDraft({
    tag: "tag",
    connections: defaultVideoConnectionStylesDraft(),
  });
}

function updateManualAnimationTagOverride(
  tab,
  index,
  updater,
  status,
  options = {},
) {
  updateManualAnimationStyleDraft(
    tab,
    (next) => {
      updater(next.tagOverrides[index]);
    },
    status,
    options,
  );
}

function manualAnimationTagOverridesSourceObject(overrides) {
  const result = {};
  for (const override of overrides.map((item) =>
    normalizeManualAnimationTagOverrideDraft(item),
  )) {
    const tag = nullableTextValue(override.tag) || "tag";
    const value = {};
    if (override.connections) {
      value.connections = videoConnectionStylesSourceObject(override.connections);
    }
    if (override.subassemblyRotation) {
      value.subassembly_rotation = videoSubassemblyRotationSourceObject(
        override.subassemblyRotation,
      );
    }
    if (override.bufferPopup) {
      value.buffer_popup = videoBufferPopupSourceObject(override.bufferPopup);
    }
    if (override.overlayText) {
      value.overlay_text = videoOverlayTextSourceObject(override.overlayText);
    }
    if (override.camera) {
      value.camera = videoCameraSourceObject(override.camera);
    }
    result[tag] = value;
  }
  return result;
}

function videoDraft(tab) {
  const pending = pendingStructuredDraft(tab, "video");
  if (pending) {
    return cloneVideoDraft(pending);
  }
  const cached = tab.companionState?.videoDraft;
  if (cached?.content === tab.content) {
    return cloneVideoDraft(cached.draft);
  }
  const data = assetDetailData(tab) || {};
  const draft = normalizeVideoDraft({
    id: tab.asset?.asset_id || data.id || "video",
    description: data.description ?? "",
    tags: data.tags || tab.asset?.tags || [],
    canvas: videoCanvasFromYaml(data.canvas),
    clips: Array.isArray(data.clips) ? data.clips.map(videoClipFromYaml) : [],
  });
  tab.companionState ||= {};
  tab.companionState.videoDraft = {
    content: tab.content,
    draft: cloneVideoDraft(draft),
  };
  return draft;
}

function normalizeVideoDraft(draft = {}) {
  return {
    id: draft.id || "",
    description: String(draft.description ?? ""),
    tags: Array.isArray(draft.tags) ? draft.tags : [],
    canvas: normalizeVideoCanvasDraft(draft.canvas),
    clips:
      Array.isArray(draft.clips) && draft.clips.length > 0
        ? draft.clips.map((clip) => normalizeVideoClipDraft(clip))
        : [defaultVideoClipDraft("composition")],
  };
}

function cloneVideoDraft(draft) {
  return JSON.parse(JSON.stringify(normalizeVideoDraft(draft)));
}

function updateVideoDraft(tab, updater, status, options = {}) {
  const next = cloneVideoDraft(videoDraft(tab));
  updater(next);
  applyVideoDraft(tab, next, status, options);
}

function applyVideoDraft(tab, draft, status, options = {}) {
  const normalized = normalizeVideoDraft(draft);
  applyStructuredAssetDraft(
    tab,
    videoSourceObject(normalized),
    videoDetailDataFromDraft(tab, normalized),
    status,
    { ...options, draftKey: "video", normalizedDraft: normalized },
  );
}

function videoSourceWithDraft(draft) {
  return `${serializeSimpleYamlDocument(videoSourceObject(draft)).join("\n")}\n`;
}

function videoSourceObject(draft) {
  const normalized = normalizeVideoDraft(draft);
  return {
    id: normalized.id,
    description: nullableTextValue(normalized.description) || undefined,
    canvas: videoCanvasSourceObject(normalized.canvas),
    clips: normalized.clips.map(videoClipSourceObject),
    tags: normalized.tags,
  };
}

function videoDetailDataFromDraft(tab, draft) {
  const normalized = normalizeVideoDraft(draft);
  return {
    id: normalized.id,
    description: nullableTextValue(normalized.description),
    tags: normalized.tags,
    canvas: videoCanvasDetailFromDraft(normalized.canvas),
    clips: normalized.clips.map((clip) => videoClipDetailFromDraft(tab, clip)),
  };
}

function videoCanvasFromYaml(value = {}) {
  const [width, height] = String(value?.aspect_ratio || "16:9")
    .split(":")
    .map((item) => item.trim());
  return normalizeVideoCanvasDraft({
    aspectWidth: width || "16",
    aspectHeight: height || "9",
    background: value?.background || null,
  });
}

function normalizeVideoCanvasDraft(value = {}) {
  return {
    aspectWidth: String(value?.aspectWidth ?? "16"),
    aspectHeight: String(value?.aspectHeight ?? "9"),
    background: value?.background
      ? normalizeRgbaHexColor(value.background) || "#FFFFFFFF"
      : null,
  };
}

function videoCanvasSourceObject(value) {
  const normalized = normalizeVideoCanvasDraft(value);
  return {
    aspect_ratio: `${positiveIntegerValue(
      normalized.aspectWidth,
      16,
    )}:${positiveIntegerValue(normalized.aspectHeight, 9)}`,
    background: normalized.background || undefined,
  };
}

function videoCanvasDetailFromDraft(value) {
  const normalized = normalizeVideoCanvasDraft(value);
  return {
    type: "video-canvas",
    aspect_ratio: {
      type: "aspect-ratio",
      width: positiveIntegerValue(normalized.aspectWidth, 16),
      height: positiveIntegerValue(normalized.aspectHeight, 9),
    },
    background: normalized.background,
  };
}

function normalizeVideoClipType(value) {
  if (value === "manual" || value === "manual-clip" || value === "manual-animation-clip") {
    return "manual";
  }
  if (value === "hold" || value === "hold-clip") {
    return "hold";
  }
  if (value === "composition" || value === "composition-clip") {
    return "composition";
  }
  return "composition";
}

function videoAssetReferenceIdValue(value) {
  if (value === null || value === undefined) {
    return "";
  }
  if (typeof value === "string") {
    return value;
  }
  if (typeof value === "object") {
    return value.asset_id || value.id || "";
  }
  return "";
}

function videoClipFromYaml(value = {}) {
  const clipType = normalizeVideoClipType(value.type);
  if (value.type === "text") {
    return normalizeVideoClipDraft({
      type: "composition",
      name: value.name || null,
      durationSeconds: value.duration_seconds || "1",
      background: value.background || null,
      layers: [
        {
          type: "text",
          text: value.text || "Text",
          placement: manualTextPlacementFromYaml(value.placement || { anchor: "center" }),
          style: value.style ? manualTextStyleFromYaml(value.style) : null,
        },
      ],
    });
  }
  if (value.type === "image") {
    return normalizeVideoClipDraft({
      type: "composition",
      name: value.name || null,
      durationSeconds: value.duration_seconds || "1",
      background: value.background || null,
      layers: [
        {
          type: "image",
          path: value.path || "image.png",
          placement: videoImagePlacementFromYaml(value.placement),
          opacity: value.opacity ?? 1,
          targetSize: value.target_size
            ? videoTargetSizeFromYaml(value.target_size)
            : null,
        },
      ],
    });
  }
  return normalizeVideoClipDraft({
    type: clipType,
    name: value.name || null,
    manualId: videoAssetReferenceIdValue(value.manual || value.manual_id),
    manualStyleId: videoAssetReferenceIdValue(
      value.manual_style || value.manual_style_id,
    ),
    animationStyleId: videoAssetReferenceIdValue(
      value.animation_style || value.animation_style_id,
    ),
    stepRange: videoStepRangeFromYaml(value.step_range),
    excludeTags: Array.isArray(value.exclude_tags) ? value.exclude_tags : [],
    durationSeconds: value.duration_seconds || "1",
    background: value.background || null,
    layers: Array.isArray(value.layers) ? value.layers.map(videoLayerFromYaml) : [],
  });
}

function normalizeVideoClipDraft(value = {}) {
  const type = normalizeVideoClipType(value?.type);
  const common = {
    type,
    name: nullableTextValue(value?.name),
    background: value?.background
      ? normalizeRgbaHexColor(value.background) || "#FFFFFFFF"
      : null,
    layers: Array.isArray(value?.layers)
      ? value.layers.map((layer) => normalizeVideoLayerDraft(layer))
      : [],
  };
  if (type === "manual") {
    return {
      ...common,
      manualId: videoAssetReferenceIdValue(value.manualId),
      manualStyleId: videoAssetReferenceIdValue(value.manualStyleId),
      animationStyleId: videoAssetReferenceIdValue(value.animationStyleId),
      stepRange: normalizeVideoStepRangeDraft(value.stepRange),
      excludeTags: Array.isArray(value.excludeTags) ? value.excludeTags : [],
    };
  }
  return {
    ...common,
    durationSeconds: String(value.durationSeconds ?? "1"),
  };
}

function defaultVideoClipDraft(type = "composition", previous = {}) {
  if (type === "manual") {
    return normalizeVideoClipDraft({
      type,
      name: previous.name || null,
      background: previous.background || null,
      manualId: previous.manualId || "",
      manualStyleId: previous.manualStyleId || "",
      animationStyleId: previous.animationStyleId || "",
      stepRange: previous.stepRange || null,
      excludeTags: previous.excludeTags || [],
      layers: previous.layers || [],
    });
  }
  return normalizeVideoClipDraft({
    type: type === "hold" ? "hold" : "composition",
    name: previous.name || null,
    durationSeconds: previous.durationSeconds || "1",
    background: previous.background || null,
    layers: previous.layers || [],
  });
}

function updateVideoClip(tab, clipIndex, updater, status, options = {}) {
  updateVideoDraft(
    tab,
    (next) => {
      updater(next.clips[clipIndex]);
    },
    status,
    options,
  );
}

function videoClipSourceObject(value) {
  const normalized = normalizeVideoClipDraft(value);
  const common = {
    name: normalized.name || undefined,
    background: normalized.background || undefined,
    layers:
      normalized.layers.length > 0
        ? normalized.layers.map(videoLayerSourceObject)
        : undefined,
  };
  if (normalized.type === "manual") {
    return {
      type: "manual",
      name: common.name,
      manual: normalized.manualId,
      manual_style: nullableTextValue(normalized.manualStyleId) || undefined,
      animation_style:
        nullableTextValue(normalized.animationStyleId) || undefined,
      step_range: videoStepRangeSourceObject(normalized.stepRange),
      exclude_tags:
        normalized.excludeTags.length > 0 ? normalized.excludeTags : undefined,
      background: common.background,
      layers: common.layers,
    };
  }
  return {
    type: normalized.type,
    name: common.name,
    duration_seconds: numberValue(normalized.durationSeconds, 1),
    background: common.background,
    layers: common.layers,
  };
}

function videoClipDetailFromDraft(tab, value) {
  const normalized = normalizeVideoClipDraft(value);
  const detail = videoClipSourceObject(normalized);
  detail.type = normalized.type;
  if (normalized.type === "manual") {
    detail.manual = assetReferenceDetail(tab, "manual", normalized.manualId);
    detail.manual_style = normalized.manualStyleId
      ? assetReferenceDetail(tab, "manual-style", normalized.manualStyleId)
      : null;
    detail.animation_style = normalized.animationStyleId
      ? assetReferenceDetail(
          tab,
          "manual-animation-style",
          normalized.animationStyleId,
        )
      : null;
    detail.step_range = videoStepRangeDetailFromDraft(normalized.stepRange);
  }
  return detail;
}

function videoStepRangeFromYaml(value) {
  if (!value || typeof value !== "object") {
    return normalizeVideoStepRangeDraft({ enabled: false });
  }
  return normalizeVideoStepRangeDraft({
    enabled: true,
    fromStep: value.from ?? value.from_step ?? "1",
    toStep: value.to ?? value.to_step ?? "1",
  });
}

function normalizeVideoStepRangeDraft(value = {}) {
  const enabled = Boolean(value?.enabled);
  return {
    enabled,
    fromStep: String(value?.fromStep ?? value?.from ?? "1"),
    toStep: String(value?.toStep ?? value?.to ?? "1"),
  };
}

function videoStepRangeSourceObject(value) {
  const normalized = normalizeVideoStepRangeDraft(value);
  if (!normalized.enabled) {
    return undefined;
  }
  return {
    from: positiveIntegerValue(normalized.fromStep, 1),
    to: positiveIntegerValue(normalized.toStep, 1),
  };
}

function videoStepRangeDetailFromDraft(value) {
  return videoStepRangeSourceObject(value) || null;
}

function videoLayerFromYaml(value = {}) {
  return normalizeVideoLayerDraft({
    type: value.type || "text",
    text: value.text || "Text",
    path: value.path || "image.png",
    placement:
      value.type === "image"
        ? videoImagePlacementFromYaml(value.placement)
        : manualTextPlacementFromYaml(value.placement || { anchor: "center" }),
    style: value.style ? manualTextStyleFromYaml(value.style) : null,
    opacity: value.opacity ?? 1,
    targetSize: value.target_size ? videoTargetSizeFromYaml(value.target_size) : null,
  });
}

function normalizeVideoLayerDraft(value = {}) {
  if (value?.type === "image") {
    return {
      type: "image",
      path: String(value.path || "image.png"),
      placement: normalizeVideoImagePlacementDraft(value.placement),
      opacity: normalizeMaterialOpacity(value.opacity ?? 1),
      targetSize: value.targetSize
        ? normalizeVideoTargetSizeDraft(value.targetSize)
        : null,
    };
  }
  return {
    type: "text",
    text: String(value?.text || "Text"),
    placement: normalizeManualTextPlacement(value?.placement || { anchor: "center" }),
    style: normalizeManualTextStyle(value?.style, {
      color: "#202020FF",
      fontSizePx: "48",
    }),
  };
}

function defaultVideoLayerDraft(type = "text", previous = {}) {
  if (type === "image") {
    return normalizeVideoLayerDraft({
      type,
      path: previous.path || "image.png",
      placement: previous.placement || null,
      opacity: previous.opacity ?? 1,
      targetSize: previous.targetSize || null,
    });
  }
  return normalizeVideoLayerDraft({
    type: "text",
    text: previous.text || "Text",
    placement: previous.placement || { anchor: "center" },
    style: previous.style || null,
  });
}

function updateVideoLayer(
  tab,
  clipIndex,
  layerIndex,
  updater,
  status,
  options = {},
) {
  updateVideoClip(
    tab,
    clipIndex,
    (next) => {
      updater(next.layers[layerIndex]);
    },
    status,
    options,
  );
}

function videoLayerSourceObject(value) {
  const normalized = normalizeVideoLayerDraft(value);
  if (normalized.type === "image") {
    return {
      type: "image",
      path: normalized.path,
      placement: videoImagePlacementSourceObject(normalized.placement),
      opacity: normalized.opacity,
      target_size: normalized.targetSize
        ? videoTargetSizeSourceObject(normalized.targetSize)
        : undefined,
    };
  }
  return {
    type: "text",
    text: normalized.text,
    placement: videoTextPlacementSourceObject(normalized.placement),
    style: videoTextStyleSourceObject(normalized.style),
  };
}

function videoFrameRelativeImagePlacementFromYaml(value = {}, fallback = {}) {
  return normalizeVideoFrameRelativeImagePlacementDraft({
    anchor: value?.anchor || fallback.anchor || "top-right",
    offsetXPercent: ratioToPercentString(
      value?.offset_x_ratio,
      numberValue(fallback.offsetXPercent, 0) / 100,
    ),
    offsetYPercent: ratioToPercentString(
      value?.offset_y_ratio,
      numberValue(fallback.offsetYPercent, 0) / 100,
    ),
  });
}

function normalizeVideoFrameRelativeImagePlacementDraft(value = {}, fallback = {}) {
  const anchor = [
    "top-left",
    "top-right",
    "bottom-left",
    "bottom-right",
    "center",
  ].includes(value?.anchor)
    ? value.anchor
    : fallback.anchor || "top-right";
  return {
    anchor,
    offsetXPercent: String(
      value?.offsetXPercent ?? fallback.offsetXPercent ?? "0",
    ),
    offsetYPercent: String(
      value?.offsetYPercent ?? fallback.offsetYPercent ?? "0",
    ),
  };
}

function videoFrameRelativeImagePlacementSourceObject(value) {
  const normalized = normalizeVideoFrameRelativeImagePlacementDraft(value);
  return {
    anchor: normalized.anchor,
    offset_x_ratio: percentValueToRatio(normalized.offsetXPercent),
    offset_y_ratio: percentValueToRatio(normalized.offsetYPercent),
  };
}

function videoFrameRelativeTextStyleFromYaml(value = {}) {
  return normalizeVideoFrameRelativeTextStyleDraft({
    color: value?.color || "#000000FF",
    fontSizePercent: ratioToPercentString(value?.font_size_ratio, 96 / 1080),
    font: manualFontFromYaml(value?.font),
  });
}

function normalizeVideoFrameRelativeTextStyleDraft(value = {}) {
  return {
    color: normalizeRgbaHexColor(value?.color) || "#000000FF",
    fontSizePercent: String(value?.fontSizePercent ?? "8.888889"),
    font: normalizeManualFont(value?.font),
  };
}

function videoFrameRelativeTextStyleSourceObject(value) {
  const normalized = normalizeVideoFrameRelativeTextStyleDraft(value);
  return {
    color: normalized.color,
    font_size_ratio: percentValueToRatio(
      normalized.fontSizePercent,
      96 / 1080,
    ),
    font: videoFontSourceObject(normalized.font),
  };
}

function videoFrameRelativeTextPlacementFromYaml(value = {}) {
  return normalizeVideoFrameRelativeTextPlacementDraft({
    anchor: value?.anchor || "center",
    offsetXPercent: ratioToPercentString(value?.offset_x_ratio, 0),
    offsetYPercent: ratioToPercentString(value?.offset_y_ratio, 0),
  });
}

function normalizeVideoFrameRelativeTextPlacementDraft(value = {}) {
  const anchor = [
    "top-left",
    "top-center",
    "top-right",
    "center-left",
    "center",
    "center-right",
    "bottom-left",
    "bottom-center",
    "bottom-right",
  ].includes(value?.anchor)
    ? value.anchor
    : "center";
  return {
    anchor,
    offsetXPercent: String(value?.offsetXPercent ?? "0"),
    offsetYPercent: String(value?.offsetYPercent ?? "0"),
  };
}

function videoFrameRelativeTextPlacementSourceObject(value) {
  const normalized = normalizeVideoFrameRelativeTextPlacementDraft(value);
  return {
    anchor: normalized.anchor,
    offset_x_ratio: percentValueToRatio(normalized.offsetXPercent),
    offset_y_ratio: percentValueToRatio(normalized.offsetYPercent),
  };
}

function videoImagePlacementFromYaml(value = {}, fallback = {}) {
  return normalizeVideoImagePlacementDraft({
    anchor: value?.anchor || fallback.anchor || "top-left",
    offsetXPx: value?.offset_x_px ?? fallback.offsetXPx ?? "0",
    offsetYPx: value?.offset_y_px ?? fallback.offsetYPx ?? "0",
  });
}

function normalizeVideoImagePlacementDraft(value = {}, fallback = {}) {
  const anchor = [
    "top-left",
    "top-right",
    "bottom-left",
    "bottom-right",
    "center",
  ].includes(value?.anchor)
    ? value.anchor
    : fallback.anchor || "top-left";
  return {
    anchor,
    offsetXPx: String(value?.offsetXPx ?? fallback.offsetXPx ?? "0"),
    offsetYPx: String(value?.offsetYPx ?? fallback.offsetYPx ?? "0"),
  };
}

function videoImagePlacementSourceObject(value) {
  const normalized = normalizeVideoImagePlacementDraft(value);
  return {
    anchor: normalized.anchor,
    offset_x_px: integerValue(normalized.offsetXPx, 0),
    offset_y_px: integerValue(normalized.offsetYPx, 0),
  };
}

function videoTextPlacementSourceObject(value) {
  const normalized = normalizeManualTextPlacement(value);
  return {
    anchor: normalized.anchor,
    offset_x_px: integerValue(normalized.offsetXPx, 0),
    offset_y_px: integerValue(normalized.offsetYPx, 0),
  };
}

function videoTextStyleSourceObject(value) {
  const normalized = normalizeManualTextStyle(value);
  return {
    color: normalized.color,
    font_size_px: positiveIntegerValue(normalized.fontSizePx, 24),
    font: videoFontSourceObject(normalized.font),
  };
}

function videoFontSourceObject(value) {
  const normalized = normalizeManualFont(value);
  if (normalized.type === "system") {
    return {
      type: "system",
      family: normalized.family,
      fallbacks: normalized.fallbacks,
      weight: normalized.weight,
      slant: normalized.slant,
    };
  }
  if (normalized.type === "file") {
    return {
      type: "file",
      path: normalized.path,
    };
  }
  return { type: "default" };
}

function videoTargetSizeFromYaml(value = {}) {
  return normalizeVideoTargetSizeDraft({
    widthPx: value?.width_px ?? value?.widthPx ?? "640",
    heightPx: value?.height_px ?? value?.heightPx ?? "480",
  });
}

function normalizeVideoTargetSizeDraft(value = {}) {
  return {
    widthPx: String(value?.widthPx ?? "640"),
    heightPx: String(value?.heightPx ?? "480"),
  };
}

function defaultVideoTargetSizeDraft() {
  return normalizeVideoTargetSizeDraft({});
}

function videoTargetSizeSourceObject(value) {
  const normalized = normalizeVideoTargetSizeDraft(value);
  return {
    width_px: positiveIntegerValue(normalized.widthPx, 640),
    height_px: positiveIntegerValue(normalized.heightPx, 480),
  };
}

function splitCommaSeparatedList(value) {
  return String(value || "")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function splitTagList(value) {
  return String(value || "")
    .split(/[\s,]+/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function numberValue(value, fallback = 0) {
  const number = Number(value);
  return Number.isFinite(number) ? number : fallback;
}

function ratioToPercentString(value, fallback = 0) {
  const percent = numberValue(value, fallback) * 100;
  return String(Number(percent.toFixed(6)));
}

function percentValueToRatio(value, fallback = 0) {
  return numberValue(value, fallback * 100) / 100;
}

function integerValue(value, fallback = 0) {
  const number = Number.parseInt(String(value ?? ""), 10);
  return Number.isFinite(number) ? number : fallback;
}

function positiveIntegerValue(value, fallback = 1) {
  return Math.max(1, integerValue(value, fallback));
}

function nonNegativeIntegerValue(value, fallback = 0) {
  return Math.max(0, integerValue(value, fallback));
}

function manualStyleDraft(tab) {
  const pending = pendingStructuredDraft(tab, "manual-style");
  if (pending) {
    return cloneManualStyleDraft(pending);
  }
  const data = assetDetailData(tab) || {};
  const fallback = manualStyleFallbackDraft(tab);
  const buffer = data.buffer ? manualBufferDraftFromYaml(data.buffer) : fallback.buffer;
  const repetition = data.repetition
    ? manualRepetitionDraftFromYaml(data.repetition)
    : fallback.repetition;
  return normalizedManualStyleDraft({
    subassembly: data.subassembly
      ? manualSubassemblyDraftFromYaml(data.subassembly)
      : fallback.subassembly,
    buffer,
    repetition,
    complex: data.complex
      ? manualComplexDraftFromYaml(data.complex, buffer, repetition)
      : fallback.complex,
    renderStyle: data.render_style
      ? manualRenderStyleSetFromYaml(data.render_style)
      : fallback.renderStyle,
  });
}

function manualStyleFallbackDraft(tab) {
  const scenePresetId = defaultManualScenePresetId(tab);
  return normalizedManualStyleDraft({
    subassembly: {
      scenePresetId,
      output: defaultManualRenderOutput(),
      background: "#FFFFFFFF",
      framing: defaultManualFraming(),
      environment: { floorColor: "#F2F2F2" },
    },
    buffer: {
      view: {
        kind: "counted",
      },
      scenePresetId: scenePresetId ? `${scenePresetId}-flat` : "",
      environment: { floorColor: null },
      tileOutput: null,
      tileBackground: null,
      tileFraming: null,
      tileScaleMode: "same-scale-step",
      presentation: defaultManualBufferPresentation("collage", {
        countLabel: defaultManualCountLabel({ fontSizePx: "42" }),
        collageOutput: defaultManualRenderOutput(),
      }),
    },
    repetition: {
      presentation: "counted-addition",
      hideOriginal: false,
      countLabel: defaultManualCountLabel(),
      additionSymbol: defaultManualAdditionSymbol(),
      scenePresetId: "",
      environment: { floorColor: null },
      tileOutput: null,
      tileBackground: null,
      tileFraming: null,
      frame: null,
      collageOutput: defaultManualRenderOutput(),
      collageContentFit: "shrink-to-fit",
      collageBackground: null,
      collagePadding: zeroManualPixelPadding(),
    },
    complex: defaultManualComplex(),
    renderStyle: {
      default: defaultManualRenderStyle(),
      new: defaultManualRenderStyle(),
      old: {
        emphasis: {
          type: "faded",
          targetColor: "#DBDBDB",
          coefficient: "0.7",
        },
        edgeStyle: null,
      },
      enactmentBase: {
        emphasis: {
          type: "faded",
          targetColor: "#DBDBDB",
          coefficient: "0.25",
        },
        edgeStyle: null,
      },
      enactmentMoving: defaultManualRenderStyle(),
    },
  });
}

function defaultManualScenePresetId(tab) {
  return knownAssetsOfType("scene-preset", tab.asset?.owner_id)?.[0]?.asset_id || "";
}

function parseManualStyleSource(content) {
  const document = parseSimpleYamlDocument(content);
  const buffer = document.buffer ? manualBufferDraftFromYaml(document.buffer) : null;
  const repetition = document.repetition
    ? manualRepetitionDraftFromYaml(document.repetition)
    : null;
  return {
    subassembly: document.subassembly
      ? manualSubassemblyDraftFromYaml(document.subassembly)
      : null,
    buffer,
    repetition,
    complex: document.complex
      ? manualComplexDraftFromYaml(document.complex, buffer, repetition)
      : null,
    renderStyle: document.render_style
      ? manualRenderStyleSetFromYaml(document.render_style)
      : null,
  };
}

function manualSubassemblyDraftFromYaml(value = {}) {
  return {
    scenePresetId: value.scene_preset_id || "",
    output: manualRenderOutputFromYaml(value.output),
    background: value.background || "#FFFFFFFF",
    framing: manualFramingFromYaml(value.framing),
    environment: manualEnvironmentOverrideFromYaml(value.environment),
  };
}

function manualBufferDraftFromYaml(value = {}) {
  const view = value.view || {};
  return {
    view: {
      kind: view.kind || "counted",
    },
    scenePresetId: value.scene_preset_id || "",
    environment: manualEnvironmentOverrideFromYaml(value.environment),
    tileOutput: manualRenderOutputFromYaml(value.tile_output, null),
    tileBackground: value.tile_background || null,
    tileFraming: manualFramingFromYaml(value.tile_framing),
    tileScaleMode: value.tile_scale_mode || "same-scale-step",
    presentation: manualBufferPresentationFromYaml(value.presentation || value, view),
  };
}

function manualBufferPresentationFromYaml(value = {}, legacyView = {}) {
  const type = value.type === "framed-tiles" ? "framed-tiles" : "collage";
  const layout = value.layout || legacyView.layout;
  return defaultManualBufferPresentation(type, {
    tile: value.tile
      ? {
          frame: value.tile.frame ? manualComplexFrameFromYaml(value.tile.frame) : null,
        }
      : null,
    layout:
      type === "framed-tiles"
        ? manualFramedTileLayoutFromYaml(layout)
        : manualBufferLayoutFromYaml(layout),
    frame: value.frame ? manualComplexFrameFromYaml(value.frame) : null,
    countLabel: manualCountLabelFromYaml(value.count_label),
    collageOutput: manualRenderOutputFromYaml(value.collage_output, null),
    collageContentFit: value.collage_content_fit || "shrink-to-fit",
    collageBackground: value.collage_background || null,
    collagePadding: manualPixelPaddingFromYaml(value.collage_padding),
  });
}

function manualRepetitionDraftFromYaml(value = {}) {
  return {
    presentation: value.presentation || "counted-addition",
    hideOriginal: Boolean(value.hide_original),
    countLabel: manualCountLabelFromYaml(value.count_label),
    additionSymbol: manualAdditionSymbolFromYaml(value.addition_symbol),
    scenePresetId: value.scene_preset_id || "",
    environment: manualEnvironmentOverrideFromYaml(value.environment),
    tileOutput: manualRenderOutputFromYaml(value.tile_output, null),
    tileBackground: value.tile_background || null,
    tileFraming: manualFramingFromYaml(value.tile_framing),
    frame: value.frame ? manualComplexFrameFromYaml(value.frame) : null,
    collageOutput: manualRenderOutputFromYaml(value.collage_output, null),
    collageContentFit: value.collage_content_fit || "shrink-to-fit",
    collageBackground: value.collage_background || null,
    collagePadding: manualPixelPaddingFromYaml(value.collage_padding),
  };
}

function manualComplexDraftFromYaml(value = {}, fallbackBuffer = null, fallbackRepetition = null) {
  return {
    allow: Boolean(value.allow),
    buffer: value.buffer
      ? manualBufferDraftFromYaml(value.buffer)
      : cloneStructuredDraft(fallbackBuffer),
    repetition: value.repetition
      ? manualRepetitionDraftFromYaml(value.repetition)
      : cloneStructuredDraft(fallbackRepetition),
    baseMarginRatio: value.base_margin_ratio ?? "0.1",
    bufferOverlay: manualComplexOverlayFromYaml(value.buffer_overlay, "buffer"),
    repetitionOverlay: manualComplexOverlayFromYaml(
      value.repetition_overlay,
      "repetition",
    ),
  };
}

function manualComplexOverlayFromYaml(value = {}, kind = "buffer") {
  const fallback = defaultManualComplexOverlay(kind);
  return normalizeManualComplexOverlay({
    placement: manualImagePlacementFromYaml(value?.placement, fallback.placement),
    scale: value?.scale ?? fallback.scale,
    aspectRatio: value?.aspect_ratio ?? fallback.aspectRatio,
  });
}

function manualImagePlacementFromYaml(value = {}, fallback = {}) {
  return normalizeManualImagePlacement({
    anchor: value?.anchor || fallback.anchor || "top-left",
    offsetXPx: value?.offset_x_px ?? fallback.offsetXPx ?? "0",
    offsetYPx: value?.offset_y_px ?? fallback.offsetYPx ?? "0",
  });
}

function manualComplexFrameFromYaml(value = {}) {
  return normalizeManualComplexFrame({
    border: value?.border
      ? {
          thicknessPx: value.border.thickness_px ?? "1",
          color: value.border.color || "#000000FF",
          style: value.border.style || "solid",
        }
      : defaultManualComplexFrame().border,
    corners: value?.corners
      ? {
          shape: value.corners.shape || "square",
          sizePx: value.corners.size_px ?? "0",
        }
      : defaultManualComplexFrame().corners,
  });
}

function manualRenderStyleSetFromYaml(value = {}) {
  return {
    default: manualRenderStyleFromYaml(value.default),
    new: value.new ? manualRenderStyleFromYaml(value.new) : null,
    old: value.old ? manualRenderStyleFromYaml(value.old) : null,
    enactmentBase: value["enactment-base"]
      ? manualRenderStyleFromYaml(value["enactment-base"])
      : null,
    enactmentMoving: value["enactment-moving"]
      ? manualRenderStyleFromYaml(value["enactment-moving"])
      : null,
  };
}

function manualRenderOutputFromYaml(value, fallback = defaultManualRenderOutput()) {
  if (!value) {
    return fallback;
  }
  if (value.type === "physical") {
    return normalizeManualRenderOutput({
      type: "physical",
      size: {
        width: normalizeSceneDistance(value.size?.width, sceneDistance("210")),
        height: normalizeSceneDistance(value.size?.height, sceneDistance("297")),
      },
      resolutionDpi: value.resolution?.dpi || "300",
      padding: manualPhysicalPaddingFromYaml(value.padding),
    });
  }
  return normalizeManualRenderOutput({
    type: "pixel",
    size: {
      widthPx: value.size?.width_px ?? "640",
      heightPx: value.size?.height_px ?? "480",
    },
    padding: manualPixelPaddingFromYaml(value.padding),
  });
}

function manualBufferLayoutFromYaml(value = {}) {
  return defaultManualBufferLayout(value.type || "horizontal", {
    spacingPx: value.spacing_px ?? "24",
    columns: value.columns ?? "2",
  });
}

function manualFramedTileLayoutFromYaml(value = {}) {
  return defaultManualFramedTileLayout(value?.type || "horizontal", {
    spacingPx: value?.spacing_px ?? "24",
    horizontalAlignment: value?.horizontal_alignment || "center",
    verticalAlignment: value?.vertical_alignment || "center",
  });
}

function manualCountLabelFromYaml(value = {}) {
  return normalizeManualCountLabel({
    mode: value?.mode || "only-multiple",
    style: manualTextStyleFromYaml(value?.style),
    placement: manualTextPlacementFromYaml(value?.placement),
  });
}

function manualAdditionSymbolFromYaml(value = {}) {
  return normalizeManualAdditionSymbol({
    text: value?.text || "+",
    style: manualTextStyleFromYaml(value?.style, {
      color: "#000000FF",
      fontSizePx: "42",
    }),
  });
}

function manualTextStyleFromYaml(value = {}, fallback = {}) {
  return normalizeManualTextStyle({
    color: value?.color || fallback.color || "#000000FF",
    fontSizePx: value?.font_size_px ?? fallback.fontSizePx ?? "24",
    font: manualFontFromYaml(value?.font),
  });
}

function manualFontFromYaml(value = {}) {
  if (!value || value.type === "default") {
    return defaultManualFont("default");
  }
  if (value.type === "file") {
    return defaultManualFont("file", { path: value.path || "" });
  }
  if (value.type === "system") {
    return defaultManualFont("system", {
      family: value.family || "system-sans",
      fallbacks: Array.isArray(value.fallbacks) ? value.fallbacks : [],
      weight: value.weight || "normal",
      slant: value.slant || "roman",
    });
  }
  return defaultManualFont("default");
}

function manualTextPlacementFromYaml(value = {}) {
  return normalizeManualTextPlacement({
    anchor: value?.anchor || "bottom-right",
    offsetXPx: value?.offset_x_px ?? "-12",
    offsetYPx: value?.offset_y_px ?? "-10",
  });
}

function manualEnvironmentOverrideFromYaml(value = {}) {
  return normalizeManualEnvironmentOverride({
    floorColor: value?.floor?.color || null,
  });
}

function manualFramingFromYaml(value = null) {
  if (!value) {
    return null;
  }
  const target = value.target || {};
  return normalizeManualFraming({
    type: value.type || "fit",
    target: {
      type: target.type || "visible-objects",
      objectIds: Array.isArray(target.object_ids) ? target.object_ids : [],
    },
    marginRatio: value.margin_ratio ?? "0.1",
  });
}

function manualRenderStyleFromYaml(value = {}) {
  return normalizeManualRenderStyle({
    emphasis: manualEmphasisFromYaml(value.emphasis),
    edgeStyle: value.edge_style ? sceneEdgeStyleDraftFromDetail(value.edge_style) : null,
  });
}

function manualEmphasisFromYaml(value = {}) {
  return normalizeManualEmphasis({
    type: value?.type || "normal",
    targetColor: value?.target_color || "#DBDBDB",
    coefficient: value?.coefficient ?? "0.7",
    opacity: value?.opacity ?? 0.5,
  });
}

function updateManualStyleDraft(tab, updater, status, options = {}) {
  const next = cloneManualStyleDraft(manualStyleDraft(tab));
  updater(next);
  applyManualStyleDraft(tab, next, status, options);
}

function applyManualStyleDraft(tab, draft, status, options = {}) {
  const shouldRerender = options.rerender !== false;
  if (shouldRerender) {
    captureEditorLeftScroll(tab);
  }
  const normalized = normalizedManualStyleDraft(draft);
  applyStructuredAssetDraft(
    tab,
    manualStyleSourceObject(normalized),
    manualStyleDetailDataFromDraft(tab, normalized),
    status,
    {
      ...options,
      rerender: shouldRerender,
      draftKey: "manual-style",
      normalizedDraft: normalized,
    },
  );
}

function cloneManualStyleDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedManualStyleDraft(draft)));
}

function normalizedManualStyleDraft(draft = {}) {
  const buffer = normalizeManualBuffer(draft.buffer);
  const repetition = normalizeManualRepetition(draft.repetition);
  return {
    subassembly: normalizeManualSubassembly(draft.subassembly),
    buffer,
    repetition,
    complex: normalizeManualComplex(draft.complex, buffer, repetition),
    renderStyle: normalizeManualRenderStyleSet(draft.renderStyle),
  };
}

function normalizeManualSubassembly(value = {}) {
  return {
    scenePresetId: value.scenePresetId || "",
    output: normalizeManualRenderOutput(value.output),
    background: normalizeRgbaHexColor(value.background) || "#FFFFFFFF",
    framing: value.framing ? normalizeManualFraming(value.framing) : defaultManualFraming(),
    environment: normalizeManualEnvironmentOverride(value.environment),
  };
}

function normalizeManualBuffer(value = {}) {
  value ||= {};
  return {
    view: {
      kind: value.view?.kind === "loose" ? "loose" : "counted",
    },
    scenePresetId: value.scenePresetId || "",
    environment: normalizeManualEnvironmentOverride(value.environment),
    tileOutput: value.tileOutput ? normalizeManualRenderOutput(value.tileOutput) : null,
    tileBackground: value.tileBackground
      ? normalizeRgbaHexColor(value.tileBackground) || "#FFFFFFFF"
      : null,
    tileFraming: value.tileFraming ? normalizeManualFraming(value.tileFraming) : null,
    tileScaleMode:
      value.tileScaleMode === "fit-each" ? "fit-each" : "same-scale-step",
    presentation: normalizeManualBufferPresentation(value.presentation),
  };
}

function normalizeManualBufferPresentation(value = {}) {
  value ||= {};
  const type = value.type === "framed-tiles" ? "framed-tiles" : "collage";
  return {
    type,
    tile:
      type === "framed-tiles"
        ? {
            frame: value.tile?.frame
              ? normalizeManualComplexFrame(value.tile.frame)
              : null,
          }
        : null,
    layout:
      type === "framed-tiles"
        ? defaultManualFramedTileLayout(value.layout?.type, value.layout)
        : defaultManualBufferLayout(value.layout?.type, value.layout),
    frame: value.frame ? normalizeManualComplexFrame(value.frame) : null,
    countLabel: normalizeManualCountLabel(value.countLabel),
    collageOutput: value.collageOutput
      ? normalizeManualRenderOutput(value.collageOutput)
      : null,
    collageContentFit: normalizeManualCollageContentFit(value.collageContentFit),
    collageBackground: value.collageBackground
      ? normalizeRgbaHexColor(value.collageBackground) || "#FFFFFFFF"
      : null,
    collagePadding: normalizeManualPixelPadding(value.collagePadding),
  };
}

function normalizeManualRepetition(value = {}) {
  value ||= {};
  const presentation = [
    "multiplication",
    "counted-addition",
    "loose-addition",
  ].includes(value.presentation)
    ? value.presentation
    : "counted-addition";
  return {
    presentation,
    hideOriginal: Boolean(value.hideOriginal),
    countLabel: normalizeManualCountLabel(value.countLabel),
    additionSymbol: normalizeManualAdditionSymbol(value.additionSymbol),
    scenePresetId: value.scenePresetId || "",
    environment: normalizeManualEnvironmentOverride(value.environment),
    tileOutput: value.tileOutput ? normalizeManualRenderOutput(value.tileOutput) : null,
    tileBackground: value.tileBackground
      ? normalizeRgbaHexColor(value.tileBackground) || "#FFFFFFFF"
      : null,
    tileFraming: value.tileFraming ? normalizeManualFraming(value.tileFraming) : null,
    frame: value.frame ? normalizeManualComplexFrame(value.frame) : null,
    collageOutput: value.collageOutput
      ? normalizeManualRenderOutput(value.collageOutput)
      : null,
    collageContentFit: normalizeManualCollageContentFit(value.collageContentFit),
    collageBackground: value.collageBackground
      ? normalizeRgbaHexColor(value.collageBackground) || "#FFFFFFFF"
      : null,
    collagePadding: normalizeManualPixelPadding(value.collagePadding),
  };
}

function defaultManualComplex(buffer = null, repetition = null) {
  return normalizeManualComplex({
    allow: false,
    buffer,
    repetition,
    baseMarginRatio: "0.1",
    bufferOverlay: defaultManualComplexOverlay("buffer"),
    repetitionOverlay: defaultManualComplexOverlay("repetition"),
  });
}

function normalizeManualComplex(value = {}, fallbackBuffer = null, fallbackRepetition = null) {
  value ||= {};
  return {
    allow: Boolean(value.allow),
    buffer: normalizeManualBuffer(value.buffer || cloneStructuredDraft(fallbackBuffer)),
    repetition: normalizeManualRepetition(
      value.repetition || cloneStructuredDraft(fallbackRepetition),
    ),
    baseMarginRatio: String(value.baseMarginRatio ?? "0.1"),
    bufferOverlay: normalizeManualComplexOverlay(
      value.bufferOverlay || defaultManualComplexOverlay("buffer"),
    ),
    repetitionOverlay: normalizeManualComplexOverlay(
      value.repetitionOverlay || defaultManualComplexOverlay("repetition"),
    ),
  };
}

function defaultManualComplexOverlay(kind = "buffer") {
  return normalizeManualComplexOverlay({
    placement:
      kind === "repetition"
        ? { anchor: "bottom-right", offsetXPx: "-16", offsetYPx: "-16" }
        : { anchor: "top-left", offsetXPx: "16", offsetYPx: "16" },
    scale: "0.35",
    aspectRatio: null,
  });
}

function normalizeManualComplexOverlay(value = {}) {
  value ||= {};
  return {
    placement: normalizeManualImagePlacement(value.placement),
    scale: String(value.scale ?? "0.35"),
    aspectRatio:
      value.aspectRatio === null || value.aspectRatio === undefined
        ? null
        : String(value.aspectRatio),
  };
}

function normalizeManualImagePlacement(value = {}) {
  value ||= {};
  const anchor = [
    "top-left",
    "top-center",
    "top-right",
    "center-left",
    "center-right",
    "bottom-left",
    "bottom-center",
    "bottom-right",
    "center",
  ].includes(value.anchor)
    ? value.anchor
    : "top-left";
  return {
    anchor,
    offsetXPx: String(value.offsetXPx ?? "0"),
    offsetYPx: String(value.offsetYPx ?? "0"),
  };
}

function defaultManualComplexFrame() {
  return normalizeManualComplexFrame({
    border: {
      thicknessPx: "1",
      color: "#000000FF",
      style: "solid",
    },
    corners: {
      shape: "square",
      sizePx: "0",
    },
  });
}

function normalizeManualComplexFrame(value = {}) {
  value ||= {};
  const border = value.border || {};
  const corners = value.corners || {};
  const style = [
    "solid",
    "dotted",
    "dashed",
    "long-dashed",
    "dash-dot",
    "dash-dot-dot",
  ].includes(border.style)
    ? border.style
    : "solid";
  const shape = ["square", "rounded", "cut"].includes(corners.shape)
    ? corners.shape
    : "square";
  return {
    border: {
      thicknessPx: String(border.thicknessPx ?? "1"),
      color: normalizeRgbaHexColor(border.color) || "#000000FF",
      style,
    },
    corners: {
      shape,
      sizePx: String(corners.sizePx ?? "0"),
    },
  };
}

function normalizeManualRenderStyleSet(value = {}) {
  return {
    default: normalizeManualRenderStyle(value.default),
    new: value.new ? normalizeManualRenderStyle(value.new) : null,
    old: value.old ? normalizeManualRenderStyle(value.old) : null,
    enactmentBase: value.enactmentBase
      ? normalizeManualRenderStyle(value.enactmentBase)
      : null,
    enactmentMoving: value.enactmentMoving
      ? normalizeManualRenderStyle(value.enactmentMoving)
      : null,
  };
}

function defaultManualRenderOutput(value = null, type = "pixel") {
  if (value) {
    return normalizeManualRenderOutput(value);
  }
  if (type === "physical") {
    return normalizeManualRenderOutput({
      type: "physical",
      size: {
        width: sceneDistance("210"),
        height: sceneDistance("297"),
      },
      resolutionDpi: "300",
      padding: zeroManualPhysicalPadding(),
    });
  }
  return normalizeManualRenderOutput({
    type: "pixel",
    size: { widthPx: "640", heightPx: "480" },
    padding: zeroManualPixelPadding(),
  });
}

function normalizeManualRenderOutput(value = {}) {
  value ||= {};
  const type = value.type === "physical" ? "physical" : "pixel";
  if (type === "physical") {
    return {
      type,
      size: {
        width: normalizeSceneDistance(value.size?.width, sceneDistance("210")),
        height: normalizeSceneDistance(value.size?.height, sceneDistance("297")),
      },
      resolutionDpi: String(value.resolutionDpi ?? "300"),
      padding: normalizeManualPhysicalPadding(value.padding),
    };
  }
  return {
    type,
    size: {
      widthPx: String(value.size?.widthPx ?? "640"),
      heightPx: String(value.size?.heightPx ?? "480"),
    },
    padding: normalizeManualPixelPadding(value.padding),
  };
}

function defaultManualBufferLayout(type = "horizontal", previous = {}) {
  previous ||= {};
  const normalizedType = ["horizontal", "vertical", "grid"].includes(type)
    ? type
    : "horizontal";
  return {
    type: normalizedType,
    spacingPx: String(previous?.spacingPx ?? "24"),
    columns: String(previous?.columns ?? "2"),
  };
}

function defaultManualFramedTileLayout(type = "horizontal", previous = {}) {
  previous ||= {};
  const normalizedType = ["horizontal", "vertical", "grid"].includes(type)
    ? type
    : "horizontal";
  return {
    type: normalizedType,
    spacingPx: String(previous?.spacingPx ?? "24"),
    horizontalAlignment: ["left", "center", "right", "stretch"].includes(
      previous?.horizontalAlignment,
    )
      ? previous.horizontalAlignment
      : "center",
    verticalAlignment: ["top", "center", "bottom", "stretch"].includes(
      previous?.verticalAlignment,
    )
      ? previous.verticalAlignment
      : "center",
  };
}

function defaultManualBufferPresentation(type = "collage", previous = {}) {
  previous ||= {};
  const normalizedType = type === "framed-tiles" ? "framed-tiles" : "collage";
  return normalizeManualBufferPresentation({
    type: normalizedType,
    tile:
      normalizedType === "framed-tiles"
        ? previous.tile || { frame: null }
        : null,
    layout:
      normalizedType === "framed-tiles"
        ? defaultManualFramedTileLayout(previous.layout?.type, previous.layout)
        : defaultManualBufferLayout(previous.layout?.type, previous.layout),
    frame: previous.frame || null,
    countLabel: previous.countLabel || defaultManualCountLabel(),
    collageOutput:
      previous.collageOutput === undefined
        ? null
        : previous.collageOutput,
    collageContentFit: previous.collageContentFit || "shrink-to-fit",
    collageBackground: previous.collageBackground || null,
    collagePadding: previous.collagePadding || zeroManualPixelPadding(),
  });
}

function normalizeManualCountLabel(value = {}) {
  return {
    mode: value.mode === "always" ? "always" : "only-multiple",
    style: normalizeManualTextStyle(value.style),
    placement: normalizeManualTextPlacement(value.placement),
  };
}

function defaultManualCountLabel(styleOverrides = {}) {
  return normalizeManualCountLabel({
    mode: "only-multiple",
    style: {
      color: styleOverrides.color || "#000000FF",
      fontSizePx: styleOverrides.fontSizePx || "24",
      font: defaultManualFont("default"),
    },
    placement: {
      anchor: "bottom-right",
      offsetXPx: styleOverrides.offsetXPx || "-12",
      offsetYPx: styleOverrides.offsetYPx || "-10",
    },
  });
}

function normalizeManualAdditionSymbol(value = {}) {
  return {
    text: value.text || "+",
    style: normalizeManualTextStyle(value.style, {
      color: "#000000FF",
      fontSizePx: "640",
    }),
  };
}

function defaultManualAdditionSymbol() {
  return normalizeManualAdditionSymbol({});
}

function normalizeManualTextStyle(value = {}, fallback = {}) {
  value ||= {};
  fallback ||= {};
  return {
    color: normalizeRgbaHexColor(value.color) || fallback.color || "#000000FF",
    fontSizePx: String(value.fontSizePx ?? fallback.fontSizePx ?? "24"),
    font: normalizeManualFont(value.font),
  };
}

function normalizeManualFont(value = {}) {
  value ||= {};
  const type = ["default", "system", "file"].includes(value?.type)
    ? value.type
    : "default";
  if (type === "system") {
    return {
      type,
      family: value.family || "system-sans",
      fallbacks: Array.isArray(value.fallbacks) ? value.fallbacks : [],
      weight: value.weight === "bold" ? "bold" : "normal",
      slant: ["roman", "italic", "oblique"].includes(value.slant)
        ? value.slant
        : "roman",
    };
  }
  if (type === "file") {
    return {
      type,
      path: value.path || "",
    };
  }
  return { type: "default" };
}

function defaultManualFont(type = "default", previous = {}) {
  return normalizeManualFont({
    type,
    family: previous.family || "system-sans",
    fallbacks: previous.fallbacks || [],
    weight: previous.weight || "normal",
    slant: previous.slant || "roman",
    path: previous.path || "",
  });
}

function normalizeManualTextPlacement(value = {}) {
  value ||= {};
  const anchor = [
    "top-left",
    "top-center",
    "top-right",
    "center-left",
    "center",
    "center-right",
    "bottom-left",
    "bottom-center",
    "bottom-right",
  ].includes(value.anchor)
    ? value.anchor
    : "bottom-right";
  return {
    anchor,
    offsetXPx: String(value.offsetXPx ?? "-12"),
    offsetYPx: String(value.offsetYPx ?? "-10"),
  };
}

function normalizeManualEnvironmentOverride(value = {}) {
  value ||= {};
  return {
    floorColor: value?.floorColor
      ? normalizeRgbHexColor(value.floorColor) || "#F2F2F2"
      : null,
  };
}

function defaultManualFraming() {
  return normalizeManualFraming({
    type: "fit",
    target: { type: "visible-objects", objectIds: [] },
    marginRatio: "0.1",
  });
}

function normalizeManualFraming(value = {}) {
  value ||= {};
  return {
    type: "fit",
    target: defaultManualFramingTarget(value.target?.type, value.target),
    marginRatio: String(value.marginRatio ?? "0.1"),
  };
}

function defaultManualFramingTarget(type = "visible-objects", previous = {}) {
  if (type === "whole-scene") {
    return { type: "whole-scene", objectIds: [] };
  }
  if (type === "objects") {
    return {
      type: "objects",
      objectIds: Array.isArray(previous.objectIds) ? previous.objectIds : [],
    };
  }
  return { type: "visible-objects", objectIds: [] };
}

function normalizeManualPixelPadding(value = {}) {
  value ||= {};
  return {
    topPx: String(value.topPx ?? "0"),
    rightPx: String(value.rightPx ?? "0"),
    bottomPx: String(value.bottomPx ?? "0"),
    leftPx: String(value.leftPx ?? "0"),
  };
}

function zeroManualPixelPadding() {
  return { topPx: "0", rightPx: "0", bottomPx: "0", leftPx: "0" };
}

function manualPixelPaddingFromYaml(value = {}) {
  return normalizeManualPixelPadding({
    topPx: value?.top_px ?? "0",
    rightPx: value?.right_px ?? "0",
    bottomPx: value?.bottom_px ?? "0",
    leftPx: value?.left_px ?? "0",
  });
}

function normalizeManualPhysicalPadding(value = {}) {
  value ||= {};
  return {
    top: normalizeSceneDistance(value.top, sceneDistance("0")),
    right: normalizeSceneDistance(value.right, sceneDistance("0")),
    bottom: normalizeSceneDistance(value.bottom, sceneDistance("0")),
    left: normalizeSceneDistance(value.left, sceneDistance("0")),
  };
}

function zeroManualPhysicalPadding() {
  return {
    top: sceneDistance("0"),
    right: sceneDistance("0"),
    bottom: sceneDistance("0"),
    left: sceneDistance("0"),
  };
}

function manualPhysicalPaddingFromYaml(value = {}) {
  return normalizeManualPhysicalPadding({
    top: normalizeSceneDistance(value?.top, sceneDistance("0")),
    right: normalizeSceneDistance(value?.right, sceneDistance("0")),
    bottom: normalizeSceneDistance(value?.bottom, sceneDistance("0")),
    left: normalizeSceneDistance(value?.left, sceneDistance("0")),
  });
}

function normalizeManualCollageContentFit(value) {
  return ["none", "shrink-to-fit", "fit-to-canvas"].includes(value)
    ? value
    : "shrink-to-fit";
}

function defaultManualRenderStyle() {
  return normalizeManualRenderStyle({
    emphasis: { type: "normal" },
    edgeStyle: null,
  });
}

function normalizeManualRenderStyle(value = {}) {
  value ||= {};
  return {
    emphasis: normalizeManualEmphasis(value.emphasis),
    edgeStyle: value.edgeStyle ? normalizedSceneEdgeStyleDraft(value.edgeStyle) : null,
  };
}

function normalizeManualEmphasis(value = {}) {
  value ||= {};
  const type = ["normal", "faded", "transparent", "invisible"].includes(value?.type)
    ? value.type
    : "normal";
  if (type === "faded") {
    return {
      type,
      targetColor: normalizeRgbHexColor(value.targetColor) || "#DBDBDB",
      coefficient: String(value.coefficient ?? "0.7"),
    };
  }
  if (type === "transparent") {
    return {
      type,
      opacity: normalizeMaterialOpacity(value.opacity ?? 0.5),
    };
  }
  return { type };
}

function defaultManualEmphasis(type, previous = {}) {
  if (type === "faded") {
    return normalizeManualEmphasis({
      type,
      targetColor: previous.targetColor || "#DBDBDB",
      coefficient: previous.coefficient ?? "0.7",
    });
  }
  if (type === "transparent") {
    return normalizeManualEmphasis({
      type,
      opacity: previous.opacity ?? 0.5,
    });
  }
  return normalizeManualEmphasis({ type });
}

function defaultManualEdgeStyle() {
  return normalizedSceneEdgeStyleDraft({
    shadingType: "relative",
    lightnessDelta: "-0.25",
  });
}

function manualStyleSourceObject(draft) {
  const normalized = normalizedManualStyleDraft(draft);
  return {
    subassembly: manualSubassemblySourceObject(normalized.subassembly),
    buffer: manualBufferSourceObject(normalized.buffer),
    repetition: manualRepetitionSourceObject(normalized.repetition),
    complex: manualComplexSourceObject(normalized.complex),
    render_style: manualRenderStyleSetSourceObject(normalized.renderStyle),
  };
}

function manualSubassemblySourceObject(value) {
  return {
    scene_preset_id: value.scenePresetId,
    output: manualRenderOutputSourceObject(value.output),
    background: value.background,
    framing: value.framing ? manualFramingSourceObject(value.framing) : null,
    environment: manualEnvironmentOverrideSourceObject(value.environment),
  };
}

function manualBufferSourceObject(value) {
  return {
    view: {
      kind: value.view.kind,
    },
    scene_preset_id: nullableTextValue(value.scenePresetId),
    environment: manualEnvironmentOverrideSourceObject(value.environment),
    tile_output: value.tileOutput ? manualRenderOutputSourceObject(value.tileOutput) : null,
    tile_background: value.tileBackground,
    tile_framing: value.tileFraming ? manualFramingSourceObject(value.tileFraming) : null,
    tile_scale_mode: value.tileScaleMode,
    presentation: manualBufferPresentationSourceObject(value.presentation),
  };
}

function manualBufferPresentationSourceObject(value) {
  const normalized = normalizeManualBufferPresentation(value);
  const source = {
    type: normalized.type,
    count_label: manualCountLabelSourceObject(normalized.countLabel),
    collage_output: normalized.collageOutput
      ? manualRenderOutputSourceObject(normalized.collageOutput)
      : null,
    collage_content_fit: normalized.collageContentFit,
    collage_background: normalized.collageBackground,
    collage_padding: manualPixelPaddingSourceObject(normalized.collagePadding),
  };
  if (normalized.type === "framed-tiles") {
    source.tile = {
      frame: normalized.tile?.frame
        ? manualComplexFrameSourceObject(normalized.tile.frame)
        : null,
    };
    source.layout = manualFramedTileLayoutSourceObject(normalized.layout);
  } else {
    source.layout = manualBufferLayoutSourceObject(normalized.layout);
  }
  source.frame = normalized.frame
    ? manualComplexFrameSourceObject(normalized.frame)
    : null;
  return source;
}

function manualRepetitionSourceObject(value) {
  return {
    presentation: value.presentation,
    hide_original: Boolean(value.hideOriginal),
    count_label: manualCountLabelSourceObject(value.countLabel),
    addition_symbol: manualAdditionSymbolSourceObject(value.additionSymbol),
    scene_preset_id: nullableTextValue(value.scenePresetId),
    environment: manualEnvironmentOverrideSourceObject(value.environment),
    tile_output: value.tileOutput ? manualRenderOutputSourceObject(value.tileOutput) : null,
    tile_background: value.tileBackground,
    tile_framing: value.tileFraming ? manualFramingSourceObject(value.tileFraming) : null,
    frame: value.frame ? manualComplexFrameSourceObject(value.frame) : null,
    collage_output: value.collageOutput
      ? manualRenderOutputSourceObject(value.collageOutput)
      : null,
    collage_content_fit: value.collageContentFit,
    collage_background: value.collageBackground,
    collage_padding: manualPixelPaddingSourceObject(value.collagePadding),
  };
}

function manualComplexSourceObject(value) {
  const normalized = normalizeManualComplex(value);
  return {
    allow: normalized.allow,
    buffer: manualBufferSourceObject(normalized.buffer),
    repetition: manualRepetitionSourceObject(normalized.repetition),
    base_margin_ratio: numberValue(normalized.baseMarginRatio, 0.1),
    buffer_overlay: manualComplexOverlaySourceObject(normalized.bufferOverlay),
    repetition_overlay: manualComplexOverlaySourceObject(
      normalized.repetitionOverlay,
    ),
  };
}

function manualComplexOverlaySourceObject(value) {
  const normalized = normalizeManualComplexOverlay(value);
  return {
    placement: manualImagePlacementSourceObject(normalized.placement),
    scale: numberValue(normalized.scale, 0.35),
    aspect_ratio:
      normalized.aspectRatio === null
        ? null
        : numberValue(normalized.aspectRatio, 1),
  };
}

function manualComplexFrameSourceObject(value) {
  const normalized = normalizeManualComplexFrame(value);
  return {
    border: {
      thickness_px: numberValue(normalized.border.thicknessPx, 1),
      color: normalized.border.color,
      style: normalized.border.style,
    },
    corners: {
      shape: normalized.corners.shape,
      size_px: numberValue(normalized.corners.sizePx, 0),
    },
  };
}

function manualRenderOutputSourceObject(value) {
  const normalized = normalizeManualRenderOutput(value);
  if (normalized.type === "physical") {
    return {
      type: "physical",
      size: {
        width: normalized.size.width,
        height: normalized.size.height,
      },
      resolution: { dpi: positiveIntegerValue(normalized.resolutionDpi, 300) },
      padding: manualPhysicalPaddingSourceObject(normalized.padding),
    };
  }
  return {
    type: "pixel",
    size: {
      width_px: positiveIntegerValue(normalized.size.widthPx, 640),
      height_px: positiveIntegerValue(normalized.size.heightPx, 480),
    },
    padding: manualPixelPaddingSourceObject(normalized.padding),
  };
}

function manualBufferLayoutSourceObject(value) {
  const normalized = defaultManualBufferLayout(value.type, value);
  const result = {
    type: normalized.type,
    spacing_px: nonNegativeIntegerValue(normalized.spacingPx, 24),
  };
  if (normalized.type === "grid") {
    result.columns = positiveIntegerValue(normalized.columns, 2);
  }
  return result;
}

function manualFramedTileLayoutSourceObject(value) {
  const normalized = defaultManualFramedTileLayout(value?.type, value);
  const result = {
    type: normalized.type,
    spacing_px: nonNegativeIntegerValue(normalized.spacingPx, 24),
  };
  result.horizontal_alignment = normalized.horizontalAlignment;
  result.vertical_alignment = normalized.verticalAlignment;
  return result;
}

function manualCountLabelSourceObject(value) {
  const normalized = normalizeManualCountLabel(value);
  return {
    mode: normalized.mode,
    style: manualTextStyleSourceObject(normalized.style),
    placement: manualTextPlacementSourceObject(normalized.placement),
  };
}

function manualAdditionSymbolSourceObject(value) {
  const normalized = normalizeManualAdditionSymbol(value);
  return {
    text: normalized.text,
    style: manualTextStyleSourceObject(normalized.style),
  };
}

function manualTextStyleSourceObject(value) {
  const normalized = normalizeManualTextStyle(value);
  return {
    color: normalized.color,
    font_size_px: positiveIntegerValue(normalized.fontSizePx, 24),
    font: manualFontSourceObject(normalized.font),
  };
}

function manualFontSourceObject(value) {
  const normalized = normalizeManualFont(value);
  if (normalized.type === "system") {
    return {
      type: "system",
      family: normalized.family,
      fallbacks: normalized.fallbacks,
      weight: normalized.weight,
      slant: normalized.slant,
    };
  }
  if (normalized.type === "file") {
    return { type: "file", path: normalized.path };
  }
  return { type: "default" };
}

function manualTextPlacementSourceObject(value) {
  const normalized = normalizeManualTextPlacement(value);
  return {
    anchor: normalized.anchor,
    offset_x_px: integerValue(normalized.offsetXPx, -12),
    offset_y_px: integerValue(normalized.offsetYPx, -10),
  };
}

function manualImagePlacementSourceObject(value) {
  const normalized = normalizeManualImagePlacement(value);
  return {
    anchor: normalized.anchor,
    offset_x_px: integerValue(normalized.offsetXPx, 0),
    offset_y_px: integerValue(normalized.offsetYPx, 0),
  };
}

function manualEnvironmentOverrideSourceObject(value) {
  const normalized = normalizeManualEnvironmentOverride(value);
  return normalized.floorColor
    ? { floor: { color: normalized.floorColor } }
    : null;
}

function manualFramingSourceObject(value) {
  const normalized = normalizeManualFraming(value);
  const target = { type: normalized.target.type };
  if (normalized.target.type === "objects") {
    target.object_ids = normalized.target.objectIds;
  }
  return {
    type: "fit",
    target,
    margin_ratio: numberValue(normalized.marginRatio, 0.1),
  };
}

function manualPixelPaddingSourceObject(value) {
  const normalized = normalizeManualPixelPadding(value);
  return {
    top_px: integerValue(normalized.topPx, 0),
    right_px: integerValue(normalized.rightPx, 0),
    bottom_px: integerValue(normalized.bottomPx, 0),
    left_px: integerValue(normalized.leftPx, 0),
  };
}

function manualPhysicalPaddingSourceObject(value) {
  const normalized = normalizeManualPhysicalPadding(value);
  return {
    top: normalized.top,
    right: normalized.right,
    bottom: normalized.bottom,
    left: normalized.left,
  };
}

function manualRenderStyleSetSourceObject(value) {
  const normalized = normalizeManualRenderStyleSet(value);
  return {
    default: manualRenderStyleSourceObject(normalized.default),
    new: normalized.new ? manualRenderStyleSourceObject(normalized.new) : null,
    old: normalized.old ? manualRenderStyleSourceObject(normalized.old) : null,
    "enactment-base": normalized.enactmentBase
      ? manualRenderStyleSourceObject(normalized.enactmentBase)
      : null,
    "enactment-moving": normalized.enactmentMoving
      ? manualRenderStyleSourceObject(normalized.enactmentMoving)
      : null,
  };
}

function manualRenderStyleSourceObject(value) {
  const normalized = normalizeManualRenderStyle(value);
  return {
    emphasis: manualEmphasisSourceObject(normalized.emphasis),
    edge_style: normalized.edgeStyle
      ? sceneEdgeStyleSourceObject(normalized.edgeStyle)
      : null,
  };
}

function manualEmphasisSourceObject(value) {
  const normalized = normalizeManualEmphasis(value);
  if (normalized.type === "faded") {
    return {
      type: "faded",
      target_color: normalized.targetColor,
      coefficient: numberValue(normalized.coefficient, 0.7),
    };
  }
  if (normalized.type === "transparent") {
    return {
      type: "transparent",
      opacity: numberValue(normalized.opacity, 0.5),
    };
  }
  return { type: normalized.type };
}

function manualStyleSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const normalized = normalizedManualStyleDraft(draft);
  replaceOrInsertRootBlockAfterAny(
    lines,
    "subassembly",
    serializeManualSubassemblyBlock(normalized.subassembly),
    ["tags", "id"],
  );
  replaceOrInsertRootBlock(
    lines,
    "buffer",
    serializeManualBufferBlock(normalized.buffer),
    "subassembly",
  );
  replaceOrInsertRootBlock(
    lines,
    "repetition",
    serializeManualRepetitionBlock(normalized.repetition),
    "buffer",
  );
  replaceOrInsertRootBlock(
    lines,
    "complex",
    serializeManualComplexBlock(normalized.complex),
    "repetition",
  );
  replaceOrInsertRootBlock(
    lines,
    "render_style",
    serializeManualRenderStyleSetBlock(normalized.renderStyle),
    "complex",
  );
  return `${lines.join("\n")}\n`;
}

function serializeManualSubassemblyBlock(value) {
  const lines = ["subassembly:"];
  lines.push(`  scene_preset_id: ${formatYamlScalar(value.scenePresetId)}`);
  lines.push(...serializeManualRenderOutputBlock("output", value.output, 2));
  lines.push(`  background: ${formatYamlQuotedScalar(value.background)}`);
  if (value.framing) {
    lines.push(...serializeManualFramingBlock("framing", value.framing, 2));
  }
  lines.push(...serializeManualEnvironmentOverrideBlock(value.environment, 2));
  return lines;
}

function serializeManualBufferBlock(value) {
  const lines = ["buffer:", "  view:"];
  lines.push(`    kind: ${formatYamlScalar(value.view.kind)}`);
  if (value.scenePresetId) {
    lines.push(`  scene_preset_id: ${formatYamlScalar(value.scenePresetId)}`);
  }
  lines.push(...serializeManualEnvironmentOverrideBlock(value.environment, 2));
  if (value.tileOutput) {
    lines.push(...serializeManualRenderOutputBlock("tile_output", value.tileOutput, 2));
  }
  if (value.tileBackground) {
    lines.push(`  tile_background: ${formatYamlQuotedScalar(value.tileBackground)}`);
  }
  if (value.tileFraming) {
    lines.push(...serializeManualFramingBlock("tile_framing", value.tileFraming, 2));
  }
  lines.push(`  tile_scale_mode: ${formatYamlScalar(value.tileScaleMode)}`);
  lines.push(...serializeManualBufferPresentationBlock(value.presentation, 2));
  return lines;
}

function serializeManualBufferPresentationBlock(value, indent) {
  const normalized = normalizeManualBufferPresentation(value);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const lines = [
    `${prefix}presentation:`,
    `${nested}type: ${formatYamlScalar(normalized.type)}`,
  ];
  if (normalized.type === "framed-tiles") {
    lines.push(`${nested}tile:`);
    if (normalized.tile?.frame) {
      lines.push(...serializeManualComplexFrameBlock(normalized.tile.frame, indent + 4));
    } else {
      lines.push(`${" ".repeat(indent + 4)}frame: null`);
    }
    lines.push(...serializeManualFramedTileLayoutBlock(normalized.layout, indent + 2));
  } else {
    lines.push(...serializeManualBufferLayoutBlock(normalized.layout, indent + 2));
  }
  if (normalized.frame) {
    lines.push(...serializeManualComplexFrameBlock(normalized.frame, indent + 2));
  }
  lines.push(
    ...serializeManualCountLabelBlock(
      "count_label",
      normalized.countLabel,
      indent + 2,
    ),
  );
  if (normalized.collageOutput) {
    lines.push(
      ...serializeManualRenderOutputBlock(
        "collage_output",
        normalized.collageOutput,
        indent + 2,
      ),
    );
  }
  lines.push(
    `${nested}collage_content_fit: ${formatYamlScalar(
      normalized.collageContentFit,
    )}`,
  );
  if (normalized.collageBackground) {
    lines.push(
      `${nested}collage_background: ${formatYamlQuotedScalar(
        normalized.collageBackground,
      )}`,
    );
  }
  lines.push(
    ...serializeManualPixelPaddingBlock(
      "collage_padding",
      normalized.collagePadding,
      indent + 2,
    ),
  );
  return lines;
}

function serializeManualBufferLayoutBlock(value, indent) {
  const normalized = defaultManualBufferLayout(value?.type, value);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const lines = [
    `${prefix}layout:`,
    `${nested}type: ${formatYamlScalar(normalized.type)}`,
    `${nested}spacing_px: ${formatYamlNumberScalar(normalized.spacingPx)}`,
  ];
  if (normalized.type === "grid") {
    lines.push(`${nested}columns: ${formatYamlNumberScalar(normalized.columns)}`);
  }
  return lines;
}

function serializeManualFramedTileLayoutBlock(value, indent) {
  const normalized = defaultManualFramedTileLayout(value?.type, value);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const lines = [
    `${prefix}layout:`,
    `${nested}type: ${formatYamlScalar(normalized.type)}`,
    `${nested}spacing_px: ${formatYamlNumberScalar(normalized.spacingPx)}`,
  ];
  lines.push(
    `${nested}horizontal_alignment: ${formatYamlScalar(
      normalized.horizontalAlignment,
    )}`,
  );
  lines.push(
    `${nested}vertical_alignment: ${formatYamlScalar(
      normalized.verticalAlignment,
    )}`,
  );
  return lines;
}

function serializeManualRepetitionBlock(value) {
  const lines = ["repetition:"];
  lines.push(`  presentation: ${formatYamlScalar(value.presentation)}`);
  if (value.hideOriginal) {
    lines.push("  hide_original: true");
  }
  if (value.scenePresetId) {
    lines.push(`  scene_preset_id: ${formatYamlScalar(value.scenePresetId)}`);
  }
  lines.push(...serializeManualCountLabelBlock("count_label", value.countLabel, 2));
  lines.push(...serializeManualAdditionSymbolBlock(value.additionSymbol, 2));
  lines.push(...serializeManualEnvironmentOverrideBlock(value.environment, 2));
  if (value.tileOutput) {
    lines.push(...serializeManualRenderOutputBlock("tile_output", value.tileOutput, 2));
  }
  if (value.tileBackground) {
    lines.push(`  tile_background: ${formatYamlQuotedScalar(value.tileBackground)}`);
  }
  if (value.tileFraming) {
    lines.push(...serializeManualFramingBlock("tile_framing", value.tileFraming, 2));
  }
  if (value.frame) {
    lines.push(...serializeManualComplexFrameBlock(value.frame, 2));
  }
  if (value.collageOutput) {
    lines.push(...serializeManualRenderOutputBlock("collage_output", value.collageOutput, 2));
  }
  lines.push(`  collage_content_fit: ${formatYamlScalar(value.collageContentFit)}`);
  if (value.collageBackground) {
    lines.push(`  collage_background: ${formatYamlQuotedScalar(value.collageBackground)}`);
  }
  lines.push(...serializeManualPixelPaddingBlock("collage_padding", value.collagePadding, 2));
  return lines;
}

function serializeManualComplexBlock(value) {
  const normalized = normalizeManualComplex(value);
  const lines = ["complex:"];
  lines.push(`  allow: ${formatYamlBoolean(normalized.allow)}`);
  lines.push(...serializeManualBufferBlock(normalized.buffer).map((line, index) =>
    index === 0 ? "  buffer:" : `  ${line}`,
  ));
  lines.push(...serializeManualRepetitionBlock(normalized.repetition).map((line, index) =>
    index === 0 ? "  repetition:" : `  ${line}`,
  ));
  lines.push(
    `  base_margin_ratio: ${formatYamlNumberScalar(
      normalized.baseMarginRatio,
    )}`,
  );
  lines.push(
    ...serializeManualComplexOverlayBlock(
      "buffer_overlay",
      normalized.bufferOverlay,
      2,
    ),
  );
  lines.push(
    ...serializeManualComplexOverlayBlock(
      "repetition_overlay",
      normalized.repetitionOverlay,
      2,
    ),
  );
  return lines;
}

function serializeManualComplexOverlayBlock(key, overlay, indent) {
  const normalized = normalizeManualComplexOverlay(overlay);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const deep = " ".repeat(indent + 4);
  const lines = [`${prefix}${key}:`, `${nested}placement:`];
  lines.push(`${deep}anchor: ${formatYamlScalar(normalized.placement.anchor)}`);
  lines.push(
    `${deep}offset_x_px: ${formatYamlNumberScalar(
      normalized.placement.offsetXPx,
    )}`,
  );
  lines.push(
    `${deep}offset_y_px: ${formatYamlNumberScalar(
      normalized.placement.offsetYPx,
    )}`,
  );
  lines.push(`${nested}scale: ${formatYamlNumberScalar(normalized.scale)}`);
  if (normalized.aspectRatio !== null) {
    lines.push(
      `${nested}aspect_ratio: ${formatYamlNumberScalar(
        normalized.aspectRatio,
      )}`,
    );
  }
  return lines;
}

function serializeManualComplexFrameBlock(frame, indent) {
  const normalized = normalizeManualComplexFrame(frame);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const deep = " ".repeat(indent + 4);
  return [
    `${prefix}frame:`,
    `${nested}border:`,
    `${deep}thickness_px: ${formatYamlNumberScalar(
      normalized.border.thicknessPx,
    )}`,
    `${deep}color: ${formatYamlQuotedScalar(normalized.border.color)}`,
    `${deep}style: ${formatYamlScalar(normalized.border.style)}`,
    `${nested}corners:`,
    `${deep}shape: ${formatYamlScalar(normalized.corners.shape)}`,
    `${deep}size_px: ${formatYamlNumberScalar(normalized.corners.sizePx)}`,
  ];
}

function serializeManualRenderOutputBlock(key, value, indent) {
  const normalized = normalizeManualRenderOutput(value);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const deep = " ".repeat(indent + 4);
  const lines = [`${prefix}${key}:`, `${nested}type: ${formatYamlScalar(normalized.type)}`];
  lines.push(`${nested}size:`);
  if (normalized.type === "physical") {
    lines.push(`${deep}width: ${formatSceneDistance(normalized.size.width)}`);
    lines.push(`${deep}height: ${formatSceneDistance(normalized.size.height)}`);
    lines.push(`${nested}resolution:`);
    lines.push(`${deep}dpi: ${formatYamlNumberScalar(normalized.resolutionDpi)}`);
    if (!manualPhysicalPaddingIsZero(normalized.padding)) {
      lines.push(...serializeManualPhysicalPaddingBlock("padding", normalized.padding, indent + 2));
    }
    return lines;
  }
  lines.push(`${deep}width_px: ${formatYamlNumberScalar(normalized.size.widthPx)}`);
  lines.push(`${deep}height_px: ${formatYamlNumberScalar(normalized.size.heightPx)}`);
  if (!manualPixelPaddingIsZero(normalized.padding)) {
    lines.push(...serializeManualPixelPaddingBlock("padding", normalized.padding, indent + 2));
  }
  return lines;
}

function serializeManualPixelPaddingBlock(key, padding, indent) {
  const normalized = normalizeManualPixelPadding(padding);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  return [
    `${prefix}${key}:`,
    `${nested}top_px: ${formatYamlNumberScalar(normalized.topPx)}`,
    `${nested}right_px: ${formatYamlNumberScalar(normalized.rightPx)}`,
    `${nested}bottom_px: ${formatYamlNumberScalar(normalized.bottomPx)}`,
    `${nested}left_px: ${formatYamlNumberScalar(normalized.leftPx)}`,
  ];
}

function serializeManualPhysicalPaddingBlock(key, padding, indent) {
  const normalized = normalizeManualPhysicalPadding(padding);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  return [
    `${prefix}${key}:`,
    `${nested}top: ${formatSceneDistance(normalized.top)}`,
    `${nested}right: ${formatSceneDistance(normalized.right)}`,
    `${nested}bottom: ${formatSceneDistance(normalized.bottom)}`,
    `${nested}left: ${formatSceneDistance(normalized.left)}`,
  ];
}

function manualPixelPaddingIsZero(padding) {
  const normalized = normalizeManualPixelPadding(padding);
  return ["topPx", "rightPx", "bottomPx", "leftPx"].every(
    (key) => Number(normalized[key]) === 0,
  );
}

function manualPhysicalPaddingIsZero(padding) {
  const normalized = normalizeManualPhysicalPadding(padding);
  return ["top", "right", "bottom", "left"].every(
    (key) => Number(normalized[key].value) === 0,
  );
}

function serializeManualEnvironmentOverrideBlock(environment, indent) {
  const normalized = normalizeManualEnvironmentOverride(environment);
  if (!normalized.floorColor) {
    return [];
  }
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const deep = " ".repeat(indent + 4);
  return [
    `${prefix}environment:`,
    `${nested}floor:`,
    `${deep}color: ${formatYamlQuotedScalar(normalized.floorColor)}`,
  ];
}

function serializeManualFramingBlock(key, framing, indent) {
  const normalized = normalizeManualFraming(framing);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const deep = " ".repeat(indent + 4);
  const lines = [
    `${prefix}${key}:`,
    `${nested}type: fit`,
    `${nested}target:`,
    `${deep}type: ${formatYamlScalar(normalized.target.type)}`,
  ];
  if (normalized.target.type === "objects") {
    if (normalized.target.objectIds.length === 0) {
      lines.push(`${deep}object_ids: []`);
    } else {
      lines.push(`${deep}object_ids:`);
      for (const objectId of normalized.target.objectIds) {
        lines.push(`${deep}  - ${formatYamlScalar(objectId)}`);
      }
    }
  }
  lines.push(`${nested}margin_ratio: ${formatYamlNumberScalar(normalized.marginRatio)}`);
  return lines;
}

function serializeManualCountLabelBlock(key, countLabel, indent) {
  const normalized = normalizeManualCountLabel(countLabel);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const lines = [`${prefix}${key}:`, `${nested}mode: ${formatYamlScalar(normalized.mode)}`];
  lines.push(...serializeManualTextStyleBlock("style", normalized.style, indent + 2));
  lines.push(...serializeManualTextPlacementBlock("placement", normalized.placement, indent + 2));
  return lines;
}

function serializeManualAdditionSymbolBlock(value, indent) {
  const normalized = normalizeManualAdditionSymbol(value);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const lines = [
    `${prefix}addition_symbol:`,
    `${nested}text: ${formatYamlQuotedScalar(normalized.text)}`,
  ];
  lines.push(...serializeManualTextStyleBlock("style", normalized.style, indent + 2));
  return lines;
}

function serializeManualTextStyleBlock(key, style, indent) {
  const normalized = normalizeManualTextStyle(style);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const lines = [
    `${prefix}${key}:`,
    `${nested}color: ${formatYamlQuotedScalar(normalized.color)}`,
    `${nested}font_size_px: ${formatYamlNumberScalar(normalized.fontSizePx)}`,
  ];
  lines.push(...serializeManualFontBlock("font", normalized.font, indent + 2));
  return lines;
}

function serializeManualFontBlock(key, font, indent) {
  const normalized = normalizeManualFont(font);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const lines = [`${prefix}${key}:`, `${nested}type: ${formatYamlScalar(normalized.type)}`];
  if (normalized.type === "system") {
    lines.push(`${nested}family: ${formatYamlScalar(normalized.family)}`);
    if (normalized.fallbacks.length === 0) {
      lines.push(`${nested}fallbacks: []`);
    } else {
      lines.push(`${nested}fallbacks:`);
      for (const fallback of normalized.fallbacks) {
        lines.push(`${nested}  - ${formatYamlScalar(fallback)}`);
      }
    }
    lines.push(`${nested}weight: ${formatYamlScalar(normalized.weight)}`);
    lines.push(`${nested}slant: ${formatYamlScalar(normalized.slant)}`);
  } else if (normalized.type === "file") {
    lines.push(`${nested}path: ${formatYamlQuotedScalar(normalized.path)}`);
  }
  return lines;
}

function serializeManualTextPlacementBlock(key, placement, indent) {
  const normalized = normalizeManualTextPlacement(placement);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  return [
    `${prefix}${key}:`,
    `${nested}anchor: ${formatYamlScalar(normalized.anchor)}`,
    `${nested}offset_x_px: ${formatYamlNumberScalar(normalized.offsetXPx)}`,
    `${nested}offset_y_px: ${formatYamlNumberScalar(normalized.offsetYPx)}`,
  ];
}

function serializeManualRenderStyleSetBlock(value) {
  const normalized = normalizeManualRenderStyleSet(value);
  const lines = ["render_style:"];
  lines.push(...serializeManualRenderStyleBlock("default", normalized.default, 2));
  if (normalized.new) {
    lines.push(...serializeManualRenderStyleBlock("new", normalized.new, 2));
  }
  if (normalized.old) {
    lines.push(...serializeManualRenderStyleBlock("old", normalized.old, 2));
  }
  if (normalized.enactmentBase) {
    lines.push(
      ...serializeManualRenderStyleBlock(
        "enactment-base",
        normalized.enactmentBase,
        2,
      ),
    );
  }
  if (normalized.enactmentMoving) {
    lines.push(
      ...serializeManualRenderStyleBlock(
        "enactment-moving",
        normalized.enactmentMoving,
        2,
      ),
    );
  }
  return lines;
}

function serializeManualRenderStyleBlock(key, style, indent) {
  const normalized = normalizeManualRenderStyle(style);
  const prefix = " ".repeat(indent);
  const lines = [`${prefix}${key}:`];
  lines.push(...serializeManualEmphasisBlock(normalized.emphasis, indent + 2));
  if (normalized.edgeStyle) {
    lines.push(...serializeManualEdgeStyleBlock(normalized.edgeStyle, indent + 2));
  }
  return lines;
}

function serializeManualEmphasisBlock(emphasis, indent) {
  const normalized = normalizeManualEmphasis(emphasis);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const lines = [
    `${prefix}emphasis:`,
    `${nested}type: ${formatYamlScalar(normalized.type)}`,
  ];
  if (normalized.type === "faded") {
    lines.push(`${nested}target_color: ${formatYamlQuotedScalar(normalized.targetColor)}`);
    lines.push(`${nested}coefficient: ${formatYamlNumberScalar(normalized.coefficient)}`);
  } else if (normalized.type === "transparent") {
    lines.push(`${nested}opacity: ${formatYamlNumberScalar(normalized.opacity)}`);
  }
  return lines;
}

function serializeManualEdgeStyleBlock(edgeStyle, indent) {
  const normalized = normalizedSceneEdgeStyleDraft(edgeStyle);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const deep = " ".repeat(indent + 4);
  const lines = [`${prefix}edge_style:`, `${nested}shading:`];
  lines.push(`${deep}type: ${formatYamlScalar(normalized.shadingType)}`);
  if (normalized.shadingType === "fixed") {
    lines.push(
      `${deep}color: ${formatYamlQuotedScalar(
        rgbaHexFromRgbAndOpacity(normalized.fixedColor, normalized.fixedOpacity),
      )}`,
    );
  } else if (normalized.shadingType === "relative") {
    lines.push(`${deep}lightness_delta: ${formatYamlNumberScalar(normalized.lightnessDelta)}`);
  }
  lines.push(`${nested}crease_angle_degrees: ${formatYamlNumberScalar(normalized.creaseAngleDegrees)}`);
  lines.push(`${nested}include_boundary_edges: ${formatYamlBoolean(normalized.includeBoundaryEdges)}`);
  lines.push(`${nested}surface_offset_mm: ${formatYamlNumberScalar(normalized.surfaceOffsetMm)}`);
  lines.push(
    `${nested}width_mm: ${
      normalized.widthMm === null ? "null" : formatYamlNumberScalar(normalized.widthMm)
    }`,
  );
  return lines;
}

function manualStyleDetailDataFromDraft(tab, draft) {
  const normalized = normalizedManualStyleDraft(draft);
  return {
    subassembly: {
      scene_preset: assetReferenceDetail(
        tab,
        "scene-preset",
        normalized.subassembly.scenePresetId,
      ),
      background: normalized.subassembly.background,
    },
    buffer: {
      scene_preset: normalized.buffer.scenePresetId
        ? assetReferenceDetail(tab, "scene-preset", normalized.buffer.scenePresetId)
        : null,
      view: normalized.buffer.view,
      presentation: normalized.buffer.presentation,
    },
    repetition: {
      scene_preset: normalized.repetition.scenePresetId
        ? assetReferenceDetail(
            tab,
            "scene-preset",
            normalized.repetition.scenePresetId,
          )
        : null,
      presentation: normalized.repetition.presentation,
      hide_original: normalized.repetition.hideOriginal,
      frame: normalized.repetition.frame,
    },
    complex: {
      allow: normalized.complex.allow,
      buffer: normalized.complex.buffer,
      repetition: normalized.complex.repetition,
      base_margin_ratio: normalized.complex.baseMarginRatio,
      buffer_overlay: normalized.complex.bufferOverlay,
      repetition_overlay: normalized.complex.repetitionOverlay,
    },
    render_style: normalized.renderStyle,
  };
}

function parseSimpleYamlDocument(content) {
  const lines = content
    .replaceAll("\r\n", "\n")
    .split("\n")
    .map((line) => {
      const clean = stripYamlInlineComment(line);
      return {
        indent: clean.match(/^\s*/)?.[0].length || 0,
        text: clean.trim(),
      };
    })
    .filter((line) => line.text && !line.text.startsWith("#"));
  if (lines.length === 0) {
    return {};
  }
  return parseSimpleYamlBlock(lines, 0, lines[0].indent).value || {};
}

function parseSimpleYamlBlock(lines, index, indent) {
  if (index >= lines.length) {
    return { value: {}, index };
  }
  if (lines[index].indent < indent) {
    return { value: {}, index };
  }
  if (lines[index].text.startsWith("- ")) {
    return parseSimpleYamlList(lines, index, indent);
  }
  return parseSimpleYamlMap(lines, index, indent);
}

function parseSimpleYamlMap(lines, index, indent) {
  const result = {};
  let cursor = index;
  while (cursor < lines.length) {
    const line = lines[cursor];
    if (line.indent < indent) {
      break;
    }
    if (line.indent !== indent || line.text.startsWith("- ")) {
      break;
    }
    const match = line.text.match(/^([^:]+):\s*(.*?)\s*$/);
    if (!match) {
      cursor += 1;
      continue;
    }
    const [, key, rawValue] = match;
    if (rawValue) {
      result[key] = parseSimpleYamlScalar(rawValue);
      cursor += 1;
      continue;
    }
    const next = lines[cursor + 1];
    if (
      next &&
      (next.indent > indent ||
        (next.indent === indent && next.text.startsWith("- ")))
    ) {
      const parsed = parseSimpleYamlBlock(lines, cursor + 1, next.indent);
      result[key] = parsed.value;
      cursor = parsed.index;
    } else {
      result[key] = {};
      cursor += 1;
    }
  }
  return { value: result, index: cursor };
}

function parseSimpleYamlList(lines, index, indent) {
  const result = [];
  let cursor = index;
  while (cursor < lines.length) {
    const line = lines[cursor];
    if (line.indent < indent) {
      break;
    }
    if (line.indent !== indent || !line.text.startsWith("- ")) {
      break;
    }
    const rest = line.text.slice(2).trim();
    if (!rest) {
      const next = lines[cursor + 1];
      if (next && next.indent > indent) {
        const parsed = parseSimpleYamlBlock(lines, cursor + 1, next.indent);
        result.push(parsed.value);
        cursor = parsed.index;
      } else {
        result.push(null);
        cursor += 1;
      }
      continue;
    }
    const fieldMatch = rest.match(/^([^:]+):\s*(.*?)\s*$/);
    if (fieldMatch) {
      const item = {};
      const [, key, rawValue] = fieldMatch;
      cursor += 1;
      const next = lines[cursor];
      if (!rawValue && next && next.indent > indent + 2) {
        const parsed = parseSimpleYamlBlock(lines, cursor, next.indent);
        item[key] = parsed.value;
        cursor = parsed.index;
        const rest = lines[cursor];
        if (rest && rest.indent > indent) {
          const restParsed = parseSimpleYamlBlock(lines, cursor, rest.indent);
          Object.assign(item, restParsed.value);
          cursor = restParsed.index;
        }
      } else {
        item[key] = rawValue ? parseSimpleYamlScalar(rawValue) : {};
      }
      const rest = lines[cursor];
      if (rest && rest.indent > indent) {
        const parsed = parseSimpleYamlBlock(lines, cursor, rest.indent);
        Object.assign(item, parsed.value);
        cursor = parsed.index;
      }
      result.push(item);
      continue;
    }
    result.push(parseSimpleYamlScalar(rest));
    cursor += 1;
  }
  return { value: result, index: cursor };
}

function parseSimpleYamlScalar(rawValue) {
  const value = stripYamlInlineComment(rawValue).trim();
  if (value === "[]") {
    return [];
  }
  if (value === "null" || value === "~") {
    return null;
  }
  if (value === "true") {
    return true;
  }
  if (value === "false") {
    return false;
  }
  if (value.startsWith("{") && value.endsWith("}")) {
    return parseSimpleYamlFlowMap(value);
  }
  return parseYamlScalar(value);
}

function parseSimpleYamlFlowMap(rawValue) {
  const body = rawValue.slice(1, -1).trim();
  if (!body) {
    return {};
  }
  const result = {};
  for (const part of splitSimpleYamlFlowParts(body)) {
    const match = part.match(/^([^:]+):\s*(.*?)\s*$/);
    if (match) {
      result[match[1].trim()] = parseSimpleYamlScalar(match[2]);
    }
  }
  return result;
}

function splitSimpleYamlFlowParts(body) {
  const parts = [];
  let current = "";
  let quote = null;
  for (const char of body) {
    if ((char === "\"" || char === "'") && !quote) {
      quote = char;
    } else if (char === quote) {
      quote = null;
    }
    if (char === "," && !quote) {
      parts.push(current.trim());
      current = "";
    } else {
      current += char;
    }
  }
  if (current.trim()) {
    parts.push(current.trim());
  }
  return parts;
}

function transformTemplateDraft(tab) {
  const pending = pendingStructuredDraft(tab, "transform-template");
  if (pending) {
    return normalizedTransformTemplateDraft(pending);
  }
  return transformTemplateFallbackDraft(tab);
}

function transformTemplateFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return {
    steps: normalizedTransformationSteps(data.transformation_steps || []),
  };
}

function parseTransformTemplateSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  const result = { steps: null };
  const block = rootYamlBlock(lines, "transformation");
  if (!block) {
    return result;
  }
  result.steps = parseTransformationSteps(lines.slice(block.start + 1, block.end));
  return result;
}

function parseTransformationSteps(blockLines) {
  const steps = [];
  let current = null;
  let section = null;
  const hasEmptySteps = blockLines.some((line) =>
    /^\s*steps:\s*\[\]\s*$/.test(stripYamlInlineComment(line)),
  );
  for (const line of blockLines) {
    const trimmed = stripYamlInlineComment(line).trim();
    if (!trimmed || trimmed === "steps:" || trimmed === "steps: []") {
      continue;
    }
    const stepMatch = trimmed.match(/^-\s+type:\s*(.*?)\s*$/);
    if (stepMatch) {
      current = defaultTransformationStep(parseYamlScalar(stepMatch[1]));
      steps.push(current);
      section = null;
      continue;
    }
    if (!current) {
      continue;
    }
    const fieldMatch = trimmed.match(/^([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$/);
    if (!fieldMatch) {
      continue;
    }
    const [, key, rawValue] = fieldMatch;
    if (!rawValue) {
      if (key === "vector" && current.type === "translation") {
        section = "translation-vector";
      } else if (key === "origin") {
        section = "axis-origin";
      } else if (
        (key === "vector" || key === "direction") &&
        current.type === "rotation"
      ) {
        section = "axis-direction";
      } else if (key === "axis") {
        section = "axis";
      }
      continue;
    }
    const value = parseYamlScalar(rawValue);
    if (current.type === "translation" && ["dx", "dy", "dz"].includes(key)) {
      current.vector[key] = value;
      continue;
    }
    if (current.type === "rotation") {
      if (key === "angle") {
        current.angle = value;
      } else if (section === "axis-origin" && ["x", "y", "z"].includes(key)) {
        current.axis.origin[key] = value;
      } else if (
        section === "axis-direction" &&
        ["dx", "dy", "dz"].includes(key)
      ) {
        current.axis.direction[key] = value;
      }
    }
  }
  return steps.length > 0 || hasEmptySteps ? steps : [];
}

function applyTransformTemplateDraft(tab, draft, status, options = {}) {
  const normalized = normalizedTransformTemplateDraft(draft);
  applyStructuredAssetDraft(
    tab,
    transformTemplateSourceObject(normalized),
    transformTemplateDetailDataFromDraft(normalized),
    status,
    {
      ...options,
      draftKey: "transform-template",
      normalizedDraft: normalized,
    },
  );
}

function normalizedTransformTemplateDraft(draft) {
  return {
    steps: normalizedTransformationSteps(draft.steps || []),
  };
}

function normalizedTransformationSteps(steps) {
  return (steps || []).map((step) => normalizeTransformationStep(step));
}

function normalizeTransformationStep(step) {
  if (step?.type === "translation") {
    return {
      type: "translation",
      vector: {
        dx: step.vector?.dx || "0 mm",
        dy: step.vector?.dy || "0 mm",
        dz: step.vector?.dz || "0 mm",
      },
    };
  }
  if (step?.type === "rotation") {
    return {
      type: "rotation",
      axis: {
        origin: {
          x: step.axis?.origin?.x || "0",
          y: step.axis?.origin?.y || "0",
          z: step.axis?.origin?.z || "0",
        },
        direction: {
          dx:
            step.axis?.direction?.dx ||
            step.axis?.vector?.dx ||
            "0",
          dy:
            step.axis?.direction?.dy ||
            step.axis?.vector?.dy ||
            "0",
          dz:
            step.axis?.direction?.dz ||
            step.axis?.vector?.dz ||
            "1",
        },
      },
      angle: step.angle || "0 deg",
    };
  }
  return { type: "identity" };
}

function defaultTransformationStep(type) {
  return normalizeTransformationStep({ type });
}

function cloneTransformationSteps(steps) {
  return normalizedTransformationSteps(steps).map((step) =>
    JSON.parse(JSON.stringify(step)),
  );
}

function setTransformationStepFormula(step, path, value) {
  let target = step;
  for (const segment of path.slice(0, -1)) {
    target = target?.[segment];
  }
  if (target) {
    target[path.at(-1)] = value;
  }
}

function transformTemplateSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const transformation = serializeTransformationBlock(draft);
  const existing = rootYamlBlock(lines, "transformation");
  if (existing) {
    lines.splice(existing.start, existing.end - existing.start, ...transformation);
  } else {
    const idIndex = lines.findIndex((line) => line.startsWith("id:"));
    lines.splice(idIndex >= 0 ? idIndex + 1 : 0, 0, ...transformation);
  }
  return `${lines.join("\n")}\n`;
}

function transformTemplateSourceObject(draft) {
  return {
    transformation: transformationSourceObject(draft),
  };
}

function serializeTransformationBlock(draft, key = "transformation", indent = 0) {
  const steps = normalizedTransformationSteps(draft.steps || []);
  const baseIndent = " ".repeat(indent);
  const stepIndent = " ".repeat(indent + 2);
  const fieldIndent = " ".repeat(indent + 4);
  const valueIndent = " ".repeat(indent + 6);
  const nestedValueIndent = " ".repeat(indent + 8);
  if (steps.length === 0) {
    return [`${baseIndent}${key}:`, `${stepIndent}steps: []`];
  }
  const lines = [`${baseIndent}${key}:`, `${stepIndent}steps:`];
  for (const step of steps) {
    lines.push(`${stepIndent}- type: ${formatYamlScalar(step.type)}`);
    if (step.type === "translation") {
      lines.push(`${fieldIndent}vector:`);
      lines.push(`${valueIndent}dx: ${formatYamlFormulaScalar(step.vector.dx)}`);
      lines.push(`${valueIndent}dy: ${formatYamlFormulaScalar(step.vector.dy)}`);
      lines.push(`${valueIndent}dz: ${formatYamlFormulaScalar(step.vector.dz)}`);
    } else if (step.type === "rotation") {
      lines.push(`${fieldIndent}axis:`);
      lines.push(`${valueIndent}origin:`);
      lines.push(`${nestedValueIndent}x: ${formatYamlFormulaScalar(step.axis.origin.x)}`);
      lines.push(`${nestedValueIndent}y: ${formatYamlFormulaScalar(step.axis.origin.y)}`);
      lines.push(`${nestedValueIndent}z: ${formatYamlFormulaScalar(step.axis.origin.z)}`);
      lines.push(`${valueIndent}vector:`);
      lines.push(`${nestedValueIndent}dx: ${formatYamlFormulaScalar(step.axis.direction.dx)}`);
      lines.push(`${nestedValueIndent}dy: ${formatYamlFormulaScalar(step.axis.direction.dy)}`);
      lines.push(`${nestedValueIndent}dz: ${formatYamlFormulaScalar(step.axis.direction.dz)}`);
      lines.push(`${fieldIndent}angle: ${formatYamlFormulaScalar(step.angle)}`);
    }
  }
  return lines;
}

function transformationSourceObject(draft) {
  return {
    steps: normalizedTransformationSteps(draft.steps || []).map(
      transformationStepSourceObject,
    ),
  };
}

function transformationStepSourceObject(step) {
  const normalized = normalizeTransformationStep(step);
  if (normalized.type === "translation") {
    return {
      type: "translation",
      vector: { ...normalized.vector },
    };
  }
  if (normalized.type === "rotation") {
    return {
      type: "rotation",
      axis: {
        origin: { ...normalized.axis.origin },
        vector: { ...normalized.axis.direction },
      },
      angle: normalized.angle,
    };
  }
  return { type: "identity" };
}

function transformTemplateDetailDataFromDraft(draft) {
  const steps = normalizedTransformationSteps(draft.steps || []);
  return {
    transformation_steps: cloneTransformationSteps(steps),
    preview: {
      type: "transformation",
      steps: steps.map(transformTemplatePreviewStepFromDraft),
    },
  };
}

function transformTemplatePreviewStepFromDraft(step) {
  if (step.type === "translation") {
    return {
      type: "translation",
      label: "Translation",
      parameters: [
        `dx: ${step.vector.dx}`,
        `dy: ${step.vector.dy}`,
        `dz: ${step.vector.dz}`,
      ],
    };
  }
  if (step.type === "rotation") {
    return {
      type: "rotation",
      label: "Rotation",
      parameters: [
        `origin: (${step.axis.origin.x}, ${step.axis.origin.y}, ${step.axis.origin.z})`,
        `axis: (${step.axis.direction.dx}, ${step.axis.direction.dy}, ${step.axis.direction.dz})`,
        `angle: ${step.angle}`,
      ],
    };
  }
  return {
    type: "identity",
    label: "Identity",
    parameters: [],
  };
}

function brickGeometryDraft(tab) {
  const pending = pendingStructuredDraft(tab, "brick-geometry");
  if (pending) {
    return cloneBrickGeometryDraft(pending);
  }
  const cached = tab.companionState?.brickGeometryDraft;
  if (cached?.content === tab.content) {
    return cloneBrickGeometryDraft(cached.draft);
  }
  const draft = brickGeometryFallbackDraft(tab);
  cacheBrickGeometryDraft(tab, draft);
  return cloneBrickGeometryDraft(draft);
}

function brickGeometryFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return normalizedBrickGeometryDraft({
    filename: data.filename || data.model_file || "",
    offsetSteps: data.offset_steps || [],
    connections: (data.connections || []).map((connection) => ({
      name: connection.name || "",
      connectionPortId:
        connection.connection_port_id || connection.port?.asset_id || "",
      offsetSteps: connection.offset_steps || [],
    })),
  });
}

function parseBrickGeometrySource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  const result = {
    filename: null,
    offsetSteps: null,
    connections: null,
  };
  for (const line of lines) {
    const match = line.match(/^filename:\s*(.*?)\s*$/);
    if (match) {
      result.filename = parseYamlScalar(match[1]);
      break;
    }
  }
  const offsetBlock = rootYamlBlock(lines, "offset");
  if (offsetBlock) {
    result.offsetSteps = parseTransformationSteps(
      lines.slice(offsetBlock.start + 1, offsetBlock.end),
    );
  }
  const connectionsBlock = rootYamlBlock(lines, "connections");
  if (connectionsBlock) {
    result.connections = parseBrickGeometryConnections(
      lines.slice(connectionsBlock.start + 1, connectionsBlock.end),
    );
  }
  return result;
}

function parseBrickGeometryConnections(lines) {
  if (lines.some((line) => /^\s*\[\]\s*$/.test(stripYamlInlineComment(line)))) {
    return [];
  }
  const connections = [];
  let current = null;
  let offsetLines = [];
  const finishCurrent = () => {
    if (!current) {
      return;
    }
    current.offsetSteps = parseTransformationSteps(offsetLines);
    connections.push(current);
  };
  for (const line of lines) {
    const trimmed = stripYamlInlineComment(line).trim();
    if (!trimmed) {
      continue;
    }
    const itemMatch = trimmed.match(/^-\s+name:\s*(.*?)\s*$/);
    if (itemMatch) {
      finishCurrent();
      current = defaultBrickGeometryConnection(
        "",
        parseYamlScalar(itemMatch[1]),
      );
      offsetLines = [];
      continue;
    }
    if (!current) {
      continue;
    }
    const portMatch = trimmed.match(/^connection_port_id:\s*(.*?)\s*$/);
    if (portMatch) {
      current.connectionPortId = parseYamlScalar(portMatch[1]);
      continue;
    }
    if (trimmed === "offset:" || trimmed === "offset: []") {
      continue;
    }
    if (countLeadingSpaces(line) >= 2) {
      offsetLines.push(line);
    }
  }
  finishCurrent();
  return connections;
}

function applyBrickGeometryDraft(tab, draft, status, options = {}) {
  const normalized = normalizedBrickGeometryDraft(draft);
  applyStructuredAssetDraft(
    tab,
    brickGeometrySourceObject(normalized),
    brickGeometryDetailDataFromDraft(tab, normalized),
    status,
    {
      ...options,
      draftKey: "brick-geometry",
      normalizedDraft: normalized,
      onApplied: (result) => {
        cacheBrickGeometryDraft(tab, normalized);
        if (typeof options.onApplied === "function") {
          options.onApplied(result);
        }
      },
    },
  );
  cacheBrickGeometryDraft(tab, normalized);
}

function cacheBrickGeometryDraft(tab, draft) {
  tab.companionState ||= {};
  tab.companionState.brickGeometryDraft = {
    content: tab.content,
    draft: cloneBrickGeometryDraft(draft),
  };
}

function normalizedBrickGeometryDraft(draft) {
  return {
    filename: draft.filename || "",
    offsetSteps: normalizedTransformationSteps(draft.offsetSteps || []),
    connections: (draft.connections || []).map((connection) =>
      normalizeBrickGeometryConnection(connection),
    ),
  };
}

function normalizeBrickGeometryConnection(connection) {
  return {
    uiKey: connection.uiKey || nextBrickGeometryConnectionKey(),
    name: connection.name || "",
    connectionPortId:
      connection.connectionPortId ||
      connection.connection_port_id ||
      connection.port?.asset_id ||
      "",
    offsetSteps: normalizedTransformationSteps(
      connection.offsetSteps || connection.offset_steps || [],
    ),
  };
}

function defaultBrickGeometryConnection(connectionPortId = "", name = "") {
  return normalizeBrickGeometryConnection({
    name: name || connectionPortId || "",
    connectionPortId,
    offsetSteps: [],
  });
}

function nextBrickGeometryConnectionKey() {
  return `connection-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function cloneBrickGeometryDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedBrickGeometryDraft(draft)));
}

function brickGeometrySourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const normalized = normalizedBrickGeometryDraft(draft);
  replaceOrInsertRootScalar(lines, "filename", normalized.filename, "id");
  replaceOrInsertRootBlock(
    lines,
    "offset",
    serializeTransformationBlock({ steps: normalized.offsetSteps }, "offset"),
    "filename",
  );
  replaceOrInsertRootBlock(
    lines,
    "connections",
    serializeBrickGeometryConnections(normalized.connections),
    "offset",
  );
  return `${lines.join("\n")}\n`;
}

function brickGeometrySourceObject(draft) {
  const normalized = normalizedBrickGeometryDraft(draft);
  return {
    filename: normalized.filename,
    offset: transformationSourceObject({ steps: normalized.offsetSteps }),
    connections: normalized.connections.map((connection) => ({
      name: connection.name,
      offset: transformationSourceObject({ steps: connection.offsetSteps }),
      connection_port_id: connection.connectionPortId,
    })),
  };
}

function serializeBrickGeometryConnections(connections) {
  if (!connections || connections.length === 0) {
    return ["connections: []"];
  }
  const lines = ["connections:"];
  for (const connection of connections) {
    lines.push(`- name: ${formatYamlScalar(connection.name)}`);
    lines.push(
      ...serializeTransformationBlock(
        { steps: connection.offsetSteps || [] },
        "offset",
        2,
      ),
    );
    lines.push(
      `  connection_port_id: ${formatYamlScalar(connection.connectionPortId)}`,
    );
  }
  return lines;
}

function brickGeometryDetailDataFromDraft(tab, draft) {
  const normalized = normalizedBrickGeometryDraft(draft);
  return {
    filename: normalized.filename,
    model_file: normalized.filename,
    offset_steps: cloneTransformationSteps(normalized.offsetSteps),
    connections: normalized.connections.map((connection) => ({
      name: connection.name,
      connection_port_id: connection.connectionPortId,
      port: assetReferenceDetail(tab, "connection-port", connection.connectionPortId),
      offset_steps: cloneTransformationSteps(connection.offsetSteps),
    })),
  };
}

function countLeadingSpaces(value) {
  return value.length - value.trimStart().length;
}

function setupBrickGeometryConnectionDragSource(element, tab, index) {
  element.draggable = true;
  element.addEventListener("dragstart", (event) => {
    const row = element.closest(".brick-geometry-connection-editor");
    if (row) {
      const rect = row.getBoundingClientRect();
      event.dataTransfer.setDragImage(
        row,
        event.clientX - rect.left,
        event.clientY - rect.top,
      );
    }
    const payload = { tabId: tab.tabId, index };
    state.activeBrickGeometryConnectionDrag = payload;
    event.dataTransfer.effectAllowed = "copyMove";
    event.dataTransfer.setData(
      brickGeometryConnectionDragMimeType,
      JSON.stringify(payload),
    );
    row?.classList.add("dragging");
  });
  element.addEventListener("dragend", () => {
    element.closest(".brick-geometry-connection-editor")?.classList.remove("dragging");
    state.activeBrickGeometryConnectionDrag = null;
  });
}

function setupBrickGeometryConnectionDropTarget(zone, tab, draft, index, options = {}) {
  const leaveTarget = () => {
    zone.classList.remove("drag-over", "drag-rejected");
  };
  const dropMode = (event) => brickGeometryConnectionDropMode(event, tab);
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
      const payload = brickGeometryConnectionDropPayload(event);
      if (!payload || payload.tabId !== tab.tabId) {
        return;
      }
      const currentDraft = brickGeometryDraft(tab);
      const targetIndex =
        internalDropBehavior === "copy" ? currentDraft.connections.length : index;
      applyBrickGeometryDraft(
        tab,
        internalDropBehavior === "copy"
          ? copyBrickGeometryConnection(currentDraft, payload.index, targetIndex)
          : moveBrickGeometryConnection(currentDraft, payload.index, targetIndex),
        internalDropBehavior === "copy"
          ? "Connection port copied."
          : "Connection port moved.",
      );
      return;
    }
    const payload = assetDropPayload(event);
    if (!payload || payload.asset_type !== "connection-port") {
      return;
    }
    const currentDraft = brickGeometryDraft(tab);
    applyBrickGeometryDraft(
      tab,
      insertBrickGeometryConnection(currentDraft, index, payload.asset_id),
      "Connection port added.",
    );
  });
}

function setupBrickGeometryConnectionRowDropTarget(row, tab, draft, index) {
  const leaveTarget = () => {
    row.classList.remove("drag-over", "drag-rejected");
  };
  const dropMode = (event) => brickGeometryConnectionRowDropMode(event, tab);
  row.addEventListener("dragenter", (event) => {
    const mode = dropMode(event);
    if (!mode) {
      return;
    }
    row.classList.toggle("drag-over", mode !== "rejected");
    row.classList.toggle("drag-rejected", mode === "rejected");
  });
  row.addEventListener("dragover", (event) => {
    const mode = dropMode(event);
    if (!mode) {
      return;
    }
    if (mode !== "rejected") {
      event.preventDefault();
      event.dataTransfer.dropEffect = mode;
    } else {
      event.dataTransfer.dropEffect = "none";
    }
    row.classList.toggle("drag-over", mode !== "rejected");
    row.classList.toggle("drag-rejected", mode === "rejected");
  });
  row.addEventListener("dragleave", (event) => {
    if (!row.contains(event.relatedTarget)) {
      leaveTarget();
    }
  });
  row.addEventListener("drop", (event) => {
    const mode = dropMode(event);
    leaveTarget();
    if (!mode || mode === "rejected") {
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    const targetIndex = brickGeometryConnectionRowDropIndex(row, event, index);
    if (mode === "move") {
      const payload = brickGeometryConnectionDropPayload(event);
      if (!payload || payload.tabId !== tab.tabId) {
        return;
      }
      applyBrickGeometryDraft(
        tab,
        moveBrickGeometryConnection(
          brickGeometryDraft(tab),
          payload.index,
          targetIndex,
        ),
        "Connection port moved.",
      );
      return;
    }
    const payload = assetDropPayload(event);
    if (!payload || payload.asset_type !== "connection-port") {
      return;
    }
    applyBrickGeometryDraft(
      tab,
      insertBrickGeometryConnection(
        brickGeometryDraft(tab),
        targetIndex,
        payload.asset_id,
      ),
      "Connection port added.",
    );
  });
}

function brickGeometryConnectionDropMode(event, tab) {
  if (eventHasBrickGeometryConnectionDrag(event)) {
    const payload = brickGeometryConnectionDropPayload(event);
    return payload?.tabId === tab.tabId ? "move" : "rejected";
  }
  if (eventHasAssetDrag(event)) {
    return assetDropAccepted(event, ["connection-port"]) ? "copy" : "rejected";
  }
  return null;
}

function brickGeometryConnectionRowDropMode(event, tab) {
  if (eventHasBrickGeometryConnectionDrag(event)) {
    const payload = brickGeometryConnectionDropPayload(event);
    return payload?.tabId === tab.tabId ? "move" : "rejected";
  }
  if (eventHasAssetDrag(event) && assetDropAccepted(event, ["connection-port"])) {
    return "copy";
  }
  return null;
}

function brickGeometryConnectionRowDropIndex(row, event, index) {
  const rect = row.getBoundingClientRect();
  return event.clientY < rect.top + rect.height / 2 ? index : index + 1;
}

function eventHasBrickGeometryConnectionDrag(event) {
  return (
    Boolean(state.activeBrickGeometryConnectionDrag) ||
    Array.from(event.dataTransfer?.types || []).includes(
      brickGeometryConnectionDragMimeType,
    )
  );
}

function brickGeometryConnectionDropPayload(event) {
  const raw = event.dataTransfer?.getData(brickGeometryConnectionDragMimeType);
  if (!raw) {
    return state.activeBrickGeometryConnectionDrag;
  }
  try {
    const payload = JSON.parse(raw);
    return payload.tabId && Number.isInteger(payload.index)
      ? payload
      : state.activeBrickGeometryConnectionDrag;
  } catch (_error) {
    return state.activeBrickGeometryConnectionDrag;
  }
}

function moveBrickGeometryConnection(draft, fromIndex, targetIndex) {
  const next = cloneBrickGeometryDraft(draft);
  if (fromIndex < 0 || fromIndex >= next.connections.length) {
    return next;
  }
  const [connection] = next.connections.splice(fromIndex, 1);
  const adjustedIndex = fromIndex < targetIndex ? targetIndex - 1 : targetIndex;
  next.connections.splice(
    Math.max(0, Math.min(adjustedIndex, next.connections.length)),
    0,
    connection,
  );
  return next;
}

function copyBrickGeometryConnection(draft, fromIndex, targetIndex) {
  const next = cloneBrickGeometryDraft(draft);
  if (fromIndex < 0 || fromIndex >= next.connections.length) {
    return next;
  }
  const connection = JSON.parse(JSON.stringify(next.connections[fromIndex]));
  connection.uiKey = nextBrickGeometryConnectionKey();
  connection.name = uniqueBrickGeometryConnectionCopyName(
    connection.name || connection.connectionPortId,
    next.connections,
  );
  next.connections.splice(
    Math.max(0, Math.min(targetIndex, next.connections.length)),
    0,
    connection,
  );
  return next;
}

function insertBrickGeometryConnection(draft, index, connectionPortId) {
  const next = cloneBrickGeometryDraft(draft);
  const name = uniqueBrickGeometryConnectionName(connectionPortId, next.connections);
  next.connections.splice(
    Math.max(0, Math.min(index, next.connections.length)),
    0,
    defaultBrickGeometryConnection(connectionPortId, name),
  );
  return next;
}

function uniqueBrickGeometryConnectionName(baseName, connections) {
  const base = baseName || "connection";
  const existing = new Set((connections || []).map((connection) => connection.name));
  if (!existing.has(base)) {
    return base;
  }
  let suffix = 2;
  while (existing.has(`${base}-${suffix}`)) {
    suffix += 1;
  }
  return `${base}-${suffix}`;
}

function uniqueBrickGeometryConnectionCopyName(baseName, connections) {
  return uniqueCopiedName(
    String(baseName || "connection").trim() || "connection",
    (connections || []).map((connection) => connection.name),
    "connection",
  );
}

function materializedBrickDraft(tab) {
  const pending = pendingStructuredDraft(tab, "materialized-brick");
  if (pending) {
    return normalizedMaterializedBrickDraft(pending);
  }
  return materializedBrickFallbackDraft(tab);
}

function materializedBrickFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  const materials = (data.materials || []).map((assignment) => ({
    partId: assignment.part_id || null,
    materialId: assignment.material?.asset_id || "",
  }));
  return {
    geometryId: data.geometry?.asset_id || "",
    materializationType: data.materialization_type || "single",
    materials:
      materials.length > 0
        ? materials
        : [{ partId: null, materialId: "" }],
  };
}

function parseMaterializedBrickSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  const result = {
    geometryId: null,
    materializationType: null,
    materials: null,
  };
  for (const line of lines) {
    const geometryMatch = line.match(/^geometry_id:\s*(.*?)\s*$/);
    if (geometryMatch) {
      result.geometryId = parseYamlScalar(geometryMatch[1]);
      break;
    }
  }
  const block = rootYamlBlock(lines, "materialization");
  if (!block) {
    return result;
  }
  const blockLines = lines.slice(block.start + 1, block.end);
  for (const line of blockLines) {
    const typeMatch = line.match(/^\s{2}type:\s*(.*?)\s*$/);
    if (typeMatch) {
      result.materializationType = parseYamlScalar(typeMatch[1]);
      break;
    }
  }
  if (result.materializationType === "multi") {
    result.materials = parseMultiMaterialLines(blockLines);
  } else {
    result.materializationType ||= "single";
    const materialLine = blockLines.find((line) =>
      /^\s{2}material_id:\s*/.test(line),
    );
    const materialId = materialLine
      ? parseYamlScalar(materialLine.replace(/^\s{2}material_id:\s*/, ""))
      : "";
    result.materials = [{ partId: null, materialId }];
  }
  return result;
}

function connectionPrimitiveDraft(tab) {
  const pending = pendingStructuredDraft(tab, "connection-primitive");
  if (pending) {
    return normalizedConnectionPrimitiveDraft(pending);
  }
  return connectionPrimitiveFallbackDraft(tab);
}

function connectionPrimitiveFallbackDraft(tab) {
  const symmetry = assetDetailData(tab)?.rotation_symmetry || {};
  return normalizedConnectionPrimitiveDraft({
    rotationSymmetryType: symmetry.type || "continuous",
    rotationCount: symmetry.rotation_count,
  });
}

function parseConnectionPrimitiveSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  const result = {
    rotationSymmetryType: null,
    rotationCount: null,
  };
  const block = rootYamlBlock(lines, "rotation_symmetry");
  if (!block) {
    return result;
  }
  const blockLines = lines.slice(block.start + 1, block.end);
  for (const line of blockLines) {
    const typeMatch = line.match(/^\s{2}type:\s*(.*?)\s*$/);
    if (typeMatch) {
      result.rotationSymmetryType = parseYamlScalar(typeMatch[1]);
      continue;
    }
    const countMatch = line.match(/^\s{2}rotation_count:\s*(.*?)\s*$/);
    if (countMatch) {
      result.rotationCount = parseYamlScalar(countMatch[1]);
    }
  }
  return result;
}

function applyConnectionPrimitiveDraft(tab, draft, status) {
  const normalized = normalizedConnectionPrimitiveDraft(draft);
  applyStructuredAssetDraft(
    tab,
    connectionPrimitiveSourceObject(normalized),
    { rotation_symmetry: connectionPrimitiveDetailDataFromDraft(normalized) },
    status,
    {
      draftKey: "connection-primitive",
      normalizedDraft: normalized,
    },
  );
}

function normalizedConnectionPrimitiveDraft(draft) {
  const rotationSymmetryType =
    draft.rotationSymmetryType === "discrete" ? "discrete" : "continuous";
  return {
    rotationSymmetryType,
    rotationCount: normalizedPositiveInteger(
      draft.rotationCount,
      defaultConnectionPrimitiveRotationCount(),
    ),
  };
}

function defaultConnectionPrimitiveRotationCount() {
  return 2;
}

function normalizedPositiveInteger(value, fallback) {
  const parsed = Number.parseInt(String(value ?? ""), 10);
  return Number.isFinite(parsed) && parsed >= 1 ? parsed : fallback;
}

function connectionPrimitiveSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const symmetry = serializeRotationSymmetryBlock(draft);
  const existing = rootYamlBlock(lines, "rotation_symmetry");
  if (existing) {
    lines.splice(existing.start, existing.end - existing.start, ...symmetry);
  } else {
    const idIndex = lines.findIndex((line) => line.startsWith("id:"));
    lines.splice(idIndex >= 0 ? idIndex + 1 : 0, 0, ...symmetry);
  }
  return `${lines.join("\n")}\n`;
}

function serializeRotationSymmetryBlock(draft) {
  const lines = ["rotation_symmetry:", `  type: ${draft.rotationSymmetryType}`];
  if (draft.rotationSymmetryType === "discrete") {
    lines.push(`  rotation_count: ${draft.rotationCount}`);
  }
  return lines;
}

function connectionPrimitiveSourceObject(draft) {
  return {
    rotation_symmetry: connectionPrimitiveDetailDataFromDraft(
      normalizedConnectionPrimitiveDraft(draft),
    ),
  };
}

function connectionPrimitiveDetailDataFromDraft(draft) {
  if (draft.rotationSymmetryType === "discrete") {
    return {
      type: "discrete",
      rotation_count: draft.rotationCount,
    };
  }
  return { type: "continuous" };
}

function connectionPortDraft(tab) {
  const pending = pendingStructuredDraft(tab, "connection-port");
  if (pending) {
    return cloneConnectionPortDraft(pending);
  }
  return connectionPortFallbackDraft(tab);
}

function connectionPortFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return normalizedConnectionPortDraft({
    providedPrimitives: data.provided_primitives || [],
    acceptedPrimitives: data.accepted_primitives || [],
    enactments: data.enactments || [],
  });
}

function parseConnectionPortSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  return {
    providedPrimitives: parseConnectionPortPlacementList(
      lines,
      "provided_primitives",
    ),
    acceptedPrimitives: parseConnectionPortPlacementList(
      lines,
      "accepted_primitives",
    ),
  };
}

function parseConnectionPortPlacementList(lines, key) {
  const block = rootYamlBlock(lines, key);
  if (!block) {
    return null;
  }
  if (/\[\]\s*(?:#.*)?$/.test(stripYamlInlineComment(lines[block.start]))) {
    return [];
  }
  const placements = [];
  let current = null;
  let frameSection = null;
  for (const line of lines.slice(block.start + 1, block.end)) {
    const trimmed = stripYamlInlineComment(line).trim();
    if (!trimmed) {
      continue;
    }
    const primitiveMatch = trimmed.match(/^-\s+primitive_id:\s*(.*?)\s*$/);
    if (primitiveMatch) {
      current = defaultConnectionPortPlacement(parseYamlScalar(primitiveMatch[1]));
      placements.push(current);
      frameSection = null;
      continue;
    }
    if (!current) {
      continue;
    }
    const fieldMatch = trimmed.match(/^([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$/);
    if (!fieldMatch) {
      continue;
    }
    const [, field, rawValue] = fieldMatch;
    if (!rawValue) {
      if (field === "frame") {
        frameSection = "frame";
      } else if (field === "origin") {
        frameSection = "origin";
      } else if (field === "direction") {
        frameSection = "direction";
      } else if (field === "reference_direction") {
        frameSection = "referenceDirection";
      }
      continue;
    }
    const value = parseYamlScalar(rawValue);
    if (field === "rotation_offset") {
      current.rotationOffset = value;
    } else if (frameSection === "origin" && ["x", "y", "z"].includes(field)) {
      current.frame.origin[field] = value;
    } else if (
      frameSection === "direction" &&
      ["dx", "dy", "dz"].includes(field)
    ) {
      current.frame.direction[field] = value;
    } else if (
      frameSection === "referenceDirection" &&
      ["dx", "dy", "dz"].includes(field)
    ) {
      current.frame.referenceDirection[field] = value;
    }
  }
  return placements;
}

function applyConnectionPortDraft(tab, draft, status, options = {}) {
  const normalized = normalizedConnectionPortDraft(draft);
  applyStructuredAssetDraft(
    tab,
    connectionPortSourceObject(normalized),
    connectionPortDetailDataFromDraft(tab, normalized),
    status,
    {
      ...options,
      draftKey: "connection-port",
      normalizedDraft: normalized,
    },
  );
}

function normalizedConnectionPortDraft(draft) {
  return {
    providedPrimitives: normalizedConnectionPortPlacements(
      draft.providedPrimitives || [],
    ),
    acceptedPrimitives: normalizedConnectionPortPlacements(
      draft.acceptedPrimitives || [],
    ),
    enactments: normalizedConnectionPortEnactments(draft.enactments || []),
  };
}

function normalizedConnectionPortPlacements(placements) {
  return (placements || []).map((placement) =>
    normalizeConnectionPortPlacement(placement),
  );
}

function normalizeConnectionPortPlacement(placement) {
  return {
    primitiveId:
      placement.primitiveId ||
      placement.primitive_id ||
      placement.primitive?.asset_id ||
      "",
    frame: {
      origin: {
        x: placement.frame?.origin?.x || "0",
        y: placement.frame?.origin?.y || "0",
        z: placement.frame?.origin?.z || "0",
      },
      direction: {
        dx: placement.frame?.direction?.dx || "0",
        dy: placement.frame?.direction?.dy || "0",
        dz: placement.frame?.direction?.dz || "1",
      },
      referenceDirection: {
        dx:
          placement.frame?.referenceDirection?.dx ||
          placement.frame?.reference_direction?.dx ||
          "1",
        dy:
          placement.frame?.referenceDirection?.dy ||
          placement.frame?.reference_direction?.dy ||
          "0",
        dz:
          placement.frame?.referenceDirection?.dz ||
          placement.frame?.reference_direction?.dz ||
          "0",
      },
    },
    rotationOffset:
      placement.rotationOffset || placement.rotation_offset || "0 deg",
  };
}

function defaultConnectionPortPlacement(primitiveId = "") {
  return normalizeConnectionPortPlacement({ primitiveId });
}

function normalizedConnectionPortEnactments(enactments) {
  return (enactments || []).map((enactment) =>
    normalizeConnectionPortEnactment(enactment),
  );
}

function normalizeConnectionPortEnactment(enactment = {}) {
  return {
    name: enactment.name || "",
    subjectRole:
      enactment.subjectRole === "acceptor" ||
      enactment.subject_role === "acceptor"
        ? "acceptor"
        : "provider",
    steps: normalizedTransformationSteps(enactment.steps || []),
  };
}

function defaultConnectionPortEnactment() {
  return normalizeConnectionPortEnactment({
    subjectRole: "provider",
    steps: [defaultTransformationStep("translation")],
  });
}

function cloneConnectionPortDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedConnectionPortDraft(draft)));
}

function connectionPortListProperty(listKey) {
  return listKey === "accepted" ? "acceptedPrimitives" : "providedPrimitives";
}

function connectionPortSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const normalized = normalizedConnectionPortDraft(draft);
  replaceOrInsertRootBlock(
    lines,
    "provided_primitives",
    serializeConnectionPortPlacementList(
      "provided_primitives",
      normalized.providedPrimitives,
    ),
    "id",
  );
  replaceOrInsertRootBlock(
    lines,
    "accepted_primitives",
    serializeConnectionPortPlacementList(
      "accepted_primitives",
      normalized.acceptedPrimitives,
    ),
    "provided_primitives",
  );
  return `${lines.join("\n")}\n`;
}

function connectionPortSourceObject(draft) {
  const normalized = normalizedConnectionPortDraft(draft);
  return {
    provided_primitives: normalized.providedPrimitives.map(
      connectionPortPlacementSourceObject,
    ),
    accepted_primitives: normalized.acceptedPrimitives.map(
      connectionPortPlacementSourceObject,
    ),
    enactments: normalized.enactments.map(connectionPortEnactmentSourceObject),
  };
}

function connectionPortPlacementSourceObject(placement) {
  return {
    primitive_id: placement.primitiveId,
    frame: {
      origin: { ...placement.frame.origin },
      direction: { ...placement.frame.direction },
      reference_direction: { ...placement.frame.referenceDirection },
    },
    rotation_offset: placement.rotationOffset,
  };
}

function connectionPortEnactmentSourceObject(enactment) {
  const result = {
    subject_role: enactment.subjectRole,
    steps: normalizedTransformationSteps(enactment.steps || []).map(
      transformationStepSourceObject,
    ),
  };
  if (enactment.name) {
    result.name = enactment.name;
  }
  return result;
}

function replaceOrInsertRootBlock(lines, key, blockLines, afterKey) {
  const existing = rootYamlBlock(lines, key);
  if (existing) {
    lines.splice(existing.start, existing.end - existing.start, ...blockLines);
    return;
  }
  const afterBlock = rootYamlBlock(lines, afterKey);
  if (afterBlock) {
    lines.splice(afterBlock.end, 0, ...blockLines);
    return;
  }
  const afterIndex = lines.findIndex((line) => line.startsWith(`${afterKey}:`));
  lines.splice(afterIndex >= 0 ? afterIndex + 1 : 0, 0, ...blockLines);
}

function replaceOrInsertRootBlockAfterAny(lines, key, blockLines, afterKeys) {
  const existing = rootYamlBlock(lines, key);
  if (existing) {
    lines.splice(existing.start, existing.end - existing.start, ...blockLines);
    return;
  }
  for (const afterKey of afterKeys) {
    const afterBlock = rootYamlBlock(lines, afterKey);
    if (afterBlock) {
      lines.splice(afterBlock.end, 0, ...blockLines);
      return;
    }
    const afterIndex = lines.findIndex((line) => line.startsWith(`${afterKey}:`));
    if (afterIndex >= 0) {
      lines.splice(afterIndex + 1, 0, ...blockLines);
      return;
    }
  }
  lines.splice(0, 0, ...blockLines);
}

function replaceOrInsertRootScalarAfterAny(lines, key, value, afterKeys) {
  replaceOrInsertRootScalarWithFormatterAfterAny(
    lines,
    key,
    value,
    afterKeys,
    formatYamlScalar,
  );
}

function replaceOrInsertRootScalarWithFormatterAfterAny(
  lines,
  key,
  value,
  afterKeys,
  formatter,
) {
  const index = lines.findIndex((line) => line.startsWith(`${key}:`));
  const line = `${key}: ${formatter(value)}`;
  if (index >= 0) {
    lines[index] = line;
    return;
  }
  for (const afterKey of afterKeys) {
    const afterBlock = rootYamlBlock(lines, afterKey);
    if (afterBlock) {
      lines.splice(afterBlock.end, 0, line);
      return;
    }
    const afterIndex = lines.findIndex((candidate) =>
      candidate.startsWith(`${afterKey}:`),
    );
    if (afterIndex >= 0) {
      lines.splice(afterIndex + 1, 0, line);
      return;
    }
  }
  lines.splice(0, 0, line);
}

function removeRootYamlNode(lines, key) {
  const existing = rootYamlBlock(lines, key);
  if (!existing) {
    return;
  }
  lines.splice(existing.start, existing.end - existing.start);
}

function serializeConnectionPortPlacementList(key, placements) {
  const normalized = normalizedConnectionPortPlacements(placements || []);
  if (normalized.length === 0) {
    return [`${key}: []`];
  }
  const lines = [`${key}:`];
  for (const placement of normalized) {
    lines.push(`  - primitive_id: ${formatYamlScalar(placement.primitiveId)}`);
    lines.push("    frame:");
    lines.push("      origin:");
    lines.push(`        x: ${formatYamlScalar(placement.frame.origin.x)}`);
    lines.push(`        y: ${formatYamlScalar(placement.frame.origin.y)}`);
    lines.push(`        z: ${formatYamlScalar(placement.frame.origin.z)}`);
    lines.push("      direction:");
    lines.push(`        dx: ${formatYamlScalar(placement.frame.direction.dx)}`);
    lines.push(`        dy: ${formatYamlScalar(placement.frame.direction.dy)}`);
    lines.push(`        dz: ${formatYamlScalar(placement.frame.direction.dz)}`);
    lines.push("      reference_direction:");
    lines.push(`        dx: ${formatYamlScalar(placement.frame.referenceDirection.dx)}`);
    lines.push(`        dy: ${formatYamlScalar(placement.frame.referenceDirection.dy)}`);
    lines.push(`        dz: ${formatYamlScalar(placement.frame.referenceDirection.dz)}`);
    lines.push(`    rotation_offset: ${formatYamlScalar(placement.rotationOffset)}`);
  }
  return lines;
}

function connectionPortDetailDataFromDraft(tab, draft) {
  const normalized = normalizedConnectionPortDraft(draft);
  return {
    provided_primitives: normalized.providedPrimitives.map((placement) =>
      connectionPortPlacementDetailFromDraft(tab, placement),
    ),
    accepted_primitives: normalized.acceptedPrimitives.map((placement) =>
      connectionPortPlacementDetailFromDraft(tab, placement),
    ),
    enactments: normalized.enactments.map((enactment) =>
      connectionPortEnactmentDetailFromDraft(tab, enactment),
    ),
  };
}

function connectionPortPlacementDetailFromDraft(tab, placement) {
  return {
    primitive_id: placement.primitiveId,
    primitive: assetReferenceDetail(
      tab,
      "connection-primitive",
      placement.primitiveId,
    ),
    frame: {
      origin: { ...placement.frame.origin },
      direction: { ...placement.frame.direction },
      reference_direction: { ...placement.frame.referenceDirection },
    },
    rotation_offset: placement.rotationOffset,
  };
}

function connectionPortEnactmentDetailFromDraft(tab, enactment) {
  return {
    name: enactment.name || "",
    subject_role: enactment.subjectRole,
    steps: normalizedTransformationSteps(enactment.steps || []).map(
      transformationStepSourceObject,
    ),
  };
}

function parseMultiMaterialLines(lines) {
  const materials = [];
  let current = null;
  for (const line of lines) {
    const partMatch = line.match(/^\s{4}-\s+part_id:\s*(.*?)\s*$/);
    if (partMatch) {
      current = {
        partId: parseYamlScalar(partMatch[1]),
        materialId: "",
      };
      materials.push(current);
      continue;
    }
    const materialMatch = line.match(/^\s{6}material_id:\s*(.*?)\s*$/);
    if (materialMatch && current) {
      current.materialId = parseYamlScalar(materialMatch[1]);
    }
  }
  return materials;
}

function parseYamlScalar(value) {
  const trimmed = stripYamlInlineComment(value).trim();
  if (
    (trimmed.startsWith("\"") && trimmed.endsWith("\"")) ||
    (trimmed.startsWith("'") && trimmed.endsWith("'"))
  ) {
    return trimmed.slice(1, -1);
  }
  return trimmed;
}

function rootYamlScalarValue(lines, key) {
  const match = lines
    .find((line) => line.startsWith(`${key}:`))
    ?.match(/^[A-Za-z0-9_-]+:\s*(.*?)\s*$/);
  return match ? parseYamlScalar(match[1]) : null;
}

function stripYamlInlineComment(value) {
  const index = value.search(/\s#/);
  return index >= 0 ? value.slice(0, index) : value;
}

function rootYamlBlock(lines, key) {
  const start = lines.findIndex((line) => line.startsWith(`${key}:`));
  if (start < 0) {
    return null;
  }
  let end = lines.length;
  for (let index = start + 1; index < lines.length; index += 1) {
    if (/^[A-Za-z0-9_-]+:/.test(lines[index])) {
      end = index;
      break;
    }
  }
  return { start, end };
}

function applyMaterializedBrickDraft(tab, draft, status) {
  const normalized = normalizedMaterializedBrickDraft(draft);
  normalized.materials = orderedMaterializedBrickAssignments(tab, normalized);
  applyStructuredAssetDraft(
    tab,
    materializedBrickSourceObject(normalized),
    materializedBrickDetailDataFromDraft(tab, normalized),
    status,
    {
      draftKey: "materialized-brick",
      normalizedDraft: normalized,
    },
  );
}

function orderedMaterializedBrickAssignments(tab, draft) {
  if (draft.materializationType !== "multi") {
    return draft.materials;
  }
  const inspection = tab.companionState?.modelPartsInspection;
  if (inspection?.status !== "ready" || !Array.isArray(inspection.parts)) {
    return draft.materials;
  }
  const assignmentsByPart = new Map(
    (draft.materials || [])
      .filter((assignment) => assignment.partId)
      .map((assignment) => [assignment.partId, assignment]),
  );
  const ordered = [];
  for (const part of inspection.parts) {
    const assignment = assignmentsByPart.get(part.id);
    if (assignment) {
      ordered.push(assignment);
      assignmentsByPart.delete(part.id);
    }
  }
  for (const assignment of draft.materials || []) {
    if (assignment.partId && assignmentsByPart.has(assignment.partId)) {
      ordered.push(assignment);
      assignmentsByPart.delete(assignment.partId);
    }
  }
  return ordered;
}

function normalizedMaterializedBrickDraft(draft) {
  const materializationType =
    draft.materializationType === "multi" ? "multi" : "single";
  const materials =
    materializationType === "multi"
      ? (draft.materials || []).map((assignment) => ({
          partId: assignment.partId || "",
          materialId: assignment.materialId || "",
        }))
      : [
          {
            partId: null,
            materialId: draft.materials?.[0]?.materialId || "",
          },
        ];
  return {
    geometryId: draft.geometryId || "",
    materializationType,
    materials,
  };
}

function materializedBrickSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  replaceOrInsertRootScalar(lines, "geometry_id", draft.geometryId, "id");
  const materialization = serializeMaterializationBlock(draft);
  const existing = rootYamlBlock(lines, "materialization");
  if (existing) {
    lines.splice(existing.start, existing.end - existing.start, ...materialization);
  } else {
    const geometryIndex = lines.findIndex((line) => line.startsWith("geometry_id:"));
    lines.splice(Math.max(geometryIndex + 1, 0), 0, ...materialization);
  }
  return `${lines.join("\n")}\n`;
}

function materializedBrickSourceObject(draft) {
  const normalized = normalizedMaterializedBrickDraft(draft);
  return {
    geometry_id: normalized.geometryId,
    materialization: materializationSourceObject(normalized),
  };
}

function materializationSourceObject(draft) {
  if (draft.materializationType === "multi") {
    return {
      type: "multi",
      materialized_parts: (draft.materials || [])
        .filter((item) => item.partId && item.materialId)
        .map((assignment) => ({
          part_id: assignment.partId || "",
          material_id: assignment.materialId || "",
        })),
    };
  }
  return {
    type: "single",
    material_id: draft.materials?.[0]?.materialId || "",
  };
}

function replaceOrInsertRootScalar(lines, key, value, afterKey) {
  replaceOrInsertRootScalarWithFormatter(
    lines,
    key,
    value,
    afterKey,
    formatYamlScalar,
  );
}

function replaceOrInsertRootScalarWithFormatter(lines, key, value, afterKey, formatter) {
  const index = lines.findIndex((line) => line.startsWith(`${key}:`));
  const line = `${key}: ${formatter(value)}`;
  if (index >= 0) {
    lines[index] = line;
    return;
  }
  const afterIndex = lines.findIndex((candidate) => candidate.startsWith(`${afterKey}:`));
  lines.splice(afterIndex >= 0 ? afterIndex + 1 : 0, 0, line);
}

function serializeMaterializationBlock(draft) {
  if (draft.materializationType === "multi") {
    const lines = ["materialization:", "  type: multi", "  materialized_parts:"];
    for (const assignment of (draft.materials || []).filter(
      (item) => item.partId && item.materialId,
    )) {
      lines.push(`    - part_id: ${formatYamlQuotedScalar(assignment.partId || "")}`);
      lines.push(`      material_id: ${formatYamlScalar(assignment.materialId || "")}`);
    }
    return lines;
  }
  return [
    "materialization:",
    "  type: single",
    `  material_id: ${formatYamlScalar(draft.materials?.[0]?.materialId || "")}`,
  ];
}

function formatYamlScalar(value) {
  const textValue = String(value || "");
  if (/^[A-Za-z0-9_-]+$/.test(textValue)) {
    return textValue;
  }
  return formatYamlQuotedScalar(textValue);
}

function formatYamlFormulaScalar(value) {
  return formatYamlQuotedScalar(value);
}

function formatYamlQuotedScalar(value) {
  return `"${String(value || "").replaceAll("\\", "\\\\").replaceAll("\"", "\\\"")}"`;
}

function formatYamlNullableScalar(value) {
  const textValue = String(value || "").trim();
  return textValue ? formatYamlQuotedScalar(textValue) : "null";
}

function parseYamlFormulaScalar(value) {
  const parsed = parseYamlScalar(value);
  return parsed === "null" ? "" : parsed;
}

function nullableTextValue(value) {
  const textValue = String(value || "").trim();
  return textValue || null;
}

function setNestedValue(target, path, value) {
  let current = target;
  for (const segment of path.slice(0, -1)) {
    current = current?.[segment];
  }
  if (current) {
    current[path.at(-1)] = value;
  }
}

function getNestedValue(target, path) {
  let current = target;
  for (const segment of path) {
    current = current?.[segment];
  }
  return current;
}

function cameraPresetDraft(tab) {
  const pending = pendingStructuredDraft(tab, "camera-preset");
  if (pending) {
    return cloneCameraPresetDraft(pending);
  }
  return cameraPresetFallbackDraft(tab);
}

function cameraPresetFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return normalizedCameraPresetDraft(data.camera_definition || data.camera || {});
}

function parseCameraPresetSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  const result = { camera: null };
  const block = rootYamlBlock(lines, "camera");
  if (block) {
    result.camera = parseCameraBlock(lines.slice(block.start + 1, block.end));
  }
  return result;
}

function parseCameraBlock(blockLines) {
  let draft = null;
  let section = null;
  for (const line of blockLines) {
    const trimmed = stripYamlInlineComment(line).trim();
    if (!trimmed) {
      continue;
    }
    const fieldMatch = trimmed.match(/^([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$/);
    if (!fieldMatch) {
      continue;
    }
    const [, key, rawValue] = fieldMatch;
    if (!rawValue) {
      if (["direction", "position", "target", "up"].includes(key)) {
        section = key;
      }
      continue;
    }
    if (key === "type") {
      draft = defaultCameraPresetDraft(parseYamlScalar(rawValue));
      section = null;
      continue;
    }
    if (!draft) {
      continue;
    }
    const value = parseYamlFormulaScalar(rawValue);
    if (key === "field_of_view") {
      draft.fieldOfView = value;
      continue;
    }
    if (section && ["x", "y", "z", "dx", "dy", "dz"].includes(key)) {
      draft[section][key] = value;
    }
  }
  return draft;
}

function applyCameraPresetDraft(tab, draft, status, options = {}) {
  const normalized = normalizedCameraPresetDraft(draft);
  applyStructuredAssetDraft(
    tab,
    cameraPresetSourceObject(normalized),
    cameraPresetDetailDataFromDraft(normalized),
    status,
    {
      ...options,
      draftKey: "camera-preset",
      normalizedDraft: normalized,
    },
  );
}

function normalizedCameraPresetDraft(draft) {
  const type = draft?.type === "positional" ? "positional" : "directional";
  if (type === "positional") {
    return {
      type,
      position: normalizeFormulaPoint(draft.position),
      target: normalizeFormulaPoint(draft.target),
      up: normalizeFormulaVector(draft.up, { dx: "0", dy: "0", dz: "1" }),
      fieldOfView: draft.fieldOfView || draft.field_of_view || "",
    };
  }
  return {
    type,
    direction: normalizeFormulaVector(draft.direction, {
      dx: "1",
      dy: "-1",
      dz: "0.8",
    }),
    up: normalizeFormulaVector(draft.up, { dx: "0", dy: "0", dz: "1" }),
  };
}

function normalizeFormulaPoint(value = {}, fallback = { x: "0", y: "0", z: "0" }) {
  value ||= {};
  return {
    x: value.x || fallback.x,
    y: value.y || fallback.y,
    z: value.z || fallback.z,
  };
}

function normalizeFormulaVector(
  value = {},
  fallback = { dx: "0", dy: "0", dz: "1" },
) {
  value ||= {};
  return {
    dx: value.dx || fallback.dx,
    dy: value.dy || fallback.dy,
    dz: value.dz || fallback.dz,
  };
}

function defaultCameraPresetDraft(type, previous = {}) {
  const normalized = normalizedCameraPresetDraft(previous);
  if (type === "positional") {
    return normalizedCameraPresetDraft({
      type: "positional",
      position: previous.position || { x: "40 mm", y: "-40 mm", z: "30 mm" },
      target: previous.target || { x: "0", y: "0", z: "0" },
      up: normalized.up,
      fieldOfView: previous.fieldOfView || previous.field_of_view || "35 deg",
    });
  }
  return normalizedCameraPresetDraft({
    type: "directional",
    direction: previous.direction || { dx: "1", dy: "-1", dz: "0.8" },
    up: normalized.up,
  });
}

function cloneCameraPresetDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedCameraPresetDraft(draft)));
}

function cameraPresetSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  replaceOrInsertRootBlock(lines, "camera", serializeCameraPresetBlock(draft), "id");
  return `${lines.join("\n")}\n`;
}

function serializeCameraPresetBlock(draft) {
  const normalized = normalizedCameraPresetDraft(draft);
  const lines = ["camera:", `  type: ${formatYamlScalar(normalized.type)}`];
  if (normalized.type === "positional") {
    lines.push("  position:");
    lines.push(`    x: ${formatYamlFormulaScalar(normalized.position.x)}`);
    lines.push(`    y: ${formatYamlFormulaScalar(normalized.position.y)}`);
    lines.push(`    z: ${formatYamlFormulaScalar(normalized.position.z)}`);
    lines.push("  target:");
    lines.push(`    x: ${formatYamlFormulaScalar(normalized.target.x)}`);
    lines.push(`    y: ${formatYamlFormulaScalar(normalized.target.y)}`);
    lines.push(`    z: ${formatYamlFormulaScalar(normalized.target.z)}`);
  } else {
    lines.push("  direction:");
    lines.push(`    dx: ${formatYamlFormulaScalar(normalized.direction.dx)}`);
    lines.push(`    dy: ${formatYamlFormulaScalar(normalized.direction.dy)}`);
    lines.push(`    dz: ${formatYamlFormulaScalar(normalized.direction.dz)}`);
  }
  lines.push("  up:");
  lines.push(`    dx: ${formatYamlFormulaScalar(normalized.up.dx)}`);
  lines.push(`    dy: ${formatYamlFormulaScalar(normalized.up.dy)}`);
  lines.push(`    dz: ${formatYamlFormulaScalar(normalized.up.dz)}`);
  if (normalized.type === "positional" && normalized.fieldOfView) {
    lines.push(`  field_of_view: ${formatYamlFormulaScalar(normalized.fieldOfView)}`);
  }
  return lines;
}

function cameraPresetSourceObject(draft) {
  return {
    camera: cameraPresetDetailDataFromDraft(draft).camera,
  };
}

function cameraPresetDetailDataFromDraft(draft) {
  const normalized = normalizedCameraPresetDraft(draft);
  const camera =
    normalized.type === "positional"
      ? {
          type: "positional",
          position: { ...normalized.position },
          target: { ...normalized.target },
          up: { ...normalized.up },
          field_of_view: normalized.fieldOfView || null,
        }
      : {
          type: "directional",
          direction: { ...normalized.direction },
          up: { ...normalized.up },
        };
  return {
    camera_type: normalized.type,
    camera,
    camera_definition: camera,
  };
}

function lightingPresetDraft(tab) {
  const pending = pendingStructuredDraft(tab, "lighting-preset");
  if (pending) {
    return normalizedLightingPresetDraft(pending);
  }
  return lightingPresetFallbackDraft(tab);
}

function lightingPresetFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return normalizedLightingPresetDraft({
    lights: (data.lights || []).map((light) => light.definition || light),
  });
}

function parseLightingPresetSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  const result = { lights: null };
  const block = rootYamlBlock(lines, "lights");
  if (!block) {
    return result;
  }
  if (/^lights:\s*\[\]\s*$/.test(stripYamlInlineComment(lines[block.start]).trim())) {
    result.lights = [];
  } else {
    result.lights = parseLightingPresetLights(lines.slice(block.start + 1, block.end));
  }
  return result;
}

function parseLightingPresetLights(lines) {
  const lights = [];
  let current = null;
  let section = null;
  for (const line of lines) {
    const trimmed = stripYamlInlineComment(line).trim();
    if (!trimmed) {
      continue;
    }
    const itemMatch = trimmed.match(/^-\s+type:\s*(.*?)\s*$/);
    if (itemMatch) {
      current = defaultLightingPresetLight(parseYamlScalar(itemMatch[1]));
      lights.push(current);
      section = null;
      continue;
    }
    if (!current) {
      continue;
    }
    const fieldMatch = trimmed.match(/^([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$/);
    if (!fieldMatch) {
      continue;
    }
    const [, key, rawValue] = fieldMatch;
    if (!rawValue) {
      if (["direction", "position"].includes(key)) {
        section = key;
      }
      continue;
    }
    if (key === "color") {
      current.color = parseYamlScalar(rawValue);
    } else if (key === "intensity") {
      current.intensity = parseYamlScalar(rawValue);
    } else if (section && ["x", "y", "z", "dx", "dy", "dz"].includes(key)) {
      current[section][key] = parseYamlFormulaScalar(rawValue);
    }
  }
  return lights;
}

function applyLightingPresetDraft(tab, draft, status, options = {}) {
  const normalized = normalizedLightingPresetDraft(draft);
  applyStructuredAssetDraft(
    tab,
    lightingPresetSourceObject(normalized),
    lightingPresetDetailDataFromDraft(normalized),
    status,
    {
      ...options,
      draftKey: "lighting-preset",
      normalizedDraft: normalized,
    },
  );
}

function normalizedLightingPresetDraft(draft) {
  return {
    lights: normalizedLightingPresetLights(draft.lights || []),
  };
}

function normalizedLightingPresetLights(lights) {
  return (lights || []).map((light) => normalizeLightingPresetLight(light));
}

function normalizeLightingPresetLight(light) {
  const type = ["ambient", "directional", "point"].includes(light?.type)
    ? light.type
    : "ambient";
  const base = {
    type,
    color: normalizeRgbHexColor(light?.color) || "#FFFFFF",
    intensity: String(light?.intensity ?? "1"),
  };
  if (type === "directional") {
    return {
      ...base,
      direction: normalizeFormulaVector(light.direction, {
        dx: "-1",
        dy: "-1",
        dz: "-1",
      }),
    };
  }
  if (type === "point") {
    return {
      ...base,
      position: normalizeFormulaPoint(light.position, {
        x: "30 mm",
        y: "-30 mm",
        z: "40 mm",
      }),
    };
  }
  return base;
}

function defaultLightingPresetLight(type, previous = {}) {
  return normalizeLightingPresetLight({
    type,
    color: normalizeRgbHexColor(previous.color) || "#FFFFFF",
    intensity: previous.intensity ?? "1",
    direction: previous.direction,
    position: previous.position,
  });
}

function cloneLightingPresetLights(lights) {
  return normalizedLightingPresetLights(lights).map((light) =>
    JSON.parse(JSON.stringify(light)),
  );
}

function lightingPresetSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  replaceOrInsertRootBlock(lines, "lights", serializeLightingPresetBlock(draft), "id");
  return `${lines.join("\n")}\n`;
}

function serializeLightingPresetBlock(draft) {
  const lights = normalizedLightingPresetLights(draft.lights || []);
  if (lights.length === 0) {
    return ["lights: []"];
  }
  const lines = ["lights:"];
  for (const light of lights) {
    lines.push(`  - type: ${formatYamlScalar(light.type)}`);
    lines.push(
      `    color: ${formatYamlQuotedScalar(normalizeRgbHexColor(light.color) || "#FFFFFF")}`,
    );
    lines.push(`    intensity: ${formatYamlNumberScalar(light.intensity)}`);
    if (light.type === "directional") {
      lines.push("    direction:");
      lines.push(`      dx: ${formatYamlFormulaScalar(light.direction.dx)}`);
      lines.push(`      dy: ${formatYamlFormulaScalar(light.direction.dy)}`);
      lines.push(`      dz: ${formatYamlFormulaScalar(light.direction.dz)}`);
    } else if (light.type === "point") {
      lines.push("    position:");
      lines.push(`      x: ${formatYamlFormulaScalar(light.position.x)}`);
      lines.push(`      y: ${formatYamlFormulaScalar(light.position.y)}`);
      lines.push(`      z: ${formatYamlFormulaScalar(light.position.z)}`);
    }
  }
  return lines;
}

function lightingPresetSourceObject(draft) {
  return {
    lights: normalizedLightingPresetLights(draft.lights || []).map(
      lightDefinitionDetailFromDraft,
    ),
  };
}

function formatYamlNumberScalar(value) {
  const text = String(value ?? "").trim();
  return text || "0";
}

function lightingPresetDetailDataFromDraft(draft) {
  const lights = normalizedLightingPresetLights(draft.lights || []);
  return {
    lights: lights.map((light, index) => ({
      index,
      type: light.type,
      light_type: light.type,
      definition: lightDefinitionDetailFromDraft(light),
    })),
  };
}

function lightDefinitionDetailFromDraft(light) {
  if (light.type === "directional") {
    return {
      type: "directional",
      color: light.color,
      intensity: Number(light.intensity),
      direction: { ...light.direction },
    };
  }
  if (light.type === "point") {
    return {
      type: "point",
      color: light.color,
      intensity: Number(light.intensity),
      position: { ...light.position },
    };
  }
  return {
    type: "ambient",
    color: light.color,
    intensity: Number(light.intensity),
  };
}

function scenePresetDraft(tab) {
  const pending = pendingStructuredDraft(tab, "scene-preset");
  if (pending) {
    return cloneScenePresetDraft(pending);
  }
  return scenePresetFallbackDraft(tab);
}

function scenePresetFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return normalizedScenePresetDraft({
    cameraPresetId: data.camera?.asset_id || data.camera_preset_id || "",
    lightingPresetId: data.lighting?.asset_id || data.lighting_preset_id || "",
    environment: sceneEnvironmentDraftFromDetail(data.environment),
    edgeStyle: sceneEdgeStyleDraftFromDetail(data.edge_style),
  });
}

function parseScenePresetSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  return {
    cameraPresetId: rootYamlScalarValue(lines, "camera_preset_id"),
    lightingPresetId: rootYamlScalarValue(lines, "lighting_preset_id"),
    environment: parseSceneEnvironmentBlock(lines),
    edgeStyle: parseSceneEdgeStyleBlock(lines),
  };
}

function parseSceneEnvironmentBlock(lines) {
  const block = rootYamlBlock(lines, "environment");
  if (!block) {
    return null;
  }
  const environment = {
    shadowsEnabled: null,
    floorEnabled: null,
    floorOffsetZ: null,
    floorPadding: null,
  };
  let section = null;
  for (const line of lines.slice(block.start + 1, block.end)) {
    const clean = stripYamlInlineComment(line);
    const sectionMatch = clean.match(/^\s{2}(shadows|floor):\s*$/);
    if (sectionMatch) {
      section = sectionMatch[1];
      continue;
    }
    const fieldMatch = clean.match(/^\s{4}([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$/);
    if (!fieldMatch) {
      continue;
    }
    const [, key, rawValue] = fieldMatch;
    if (section === "shadows" && key === "enabled") {
      environment.shadowsEnabled = parseYamlBoolean(rawValue);
    } else if (section === "floor" && key === "enabled") {
      environment.floorEnabled = parseYamlBoolean(rawValue);
    } else if (section === "floor" && key === "offset_z") {
      environment.floorOffsetZ = parseSceneDistance(rawValue, sceneDistance("0"));
    } else if (section === "floor" && key === "padding") {
      environment.floorPadding = parseSceneDistance(rawValue, sceneDistance("40"));
    }
  }
  return environment;
}

function parseSceneEdgeStyleBlock(lines) {
  const block = rootYamlBlock(lines, "edge_style");
  if (!block) {
    return null;
  }
  const edgeStyle = {
    shadingType: null,
    fixedColor: null,
    fixedOpacity: null,
    lightnessDelta: null,
    creaseAngleDegrees: null,
    includeBoundaryEdges: null,
    surfaceOffsetMm: null,
    widthMm: null,
  };
  let section = null;
  for (const line of lines.slice(block.start + 1, block.end)) {
    const clean = stripYamlInlineComment(line);
    const sectionMatch = clean.match(/^\s{2}(shading):\s*$/);
    if (sectionMatch) {
      section = sectionMatch[1];
      continue;
    }
    const shadingFieldMatch = clean.match(/^\s{4}([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$/);
    if (section === "shading" && shadingFieldMatch) {
      const [, key, rawValue] = shadingFieldMatch;
      if (key === "type") {
        edgeStyle.shadingType = normalizeSceneEdgeShadingType(parseYamlScalar(rawValue));
      } else if (key === "color") {
        const split = splitRgbaHexColor(parseYamlScalar(rawValue));
        edgeStyle.fixedColor = split.rgb;
        edgeStyle.fixedOpacity = split.opacity;
      } else if (key === "lightness_delta") {
        edgeStyle.lightnessDelta = parseYamlScalar(rawValue);
      }
      continue;
    }
    const fieldMatch = clean.match(/^\s{2}([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$/);
    if (!fieldMatch) {
      continue;
    }
    const [, key, rawValue] = fieldMatch;
    if (key === "crease_angle_degrees") {
      edgeStyle.creaseAngleDegrees = parseYamlScalar(rawValue);
    } else if (key === "include_boundary_edges") {
      edgeStyle.includeBoundaryEdges = parseYamlBoolean(rawValue);
    } else if (key === "surface_offset_mm") {
      edgeStyle.surfaceOffsetMm = parseYamlScalar(rawValue);
    } else if (key === "width_mm") {
      edgeStyle.widthMm = parseYamlNullableScalar(rawValue);
    }
  }
  return edgeStyle;
}

function applyScenePresetDraft(tab, draft, status, options = {}) {
  const normalized = normalizedScenePresetDraft(draft);
  applyStructuredAssetDraft(
    tab,
    scenePresetSourceObject(normalized),
    scenePresetDetailDataFromDraft(tab, normalized),
    status,
    {
      ...options,
      draftKey: "scene-preset",
      normalizedDraft: normalized,
    },
  );
  refreshSceneEdgeSwatches(tab);
}

function updateScenePresetDraft(tab, updater, status, options = {}) {
  const next = cloneScenePresetDraft(scenePresetDraft(tab));
  updater(next);
  applyScenePresetDraft(tab, next, status, options);
}

function normalizedScenePresetDraft(draft) {
  return {
    cameraPresetId: draft.cameraPresetId || "",
    lightingPresetId: draft.lightingPresetId || "",
    environment: normalizedSceneEnvironmentDraft(draft.environment),
    edgeStyle: normalizedSceneEdgeStyleDraft(draft.edgeStyle),
  };
}

function normalizedSceneEnvironmentDraft(environment = {}) {
  return {
    shadowsEnabled: Boolean(environment.shadowsEnabled),
    floorEnabled: Boolean(environment.floorEnabled),
    floorOffsetZ: normalizeSceneDistance(environment.floorOffsetZ, sceneDistance("0")),
    floorPadding: normalizeSceneDistance(environment.floorPadding, sceneDistance("40")),
  };
}

function normalizedSceneEdgeStyleDraft(edgeStyle = {}) {
  const shadingType = normalizeSceneEdgeShadingType(edgeStyle.shadingType);
  return {
    shadingType,
    fixedColor: normalizeRgbHexColor(edgeStyle.fixedColor) || "#000000",
    fixedOpacity: normalizeMaterialOpacity(edgeStyle.fixedOpacity),
    lightnessDelta: String(edgeStyle.lightnessDelta ?? "-0.25"),
    creaseAngleDegrees: String(edgeStyle.creaseAngleDegrees ?? "30"),
    includeBoundaryEdges: edgeStyle.includeBoundaryEdges !== false,
    surfaceOffsetMm: String(edgeStyle.surfaceOffsetMm ?? "0.03"),
    widthMm: nullableTextValue(edgeStyle.widthMm),
  };
}

function mergeSceneEnvironmentDraft(parsed, fallback) {
  const normalizedFallback = normalizedSceneEnvironmentDraft(fallback);
  if (!parsed) {
    return normalizedFallback;
  }
  return normalizedSceneEnvironmentDraft({
    shadowsEnabled: parsed.shadowsEnabled ?? normalizedFallback.shadowsEnabled,
    floorEnabled: parsed.floorEnabled ?? normalizedFallback.floorEnabled,
    floorOffsetZ: parsed.floorOffsetZ ?? normalizedFallback.floorOffsetZ,
    floorPadding: parsed.floorPadding ?? normalizedFallback.floorPadding,
  });
}

function mergeSceneEdgeStyleDraft(parsed, fallback) {
  const normalizedFallback = normalizedSceneEdgeStyleDraft(fallback);
  if (!parsed) {
    return normalizedFallback;
  }
  return normalizedSceneEdgeStyleDraft({
    shadingType: parsed.shadingType ?? normalizedFallback.shadingType,
    fixedColor: parsed.fixedColor ?? normalizedFallback.fixedColor,
    fixedOpacity: parsed.fixedOpacity ?? normalizedFallback.fixedOpacity,
    lightnessDelta: parsed.lightnessDelta ?? normalizedFallback.lightnessDelta,
    creaseAngleDegrees:
      parsed.creaseAngleDegrees ?? normalizedFallback.creaseAngleDegrees,
    includeBoundaryEdges:
      parsed.includeBoundaryEdges ?? normalizedFallback.includeBoundaryEdges,
    surfaceOffsetMm: parsed.surfaceOffsetMm ?? normalizedFallback.surfaceOffsetMm,
    widthMm: parsed.widthMm ?? normalizedFallback.widthMm,
  });
}

function cloneScenePresetDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedScenePresetDraft(draft)));
}

function scenePresetSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const normalized = normalizedScenePresetDraft(draft);
  replaceOrInsertRootScalar(
    lines,
    "camera_preset_id",
    normalized.cameraPresetId,
    "id",
  );
  replaceOrInsertRootScalar(
    lines,
    "lighting_preset_id",
    normalized.lightingPresetId,
    "camera_preset_id",
  );
  replaceOrInsertRootBlock(
    lines,
    "environment",
    serializeSceneEnvironmentBlock(normalized.environment),
    "lighting_preset_id",
  );
  replaceOrInsertRootBlock(
    lines,
    "edge_style",
    serializeSceneEdgeStyleBlock(normalized.edgeStyle),
    "environment",
  );
  return `${lines.join("\n")}\n`;
}

function serializeSceneEnvironmentBlock(environment) {
  const normalized = normalizedSceneEnvironmentDraft(environment);
  return [
    "environment:",
    "  shadows:",
    `    enabled: ${formatYamlBoolean(normalized.shadowsEnabled)}`,
    "  floor:",
    `    enabled: ${formatYamlBoolean(normalized.floorEnabled)}`,
    `    offset_z: ${formatSceneDistance(normalized.floorOffsetZ)}`,
    `    padding: ${formatSceneDistance(normalized.floorPadding)}`,
  ];
}

function serializeSceneEdgeStyleBlock(edgeStyle) {
  const normalized = normalizedSceneEdgeStyleDraft(edgeStyle);
  const lines = ["edge_style:", "  shading:"];
  lines.push(`    type: ${formatYamlScalar(normalized.shadingType)}`);
  if (normalized.shadingType === "fixed") {
    lines.push(
      `    color: ${formatYamlQuotedScalar(
        rgbaHexFromRgbAndOpacity(normalized.fixedColor, normalized.fixedOpacity),
      )}`,
    );
  } else if (normalized.shadingType === "relative") {
    lines.push(`    lightness_delta: ${formatYamlNumberScalar(normalized.lightnessDelta)}`);
  }
  lines.push(
    `  crease_angle_degrees: ${formatYamlNumberScalar(
      normalized.creaseAngleDegrees,
    )}`,
  );
  lines.push(
    `  include_boundary_edges: ${formatYamlBoolean(
      normalized.includeBoundaryEdges,
    )}`,
  );
  lines.push(
    `  surface_offset_mm: ${formatYamlNumberScalar(normalized.surfaceOffsetMm)}`,
  );
  lines.push(
    `  width_mm: ${
      normalized.widthMm === null
        ? "null"
        : formatYamlNumberScalar(normalized.widthMm)
    }`,
  );
  return lines;
}

function scenePresetSourceObject(draft) {
  const normalized = normalizedScenePresetDraft(draft);
  return {
    camera_preset_id: normalized.cameraPresetId,
    lighting_preset_id: normalized.lightingPresetId,
    environment: sceneEnvironmentSourceObject(normalized.environment),
    edge_style: sceneEdgeStyleSourceObject(normalized.edgeStyle),
  };
}

function sceneEnvironmentSourceObject(environment) {
  const normalized = normalizedSceneEnvironmentDraft(environment);
  return {
    shadows: { enabled: normalized.shadowsEnabled },
    floor: {
      enabled: normalized.floorEnabled,
      offset_z: normalized.floorOffsetZ,
      padding: normalized.floorPadding,
    },
  };
}

function sceneEdgeStyleSourceObject(edgeStyle) {
  const normalized = normalizedSceneEdgeStyleDraft(edgeStyle);
  const shading =
    normalized.shadingType === "fixed"
      ? {
          type: "fixed",
          color: rgbaHexFromRgbAndOpacity(
            normalized.fixedColor,
            normalized.fixedOpacity,
          ),
        }
      : normalized.shadingType === "relative"
        ? {
            type: "relative",
            lightness_delta: numberValue(normalized.lightnessDelta, -0.25),
          }
        : { type: normalized.shadingType };
  return {
    shading,
    crease_angle_degrees: numberValue(normalized.creaseAngleDegrees, 30),
    include_boundary_edges: normalized.includeBoundaryEdges,
    surface_offset_mm: numberValue(normalized.surfaceOffsetMm, 0.03),
    width_mm: normalized.widthMm === null ? null : numberValue(normalized.widthMm, 0),
  };
}

function scenePresetDetailDataFromDraft(tab, draft) {
  const normalized = normalizedScenePresetDraft(draft);
  return {
    camera: assetReferenceDetail(tab, "camera-preset", normalized.cameraPresetId),
    lighting: assetReferenceDetail(
      tab,
      "lighting-preset",
      normalized.lightingPresetId,
    ),
    environment: sceneEnvironmentDetailFromDraft(normalized.environment),
    edge_style: sceneEdgeStyleDetailFromDraft(normalized.edgeStyle),
  };
}

function sceneEnvironmentDetailFromDraft(environment) {
  const normalized = normalizedSceneEnvironmentDraft(environment);
  return {
    type: "scene-environment",
    shadows: {
      type: "scene-shadow",
      enabled: normalized.shadowsEnabled,
    },
    floor: {
      type: "scene-floor",
      enabled: normalized.floorEnabled,
      offset_z: sceneDistanceDetail(normalized.floorOffsetZ),
      padding: sceneDistanceDetail(normalized.floorPadding),
    },
  };
}

function sceneEdgeStyleDetailFromDraft(edgeStyle) {
  const normalized = normalizedSceneEdgeStyleDraft(edgeStyle);
  return {
    type: "edge-style",
    shading: sceneEdgeShadingDetailFromDraft(normalized),
    crease_angle_degrees: Number(formatYamlNumberScalar(normalized.creaseAngleDegrees)),
    include_boundary_edges: normalized.includeBoundaryEdges,
    surface_offset_mm: Number(formatYamlNumberScalar(normalized.surfaceOffsetMm)),
    width_mm:
      normalized.widthMm === null
        ? null
        : Number(formatYamlNumberScalar(normalized.widthMm)),
  };
}

function sceneEdgeShadingDetailFromDraft(edgeStyle) {
  if (edgeStyle.shadingType === "fixed") {
    return {
      type: "fixed",
      color: rgbaHexFromRgbAndOpacity(edgeStyle.fixedColor, edgeStyle.fixedOpacity),
    };
  }
  if (edgeStyle.shadingType === "relative") {
    return {
      type: "relative",
      lightness_delta: Number(formatYamlNumberScalar(edgeStyle.lightnessDelta)),
    };
  }
  return { type: edgeStyle.shadingType };
}

function sceneEnvironmentDraftFromDetail(environment) {
  return normalizedSceneEnvironmentDraft({
    shadowsEnabled: environment?.shadows?.enabled ?? false,
    floorEnabled: environment?.floor?.enabled ?? false,
    floorOffsetZ: sceneDistanceFromDetail(environment?.floor?.offset_z, sceneDistance("0")),
    floorPadding: sceneDistanceFromDetail(environment?.floor?.padding, sceneDistance("40")),
  });
}

function sceneEdgeStyleDraftFromDetail(edgeStyle) {
  const shading = edgeStyle?.shading || {};
  const split = splitRgbaHexColor(shading.color || "#000000FF");
  return normalizedSceneEdgeStyleDraft({
    shadingType: normalizeSceneEdgeShadingType(shading.type),
    fixedColor: split.rgb,
    fixedOpacity: split.opacity,
    lightnessDelta: shading.lightness_delta ?? "-0.25",
    creaseAngleDegrees: edgeStyle?.crease_angle_degrees ?? "30",
    includeBoundaryEdges: edgeStyle?.include_boundary_edges ?? true,
    surfaceOffsetMm: edgeStyle?.surface_offset_mm ?? "0.03",
    widthMm: edgeStyle?.width_mm ?? null,
  });
}

function sceneEdgeShadingTypes() {
  return ["relative", "fixed", "natural-chamfer", "no-lines"];
}

function sceneEdgeShadingLabel(type) {
  return {
    relative: "Relative",
    fixed: "Fixed color",
    "natural-chamfer": "Natural chamfer",
    "no-lines": "No lines",
  }[type] || "Relative";
}

function defaultSceneEdgeStyle(type, previous = {}) {
  const normalizedPrevious = normalizedSceneEdgeStyleDraft(previous);
  return normalizedSceneEdgeStyleDraft({
    ...normalizedPrevious,
    shadingType: normalizeSceneEdgeShadingType(type),
  });
}

function normalizeSceneEdgeShadingType(value) {
  const text = String(value || "").trim();
  if (text === "fixed" || text === "fixed-edge-shading") {
    return "fixed";
  }
  if (text === "natural-chamfer" || text === "natural-chamfer-shading") {
    return "natural-chamfer";
  }
  if (text === "no-lines" || text === "no-edge-shading") {
    return "no-lines";
  }
  return "relative";
}

function pageFormatDraft(tab) {
  const pending = pendingStructuredDraft(tab, "page-format");
  if (pending) {
    return clonePageFormatDraft(pending);
  }
  const data = assetDetailData(tab) || {};
  return normalizedPageFormatDraft({
    pageSize: pageFormatSizeDraftFromDetail(data.page_size),
    resolutionDpi: data.resolution?.dpi,
    margins: pageFormatMarginsDraftFromDetail(data.margins),
    bleed: pageFormatPaddingDraftFromDetail(data.bleed),
    safeArea: pageFormatPaddingDraftFromDetail(data.safe_area),
  });
}

function parsePageFormatSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  return {
    pageSize: parsePageFormatSizeBlock(lines),
    resolutionDpi: parsePageFormatResolutionBlock(lines),
    margins: parsePageFormatMarginsBlock(lines),
    bleed: parsePageFormatPaddingRootBlock(lines, "bleed"),
    safeArea: parsePageFormatPaddingRootBlock(lines, "safe_area"),
  };
}

function parsePageFormatSizeBlock(lines) {
  const block = rootYamlBlock(lines, "page_size");
  if (!block) {
    return {};
  }
  return parsePageFormatDistanceFields(lines.slice(block.start + 1, block.end), [
    "width",
    "height",
  ]);
}

function parsePageFormatResolutionBlock(lines) {
  const block = rootYamlBlock(lines, "resolution");
  if (!block) {
    return null;
  }
  for (const line of lines.slice(block.start + 1, block.end)) {
    const match = stripYamlInlineComment(line).match(/^\s+dpi:\s*(.*?)\s*$/);
    if (match) {
      return parseYamlScalar(match[1]);
    }
  }
  return null;
}

function parsePageFormatMarginsBlock(lines) {
  const block = rootYamlBlock(lines, "margins");
  if (!block) {
    return {};
  }
  const blockLines = lines.slice(block.start + 1, block.end);
  const directPadding = parsePageFormatPaddingLines(blockLines, 2);
  const result = {
    default: directPadding || null,
    odd: null,
    even: null,
  };
  for (const section of ["default", "odd", "even"]) {
    const sectionLines = pageFormatNestedBlockLines(blockLines, section, 2);
    if (sectionLines) {
      result[section] = parsePageFormatPaddingLines(sectionLines, 4);
    }
  }
  return result;
}

function parsePageFormatPaddingRootBlock(lines, key) {
  const block = rootYamlBlock(lines, key);
  if (!block) {
    return null;
  }
  return parsePageFormatPaddingLines(lines.slice(block.start + 1, block.end), 2);
}

function pageFormatNestedBlockLines(lines, key, indent) {
  const prefix = " ".repeat(indent);
  const start = lines.findIndex((line) =>
    stripYamlInlineComment(line).startsWith(`${prefix}${key}:`),
  );
  if (start < 0) {
    return null;
  }
  let end = lines.length;
  for (let index = start + 1; index < lines.length; index += 1) {
    const clean = stripYamlInlineComment(lines[index]);
    if (clean.startsWith(prefix) && !clean.startsWith(`${prefix} `)) {
      end = index;
      break;
    }
  }
  return lines.slice(start + 1, end);
}

function parsePageFormatPaddingLines(lines, indent) {
  const fields = parsePageFormatDistanceFields(lines, [
    "top",
    "right",
    "bottom",
    "left",
  ], indent);
  if (Object.keys(fields).length === 0) {
    return null;
  }
  return fields;
}

function parsePageFormatDistanceFields(lines, keys, indent = 2) {
  const result = {};
  const prefix = " ".repeat(indent);
  for (const line of lines) {
    const clean = stripYamlInlineComment(line);
    for (const key of keys) {
      const match = clean.match(new RegExp(`^${prefix}${key}:\\s*(.*?)\\s*$`));
      if (match) {
        result[key] = parsePageFormatDistance(match[1], pageFormatDistance("0"));
      }
    }
  }
  return result;
}

function updatePageFormatDraft(tab, updater, status, options = {}) {
  const next = clonePageFormatDraft(pageFormatDraft(tab));
  updater(next);
  applyPageFormatDraft(tab, next, status, options);
}

function applyPageFormatDraft(tab, draft, status, options = {}) {
  const normalized = normalizedPageFormatDraft(draft);
  applyStructuredAssetDraft(
    tab,
    pageFormatSourceObject(normalized),
    pageFormatDetailDataFromDraft(normalized),
    status,
    {
      ...options,
      draftKey: "page-format",
      normalizedDraft: normalized,
    },
  );
  refreshPageFormatPreviews(tab);
}

function normalizedPageFormatDraft(draft = {}) {
  const defaultPadding = normalizePageFormatPadding(draft.margins?.default);
  const odd = draft.margins?.odd ? normalizePageFormatPadding(draft.margins.odd) : null;
  const even = draft.margins?.even
    ? normalizePageFormatPadding(draft.margins.even)
    : null;
  return {
    pageSize: {
      width: normalizePageFormatDistance(draft.pageSize?.width, pageFormatDistance("210")),
      height: normalizePageFormatDistance(draft.pageSize?.height, pageFormatDistance("297")),
    },
    resolutionDpi: normalizePageFormatDpi(draft.resolutionDpi),
    margins: {
      default: defaultPadding,
      odd,
      even,
    },
    bleed: normalizePageFormatPadding(draft.bleed),
    safeArea: normalizePageFormatPadding(draft.safeArea),
  };
}

function normalizePageFormatDpi(value) {
  const parsed = Number.parseInt(value, 10);
  return String(Number.isFinite(parsed) && parsed > 0 ? parsed : 300);
}

function normalizePageFormatPadding(padding) {
  const fallback = zeroPageFormatPadding();
  return {
    top: normalizePageFormatDistance(padding?.top, fallback.top),
    right: normalizePageFormatDistance(padding?.right, fallback.right),
    bottom: normalizePageFormatDistance(padding?.bottom, fallback.bottom),
    left: normalizePageFormatDistance(padding?.left, fallback.left),
  };
}

function zeroPageFormatPadding() {
  return {
    top: pageFormatDistance("0"),
    right: pageFormatDistance("0"),
    bottom: pageFormatDistance("0"),
    left: pageFormatDistance("0"),
  };
}

function clonePageFormatPadding(padding) {
  return JSON.parse(JSON.stringify(normalizePageFormatPadding(padding)));
}

function clonePageFormatDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedPageFormatDraft(draft)));
}

function pageFormatMarginMode(draft) {
  return draft.margins?.odd || draft.margins?.even ? "odd-even" : "default";
}

function pageFormatSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const normalized = normalizedPageFormatDraft(draft);
  replaceOrInsertRootBlockAfterAny(
    lines,
    "page_size",
    serializePageFormatSizeBlock(normalized),
    ["description", "id"],
  );
  replaceOrInsertRootBlock(
    lines,
    "resolution",
    serializePageFormatResolutionBlock(normalized),
    "page_size",
  );
  replaceOrInsertRootBlock(
    lines,
    "margins",
    serializePageFormatMarginsBlock(normalized),
    "resolution",
  );
  replaceOrInsertRootBlock(
    lines,
    "bleed",
    serializePageFormatPaddingBlock("bleed", normalized.bleed),
    "margins",
  );
  replaceOrInsertRootBlock(
    lines,
    "safe_area",
    serializePageFormatPaddingBlock("safe_area", normalized.safeArea),
    "bleed",
  );
  return `${lines.join("\n")}\n`;
}

function serializePageFormatSizeBlock(draft) {
  return [
    "page_size:",
    `  width: ${formatPageFormatDistance(draft.pageSize.width)}`,
    `  height: ${formatPageFormatDistance(draft.pageSize.height)}`,
  ];
}

function serializePageFormatResolutionBlock(draft) {
  return ["resolution:", `  dpi: ${formatYamlNumberScalar(draft.resolutionDpi)}`];
}

function serializePageFormatMarginsBlock(draft) {
  const lines = ["margins:"];
  lines.push(...serializePageFormatPaddingNestedBlock("default", draft.margins.default));
  if (pageFormatMarginMode(draft) === "odd-even") {
    lines.push(
      ...serializePageFormatPaddingNestedBlock(
        "odd",
        draft.margins.odd || draft.margins.default,
      ),
    );
    lines.push(
      ...serializePageFormatPaddingNestedBlock(
        "even",
        draft.margins.even || draft.margins.default,
      ),
    );
  }
  return lines;
}

function serializePageFormatPaddingNestedBlock(key, padding) {
  const normalized = normalizePageFormatPadding(padding);
  return [
    `  ${key}:`,
    `    top: ${formatPageFormatDistance(normalized.top)}`,
    `    right: ${formatPageFormatDistance(normalized.right)}`,
    `    bottom: ${formatPageFormatDistance(normalized.bottom)}`,
    `    left: ${formatPageFormatDistance(normalized.left)}`,
  ];
}

function serializePageFormatPaddingBlock(key, padding) {
  const normalized = normalizePageFormatPadding(padding);
  return [
    `${key}:`,
    `  top: ${formatPageFormatDistance(normalized.top)}`,
    `  right: ${formatPageFormatDistance(normalized.right)}`,
    `  bottom: ${formatPageFormatDistance(normalized.bottom)}`,
    `  left: ${formatPageFormatDistance(normalized.left)}`,
  ];
}

function pageFormatSourceObject(draft) {
  const normalized = normalizedPageFormatDraft(draft);
  return {
    page_size: {
      width: normalized.pageSize.width,
      height: normalized.pageSize.height,
    },
    resolution: { dpi: positiveIntegerValue(normalized.resolutionDpi, 300) },
    margins: {
      default: pageFormatPaddingSourceObject(normalized.margins.default),
      odd: normalized.margins.odd
        ? pageFormatPaddingSourceObject(normalized.margins.odd)
        : null,
      even: normalized.margins.even
        ? pageFormatPaddingSourceObject(normalized.margins.even)
        : null,
    },
    bleed: pageFormatPaddingSourceObject(normalized.bleed),
    safe_area: pageFormatPaddingSourceObject(normalized.safeArea),
  };
}

function pageFormatPaddingSourceObject(padding) {
  const normalized = normalizePageFormatPadding(padding);
  return {
    top: normalized.top,
    right: normalized.right,
    bottom: normalized.bottom,
    left: normalized.left,
  };
}

function pageFormatDetailDataFromDraft(draft) {
  const normalized = normalizedPageFormatDraft(draft);
  return {
    page_size: {
      width: pageFormatDistanceDetail(normalized.pageSize.width),
      height: pageFormatDistanceDetail(normalized.pageSize.height),
    },
    resolution: {
      dpi: Number.parseInt(normalized.resolutionDpi, 10),
    },
    margins: {
      default: pageFormatPaddingDetail(normalized.margins.default),
      odd: normalized.margins.odd
        ? pageFormatPaddingDetail(normalized.margins.odd)
        : null,
      even: normalized.margins.even
        ? pageFormatPaddingDetail(normalized.margins.even)
        : null,
    },
    bleed: pageFormatPaddingDetail(normalized.bleed),
    safe_area: pageFormatPaddingDetail(normalized.safeArea),
  };
}

function pageFormatPaddingDetail(padding) {
  const normalized = normalizePageFormatPadding(padding);
  return {
    top: pageFormatDistanceDetail(normalized.top),
    right: pageFormatDistanceDetail(normalized.right),
    bottom: pageFormatDistanceDetail(normalized.bottom),
    left: pageFormatDistanceDetail(normalized.left),
  };
}

function pageFormatSizeDraftFromDetail(pageSize = {}) {
  return {
    width: pageFormatDistanceDraftFromDetail(pageSize?.width, pageFormatDistance("210")),
    height: pageFormatDistanceDraftFromDetail(pageSize?.height, pageFormatDistance("297")),
  };
}

function pageFormatMarginsDraftFromDetail(margins = {}) {
  return {
    default: pageFormatPaddingDraftFromDetail(margins?.default),
    odd: margins?.odd ? pageFormatPaddingDraftFromDetail(margins.odd) : null,
    even: margins?.even ? pageFormatPaddingDraftFromDetail(margins.even) : null,
  };
}

function pageFormatPaddingDraftFromDetail(padding = {}) {
  return {
    top: pageFormatDistanceDraftFromDetail(padding?.top, pageFormatDistance("0")),
    right: pageFormatDistanceDraftFromDetail(padding?.right, pageFormatDistance("0")),
    bottom: pageFormatDistanceDraftFromDetail(padding?.bottom, pageFormatDistance("0")),
    left: pageFormatDistanceDraftFromDetail(padding?.left, pageFormatDistance("0")),
  };
}

function pageFormatDistanceDraftFromDetail(distance, fallback) {
  return normalizePageFormatDistance(distance, fallback);
}

function pageFormatDistanceDetail(distance) {
  const normalized = normalizePageFormatDistance(distance);
  return {
    type: "distance",
    value: normalized.value,
    unit: normalized.unit,
  };
}

function pageFormatDistance(value, unit = "millimeters") {
  return {
    value: String(value ?? "0"),
    unit: normalizePageFormatDistanceUnit(unit),
  };
}

function normalizePageFormatDistance(distance, fallback = pageFormatDistance("0")) {
  const normalizedFallback = pageFormatDistance(fallback.value, fallback.unit);
  if (typeof distance === "string" || typeof distance === "number") {
    return pageFormatDistance(distance, normalizedFallback.unit);
  }
  if (!distance || typeof distance !== "object") {
    return normalizedFallback;
  }
  return pageFormatDistance(
    distance.value ?? normalizedFallback.value,
    distance.unit ?? normalizedFallback.unit,
  );
}

function parsePageFormatDistance(rawValue, fallback) {
  return normalizePageFormatDistance(parseSceneDistance(rawValue, fallback), fallback);
}

function normalizePageFormatDistanceUnit(value) {
  const text = String(value ?? "").trim().toLowerCase();
  if (text === "4" || text === "meter" || text === "meters" || text === "m") {
    return "meters";
  }
  return "millimeters";
}

function pageFormatDistanceUnitLabel(unit) {
  return normalizePageFormatDistanceUnit(unit) === "meters" ? "m" : "mm";
}

function pageFormatDistanceToMillimeters(distance) {
  const normalized = normalizePageFormatDistance(distance);
  const value = Number.parseFloat(normalized.value);
  if (!Number.isFinite(value)) {
    return 0;
  }
  return normalized.unit === "meters" ? value * 1000 : value;
}

function formatPageFormatDistance(distance) {
  const normalized = normalizePageFormatDistance(distance);
  return `{value: ${formatYamlQuotedScalar(normalized.value)}, unit: ${formatYamlScalar(
    normalized.unit,
  )}}`;
}

function parseYamlBoolean(value) {
  const parsed = parseYamlScalar(value).toLowerCase();
  if (parsed === "false" || parsed === "no" || parsed === "0") {
    return false;
  }
  return parsed === "true" || parsed === "yes" || parsed === "1";
}

function formatYamlBoolean(value) {
  return value ? "true" : "false";
}

function sceneDistance(value, unit = "millimeters") {
  return { value: String(value ?? "0"), unit: normalizeSceneDistanceUnit(unit) };
}

function normalizeSceneDistance(distance, fallback = sceneDistance("0")) {
  const normalizedFallback = sceneDistance(fallback.value, fallback.unit);
  if (typeof distance === "string" || typeof distance === "number") {
    return sceneDistance(distance, normalizedFallback.unit);
  }
  if (!distance || typeof distance !== "object") {
    return normalizedFallback;
  }
  return sceneDistance(
    distance.value ?? normalizedFallback.value,
    distance.unit ?? normalizedFallback.unit,
  );
}

function parseSceneDistance(rawValue, fallback) {
  const valueMatch = rawValue.match(
    /(?:^|[,{]\s*)value:\s*(?:"([^"]*)"|'([^']*)'|([^,}]+))/,
  );
  const unitMatch = rawValue.match(/(?:^|[,{]\s*)unit:\s*([A-Za-z0-9_-]+)/);
  if (!valueMatch) {
    return sceneDistance(parseYamlScalar(rawValue), fallback.unit);
  }
  return sceneDistance(
    valueMatch[1] ?? valueMatch[2] ?? valueMatch[3]?.trim() ?? fallback.value,
    unitMatch?.[1] || fallback.unit,
  );
}

function sceneDistanceFromDetail(value, fallback) {
  return normalizeSceneDistance(value, fallback);
}

function sceneDistanceDetail(distance) {
  const normalized = normalizeSceneDistance(distance);
  return {
    type: "distance",
    value: normalized.value,
    unit: normalized.unit,
  };
}

function normalizeSceneDistanceUnit(value) {
  const text = String(value ?? "").trim().toLowerCase();
  if (text === "4" || text === "meter" || text === "meters") {
    return "meters";
  }
  return "millimeters";
}

function sceneDistanceUnitLabel(unit) {
  return normalizeSceneDistanceUnit(unit) === "meters" ? "m" : "mm";
}

function formatSceneDistance(distance) {
  const normalized = normalizeSceneDistance(distance);
  return `{value: ${formatYamlQuotedScalar(normalized.value)}, unit: ${formatYamlScalar(
    normalized.unit,
  )}}`;
}

function splitRgbaHexColor(value) {
  const normalized = normalizeRgbaHexColor(value) || "#000000FF";
  const alpha = parseInt(normalized.slice(7, 9), 16);
  return {
    rgb: normalized.slice(0, 7),
    opacity: alpha / 255,
  };
}

function normalizeRgbaHexColor(value) {
  if (typeof value !== "string") {
    return null;
  }
  const match = /^#([0-9a-fA-F]{6})([0-9a-fA-F]{2})?$/.exec(value.trim());
  if (!match) {
    return null;
  }
  return `#${match[1].toUpperCase()}${(match[2] || "FF").toUpperCase()}`;
}

function rgbaHexFromRgbAndOpacity(rgb, opacity) {
  const normalizedRgb = normalizeRgbHexColor(rgb) || "#000000";
  const alpha = Math.round(normalizeMaterialOpacity(opacity) * 255)
    .toString(16)
    .toUpperCase()
    .padStart(2, "0");
  return `${normalizedRgb}${alpha}`;
}

function refreshSceneEdgeSwatches(tab) {
  document
    .querySelectorAll(`[data-scene-edge-swatch-tab-id="${CSS.escape(tab.tabId)}"]`)
    .forEach((element) => {
      const draft = scenePresetDraft(tab);
      element.replaceWith(renderSceneEdgeFixedSwatch(tab, draft));
    });
}

function renderSceneEdgeFixedSwatch(tab, draft) {
  const swatch = renderMaterialSwatch(
    draft.edgeStyle.fixedColor,
    draft.edgeStyle.fixedOpacity,
  );
  swatch.dataset.sceneEdgeSwatchTabId = tab.tabId;
  return swatch;
}

function lightTypeIconName(type) {
  return `light-${["ambient", "directional", "point"].includes(type) ? type : "ambient"}`;
}

function lightTypeLabel(type) {
  return titleCase((type || "ambient").replaceAll("-", " "));
}

function cameraTypeIconName(type) {
  return type === "positional" ? "camera-positional" : "camera-directional";
}

function cameraTypeLabel(type) {
  return titleCase((type || "directional").replaceAll("-", " "));
}

function materializedBrickDetailDataFromDraft(tab, draft) {
  return {
    geometry: assetReferenceDetail(tab, "brick-geometry", draft.geometryId),
    materialization_type: draft.materializationType,
    materials: (draft.materials || []).map((assignment) => {
      const material = materialPreviewForId(tab, assignment.materialId);
      return {
        part_id: assignment.partId || null,
        material: assetReferenceDetail(tab, "material", assignment.materialId),
        color: material.color,
        opacity: material.opacity,
        metallic: material.metallic,
        roughness: material.roughness,
      };
    }),
  };
}

function assetReferenceDetail(tab, assetType, assetId) {
  const preferredOwner = tab.asset?.owner_id || tab.asset?.library_id || null;
  const asset = assetId
    ? findKnownAssetByTypeAndId(assetType, assetId, preferredOwner)
    : null;
  if (!assetId) {
    return { resolved: false, asset_type: assetType, asset_id: "" };
  }
  if (!asset) {
    return {
      resolved: false,
      asset_type: assetType,
      asset_id: assetId,
      title: assetId,
    };
  }
  return {
    resolved: true,
    asset_ref: asset.asset_ref,
    owner_type: asset.owner_type,
    owner_id: asset.owner_id,
    library_id: asset.library_id,
    project_id: asset.project_id,
    asset_type: asset.asset_type,
    asset_id: asset.asset_id,
    source_filename: asset.source_filename || null,
    title: asset.asset_id,
  };
}

function materialPreviewForId(tab, materialId) {
  const data = assetDetailData(tab);
  const existing = (data?.materials || []).find(
    (assignment) => assignment.material?.asset_id === materialId,
  );
  if (existing) {
    return {
      color: existing.color || "-",
      opacity: existing.opacity,
      metallic: existing.metallic,
      roughness: existing.roughness,
    };
  }
  const material = findKnownAssetByTypeAndId(
    "material",
    materialId,
    tab.asset.owner_id || tab.asset.library_id || null,
  );
  return {
    color: material?.preview?.hex || material?.preview?.color || "-",
    opacity: material?.preview?.opacity,
    metallic: material?.preview?.metallic,
    roughness: material?.preview?.roughness,
  };
}

function renderCameraCompanion(tab) {
  const section = makeCompanionSection("Camera");
  const data = assetDetailData(tab);
  if (!data) {
    section.appendChild(makeElement("p", { className: "status-line", text: tab.detailsStatus || "Loading details..." }));
    return section;
  }
  section.appendChild(
    makeElement("p", {
      className: "companion-section-note",
      text: titleCase((data.camera_type || "camera").replaceAll("-", " ")),
    }),
  );
  section.appendChild(renderCompanionFields(flattenDetailFields(data.camera)));
  return section;
}

function renderLightingCompanion(tab) {
  const section = makeCompanionSection("Lights");
  const data = assetDetailData(tab);
  if (!data) {
    section.appendChild(makeElement("p", { className: "status-line", text: tab.detailsStatus || "Loading details..." }));
    return section;
  }
  const lights = data.lights || [];
  if (lights.length === 0) {
    section.appendChild(makeElement("p", { className: "status-line", text: "No lights." }));
    return section;
  }
  const list = makeElement("div", { className: "companion-list" });
  lights.forEach((light, index) => {
    const item = makeElement("details", { className: "companion-disclosure" });
    item.open = true;
    item.appendChild(
      makeElement("summary", {
        text: `${titleCase((light.type || "light").replaceAll("-", " "))} ${index + 1}`,
      }),
    );
    item.appendChild(renderCompanionFields(flattenDetailFields(light.definition)));
    list.appendChild(item);
  });
  section.appendChild(list);
  return section;
}

function renderSceneCompanion(tab) {
  const section = makeCompanionSection("Scene");
  const data = assetDetailData(tab);
  if (!data) {
    section.appendChild(makeElement("p", { className: "status-line", text: tab.detailsStatus || "Loading details..." }));
    return section;
  }
  const refs = makeElement("div", { className: "companion-list" });
  refs.appendChild(renderCompanionReferenceRow("Camera", data.camera, "camera-preset"));
  refs.appendChild(renderCompanionReferenceRow("Lighting", data.lighting, "lighting-preset"));
  section.appendChild(refs);
  const edgeFields = flattenDetailFields(data.edge_style);
  if (edgeFields.length > 0) {
    const edge = makeCompanionSection("Edges");
    edge.appendChild(renderCompanionFields(edgeFields));
    const fragment = document.createDocumentFragment();
    fragment.appendChild(section);
    fragment.appendChild(edge);
    return fragment;
  }
  return section;
}

function renderBamsCompanion(tab) {
  if (tabSourceReady(tab)) {
    ensureBamsStepInspection(tab);
  }
  const section = makeElement("section", {
    className: "companion-section bams-companion-section",
  });
  const header = makeElement("div", { className: "bams-step-header" });
  header.appendChild(makeElement("h3", { text: "Steps" }));
  const actions = makeElement("div", { className: "companion-action-row" });
  const refresh = makeElement("button", {
    className: "action-button companion-action-button",
    text: "Refresh",
  });
  refresh.type = "button";
  refresh.addEventListener("click", () => {
    refreshBamsStepInspection(tab).catch(showError);
  });
  const expandAll = makeElement("button", {
    className: "action-button companion-action-button",
    text: "Expand all",
  });
  expandAll.type = "button";
  expandAll.addEventListener("click", () => {
    setAllBamsStepsOpen(tab, bamsStepInspection(tab).steps, true);
    refreshBamsStepPanel(tab);
  });
  const collapseAll = makeElement("button", {
    className: "action-button companion-action-button",
    text: "Collapse all",
  });
  collapseAll.type = "button";
  collapseAll.addEventListener("click", () => {
    setAllBamsStepsOpen(tab, bamsStepInspection(tab).steps, false);
    refreshBamsStepPanel(tab);
  });
  const autoRefresh = makeElement("label", { className: "bams-auto-refresh" });
  const autoRefreshCheckbox = makeElement("input");
  autoRefreshCheckbox.type = "checkbox";
  autoRefreshCheckbox.checked = bamsAutoRefreshEnabled();
  autoRefreshCheckbox.addEventListener("change", () => {
    setBamsAutoRefreshEnabled(autoRefreshCheckbox.checked);
    if (autoRefreshCheckbox.checked && bamsStepInspection(tab).stale) {
      refreshBamsStepInspection(tab).catch(showError);
    }
  });
  autoRefresh.appendChild(autoRefreshCheckbox);
  autoRefresh.appendChild(makeElement("span", { text: "Auto-refresh" }));
  actions.appendChild(refresh);
  actions.appendChild(expandAll);
  actions.appendChild(collapseAll);
  actions.appendChild(autoRefresh);
  header.appendChild(actions);
  const summary = makeElement("div", { className: "bams-step-summary" });
  summary.dataset.bamsStepSummaryTabId = tab.tabId;
  summary.appendChild(renderBamsStepSummaryContent(tab));
  header.appendChild(summary);
  section.appendChild(header);
  section.appendChild(renderBamsPreviewControls(tab));
  const frame = makeElement("div", { className: "bams-step-frame" });
  const panel = makeElement("div", { className: "bams-step-panel" });
  panel.dataset.bamsStepPanelTabId = tab.tabId;
  panel.appendChild(renderBamsStepPanelContent(tab));
  frame.appendChild(panel);
  section.appendChild(frame);
  return section;
}

function renderBamsPreviewControls(tab) {
  const controls = makeElement("div", { className: "bams-preview-controls" });
  controls.appendChild(
    renderEditableAssetReference(tab, {
      assetType: "manual-style",
      value: bamsPreviewManualStyleId(tab),
      placeholder: "Default manual style",
      onChange: (assetId) => {
        setBamsPreviewManualStyleId(tab, assetId);
      },
      onClear: () => {
        setBamsPreviewManualStyleId(tab, "");
      },
    }),
  );
  return controls;
}

function bamsPreviewState(tab) {
  tab.companionState ||= {};
  tab.companionState.bamsPreview ||= {};
  return tab.companionState.bamsPreview;
}

function bamsPreviewManualStyleId(tab) {
  const value = bamsPreviewState(tab).manualStyleId;
  return typeof value === "string" ? value : "";
}

function setBamsPreviewManualStyleId(tab, manualStyleId) {
  bamsPreviewState(tab).manualStyleId = manualStyleId || "";
  resetBamsStepPreviewQueue();
  renderEditor();
  queueBamsStepPreviews(tab);
  saveEditorWorkspace();
}

function renderBamsStepSummaryContent(tab) {
  const fragment = document.createDocumentFragment();
  const inspection = bamsStepInspection(tab);
  fragment.appendChild(
    makeElement("span", {
      text: `${inspection.steps.length} ${inspection.steps.length === 1 ? "step" : "steps"}`,
    }),
  );
  if (inspection.stale) {
    fragment.appendChild(makeElement("span", { className: "bams-step-status stale", text: "Stale" }));
  }
  if (inspection.status === "loading") {
    fragment.appendChild(makeElement("span", { className: "bams-step-status loading", text: "Loading" }));
  }
  if (inspection.status === "error") {
    fragment.appendChild(makeElement("span", { className: "bams-step-status error", text: "Error" }));
  }
  if ((inspection.diagnostics || []).length > 0) {
    fragment.appendChild(
      makeElement("span", {
        className: "bams-step-status",
        text: `${inspection.diagnostics.length} ${
          inspection.diagnostics.length === 1 ? "issue" : "issues"
        }`,
      }),
    );
  }
  return fragment;
}

function renderBamsStepPanelContent(tab) {
  const fragment = document.createDocumentFragment();
  if (!tabSourceReady(tab)) {
    fragment.appendChild(makeElement("p", { className: "status-line", text: "Loading source..." }));
    return fragment;
  }
  const inspection = bamsStepInspection(tab);
  if (inspection.status === "loading" && inspection.steps.length === 0) {
    fragment.appendChild(makeElement("p", { className: "status-line", text: "Inspecting steps..." }));
    return fragment;
  }
  if ((inspection.diagnostics || []).length > 0) {
    fragment.appendChild(renderBamsInspectionDiagnostics(inspection.diagnostics));
  }
  const steps = inspection.steps;
  if (steps.length === 0) {
    fragment.appendChild(makeElement("p", { className: "status-line", text: "No steps." }));
    return fragment;
  }
  const list = makeElement("div", { className: "bams-step-list" });
  for (const step of steps) {
    list.appendChild(renderBamsStep(tab, step));
  }
  fragment.appendChild(list);
  return fragment;
}

function refreshBamsStepPanel(tab) {
  refreshBamsStepSummary(tab);
  const panel = document.querySelector(
    `[data-bams-step-panel-tab-id="${CSS.escape(tab.tabId)}"]`,
  );
  if (!panel) {
    return;
  }
  panel.replaceChildren(renderBamsStepPanelContent(tab));
  queueBamsStepPreviews(tab);
}

function refreshBamsStepSummary(tab) {
  const summary = document.querySelector(
    `[data-bams-step-summary-tab-id="${CSS.escape(tab.tabId)}"]`,
  );
  if (!summary) {
    return;
  }
  summary.replaceChildren(renderBamsStepSummaryContent(tab));
}

function renderBamsStep(tab, step) {
  const openState = bamsStepOpenState(tab);
  const item = makeElement("details", { className: "bams-step" });
  item.open = Boolean(openState[step.key]);
  item.addEventListener("toggle", () => {
    openState[step.key] = item.open;
    queueBamsStepPreviews(tab);
  });
  item.appendChild(
    makeElement("summary", {
      text: `${step.label} · line ${step.line}`,
    }),
  );
  const body = makeElement("div", { className: "bams-step-body" });
  body.appendChild(renderBamsStepPreview(tab, step));
  const metadata = makeElement("details", { className: "companion-disclosure" });
  metadata.open = true;
  metadata.appendChild(makeElement("summary", { text: "Derived metadata" }));
  metadata.appendChild(renderBamsStepMetadata(step));
  body.appendChild(metadata);
  item.appendChild(body);
  return item;
}

function renderBamsInspectionDiagnostics(diagnostics) {
  const container = makeElement("div", { className: "bams-step-diagnostics" });
  for (const diagnostic of diagnostics) {
    const line =
      diagnostic.line !== null && diagnostic.line !== undefined
        ? `Line ${diagnostic.line}${diagnostic.column ? `:${diagnostic.column}` : ""}: `
        : "";
    container.appendChild(
      makeElement("p", {
        className: `bams-step-diagnostic ${diagnostic.severity || "info"}`,
        text: `${line}${diagnostic.message || "Diagnostic"}`,
      }),
    );
  }
  return container;
}

function renderBamsStepPreview(tab, step) {
  const preview = makeElement("div", { className: "bams-step-preview" });
  preview.dataset.bamsStepPreviewTabId = tab.tabId;
  preview.dataset.bamsStepIndex = String(step.index);
  preview.dataset.bamsStepKey = step.key;
  renderBamsStepPreviewElement(tab, step, preview);
  return preview;
}

function renderBamsStepPreviewElement(tab, step, preview) {
  const capability = previewCapabilityForTab(tab);
  if (!previewAvailableForTab(tab)) {
    preview.replaceChildren();
    preview.dataset.previewStatus = capability?.status || "unavailable";
    preview.appendChild(createIcon("scene-preset", "bams-step-preview-icon"));
    preview.appendChild(
      makeElement("span", {
        text:
          capability?.status === "cache-unconfigured"
            ? "Preview cache unavailable"
            : "Preview unavailable",
      }),
    );
    return;
  }
  const dimensions = previewDimensionsForElement(preview);
  const key = bamsStepPreviewStateKey(tab, step, dimensions);
  preview.dataset.bamsStepPreviewStateKey = key;
  const previewState = state.bamsStepPreviewStates[key] || step.preview || {};
  preview.replaceChildren();
  preview.dataset.previewStatus = previewState.status || "pending";
  if (previewState.status === "ready" && previewState.previewUrl) {
    const image = makeElement("img", { className: "bams-step-preview-image" });
    image.src = previewImageUrl(previewState.previewUrl);
    image.alt = `${step.label} preview`;
    if (previewState.renderWidth && previewState.renderHeight) {
      image.style.aspectRatio = `${previewState.renderWidth} / ${previewState.renderHeight}`;
    }
    preview.appendChild(image);
    const zoom = makeElement("button", {
      className: "preview-zoom-button bams-step-preview-zoom-button",
    });
    zoom.type = "button";
    zoom.title = "Open large preview";
    zoom.setAttribute("aria-label", `Open large preview for ${step.label}`);
    zoom.appendChild(createIcon("magnify", "preview-zoom-icon"));
    zoom.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      openManualStepPreviewModal(tab, step, previewState);
    });
    preview.appendChild(zoom);
    return preview;
  }
  if (previewState.status === "queued" || previewState.status === "rendering") {
    const status = makeElement("div", { className: "asset-preview-status" });
    status.appendChild(makeElement("span", { className: "preview-spinner" }));
    status.appendChild(
      makeElement("span", {
        text: previewState.status === "queued" ? "Queued" : "Rendering...",
      }),
    );
    preview.appendChild(status);
    return;
  }
  preview.appendChild(createIcon("scene-preset", "bams-step-preview-icon"));
  preview.appendChild(
    makeElement("span", {
      text:
        previewState.status === "error"
          ? previewState.message || "Preview error"
          : "Preview pending",
    }),
  );
}

function renderBamsStepMetadata(step) {
  const metadata = step.metadata;
  if (!metadata) {
    return makeElement("p", {
      className: "status-line",
      text: "Metadata is unavailable until the source parses.",
    });
  }
  const container = makeElement("div", { className: "bams-step-metadata" });
  const fields = makeElement("dl", { className: "companion-info" });
  addDetail(fields, "Statements", metadata.statement_count ?? 0);
  appendOptionalListDetail(fields, "Assignments", metadata.assignments);
  appendOptionalListDetail(fields, "Functions", metadata.functions);
  appendOptionalListDetail(fields, "Variables", metadata.variables);
  appendOptionalListDetail(fields, "Special refs", metadata.special_references);
  container.appendChild(fields);
  const references = metadata.brick_references || [];
  if (references.length > 0) {
    const referenceList = makeElement("div", { className: "bams-reference-list" });
    referenceList.appendChild(makeElement("h4", { text: "Brick references" }));
    for (const reference of references) {
      referenceList.appendChild(renderBamsBrickReference(reference));
    }
    container.appendChild(referenceList);
  }
  return container;
}

function appendOptionalListDetail(fields, label, values) {
  if (!values || values.length === 0) {
    return;
  }
  addDetail(fields, label, values.join(", "));
}

function renderBamsBrickReference(reference) {
  const row = makeElement("div", { className: "bams-reference-row" });
  if (reference.resolved) {
    row.appendChild(renderCompanionReferenceButton(reference, "materialized-brick"));
  } else {
    row.appendChild(createIcon("materialized-brick", "companion-reference-icon"));
    row.appendChild(
      makeElement("span", {
        className: "companion-row-title",
        text: reference.raw_value || reference.alias || reference.asset_id || "-",
      }),
    );
  }
  row.appendChild(
    makeElement("span", {
      className: `bams-reference-state${reference.resolved ? " resolved" : " unresolved"}`,
      text: reference.resolved ? "Resolved" : reference.message || "Unresolved",
    }),
  );
  return row;
}

function handleSourceEditorInput(tab) {
  scheduleEditorPreviewAutoRefresh(tab);
  if (editorMode(tab) === "bams-script") {
    resetBamsStepPreviewQueue();
    markBamsStepsStale(tab);
    refreshBamsStepSummary(tab);
    if (bamsAutoRefreshEnabled()) {
      scheduleBamsStepAutoRefresh(tab);
    }
  }
}

function ensureBamsStepInspection(tab) {
  if (!tabSourceReady(tab)) {
    return;
  }
  const inspection = bamsStepInspection(tab);
  if (inspection.status === "initial") {
    refreshBamsStepInspection(tab).catch(showError);
  }
}

function bamsStepInspection(tab) {
  tab.companionState ||= {};
  tab.companionState.bamsInspection ||= {
    source: "backend",
    status: "initial",
    stale: true,
    content: "",
    steps: [],
    diagnostics: [],
    refreshedAt: null,
  };
  return tab.companionState.bamsInspection;
}

async function refreshBamsStepInspection(tab) {
  if (!tabSourceReady(tab)) {
    return;
  }
  tab.companionState ||= {};
  const content = tab.content;
  const requestId = `${Date.now()}:${Math.random()}`;
  tab.companionState.bamsInspectionRequestId = requestId;
  const currentInspection = bamsStepInspection(tab);
  currentInspection.source = "backend";
  currentInspection.status = "loading";
  currentInspection.content = content;
  currentInspection.stale = false;
  refreshBamsStepSummary(tab);
  if (currentInspection.steps.length === 0) {
    refreshBamsStepPanel(tab);
  }

  let inspection;
  try {
    const payload = await inspectBamsStepsBackend(tab, content);
    if (
      tab.companionState.bamsInspectionRequestId !== requestId ||
      content !== tab.content
    ) {
      return;
    }
    inspection = normalizeBamsInspection(payload, content, tab.content);
  } catch (error) {
    if (
      tab.companionState.bamsInspectionRequestId !== requestId ||
      content !== tab.content
    ) {
      return;
    }
    inspection = {
      source: "backend",
      status: "error",
      stale: content !== tab.content,
      content,
      steps: currentInspection.steps || [],
      diagnostics: [
        {
          severity: "error",
          message: error.message || "Could not inspect manual steps.",
          line: null,
          column: null,
        },
      ],
      refreshedAt: Date.now(),
    };
  }
  const openState = bamsStepOpenState(tab);
  const nextOpenState = {};
  for (const step of inspection.steps) {
    nextOpenState[step.key] = Boolean(openState[step.key]);
  }
  tab.companionState.bamsStepsOpen = nextOpenState;
  tab.companionState.bamsInspection = inspection;
  refreshBamsStepPanel(tab);
}

async function inspectBamsStepsBackend(tab, content) {
  const payload = {
    updated_content: content,
  };
  if (tab.scope === "asset" && tab.asset?.asset_ref) {
    payload.asset_ref = tab.asset.asset_ref;
  }
  return sendJson("/api/manuals/inspect", payload);
}

function normalizeBamsInspection(payload, inspectedContent, currentContent) {
  return {
    source: payload.source || "backend",
    status: payload.status || "ready",
    stale: inspectedContent !== currentContent,
    content: inspectedContent,
    steps: payload.steps || [],
    diagnostics: payload.diagnostics || [],
    refreshedAt: Date.now(),
  };
}

function queueBamsStepPreviews(tab) {
  if (!tabSourceReady(tab)) {
    return;
  }
  const inspection = bamsStepInspection(tab);
  if (inspection.status !== "ready" || inspection.stale || !previewAvailableForTab(tab)) {
    return;
  }
  const elements = [
    ...document.querySelectorAll(
      `[data-bams-step-preview-tab-id="${CSS.escape(tab.tabId)}"]`,
    ),
  ];
  if (elements.length === 0) {
    return;
  }
  const openState = bamsStepOpenState(tab);
  const manualStyleId = bamsPreviewManualStyleId(tab);
  elements.sort((left, right) => {
    const leftOpen = openState[left.dataset.bamsStepKey] ? 0 : 1;
    const rightOpen = openState[right.dataset.bamsStepKey] ? 0 : 1;
    return leftOpen - rightOpen;
  });
  const dimensions = previewDimensionsForElement(elements[0]);
  const steps = [];
  const keys = [];
  for (const element of elements) {
    const step = bamsStepForPreviewElement(tab, element);
    if (!step) {
      continue;
    }
    renderBamsStepPreviewElement(tab, step, element);
    const key = bamsStepPreviewStateKey(tab, step, dimensions);
    const previewState = state.bamsStepPreviewStates[key];
    if (
      previewState?.status === "ready" ||
      previewState?.status === "rendering" ||
      state.bamsStepPreviewQueuedKeys.has(key)
    ) {
      continue;
    }
    steps.push(step);
    keys.push(key);
  }
  if (steps.length === 0) {
    return;
  }
  for (const key of keys) {
    state.bamsStepPreviewStates[key] = { status: "queued" };
    state.bamsStepPreviewQueuedKeys.add(key);
    refreshBamsStepPreviewDisplays(key);
  }
  state.bamsStepPreviewQueue.push({
    tabId: tab.tabId,
    assetRef: tab.asset?.asset_ref || null,
    content: inspection.content,
    manualStyleId,
    steps,
    dimensions,
    keys,
  });
  runBamsStepPreviewQueue();
}

function runBamsStepPreviewQueue() {
  while (
    state.bamsStepPreviewActiveCount < maxConcurrentBamsStepPreviewRequests &&
    state.bamsStepPreviewQueue.length > 0
  ) {
    const job = state.bamsStepPreviewQueue.shift();
    for (const key of job.keys) {
      state.bamsStepPreviewQueuedKeys.delete(key);
      state.bamsStepPreviewStates[key] = { status: "rendering" };
      refreshBamsStepPreviewDisplays(key);
    }
    state.bamsStepPreviewActiveCount += 1;
    const generation = state.bamsStepPreviewGeneration;
    loadBamsStepPreviews(job)
      .then((payload) => {
        if (generation !== state.bamsStepPreviewGeneration) {
          return;
        }
        const previewsByIndex = new Map(
          (payload.previews || []).map((preview) => [preview.step_index, preview]),
        );
        job.steps.forEach((step, index) => {
          const key = job.keys[index];
          const preview = previewsByIndex.get(step.index);
          state.bamsStepPreviewStates[key] =
            payload.status === "ready" && preview?.preview_url
              ? {
                  status: "ready",
                  previewUrl: preview.preview_url,
                  previewWidth: preview.preview_width,
                  previewHeight: preview.preview_height,
                  renderWidth: preview.render_width,
                  renderHeight: preview.render_height,
                }
              : {
                  status: "error",
                  message:
                    preview?.message || payload.message || "Preview unavailable",
                };
        });
      })
      .catch((error) => {
        if (generation !== state.bamsStepPreviewGeneration) {
          return;
        }
        for (const key of job.keys) {
          state.bamsStepPreviewStates[key] = {
            status: "error",
            message: error.message || "Preview error",
          };
        }
      })
      .finally(() => {
        if (generation !== state.bamsStepPreviewGeneration) {
          return;
        }
        state.bamsStepPreviewActiveCount -= 1;
        for (const key of job.keys) {
          refreshBamsStepPreviewDisplays(key);
        }
        runBamsStepPreviewQueue();
      });
  }
}

function refreshAllBamsStepPreviews() {
  for (const tab of state.openTabs) {
    if (editorMode(tab) !== "bams-script") {
      continue;
    }
    document
      .querySelectorAll(
        `[data-bams-step-preview-tab-id="${CSS.escape(tab.tabId)}"]`,
      )
      .forEach((element) => {
        const step = bamsStepForPreviewElement(tab, element);
        if (step) {
          renderBamsStepPreviewElement(tab, step, element);
        }
      });
    queueBamsStepPreviews(tab);
  }
}

async function loadBamsStepPreviews(job) {
  const payload = {
    updated_content: job.content,
    steps: job.steps.map((step) => ({
      step_index: step.index,
      step_key: step.key,
    })),
  };
  if (job.manualStyleId) {
    payload.manual_style_id = job.manualStyleId;
  }
  if (job.assetRef) {
    payload.asset_ref = job.assetRef;
  }
  return sendJson("/api/previews/manual-steps", payload);
}

function refreshBamsStepPreviewDisplays(key) {
  document
    .querySelectorAll(`[data-bams-step-preview-state-key="${CSS.escape(key)}"]`)
    .forEach((element) => {
      const tab = state.openTabs.find(
        (candidate) => candidate.tabId === element.dataset.bamsStepPreviewTabId,
      );
      if (!tab) {
        return;
      }
      const step = bamsStepForPreviewElement(tab, element);
      if (step) {
        renderBamsStepPreviewElement(tab, step, element);
      }
    });
}

function bamsStepForPreviewElement(tab, element) {
  const index = Number.parseInt(element.dataset.bamsStepIndex || "", 10);
  if (!Number.isFinite(index)) {
    return null;
  }
  return bamsStepInspection(tab).steps.find((step) => step.index === index) || null;
}

function bamsStepPreviewStateKey(tab, step, dimensions) {
  const inspection = bamsStepInspection(tab);
  return `${tab.tabId}:${stableStringHash(inspection.content)}:${step.index}:${
    step.key
  }:style=${bamsPreviewManualStyleId(tab) || "default"}:${dimensions.width}x${
    dimensions.height
  }@${dimensions.scale}`;
}

function stableStringHash(value) {
  let hash = 2166136261;
  for (let index = 0; index < value.length; index += 1) {
    hash ^= value.charCodeAt(index);
    hash = Math.imul(hash, 16777619);
  }
  return (hash >>> 0).toString(16);
}

function markBamsStepsStale(tab) {
  const inspection = bamsStepInspection(tab);
  if (inspection.content === tab.content) {
    inspection.stale = false;
    inspection.status = "ready";
    return;
  }
  inspection.stale = true;
  inspection.status = "stale";
}

function scheduleBamsStepAutoRefresh(tab) {
  tab.companionState ||= {};
  clearTimeout(tab.companionState.bamsAutoRefreshTimer);
  tab.companionState.bamsAutoRefreshTimer = setTimeout(() => {
    refreshBamsStepInspection(tab).catch(showError);
  }, bamsStepRefreshDelayMs);
}

function clearBamsStepAutoRefresh(tab) {
  clearTimeout(tab.companionState?.bamsAutoRefreshTimer);
}

function resetBamsStepInspection(tab) {
  if (editorMode(tab) !== "bams-script") {
    return;
  }
  clearBamsStepAutoRefresh(tab);
  tab.companionState ||= {};
  tab.companionState.bamsInspectionRequestId = `reset:${Date.now()}:${Math.random()}`;
  delete tab.companionState.bamsInspection;
  tab.companionState.bamsStepsOpen = {};
  resetBamsStepPreviewQueue();
}

function renderCompanionReferenceRow(label, reference, fallbackType) {
  const row = makeElement("div", { className: "companion-row" });
  row.appendChild(makeElement("span", { className: "companion-row-title", text: label }));
  row.appendChild(renderCompanionReferenceButton(reference, fallbackType));
  return row;
}

function makeCompanionSection(title) {
  const section = makeElement("section", { className: "companion-section" });
  section.appendChild(makeElement("h3", { text: title }));
  return section;
}

function makeCollapsibleCompanionSection(tab, key, title, defaultExpanded = false) {
  const expanded = collapsibleCompanionSectionExpanded(tab, key, defaultExpanded);
  const section = makeElement("section", {
    className: `companion-section collapsible-companion-section${
      expanded ? " expanded" : " collapsed"
    }`,
  });
  const toggle = makeElement("button", {
    className: "collapsible-companion-section-toggle",
  });
  toggle.type = "button";
  toggle.setAttribute(
    "aria-label",
    `${expanded ? "Collapse" : "Expand"} ${title}`,
  );
  toggle.appendChild(createIcon(expanded ? "minus" : "plus", "collapsible-companion-section-icon"));
  toggle.appendChild(makeElement("span", { text: title }));
  toggle.addEventListener("click", () => {
    setCollapsibleCompanionSectionExpanded(tab, key, !expanded);
    captureEditorLeftScroll(tab);
    renderEditor();
    saveEditorWorkspace();
  });
  section.appendChild(toggle);
  const body = makeElement("div", { className: "collapsible-companion-section-content" });
  if (expanded) {
    section.appendChild(body);
  }
  return { section, body, expanded };
}

function collapsibleCompanionSectionExpanded(tab, key, defaultExpanded = false) {
  tab.companionState ||= {};
  tab.companionState.collapsibleSections ||= {};
  if (Object.hasOwn(tab.companionState.collapsibleSections, key)) {
    return Boolean(tab.companionState.collapsibleSections[key]);
  }
  return defaultExpanded;
}

function setCollapsibleCompanionSectionExpanded(tab, key, expanded) {
  tab.companionState ||= {};
  tab.companionState.collapsibleSections ||= {};
  tab.companionState.collapsibleSections[key] = Boolean(expanded);
}

function assetDetailData(tab) {
  return tab.details?.data || null;
}

function brickTransparency(tab) {
  return Number.isFinite(tab.companionState?.brickTransparency)
    ? tab.companionState.brickTransparency
    : 45;
}

function mainBrickOpacity(tab) {
  return Math.max(0.1, 1 - brickTransparency(tab) / 100);
}

function selectedPortMap(tab) {
  tab.companionState ||= {};
  tab.companionState.selectedPorts ||= {};
  return tab.companionState.selectedPorts;
}

function portPreviewState(tab) {
  tab.companionState ||= {};
  tab.companionState.portPreview ||= {};
  const preview = tab.companionState.portPreview;
  preview.selectedMatches ||= {};
  preview.mainOpacity =
    Number.isFinite(preview.mainOpacity) ? preview.mainOpacity : 0.5;
  preview.matchingOpacity =
    Number.isFinite(preview.matchingOpacity) ? preview.matchingOpacity : 1;
  preview.enact = Boolean(preview.enact);
  return preview;
}

function ensurePortMatchOptions(tab) {
  const preview = portPreviewState(tab);
  const contentHash = stableStringHash(tab.content);
  if (
    preview.optionsStatus === "loading" &&
    preview.optionsLoadingContentHash === contentHash
  ) {
    return;
  }
  if (preview.options && preview.optionsContentHash === contentHash) {
    return;
  }
  preview.optionsStatus = "loading";
  preview.optionsLoadingContentHash = contentHash;
  preview.optionsError = null;
  sendJson("/api/previews/brick-geometry/ports/options", tabRequestPayload(tab))
    .then((payload) => {
      if (
        stableStringHash(tab.content) !== contentHash ||
        preview.optionsLoadingContentHash !== contentHash
      ) {
        return;
      }
      preview.options = payload;
      preview.optionsStatus = payload.status || "ready";
      preview.optionsContentHash = contentHash;
      preview.optionsLoadingContentHash = null;
      initializePortPreviewSelections(tab, payload.groups || []);
      maybeRefreshInitialPortPreviewDraft(tab);
      renderEditor();
      saveEditorWorkspace();
    })
    .catch((error) => {
      if (
        stableStringHash(tab.content) !== contentHash ||
        preview.optionsLoadingContentHash !== contentHash
      ) {
        return;
      }
      preview.options = null;
      preview.optionsStatus = "error";
      preview.optionsLoadingContentHash = null;
      preview.optionsError = error.message || "Could not load port matches.";
      renderEditor();
    });
}

function portPreviewOptionsAreCurrent(tab, preview = portPreviewState(tab)) {
  return Boolean(
    preview.options &&
      preview.optionsContentHash === stableStringHash(tab.content),
  );
}

function initializePortPreviewSelections(tab, groups) {
  const preview = portPreviewState(tab);
  for (const group of groups) {
    const current = preview.selectedMatches[group.connection_port_id] || {};
    const geometry =
      group.compatible_geometries?.find(
        (candidate) => candidate.asset_id === current.geometryId,
      ) || group.compatible_geometries?.[0];
    if (!geometry) {
      delete preview.selectedMatches[group.connection_port_id];
      continue;
    }
    const connection =
      geometry.connections?.find(
        (candidate) => candidate.name === current.connectionName,
      ) || geometry.connections?.[0];
    preview.selectedMatches[group.connection_port_id] = {
      geometryId: geometry.asset_id,
      connectionName: connection?.name || "",
    };
  }
}

function maybeRefreshInitialPortPreviewDraft(tab) {
  if (selectedPreviewMode(tab) !== "ports") {
    return;
  }
  tab.companionState ||= {};
  const draft = tab.companionState.editorPreviewDraft || null;
  const nextVariant = portPreviewVariant(tab);
  if (nextVariant.matches.length === 0) {
    return;
  }
  const draftMatches = Array.isArray(draft?.portPreviewVariant?.matches)
    ? draft.portPreviewVariant.matches
    : [];
  if (draft && draft.content !== tab.content) {
    return;
  }
  if (draft && draft.portPreviewVariant && draftMatches.length > 0) {
    return;
  }
  resetPortPreviewStatesForAsset(tab.asset);
  tab.companionState.editorPreviewDraft = {
    content: tab.content,
    refreshedAt: Date.now(),
    portPreviewVariant: nextVariant,
  };
}

function portPreviewSelectionForGroup(tab, group) {
  initializePortPreviewSelections(tab, [group]);
  return (
    portPreviewState(tab).selectedMatches[group.connection_port_id] || {
      geometryId: "",
      connectionName: "",
    }
  );
}

function portPreviewGeometryOptionAsset(geometry) {
  return {
    scope: "library",
    asset_ref: geometry.asset_ref,
    library_id: geometry.library_id,
    owner_id: geometry.library_id,
    owner_type: "library",
    asset_type: "brick-geometry",
    asset_id: geometry.asset_id,
    title: geometry.title || geometry.asset_id,
  };
}

function portPreviewConnectionKey(connection) {
  return `${connection.name}:${connection.connection_port_id || ""}`;
}

function portPreviewConnectionSelected(selectedPorts, key) {
  return selectedPorts[key] !== false;
}

function portPreviewMainOpacity(tab) {
  return Math.max(0, Math.min(1, portPreviewState(tab).mainOpacity));
}

function portPreviewMatchingOpacity(tab) {
  return Math.max(0, Math.min(1, portPreviewState(tab).matchingOpacity));
}

function portPreviewMatchingColor(tab) {
  const preview = portPreviewState(tab);
  if (preview.matchingColorTouched && normalizeHexColor(preview.matchingColor)) {
    return normalizeHexColor(preview.matchingColor);
  }
  const defaultColor = complementaryHexColor(brickGeometryPreviewColor());
  preview.matchingColor = defaultColor;
  return defaultColor;
}

function portPreviewEnact(tab) {
  return Boolean(portPreviewState(tab).enact);
}

function complementaryHexColor(hex) {
  const normalized = normalizeHexColor(hex) || defaultBrickGeometryPreviewColor;
  const red = Number.parseInt(normalized.slice(1, 3), 16) / 255;
  const green = Number.parseInt(normalized.slice(3, 5), 16) / 255;
  const blue = Number.parseInt(normalized.slice(5, 7), 16) / 255;
  const hsl = rgbToHsl(red, green, blue);
  return hslToHex((hsl.h + 0.5) % 1, hsl.s, hsl.l);
}

function rgbToHsl(red, green, blue) {
  const max = Math.max(red, green, blue);
  const min = Math.min(red, green, blue);
  const lightness = (max + min) / 2;
  if (max === min) {
    return { h: 0, s: 0, l: lightness };
  }
  const delta = max - min;
  const saturation =
    lightness > 0.5 ? delta / (2 - max - min) : delta / (max + min);
  let hue;
  if (max === red) {
    hue = (green - blue) / delta + (green < blue ? 6 : 0);
  } else if (max === green) {
    hue = (blue - red) / delta + 2;
  } else {
    hue = (red - green) / delta + 4;
  }
  return { h: hue / 6, s: saturation, l: lightness };
}

function hslToHex(hue, saturation, lightness) {
  const channel = (offset) => {
    const k = (offset + hue * 12) % 12;
    const a = saturation * Math.min(lightness, 1 - lightness);
    return lightness - a * Math.max(-1, Math.min(k - 3, 9 - k, 1));
  };
  const toHex = (value) =>
    Math.round(Math.max(0, Math.min(1, value)) * 255)
      .toString(16)
      .padStart(2, "0")
      .toUpperCase();
  return `#${toHex(channel(0))}${toHex(channel(8))}${toHex(channel(4))}`;
}

function portPreviewRequestPayload(tab, dimensions, options = {}) {
  const viewState = options.viewState || previewViewStateForTab(tab);
  const variant = normalizePortPreviewVariant(options.portPreviewVariant, tab);
  const payload = {
    asset_ref: tab.asset.asset_ref,
    updated_content: options.draftContent || tab.content,
    preview_width: dimensions.width,
    preview_height: dimensions.height,
    preview_scale: dimensions.scale,
    preview_color: brickGeometryPreviewColor(),
    matching_preview_color: variant.matchingColor,
    main_opacity: variant.mainOpacity,
    matching_opacity: variant.matchingOpacity,
    enact: variant.enact,
    matches: variant.matches,
  };
  if (viewState && !isDefaultPreviewViewState(viewState)) {
    payload.preview_view_mode = viewState.mode;
    payload.preview_yaw = viewState.yaw;
    payload.preview_pitch = viewState.pitch;
  }
  return payload;
}

function normalizePortPreviewVariant(variant, tab) {
  const source =
    variant && typeof variant === "object" ? variant : portPreviewVariant(tab);
  const mainOpacity = Number(source.mainOpacity);
  const matchingOpacity = Number(source.matchingOpacity);
  const matchingColor = normalizeHexColor(source.matchingColor);
  return {
    mainOpacity: Number.isFinite(mainOpacity)
      ? Math.max(0, Math.min(1, mainOpacity))
      : portPreviewMainOpacity(tab),
    matchingOpacity: Number.isFinite(matchingOpacity)
      ? Math.max(0, Math.min(1, matchingOpacity))
      : portPreviewMatchingOpacity(tab),
    matchingColor: matchingColor || portPreviewMatchingColor(tab),
    enact: Boolean(source.enact),
    matches: Array.isArray(source.matches)
      ? source.matches.map((match) => ({ ...match }))
      : [],
  };
}

function portPreviewSelectedMatches(tab) {
  const preview = portPreviewState(tab);
  if (!portPreviewOptionsAreCurrent(tab, preview)) {
    return [];
  }
  const groups = preview.options?.groups || [];
  const selectedPorts = selectedPortMap(tab);
  const matches = [];
  for (const group of groups) {
    const selection = portPreviewSelectionForGroup(tab, group);
    if (!selection.geometryId || !selection.connectionName) {
      continue;
    }
    for (const connection of group.target_connections || []) {
      if (!portPreviewConnectionSelected(selectedPorts, portPreviewConnectionKey(connection))) {
        continue;
      }
      matches.push({
        target_connection_name: connection.name,
        matching_brick_geometry_id: selection.geometryId,
        matching_connection_name: selection.connectionName,
      });
    }
  }
  return matches;
}

function portPreviewVariant(tab) {
  return {
    mainOpacity: portPreviewMainOpacity(tab),
    matchingOpacity: portPreviewMatchingOpacity(tab),
    matchingColor: portPreviewMatchingColor(tab),
    enact: portPreviewEnact(tab),
    matches: portPreviewSelectedMatches(tab),
  };
}

function bamsStepOpenState(tab) {
  tab.companionState ||= {};
  tab.companionState.bamsStepsOpen ||= {};
  return tab.companionState.bamsStepsOpen;
}

function setAllBamsStepsOpen(tab, steps, open) {
  const openState = bamsStepOpenState(tab);
  for (const step of steps) {
    openState[step.key] = open;
  }
}

function renderCompanionReferenceButton(reference, fallbackType) {
  if (!reference) {
    return makeElement("span", { className: "companion-muted", text: "-" });
  }
  const button = makeElement("button", {
    className: `companion-reference${reference.resolved === false ? " unresolved" : ""}`,
  });
  button.type = "button";
  button.disabled = reference.resolved === false;
  button.appendChild(
    createIcon(
      assetIconName(reference.asset_type || fallbackType),
      "companion-reference-icon",
    ),
  );
  button.appendChild(makeElement("span", { text: reference.asset_id || reference.title || "-" }));
  if (reference.resolved !== false) {
    button.addEventListener("click", () => openReferenceItem(reference).catch(showError));
  }
  return button;
}

function renderMaterialSwatch(color, opacity = 1) {
  const swatch = makeElement("span", { className: "material-swatch" });
  const normalizedHex = typeof color === "string" ? color.trim() : "";
  const match = normalizedHex.match(/^#?([0-9a-fA-F]{6})$/);
  if (match) {
    const fill = makeElement("span", { className: "material-swatch-fill" });
    fill.style.backgroundColor = materialPreviewFillColor(normalizedHex, opacity);
    swatch.appendChild(fill);
  }
  return swatch;
}

function renderCompanionFields(fields) {
  if (!fields || fields.length === 0) {
    return makeElement("p", { className: "status-line", text: "No fields." });
  }
  const list = makeElement("dl", { className: "companion-info" });
  for (const field of fields) {
    addDetail(list, field.label, field.value);
  }
  return list;
}

function flattenDetailFields(value, prefix = "") {
  if (value === null || value === undefined) {
    return [];
  }
  if (Array.isArray(value)) {
    return value.flatMap((item, index) =>
      flattenDetailFields(item, `${prefix}${prefix ? " " : ""}${index + 1}`),
    );
  }
  if (typeof value !== "object") {
    return [{ label: prefix || "Value", value: formatDetailValue(value) }];
  }
  return Object.entries(value)
    .filter(([key]) => key !== "type")
    .flatMap(([key, child]) => {
      const label = prefix ? `${prefix} ${humanizeIdentifier(key)}` : humanizeIdentifier(key);
      if (child && typeof child === "object") {
        return flattenDetailFields(child, label);
      }
      return [{ label, value: formatDetailValue(child) }];
    });
}

function formatDetailValue(value) {
  if (value === null || value === undefined || value === "") {
    return "-";
  }
  if (typeof value === "boolean") {
    return value ? "true" : "false";
  }
  return String(value);
}

function humanizeIdentifier(value) {
  return titleCase(String(value).replaceAll("_", " ").replaceAll("-", " "));
}

function renderEditorTab(tab) {
  const tabButton = makeElement("button", {
    className: `editor-tab${tab.tabId === state.activeTabId ? " active" : ""}${
      tab.dirty ? " dirty" : ""
    }`,
  });
  tabButton.type = "button";
  tabButton.appendChild(createIcon(editorTabIconName(tab), "editor-tab-icon"));
  tabButton.appendChild(
    makeElement("span", {
      className: "editor-tab-title",
      text: tabTitle(tab),
    }),
  );
  if (tab.dirty) {
    tabButton.appendChild(makeElement("span", { className: "editor-tab-dirty-marker", text: "*" }));
  }
  const closeButton = makeElement("span", {
    className: "editor-tab-close",
  });
  closeButton.appendChild(createIcon("close-tab", "editor-tab-close-icon"));
  closeButton.addEventListener("click", (event) => {
    event.stopPropagation();
    closeTab(tab.tabId);
  });
  tabButton.appendChild(closeButton);
  tabButton.addEventListener("click", () => {
    state.activeTabId = tab.tabId;
    syncAndRenderSelection();
    renderEditor();
    saveEditorWorkspace();
  });
  tabButton.addEventListener("contextmenu", (event) => {
    event.preventDefault();
    event.stopPropagation();
    openEditorTabContextMenu(tab, event.clientX, event.clientY);
  });
  return tabButton;
}

function editorTabIconName(tab) {
  if (isTagCloudTab(tab)) {
    return "tag-cloud";
  }
  if (tab.scope === "asset") {
    return assetIconName(tab.asset.asset_type);
  }
  return configFileIconName(tab.fileRef?.kind);
}

function configFileIconName(kind) {
  return {
    "project-config": "settings",
    "cli-config": "settings",
  }[kind] || "file";
}

function closeTab(tabId) {
  const tab = state.openTabs.find((candidate) => candidate.tabId === tabId);
  if (!tab) {
    return;
  }
  closeEditorTabs([tab], { singleTab: true });
}

function closeEditorTabs(tabs, options = {}) {
  closeEditorTabContextMenu();
  const tabSet = new Set(tabs);
  const closableTabs = state.openTabs.filter(
    (tab) => tabSet.has(tab) && !tab.busy,
  );
  if (closableTabs.length === 0) {
    return false;
  }
  const dirtyTabs = closableTabs.filter((tab) => tab.dirty);
  if (
    dirtyTabs.length > 0 &&
    !options.skipDirtyPrompt &&
    !window.confirm(closeTabsMessage(dirtyTabs, options))
  ) {
    return false;
  }
  const closedIds = new Set(closableTabs.map((tab) => tab.tabId));
  const closedIndexes = closableTabs
    .map((tab) => state.openTabs.indexOf(tab))
    .filter((index) => index >= 0);
  const fallbackIndex = Math.min(...closedIndexes);
  for (const tab of closableTabs) {
    cleanupClosedTab(tab);
  }
  state.openTabs = state.openTabs.filter((tab) => !closedIds.has(tab.tabId));
  if (!state.openTabs.some((tab) => tab.tabId === state.activeTabId)) {
    const nextTab =
      state.openTabs[fallbackIndex] ||
      state.openTabs[fallbackIndex - 1] ||
      state.openTabs[state.openTabs.length - 1] ||
      null;
    state.activeTabId = nextTab ? nextTab.tabId : null;
  }
  syncAndRenderSelection();
  renderEditor();
  saveEditorWorkspace();
  return true;
}

function closeTabsMessage(dirtyTabs, options = {}) {
  if (options.singleTab) {
    return "Close this tab and discard unsaved changes?";
  }
  const count = dirtyTabs.length;
  return `Close ${count} tab${count === 1 ? "" : "s"} with unsaved changes?`;
}

function cleanupClosedTab(tab) {
  clearBamsStepAutoRefresh(tab);
  clearEditorPreviewAutoRefresh(tab);
  if (isTagCloudTab(tab)) {
    clearTagCloudLayoutObserver();
  }
}

function editorTabContextMenuActions(anchorTab) {
  const anchorIndex = state.openTabs.indexOf(anchorTab);
  return [
    {
      label: "Close all tabs",
      tabs: state.openTabs,
    },
    {
      label: "Close other tabs",
      tabs: state.openTabs.filter((tab) => tab !== anchorTab),
    },
    {
      label: "Close tabs to the right",
      tabs: anchorIndex >= 0 ? state.openTabs.slice(anchorIndex + 1) : [],
    },
    {
      label: "Close tabs without unsaved changes",
      tabs: state.openTabs.filter((tab) => !tab.dirty),
      skipDirtyPrompt: true,
    },
  ];
}

function closableEditorTabs(tabs) {
  const tabSet = new Set(tabs);
  return state.openTabs.filter((tab) => tabSet.has(tab) && !tab.busy);
}

function openEditorTabContextMenu(tab, x, y) {
  state.editorTabContextMenu = { tabId: tab.tabId, x, y };
  renderEditorTabContextMenu();
}

function closeEditorTabContextMenu() {
  state.editorTabContextMenu = null;
  if (state.editorTabContextMenuElement) {
    state.editorTabContextMenuElement.remove();
    state.editorTabContextMenuElement = null;
  }
}

function renderEditorTabContextMenu() {
  closeEditorTabContextMenuElement();
  const menuState = state.editorTabContextMenu;
  const anchorTab = state.openTabs.find((tab) => tab.tabId === menuState?.tabId);
  if (!anchorTab) {
    state.editorTabContextMenu = null;
    return;
  }
  const menu = makeElement("div", { className: "editor-tab-context-menu" });
  menu.setAttribute("role", "menu");
  menu.addEventListener("click", (event) => event.stopPropagation());
  menu.addEventListener("contextmenu", (event) => event.preventDefault());
  for (const action of editorTabContextMenuActions(anchorTab)) {
    const targets = closableEditorTabs(action.tabs);
    const button = makeElement("button", {
      className: "editor-tab-context-menu-item",
      text: action.label,
    });
    button.type = "button";
    button.setAttribute("role", "menuitem");
    button.disabled = targets.length === 0;
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      closeEditorTabContextMenu();
      closeEditorTabs(targets, { skipDirtyPrompt: action.skipDirtyPrompt });
    });
    menu.appendChild(button);
  }
  document.body.appendChild(menu);
  state.editorTabContextMenuElement = menu;
  positionEditorTabContextMenu(menu, menuState.x, menuState.y);
}

function closeEditorTabContextMenuElement() {
  if (state.editorTabContextMenuElement) {
    state.editorTabContextMenuElement.remove();
    state.editorTabContextMenuElement = null;
  }
}

function positionEditorTabContextMenu(menu, x, y) {
  const margin = 8;
  const rect = menu.getBoundingClientRect();
  const left = Math.min(x, window.innerWidth - rect.width - margin);
  const top = Math.min(y, window.innerHeight - rect.height - margin);
  menu.style.left = `${Math.max(margin, left)}px`;
  menu.style.top = `${Math.max(margin, top)}px`;
}

function hasDirtyTabs() {
  return state.openTabs.some((tab) => tab.dirty);
}

function renderEditorTabsOnly() {
  const currentScroll = elements.editorTabs.scrollLeft;
  elements.editorTabs.replaceChildren();
  for (const tab of state.openTabs) {
    elements.editorTabs.appendChild(renderEditorTab(tab));
  }
  elements.editorTabs.scrollLeft = currentScroll;
}

function renderDiagnostics(tab) {
  const panel = makeElement("section", { className: "diagnostics-panel" });
  panel.appendChild(
    makeElement("h3", {
      text: tab.status || "Diagnostics",
    }),
  );
  panel.appendChild(renderResultSummary(tab));
  const resultDetails = renderResultDetails(tab);
  if (resultDetails) {
    panel.appendChild(resultDetails);
  }
  if (!tab.diagnostics || tab.diagnostics.length === 0) {
    panel.appendChild(makeElement("p", { className: "status-line", text: "No diagnostics." }));
    return panel;
  }
  for (const severity of ["error", "warning", "info"]) {
    const diagnostics = tab.diagnostics.filter(
      (diagnostic) => diagnostic.severity === severity,
    );
    if (diagnostics.length === 0) {
      continue;
    }
    const group = makeElement("div", {
      className: `diagnostic-group ${severity}`,
    });
    group.appendChild(
      makeElement("h4", {
        text: `${titleCase(severity)}s (${diagnostics.length})`,
      }),
    );
    const list = makeElement("ul");
    for (const diagnostic of diagnostics) {
      const item = makeElement("li", {
        className: `diagnostic ${diagnostic.severity}`,
        text: diagnostic.message,
      });
      if (diagnostic.field_path) {
        item.appendChild(makeElement("small", { text: ` (${diagnostic.field_path})` }));
      }
      if (diagnostic.line || diagnostic.column) {
        const location = [
          diagnostic.line ? `line ${diagnostic.line}` : null,
          diagnostic.column ? `column ${diagnostic.column}` : null,
        ]
          .filter(Boolean)
          .join(", ");
        item.appendChild(makeElement("small", { text: ` (${location})` }));
      }
      list.appendChild(item);
    }
    group.appendChild(list);
    panel.appendChild(group);
  }
  return panel;
}

function renderResultDetails(tab) {
  const result = tab.lastResult;
  if (!hasResultDetails(result)) {
    return null;
  }
  const section = makeElement("div", { className: "result-details" });
  if (result.idChanged) {
    const group = makeElement("div", { className: "result-detail-group" });
    group.appendChild(makeElement("h4", { text: "ID Change" }));
    const details = makeElement("dl", { className: "result-info" });
    addDetail(details, "Original", result.originalId || "-");
    addDetail(details, "Updated", result.updatedId || "-");
    group.appendChild(details);
    section.appendChild(group);
  }
  if (result.sourcePathName && result.targetPathName) {
    const group = makeElement("div", { className: "result-detail-group" });
    group.appendChild(
      makeElement("h4", {
        text:
          result.sourcePathKind === "directory"
            ? "Source Directory Rename"
            : "Source Filename Rename",
      }),
    );
    const details = makeElement("dl", { className: "result-info" });
    addDetail(details, "From", result.sourcePathName);
    addDetail(details, "To", result.targetPathName);
    group.appendChild(details);
    section.appendChild(group);
  }
  if ((result.updatedFiles || []).length > 0) {
    const group = makeElement("div", { className: "result-detail-group" });
    group.appendChild(makeElement("h4", { text: `Updated Files (${result.updatedFiles.length})` }));
    const list = makeElement("div", { className: "result-list" });
    for (const file of result.updatedFiles) {
      list.appendChild(renderUpdatedFileItem(file));
    }
    group.appendChild(list);
    section.appendChild(group);
  }
  if ((result.updatedReferences || []).length > 0) {
    const group = makeElement("div", { className: "result-detail-group" });
    group.appendChild(
      makeElement("h4", {
        text: `Updated References (${result.updatedReferences.length})`,
      }),
    );
    const list = makeElement("div", { className: "reference-list" });
    for (const item of result.updatedReferences) {
      list.appendChild(renderReferenceItem(item));
    }
    group.appendChild(list);
    section.appendChild(group);
  }
  if ((result.affectedAssets || []).length > 0) {
    const group = makeElement("div", { className: "result-detail-group" });
    group.appendChild(
      makeElement("h4", {
        text: `Affected Assets (${result.affectedAssets.length})`,
      }),
    );
    const list = makeElement("div", { className: "reference-list" });
    for (const item of result.affectedAssets) {
      list.appendChild(renderReferenceItem(item));
    }
    group.appendChild(list);
    section.appendChild(group);
  }
  return section;
}

function renderUpdatedFileItem(file) {
  const item = makeElement("div", { className: "updated-file-item" });
  item.appendChild(createIcon("file", "reference-item-icon"));
  item.appendChild(
    makeElement("span", {
      className: "updated-file-name",
      text: file.source_filename || file.source_file || "-",
    }),
  );
  if (file.reason) {
    item.appendChild(makeElement("span", { className: "updated-file-reason", text: file.reason }));
  }
  if (file.node) {
    item.appendChild(renderReferenceItem(file.node));
  }
  return item;
}

function renderResultSummary(tab) {
  const summary = makeElement("div", { className: "diagnostic-summary" });
  const counts = diagnosticCounts(tab.diagnostics || []);
  summary.appendChild(
    makeElement("span", {
      className: counts.error > 0 ? "summary-pill error" : "summary-pill ok",
      text: diagnosticSummaryText(counts),
    }),
  );
  if (tab.lastResult && typeof tab.lastResult.canSave === "boolean") {
    summary.appendChild(
      makeElement("span", {
        className: tab.lastResult.canSave
          ? "summary-pill saveable"
          : "summary-pill blocked",
        text: tab.lastResult.canSave ? "Saveable" : "Blocked",
      }),
    );
  }
  if (tab.lastResult?.idChanged) {
    summary.appendChild(
      makeElement("span", {
        className: "summary-pill warning",
        text: `ID changed to ${tab.lastResult.updatedId}`,
      }),
    );
  }
  if (tab.lastResult?.sourcePathName && tab.lastResult?.targetPathName) {
    summary.appendChild(
      makeElement("span", {
        className: "summary-pill warning",
        text: `Source path rename to ${tab.lastResult.targetPathName}`,
      }),
    );
  }
  return summary;
}

function hasResultDetails(result) {
  return Boolean(
    result &&
      (result.idChanged ||
        (result.sourceFilename && result.targetFilename) ||
        (result.sourcePathName && result.targetPathName) ||
        (result.updatedFiles || []).length > 0 ||
        (result.updatedReferences || []).length > 0 ||
        (result.affectedAssets || []).length > 0),
  );
}

function diagnosticCounts(diagnostics) {
  const counts = { error: 0, warning: 0, info: 0 };
  for (const diagnostic of diagnostics) {
    if (Object.hasOwn(counts, diagnostic.severity)) {
      counts[diagnostic.severity] += 1;
    } else {
      counts.info += 1;
    }
  }
  return counts;
}

function diagnosticSummaryText(counts) {
  const parts = [];
  if (counts.error > 0) {
    parts.push(`${counts.error} ${counts.error === 1 ? "error" : "errors"}`);
  }
  if (counts.warning > 0) {
    parts.push(`${counts.warning} ${counts.warning === 1 ? "warning" : "warnings"}`);
  }
  if (counts.info > 0) {
    parts.push(`${counts.info} info`);
  }
  return parts.length === 0 ? "No diagnostics" : parts.join(", ");
}

function makeActionButton(variant, label, iconName) {
  const button = makeElement("button", {
    className: `action-button ${variant}`,
  });
  button.appendChild(createIcon(iconName, "action-button-icon"));
  button.appendChild(makeElement("span", { text: label }));
  return button;
}

function makeIconButton(iconName, label) {
  const button = makeElement("button", { className: "icon-button" });
  button.type = "button";
  button.title = label;
  button.setAttribute("aria-label", label);
  button.appendChild(createIcon(iconName, "icon-button-icon"));
  return button;
}

function treeNodeIconName(node) {
  if (allAssetTypes.includes(node.kind)) {
    return assetIconName(node.kind);
  }
  if (node.kind === "asset-type") {
    return assetIconName(node.id);
  }
  if (node.kind === "project") {
    return "project";
  }
  if (node.kind === "library") {
    return "library";
  }
  if (node.kind === "group" && node.id === "linked-libraries") {
    return "library";
  }
  if (node.kind === "group") {
    return "folder";
  }
  if (node.kind === "project-definition-type") {
    return "folder";
  }
  return "file";
}

function createTreeIcon(node) {
  const frame = makeElement("span", {
    className:
      node.kind === "asset-type" ||
      (node.kind === "group" && node.id === "linked-libraries")
        ? "tree-icon-frame category-icon-frame"
        : "tree-icon-frame",
  });
  frame.appendChild(createIcon(treeNodeIconName(node), "tree-icon"));
  return frame;
}

function assetIconName(assetType) {
  return assetTypeIconNames[assetType] || "file";
}

function createIcon(name, className = "") {
  const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  icon.classList.add("ui-icon");
  for (const item of className.split(" ").filter(Boolean)) {
    icon.classList.add(item);
  }
  icon.setAttribute("aria-hidden", "true");
  icon.setAttribute("focusable", "false");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#icon-${name}`);
  icon.appendChild(use);
  return icon;
}

function addDetail(list, label, value) {
  list.appendChild(makeElement("dt", { text: label }));
  list.appendChild(makeElement("dd", { text: text(value) }));
}

async function reloadProjectData() {
  const scrollSnapshot = captureMainPanelScroll();
  const [project, tree] = await Promise.all([
    loadJson("/api/project"),
    loadJson("/api/project/tree"),
  ]);
  state.project = project;
  state.tree = tree;
  renderOverview();
  renderTree();
  fillFilters();
  await loadAllBrowserItems();
  await loadBrowserItems();
  rememberMainPanelScroll(scrollSnapshot);
  restoreMainPanelScroll(scrollSnapshot);
}

function bindEvents() {
  document.addEventListener("click", () => {
    closeAssetReferencePickers();
    closeEditorTabContextMenu();
    closeStructureContextMenu();
  });
  document.addEventListener("contextmenu", (event) => {
    if (
      !event.target.closest(".editor-tab") &&
      !event.target.closest(".editor-tab-context-menu") &&
      !event.target.closest(".tree-row")
    ) {
      closeEditorTabContextMenu();
      closeStructureContextMenu();
    }
  });
  document.addEventListener("scroll", () => {
    closeEditorTabContextMenu();
    closeStructureContextMenu();
  }, true);
  elements.overviewTab.addEventListener("click", () => setMainPanelMode("overview"));
  elements.structureTab.addEventListener("click", () => setMainPanelMode("structure"));
  elements.assetsTab.addEventListener("click", () => setMainPanelMode("assets"));
  elements.operationsTab.addEventListener("click", () =>
    setMainPanelMode("operations"),
  );
  elements.settingsTab.addEventListener("click", () => setMainPanelMode("settings"));
  elements.refreshAssets.addEventListener("click", () =>
    loadBrowserItems().catch(showError),
  );
  elements.clearAssetFilters.addEventListener("click", clearAssetFilters);
  elements.clearCompletedOperations.addEventListener("click", clearCompletedOperations);
  elements.libraryFilter.addEventListener("change", () =>
    loadBrowserItems().catch(showError),
  );
  elements.assetTypeFilter.addEventListener("change", () =>
    loadBrowserItems().catch(showError),
  );
  elements.tagFilter.addEventListener("change", () =>
    loadBrowserItems().catch(showError),
  );
  elements.themeSelect.addEventListener("change", () => {
    applyTheme(elements.themeSelect.value);
  });
  elements.assetPreviewHeight.addEventListener("change", () => {
    applyAssetPreviewHeight(elements.assetPreviewHeight.value, {
      refreshPreviews: true,
    });
  });
  elements.previewRenderScale.addEventListener("change", () => {
    applyPreviewRenderScale(elements.previewRenderScale.value, {
      refreshPreviews: true,
    });
  });
  elements.brickGeometryPreviewColor.addEventListener("change", () => {
    applyBrickGeometryPreviewColor(elements.brickGeometryPreviewColor.value, {
      refreshPreviews: true,
    });
  });
  elements.generatedObjectSize.addEventListener("change", () => {
    applyGeneratedObjectSize(elements.generatedObjectSize.value, {
      refreshPreviews: true,
    });
  });
  elements.previewViewControls.addEventListener("change", () => {
    applyPreviewViewControlsEnabled(elements.previewViewControls.checked, {
      refreshPreviews: true,
    });
  });
  elements.refreshPreviewImages.addEventListener("click", refreshPreviewImageSeed);
  elements.clearPreviewCache.addEventListener("click", () =>
    clearPreviewCache().catch(showError),
  );
  elements.clearAllCaches.addEventListener("click", () =>
    clearAllCaches().catch(showError),
  );
  window.addEventListener("keydown", handleKeyboardShortcut);
  window.addEventListener("resize", closeEditorTabContextMenu);
  window.addEventListener("beforeunload", (event) => {
    if (!hasDirtyTabs()) {
      return;
    }
    event.preventDefault();
    event.returnValue = "";
  });
}

function handleKeyboardShortcut(event) {
  if (event.key === "Escape" && state.activeModal) {
    event.preventDefault();
    state.activeModal = null;
    renderActiveModal();
    return;
  }
  if (event.key === "Escape" && state.editorTabContextMenu) {
    event.preventDefault();
    closeEditorTabContextMenu();
    return;
  }
  if (event.key === "Escape" && state.structureContextMenu) {
    event.preventDefault();
    closeStructureContextMenu();
    return;
  }
  const modifier = event.metaKey || event.ctrlKey;
  if (!modifier) {
    return;
  }
  const key = event.key.toLowerCase();
  if (key === "s") {
    event.preventDefault();
    saveActiveTab().catch(showError);
  } else if (key === "enter") {
    event.preventDefault();
    checkActiveTab().catch(showError);
  } else if (key === "w") {
    const tab = activeTab();
    if (tab) {
      event.preventDefault();
      closeTab(tab.tabId);
    }
  }
}

function applyTheme(theme) {
  const selectedTheme = themes.includes(theme) ? theme : "light";
  document.documentElement.dataset.theme = selectedTheme;
  localStorage.setItem(themeStorageKey, selectedTheme);
  elements.themeSelect.value = selectedTheme;
}

function restoreTheme() {
  applyTheme(localStorage.getItem(themeStorageKey) || "light");
}

function restoreMainPanelMode() {
  const mode = localStorage.getItem(mainPanelModeStorageKey) || "overview";
  setMainPanelMode(mode);
}

function showError(error) {
  elements.editorContent.replaceChildren(
    makeElement("p", { className: "error-line", text: error.message }),
  );
}

async function start() {
  restoreTheme();
  restoreAssetPreviewHeight();
  restorePreviewRenderScale();
  restoreBrickGeometryPreviewColor();
  restoreGeneratedObjectSize();
  restorePreviewViewControlsEnabled();
  restoreImageUrlSeed();
  restoreTreeExpansion();
  bindEvents();
  attachPanelScroller(
    "assets",
    elements.assetsPanel.querySelector(".main-section-content"),
  );
  attachPanelScroller(
    "operations",
    elements.operationsPanel.querySelector(".main-section-content"),
  );
  attachPanelScroller(
    "settings",
    elements.settingsPanel.querySelector(".main-section-content"),
  );
  const [project, tree] = await Promise.all([
    loadJson("/api/project"),
    loadJson("/api/project/tree"),
    loadPreviewCapabilities(),
  ]);
  state.project = project;
  state.tree = tree;
  renderOverview();
  renderOperationsPanel();
  subscribeOperations(renderOperationsPanel);
  loadOperations()
    .then((payload) => hydrateOperationRegistry(payload.operations))
    .catch(() => {});
  renderTree();
  fillFilters();
  restoreAssetFilters();
  restoreMainPanelMode();
  await loadAllBrowserItems();
  await loadBrowserItems();
  await restoreEditorWorkspace();
}

start().catch(showError);
