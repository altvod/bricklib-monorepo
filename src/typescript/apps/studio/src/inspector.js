import { sendJson } from "./api.ts";
import { renderVariablePreview } from "./browser.js";
import { assetDetailData, assetKey, makeElement, titleCase } from "./foundation.js";
import { elements, state } from "./state.js";
import { renderMaterialPreviewSummary } from "./values.js";

function assetSettingsCopyCandidate(tab, asset) {
  if (!tab?.asset || !asset?.asset_ref) {
    return false;
  }
  return (
    asset.asset_type === tab.asset.asset_type &&
    assetKey(asset) !== assetKey(tab.asset)
  );
}

async function loadCopySettingsPlan(targetTab, sourceAsset) {
  return sendJson("/api/assets/copy-settings-plan", {
    target_asset_ref: targetTab.asset.asset_ref,
    source_asset_ref: sourceAsset.asset_ref,
  });
}

function copySettingsModalStillActive(targetTab, sourceAsset) {
  return (
    state.activeModal?.type === "copy-settings" &&
    state.activeModal.targetTabId === targetTab.tabId &&
    assetKey(state.activeModal.sourceAsset) === assetKey(sourceAsset)
  );
}

function defaultAssetOperationId(action) {
  if (action.mode === "copy" && action.sourceAsset) {
    return nextAvailableAssetId(
      action.assetType,
      action.owner,
      `${action.sourceAsset.asset_id}-copy`,
    );
  }
  return nextAvailableAssetId(
    action.assetType,
    action.owner,
    `new-${action.assetType}`,
  );
}

function nextAvailableAssetId(assetType, owner, baseId) {
  const existing = new Set(
    (state.allBrowserItems || [])
      .filter(
        (item) =>
          item.item_type !== "config-file" &&
          item.asset_type === assetType &&
          item.owner_type === owner?.type &&
          item.owner_id === owner?.id,
      )
      .map((item) => item.asset_id),
  );
  if (!existing.has(baseId)) {
    return baseId;
  }
  for (let index = 2; index < 1000; index += 1) {
    const candidate = `${baseId}-${index}`;
    if (!existing.has(candidate)) {
      return candidate;
    }
  }
  return `${baseId}-${Date.now()}`;
}

function derivedAssetSourcePathName(assetType, assetId) {
  if (assetType === "manual") {
    return `${assetId}.bams`;
  }
  if (assetType === "set") {
    return assetId;
  }
  return `${assetId}.yaml`;
}

function assetCreateCopyPayload(modalState) {
  const id = modalState.id.trim();
  const pathName = modalState.derivePath
    ? derivedAssetSourcePathName(modalState.assetType, id)
    : modalState.pathName.trim();
  const targetRef = {
    owner: modalState.owner,
    kind: modalState.assetType,
    id,
  };
  const payload = {
    source_path_name: pathName,
    structural_parent: modalState.structuralParent,
  };
  if (modalState.mode === "copy") {
    payload.source_asset_ref = modalState.sourceAsset.asset_ref;
    payload.target_asset_ref = targetRef;
    payload.copy_contents = Boolean(modalState.copyContents);
  } else {
    payload.asset_ref = targetRef;
  }
  return payload;
}

function assetCreateCopySubtitle(modalState) {
  if (modalState.mode === "copy" && modalState.sourceAsset) {
    return `${modalState.sourceAsset.asset_id} -> ${modalState.id || ""}`;
  }
  return assetOwnerText(modalState.owner);
}

function assetOwnerText(owner) {
  if (!owner) {
    return "";
  }
  return `${titleCase(owner.type)}: ${owner.id}`;
}

function renderAssetCreateCopyValidation(modalState) {
  const container = makeElement("div", { className: "asset-operation-validation" });
  if (modalState.validationStatus === "checking") {
    container.appendChild(makeElement("p", { className: "status-line", text: "Checking..." }));
    return container;
  }
  if (modalState.validationError) {
    container.appendChild(
      makeElement("p", { className: "error-line", text: modalState.validationError }),
    );
    return container;
  }
  const diagnostics = modalState.validationResult?.diagnostics || [];
  if (diagnostics.length === 0 && modalState.validationStatus === "ready") {
    container.appendChild(makeElement("p", { className: "status-line", text: "Ready." }));
    return container;
  }
  for (const diagnostic of diagnostics) {
    container.appendChild(
      makeElement("p", {
        className:
          diagnostic.severity === "error" ? "error-line" : "status-line",
        text: diagnostic.message || "Diagnostic",
      }),
    );
  }
  return container;
}

