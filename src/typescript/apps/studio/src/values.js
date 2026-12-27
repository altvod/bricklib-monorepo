import { activeTab, applyAssetSourceMetadata, assetDetailData, assetFromRef, assetFromTreeNode, assetKey, assetRefKey, assetSourceLocation, brickGeometryPreviewColor, clearBamsStepAutoRefresh, clearEditorPreviewAutoRefresh, clearTagCloudLayoutObserver, closeStructureContextMenu, closeStructureContextMenuElement, configuredAssetPreviewHeight, countLeadingSpaces, defaultManualBufferLayout, defaultManualFont, defaultManualFramedTileLayout, defaultManualFraming, defaultPrimaryViewForAsset, defaultTransformationStep, editorMode, expandSelectedTreePath, formatYamlBoolean, formatYamlFormulaScalar, formatYamlNullableScalar, formatYamlNumberScalar, formatYamlQuotedScalar, formatYamlScalar, hslToHex, isAssetIdDirty, isBrowserAsset, isSourceDirty, isSourcePathDirty, isTagCloudTab, loadAssetDetails, loadAssetMetadata, makeElement, manualFontFromYaml, manualPixelPaddingFromYaml, manualRenderOutputLengthUnit, manualTextPlacementFromYaml, materialCoefficientToPercent, materialOpacityToPercent, materialPreviewDisplayHex, materializedBrickFallbackDraft, normalizeBrickGeometryConnection, normalizeHexColor, normalizeManualAdditionSymbol, normalizeManualCollageContentFit, normalizeManualComplexFrame, normalizeManualEmphasis, normalizeManualEnvironmentOverride, normalizeManualFraming, normalizeManualPhysicalPadding, normalizeManualPixelPadding, normalizeManualTextPlacement, normalizeManualTextStyle, normalizeMaterialOpacity, normalizePageFormatDistance, normalizePageFormatDpi, normalizePreviewViewState, normalizeRgbHexColor, normalizeRgbaHexColor, normalizeSceneDistance, normalizeSceneEdgeShadingType, normalizeVideoAnimationTimingDraft, normalizeVideoCameraFramingDraft, normalizeVideoConnectionMotion, normalizeVideoConnectionStyleDraft, normalizeVideoExportProfileDraft, normalizeVideoFrameRelativeImagePlacementDraft, normalizeVideoFrameRelativeTextPlacementDraft, normalizeVideoFrameRelativeTextStyleDraft, normalizeVideoImagePlacementDraft, normalizeVideoTargetSizeDraft, normalizeVideoTransitionAnimationDraft, normalizedDocumentExportProfileDraft, normalizedMaterialDraft, normalizedMaterializedBrickDraft, normalizedOpacityPercent, normalizedSceneEnvironmentDraft, normalizedTransformationSteps, nullableTextValue, numberValue, opacityPercentToMaterialValue, pageFormatDistance, parseIndentedScalarBlock, parseMultiMaterialLines, parseYamlNullableScalar, parseYamlScalar, pendingStructuredDraft, portPreviewConnectionKey, portPreviewConnectionSelected, portPreviewOptionsAreCurrent, portPreviewSelectionForGroup, portPreviewState, positionEditorTabContextMenu, positiveIntegerValue, previewRenderScale, previewViewModesForTab, projectFileKey, ratioToPercentString, removeRootYamlNode, renderManualOutputNumberControl, renderManualOutputSubBox, renderMaterialSwatch, renderStructuredCheckbox, renderStructuredNumberInput, replaceOrInsertRootBlock, replaceOrInsertRootBlockAfterAny, replaceOrInsertRootScalar, replaceOrInsertRootScalarWithFormatterAfterAny, resetBamsStepPreviewQueue, rgbToHsl, rgbaHexFromRgbAndOpacity, rootYamlBlock, rootYamlScalarValue, sceneDistance, sceneDistanceFromDetail, selectedPortMap, selectedPreviewMode, serializeDocumentExportOutputIntentBlock, splitRgbaHexColor, splitSimpleYamlFlowParts, stripYamlInlineComment, updateTreeAssetTags, videoCameraFramingFromYaml, videoFrameRelativeImagePlacementFromYaml, videoFrameSizeSourceObject, videoTimingFromYaml, zeroManualPhysicalPadding, zeroManualPixelPadding, zeroPageFormatPadding } from "./foundation.js";
import { connectionPreviewAssetTypes, defaultBrickGeometryPreviewColor, generatedPreviewAssetTypes, generatedPreviewShapes, genericPreviewAssetTypes, state } from "./state.js";

function knownAssets() {
  const assets = new Map();
  for (const asset of [
    ...treeAssets(),
    ...state.allBrowserItems,
    ...state.assets,
    ...state.openTabs
      .filter((tab) => tab.scope === "asset" && !tab.creation)
      .map((tab) => tab.asset),
  ]) {
    if (isBrowserAsset(asset) || asset?.owner) {
      assets.set(assetKey(asset), assetFromRef(asset.asset_ref || asset, asset));
    }
  }
  return [...assets.values()];
}

function treeAssets() {
  const assets = [];
  const visit = (node) => {
    if (!node) {
      return;
    }
    const asset = assetFromTreeNode(node);
    if (asset) {
      assets.push(asset);
    }
    for (const child of node.children || []) {
      visit(child);
    }
  };
  visit(state.tree);
  return assets;
}

function findKnownAsset(assetRef) {
  const key = assetRefKey(assetRef);
  return knownAssets().find((asset) => assetKey(asset) === key) || null;
}

function findKnownAssetByTypeAndId(assetType, assetId, ownerId = null) {
  const candidates = knownAssets().filter(
    (asset) => asset.asset_type === assetType && asset.asset_id === assetId,
  );
  if (ownerId) {
    return (
      candidates.find(
        (asset) => asset.owner_id === ownerId || asset.library_id === ownerId,
      ) ||
      candidates[0] ||
      null
    );
  }
  return candidates[0] || null;
}

function knownAssetsOfType(assetType, preferredOwnerId = null) {
  return knownAssets()
    .filter((asset) => asset.asset_type === assetType)
    .sort((left, right) => {
      const leftPreferred =
        preferredOwnerId &&
        (left.owner_id === preferredOwnerId || left.library_id === preferredOwnerId);
      const rightPreferred =
        preferredOwnerId &&
        (right.owner_id === preferredOwnerId || right.library_id === preferredOwnerId);
      if (leftPreferred !== rightPreferred) {
        return leftPreferred ? -1 : 1;
      }
      return left.asset_id.localeCompare(right.asset_id);
    });
}

function renderStructureContextMenu() {
  closeStructureContextMenuElement();
  const menuState = state.structureContextMenu;
  if (!menuState) {
    return;
  }
  const menu = makeElement("div", {
    className: "editor-tab-context-menu structure-context-menu",
  });
  menu.setAttribute("role", "menu");
  menu.addEventListener("click", (event) => event.stopPropagation());
  menu.addEventListener("contextmenu", (event) => event.preventDefault());
  for (const action of menuState.actions) {
    const button = makeElement("button", {
      className: "editor-tab-context-menu-item structure-context-menu-item",
      text: action.label,
    });
    button.type = "button";
    button.setAttribute("role", "menuitem");
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      closeStructureContextMenu();
      action.run();
    });
    menu.appendChild(button);
  }
  document.body.appendChild(menu);
  state.structureContextMenuElement = menu;
  positionEditorTabContextMenu(menu, menuState.x, menuState.y);
}

function browserItemKey(item) {
  if (isBrowserAsset(item)) {
    return `asset:${assetKey(item)}`;
  }
  if (item?.config_ref) {
    return `config:${projectFileKey(item.config_ref)}`;
  }
  return "";
}

function assetCardPreviewDimensions(asset) {
  const height = configuredAssetPreviewHeight();
  const width =
    connectionPreviewAssetTypes.has(asset?.asset_type)
      ? height
      : Math.max(96, height * 4);
  return {
    width,
    height,
    scale: previewRenderScale(),
  };
}

function previewElementAsset(element) {
  const key = element.dataset.previewAssetKey;
  if (!key) {
    return null;
  }
  if (element.classList.contains("asset-card-preview")) {
    return findBrowserAssetByKey(key) || knownAssetByKey(key);
  }
  return knownAssetByKey(key);
}

function findBrowserAssetByKey(key) {
  return (
    state.assets
      .filter(isBrowserAsset)
      .find((asset) => assetKey(asset) === key) ||
    state.allBrowserItems
      .filter(isBrowserAsset)
      .find((asset) => assetKey(asset) === key) ||
    null
  );
}

function knownAssetByKey(key) {
  return (
    knownAssets().find((asset) => assetKey(asset) === key) ||
    state.assets
      .filter(isBrowserAsset)
      .find((asset) => assetKey(asset) === key) ||
    state.openTabs.find((tab) => tab.scope === "asset" && assetKey(tab.asset) === key)
      ?.asset ||
    null
  );
}

