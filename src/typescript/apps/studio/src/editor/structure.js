import { loadJson } from "../api.ts";
import { assetFromRef, assetFromTreeNode, closeStructureContextMenu, makeElement, saveTreeExpansion } from "../foundation.js";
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

  return { collapseAllTreeNodes, expandAllTreeNodes, loadBrowserItems, openStructureContextMenu, openTreeNode, renderAssetFilterChips };
}
