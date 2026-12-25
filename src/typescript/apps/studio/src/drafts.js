import { loadJson, sendJson } from "./api.ts";
import { cloneStructuredDraft } from "./foundation.js";
import { assetMetadataCapabilities } from "./tags.js";

function sourceDraftSequence(tab) {
  return tab.sourceDraftSequence || 0;
}

async function waitForPendingStructuredSource(tab) {
  while (tab.pendingStructuredSourcePromise) {
    const pending = tab.pendingStructuredSourcePromise;
    try {
      await pending;
    } catch (error) {
      // A newer edit supersedes any failure from the previous request.
      if (!tab.pendingStructuredSourcePromise || tab.pendingStructuredSourcePromise === pending) {
        throw error;
      }
    }
  }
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

function setPendingStructuredDraft(tab, key, draft) {
  if (!key) {
    return;
  }
  tab.companionState = tab.companionState || {};
  tab.companionState.structuredDrafts = tab.companionState.structuredDrafts || {};
  tab.companionState.structuredDrafts[key] = cloneStructuredDraft(draft);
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

export { loadOperation, loadOperations, loadOperationsStatus, requestOperationCancel, setPendingStructuredDraft, sourceDataWithEffectiveTags, sourceDraftSequence, startOperation, waitForPendingStructuredSource };