function renderedEditorPreviewSupportedForTab(tab) {
  if (tab.scope !== "asset" || !previewAvailableForTab(tab)) {
    return false;
  }
  if (tab.asset.asset_type === "document") {
    return selectedPreviewMode(tab) === "pages";
  }
  if (generatedPreviewAssetTypes.has(tab.asset.asset_type)) {
    return selectedPreviewMode(tab) !== null;
  }
  return (
    genericPreviewAssetTypes.has(tab.asset.asset_type) &&
    ["brick", "port-arrows", "ports", "profile"].includes(selectedPreviewMode(tab))
  );
}

function previewViewStateForTab(tab) {
  tab.companionState ||= {};
  const modes = previewViewModesForTab(tab);
  const defaultMode = modes.includes("camera") ? "camera" : modes[0] || "camera";
  tab.companionState.previewView = normalizePreviewViewState(
    tab.companionState.previewView,
    defaultMode,
  );
  if (modes.length > 0 && !modes.includes(tab.companionState.previewView.mode)) {
    tab.companionState.previewView = {
      ...tab.companionState.previewView,
      mode: defaultMode,
    };
  }
  return tab.companionState.previewView;
}

function syncSelectionToActiveTab() {
  const tab = activeTab();
  if (!tab) {
    state.selectedAssetKey = null;
    state.selectedBrowserItemKey = null;
    state.selectedTreeNodeKey = null;
    return false;
  }
  if (isTagCloudTab(tab)) {
    state.selectedAssetKey = null;
    state.selectedBrowserItemKey = null;
    state.selectedTreeNodeKey = null;
    return false;
  }
  if (tab.scope === "asset") {
    const key = assetKey(tab.asset);
    state.selectedAssetKey = key;
    state.selectedBrowserItemKey = `asset:${key}`;
    state.selectedTreeNodeKey = state.assetTreeKeys[key] || null;
  } else {
    const fileRef = tab.fileRef || tab.file_ref || tab.config_ref;
    state.selectedAssetKey = null;
    state.selectedBrowserItemKey = fileRef ? `config:${projectFileKey(fileRef)}` : null;
    state.selectedTreeNodeKey = fileRef
      ? state.projectFileTreeKeys[projectFileKey(fileRef)] || null
      : null;
  }
  return expandSelectedTreePath();
}

function makeSourceTab(options) {
  const tab = {
    tabId: options.tabId,
    scope: options.scope,
    title: options.title,
    fileRef: options.fileRef,
    asset: options.asset,
    content: "",
    originalContent: "",
    diagnostics: [],
    status: "Loading source...",
    busy: false,
    lastResult: null,
    primaryView: null,
    dirty: false,
    sourceFile: null,
    sourceFilename: options.sourceFilename,
    sourceLocation: options.sourceLocation || null,
    structuralParent: options.structuralParent || null,
    capabilities: options.capabilities || null,
    metadata: null,
    metadataStatus: null,
    details: null,
    detailsStatus: null,
    companionState: {},
  };
  tab.primaryView =
    typeof options.primaryView === "string"
      ? options.primaryView
      : defaultPrimaryViewForTab(tab);
  if (options.previewMode) {
    tab.companionState.previewMode = options.previewMode;
  }
  if (tab.scope === "asset" && tab.asset && tab.structuralParent) {
    tab.asset.structural_parent = tab.structuralParent;
  }
  if (options.previewView) {
    tab.companionState.previewView = normalizePreviewViewState(options.previewView);
  }
  if (tab.asset?.asset_type === "renderer-preset") {
    tab.companionState.rendererBrick = options.rendererBrick;
    tab.companionState.rendererScene = options.rendererScene;
  }
  if (generatedPreviewShapes.includes(options.generatedObjectShape)) {
    tab.companionState.generatedObjectShape = options.generatedObjectShape;
  }
  return tab;
}

async function loadAssetAnnotations(tab) {
  const [metadata, details] = await Promise.all([
    loadAssetMetadata(tab.asset),
    loadAssetDetails(tab.asset),
  ]);
  tab.metadata = metadata;
  tab.metadataStatus = "Metadata loaded.";
  applyAssetSourceMetadata(tab, metadata);
  tab.details = details;
  tab.originalDetails = details;
  tab.originalTags = [...(tab.asset.tags || [])];
  tab.sourceNeedsParsing = false;
  delete tab.sourceParseError;
  tab.detailsStatus = "Details loaded.";
}

function dirtyCategories(tab) {
  const categories = [];
  if (isSourceDirty(tab)) {
    categories.push({
      key: "source",
      label: tab.scope === "config-file" ? "Configuration" : "Source/configuration",
    });
  }
  if (isSourcePathDirty(tab)) {
    const location = assetSourceLocation(tab);
    categories.push({
      key: "path",
      label:
        location?.path_kind === "directory"
          ? "Source directory name"
          : "Source filename",
    });
  }
  if (isAssetIdDirty(tab)) {
    categories.push({ key: "id", label: "Asset ID" });
  }
  return categories;
}

function syncTabDirty(tab) {
  tab.dirty = Boolean(tab.creation) || dirtyCategories(tab).length > 0;
  return tab.dirty;
}

function previewCapabilityForTab(tab) {
  return state.previewCapabilities[editorMode(tab)] || null;
}

function previewAvailableForTab(tab) {
  if (tab.scope === "asset" && tab.asset.asset_type === "variable") {
    return true;
  }
  return previewCapabilityForTab(tab)?.preview_available === true;
}

function defaultPrimaryViewForTab(tab) {
  if (isTagCloudTab(tab)) {
    return "cloud";
  }
  return tab.scope === "asset" ? defaultPrimaryViewForAsset(tab.asset) : "source";
}

function applyAssetTagState(tab, tags, options = {}) {
  const normalizedTags = [...(tags || [])];
  if (options.draft) {
    tab.tagDraft = normalizedTags;
  } else {
    delete tab.tagDraft;
  }
  tab.asset.tags = normalizedTags;
  if (tab.metadata) {
    tab.metadata = {
      ...tab.metadata,
      tags: normalizedTags,
    };
  }
  if (tab.details?.data) {
    tab.details = {
      ...tab.details,
      data: {
        ...tab.details.data,
        tags: normalizedTags,
      },
    };
  }
  updateKnownAssetTags(tab.asset.asset_ref, normalizedTags);
}

function updateKnownAssetTags(assetRef, tags) {
  const key = assetRefKey(assetRef);
  for (const collection of [state.assets, state.allBrowserItems]) {
    const asset = collection
      .filter(isBrowserAsset)
      .find((item) => assetKey(item) === key);
    if (asset) {
      asset.tags = [...tags];
    }
  }
  updateTreeAssetTags(state.tree, key, tags);
}

function renderMaterialPreviewSummary(tab) {
  const draft = materialDraft(tab);
  const summary = makeElement("div", { className: "material-preview-summary" });
  summary.dataset.materialPreviewSummaryTabId = tab.tabId;
  summary.appendChild(renderMaterialSwatch(draft.color, draft.opacity, draft.specks, 24));
  const hex = materialPreviewDisplayHex(draft.color);
  summary.appendChild(makeElement("strong", { text: hex, title: hex }));
  const opacity = `${materialOpacityToPercent(draft.opacity)}%`;
  summary.appendChild(makeElement("span", { text: opacity, title: opacity }));
  const metallic = `M ${materialCoefficientToPercent(draft.metallic, 0)}%`;
  summary.appendChild(makeElement("span", { text: metallic, title: "Metallic" }));
  const roughness = `R ${materialCoefficientToPercent(draft.roughness, 0.65)}%`;
  summary.appendChild(makeElement("span", { text: roughness, title: "Roughness" }));
  if (draft.specular_strength !== 0.5) {
    const strength = materialCoefficientToPercent(draft.specular_strength, 0.5);
    summary.appendChild(makeElement("span", { text: `Specular ${strength}%`, title: "Specular strength" }));
  }
  if (draft.transmission?.haze) {
    const haze = materialCoefficientToPercent(draft.transmission.haze, 0);
    summary.appendChild(makeElement("span", { text: `Haze ${haze}%`, title: "Transmission haze" }));
  }
  if (draft.specks.length) {
    const total = draft.specks.reduce((sum, item) => sum + item.coverage, 0);
    const label = makeElement("span", { text: `Specks ${Number((total * 100).toFixed(4))}%`, title: "Total speck coverage" });
    if (total > 1 + Number.EPSILON) label.setAttribute("role", "alert");
    summary.appendChild(label);
  }
  return summary;
}

function serializeSimpleYamlDocument(value) {
  return serializeSimpleYamlValue(value, 0, null);
}

