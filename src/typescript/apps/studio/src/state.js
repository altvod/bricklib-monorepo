
const libraryAssetTypes = [
  "connection-primitive",
  "connection-port",
  "brick-geometry",
  "material",
  "materialized-brick",
  "camera-preset",
  "lighting-preset",
  "renderer-preset",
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
  "transition-style",
  "composition",
  "video",
];

const allAssetTypes = [...libraryAssetTypes, ...projectAssetTypes];

export const configFileTypes = ["cli-config", "studio-config"];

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
  "renderer-preset",
  "scene-preset",
  "variable",
  "document",
  "page-format",
  "document-export-profile",
  "video-export-profile",
  "manual-animation-style",
  "transition-style",
  "manual-style",
  "composition",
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
  "renderer-preset": "scene-preset",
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
  "transition-style": "manual-animation-style",
  "manual-animation-style": "manual-animation-style",
  composition: "composition",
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
  "renderer-preset": "renderer",
  "scene-preset": "scene",
  "page-format": "page-format",
  "document-export-profile": "document-export-profile",
  "video-export-profile": "video-export-profile",
  "manual-animation-style": "manual-animation-style",
  "transition-style": "transition-style",
  "manual-style": "manual-style",
  composition: "composition",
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
  bamsStepPreviewJobs: new Set(),
  bamsStepPreviewQueuedKeys: new Set(),
  bamsStepPreviewGeneration: 0,
  documentPreviewStates: {},
  documentPreviewGeneration: 0,
  documentCacheClearingKeys: new Set(),
  imageUrlSeed: null,
  assets: [],
  allBrowserItems: [],
  refinements: {},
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

const maxConcurrentBamsStepPreviewRequests = 2;

const defaultAssetPreviewHeight = 112;

const minAssetPreviewHeight = 72;

const maxAssetPreviewHeight = 192;

const defaultBrickGeometryPreviewColor = "#E19F5A";

const defaultGeneratedObjectSize = 20;

const minGeneratedObjectSize = 1;

const maxGeneratedObjectSize = 200;

const generatedPreviewAssetTypes = new Set([
  "renderer-preset",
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
  "renderer-preset",
  "brick-geometry",
  "materialized-brick",
  "camera-preset",
  "lighting-preset",
  "scene-preset",
]);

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
  assetFilterSection: document.querySelector("#asset-filter-section"),
  assetFilterCount: document.querySelector("#asset-filter-count"),
  assetFilterSummary: document.querySelector("#asset-filter-summary"),
  specificFilters: document.querySelector("#asset-specific-filters"),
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

const operationRegistry = {
  snapshots: new Map(),
  activeIds: new Set(),
  subscribers: new Map(),
  globalSubscribers: new Set(),
  expandedIds: new Set(),
  taskScrollPositions: new Map(),
  pollTimer: null,
};

export { allAssetTypes, assetDragMimeType, assetFiltersStorageKey, assetPreviewHeightStorageKey, assetTypeIconNames, bamsAutoRefreshStorageKey, bamsStepRefreshDelayMs, brickGeometryConnectionDragMimeType, brickGeometryPreviewColorStorageKey, browserItemTypes, connectionPortPlacementDragMimeType, connectionPreviewAssetTypes, defaultAssetPreviewHeight, defaultBrickGeometryPreviewColor, defaultGeneratedObjectSize, documentLayerDragMimeType, editorModeRegistry, editorPreviewRefreshDelayMs, editorWorkspaceStorageKey, elements, generatedObjectSizeStorageKey, generatedPreviewAssetTypes, generatedPreviewShapes, genericPreviewAssetTypes, imageUrlSeedStorageKey, lightingPresetLightDragMimeType, mainPanelModeStorageKey, maxAssetPreviewHeight, maxConcurrentBamsStepPreviewRequests, maxConcurrentPreviewRequests, maxGeneratedObjectSize, minAssetPreviewHeight, minGeneratedObjectSize, operationRegistry, previewRenderScaleStorageKey, previewViewControlsStorageKey, previewViewPitchLimit, previewViewStepDegrees, previewViewSupportedAssetTypes, setBrickDragMimeType, state, structuredEditorAssetTypes, tagCloudTabId, themeStorageKey, themes, transformationStepDragMimeType, treeExpansionStorageKey };
