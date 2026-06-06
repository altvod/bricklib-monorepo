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

const state = {
  project: null,
  tree: null,
  assets: [],
  openTabs: [],
  activeTabId: null,
};

const themeStorageKey = "bricklib-theme";
const mainPanelModeStorageKey = "bricklib-main-panel-mode";
const assetFiltersStorageKey = "bricklib-asset-filters";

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
  libraryFilter: document.querySelector("#library-filter"),
  assetTypeFilter: document.querySelector("#asset-type-filter"),
  tagFilter: document.querySelector("#tag-filter"),
  refreshAssets: document.querySelector("#refresh-assets"),
  themeSelect: document.querySelector("#theme-select"),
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
}

function renderTree() {
  elements.structurePanel.replaceChildren();
  elements.structurePanel.appendChild(makeMainSectionHeading("Structure"));
  const content = makeElement("div", { className: "main-section-content" });
  const tree = makeElement("ul", { className: "tree-list" });
  tree.appendChild(renderTreeNode(state.tree));
  content.appendChild(tree);
  elements.structurePanel.appendChild(content);
}

function makeMainSectionHeading(title) {
  const heading = makeElement("header", { className: "main-section-heading" });
  heading.appendChild(
    makeElement("h2", {
      className: "main-section-title",
      text: title,
    }),
  );
  return heading;
}

function renderTreeNode(node) {
  const item = makeElement("li", { className: "tree-node" });
  const button = makeElement("button", { className: "tree-button" });
  button.type = "button";

  const marker = makeElement("span", {
    className: "tree-marker",
    text: node.children && node.children.length > 0 ? "-" : "",
  });
  button.appendChild(marker);
  button.appendChild(createTreeIcon(node));
  button.appendChild(makeElement("span", { text: node.title || node.id }));
  item.appendChild(button);

  if (node.children && node.children.length > 0) {
    const children = makeElement("ul");
    for (const child of node.children) {
      children.appendChild(renderTreeNode(child));
    }
    const collapsed = isInitiallyCollapsedTreeNode(node);
    children.hidden = collapsed;
    marker.textContent = collapsed ? "+" : "-";
    item.appendChild(children);
    button.addEventListener("click", () => {
      const hidden = children.hidden;
      children.hidden = !hidden;
      marker.textContent = hidden ? "-" : "+";
    });
  } else {
    button.addEventListener("click", () => openTreeNode(node));
  }

  return item;
}

function isInitiallyCollapsedTreeNode(node) {
  return node.kind === "asset-type" || node.kind === "project-definition-type";
}

function openTreeNode(node) {
  if (!assetTypes.includes(node.kind)) {
    if (node.editor_ref && node.editor_ref.scope === "project-file") {
      openProjectFile(node.editor_ref, node.title || node.id).catch(showError);
    }
    return;
  }

  const asset = state.assets.find(
    (item) => item.asset_type === node.kind && item.asset_id === node.id,
  );
  if (asset) {
    openAsset(asset).catch(showError);
  }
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
  const payload = await loadJson(`/api/libraries/assets${suffix}`);
  state.assets = payload.items;
  renderAssets();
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
  } catch (_error) {
    localStorage.removeItem(assetFiltersStorageKey);
  }
}