function serializeSimpleYamlValue(value, indent, key) {
  const prefix = " ".repeat(indent);
  if (Array.isArray(value)) {
    if (key !== null) {
      if (value.length === 0) {
        return [`${prefix}${key}: []`];
      }
      const lines = [`${prefix}${key}:`];
      for (const item of value) {
        lines.push(...serializeSimpleYamlListItem(item, indent + 2));
      }
      return lines;
    }
    return value.flatMap((item) => serializeSimpleYamlListItem(item, indent));
  }
  if (value && typeof value === "object") {
    const entries = Object.entries(value).filter(([, entryValue]) => entryValue !== undefined);
    if (key !== null) {
      if (entries.length === 0 || value === null) {
        return [`${prefix}${key}: {}`];
      }
      const lines = [`${prefix}${key}:`];
      for (const [entryKey, entryValue] of entries) {
        lines.push(...serializeSimpleYamlValue(entryValue, indent + 2, entryKey));
      }
      return lines;
    }
    return entries.flatMap(([entryKey, entryValue]) =>
      serializeSimpleYamlValue(entryValue, indent, entryKey),
    );
  }
  if (key === null) {
    return [`${prefix}${formatSimpleYamlScalar(value)}`];
  }
  return [`${prefix}${key}: ${formatSimpleYamlScalar(value)}`];
}

function serializeSimpleYamlListItem(value, indent) {
  const prefix = " ".repeat(indent);
  if (value && typeof value === "object" && !Array.isArray(value)) {
    const entries = Object.entries(value).filter(([, entryValue]) => entryValue !== undefined);
    if (entries.length === 0) {
      return [`${prefix}- {}`];
    }
    const [[firstKey, firstValue], ...rest] = entries;
    if (firstValue && typeof firstValue === "object") {
      const lines = [`${prefix}- ${firstKey}:`];
      lines.push(...serializeSimpleYamlValue(firstValue, indent + 4, null));
      for (const [entryKey, entryValue] of rest) {
        lines.push(...serializeSimpleYamlValue(entryValue, indent + 2, entryKey));
      }
      return lines;
    }
    const lines = [`${prefix}- ${firstKey}: ${formatSimpleYamlScalar(firstValue)}`];
    for (const [entryKey, entryValue] of rest) {
      lines.push(...serializeSimpleYamlValue(entryValue, indent + 2, entryKey));
    }
    return lines;
  }
  return [`${prefix}- ${formatSimpleYamlScalar(value)}`];
}

function formatSimpleYamlScalar(value) {
  if (value === null) {
    return "null";
  }
  if (typeof value === "boolean") {
    return formatYamlBoolean(value);
  }
  if (typeof value === "number") {
    return formatYamlNumberScalar(value);
  }
  return formatYamlScalar(value);
}

function renderManualOutputBoxBox(
  title,
  output,
  lengthUnit,
  currentOutput,
  applyOutput,
  applySizePatch,
) {
  if (output.type === "physical") {
    return renderManualOutputSubBox("Box", [
      {
        label: "Width",
        control: renderManualOutputNumberControl(
          "Width",
          output.size.width.value,
          { min: "0", step: "0.1" },
          (value) =>
            applySizePatch(
              {
                width: sceneDistance(
                  value,
                  manualRenderOutputLengthUnit(currentOutput()),
                ),
              },
              `${title} width updated.`,
            ),
        ),
      },
      {
        label: "Height",
        control: renderManualOutputNumberControl(
          "Height",
          output.size.height.value,
          { min: "0", step: "0.1" },
          (value) =>
            applySizePatch(
              {
                height: sceneDistance(
                  value,
                  manualRenderOutputLengthUnit(currentOutput()),
                ),
              },
              `${title} height updated.`,
            ),
        ),
      },
    ]);
  }
  return renderManualOutputSubBox("Box", [
    {
      label: "Width",
      control: renderManualOutputNumberControl(
        "Width",
        output.size.widthPx,
        { min: "1", step: "1" },
        (value) =>
          applySizePatch({ widthPx: value }, `${title} width updated.`),
      ),
    },
    {
      label: "Height",
      control: renderManualOutputNumberControl(
        "Height",
        output.size.heightPx,
        { min: "1", step: "1" },
        (value) =>
          applySizePatch({ heightPx: value }, `${title} height updated.`),
      ),
    },
  ]);
}

function renderManualOptionalRgbaColorEditor(tab, title, value, onChange) {
  const wrapper = makeElement("div", { className: "manual-style-optional-section" });
  wrapper.appendChild(
    renderStructuredCheckbox(title, Boolean(value), (checked) => {
      onChange(
        checked ? normalizeRgbaHexColor(value) || "#FFFFFFFF" : null,
        `${title} ${checked ? "enabled" : "disabled"}.`,
      );
    }),
  );
  if (value) {
    wrapper.appendChild(renderManualRgbaColorEditor(tab, title, value, onChange));
  }
  return wrapper;
}

function renderManualRgbaColorEditor(_tab, title, value, onChange) {
  const normalized = normalizeRgbaHexColor(value) || "#FFFFFFFF";
  const split = splitRgbaHexColor(normalized);
  let currentRgb = split.rgb;
  let currentOpacity = split.opacity;
  const group = makeElement("div", { className: "manual-style-color-editor" });
  const colorField = makeElement("label", { className: "structured-field" });
  colorField.appendChild(makeElement("span", { text: `${title} color` }));
  const colorInput = makeElement("input", { className: "light-color-picker" });
  colorInput.type = "color";
  colorInput.value = split.rgb;
  colorInput.addEventListener("input", () => {
    currentRgb = normalizeRgbHexColor(colorInput.value) || currentRgb;
    onChange(
      rgbaHexFromRgbAndOpacity(currentRgb, currentOpacity),
      `${title} color updated.`,
      { rerender: false },
    );
  });
  colorField.appendChild(colorInput);
  group.appendChild(colorField);
  group.appendChild(
    renderSceneOpacityEditor(_tab, split.opacity, (opacity) => {
      currentOpacity = opacity;
      onChange(
        rgbaHexFromRgbAndOpacity(currentRgb, currentOpacity),
        `${title} opacity updated.`,
        { rerender: false },
      );
    }),
  );
  return group;
}

function renderSceneEdgeCommonFieldsForManual(edgeStyle, onChange) {
  let current = normalizedSceneEdgeStyleDraft(edgeStyle);
  const emit = (patch, status) => {
    current = normalizedSceneEdgeStyleDraft({ ...current, ...patch });
    onChange(current, status, { rerender: false });
  };
  const fields = makeElement("div", { className: "scene-edge-common-fields" });
  fields.appendChild(
    renderStructuredNumberInput("Crease angle", current.creaseAngleDegrees, { min: "0", max: "180", step: "1" }, (value) =>
      emit({ creaseAngleDegrees: value }, "Edge crease angle updated."),
    ),
  );
  fields.appendChild(
    renderStructuredCheckbox("Boundary edges", current.includeBoundaryEdges, (checked) =>
      emit({ includeBoundaryEdges: checked }, "Boundary edge setting updated."),
    ),
  );
  fields.appendChild(
    renderStructuredNumberInput("Surface offset", current.surfaceOffsetMm, { min: "0", step: "0.01" }, (value) =>
      emit({ surfaceOffsetMm: value }, "Edge surface offset updated."),
    ),
  );
  fields.appendChild(
    renderStructuredNumberInput("Width", current.widthMm ?? "", { min: "0", step: "0.01", placeholder: "none" }, (value) =>
      emit({ widthMm: nullableTextValue(value) }, "Edge width updated."),
    ),
  );
  return fields;
}

function renderSceneOpacityEditor(tab, opacity, onChange) {
  const field = makeElement("label", {
    className: "structured-field scene-edge-opacity-field",
  });
  field.appendChild(makeElement("span", { text: "Opacity" }));
  const controls = makeElement("div", { className: "material-opacity-controls" });
  const percent = materialOpacityToPercent(opacity);
  const slider = makeElement("input", { className: "material-opacity-slider" });
  slider.type = "range";
  slider.min = "0";
  slider.max = "100";
  slider.step = "1";
  slider.value = String(percent);
  const number = makeElement("input", { className: "structured-input material-opacity-number" });
  number.type = "number";
  number.min = "0";
  number.max = "100";
  number.step = "1";
  number.value = String(percent);
  const updateOpacity = (rawValue) => {
    const nextPercent = normalizedOpacityPercent(rawValue);
    slider.value = String(nextPercent);
    number.value = String(nextPercent);
    onChange(opacityPercentToMaterialValue(nextPercent));
  };
  slider.addEventListener("input", () => updateOpacity(slider.value));
  number.addEventListener("input", () => updateOpacity(number.value));
  controls.appendChild(slider);
  controls.appendChild(number);
  controls.appendChild(makeElement("span", { className: "material-opacity-percent", text: "%" }));
  field.appendChild(controls);
  return field;
}

