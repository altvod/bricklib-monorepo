import { loadJson } from "./api.ts";
import { assetFromRef, assetRefKey, projectFileKey, titleCase } from "./foundation.js";
import { assetDragMimeType, assetFiltersStorageKey, bamsAutoRefreshStorageKey, browserItemTypes, defaultGeneratedObjectSize, elements, state } from "./state.js";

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

function collectExpandableTreeNodes(node, parentKey, expansion, expanded) {
  const nodeKey = treeNodeKey(node, parentKey);
  if (node.children && node.children.length > 0) {
    expansion[nodeKey] = expanded;
    for (const child of node.children) {
      collectExpandableTreeNodes(child, nodeKey, expansion, expanded);
    }
  }
}

function fillFilters() {
  const previousOwner = elements.libraryFilter.value;
  const previousType = elements.assetTypeFilter.value;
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
  if ([...elements.libraryFilter.options].some(option => option.value === previousOwner)) {
    elements.libraryFilter.value = previousOwner;
  }
  elements.assetTypeFilter.value = previousType;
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

function normalizeOwnerFilterValue(value) {
  if (!value) {
    return "";
  }
  if (value.includes(":")) {
    return value;
  }
  return `library:${value}`;
}

function generatedObjectSize() {
  const parsed = Number.parseFloat(elements.generatedObjectSize.value);
  return Number.isFinite(parsed) ? parsed : defaultGeneratedObjectSize;
}

function bamsAutoRefreshEnabled() {
  return localStorage.getItem(bamsAutoRefreshStorageKey) === "true";
}

function setBamsAutoRefreshEnabled(enabled) {
  localStorage.setItem(bamsAutoRefreshStorageKey, enabled ? "true" : "false");
}

export { activeAssetFilters, assetDropAccepted, assetDropPayload, bamsAutoRefreshEnabled, browserItemFromResponse, collectExpandableTreeNodes, copyAssetAction, eventHasAssetDrag, fillFilters, generatedObjectSize, isCollapsedTreeNode, loadAllBrowserItems, newAssetActionFromAsset, newAssetActionFromCategory, normalizeOwnerFilterValue, ownerEntityRef, ownerFilterValueForAsset, ownerFilterValueForConfigFile, parseOwnerFilterValue, registerTreeNode, saveAssetFilters, setBamsAutoRefreshEnabled, setContainedAssetAction, setupAssetDragSource, setupAssetDropTarget, treeNodeKey, updateStructureTreeSelection };