function copySettingsSelectedKeys(modalState) {
  return Array.isArray(modalState.selectedSectionKeys)
    ? modalState.selectedSectionKeys
    : [];
}

function clearStructuredDraftCaches(tab) {
  if (!tab.companionState) {
    return;
  }
  delete tab.companionState.documentDraft;
  delete tab.companionState.brickGeometryDraft;
  delete tab.companionState.videoExportProfileDraft;
  delete tab.companionState.manualAnimationStyleDraft;
  delete tab.companionState.videoDraft;
}

function documentPreviewModalPageIndex(modalState, pages) {
  if (pages.length === 0) {
    return -1;
  }
  if (
    Number.isInteger(modalState.pageIndex) &&
    modalState.pageIndex >= 0 &&
    modalState.pageIndex < pages.length
  ) {
    return modalState.pageIndex;
  }
  const index = pages.findIndex(
    (page) =>
      page.preview_url === modalState.previewUrl ||
      page.page_number === modalState.pageNumber,
  );
  return index >= 0 ? index : 0;
}

function makeDocumentPreviewPageButton(text, label) {
  const button = makeElement("button", {
    className: "document-preview-page-nav-button",
    text,
    title: label,
  });
  button.type = "button";
  button.setAttribute("aria-label", label);
  return button;
}

function groupReferenceItemsByType(items) {
  const groups = new Map();
  for (const item of items) {
    const label = item.asset_type || item.kind || item.scope || "reference";
    if (!groups.has(label)) {
      groups.set(label, []);
    }
    groups.get(label).push(item);
  }
  return [...groups.entries()].sort(([left], [right]) => left.localeCompare(right));
}

function scrollSelectedTreeNodeIntoView() {
  if (!state.selectedTreeNodeKey) {
    return;
  }
  const row = elements.structurePanel.querySelector(
    `[data-tree-node-key="${CSS.escape(state.selectedTreeNodeKey)}"]`,
  );
  row?.scrollIntoView({ block: "center", inline: "nearest" });
}

function scrollSelectedBrowserItemIntoView() {
  if (!state.selectedBrowserItemKey) {
    return;
  }
  const card = elements.assetList.querySelector(
    `[data-browser-item-key="${CSS.escape(state.selectedBrowserItemKey)}"]`,
  );
  card?.scrollIntoView({ block: "center", inline: "nearest" });
}

function renderEditorPreview(tab) {
  const preview = makeElement("div", { className: "editor-preview" });
  preview.dataset.previewAssetKey = assetKey(tab.asset);
  preview.dataset.previewTabId = tab.tabId;
  return preview;
}

function renderMaterialEditorPreview(tab) {
  const preview = makeElement("div", { className: "material-editor-preview-pane" });
  preview.appendChild(renderEditorPreview(tab));
  preview.appendChild(renderMaterialPreviewSummary(tab));
  return preview;
}

function renderVariablePreviewPane(tab) {
  const preview = makeElement("div", {
    className: "editor-preview variable-editor-preview",
  });
  const data = assetDetailData(tab);
  if (!data?.preview) {
    preview.appendChild(
      makeElement("p", {
        className: "status-line",
        text: tab.detailsStatus || "Loading variable preview...",
      }),
    );
    return preview;
  }
  renderVariablePreview({ preview: data.preview }, preview);
  return preview;
}

export { assetCreateCopyPayload, assetCreateCopySubtitle, assetSettingsCopyCandidate, clearStructuredDraftCaches, copySettingsModalStillActive, copySettingsSelectedKeys, defaultAssetOperationId, derivedAssetSourcePathName, documentPreviewModalPageIndex, groupReferenceItemsByType, loadCopySettingsPlan, makeDocumentPreviewPageButton, renderAssetCreateCopyValidation, renderEditorPreview, renderMaterialEditorPreview, renderVariablePreviewPane, scrollSelectedBrowserItemIntoView, scrollSelectedTreeNodeIntoView };