function renderAssets() {
  elements.assetList.replaceChildren();
  if (state.assets.length === 0) {
    elements.assetList.appendChild(
      makeElement("p", { className: "status-line", text: "No matching assets." }),
    );
    return;
  }

  for (const asset of state.assets) {
    const card = makeElement("button", { className: "asset-card" });
    card.type = "button";
    const title = makeElement("strong", { className: "asset-card-title" });
    title.appendChild(createIcon(assetIconName(asset.asset_type), "asset-card-icon"));
    title.appendChild(makeElement("span", { text: asset.asset_id }));
    card.appendChild(title);
    card.appendChild(
      makeElement("small", {
        text: `${asset.library_id} / ${asset.asset_type}`,
      }),
    );
    card.appendChild(makeElement("small", { text: asset.source_filename || "-" }));

    const tags = makeElement("div", { className: "tag-list" });
    for (const tag of asset.tags) {
      tags.appendChild(makeElement("span", { className: "tag", text: tag }));
    }
    card.appendChild(tags);
    card.addEventListener("click", () => openAsset(asset).catch(showError));
    elements.assetList.appendChild(card);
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
  renderEditor();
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
  renderEditor();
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

async function checkActiveTab() {
  const tab = activeTab();
  if (!tab) {
    return;
  }
  tab.status = "Checking...";
  renderEditor();
  const endpoint =
    tab.scope === "project-file"
      ? "/api/project-files/check-update"
      : "/api/assets/check-update";
  const result = await sendJson(endpoint, tabRequestPayload(tab));
  applyEditResult(tab, result, "Check complete.");
  renderEditor();
}

async function saveActiveTab() {
  const tab = activeTab();
  if (!tab) {
    return;
  }
  tab.status = "Saving...";
  renderEditor();
  const endpoint =
    tab.scope === "project-file"
      ? "/api/project-files/save-update"
      : "/api/assets/save-update";
  const result = await sendJson(endpoint, tabRequestPayload(tab));
  applyEditResult(tab, result, result.can_save ? "Saved." : "Save blocked.");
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
    await reloadProjectData();
  }
  renderEditor();
}

function applyEditResult(tab, result, status) {
  tab.diagnostics = result.diagnostics || [];
  tab.status = status;
  if (typeof result.updated_content === "string") {
    tab.content = result.updated_content;
  }
  if (result.source_filename) {
    tab.sourceFilename = result.source_filename;
  }
}

function tabTitle(tab) {
  if (tab.scope === "project-file") {
    return tab.sourceFilename || tab.title;
  }
  return tab.asset.asset_id;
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

  const view = makeElement("div", { className: "asset-editor-view" });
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
  const checkButton = makeActionButton("check", "Check", "check");
  checkButton.type = "button";
  checkButton.addEventListener("click", () => checkActiveTab().catch(showError));
  const saveButton = makeActionButton("save", "Save", "save");
  saveButton.type = "button";
  saveButton.addEventListener("click", () => saveActiveTab().catch(showError));
  actions.appendChild(checkButton);
  actions.appendChild(saveButton);
  header.appendChild(title);
  header.appendChild(actions);
  view.appendChild(header);

  const card = makeElement("section", { className: "asset-editor-card" });
  const details = makeElement("dl", { className: "info-table" });
  if (active.scope === "project-file") {
    addDetail(details, "Scope", "Project file");
    addDetail(details, "Kind", active.fileRef.kind);
    addDetail(details, "ID", active.fileRef.id);
    addDetail(details, "Source file", active.sourceFilename);
  } else {
    addDetail(details, "Library", active.asset.library_id);
    addDetail(details, "Asset type", active.asset.asset_type);
    addDetail(details, "Asset ID", active.asset.asset_id);
    addDetail(details, "Source file", active.sourceFilename);
    addDetail(details, "Tags", active.asset.tags.join(", ") || "-");
  }
  card.appendChild(details);
  view.appendChild(card);

  const editor = makeElement("textarea", { className: "source-editor" });
  editor.value = active.content;
  editor.spellcheck = false;
  editor.addEventListener("input", () => {
    active.content = editor.value;
    active.dirty = active.content !== active.originalContent;
    renderEditorTabsOnly();
  });
  view.appendChild(editor);

  view.appendChild(renderDiagnostics(active));
  elements.editorContent.replaceChildren(view);
}

function renderEditorTab(tab) {
  const tabButton = makeElement("button", {
    className: `editor-tab${tab.tabId === state.activeTabId ? " active" : ""}`,
  });
  tabButton.type = "button";
  tabButton.appendChild(
    makeElement("span", {
      className: "editor-tab-title",
      text: `${tab.dirty ? "*" : ""}${tabTitle(tab)}`,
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
    renderEditor();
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
  renderEditor();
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
  if (!tab.diagnostics || tab.diagnostics.length === 0) {
    panel.appendChild(makeElement("p", { className: "status-line", text: "No diagnostics." }));
    return panel;
  }
  const list = makeElement("ul");
  for (const diagnostic of tab.diagnostics) {
    const item = makeElement("li", {
      className: `diagnostic ${diagnostic.severity}`,
      text: `${diagnostic.severity}: ${diagnostic.message}`,
    });
    if (diagnostic.field_path) {
      item.appendChild(makeElement("small", { text: ` (${diagnostic.field_path})` }));
    }
    list.appendChild(item);
  }
  panel.appendChild(list);
  return panel;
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
    return "linked-libraries";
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
      node.kind === "asset-type"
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
  elements.libraryFilter.addEventListener("change", () => loadAssets().catch(showError));
  elements.assetTypeFilter.addEventListener("change", () =>
    loadAssets().catch(showError),
  );
  elements.tagFilter.addEventListener("change", () => loadAssets().catch(showError));
  elements.themeSelect.addEventListener("change", () => {
    applyTheme(elements.themeSelect.value);
  });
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
  bindEvents();
  const [project, tree] = await Promise.all([
    loadJson("/api/project"),
    loadJson("/api/project/tree"),
  ]);
  state.project = project;
  state.tree = tree;
  renderOverview();
  renderTree();
  fillFilters();
  restoreAssetFilters();
  restoreMainPanelMode();
  await loadAssets();
}

start().catch(showError);
