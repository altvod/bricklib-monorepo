import { setupStashes, restoreStash } from "./stashes.js";
import * as editorActions from "./editor.js";
import { setupModels, restoreGeometryDraft } from "./model-browser.js";
import { loadJson, sendJson } from "./api.ts";
import { newImageUrlSeed, restoreImageUrlSeed, restoreTreeExpansion, saveEditorWorkspace } from "./browser.js";
import { closeAssetReferencePickers } from "./controls.js";
import { loadOperations } from "./drafts.js";
import { checkActiveTab, closeTab, enqueueAssetPreview, loadBrowserItems, queueBamsStepPreviews, renderActiveModal, renderAssetPreview, renderBamsStepPreviewElement, renderCompanionReferenceButton, renderEditor, renderOverview, renderTree, saveActiveTab, syncAndRenderSelection } from "./editor.js";
import { activeTab, assetDetailData, assetKey, closeStructureContextMenu, editorMode, isBrowserAsset, makeElement, normalizeHexColor, resetBamsStepPreviewQueue, restoreMainPanelMode, setMainPanelMode } from "./foundation.js";
import { restoreAssetTab } from "./models.js";
import { attachPanelScroller, clearCompletedOperations, hydrateOperationRegistry, loadPreviewCapabilities, renderOperationsPanel, subscribeOperations } from "./operations.js";
import { resetAllPreviewStates, resetPreviewQueue, restoreProjectFileTab, restoreTagCloudTab } from "./preview.js";
import { bamsStepForPreviewElement, closeEditorTabContextMenu, flattenDetailFields, hasDirtyTabs, makeCompanionSection, renderCompanionFields } from "./preview-controls.js";
import { applyTheme, restoreTheme, showError } from "./shell.js";
import { configFileTypes, assetFiltersStorageKey, assetPreviewHeightStorageKey, brickGeometryPreviewColorStorageKey, defaultAssetPreviewHeight, defaultBrickGeometryPreviewColor, defaultGeneratedObjectSize, editorWorkspaceStorageKey, elements, generatedObjectSizeStorageKey, imageUrlSeedStorageKey, maxAssetPreviewHeight, maxGeneratedObjectSize, minAssetPreviewHeight, minGeneratedObjectSize, previewRenderScaleStorageKey, previewViewControlsStorageKey, state } from "./state.js";
import { fillFilters, saveAssetFilters, normalizeOwnerFilterValue } from "./structure.js";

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
    elements.assetFilterSection.open = filters.expanded === true;
    state.refinements = { ...filters.refinements };
  } catch (_error) {
    localStorage.removeItem(assetFiltersStorageKey);
  }
}

function clearAssetFilters() {
  elements.libraryFilter.value = "";
  state.refinements = {};
  elements.tagFilter.value = "";
  loadBrowserItems().catch(showError);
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

function refreshPreviewCacheVariant() {
  elements.previewCacheWarning.hidden = false;
  resetPreviewQueue();
  resetBamsStepPreviewQueue();
  renderEditor();
  refreshAllAssetPreviews();
  enqueueVisibleAssetPreviews();
  refreshAllBamsStepPreviews();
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
      if (tab.creation) {
        restoreGeometryDraft(tab);
      } else if (tab.scope === "asset" && tab.asset_ref) {
        await restoreAssetTab(
          tab.asset_ref,
          tab.primary_view,
          {
            preview_mode: tab.preview_mode,
            preview_view: tab.preview_view,
            generated_object_shape: tab.generated_object_shape,
            renderer_brick: tab.renderer_brick,
            renderer_scene: tab.renderer_scene,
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
        const fileRef = tab.config_ref || tab.file_ref;
        if (!configFileTypes.includes(fileRef.kind)) continue;
        await restoreProjectFileTab(
          fileRef,
          tab.title,
          tab.primary_view,
          { content: tab.content },
        );
      } else if (tab.scope === "stash") {
        restoreStash(tab.id, tab.preview_mode);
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

function renderCompanionReferenceRow(label, reference, fallbackType) {
  const row = makeElement("div", { className: "companion-row" });
  row.appendChild(makeElement("span", { className: "companion-row-title", text: label }));
  row.appendChild(renderCompanionReferenceButton(reference, fallbackType));
  return row;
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
  elements.assetFilterSection.addEventListener("toggle", saveAssetFilters);
  elements.refreshAssets.addEventListener("click", () =>
    loadBrowserItems({ refresh: true }).catch(showError),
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
  if (activeTab()?.scope === "stash" && ["s", "enter"].includes(key)) return event.preventDefault();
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

async function start() {
  restoreTheme();
  restoreAssetPreviewHeight();
  restorePreviewRenderScale();
  restoreBrickGeometryPreviewColor();
  restoreGeneratedObjectSize();
  restorePreviewViewControlsEnabled();
  restoreImageUrlSeed();
  restoreTreeExpansion();
  setupModels(editorActions);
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
  setupStashes(editorActions);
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
  await Promise.all([editorActions.loadModels(), loadBrowserItems({ refresh: true })]);
  await restoreEditorWorkspace();
}

export { start };