function parseSetSource(content) {
  const parsed = parseSimpleYamlDocument(content);
  return {
    id: parsed.id,
    description: parsed.description,
    tags: parsed.tags,
    bricks: Array.isArray(parsed.bricks) ? parsed.bricks : [],
  };
}

function materialDraft(tab) {
  const pending = pendingStructuredDraft(tab, "material");
  if (pending) {
    return cloneMaterialDraft(pending);
  }
  return materialFallbackDraft(tab);
}

function materialFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return normalizedMaterialDraft({
    type: data.type || "",
    color: data.color || "#FFFFFF",
    opacity: data.opacity,
    metallic: data.metallic,
    roughness: data.roughness,
    bevel_radius_mm: data.bevel_radius_mm ?? data.representation?.bevel_radius_mm,
    specular_strength: data.specular_strength ?? data.representation?.specular_strength,
    transmission: data.transmission ?? data.representation?.transmission,
    surface_texture: data.surface_texture ?? data.representation?.surface_texture,
    print_layers: data.print_layers ?? data.representation?.print_layers,
    specks: data.specks ?? data.representation?.specks,
    vendorInfo: {
      vendorName: data.vendor_info?.vendor_name || "",
      vendorMaterialId: data.vendor_info?.vendor_material_id || "",
      vendorMaterialName: data.vendor_info?.vendor_material_name || "",
    },
  });
}

function parseMaterialSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  const result = {
    type: rootYamlScalarValue(lines, "type"),
    color: null,
    opacity: null,
    metallic: null,
    roughness: null,
    vendorInfo: null,
  };
  const vendorBlock = rootYamlBlock(lines, "vendor_info");
  if (vendorBlock) {
    const fields = parseIndentedScalarBlock(
      lines.slice(vendorBlock.start + 1, vendorBlock.end),
    );
    result.vendorInfo = {
      vendorName: parseYamlNullableScalar(fields.vendor_name),
      vendorMaterialId: parseYamlNullableScalar(fields.vendor_material_id),
      vendorMaterialName: parseYamlNullableScalar(fields.vendor_material_name),
    };
  }
  const representationBlock = rootYamlBlock(lines, "representation");
  if (representationBlock) {
    const fields = parseIndentedScalarBlock(
      lines.slice(representationBlock.start + 1, representationBlock.end),
    );
    result.color = parseYamlNullableScalar(fields.color);
    result.opacity = parseYamlNullableScalar(fields.opacity);
    result.metallic = parseYamlNullableScalar(fields.metallic);
    result.roughness = parseYamlNullableScalar(fields.roughness);
    result.specular_strength = parseYamlNullableScalar(fields.specular_strength);
    const representation = parseSimpleYamlDocument(content).representation;
    result.specks = representation?.specks || [];
    result.transmission = representation?.transmission;
    result.surface_texture = representation?.surface_texture;
    result.bevel_radius_mm = representation?.bevel_radius_mm;
    result.print_layers = representation?.print_layers;
  }
  return result;
}

function cloneMaterialDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedMaterialDraft(draft)));
}

function serializeMaterialVendorInfoBlock(draft) {
  const vendorInfo = normalizedMaterialDraft(draft).vendorInfo;
  return [
    "vendor_info:",
    `  vendor_name: ${formatYamlNullableScalar(vendorInfo.vendorName)}`,
    `  vendor_material_id: ${formatYamlNullableScalar(vendorInfo.vendorMaterialId)}`,
    `  vendor_material_name: ${formatYamlNullableScalar(vendorInfo.vendorMaterialName)}`,
  ];
}

function documentExportProfileSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const normalized = normalizedDocumentExportProfileDraft(draft);
  replaceOrInsertRootScalarAfterAny(
    lines,
    "format",
    normalized.format,
    ["tags", "id"],
  );
  if (nullableTextValue(normalized.description)) {
    replaceOrInsertRootScalarWithFormatterAfterAny(
      lines,
      "description",
      normalized.description,
      ["format"],
      formatYamlQuotedScalar,
    );
  } else {
    removeRootYamlNode(lines, "description");
  }
  if (normalized.conformance === "pdf-x-1a-2003") {
    replaceOrInsertRootScalarAfterAny(
      lines,
      "conformance",
      normalized.conformance,
      ["description", "format"],
    );
    replaceOrInsertRootBlockAfterAny(
      lines,
      "output-intent",
      serializeDocumentExportOutputIntentBlock(normalized.outputIntent),
      ["conformance"],
    );
  } else {
    removeRootYamlNode(lines, "conformance");
    removeRootYamlNode(lines, "output-intent");
  }
  return `${lines.join("\n")}\n`;
}

function videoExportProfileSourceObject(draft) {
  const normalized = normalizeVideoExportProfileDraft(draft);
  return {
    id: normalized.id,
    description: nullableTextValue(normalized.description) || undefined,
    frame_size: videoFrameSizeSourceObject(normalized.frameSize),
    frame_rate: numberValue(normalized.frameRate, 30),
    container: normalized.container,
    codec: normalized.codec,
    bitrate: nullableTextValue(normalized.bitrate) || undefined,
    pixel_format: nullableTextValue(normalized.pixelFormat) || undefined,
    tags: normalized.tags,
  };
}

function videoConnectionStylesFromYaml(value = {}) {
  return normalizeVideoConnectionStylesDraft({
    direct: videoConnectionStyleFromYaml(value?.direct, "0.75", "static"),
    enacted: videoConnectionStyleFromYaml(value?.enacted, "1.2", "animated"),
  });
}

function videoConnectionStyleFromYaml(
  value = {},
  fallbackDuration = "0.75",
  fallbackMotion = "static",
) {
  return {
    timing: videoTimingFromYaml(value?.timing, fallbackDuration),
    motion: normalizeVideoConnectionMotion(value?.motion, fallbackMotion),
  };
}

function normalizeVideoConnectionStylesDraft(value = {}) {
  return {
    direct: normalizeVideoConnectionStyleDraft(value?.direct, "0.75", "static"),
    enacted: normalizeVideoConnectionStyleDraft(value?.enacted, "1.2", "animated"),
  };
}

function videoSubassemblyRotationFromYaml(value = {}) {
  return normalizeVideoSubassemblyRotationDraft({
    timing: videoTimingFromYaml(value?.timing, "0.75"),
    motion: normalizeVideoConnectionMotion(value?.motion, "animated"),
    pauseSeconds: value?.pause_seconds ?? "0",
  });
}

function normalizeVideoSubassemblyRotationDraft(value = {}) {
  return {
    ...normalizeVideoConnectionStyleDraft(value, "0.75", "animated"),
    pauseSeconds: String(value?.pauseSeconds ?? "0"),
  };
}

function videoTransitionAnimationFromYaml(value = {}, fallbackDuration = "0.35") {
  return normalizeVideoTransitionAnimationDraft({
    enter: value?.enter || "fade",
    exit: value?.exit || "fade",
    timing: videoTimingFromYaml(value?.timing, fallbackDuration),
    slideDistancePercent: ratioToPercentString(
      value?.slide_distance_ratio,
      40 / 1080,
    ),
  });
}

function videoBufferPopupFromYaml(value = {}) {
  return normalizeVideoBufferPopupDraft({
    maxFrameRatio: value?.max_frame_ratio ?? "0.35",
    placement: videoFrameRelativeImagePlacementFromYaml(value?.placement, {
      anchor: "top-right",
      offsetXPercent: "-2.962963",
      offsetYPercent: "2.962963",
    }),
    animation: videoTransitionAnimationFromYaml(value?.animation, "0.25"),
    background: value?.background || null,
  });
}

function normalizeVideoBufferPopupDraft(value = {}) {
  return {
    maxFrameRatio: String(value?.maxFrameRatio ?? "0.35"),
    placement: normalizeVideoFrameRelativeImagePlacementDraft(value?.placement, {
      anchor: "top-right",
      offsetXPercent: "-2.962963",
      offsetYPercent: "2.962963",
    }),
    animation: normalizeVideoTransitionAnimationDraft(value?.animation),
    background: value?.background
      ? normalizeRgbaHexColor(value.background) || "#FFFFFFFF"
      : null,
  };
}

function normalizeVideoOverlayTextDraft(value = {}) {
  return {
    durationSeconds: String(value?.durationSeconds ?? "0"),
    style: normalizeVideoFrameRelativeTextStyleDraft(value?.style),
    placement: normalizeVideoFrameRelativeTextPlacementDraft(
      value?.placement || { anchor: "center" },
    ),
    animation: normalizeVideoTransitionAnimationDraft(value?.animation),
  };
}

