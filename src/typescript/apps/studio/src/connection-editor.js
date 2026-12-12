import { cloneSetDraft, setBrickAliasBase, setBrickAliases, uniqueSetBrickAlias, uniqueSetBrickCopyAlias } from "./assets.js";
import { cloneConnectionPortDraft, connectionPortListProperty, defaultConnectionPortPlacement, normalizeConnectionPortPlacement } from "./geometry.js";
import { connectionPortPlacementDragMimeType, setBrickDragMimeType, state } from "./state.js";
import { assetDropAccepted, eventHasAssetDrag } from "./structure.js";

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

function setConnectionPortPlacementValue(placement, path, value) {
  let target = placement;
  for (const segment of path.slice(0, -1)) {
    target = target?.[segment];
  }
  if (target) {
    target[path.at(-1)] = value;
  }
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

export { brickGeometryConnectionExpanded, connectionPortPlacementDropMode, connectionPortPlacementDropPayload, copyConnectionPortPlacement, copySetBrick, insertConnectionPortPrimitivePlacement, insertSetBrick, moveConnectionPortPlacement, moveSetBrick, setBrickDropMode, setBrickDropPayload, setBrickGeometryConnectionExpanded, setConnectionPortPlacementValue, setupConnectionPortPlacementDragSource };
