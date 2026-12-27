import { applySpeckTexture } from "./material-specks.js";
import { genericPreviewAvailableForAsset } from "./editing.js";
import { assetIdDraft, assetKey, brickGeometryPreviewColor, isAssetIdDirty, isBrowserAsset, isDefaultPreviewViewState, isSourcePathDirty, makeElement, materialPreviewDisplayHex, materialPreviewFillColor, sourcePathDraftName, stableStringHash, text } from "./foundation.js";
import { createIcon } from "./icons.ts";
import { previewDimensionsForElement } from "./models.js";
import { assetIconName, configFileIconName } from "./preview-controls.js";
import { defaultGeneratedObjectSize, editorWorkspaceStorageKey, elements, generatedPreviewAssetTypes, imageUrlSeedStorageKey, state, treeExpansionStorageKey } from "./state.js";
import { assetCardPreviewDimensions, defaultPrimaryViewForTab } from "./values.js";

function restoreImageUrlSeed() {
  const stored = localStorage.getItem(imageUrlSeedStorageKey);
  state.imageUrlSeed = stored || newImageUrlSeed();
  localStorage.setItem(imageUrlSeedStorageKey, state.imageUrlSeed);
}

function newImageUrlSeed() {
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function previewImageUrl(url) {
  if (!url) {
    return url;
  }
  const separator = url.includes("?") ? "&" : "?";
  return `${url}${separator}preview_seed=${encodeURIComponent(state.imageUrlSeed || "")}`;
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
  if (tab.scope === "stash") return { scope: "stash", id: tab.stash.id, preview_mode: tab.companionState.previewMode };
  if (tab.creation) {
    return { creation: tab.creation, tabId: tab.tabId, asset_ref: tab.asset.asset_ref,
      content: tab.content, data: tab.details.data, primary: tab.primaryView, raw: tab.geometryRaw };
  }
  if (tab.scope === "tag-cloud") {
    return { scope: "tag-cloud" };
  }
  if (tab.scope === "config-file") {
    return {
      scope: "config-file",
      title: tab.title,
      primary_view: tab.primaryView || defaultPrimaryViewForTab(tab),
      config_ref: tab.fileRef,
      content: tab.dirty ? tab.content : null,
    };
  }
  return {
    scope: "asset",
    primary_view: tab.primaryView || defaultPrimaryViewForTab(tab),
    preview_mode: tab.companionState?.previewMode || null,
    preview_view: tab.companionState?.previewView || null,
    generated_object_shape: tab.companionState?.generatedObjectShape || null,
    renderer_brick: tab.companionState?.rendererBrick,
    renderer_scene: tab.companionState?.rendererScene,
    asset_ref: tab.asset.asset_ref,
    source_filename: tab.asset.source_filename || tab.sourceFilename,
    source_location: tab.asset.source_location || tab.sourceLocation || null,
    structural_parent: tab.asset.structural_parent || null,
    capabilities: tab.asset.capabilities || tab.capabilities || null,
    tags: tab.tagDraft || tab.asset.tags || [],
    content: tab.dirty ? tab.content : null,
    source_path_draft: isSourcePathDirty(tab) ? sourcePathDraftName(tab) : null,
    asset_id_draft: isAssetIdDirty(tab) ? assetIdDraft(tab) : null,
  };
}

function browserItemTitle(item) {
  if (isBrowserAsset(item)) {
    return item.asset_id;
  }
  return item.title || item.id || item.source_filename || "config";
}

function browserItemIconName(item) {
  if (isBrowserAsset(item)) {
    return assetIconName(item.asset_type);
  }
  return configFileIconName(item.kind);
}

function assetCardPreviewSupported(asset) {
  if (
    asset.asset_type === "material" ||
    asset.asset_type === "variable" ||
    asset.asset_type === "transform-template"
  ) {
    return true;
  }
  return genericPreviewAvailableForAsset(asset);
}

function updateAssetSelection() {
  elements.assetList.querySelectorAll(".asset-card").forEach((card) => {
    card.classList.toggle(
      "selected",
      card.dataset.browserItemKey === state.selectedBrowserItemKey,
    );
  });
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

function renderTransformTemplatePreview(asset, container) {
  const preview = asset.preview || {};
  delete container.dataset.previewStateKey;
  container.replaceChildren();
  container.dataset.previewStatus = "ready";

  const steps = Array.isArray(preview.steps) ? preview.steps : [];
  const content = makeElement("div", { className: "transform-template-preview" });
  if (steps.length === 0) {
    const empty = makeElement("div", {
      className: "transform-template-preview-empty",
      text: "No transformation steps",
    });
    content.appendChild(empty);
  } else {
    for (const step of steps) {
      content.appendChild(renderTransformTemplateStep(step));
    }
  }
  container.appendChild(content);
}

function renderTransformTemplateStep(step) {
  const type = text(step?.type);
  const label = text(step?.label || transformationStepLabel(type));
  const parameters = Array.isArray(step?.parameters) ? step.parameters : [];
  const item = makeElement("div", { className: "transform-template-step" });
  item.appendChild(
    createIcon(transformationStepIconName(type), "transform-template-step-icon"),
  );
  const body = makeElement("div", { className: "transform-template-step-body" });
  body.appendChild(makeElement("strong", { text: label }));
  if (parameters.length > 0) {
    body.appendChild(
      makeElement("span", {
        className: "transform-template-step-parameters",
        text: parameters.map((parameter) => text(parameter)).join(";\n"),
      }),
    );
  }
  item.appendChild(body);
  return item;
}

function transformationStepIconName(type) {
  return (
    {
      identity: "transformation-null",
      translation: "transformation-translation",
      rotation: "transformation-rotation",
    }[type] || "transform-template"
  );
}

function transformationStepLabel(type) {
  return (
    {
      identity: "Identity",
      translation: "Translation",
      rotation: "Rotation",
    }[type] || type
  );
}

function renderMaterialPreview(asset, container) {
  const preview = asset.preview || {};
  delete container.dataset.previewStateKey;
  container.replaceChildren();
  container.dataset.previewStatus = "ready";

  const hex = materialPreviewDisplayHex(preview.hex || preview.color || "-");
  const opacity = Number(preview.opacity);
  const opacityLabel = Number.isFinite(opacity)
    ? `${Math.round(opacity * 100)}%`
    : "-";
  const metallic = Number(preview.metallic);
  const metallicLabel = Number.isFinite(metallic)
    ? `${Math.round(metallic * 100)}%`
    : "-";
  const roughness = Number(preview.roughness);
  const roughnessLabel = Number.isFinite(roughness)
    ? `${Math.round(roughness * 100)}%`
    : "-";
  const content = makeElement("div", { className: "material-preview-card" });
  const visual = makeElement("div", { className: "material-preview-visual" });
  const swatch = makeElement("div", { className: "material-preview-swatch" });
  const fill = makeElement("div", { className: "material-preview-fill" });
  fill.style.backgroundColor = materialPreviewFillColor(hex, opacity);
  applySpeckTexture(fill, hex, opacity, preview.specks, 46);
  swatch.appendChild(fill);
  visual.appendChild(swatch);
  visual.appendChild(makeElement("strong", { text: hex, title: hex }));
  visual.appendChild(makeElement("span", { text: opacityLabel, title: opacityLabel }));
  content.appendChild(visual);

  const details = makeElement("dl", { className: "material-preview-details" });
  appendMaterialPreviewField(details, "Type", preview.type);
  appendMaterialPreviewField(details, "Metallic", metallicLabel);
  appendMaterialPreviewField(details, "Roughness", roughnessLabel);
  if (preview.specks?.length) appendMaterialPreviewField(details, "Speck types", String(preview.specks.length));
  appendMaterialPreviewField(details, "Vendor", preview.vendor_name);
  appendMaterialPreviewField(details, "Vendor ID", preview.vendor_material_id);
  appendMaterialPreviewField(details, "Name", preview.vendor_material_name, {
    wrap: true,
  });
  content.appendChild(details);
  container.appendChild(content);
}

function appendMaterialPreviewField(container, label, value, options = {}) {
  const displayValue = text(value);
  container.appendChild(makeElement("dt", { text: label }));
  container.appendChild(
    makeElement("dd", {
      className: options.wrap ? "wrap" : "",
      text: displayValue,
      title: displayValue,
    }),
  );
}

function appendVariablePreviewField(container, label, value, variant = "") {
  const field = makeElement("div", {
    className: `variable-preview-field${variant ? ` ${variant}` : ""}`,
  });
  field.appendChild(makeElement("span", { text: label }));
  field.appendChild(makeElement("strong", { text: value }));
  container.appendChild(field);
}

function previewDimensionsForPreview(asset, element) {
  if (element.classList.contains("asset-card-preview")) {
    return assetCardPreviewDimensions(asset);
  }
  return previewDimensionsForElement(element);
}

function defaultAssetPreviewDimensions(asset) {
  return assetCardPreviewDimensions(asset);
}

function previewStateKey(asset, dimensions, options = {}) {
  return `${assetKey(asset)}:${dimensions.width}x${dimensions.height}@${
    dimensions.scale
  }:${previewVariantForAsset(asset, options)}`;
}

function previewVariantForAsset(asset, options = {}) {
  const parts = [];
  if (typeof options.draftContent === "string") {
    if (options.originalModel) parts.push("original");
    parts.push(`draft=${stableStringHash(options.draftContent)}`);
    if (options.rendererSelection) {
      parts.push(JSON.stringify(options.rendererSelection), stableStringHash(JSON.stringify(
        [state.project?.scene_renderers, state.project?.renderer_presets],
      )));
    }
  }
  if (asset.asset_type === "brick-geometry") {
    parts.push(`color=${brickGeometryPreviewColor()}`);
  }
  if (options.portPreview) {
    parts.push(`port=${stableStringHash(JSON.stringify(options.portPreviewVariant || {}))}`);
  }
  if (generatedPreviewAssetTypes.has(asset.asset_type)) {
    parts.push(`shape=${options.generatedObjectShape || "cube"}`);
    parts.push(`size=${options.generatedObjectSize || defaultGeneratedObjectSize}`);
    parts.push(`color=${brickGeometryPreviewColor()}`);
  }
  const viewState = options.viewState || null;
  if (viewState && !isDefaultPreviewViewState(viewState)) {
    parts.push(
      `view=${viewState.mode}:yaw=${viewState.yaw}:pitch=${viewState.pitch}`,
    );
  }
  return parts.length > 0 ? parts.join(";") : "default";
}

export { assetCardPreviewSupported, browserItemIconName, browserItemTitle, defaultAssetPreviewDimensions, newImageUrlSeed, previewDimensionsForPreview, previewImageUrl, previewStateKey, renderMaterialPreview, renderTransformTemplatePreview, renderVariablePreview, restoreImageUrlSeed, restoreTreeExpansion, saveEditorWorkspace, transformationStepIconName, transformationStepLabel, updateAssetSelection };