function videoCameraFromYaml(value = {}) {
  return normalizeVideoCameraDraft({
    mode: value?.mode || "reposition",
    timing: videoTimingFromYaml(value?.timing, "0.6"),
    framing: videoCameraFramingFromYaml(value?.framing),
  });
}

function normalizeVideoCameraDraft(value = {}) {
  return {
    mode: ["cut", "dissolve", "reposition"].includes(value?.mode)
      ? value.mode
      : "reposition",
    timing: normalizeVideoAnimationTimingDraft(value?.timing, "0.6"),
    framing: normalizeVideoCameraFramingDraft(value?.framing),
  };
}

function normalizeVideoLayerDraft(value = {}) {
  if (value?.type === "image") {
    return {
      type: "image",
      path: String(value.path || "image.png"),
      placement: normalizeVideoImagePlacementDraft(value.placement),
      opacity: normalizeMaterialOpacity(value.opacity ?? 1),
      targetSize: value.targetSize
        ? normalizeVideoTargetSizeDraft(value.targetSize)
        : null,
    };
  }
  return {
    type: "text",
    text: String(value?.text || "Text"),
    placement: normalizeManualTextPlacement(value?.placement || { anchor: "center" }),
    style: normalizeManualTextStyle(value?.style, {
      color: "#202020FF",
      fontSizePx: "48",
    }),
  };
}

function videoFrameRelativeTextStyleFromYaml(value = {}) {
  return normalizeVideoFrameRelativeTextStyleDraft({
    color: value?.color || "#000000FF",
    fontSizePercent: ratioToPercentString(value?.font_size_ratio, 96 / 1080),
    font: manualFontFromYaml(value?.font),
  });
}

export function defaultCompositionSceneId() {
  return state.project.studio?.composition?.scene_preset_id || state.project.default_scene_preset_id || "";
}

function defaultManualScenePresetId(tab) {
  return state.project?.default_scene_preset_id || knownAssetsOfType("scene-preset", tab.asset?.owner_id)?.[0]?.asset_id || "";
}

function manualRenderOutputFromYaml(value, fallback = defaultManualRenderOutput()) {
  if (!value) {
    return fallback;
  }
  if (value.type === "physical") {
    return normalizeManualRenderOutput({
      type: "physical",
      size: {
        width: normalizeSceneDistance(value.size?.width, sceneDistance("210")),
        height: normalizeSceneDistance(value.size?.height, sceneDistance("297")),
      },
      resolutionDpi: value.resolution?.dpi || "300",
      padding: manualPhysicalPaddingFromYaml(value.padding),
    });
  }
  return normalizeManualRenderOutput({
    type: "pixel",
    size: {
      widthPx: value.size?.width_px ?? "640",
      heightPx: value.size?.height_px ?? "480",
    },
    padding: manualPixelPaddingFromYaml(value.padding),
  });
}

function manualCountLabelFromYaml(value = {}) {
  return normalizeManualCountLabel({
    mode: value?.mode || "only-multiple",
    style: manualTextStyleFromYaml(value?.style),
    placement: manualTextPlacementFromYaml(value?.placement),
  });
}

function manualTextStyleFromYaml(value = {}, fallback = {}) {
  return normalizeManualTextStyle({
    color: value?.color || fallback.color || "#000000FF",
    fontSizePx: value?.font_size_px ?? fallback.fontSizePx ?? "24",
    font: manualFontFromYaml(value?.font),
  });
}

function normalizeManualSubassembly(value = {}) {
  return {
    scenePresetId: value.scenePresetId || "",
    output: normalizeManualRenderOutput(value.output),
    background: normalizeRgbaHexColor(value.background) || "#FFFFFFFF",
    framing: value.framing ? normalizeManualFraming(value.framing) : defaultManualFraming(),
    environment: normalizeManualEnvironmentOverride(value.environment),
  };
}

function normalizeManualBufferPresentation(value = {}) {
  value ||= {};
  const type = value.type === "framed-tiles" ? "framed-tiles" : "collage";
  return {
    type,
    tile:
      type === "framed-tiles"
        ? {
            frame: value.tile?.frame
              ? normalizeManualComplexFrame(value.tile.frame)
              : null,
          }
        : null,
    layout:
      type === "framed-tiles"
        ? defaultManualFramedTileLayout(value.layout?.type, value.layout)
        : defaultManualBufferLayout(value.layout?.type, value.layout),
    frame: value.frame ? normalizeManualComplexFrame(value.frame) : null,
    countLabel: normalizeManualCountLabel(value.countLabel),
    collageOutput: value.collageOutput
      ? normalizeManualRenderOutput(value.collageOutput)
      : null,
    collageContentFit: normalizeManualCollageContentFit(value.collageContentFit),
    collageBackground: value.collageBackground
      ? normalizeRgbaHexColor(value.collageBackground) || "#FFFFFFFF"
      : null,
    collagePadding: normalizeManualPixelPadding(value.collagePadding),
  };
}

function normalizeManualRenderStyleSet(value = {}) {
  return {
    default: normalizeManualRenderStyle(value.default),
    new: value.new ? normalizeManualRenderStyle(value.new) : null,
    old: value.old ? normalizeManualRenderStyle(value.old) : null,
    enactmentBase: value.enactmentBase
      ? normalizeManualRenderStyle(value.enactmentBase)
      : null,
    enactmentMoving: value.enactmentMoving
      ? normalizeManualRenderStyle(value.enactmentMoving)
      : null,
  };
}

function defaultManualRenderOutput(value = null, type = "pixel") {
  if (value) {
    return normalizeManualRenderOutput(value);
  }
  if (type === "physical") {
    return normalizeManualRenderOutput({
      type: "physical",
      size: {
        width: sceneDistance("210"),
        height: sceneDistance("297"),
      },
      resolutionDpi: "300",
      padding: zeroManualPhysicalPadding(),
    });
  }
  return normalizeManualRenderOutput({
    type: "pixel",
    size: { widthPx: "640", heightPx: "480" },
    padding: zeroManualPixelPadding(),
  });
}

function normalizeManualRenderOutput(value = {}) {
  value ||= {};
  const type = value.type === "physical" ? "physical" : "pixel";
  if (type === "physical") {
    return {
      type,
      size: {
        width: normalizeSceneDistance(value.size?.width, sceneDistance("210")),
        height: normalizeSceneDistance(value.size?.height, sceneDistance("297")),
      },
      resolutionDpi: String(value.resolutionDpi ?? "300"),
      padding: normalizeManualPhysicalPadding(value.padding),
    };
  }
  return {
    type,
    size: {
      widthPx: String(value.size?.widthPx ?? "640"),
      heightPx: String(value.size?.heightPx ?? "480"),
    },
    padding: normalizeManualPixelPadding(value.padding),
  };
}

function normalizeManualCountLabel(value = {}) {
  return {
    mode: value.mode === "always" ? "always" : "only-multiple",
    style: normalizeManualTextStyle(value.style),
    placement: normalizeManualTextPlacement(value.placement),
  };
}

function defaultManualCountLabel(styleOverrides = {}) {
  return normalizeManualCountLabel({
    mode: "only-multiple",
    style: {
      color: styleOverrides.color || "#000000FF",
      fontSizePx: styleOverrides.fontSizePx || "24",
      font: defaultManualFont("default"),
    },
    placement: {
      anchor: "bottom-right",
      offsetXPx: styleOverrides.offsetXPx || "-12",
      offsetYPx: styleOverrides.offsetYPx || "-10",
    },
  });
}

function defaultManualAdditionSymbol() {
  return normalizeManualAdditionSymbol({});
}

function manualPhysicalPaddingFromYaml(value = {}) {
  return normalizeManualPhysicalPadding({
    top: normalizeSceneDistance(value?.top, sceneDistance("0")),
    right: normalizeSceneDistance(value?.right, sceneDistance("0")),
    bottom: normalizeSceneDistance(value?.bottom, sceneDistance("0")),
    left: normalizeSceneDistance(value?.left, sceneDistance("0")),
  });
}

function defaultManualRenderStyle() {
  return normalizeManualRenderStyle({
    emphasis: { type: "normal" },
    edgeStyle: null,
  });
}

function normalizeManualRenderStyle(value = {}) {
  value ||= {};
  return {
    emphasis: normalizeManualEmphasis(value.emphasis),
    edgeStyle: value.edgeStyle ? normalizedSceneEdgeStyleDraft(value.edgeStyle) : null,
  };
}

function defaultManualEdgeStyle() {
  return normalizedSceneEdgeStyleDraft({
    shadingType: "relative",
    lightnessDelta: "-0.25",
  });
}

function parseSimpleYamlDocument(content) {
  const lines = content
    .replaceAll("\r\n", "\n")
    .split("\n")
    .map((line) => {
      const clean = stripYamlInlineComment(line);
      return {
        indent: clean.match(/^\s*/)?.[0].length || 0,
        text: clean.trim(),
      };
    })
    .filter((line) => line.text && !line.text.startsWith("#"));
  if (lines.length === 0) {
    return {};
  }
  return parseSimpleYamlBlock(lines, 0, lines[0].indent).value || {};
}

