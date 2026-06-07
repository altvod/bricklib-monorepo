const assetTypes = [
  "connection-primitive",
  "connection-port",
  "brick-geometry",
  "material",
  "materialized-brick",
  "camera-preset",
  "lighting-preset",
  "scene-preset",
  "variable",
];

const assetTypeIconNames = {
  "connection-primitive": "connection-primitive",
  "connection-port": "connection-port",
  "brick-geometry": "brick-geometry",
  material: "material",
  "materialized-brick": "materialized-brick",
  "camera-preset": "camera-preset",
  "lighting-preset": "lighting-preset",
  "scene-preset": "scene-preset",
  variable: "variable",
};

const editorModeRegistry = {
  "brick-geometry": "brick-geometry",
  "materialized-brick": "materialized-brick",
  variable: "variable",
  manual: "bams-script",
  "camera-preset": "camera",
  "lighting-preset": "lighting",
  "scene-preset": "scene",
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
  previewQueuedKeys: new Set(),
  assets: [],
  openTabs: [],
  activeTabId: null,
  treeExpansion: {},
  selectedTreeNodeKey: null,
  selectedAssetKey: null,
  assetTreeKeys: {},
  projectFileTreeKeys: {},
  assetsLoading: false,
  assetsError: null,
  restoringWorkspace: false,
  panelScroll: {},
  activeAssetDetails: null,
  assetTooltipHideTimer: null,
};

const themeStorageKey = "bricklib-theme";
const mainPanelModeStorageKey = "bricklib-main-panel-mode";
const assetFiltersStorageKey = "bricklib-asset-filters";
const treeExpansionStorageKey = "bricklib-tree-expansion";
const editorWorkspaceStorageKey = "bricklib-editor-workspace";
const assetPreviewHeightStorageKey = "bricklib-asset-preview-height";
const previewRenderScaleStorageKey = "bricklib-preview-render-scale";
const brickGeometryPreviewColorStorageKey = "bricklib-brick-geometry-preview-color";
const maxConcurrentPreviewRequests = 6;
const defaultAssetPreviewHeight = 112;
const minAssetPreviewHeight = 72;
const maxAssetPreviewHeight = 192;
const defaultBrickGeometryPreviewColor = "#E19F5A";

const elements = {
  overviewTab: document.querySelector("#overview-tab"),
  structureTab: document.querySelector("#structure-tab"),
  assetsTab: document.querySelector("#assets-tab"),
  settingsTab: document.querySelector("#settings-tab"),
  overviewPanel: document.querySelector("#overview-panel"),
  structurePanel: document.querySelector("#structure-panel"),
  assetsPanel: document.querySelector("#assets-panel"),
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
  refreshAssets: document.querySelector("#refresh-assets"),
  themeSelect: document.querySelector("#theme-select"),
  assetPreviewHeight: document.querySelector("#asset-preview-height"),
  previewRenderScale: document.querySelector("#preview-render-scale"),
  brickGeometryPreviewColor: document.querySelector("#brick-geometry-preview-color"),
  previewCacheWarning: document.querySelector("#preview-cache-warning"),
  clearRenderCache: document.querySelector("#clear-render-cache"),
  renderCacheStatus: document.querySelector("#render-cache-status"),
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
  const saved = state.panelScroll[name];
  if (saved) {
    element.scrollTop = saved.top || 0;
    element.scrollLeft = saved.left || 0;
  }
  element.addEventListener("scroll", () => {
    state.panelScroll[name] = {
      top: element.scrollTop,
      left: element.scrollLeft,
    };
  });
}

