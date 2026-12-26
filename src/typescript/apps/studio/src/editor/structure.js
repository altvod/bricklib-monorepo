import { buildAssetFilters, renderSpecificFilters } from "../asset-filters.js";
import { loadJson } from "../api.ts";
import { assetFromRef, assetFromTreeNode, closeStructureContextMenu, makeElement, renderMaterialSwatch, saveTreeExpansion } from "../foundation.js";
import { captureMainPanelScroll, rememberMainPanelScroll, restoreMainPanelScroll } from "../operations.js";
import { showError } from "../shell.js";
import { allAssetTypes, elements, state } from "../state.js";
import { activeAssetFilters, browserItemFromResponse, collectExpandableTreeNodes, copyAssetAction, newAssetActionFromAsset, newAssetActionFromCategory, parseOwnerFilterValue, saveAssetFilters, setContainedAssetAction, updateStructureTreeSelection } from "../structure.js";
import { findKnownAsset, renderStructureContextMenu } from "../values.js";

export function createStructure({openAsset, openAssetCreateCopyModal, openProjectFile, renderAssets, renderTree}) {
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
          label: "Add composition",
          run: () => openAssetCreateCopyModal(setContainedAssetAction(asset, "composition")),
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

  let catalogFilters = buildAssetFilters([]);
  let request = 0;

  async function loadBrowserItems(options = {}) {
    const scrollSnapshot = options.preserveScroll === false ? null : captureMainPanelScroll();
    if (options.refresh) {
      const current = ++request;
      state.assetsLoading = true;
      renderAssets();
      try {
        const payload = await loadJson("/api/browser/items");
        if (current !== request) return;
        const items = payload.items.map(browserItemFromResponse);
        catalogFilters = buildAssetFilters(items);
        state.allBrowserItems = items;
        state.assetsError = null;
        for (const [key, value] of Object.entries(state.refinements)) {
          if (!catalogFilters[key]?.options.some(option => option.value === value)) {
            delete state.refinements[key];
          }
        }
      } catch (error) {
        if (current !== request) return;
        state.assetsError = error.message;
      } finally {
        if (current === request) state.assetsLoading = false;
      }
    }
    const filters = activeAssetFilters();
    const apply = () => loadBrowserItems().catch(showError);
    const tests = renderSpecificFilters(catalogFilters, filters, apply, options.locate);
    saveAssetFilters();
    renderAssetFilterChips(filters);
    const owner = parseOwnerFilterValue(elements.libraryFilter.value);
    const type = elements.assetTypeFilter.value;
    const tags = elements.tagFilter.value.split(/[,\s]+/).filter(Boolean);
    state.assets = state.allBrowserItems.filter(item =>
      (!owner || (item.owner_type === owner.ownerType && item.owner_id === owner.ownerId)) &&
      (!type || (item.asset_type || item.kind) === type) &&
      tags.every(tag => item.tags.includes(tag)) &&
      tests.every(test => test(item))
    );
    renderAssets();
    if (scrollSnapshot) {
      rememberMainPanelScroll(scrollSnapshot);
      restoreMainPanelScroll(scrollSnapshot);
    }
  }

  function renderAssetFilterChips(filters) {
    elements.activeAssetFilters.replaceChildren();
    elements.assetFilterSummary.hidden = filters.length === 0;
    elements.assetFilterCount.textContent = filters.length ? " (" + filters.length + ")" : "";
    for (const filter of filters) {
      const chip = makeElement("button", { className: "filter-chip" });
      chip.type = "button";
      chip.setAttribute("aria-label", "Remove " + filter.label + " " + filter.value);
      if (filter.swatch) {
        chip.append(renderMaterialSwatch(filter.swatch.color, filter.swatch.opacity));
      }
      const prefix = filter.label === "Tag" ? "#" : filter.swatch ? "" : filter.label + ": ";
      chip.append(makeElement("span", { text: prefix + filter.value }));
      chip.addEventListener("click", () => {
        filter.remove();
        loadBrowserItems().catch(showError);
        (elements.activeAssetFilters.firstElementChild ||
          elements.assetFilterSection.querySelector("summary")).focus({ preventScroll: true });
      });
      elements.activeAssetFilters.append(chip);
    }
  }

  return { collapseAllTreeNodes, expandAllTreeNodes, loadBrowserItems, openStructureContextMenu, openTreeNode };
}