function parseSimpleYamlBlock(lines, index, indent) {
  if (index >= lines.length) {
    return { value: {}, index };
  }
  if (lines[index].indent < indent) {
    return { value: {}, index };
  }
  if (lines[index].text.startsWith("- ")) {
    return parseSimpleYamlList(lines, index, indent);
  }
  return parseSimpleYamlMap(lines, index, indent);
}

function parseSimpleYamlMap(lines, index, indent) {
  const result = {};
  let cursor = index;
  while (cursor < lines.length) {
    const line = lines[cursor];
    if (line.indent < indent) {
      break;
    }
    if (line.indent !== indent || line.text.startsWith("- ")) {
      break;
    }
    const match = line.text.match(/^([^:]+):\s*(.*?)\s*$/);
    if (!match) {
      cursor += 1;
      continue;
    }
    const [, key, rawValue] = match;
    if (rawValue) {
      result[key] = parseSimpleYamlScalar(rawValue);
      cursor += 1;
      continue;
    }
    const next = lines[cursor + 1];
    if (
      next &&
      (next.indent > indent ||
        (next.indent === indent && next.text.startsWith("- ")))
    ) {
      const parsed = parseSimpleYamlBlock(lines, cursor + 1, next.indent);
      result[key] = parsed.value;
      cursor = parsed.index;
    } else {
      result[key] = {};
      cursor += 1;
    }
  }
  return { value: result, index: cursor };
}

function parseSimpleYamlList(lines, index, indent) {
  const result = [];
  let cursor = index;
  while (cursor < lines.length) {
    const line = lines[cursor];
    if (line.indent < indent) {
      break;
    }
    if (line.indent !== indent || !line.text.startsWith("- ")) {
      break;
    }
    const rest = line.text.slice(2).trim();
    if (!rest) {
      const next = lines[cursor + 1];
      if (next && next.indent > indent) {
        const parsed = parseSimpleYamlBlock(lines, cursor + 1, next.indent);
        result.push(parsed.value);
        cursor = parsed.index;
      } else {
        result.push(null);
        cursor += 1;
      }
      continue;
    }
    const fieldMatch = rest.match(/^([^:]+):\s*(.*?)\s*$/);
    if (fieldMatch) {
      const item = {};
      const [, key, rawValue] = fieldMatch;
      cursor += 1;
      const next = lines[cursor];
      if (!rawValue && next && next.indent > indent + 2) {
        const parsed = parseSimpleYamlBlock(lines, cursor, next.indent);
        item[key] = parsed.value;
        cursor = parsed.index;
        const rest = lines[cursor];
        if (rest && rest.indent > indent) {
          const restParsed = parseSimpleYamlBlock(lines, cursor, rest.indent);
          Object.assign(item, restParsed.value);
          cursor = restParsed.index;
        }
      } else {
        item[key] = rawValue ? parseSimpleYamlScalar(rawValue) : {};
      }
      const rest = lines[cursor];
      if (rest && rest.indent > indent) {
        const parsed = parseSimpleYamlBlock(lines, cursor, rest.indent);
        Object.assign(item, parsed.value);
        cursor = parsed.index;
      }
      result.push(item);
      continue;
    }
    result.push(parseSimpleYamlScalar(rest));
    cursor += 1;
  }
  return { value: result, index: cursor };
}

function parseSimpleYamlScalar(rawValue) {
  const value = stripYamlInlineComment(rawValue).trim();
  if (value === "[]") {
    return [];
  }
  if (value === "null" || value === "~") {
    return null;
  }
  if (value === "true") {
    return true;
  }
  if (value === "false") {
    return false;
  }
  if (value.startsWith("{") && value.endsWith("}")) {
    return parseSimpleYamlFlowMap(value);
  }
  return parseYamlScalar(value);
}

function parseSimpleYamlFlowMap(rawValue) {
  const body = rawValue.slice(1, -1).trim();
  if (!body) {
    return {};
  }
  const result = {};
  for (const part of splitSimpleYamlFlowParts(body)) {
    const match = part.match(/^([^:]+):\s*(.*?)\s*$/);
    if (match) {
      result[match[1].trim()] = parseSimpleYamlScalar(match[2]);
    }
  }
  return result;
}

function parseTransformationSteps(blockLines) {
  const steps = [];
  let current = null;
  let section = null;
  const hasEmptySteps = blockLines.some((line) =>
    /^\s*steps:\s*\[\]\s*$/.test(stripYamlInlineComment(line)),
  );
  for (const line of blockLines) {
    const trimmed = stripYamlInlineComment(line).trim();
    if (!trimmed || trimmed === "steps:" || trimmed === "steps: []") {
      continue;
    }
    const stepMatch = trimmed.match(/^-\s+type:\s*(.*?)\s*$/);
    if (stepMatch) {
      current = defaultTransformationStep(parseYamlScalar(stepMatch[1]));
      steps.push(current);
      section = null;
      continue;
    }
    if (!current) {
      continue;
    }
    const fieldMatch = trimmed.match(/^([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$/);
    if (!fieldMatch) {
      continue;
    }
    const [, key, rawValue] = fieldMatch;
    if (!rawValue) {
      if (key === "vector" && current.type === "translation") {
        section = "translation-vector";
      } else if (key === "origin") {
        section = "axis-origin";
      } else if (
        (key === "vector" || key === "direction") &&
        current.type === "rotation"
      ) {
        section = "axis-direction";
      } else if (key === "axis") {
        section = "axis";
      }
      continue;
    }
    const value = parseYamlScalar(rawValue);
    if (current.type === "translation" && ["dx", "dy", "dz"].includes(key)) {
      current.vector[key] = value;
      continue;
    }
    if (current.type === "rotation") {
      if (key === "angle") {
        current.angle = value;
      } else if (section === "axis-origin" && ["x", "y", "z"].includes(key)) {
        current.axis.origin[key] = value;
      } else if (
        section === "axis-direction" &&
        ["dx", "dy", "dz"].includes(key)
      ) {
        current.axis.direction[key] = value;
      }
    }
  }
  return steps.length > 0 || hasEmptySteps ? steps : [];
}

function serializeTransformationBlock(draft, key = "transformation", indent = 0) {
  const steps = normalizedTransformationSteps(draft.steps || []);
  const baseIndent = " ".repeat(indent);
  const stepIndent = " ".repeat(indent + 2);
  const fieldIndent = " ".repeat(indent + 4);
  const valueIndent = " ".repeat(indent + 6);
  const nestedValueIndent = " ".repeat(indent + 8);
  if (steps.length === 0) {
    return [`${baseIndent}${key}:`, `${stepIndent}steps: []`];
  }
  const lines = [`${baseIndent}${key}:`, `${stepIndent}steps:`];
  for (const step of steps) {
    lines.push(`${stepIndent}- type: ${formatYamlScalar(step.type)}`);
    if (step.type === "translation") {
      lines.push(`${fieldIndent}vector:`);
      lines.push(`${valueIndent}dx: ${formatYamlFormulaScalar(step.vector.dx)}`);
      lines.push(`${valueIndent}dy: ${formatYamlFormulaScalar(step.vector.dy)}`);
      lines.push(`${valueIndent}dz: ${formatYamlFormulaScalar(step.vector.dz)}`);
    } else if (step.type === "rotation") {
      lines.push(`${fieldIndent}axis:`);
      lines.push(`${valueIndent}origin:`);
      lines.push(`${nestedValueIndent}x: ${formatYamlFormulaScalar(step.axis.origin.x)}`);
      lines.push(`${nestedValueIndent}y: ${formatYamlFormulaScalar(step.axis.origin.y)}`);
      lines.push(`${nestedValueIndent}z: ${formatYamlFormulaScalar(step.axis.origin.z)}`);
      lines.push(`${valueIndent}vector:`);
      lines.push(`${nestedValueIndent}dx: ${formatYamlFormulaScalar(step.axis.direction.dx)}`);
      lines.push(`${nestedValueIndent}dy: ${formatYamlFormulaScalar(step.axis.direction.dy)}`);
      lines.push(`${nestedValueIndent}dz: ${formatYamlFormulaScalar(step.axis.direction.dz)}`);
      lines.push(`${fieldIndent}angle: ${formatYamlFormulaScalar(step.angle)}`);
    }
  }
  return lines;
}

function parseBrickGeometrySource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  const result = {
    filename: null,
    bevel_radius_mm: parseSimpleYamlDocument(content).bevel_radius_mm,
    print_direction: parseSimpleYamlDocument(content).print_direction,
    offsetSteps: null,
    connections: null,
  };
  for (const line of lines) {
    const match = line.match(/^filename:\s*(.*?)\s*$/);
    if (match) {
      result.filename = parseYamlScalar(match[1]);
      break;
    }
  }
  const offsetBlock = rootYamlBlock(lines, "offset");
  if (offsetBlock) {
    result.offsetSteps = parseTransformationSteps(
      lines.slice(offsetBlock.start + 1, offsetBlock.end),
    );
  }
  const connectionsBlock = rootYamlBlock(lines, "connections");
  if (connectionsBlock) {
    result.connections = parseBrickGeometryConnections(
      lines.slice(connectionsBlock.start + 1, connectionsBlock.end),
    );
  }
  return result;
}

function parseBrickGeometryConnections(lines) {
  if (lines.some((line) => /^\s*\[\]\s*$/.test(stripYamlInlineComment(line)))) {
    return [];
  }
  const connections = [];
  let current = null;
  let offsetLines = [];
  const finishCurrent = () => {
    if (!current) {
      return;
    }
    current.offsetSteps = parseTransformationSteps(offsetLines);
    connections.push(current);
  };
  for (const line of lines) {
    const trimmed = stripYamlInlineComment(line).trim();
    if (!trimmed) {
      continue;
    }
    const itemMatch = trimmed.match(/^-\s+name:\s*(.*?)\s*$/);
    if (itemMatch) {
      finishCurrent();
      current = defaultBrickGeometryConnection(
        "",
        parseYamlScalar(itemMatch[1]),
      );
      offsetLines = [];
      continue;
    }
    if (!current) {
      continue;
    }
    const portMatch = trimmed.match(/^connection_port_id:\s*(.*?)\s*$/);
    if (portMatch) {
      current.connectionPortId = parseYamlScalar(portMatch[1]);
      continue;
    }
    if (trimmed === "offset:" || trimmed === "offset: []") {
      continue;
    }
    if (countLeadingSpaces(line) >= 2) {
      offsetLines.push(line);
    }
  }
  finishCurrent();
  return connections;
}

function normalizedBrickGeometryDraft(draft) {
  return {
    filename: draft.filename || "",
    bevel_radius_mm: draft.bevel_radius_mm == null ? null : Number(draft.bevel_radius_mm),
    print_direction: draft.print_direction ? Object.fromEntries(
      ["dx", "dy", "dz"].map(key => [key, String(draft.print_direction[key] ?? "0")]),
    ) : null,
    offsetSteps: normalizedTransformationSteps(draft.offsetSteps || []),
    connections: (draft.connections || []).map((connection) =>
      normalizeBrickGeometryConnection(connection),
    ),
  };
}

function defaultBrickGeometryConnection(connectionPortId = "", name = "") {
  return normalizeBrickGeometryConnection({
    name: name || connectionPortId || "",
    connectionPortId,
    offsetSteps: [],
  });
}

function brickGeometrySourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const normalized = normalizedBrickGeometryDraft(draft);
  replaceOrInsertRootScalar(lines, "filename", normalized.filename, "id");
  if (normalized.bevel_radius_mm == null) {
    removeRootYamlNode(lines, "bevel_radius_mm");
  } else {
    replaceOrInsertRootBlock(lines, "bevel_radius_mm", [
      `bevel_radius_mm: ${normalized.bevel_radius_mm}`,
    ], "filename");
  }
  if (normalized.print_direction) {
    replaceOrInsertRootBlock(lines, "print_direction", [
      "print_direction:",
      ...Object.entries(normalized.print_direction).map(([key, value]) => `  ${key}: ${formatYamlFormulaScalar(value)}`),
    ], "filename");
  } else {
    removeRootYamlNode(lines, "print_direction");
  }
  replaceOrInsertRootBlock(
    lines,
    "offset",
    serializeTransformationBlock({ steps: normalized.offsetSteps }, "offset"),
    "filename",
  );
  replaceOrInsertRootBlock(
    lines,
    "connections",
    serializeBrickGeometryConnections(normalized.connections),
    "offset",
  );
  return `${lines.join("\n")}\n`;
}