function setMainPanelMode(mode) {
  const modes = {
    overview: [elements.overviewTab, elements.overviewPanel],
    structure: [elements.structureTab, elements.structurePanel],
    assets: [elements.assetsTab, elements.assetsPanel],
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

  elements.overviewPanel.appendChild(makeMainSectionHeading("Overview"));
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

  if (node.children && node.children.length > 0) {
    const children = makeElement("ul");
    for (const child of node.children) {
      children.appendChild(renderTreeNode(child, nodeKey, childContext));
    }
    const collapsed = isCollapsedTreeNode(node, nodeKey);
    children.hidden = collapsed;
    marker.textContent = collapsed ? "+" : "-";
    item.appendChild(children);
    button.addEventListener("click", () => {
      const hidden = children.hidden;
      children.hidden = !hidden;
      marker.textContent = hidden ? "-" : "+";
      state.selectedTreeNodeKey = nodeKey;
      state.treeExpansion[nodeKey] = hidden;
      saveTreeExpansion();
      renderTree();
    });
  } else {
    registerTreeLeaf(node, nodeKey, childContext);
    button.addEventListener("click", () => {
      openTreeNode(node, childContext).catch(showError);
      renderTree();
    });
  }

  return item;
}

function registerTreeLeaf(node, nodeKey, context) {
  if (assetTypes.includes(node.kind)) {
    state.assetTreeKeys[
      assetKey({
        library_id: context.libraryId,
        asset_type: node.kind,
        asset_id: node.id,
      })
    ] = nodeKey;
  } else if (node.editor_ref && node.editor_ref.scope === "project-file") {
    state.projectFileTreeKeys[projectFileKey(node.editor_ref)] = nodeKey;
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
  if (!assetTypes.includes(node.kind)) {
    if (node.editor_ref && node.editor_ref.scope === "project-file") {
      await openProjectFile(node.editor_ref, node.title || node.id);
    }
    return;
  }

  const asset =
    state.assets.find(
    (item) => item.asset_type === node.kind && item.asset_id === node.id,
    ) ||
    {
      library_id: context.libraryId,
      asset_type: node.kind,
      asset_id: node.id,
      source_filename: node.source_filename,
      tags: node.tags || [],
    };
  await openAsset(asset);
}

function fillFilters() {
  elements.libraryFilter.replaceChildren();
  elements.libraryFilter.appendChild(new Option("All libraries", ""));
  for (const library of state.project.libraries) {
    elements.libraryFilter.appendChild(new Option(library.id, library.id));
  }

  elements.assetTypeFilter.replaceChildren();
  elements.assetTypeFilter.appendChild(new Option("All asset types", ""));
  for (const assetType of assetTypes) {
    elements.assetTypeFilter.appendChild(new Option(titleCase(assetType), assetType));
  }
}

async function loadAssets() {
  saveAssetFilters();
  renderAssetFilterChips();
  state.assetsLoading = true;
  state.assetsError = null;
  renderAssets();
  const params = new URLSearchParams();
  if (elements.libraryFilter.value) {
    params.append("library_id", elements.libraryFilter.value);
  }
  if (elements.assetTypeFilter.value) {
    params.append("asset_type", elements.assetTypeFilter.value);
  }
  for (const tag of elements.tagFilter.value.split(/[,\s]+/).filter(Boolean)) {
    params.append("tag", tag);
  }

  const suffix = params.toString() ? `?${params.toString()}` : "";
  try {
    const payload = await loadJson(`/api/libraries/assets${suffix}`);
    state.assets = payload.items;
  } catch (error) {
    state.assets = [];
    state.assetsError = error.message;
  } finally {
    state.assetsLoading = false;
    renderAssets();
  }
}

function saveAssetFilters() {
  localStorage.setItem(
    assetFiltersStorageKey,
    JSON.stringify({
      library: elements.libraryFilter.value,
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
      loadAssets().catch(showError);
    });
    elements.activeAssetFilters.appendChild(chip);
  }
}

function activeAssetFilters() {
  const filters = [];
  if (elements.libraryFilter.value) {
    filters.push({
      label: "Library",
      value: elements.libraryFilter.value,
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
    elements.libraryFilter.value = filters.library || "";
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
  loadAssets().catch(showError);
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

function normalizeHexColor(value) {
  if (typeof value !== "string") {
    return null;
  }
  const match = /^#([0-9a-fA-F]{6})$/.exec(value.trim());
  return match ? `#${match[1].toUpperCase()}` : null;
}

function refreshPreviewCacheVariant() {
  elements.previewCacheWarning.hidden = false;
  resetPreviewQueue();
  refreshAllAssetPreviews();
  enqueueVisibleAssetPreviews();
}

async function clearRenderCache() {
  elements.clearRenderCache.disabled = true;
  elements.renderCacheStatus.textContent = "Clearing render cache...";
  try {
    const result = await sendJson("/api/previews/cache/clear", {});
    resetPreviewQueue();
    refreshAllAssetPreviews();
    enqueueVisibleAssetPreviews();
    elements.renderCacheStatus.textContent = `Cleared ${result.deleted_files} preview files.`;
  } catch (error) {
    elements.renderCacheStatus.textContent = `Could not clear render cache: ${error.message}`;
  } finally {
    elements.clearRenderCache.disabled = false;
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
  if (tab.scope === "project-file") {
    return {
      scope: "project-file",
      title: tab.title,
      primary_view: tab.primaryView || "source",
      file_ref: tab.fileRef,
    };
  }
  return {
    scope: "asset",
    primary_view: tab.primaryView || "source",
    asset_ref: {
      library_id: tab.asset.library_id,
      asset_type: tab.asset.asset_type,
      asset_id: tab.asset.asset_id,
      source_filename: tab.asset.source_filename || tab.sourceFilename,
      tags: tab.asset.tags || [],
    },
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
        await restoreAssetTab(tab.asset_ref, tab.primary_view);
      } else if (tab.scope === "project-file" && tab.file_ref) {
        await restoreProjectFileTab(tab.file_ref, tab.title, tab.primary_view);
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
  if (state.assetsLoading) {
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
      makeElement("p", { className: "status-line", text: "No matching assets." }),
    );
    return;
  }

  for (const asset of state.assets) {
    const card = makeElement("button", { className: "asset-card" });
    card.type = "button";
    card.setAttribute(
      "aria-label",
      `${asset.asset_id}, ${asset.library_id} ${asset.asset_type}`,
    );
    card.classList.toggle("selected", assetKey(asset) === state.selectedAssetKey);
    const preview = makeElement("div", { className: "asset-card-preview" });
    preview.dataset.previewAssetKey = assetKey(asset);
    card.appendChild(preview);

    const title = makeElement("strong", { className: "asset-card-title" });
    title.appendChild(createIcon(assetIconName(asset.asset_type), "asset-card-icon"));
    title.appendChild(makeElement("span", { text: asset.asset_id }));
    card.appendChild(title);

    const details = makeElement("dl", { className: "asset-card-details" });
    addDetail(details, "Library", asset.library_id);
    addDetail(details, "Asset type", asset.asset_type);
    addDetail(details, "Source file", asset.source_filename || "-");
    addDetail(details, "Tags", asset.tags.join(", ") || "-");
    card.appendChild(details);

    card.addEventListener("mouseenter", (event) => showAssetDetails(details, event));
    card.addEventListener("mousemove", (event) => showAssetDetails(details, event));
    card.addEventListener("focus", () => showAssetDetails(details, null, card));
    card.addEventListener("mouseleave", () => scheduleHideAssetDetails(details));
    card.addEventListener("blur", () => hideAssetDetails(details));
    card.addEventListener("click", () => openAsset(asset).catch(showError));
    elements.assetList.appendChild(card);
    initializeAssetPreview(asset, preview);
  }
}

function initializeAssetPreview(asset, container) {
  renderAssetPreview(asset, container);
  enqueueAssetPreview(asset, container);
}

function renderAssetPreview(asset, container) {
  if (asset.asset_type === "variable") {
    renderVariablePreview(asset, container);
    return;
  }
  const dimensions = previewDimensionsForElement(container);
  const key = previewStateKey(asset, dimensions);
  container.dataset.previewStateKey = key;
  const previewState = state.previewStates[key];
  container.replaceChildren();
  container.dataset.previewStatus = previewState?.status || "placeholder";
  if (previewState?.status === "ready" && previewState.previewUrl) {
    const image = makeElement("img", { className: "asset-preview-image" });
    image.src = previewState.previewUrl;
    image.alt = "";
    container.appendChild(image);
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
    return;
  }
  container.appendChild(
    createIcon(assetIconName(asset.asset_type), "asset-card-preview-icon"),
  );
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

function appendVariablePreviewField(container, label, value, variant = "") {
  const field = makeElement("div", {
    className: `variable-preview-field${variant ? ` ${variant}` : ""}`,
  });
  field.appendChild(makeElement("span", { text: label }));
  field.appendChild(makeElement("strong", { text: value }));
  container.appendChild(field);
}

function enqueueAssetPreview(asset, container = null) {
  if (asset.asset_type === "variable") {
    return;
  }
  if (!previewAvailableForAsset(asset)) {
    return;
  }
  const dimensions = container
    ? previewDimensionsForElement(container)
    : defaultAssetPreviewDimensions();
  const key = previewStateKey(asset, dimensions);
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
  state.previewQueue.push({ asset, dimensions, key });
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
    state.previewStates[key] = { status: "rendering" };
    refreshAssetPreviewDisplays(key);
    loadAssetPreview(asset, dimensions)
      .then((payload) => {
        if (generation !== state.previewGeneration) {
          return;
        }
        state.previewStates[key] =
          payload.status === "ready" && payload.preview_url
            ? { status: "ready", previewUrl: payload.preview_url }
            : { status: "error", message: payload.message || "Preview unavailable" };
      })
      .catch((error) => {
        if (generation !== state.previewGeneration) {
          return;
        }
        state.previewStates[key] = { status: "error", message: error.message };
      })
      .finally(() => {
        if (generation !== state.previewGeneration) {
          return;
        }
        state.previewActiveCount -= 1;
        refreshAssetPreviewDisplays(key);
        runPreviewQueue();
      });
  }
}

async function loadAssetPreview(asset, dimensions) {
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
  return loadJson(`/api/previews/asset?${params.toString()}`);
}

function previewDimensionsForElement(element) {
  const width = Math.round(element.clientWidth || elements.assetList.clientWidth || 360);
  const height = Math.round(
    element.clientHeight ||
      Number.parseInt(elements.assetPreviewHeight.value, 10) ||
      defaultAssetPreviewHeight,
  );
  return {
    width: Math.max(96, width),
    height: Math.max(minAssetPreviewHeight, height),
    scale: previewRenderScale(),
  };
}

function defaultAssetPreviewDimensions() {
  return {
    width: Math.max(96, Math.round(elements.assetList.clientWidth || 360)),
    height: Math.max(
      minAssetPreviewHeight,
      Math.round(
        Number.parseInt(elements.assetPreviewHeight.value, 10) ||
          defaultAssetPreviewHeight,
      ),
    ),
    scale: previewRenderScale(),
  };
}

function previewStateKey(asset, dimensions) {
  return `${assetKey(asset)}:${dimensions.width}x${dimensions.height}@${
    dimensions.scale
  }:${previewVariantForAsset(asset)}`;
}

function previewVariantForAsset(asset) {
  if (asset.asset_type === "brick-geometry") {
    return `color=${brickGeometryPreviewColor()}`;
  }
  return "default";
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
}

function refreshAllAssetPreviews() {
  for (const asset of state.assets) {
    document
      .querySelectorAll(`[data-preview-asset-key="${CSS.escape(assetKey(asset))}"]`)
      .forEach((element) => renderAssetPreview(asset, element));
  }
}

function enqueueVisibleAssetPreviews() {
  for (const asset of state.assets) {
    document
      .querySelectorAll(`[data-preview-asset-key="${CSS.escape(assetKey(asset))}"]`)
      .forEach((element) => enqueueAssetPreview(asset, element));
  }
}

function previewElementAsset(element) {
  const key = element.dataset.previewAssetKey;
  if (!key) {
    return null;
  }
  return (
    state.assets.find((asset) => assetKey(asset) === key) ||
    state.openTabs.find((tab) => tab.scope === "asset" && assetKey(tab.asset) === key)
      ?.asset ||
    null
  );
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
  const tabId = `${asset.library_id}:${asset.asset_type}:${asset.asset_id}`;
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
      primaryView: "source",
      dirty: false,
      sourceFile: null,
      sourceFilename: asset.source_filename,
    };
    state.openTabs.push(tab);
    state.activeTabId = tabId;
    renderEditor();
    const source = await loadAssetContent(asset);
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

function assetKey(asset) {
  return `${asset.library_id}:${asset.asset_type}:${asset.asset_id}`;
}

function projectFileKey(fileRef) {
  return `${fileRef.kind}:${fileRef.id}`;
}

function syncSelectionToActiveTab() {
  const tab = activeTab();
  if (!tab) {
    state.selectedAssetKey = null;
    state.selectedTreeNodeKey = null;
    return false;
  }
  if (tab.scope === "asset") {
    const key = assetKey(tab.asset);
    state.selectedAssetKey = key;
    state.selectedTreeNodeKey = state.assetTreeKeys[key] || null;
  } else {
    state.selectedAssetKey = null;
    state.selectedTreeNodeKey =
      state.projectFileTreeKeys[projectFileKey(tab.fileRef)] || null;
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

function syncAndRenderSelection() {
  const expansionChanged = syncSelectionToActiveTab();
  renderTree();
  if (expansionChanged) {
    syncSelectionToActiveTab();
    renderTree();
  }
  renderAssets();
}

async function restoreAssetTab(assetRef, primaryView = "source") {
  const asset =
    state.assets.find(
      (item) =>
        item.library_id === assetRef.library_id &&
        item.asset_type === assetRef.asset_type &&
        item.asset_id === assetRef.asset_id,
    ) ||
    {
      library_id: assetRef.library_id,
      asset_type: assetRef.asset_type,
      asset_id: assetRef.asset_id,
      source_filename: assetRef.source_filename,
      tags: assetRef.tags || [],
    };
  const tabId = `${asset.library_id}:${asset.asset_type}:${asset.asset_id}`;
  if (state.openTabs.some((candidate) => candidate.tabId === tabId)) {
    return;
  }
  const tab = makeSourceTab({
    tabId,
    scope: "asset",
    asset,
    sourceFilename: asset.source_filename,
    primaryView,
  });
  state.openTabs.push(tab);
  await reloadTabSource(tab);
}

async function openProjectFile(fileRef, title) {
  const tabId = `project-file:${fileRef.kind}:${fileRef.id}`;
  let tab = state.openTabs.find((candidate) => candidate.tabId === tabId);
  if (!tab) {
    tab = {
      tabId,
      scope: "project-file",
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

async function restoreProjectFileTab(fileRef, title, primaryView = "source") {
  const tabId = `project-file:${fileRef.kind}:${fileRef.id}`;
  if (state.openTabs.some((candidate) => candidate.tabId === tabId)) {
    return;
  }
  const tab = makeSourceTab({
    tabId,
    scope: "project-file",
    title,
    fileRef,
    sourceFilename: title,
    primaryView,
  });
  state.openTabs.push(tab);
  await reloadTabSource(tab);
}

function makeSourceTab(options) {
  return {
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
    primaryView: options.primaryView || "source",
    dirty: false,
    sourceFile: null,
    sourceFilename: options.sourceFilename,
  };
}

async function reloadTabSource(tab) {
  try {
    const source =
      tab.scope === "project-file"
        ? await loadProjectFileContent(tab.fileRef)
        : await loadAssetContent(tab.asset);
    tab.content = source.content;
    tab.originalContent = source.content;
    tab.sourceFile = source.source_file;
    tab.sourceFilename = source.source_filename;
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

async function loadAssetContent(asset) {
  const params = new URLSearchParams({
    library_id: asset.library_id,
    asset_type: asset.asset_type,
    asset_id: asset.asset_id,
  });
  return loadJson(`/api/assets/content?${params.toString()}`);
}

function tabRequestPayload(tab) {
  if (tab.scope === "project-file") {
    return {
      file_ref: tab.fileRef,
      updated_content: tab.content,
    };
  }
  return {
    asset_ref: {
      library_id: tab.asset.library_id,
      asset_type: tab.asset.asset_type,
      asset_id: tab.asset.asset_id,
    },
    updated_content: tab.content,
  };
}

async function loadProjectFileContent(fileRef) {
  const params = new URLSearchParams({
    kind: fileRef.kind,
    id: fileRef.id,
  });
  return loadJson(`/api/project-files/content?${params.toString()}`);
}

async function reloadActiveTab() {
  const tab = activeTab();
  if (!tab || tab.busy) {
    return;
  }
  if (tab.dirty && !window.confirm("Reload from disk and discard unsaved changes?")) {
    return;
  }
  tab.busy = true;
  tab.status = "Reloading...";
  renderEditor();
  try {
    await reloadTabSource(tab);
  } finally {
    tab.busy = false;
    tab.dirty = false;
    renderEditor();
  }
}

function revertActiveTab() {
  const tab = activeTab();
  if (!tab || tab.busy || !tab.dirty) {
    return;
  }
  if (!window.confirm("Revert unsaved changes?")) {
    return;
  }
  tab.content = tab.originalContent;
  tab.dirty = false;
  tab.status = "Reverted.";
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
  tab.busy = true;
  tab.status = "Checking...";
  renderEditor();
  try {
    const endpoint =
      tab.scope === "project-file"
        ? "/api/project-files/check-update"
        : "/api/assets/check-update";
    const result = await sendJson(endpoint, tabRequestPayload(tab));
    applyEditResult(tab, result, "Check complete.", "check");
    showDiagnosticsIfMeaningful(tab);
  } catch (error) {
    applyRequestError(tab, error, "Check failed.");
    tab.primaryView = "diagnostics";
  } finally {
    tab.busy = false;
    renderEditor();
  }
}

async function saveActiveTab() {
  const tab = activeTab();
  if (!tab || tab.busy) {
    return;
  }
  tab.busy = true;
  tab.status = "Saving...";
  renderEditor();
  try {
    const endpoint =
      tab.scope === "project-file"
        ? "/api/project-files/save-update"
        : "/api/assets/save-update";
    const result = await sendJson(endpoint, tabRequestPayload(tab));
    applyEditResult(tab, result, result.can_save ? "Saved." : "Save blocked.", "save");
    showDiagnosticsIfMeaningful(tab);
    if (result.can_save) {
      tab.content = result.updated_content;
      tab.originalContent = result.updated_content;
      tab.dirty = false;
      if (tab.scope === "project-file") {
        tab.originalContent = result.updated_content;
        tab.dirty = false;
      } else if (result.updated_asset) {
        tab.asset.tags = result.updated_asset.tags || [];
        tab.asset.source_filename = result.updated_asset.source_filename;
      }
      if (
        tab.scope === "asset" &&
        result.updated_id &&
        result.updated_id !== tab.asset.asset_id
      ) {
        tab.asset.asset_id = result.updated_id;
        tab.tabId = `${tab.asset.library_id}:${tab.asset.asset_type}:${tab.asset.asset_id}`;
        state.activeTabId = tab.tabId;
      }
      if (tab.scope === "asset") {
        state.selectedAssetKey = assetKey(tab.asset);
      }
      await reloadProjectData();
      syncAndRenderSelection();
      saveEditorWorkspace();
    }
  } catch (error) {
    applyRequestError(tab, error, "Save failed.");
    tab.primaryView = "diagnostics";
  } finally {
    tab.busy = false;
    renderEditor();
  }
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
    idChanged: Boolean(result.id_changed),
    updatedId: result.updated_id || null,
    sourceFilename: result.source_filename || null,
  };
  if (typeof result.updated_content === "string") {
    tab.content = result.updated_content;
    tab.dirty = tab.content !== tab.originalContent;
  }
  if (result.source_filename) {
    tab.sourceFilename = result.source_filename;
  }
}

function applyRequestError(tab, error, status) {
  tab.status = status;
  tab.lastResult = {
    operation: "request",
    canSave: false,
    idChanged: false,
    updatedId: null,
    sourceFilename: null,
  };
  tab.diagnostics = [
    {
      severity: "error",
      message: error.message,
    },
  ];
}

function tabTitle(tab) {
  if (tab.scope === "project-file") {
    return tab.sourceFilename || tab.title;
  }
  return tab.asset.asset_id;
}

function editorMode(tab) {
  if (tab.scope === "project-file") {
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

function editorModeForAsset(asset) {
  return editorModeRegistry[asset.asset_type] || "yaml";
}

function previewAvailableForAsset(asset) {
  return state.previewCapabilities[editorModeForAsset(asset)]?.preview_available === true;
}

function activeTab() {
  return state.openTabs.find((tab) => tab.tabId === state.activeTabId);
}

function renderEditor() {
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
    return;
  }

  const view = makeElement("div", {
    className: `asset-editor-view ${editorModeClass(active)}`,
  });
  const activeEditorMode = editorMode(active);
  const previewCapability = previewCapabilityForTab(active);
  view.dataset.editorMode = activeEditorMode;
  view.dataset.previewStatus =
    previewCapability?.status ||
    (state.previewCapabilitiesError ? "capability-error" : "unavailable");
  const header = makeElement("div", { className: "editor-header" });
  const title = makeElement("div");
  title.appendChild(makeElement("h2", { text: tabTitle(active) }));
  title.appendChild(
    makeElement("p", {
      text:
        active.scope === "project-file"
          ? `project / ${active.fileRef.kind}`
          : `${active.asset.library_id} / ${active.asset.asset_type}`,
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
  view.appendChild(renderPrimaryEditorTabs(active));
  if ((active.primaryView || "source") === "metadata") {
    view.appendChild(renderMetadataPanel(active));
  } else if ((active.primaryView || "source") === "diagnostics") {
    view.appendChild(renderDiagnostics(active));
  } else {
    view.appendChild(renderSourcePanel(active));
  }
  elements.editorContent.replaceChildren(view);
  initializeAssetPreviewsIn(view);
}

function initializeAssetPreviewsIn(root) {
  root.querySelectorAll("[data-preview-asset-key]").forEach((element) => {
    const asset = previewElementAsset(element);
    if (asset) {
      initializeAssetPreview(asset, element);
    }
  });
}

function renderPrimaryEditorTabs(tab) {
  const tabs = makeElement("div", { className: "primary-editor-tabs" });
  for (const [viewName, label] of [
    ["source", "Source"],
    ["metadata", "Metadata"],
    ["diagnostics", "Diagnostics"],
  ]) {
    const button = makeElement("button", {
      className: `primary-editor-tab${
        (tab.primaryView || "source") === viewName ? " active" : ""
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
  if (tab.scope === "project-file") {
    addDetail(details, "Scope", "Project file");
    addDetail(details, "Kind", tab.fileRef.kind);
    addDetail(details, "ID", tab.fileRef.id);
    addDetail(details, "Source file", tab.sourceFilename);
  } else {
    addDetail(details, "Library", tab.asset.library_id);
    addDetail(details, "Asset type", tab.asset.asset_type);
    addDetail(details, "Asset ID", tab.asset.asset_id);
    addDetail(details, "Source file", tab.sourceFilename);
    addDetail(details, "Tags", tab.asset.tags.join(", ") || "-");
  }
  card.appendChild(details);
  return card;
}

function renderSourcePanel(tab) {
  if (previewAvailableForTab(tab)) {
    const layout = makeElement("div", {
      className: `source-workspace source-workspace-mode-${editorMode(tab)}`,
    });
    layout.appendChild(renderSourceEditor(tab));
    layout.appendChild(renderPreviewCompanionPanel(tab));
    return layout;
  }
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
    tab.content = editor.value;
    tab.dirty = tab.content !== tab.originalContent;
    updateEditorPositionStatus(editor, editorStatus);
    renderEditorTabsOnly();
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

function renderPreviewCompanionPanel(tab) {
  const panel = makeElement("aside", {
    className: `preview-companion preview-companion-mode-${editorMode(tab)}`,
  });
  if (!previewAvailableForTab(tab) || tab.scope !== "asset") {
    panel.hidden = true;
    return panel;
  }
  const preview = makeElement("div", { className: "editor-preview" });
  preview.dataset.previewAssetKey = assetKey(tab.asset);
  panel.appendChild(preview);
  return panel;
}

function renderEditorTab(tab) {
  const tabButton = makeElement("button", {
    className: `editor-tab${tab.tabId === state.activeTabId ? " active" : ""}${
      tab.dirty ? " dirty" : ""
    }`,
  });
  tabButton.type = "button";
  tabButton.appendChild(
    makeElement("span", {
      className: "editor-tab-title",
      text: tabTitle(tab),
    }),
  );
  const closeButton = makeElement("span", {
    className: "editor-tab-close",
    text: "x",
  });
  closeButton.addEventListener("click", (event) => {
    event.stopPropagation();
    closeTab(tab.tabId);
  });
  tabButton.appendChild(closeButton);
  tabButton.addEventListener("click", () => {
    if (state.activeTabId !== tab.tabId && !canLeaveActiveTab()) {
      return;
    }
    state.activeTabId = tab.tabId;
    syncAndRenderSelection();
    renderEditor();
    saveEditorWorkspace();
  });
  return tabButton;
}

function canLeaveActiveTab() {
  const tab = activeTab();
  if (!tab || !tab.dirty) {
    return true;
  }
  return window.confirm("Discard unsaved changes in the current tab?");
}

function closeTab(tabId) {
  const tab = state.openTabs.find((candidate) => candidate.tabId === tabId);
  if (!tab) {
    return;
  }
  if (tab.dirty && !window.confirm("Close this tab and discard unsaved changes?")) {
    return;
  }
  const index = state.openTabs.indexOf(tab);
  state.openTabs.splice(index, 1);
  if (state.activeTabId === tabId) {
    const nextTab = state.openTabs[index] || state.openTabs[index - 1] || null;
    state.activeTabId = nextTab ? nextTab.tabId : null;
  }
  syncAndRenderSelection();
  renderEditor();
  saveEditorWorkspace();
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
  return summary;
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

function treeNodeIconName(node) {
  if (assetTypes.includes(node.kind)) {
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
  const [project, tree] = await Promise.all([
    loadJson("/api/project"),
    loadJson("/api/project/tree"),
  ]);
  state.project = project;
  state.tree = tree;
  renderOverview();
  renderTree();
  fillFilters();
  await loadAssets();
}

function bindEvents() {
  elements.overviewTab.addEventListener("click", () => setMainPanelMode("overview"));
  elements.structureTab.addEventListener("click", () => setMainPanelMode("structure"));
  elements.assetsTab.addEventListener("click", () => setMainPanelMode("assets"));
  elements.settingsTab.addEventListener("click", () => setMainPanelMode("settings"));
  elements.refreshAssets.addEventListener("click", () => loadAssets().catch(showError));
  elements.clearAssetFilters.addEventListener("click", clearAssetFilters);
  elements.libraryFilter.addEventListener("change", () => loadAssets().catch(showError));
  elements.assetTypeFilter.addEventListener("change", () =>
    loadAssets().catch(showError),
  );
  elements.tagFilter.addEventListener("change", () => loadAssets().catch(showError));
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
  elements.clearRenderCache.addEventListener("click", () =>
    clearRenderCache().catch(showError),
  );
  window.addEventListener("keydown", handleKeyboardShortcut);
  window.addEventListener("beforeunload", (event) => {
    if (!hasDirtyTabs()) {
      return;
    }
    event.preventDefault();
    event.returnValue = "";
  });
}

function handleKeyboardShortcut(event) {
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
  const selectedTheme = theme === "dark" ? "dark" : "light";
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
  restoreTreeExpansion();
  bindEvents();
  attachPanelScroller(
    "assets",
    elements.assetsPanel.querySelector(".main-section-content"),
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
  renderTree();
  fillFilters();
  restoreAssetFilters();
  restoreMainPanelMode();
  await loadAssets();
  await restoreEditorWorkspace();
}

start().catch(showError);
