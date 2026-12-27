import { loadJson } from "./api.ts";
import { assetIdDraft, assetKey, assetRefKey, assetRefQuery, editorMode, isAssetIdDirty, isSourceDirty, isSourcePathDirty, isTagCloudTab, previewModesForTab, resetMetadataDrafts, sourcePathDraftName, structuredEditorAvailableForAsset } from "./foundation.js";
import { reloadTabSource } from "./models.js";
import { hasResultDetails } from "./preview-controls.js";
import { editorModeRegistry, genericPreviewAssetTypes, state } from "./state.js";
import { defaultPrimaryViewForTab, resetBamsStepInspection, syncTabDirty } from "./values.js";

async function loadAssetModelParts(assetRef) {
  const params = new URLSearchParams(assetRefQuery(assetRef));
  return loadJson(`/api/assets/model-parts?${params.toString()}`);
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

async function refreshAffectedOpenTabs(result, savedTab) {
  const affectedKeys = new Set(
    (result.affected_assets || [])
      .map((item) => item.asset_ref || item)
      .map((ref) => assetRefKey(ref)),
  );
  affectedKeys.delete(assetKey(savedTab.asset));
  for (const tab of state.openTabs) {
    if (["studio-config", "cli-config"].includes(tab.fileRef?.kind) && !tab.dirty &&
        result.updated_references?.some(ref => ref.kind === tab.fileRef.kind)) {
      await reloadTabSource(tab);
      continue;
    }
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

function updateEditorPositionStatus(editor, statusElement) {
  const textBeforeCursor = editor.value.slice(0, editor.selectionStart);
  const lines = textBeforeCursor.split("\n");
  const line = lines.length;
  const column = lines[lines.length - 1].length + 1;
  statusElement.textContent = `Line ${line}, column ${column}`;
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
  if (tab.scope === "stash") return tab.stash.name;
  if (isTagCloudTab(tab)) {
    return "Tag cloud";
  }
  if (tab.scope === "config-file") {
    return tab.sourceFilename || tab.title;
  }
  return tab.asset.asset_id;
}

function editorModeClass(tab) {
  return `editor-mode-${editorMode(tab)}`;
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
  return ["studio-config", "cli-config"].includes(tab.fileRef?.kind) || (tab.scope === "asset" && structuredEditorAvailableForAsset(tab.asset));
}

function primaryEditorViewsForTab(tab) {
  if (tab.scope === "stash") return [["editor", "Editor"]];
  if (isTagCloudTab(tab)) {
    return [["cloud", "Cloud"]];
  }
  const views = [];
  if (structuredEditorAvailableForTab(tab) || tab.asset?.asset_type === "manual") {
    views.push(["editor", "Editor"]);
  }
  if (tab.asset?.asset_type === "set") views.push(["calculator", "Calculator"]);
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
  if (tab.primaryView === "calculator") return false;
  if (editorMode(tab) === "bams-script") {
    return true;
  }
  if (tab.scope !== "asset") {
    return false;
  }
  return previewModesForTab(tab).length > 0;
}

export { applyEditResult, applyRequestError, editorModeClass, genericPreviewAvailableForAsset, hasMeaningfulDiagnostics, loadAssetModelParts, normalizedPrimaryView, previewAvailableForAsset, previewPaneAvailableForTab, primaryEditorViewsForTab, refreshAffectedOpenTabs, showDiagnosticsIfMeaningful, stagedUpdatePayload, structuredEditorAvailableForTab, tabRequestPayload, tabSourceReady, tabTitle, updateEditorPositionStatus };