function serializeBrickGeometryConnections(connections) {
  if (!connections || connections.length === 0) {
    return ["connections: []"];
  }
  const lines = ["connections:"];
  for (const connection of connections) {
    lines.push(`- name: ${formatYamlScalar(connection.name)}`);
    lines.push(
      ...serializeTransformationBlock(
        { steps: connection.offsetSteps || [] },
        "offset",
        2,
      ),
    );
    lines.push(
      `  connection_port_id: ${formatYamlScalar(connection.connectionPortId)}`,
    );
  }
  return lines;
}

function materializedBrickDraft(tab) {
  const pending = pendingStructuredDraft(tab, "materialized-brick");
  if (pending) {
    return normalizedMaterializedBrickDraft(pending);
  }
  return materializedBrickFallbackDraft(tab);
}

function parseMaterializedBrickSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  const result = {
    geometryId: null,
    materializationType: null,
    materials: null,
  };
  for (const line of lines) {
    const geometryMatch = line.match(/^geometry_id:\s*(.*?)\s*$/);
    if (geometryMatch) {
      result.geometryId = parseYamlScalar(geometryMatch[1]);
      break;
    }
  }
  const block = rootYamlBlock(lines, "materialization");
  if (!block) {
    return result;
  }
  const blockLines = lines.slice(block.start + 1, block.end);
  for (const line of blockLines) {
    const typeMatch = line.match(/^\s{2}type:\s*(.*?)\s*$/);
    if (typeMatch) {
      result.materializationType = parseYamlScalar(typeMatch[1]);
      break;
    }
  }
  if (result.materializationType === "multi") {
    result.materials = parseMultiMaterialLines(blockLines);
  } else {
    result.materializationType ||= "single";
    const materialLine = blockLines.find((line) =>
      /^\s{2}material_id:\s*/.test(line),
    );
    const materialId = materialLine
      ? parseYamlScalar(materialLine.replace(/^\s{2}material_id:\s*/, ""))
      : "";
    result.materials = [{ partId: null, materialId }];
  }
  return result;
}

function replaceOrInsertRootScalarAfterAny(lines, key, value, afterKeys) {
  replaceOrInsertRootScalarWithFormatterAfterAny(
    lines,
    key,
    value,
    afterKeys,
    formatYamlScalar,
  );
}

function normalizedScenePresetDraft(draft) {
  return {
    cameraPresetId: draft.cameraPresetId || "",
    lightingPresetId: draft.lightingPresetId || "",
    previewRendererPresetId: draft.previewRendererPresetId || "",
    exportRendererPresetId: draft.exportRendererPresetId || "",
    environment: normalizedSceneEnvironmentDraft(draft.environment),
    edgeStyle: normalizedSceneEdgeStyleDraft(draft.edgeStyle),
  };
}

function normalizedSceneEdgeStyleDraft(edgeStyle = {}) {
  const shadingType = normalizeSceneEdgeShadingType(edgeStyle.shadingType);
  return {
    shadingType,
    fixedColor: normalizeRgbHexColor(edgeStyle.fixedColor) || "#000000",
    fixedOpacity: normalizeMaterialOpacity(edgeStyle.fixedOpacity),
    lightnessDelta: String(edgeStyle.lightnessDelta ?? "-0.25"),
    creaseAngleDegrees: String(edgeStyle.creaseAngleDegrees ?? "30"),
    includeBoundaryEdges: edgeStyle.includeBoundaryEdges !== false,
    surfaceOffsetMm: String(edgeStyle.surfaceOffsetMm ?? "0.03"),
    widthMm: nullableTextValue(edgeStyle.widthMm),
  };
}

function cloneScenePresetDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedScenePresetDraft(draft)));
}

function sceneEnvironmentDraftFromDetail(environment) {
  return normalizedSceneEnvironmentDraft({
    shadowsEnabled: environment?.shadows?.enabled ?? false,
    floorEnabled: environment?.floor?.enabled ?? false,
    floorOffsetZ: sceneDistanceFromDetail(environment?.floor?.offset_z, sceneDistance("0")),
    floorPadding: sceneDistanceFromDetail(environment?.floor?.padding, sceneDistance("40")),
  });
}

function sceneEdgeStyleDraftFromDetail(edgeStyle) {
  const shading = edgeStyle?.shading || {};
  const split = splitRgbaHexColor(shading.color || "#000000FF");
  return normalizedSceneEdgeStyleDraft({
    shadingType: normalizeSceneEdgeShadingType(shading.type),
    fixedColor: split.rgb,
    fixedOpacity: split.opacity,
    lightnessDelta: shading.lightness_delta ?? "-0.25",
    creaseAngleDegrees: edgeStyle?.crease_angle_degrees ?? "30",
    includeBoundaryEdges: edgeStyle?.include_boundary_edges ?? true,
    surfaceOffsetMm: edgeStyle?.surface_offset_mm ?? "0.03",
    widthMm: edgeStyle?.width_mm ?? null,
  });
}

function normalizedPageFormatDraft(draft = {}) {
  const defaultPadding = normalizePageFormatPadding(draft.margins?.default);
  const odd = draft.margins?.odd ? normalizePageFormatPadding(draft.margins.odd) : null;
  const even = draft.margins?.even
    ? normalizePageFormatPadding(draft.margins.even)
    : null;
  return {
    description: draft.description ?? null,
    pageSize: {
      width: normalizePageFormatDistance(draft.pageSize?.width, pageFormatDistance("210")),
      height: normalizePageFormatDistance(draft.pageSize?.height, pageFormatDistance("297")),
    },
    resolutionDpi: normalizePageFormatDpi(draft.resolutionDpi),
    margins: {
      default: defaultPadding,
      odd,
      even,
    },
    bleed: normalizePageFormatPadding(draft.bleed),
    safeArea: normalizePageFormatPadding(draft.safeArea),
  };
}

function normalizePageFormatPadding(padding) {
  const fallback = zeroPageFormatPadding();
  return {
    top: normalizePageFormatDistance(padding?.top, fallback.top),
    right: normalizePageFormatDistance(padding?.right, fallback.right),
    bottom: normalizePageFormatDistance(padding?.bottom, fallback.bottom),
    left: normalizePageFormatDistance(padding?.left, fallback.left),
  };
}

function pageFormatSourceObject(draft) {
  const normalized = normalizedPageFormatDraft(draft);
  return {
    description: normalized.description,
    page_size: {
      width: normalized.pageSize.width,
      height: normalized.pageSize.height,
    },
    resolution: { dpi: positiveIntegerValue(normalized.resolutionDpi, 300) },
    margins: {
      default: pageFormatPaddingSourceObject(normalized.margins.default),
      odd: normalized.margins.odd
        ? pageFormatPaddingSourceObject(normalized.margins.odd)
        : null,
      even: normalized.margins.even
        ? pageFormatPaddingSourceObject(normalized.margins.even)
        : null,
    },
    bleed: pageFormatPaddingSourceObject(normalized.bleed),
    safe_area: pageFormatPaddingSourceObject(normalized.safeArea),
  };
}

function pageFormatPaddingSourceObject(padding) {
  const normalized = normalizePageFormatPadding(padding);
  return {
    top: normalized.top,
    right: normalized.right,
    bottom: normalized.bottom,
    left: normalized.left,
  };
}

function assetReferenceDetail(tab, assetType, assetId) {
  const preferredOwner = tab.asset?.owner_id || tab.asset?.library_id || null;
  const asset = assetId
    ? findKnownAssetByTypeAndId(assetType, assetId, preferredOwner)
    : null;
  if (!assetId) {
    return { resolved: false, asset_type: assetType, asset_id: "" };
  }
  if (!asset) {
    return {
      resolved: false,
      asset_type: assetType,
      asset_id: assetId,
      title: assetId,
    };
  }
  return {
    resolved: true,
    asset_ref: asset.asset_ref,
    owner_type: asset.owner_type,
    owner_id: asset.owner_id,
    library_id: asset.library_id,
    project_id: asset.project_id,
    asset_type: asset.asset_type,
    asset_id: asset.asset_id,
    source_filename: asset.source_filename || null,
    title: asset.asset_id,
  };
}

function resetBamsStepInspection(tab) {
  if (editorMode(tab) !== "bams-script") {
    return;
  }
  clearBamsStepAutoRefresh(tab);
  tab.companionState ||= {};
  tab.companionState.bamsInspectionRequestId = `reset:${Date.now()}:${Math.random()}`;
  delete tab.companionState.bamsInspection;
  tab.companionState.bamsStepsOpen = {};
  resetBamsStepPreviewQueue();
}

function portPreviewMatchingColor(tab) {
  const preview = portPreviewState(tab);
  if (preview.matchingColorTouched && normalizeHexColor(preview.matchingColor)) {
    return normalizeHexColor(preview.matchingColor);
  }
  const defaultColor = complementaryHexColor(brickGeometryPreviewColor());
  preview.matchingColor = defaultColor;
  return defaultColor;
}

function complementaryHexColor(hex) {
  const normalized = normalizeHexColor(hex) || defaultBrickGeometryPreviewColor;
  const red = Number.parseInt(normalized.slice(1, 3), 16) / 255;
  const green = Number.parseInt(normalized.slice(3, 5), 16) / 255;
  const blue = Number.parseInt(normalized.slice(5, 7), 16) / 255;
  const hsl = rgbToHsl(red, green, blue);
  return hslToHex((hsl.h + 0.5) % 1, hsl.s, hsl.l);
}

function portPreviewSelectedMatches(tab) {
  const preview = portPreviewState(tab);
  if (!portPreviewOptionsAreCurrent(tab, preview)) {
    return [];
  }
  const groups = preview.options?.groups || [];
  const selectedPorts = selectedPortMap(tab);
  const matches = [];
  for (const group of groups) {
    const selection = portPreviewSelectionForGroup(tab, group);
    if (!selection.geometryId || !selection.connectionName) {
      continue;
    }
    for (const connection of group.target_connections || []) {
      if (!portPreviewConnectionSelected(selectedPorts, portPreviewConnectionKey(connection))) {
        continue;
      }
      matches.push({
        target_connection_name: connection.name,
        matching_brick_geometry_id: selection.geometryId,
        matching_connection_name: selection.connectionName,
      });
    }
  }
  return matches;
}

function cleanupClosedTab(tab) {
  tab.companionState?.rendererRequest?.abort();
  for (const job of state.bamsStepPreviewJobs) {
    if (job.tabId === tab.tabId) job.controller.abort();
  }
  state.bamsStepPreviewQueue = state.bamsStepPreviewQueue.filter((job) => {
    if (job.tabId !== tab.tabId) return true;
    for (const key of job.keys) state.bamsStepPreviewQueuedKeys.delete(key);
    return false;
  });
  for (const key of Object.keys(state.bamsStepPreviewStates)) {
    if (key.startsWith(tab.tabId + ":")) delete state.bamsStepPreviewStates[key];
  }
  clearBamsStepAutoRefresh(tab);
  clearEditorPreviewAutoRefresh(tab);
  if (isTagCloudTab(tab)) {
    clearTagCloudLayoutObserver();
  }
}

export { applyAssetTagState, assetCardPreviewDimensions, assetReferenceDetail, browserItemKey, cleanupClosedTab, cloneMaterialDraft, cloneScenePresetDraft, defaultBrickGeometryConnection, defaultManualAdditionSymbol, defaultManualCountLabel, defaultManualEdgeStyle, defaultManualRenderOutput, defaultManualRenderStyle, defaultManualScenePresetId, defaultPrimaryViewForTab, dirtyCategories, findKnownAsset, findKnownAssetByTypeAndId, knownAssets, knownAssetsOfType, loadAssetAnnotations, makeSourceTab, manualCountLabelFromYaml, manualRenderOutputFromYaml, manualTextStyleFromYaml, materialDraft, materializedBrickDraft, normalizeManualBufferPresentation, normalizeManualCountLabel, normalizeManualRenderOutput, normalizeManualRenderStyle, normalizeManualRenderStyleSet, normalizeManualSubassembly, normalizePageFormatPadding, normalizeVideoBufferPopupDraft, normalizeVideoCameraDraft, normalizeVideoConnectionStylesDraft, normalizeVideoLayerDraft, normalizeVideoOverlayTextDraft, normalizeVideoSubassemblyRotationDraft, normalizedBrickGeometryDraft, normalizedPageFormatDraft, normalizedSceneEdgeStyleDraft, normalizedScenePresetDraft, pageFormatSourceObject, parseSimpleYamlDocument, parseTransformationSteps, portPreviewMatchingColor, portPreviewSelectedMatches, previewAvailableForTab, previewCapabilityForTab, previewElementAsset, previewViewStateForTab, renderManualOptionalRgbaColorEditor, renderManualOutputBoxBox, renderManualRgbaColorEditor, renderMaterialPreviewSummary, renderSceneEdgeCommonFieldsForManual, renderSceneOpacityEditor, renderStructureContextMenu, renderedEditorPreviewSupportedForTab, resetBamsStepInspection, sceneEdgeStyleDraftFromDetail, sceneEnvironmentDraftFromDetail, serializeMaterialVendorInfoBlock, serializeSimpleYamlDocument, serializeTransformationBlock, syncSelectionToActiveTab, syncTabDirty, videoBufferPopupFromYaml, videoCameraFromYaml, videoConnectionStylesFromYaml, videoExportProfileSourceObject, videoFrameRelativeTextStyleFromYaml, videoSubassemblyRotationFromYaml, videoTransitionAnimationFromYaml };
