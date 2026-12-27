import { applySpeckTexture } from "./material-specks.js";
import { loadJson } from "./api.ts";
import { defaultAssetPreviewHeight, defaultBrickGeometryPreviewColor, editorModeRegistry, elements, mainPanelModeStorageKey, minAssetPreviewHeight, previewViewPitchLimit, previewViewSupportedAssetTypes, state, structuredEditorAssetTypes, treeExpansionStorageKey } from "./state.js";

function normalizeAssetRef(ref) {
  if (ref?.owner && ref.kind && ref.id) {
    return ref;
  }
  if (ref?.library_id && ref.asset_type && ref.asset_id) {
    return {
      owner: { type: "library", id: ref.library_id },
      kind: ref.asset_type,
      id: ref.asset_id,
    };
  }
  return ref;
}

function assetFromRef(assetRef, fallback = {}) {
  const normalizedRef = normalizeAssetRef(assetRef);
  const owner = normalizedRef.owner || {};
  return {
    ...fallback,
    asset_ref: normalizedRef,
    owner_type: owner.type,
    owner_id: owner.id,
    library_id: owner.type === "library" ? owner.id : null,
    project_id: owner.type === "project" ? owner.id : null,
    asset_type: normalizedRef.kind,
    asset_id: normalizedRef.id,
    source_filename: fallback.source_filename || fallback.sourceFilename || null,
    source_location: fallback.source_location || fallback.sourceLocation || null,
    structural_parent: fallback.structural_parent || fallback.structuralParent || null,
    capabilities: fallback.capabilities || null,
    tags: fallback.tags || [],
  };
}

function assetRefKey(assetRef) {
  const ref = normalizeAssetRef(assetRef);
  return `${ref.owner.type}:${ref.owner.id}:${ref.kind}:${ref.id}`;
}

function assetRefQuery(assetRef) {
  const ref = normalizeAssetRef(assetRef);
  return {
    owner_type: ref.owner.type,
    owner_id: ref.owner.id,
    kind: ref.kind,
    id: ref.id,
  };
}

function isBrowserAsset(item) {
  return item?.item_type === "asset" || Boolean(item?.asset_ref);
}

function nextSourceDraftSequence(tab) {
  tab.sourceDraftSequence = (tab.sourceDraftSequence || 0) + 1;
  return tab.sourceDraftSequence;
}

function cloneStructuredDraft(draft) {
  if (draft === null || draft === undefined) {
    return null;
  }
  return JSON.parse(JSON.stringify(draft));
}

function pendingStructuredDraft(tab, key) {
  return tab.companionState?.structuredDrafts?.[key] || null;
}

export function clearStructuredDraftCaches(tab) {
  if (!tab.companionState) {
    return;
  }
  delete tab.companionState.documentDraft;
  delete tab.companionState.brickGeometryDraft;
  delete tab.companionState.videoExportProfileDraft;
  delete tab.companionState.manualAnimationStyleDraft;
  delete tab.companionState.videoDraft;
}

function clearPendingStructuredDraft(tab, key = null) {
  if (!tab.companionState?.structuredDrafts) {
    return;
  }
  if (key) {
    delete tab.companionState.structuredDrafts[key];
    if (Object.keys(tab.companionState.structuredDrafts).length === 0) {
      delete tab.companionState.structuredDrafts;
    }
    return;
  }
  delete tab.companionState.structuredDrafts;
}

function text(value) {
  return value === null || value === undefined || value === "" ? "-" : String(value);
}

function titleCase(value) {
  return value.replaceAll("-", " ").replace(/\b\w/g, (match) => match.toUpperCase());
}

function makeElement(tagName, options = {}) {
  const element = document.createElement(tagName);
  if (options.className) {
    element.className = options.className;
  }
  if (options.text !== undefined) {
    element.textContent = options.text;
  }
  return element;
}

function setMainPanelMode(mode) {
  const modes = {
    overview: [elements.overviewTab, elements.overviewPanel],
    structure: [elements.structureTab, elements.structurePanel],
    assets: [elements.assetsTab, elements.assetsPanel],
    stashes: [document.querySelector("#stashes-tab"), document.querySelector("#stashes-panel")],
    models: [document.querySelector("#models-tab"), document.querySelector("#models-panel")],
    operations: [elements.operationsTab, elements.operationsPanel],
    settings: [elements.settingsTab, elements.settingsPanel],
  };
  for (const [name, [tab, panel]] of Object.entries(modes)) {
    const active = name === mode;
    tab.classList.toggle("active", active);
    panel.classList.toggle("active", active);
  }
  localStorage.setItem(mainPanelModeStorageKey, mode);
}

function assetFromTreeNode(node) {
  if (!node.asset_ref) {
    return null;
  }
  return assetFromRef(node.asset_ref, {
    source_filename: node.source_filename,
    source_location: node.source_location,
    structural_parent: node.structural_parent,
    capabilities: node.capabilities,
    tags: node.tags || [],
  });
}

function closeStructureContextMenu() {
  state.structureContextMenu = null;
  closeStructureContextMenuElement();
}

function closeStructureContextMenuElement() {
  if (state.structureContextMenuElement) {
    state.structureContextMenuElement.remove();
    state.structureContextMenuElement = null;
  }
}

function brickGeometryPreviewColor() {
  return (
    normalizeHexColor(elements.brickGeometryPreviewColor.value) ||
    defaultBrickGeometryPreviewColor
  );
}

function normalizeHexColor(value) {
  if (typeof value !== "string") {
    return null;
  }
  const match = /^#([0-9a-fA-F]{6})$/.exec(value.trim());
  return match ? `#${match[1].toUpperCase()}` : null;
}

function normalizeRgbHexColor(value) {
  if (typeof value !== "string") {
    return null;
  }
  const match = /^#([0-9a-fA-F]{6})(?:[0-9a-fA-F]{2})?$/.exec(value.trim());
  return match ? `#${match[1].toUpperCase()}` : null;
}

function saveTreeExpansion() {
  localStorage.setItem(treeExpansionStorageKey, JSON.stringify(state.treeExpansion));
}

function materialPreviewDisplayHex(hex) {
  const normalizedHex = typeof hex === "string" ? hex.trim() : "";
  const match = normalizedHex.match(/^#?([0-9a-fA-F]{6})$/);
  if (!match) {
    return normalizedHex || "-";
  }
  return `#${match[1].toUpperCase()}`;
}

function materialPreviewFillColor(hex, opacity) {
  const normalizedHex = typeof hex === "string" ? hex.trim() : "";
  const match = normalizedHex.match(/^#?([0-9a-fA-F]{6})$/);
  const safeOpacity = Number.isFinite(opacity)
    ? Math.max(0, Math.min(1, opacity))
    : 1;
  if (!match) {
    return `rgba(0, 0, 0, ${safeOpacity})`;
  }
  const value = match[1];
  const red = parseInt(value.slice(0, 2), 16);
  const green = parseInt(value.slice(2, 4), 16);
  const blue = parseInt(value.slice(4, 6), 16);
  return `rgba(${red}, ${green}, ${blue}, ${safeOpacity})`;
}

function configuredAssetPreviewHeight() {
  return Math.max(
    minAssetPreviewHeight,
    Number.parseInt(elements.assetPreviewHeight.value, 10) ||
      defaultAssetPreviewHeight,
  );
}

function previewRenderScale() {
  const selected = elements.previewRenderScale.value || "auto";
  if (selected === "1" || selected === "2") {
    return Number.parseInt(selected, 10);
  }
  return Math.min(2, Math.max(1, Math.round(window.devicePixelRatio || 1)));
}

function resetBamsStepPreviewQueue() {
  state.bamsStepPreviewGeneration += 1;
  for (const job of state.bamsStepPreviewJobs) job.controller.abort();
  state.bamsStepPreviewJobs.clear();
  state.bamsStepPreviewStates = {};
  state.bamsStepPreviewQueue = [];
  state.bamsStepPreviewQueuedKeys = new Set();
}

function previewViewModesForTab(tab) {
  if (
    tab.scope !== "asset" ||
    !previewViewSupportedAssetTypes.has(tab.asset.asset_type)
  ) {
    return [];
  }
  if (
    ["brick-geometry", "materialized-brick"].includes(tab.asset.asset_type) &&
    ["brick", "port-arrows", "ports"].includes(selectedPreviewMode(tab))
  ) {
    return ["camera", "object"];
  }
  if (["lighting-preset", "renderer-preset"].includes(tab.asset.asset_type) && selectedPreviewMode(tab) === "preview") {
    return ["camera", "object"];
  }
  if (tab.asset.asset_type === "camera-preset" && selectedPreviewMode(tab) === "preview") {
    return ["object"];
  }
  if (tab.asset.asset_type === "scene-preset" && selectedPreviewMode(tab) === "preview") {
    return ["object"];
  }
  return [];
}

function clearEditorPreviewAutoRefresh(tab) {
  clearTimeout(tab.companionState?.editorPreviewAutoRefreshTimer);
}

function normalizePreviewViewState(value = {}, defaultMode = "camera") {
  const mode =
    value?.mode === "object" || value?.mode === "camera" ? value.mode : defaultMode;
  return {
    mode,
    yaw: normalizePreviewYaw(value?.yaw ?? value?.yaw_degrees ?? 0),
    pitch: normalizePreviewPitch(value?.pitch ?? value?.pitch_degrees ?? 0),
  };
}

function normalizePreviewYaw(value) {
  const parsed = Number.parseFloat(value);
  if (!Number.isFinite(parsed)) {
    return 0;
  }
  const normalized = parsed % 360;
  if (normalized <= -180) return normalized + 360;
  return normalized > 180 ? normalized - 360 : normalized;
}

function normalizePreviewPitch(value) {
  const parsed = Number.parseFloat(value);
  if (!Number.isFinite(parsed)) {
    return 0;
  }
  return Math.max(-previewViewPitchLimit, Math.min(previewViewPitchLimit, parsed));
}

function isDefaultPreviewViewState(viewState) {
  return !viewState || (viewState.yaw === 0 && viewState.pitch === 0);
}

function isTagCloudTab(tab) {
  return tab?.scope === "tag-cloud";
}

function assetKey(asset) {
  return assetRefKey(asset.asset_ref || asset);
}

function projectFileKey(fileRef) {
  return `${fileRef.kind}:${fileRef.id}`;
}

function expandSelectedTreePath() {
  if (!state.selectedTreeNodeKey) {
    return false;
  }
  const parts = state.selectedTreeNodeKey.split("/").filter(Boolean);
  let key = "";
  let changed = false;
  for (let index = 0; index < parts.length - 1; index += 1) {
    key = `${key}/${parts[index]}`;
    changed = changed || state.treeExpansion[key] !== true;
    state.treeExpansion[key] = true;
  }
  if (changed) {
    saveTreeExpansion();
  }
  return changed;
}

function applyAssetSourceMetadata(tab, source) {
  if (tab.scope !== "asset") {
    return;
  }
  tab.sourceLocation = source.source_location || tab.sourceLocation || null;
  tab.capabilities = source.capabilities || tab.capabilities || null;
  tab.asset.source_location = tab.sourceLocation;
  tab.asset.capabilities = tab.capabilities;
  tab.asset.structural_parent =
    source.structural_parent || tab.asset.structural_parent || null;
  if (Array.isArray(source.tags)) {
    tab.asset.tags = source.tags;
  }
  if (source.data && typeof source.data === "object") {
    tab.details = {
      ...(tab.details || {}),
      asset_ref: source.asset_ref || tab.asset.asset_ref,
      asset_type: tab.asset.asset_type,
      data: source.data,
    };
    tab.detailsStatus = "Details loaded.";
  }
}

async function loadAssetContent(asset) {
  const params = new URLSearchParams(assetRefQuery(asset.asset_ref || asset));
  return loadJson(`/api/assets/content?${params.toString()}`);
}

async function loadAssetMetadata(asset) {
  const params = new URLSearchParams(assetRefQuery(asset.asset_ref || asset));
  return loadJson(`/api/assets/metadata?${params.toString()}`);
}

async function loadAssetDetails(asset) {
  const params = new URLSearchParams(assetRefQuery(asset.asset_ref || asset));
  return loadJson(`/api/assets/details?${params.toString()}`);
}

function isSourceDirty(tab) {
  return tab.content !== tab.originalContent;
}

function sourcePathDraftName(tab) {
  if (typeof tab.sourcePathRenameName !== "string") {
    tab.sourcePathRenameName =
      assetSourceLocation(tab)?.source_name || tab.sourceFilename || "";
  }
  return normalizedSourcePathName(tab.sourcePathRenameName);
}

function assetIdDraft(tab) {
  if (typeof tab.assetIdRenameName !== "string") {
    tab.assetIdRenameName = tab.asset?.asset_id || "";
  }
  return normalizedAssetId(tab.assetIdRenameName);
}

function isSourcePathDirty(tab) {
  if (tab.scope !== "asset") {
    return false;
  }
  const sourceName = assetSourceLocation(tab)?.source_name || tab.sourceFilename || "";
  return sourcePathDraftName(tab) !== normalizedSourcePathName(sourceName);
}

function isAssetIdDirty(tab) {
  return tab.scope === "asset" && assetIdDraft(tab) !== tab.asset.asset_id;
}

function resetMetadataDrafts(tab) {
  if (tab.scope !== "asset") {
    return;
  }
  tab.assetIdRenameName = tab.asset.asset_id;
  tab.sourcePathRenameName = assetSourceLocation(tab)?.source_name || tab.sourceFilename || "";
  delete tab.tagDraft;
  clearPendingStructuredDraft(tab);
}

async function loadProjectFileContent(fileRef) {
  const params = new URLSearchParams({
    kind: fileRef.kind,
    id: fileRef.id,
  });
  return loadJson(`/api/config-files/content?${params.toString()}`);
}

function normalizedSourcePathName(sourceName) {
  return String(sourceName || "").trim();
}

function editorMode(tab) {
  if (tab.scope === "stash") return "stash";
  if (isTagCloudTab(tab)) {
    return "tag-cloud";
  }
  if (tab.scope === "config-file") {
    return editorModeRegistry[tab.fileRef.kind] || "yaml";
  }
  return editorModeRegistry[tab.asset.asset_type] || "yaml";
}

function structuredEditorAvailableForAsset(asset) {
  return Boolean(asset && structuredEditorAssetTypes.has(asset.asset_type));
}

function defaultPrimaryViewForAsset(asset) {
  return structuredEditorAvailableForAsset(asset) || asset?.asset_type === "manual" ? "editor" : "source";
}

function previewModesForTab(tab) {
  if (tab.scope === "stash") return [["layout", "3D preview"], ["inventory", "Inventory"]];
  if (tab.scope !== "asset") {
    return [];
  }
  switch (tab.asset.asset_type) {
    case "brick-geometry":
      return [
        ["brick", "Brick"],
        ["port-arrows", "Ports"],
        ["ports", "Matching bricks"],
        ["materializations", "Materializations"],
        ["profile", "Profile"],
      ];
    case "materialized-brick":
      return [["brick", "Brick"], ["profile", "Profile"]];
    case "material":
      return [["material", "Material"]];
    case "transform-template":
      return [["transformation", "Transformation"]];
    case "variable":
      return [["value", "Value"]];
    case "document":
      return [
        ["pages", "Pages"],
        ["export", "Export"],
      ];
    case "video":
      return [["export", "Export"]];
    case "composition":
      return [["composition", "Preview"]];
    case "set":
      return [["inventory", "Inventory"]];
    case "camera-preset":
    case "lighting-preset":
    case "scene-preset":
    case "renderer-preset":
      return [["preview", "Preview"]];
    case "page-format":
      return [["page", "Page"]];
    default:
      return [];
  }
}

function selectedPreviewMode(tab) {
  const modes = previewModesForTab(tab);
  if (modes.length === 0) {
    return null;
  }
  const selected = tab.companionState?.previewMode;
  if (modes.some(([mode]) => mode === selected)) {
    return selected;
  }
  return modes[0][0];
}

function activeTab() {
  return state.openTabs.find((tab) => tab.tabId === state.activeTabId);
}

function clearTagCloudLayoutObserver() {
  if (state.tagCloudResizeObserver) {
    state.tagCloudResizeObserver.disconnect();
    state.tagCloudResizeObserver = null;
  }
}

function assetSourceLocation(tab) {
  return (
    tab.metadata?.source_location ||
    tab.sourceLocation ||
    tab.asset?.source_location || {
      path_kind: "file",
      source_name: tab.sourceFilename,
      source_path: tab.sourceFile,
    }
  );
}

function normalizedAssetId(value) {
  return String(value || "").trim();
}

function updateTreeAssetTags(node, assetKeyValue, tags) {
  if (!node) {
    return;
  }
  if (node.asset_ref && assetRefKey(node.asset_ref) === assetKeyValue) {
    node.tags = [...tags];
  }
  for (const child of node.children || []) {
    updateTreeAssetTags(child, assetKeyValue, tags);
  }
}

function renderManualOutputSubBox(title, fields) {
  const box = makeElement("div", { className: "manual-output-subbox" });
  box.appendChild(makeElement("h4", { text: title }));
  const fieldGrid = makeElement("div", {
    className: "manual-output-field-grid",
  });
  fieldGrid.style.setProperty("--manual-output-field-count", String(fields.length));
  const labels = makeElement("div", { className: "manual-output-label-row" });
  const controls = makeElement("div", { className: "manual-output-control-row" });
  labels.style.setProperty("--manual-output-field-count", String(fields.length));
  controls.style.setProperty("--manual-output-field-count", String(fields.length));
  for (const field of fields) {
    labels.appendChild(makeElement("span", { text: field.label }));
    controls.appendChild(field.control);
  }
  fieldGrid.appendChild(labels);
  fieldGrid.appendChild(controls);
  box.appendChild(fieldGrid);
  return box;
}

function renderManualOutputNumberControl(label, value, attributes, onInput) {
  const input = makeElement("input", { className: "structured-input manual-output-control" });
  input.type = "number";
  input.value = value ?? "";
  input.setAttribute("aria-label", label);
  for (const [name, attributeValue] of Object.entries(attributes || {})) {
    input.setAttribute(name, attributeValue);
  }
  input.addEventListener("input", () => onInput(input.value));
  return input;
}

function manualRenderOutputLengthUnit(output) {
  if (output.type !== "physical") {
    return "millimeters";
  }
  const candidates = [
    output.size?.width,
    output.size?.height,
    output.padding?.top,
    output.padding?.right,
    output.padding?.bottom,
    output.padding?.left,
  ].filter(Boolean);
  return normalizeSceneDistanceUnit(candidates[0]?.unit || "millimeters");
}

function renderManualRgbColorEditor(title, value, onChange) {
  const colorField = makeElement("label", { className: "structured-field" });
  colorField.appendChild(makeElement("span", { text: title }));
  const colorInput = makeElement("input", { className: "light-color-picker" });
  colorInput.type = "color";
  colorInput.value = normalizeRgbHexColor(value) || "#F2F2F2";
  colorInput.addEventListener("input", () => {
    onChange(
      normalizeRgbHexColor(colorInput.value) || "#F2F2F2",
      `${title} updated.`,
      { rerender: false },
    );
  });
  colorField.appendChild(colorInput);
  return colorField;
}

function renderManualEnumSelect(label, values, currentValue, onChange) {
  const field = makeElement("label", { className: "structured-field" });
  field.appendChild(makeElement("span", { text: label }));
  const select = makeElement("select", { className: "structured-select" });
  for (const value of values) {
    select.appendChild(new Option(titleCase(value.replaceAll("-", " ")), value));
  }
  select.value = currentValue;
  select.addEventListener("change", () => onChange(select.value));
  field.appendChild(select);
  return field;
}

function renderStructuredCheckbox(label, checked, onChange) {
  const field = makeElement("label", { className: "structured-checkbox-field" });
  const input = makeElement("input");
  input.type = "checkbox";
  input.checked = Boolean(checked);
  input.addEventListener("change", () => onChange(input.checked));
  field.appendChild(input);
  field.appendChild(makeElement("span", { text: label }));
  return field;
}

function renderStructuredNumberInput(label, value, attributes, onInput) {
  const field = makeElement("label", { className: "structured-field" });
  field.appendChild(makeElement("span", { text: label }));
  const input = makeElement("input", { className: "structured-input" });
  input.type = "number";
  input.value = value ?? "";
  for (const [name, attributeValue] of Object.entries(attributes || {})) {
    input.setAttribute(name, attributeValue);
  }
  input.addEventListener("input", () => onInput(input.value));
  field.appendChild(input);
  return field;
}

function parseIndentedScalarBlock(lines) {
  const fields = {};
  for (const line of lines) {
    const match = line.match(/^\s+([A-Za-z_][A-Za-z0-9_-]*):\s*(.*?)\s*$/);
    if (match) {
      fields[match[1]] = match[2];
    }
  }
  return fields;
}

function parseYamlNullableScalar(value) {
  if (value === null || value === undefined) {
    return null;
  }
  const parsed = parseYamlScalar(value);
  return parsed === "null" ? "" : parsed;
}

export function normalizeSurfaceTexture(value) {
  return {
    enabled: value.enabled ?? true,
    scale_mm: Number(value.scale_mm ?? 0.15),
    color_variation: Number(value.color_variation ?? 0.055),
    roughness_variation: Number(value.roughness_variation ?? 0.055),
    normal_strength: Number(value.normal_strength ?? 0.045),
  };
}

function normalizedMaterialDraft(draft) {
  const legacyPitch = Number(draft.transmission?.layer_height_mm);
  const layers = draft.print_layers ?? (legacyPitch > 0
    ? { enabled: Number(draft.transmission.weight) > 0, layer_height_mm: legacyPitch }
    : null);
  return {
    type: draft.type || "",
    color: normalizeRgbHexColor(draft.color) || "#FFFFFF",
    opacity: normalizeMaterialOpacity(draft.opacity),
    metallic: normalizeMaterialCoefficient(draft.metallic, 0),
    roughness: normalizeMaterialCoefficient(draft.roughness, 0.65),
    bevel_radius_mm: draft.bevel_radius_mm == null ? null : Number(draft.bevel_radius_mm),
    specular_strength: normalizeMaterialCoefficient(draft.specular_strength, 0.5),
    transmission: draft.transmission ? {
      weight: Number(draft.transmission.weight), ior: Number(draft.transmission.ior ?? 1.47),
      haze: Number(draft.transmission.haze ?? 0),
    } : null,
    print_layers: layers ? {
      enabled: layers.enabled ?? true,
      layer_height_mm: Number(layers.layer_height_mm ?? 0.2),
      strength: Number(layers.strength ?? 0.12),
      direction: layers.direction ?? { dx: 0, dy: 0, dz: 1 },
    } : null,
    surface_texture: draft.surface_texture ? normalizeSurfaceTexture(draft.surface_texture) : null,
    specks: (draft.specks || []).map(({ color, size, coverage }) => ({
      color: normalizeRgbHexColor(color) || "#FFFFFF",
      size: Number(size),
      coverage: Number(coverage),
    })),
    vendorInfo: {
      vendorName: draft.vendorInfo?.vendorName || "",
      vendorMaterialId: draft.vendorInfo?.vendorMaterialId || "",
      vendorMaterialName: draft.vendorInfo?.vendorMaterialName || "",
    },
  };
}

function normalizeMaterialOpacity(value) {
  const parsed = Number.parseFloat(String(value ?? ""));
  if (!Number.isFinite(parsed)) {
    return 1;
  }
  return Math.max(0, Math.min(1, parsed));
}

function normalizeMaterialCoefficient(value, fallback) {
  const parsed = Number.parseFloat(String(value ?? ""));
  if (!Number.isFinite(parsed)) {
    return fallback;
  }
  return Math.max(0, Math.min(1, parsed));
}

function materialOpacityToPercent(value) {
  return Math.round(normalizeMaterialOpacity(value) * 100);
}

function materialCoefficientToPercent(value, fallback) {
  return Math.round(normalizeMaterialCoefficient(value, fallback) * 100);
}

function normalizedOpacityPercent(value) {
  const parsed = Number.parseFloat(String(value ?? ""));
  if (!Number.isFinite(parsed)) {
    return 100;
  }
  return Math.max(0, Math.min(100, Math.round(parsed)));
}

function opacityPercentToMaterialValue(percent) {
  return normalizedOpacityPercent(percent) / 100;
}

function normalizedDocumentExportProfileDraft(draft = {}) {
  return {
    format: "pdf",
    description: String(draft.description ?? ""),
    conformance: normalizeDocumentExportConformance(draft.conformance),
    outputIntent: normalizedDocumentExportOutputIntent(draft.outputIntent),
  };
}

function normalizedDocumentExportOutputIntent(outputIntent = {}) {
  const source =
    outputIntent.source === "icc-profile" ? "icc-profile" : "registered";
  return {
    source,
    registered:
      outputIntent.registered === undefined
        ? "FOGRA27"
        : String(outputIntent.registered ?? ""),
    iccProfile:
      outputIntent.iccProfile === undefined
        ? ""
        : String(outputIntent.iccProfile ?? ""),
  };
}

function normalizeDocumentExportConformance(value) {
  return value === "pdf-x-1a-2003" ? "pdf-x-1a-2003" : "standard";
}

function serializeDocumentExportOutputIntentBlock(outputIntent) {
  const normalized = normalizedDocumentExportOutputIntent(outputIntent);
  if (normalized.source === "icc-profile") {
    return [
      "output-intent:",
      `  icc-profile: ${formatYamlQuotedScalar(normalized.iccProfile)}`,
    ];
  }
  return [
    "output-intent:",
    `  registered: ${formatYamlScalar(normalized.registered)}`,
  ];
}

function normalizeVideoExportProfileDraft(draft = {}) {
  return {
    id: draft.id || "",
    description: String(draft.description ?? ""),
    tags: Array.isArray(draft.tags) ? draft.tags : [],
    frameSize: normalizeVideoFrameSizeDraft(draft.frameSize),
    frameRate: String(draft.frameRate ?? "30"),
    container: String(draft.container || "mp4"),
    codec: String(draft.codec || "h264"),
    bitrate: String(draft.bitrate ?? ""),
    pixelFormat: String(draft.pixelFormat ?? ""),
  };
}

function normalizeVideoFrameSizeDraft(value = {}) {
  const type = ["height", "width", "fixed"].includes(value?.type)
    ? value.type
    : "height";
  return {
    type,
    heightPx: String(value?.heightPx ?? "1080"),
    widthPx: String(value?.widthPx ?? "1920"),
  };
}

function videoFrameSizeSourceObject(value) {
  const normalized = normalizeVideoFrameSizeDraft(value);
  if (normalized.type === "width") {
    return {
      type: "width",
      width_px: positiveIntegerValue(normalized.widthPx, 1920),
    };
  }
  if (normalized.type === "fixed") {
    return {
      type: "fixed",
      width_px: positiveIntegerValue(normalized.widthPx, 1920),
      height_px: positiveIntegerValue(normalized.heightPx, 1080),
    };
  }
  return {
    type: "height",
    height_px: positiveIntegerValue(normalized.heightPx, 1080),
  };
}

function normalizeVideoConnectionStyleDraft(
  value = {},
  fallbackDuration = "0.75",
  fallbackMotion = "static",
) {
  return {
    timing: normalizeVideoAnimationTimingDraft(
      value?.timing,
      fallbackDuration,
    ),
    motion: normalizeVideoConnectionMotion(value?.motion, fallbackMotion),
  };
}

function normalizeVideoConnectionMotion(value, fallback = "static") {
  return ["static", "animated"].includes(value) ? value : fallback;
}

function videoTimingFromYaml(value = {}, fallbackDuration = "0.35") {
  return normalizeVideoAnimationTimingDraft({
    durationSeconds: value?.duration_seconds ?? fallbackDuration,
    easing: value?.easing || "ease-in-out",
  });
}

function normalizeVideoAnimationTimingDraft(value = {}, fallbackDuration = "0.35") {
  return {
    durationSeconds: String(value?.durationSeconds ?? fallbackDuration),
    easing: normalizeVideoEasing(value?.easing),
  };
}

function normalizeVideoEasing(value) {
  return ["linear", "ease-in", "ease-out", "ease-in-out"].includes(value)
    ? value
    : "ease-in-out";
}

function normalizeVideoTransitionAnimationDraft(value = {}) {
  return {
    enter: normalizeVideoTransitionKind(value?.enter, "fade"),
    exit: normalizeVideoTransitionKind(value?.exit, "fade"),
    timing: normalizeVideoAnimationTimingDraft(value?.timing),
    slideDistancePercent: String(value?.slideDistancePercent ?? "3.703704"),
  };
}

function normalizeVideoTransitionKind(value, fallback = "fade") {
  return ["cut", "dissolve", "fade", "slide"].includes(value) ? value : fallback;
}

function videoCameraFramingFromYaml(value = {}) {
  return normalizeVideoCameraFramingDraft({
    mode: value?.mode || "dynamic-step",
    keyTags: Array.isArray(value?.key_tags) ? value.key_tags : ["key_step"],
    marginRatio: value?.margin_ratio ?? "0.12",
    includeMotionExtents: value?.include_motion_extents ?? true,
    transition: videoCameraFramingTransitionFromYaml(value?.transition),
  });
}

function normalizeVideoCameraFramingDraft(value = {}) {
  return {
    mode: ["dynamic-step", "static-step", "key-step"].includes(value?.mode)
      ? value.mode
      : "dynamic-step",
    keyTags: Array.isArray(value?.keyTags) && value.keyTags.length > 0
      ? value.keyTags.map((item) => String(item)).filter(Boolean)
      : ["key_step"],
    marginRatio: String(value?.marginRatio ?? "0.12"),
    includeMotionExtents: value?.includeMotionExtents !== false,
    transition: normalizeVideoCameraFramingTransitionDraft(value?.transition),
  };
}

function videoCameraFramingTransitionFromYaml(value = {}) {
  return normalizeVideoCameraFramingTransitionDraft({
    mode: value?.mode || "cut",
    durationSeconds: value?.duration_seconds ?? "0",
    leadSeconds: value?.lead_seconds ?? "0",
  });
}

function normalizeVideoCameraFramingTransitionDraft(value = {}) {
  const mode = ["cut", "linear"].includes(value?.mode) ? value.mode : "cut";
  if (mode === "cut") {
    return {
      mode,
      durationSeconds: "0",
      leadSeconds: "0",
    };
  }
  return {
    mode,
    durationSeconds: String(value?.durationSeconds ?? "0"),
    leadSeconds: String(value?.leadSeconds ?? "0"),
  };
}

function videoFrameRelativeImagePlacementFromYaml(value = {}, fallback = {}) {
  return normalizeVideoFrameRelativeImagePlacementDraft({
    anchor: value?.anchor || fallback.anchor || "top-right",
    offsetXPercent: ratioToPercentString(
      value?.offset_x_ratio,
      numberValue(fallback.offsetXPercent, 0) / 100,
    ),
    offsetYPercent: ratioToPercentString(
      value?.offset_y_ratio,
      numberValue(fallback.offsetYPercent, 0) / 100,
    ),
  });
}

function normalizeVideoFrameRelativeImagePlacementDraft(value = {}, fallback = {}) {
  const anchor = [
    "top-left",
    "top-right",
    "bottom-left",
    "bottom-right",
    "center",
  ].includes(value?.anchor)
    ? value.anchor
    : fallback.anchor || "top-right";
  return {
    anchor,
    offsetXPercent: String(
      value?.offsetXPercent ?? fallback.offsetXPercent ?? "0",
    ),
    offsetYPercent: String(
      value?.offsetYPercent ?? fallback.offsetYPercent ?? "0",
    ),
  };
}

function normalizeVideoFrameRelativeTextStyleDraft(value = {}) {
  return {
    color: normalizeRgbaHexColor(value?.color) || "#000000FF",
    fontSizePercent: String(value?.fontSizePercent ?? "8.888889"),
    font: normalizeManualFont(value?.font),
  };
}

function videoFrameRelativeTextPlacementFromYaml(value = {}) {
  return normalizeVideoFrameRelativeTextPlacementDraft({
    anchor: value?.anchor || "center",
    offsetXPercent: ratioToPercentString(value?.offset_x_ratio, 0),
    offsetYPercent: ratioToPercentString(value?.offset_y_ratio, 0),
  });
}

function normalizeVideoFrameRelativeTextPlacementDraft(value = {}) {
  const anchor = [
    "top-left",
    "top-center",
    "top-right",
    "center-left",
    "center",
    "center-right",
    "bottom-left",
    "bottom-center",
    "bottom-right",
  ].includes(value?.anchor)
    ? value.anchor
    : "center";
  return {
    anchor,
    offsetXPercent: String(value?.offsetXPercent ?? "0"),
    offsetYPercent: String(value?.offsetYPercent ?? "0"),
  };
}

function normalizeVideoImagePlacementDraft(value = {}, fallback = {}) {
  const anchor = [
    "top-left",
    "top-right",
    "bottom-left",
    "bottom-right",
    "center",
  ].includes(value?.anchor)
    ? value.anchor
    : fallback.anchor || "top-left";
  return {
    anchor,
    offsetXPx: String(value?.offsetXPx ?? fallback.offsetXPx ?? "0"),
    offsetYPx: String(value?.offsetYPx ?? fallback.offsetYPx ?? "0"),
  };
}

function normalizeVideoTargetSizeDraft(value = {}) {
  return {
    widthPx: String(value?.widthPx ?? "640"),
    heightPx: String(value?.heightPx ?? "480"),
  };
}

function numberValue(value, fallback = 0) {
  const number = Number(value);
  return Number.isFinite(number) ? number : fallback;
}

function ratioToPercentString(value, fallback = 0) {
  const percent = numberValue(value, fallback) * 100;
  return String(Number(percent.toFixed(6)));
}

function integerValue(value, fallback = 0) {
  const number = Number.parseInt(String(value ?? ""), 10);
  return Number.isFinite(number) ? number : fallback;
}

function positiveIntegerValue(value, fallback = 1) {
  return Math.max(1, integerValue(value, fallback));
}

function manualComplexFrameFromYaml(value = {}) {
  return normalizeManualComplexFrame({
    border: value?.border
      ? {
          thicknessPx: value.border.thickness_px ?? "1",
          color: value.border.color || "#000000FF",
          style: value.border.style || "solid",
        }
      : defaultManualComplexFrame().border,
    corners: value?.corners
      ? {
          shape: value.corners.shape || "square",
          sizePx: value.corners.size_px ?? "0",
        }
      : defaultManualComplexFrame().corners,
  });
}

function manualBufferLayoutFromYaml(value = {}) {
  return defaultManualBufferLayout(value.type || "horizontal", {
    spacingPx: value.spacing_px ?? "24",
    columns: value.columns ?? "2",
  });
}

function manualFramedTileLayoutFromYaml(value = {}) {
  return defaultManualFramedTileLayout(value?.type || "horizontal", {
    spacingPx: value?.spacing_px ?? "24",
    horizontalAlignment: value?.horizontal_alignment || "center",
    verticalAlignment: value?.vertical_alignment || "center",
  });
}

function manualFontFromYaml(value = {}) {
  if (!value || value.type === "default") {
    return defaultManualFont("default");
  }
  if (value.type === "file") {
    return defaultManualFont("file", { path: value.path || "" });
  }
  if (value.type === "system") {
    return defaultManualFont("system", {
      family: value.family || "system-sans",
      fallbacks: Array.isArray(value.fallbacks) ? value.fallbacks : [],
      weight: value.weight || "normal",
      slant: value.slant || "roman",
    });
  }
  return defaultManualFont("default");
}

function manualTextPlacementFromYaml(value = {}) {
  return normalizeManualTextPlacement({
    anchor: value?.anchor || "bottom-right",
    offsetXPx: value?.offset_x_px ?? "-12",
    offsetYPx: value?.offset_y_px ?? "-10",
  });
}

function defaultManualComplexOverlay(kind = "buffer") {
  return normalizeManualComplexOverlay({
    placement:
      kind === "repetition"
        ? { anchor: "bottom-right", offsetXPx: "-16", offsetYPx: "-16" }
        : { anchor: "top-left", offsetXPx: "16", offsetYPx: "16" },
    scale: "0.35",
    aspectRatio: null,
  });
}

function normalizeManualComplexOverlay(value = {}) {
  value ||= {};
  return {
    placement: normalizeManualImagePlacement(value.placement),
    scale: String(value.scale ?? "0.35"),
    aspectRatio:
      value.aspectRatio === null || value.aspectRatio === undefined
        ? null
        : String(value.aspectRatio),
  };
}

function normalizeManualImagePlacement(value = {}) {
  value ||= {};
  const anchor = [
    "top-left",
    "top-center",
    "top-right",
    "center-left",
    "center-right",
    "bottom-left",
    "bottom-center",
    "bottom-right",
    "center",
  ].includes(value.anchor)
    ? value.anchor
    : "top-left";
  return {
    anchor,
    offsetXPx: String(value.offsetXPx ?? "0"),
    offsetYPx: String(value.offsetYPx ?? "0"),
  };
}

function defaultManualComplexFrame() {
  return normalizeManualComplexFrame({
    border: {
      thicknessPx: "1",
      color: "#000000FF",
      style: "solid",
    },
    corners: {
      shape: "square",
      sizePx: "0",
    },
  });
}

function normalizeManualComplexFrame(value = {}) {
  value ||= {};
  const border = value.border || {};
  const corners = value.corners || {};
  const style = [
    "solid",
    "dotted",
    "dashed",
    "long-dashed",
    "dash-dot",
    "dash-dot-dot",
  ].includes(border.style)
    ? border.style
    : "solid";
  const shape = ["square", "rounded", "cut"].includes(corners.shape)
    ? corners.shape
    : "square";
  return {
    border: {
      thicknessPx: String(border.thicknessPx ?? "1"),
      color: normalizeRgbaHexColor(border.color) || "#000000FF",
      style,
    },
    corners: {
      shape,
      sizePx: String(corners.sizePx ?? "0"),
    },
  };
}

function defaultManualBufferLayout(type = "horizontal", previous = {}) {
  previous ||= {};
  const normalizedType = ["horizontal", "vertical", "grid"].includes(type)
    ? type
    : "horizontal";
  return {
    type: normalizedType,
    spacingPx: String(previous?.spacingPx ?? "24"),
    columns: String(previous?.columns ?? "2"),
  };
}

function defaultManualFramedTileLayout(type = "horizontal", previous = {}) {
  previous ||= {};
  const normalizedType = ["horizontal", "vertical", "grid"].includes(type)
    ? type
    : "horizontal";
  return {
    type: normalizedType,
    spacingPx: String(previous?.spacingPx ?? "24"),
    horizontalAlignment: ["left", "center", "right", "stretch"].includes(
      previous?.horizontalAlignment,
    )
      ? previous.horizontalAlignment
      : "center",
    verticalAlignment: ["top", "center", "bottom", "stretch"].includes(
      previous?.verticalAlignment,
    )
      ? previous.verticalAlignment
      : "center",
  };
}

function normalizeManualAdditionSymbol(value = {}) {
  return {
    text: value.text || "+",
    style: normalizeManualTextStyle(value.style, {
      color: "#000000FF",
      fontSizePx: "640",
    }),
  };
}

function normalizeManualTextStyle(value = {}, fallback = {}) {
  value ||= {};
  fallback ||= {};
  return {
    color: normalizeRgbaHexColor(value.color) || fallback.color || "#000000FF",
    fontSizePx: String(value.fontSizePx ?? fallback.fontSizePx ?? "24"),
    font: normalizeManualFont(value.font),
  };
}

function normalizeManualFont(value = {}) {
  value ||= {};
  const type = ["default", "system", "file"].includes(value?.type)
    ? value.type
    : "default";
  if (type === "system") {
    return {
      type,
      family: value.family || "system-sans",
      fallbacks: Array.isArray(value.fallbacks) ? value.fallbacks : [],
      weight: value.weight === "bold" ? "bold" : "normal",
      slant: ["roman", "italic", "oblique"].includes(value.slant)
        ? value.slant
        : "roman",
    };
  }
  if (type === "file") {
    return {
      type,
      path: value.path || "",
    };
  }
  return { type: "default" };
}

function defaultManualFont(type = "default", previous = {}) {
  return normalizeManualFont({
    type,
    family: previous.family || "system-sans",
    fallbacks: previous.fallbacks || [],
    weight: previous.weight || "normal",
    slant: previous.slant || "roman",
    path: previous.path || "",
  });
}

function normalizeManualTextPlacement(value = {}) {
  value ||= {};
  const anchor = [
    "top-left",
    "top-center",
    "top-right",
    "center-left",
    "center",
    "center-right",
    "bottom-left",
    "bottom-center",
    "bottom-right",
  ].includes(value.anchor)
    ? value.anchor
    : "bottom-right";
  return {
    anchor,
    offsetXPx: String(value.offsetXPx ?? "-12"),
    offsetYPx: String(value.offsetYPx ?? "-10"),
  };
}

function normalizeManualEnvironmentOverride(value = {}) {
  value ||= {};
  return {
    floorColor: value?.floorColor
      ? normalizeRgbHexColor(value.floorColor) || "#F2F2F2"
      : null,
  };
}

function defaultManualFraming() {
  return normalizeManualFraming({
    type: "fit",
    target: { type: "visible-objects", objectIds: [] },
    marginRatio: "0.1",
  });
}

function normalizeManualFraming(value = {}) {
  value ||= {};
  return {
    type: "fit",
    target: defaultManualFramingTarget(value.target?.type, value.target),
    marginRatio: String(value.marginRatio ?? "0.1"),
  };
}

function defaultManualFramingTarget(type = "visible-objects", previous = {}) {
  if (type === "whole-scene") {
    return { type: "whole-scene", objectIds: [] };
  }
  if (type === "objects") {
    return {
      type: "objects",
      objectIds: Array.isArray(previous.objectIds) ? previous.objectIds : [],
    };
  }
  return { type: "visible-objects", objectIds: [] };
}

function normalizeManualPixelPadding(value = {}) {
  value ||= {};
  return {
    topPx: String(value.topPx ?? "0"),
    rightPx: String(value.rightPx ?? "0"),
    bottomPx: String(value.bottomPx ?? "0"),
    leftPx: String(value.leftPx ?? "0"),
  };
}

function zeroManualPixelPadding() {
  return { topPx: "0", rightPx: "0", bottomPx: "0", leftPx: "0" };
}

function manualPixelPaddingFromYaml(value = {}) {
  return normalizeManualPixelPadding({
    topPx: value?.top_px ?? "0",
    rightPx: value?.right_px ?? "0",
    bottomPx: value?.bottom_px ?? "0",
    leftPx: value?.left_px ?? "0",
  });
}

function normalizeManualPhysicalPadding(value = {}) {
  value ||= {};
  return {
    top: normalizeSceneDistance(value.top, sceneDistance("0")),
    right: normalizeSceneDistance(value.right, sceneDistance("0")),
    bottom: normalizeSceneDistance(value.bottom, sceneDistance("0")),
    left: normalizeSceneDistance(value.left, sceneDistance("0")),
  };
}

function zeroManualPhysicalPadding() {
  return {
    top: sceneDistance("0"),
    right: sceneDistance("0"),
    bottom: sceneDistance("0"),
    left: sceneDistance("0"),
  };
}

function normalizeManualCollageContentFit(value) {
  return ["none", "shrink-to-fit", "fit-to-canvas"].includes(value)
    ? value
    : "shrink-to-fit";
}

function normalizeManualEmphasis(value = {}) {
  value ||= {};
  const type = ["normal", "faded", "transparent", "invisible"].includes(value?.type)
    ? value.type
    : "normal";
  if (type === "faded") {
    return {
      type,
      targetColor: normalizeRgbHexColor(value.targetColor) || "#DBDBDB",
      coefficient: String(value.coefficient ?? "0.7"),
    };
  }
  if (type === "transparent") {
    return {
      type,
      opacity: normalizeMaterialOpacity(value.opacity ?? 0.5),
    };
  }
  return { type };
}

function splitSimpleYamlFlowParts(body) {
  const parts = [];
  let current = "";
  let quote = null;
  for (const char of body) {
    if ((char === "\"" || char === "'") && !quote) {
      quote = char;
    } else if (char === quote) {
      quote = null;
    }
    if (char === "," && !quote) {
      parts.push(current.trim());
      current = "";
    } else {
      current += char;
    }
  }
  if (current.trim()) {
    parts.push(current.trim());
  }
  return parts;
}

function normalizedTransformationSteps(steps) {
  return (steps || []).map((step) => normalizeTransformationStep(step));
}

function normalizeTransformationStep(step) {
  if (step?.type === "translation") {
    return {
      type: "translation",
      vector: {
        dx: step.vector?.dx || "0",
        dy: step.vector?.dy || "0",
        dz: step.vector?.dz || "0",
      },
    };
  }
  if (step?.type === "rotation") {
    return {
      type: "rotation",
      axis: {
        origin: {
          x: step.axis?.origin?.x || "0",
          y: step.axis?.origin?.y || "0",
          z: step.axis?.origin?.z || "0",
        },
        direction: {
          dx:
            step.axis?.direction?.dx ||
            step.axis?.vector?.dx ||
            "0",
          dy:
            step.axis?.direction?.dy ||
            step.axis?.vector?.dy ||
            "0",
          dz:
            step.axis?.direction?.dz ||
            step.axis?.vector?.dz ||
            "1",
        },
      },
      angle: step.angle || "0 deg",
    };
  }
  return { type: "identity" };
}

function defaultTransformationStep(type) {
  return normalizeTransformationStep({ type });
}

function cloneTransformationSteps(steps) {
  return normalizedTransformationSteps(steps).map((step) =>
    JSON.parse(JSON.stringify(step)),
  );
}

function normalizeBrickGeometryConnection(connection) {
  return {
    uiKey: connection.uiKey || nextBrickGeometryConnectionKey(),
    name: connection.name || "",
    connectionPortId:
      connection.connectionPortId ||
      connection.connection_port_id ||
      connection.port?.asset_id ||
      "",
    offsetSteps: normalizedTransformationSteps(
      connection.offsetSteps || connection.offset_steps || [],
    ),
  };
}

function nextBrickGeometryConnectionKey() {
  return `connection-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function countLeadingSpaces(value) {
  return value.length - value.trimStart().length;
}

function materializedBrickFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  const materials = (data.materials || []).map((assignment) => ({
    partId: assignment.part_id || null,
    materialId: assignment.material?.asset_id || "",
  }));
  return {
    geometryId: data.geometry?.asset_id || "",
    materializationType: data.materialization_type || "single",
    materials:
      materials.length > 0
        ? materials
        : [{ partId: null, materialId: "" }],
  };
}

function replaceOrInsertRootBlock(lines, key, blockLines, afterKey) {
  const existing = rootYamlBlock(lines, key);
  if (existing) {
    lines.splice(existing.start, existing.end - existing.start, ...blockLines);
    return;
  }
  const afterBlock = rootYamlBlock(lines, afterKey);
  if (afterBlock) {
    lines.splice(afterBlock.end, 0, ...blockLines);
    return;
  }
  const afterIndex = lines.findIndex((line) => line.startsWith(`${afterKey}:`));
  lines.splice(afterIndex >= 0 ? afterIndex + 1 : 0, 0, ...blockLines);
}

function replaceOrInsertRootBlockAfterAny(lines, key, blockLines, afterKeys) {
  const existing = rootYamlBlock(lines, key);
  if (existing) {
    lines.splice(existing.start, existing.end - existing.start, ...blockLines);
    return;
  }
  for (const afterKey of afterKeys) {
    const afterBlock = rootYamlBlock(lines, afterKey);
    if (afterBlock) {
      lines.splice(afterBlock.end, 0, ...blockLines);
      return;
    }
    const afterIndex = lines.findIndex((line) => line.startsWith(`${afterKey}:`));
    if (afterIndex >= 0) {
      lines.splice(afterIndex + 1, 0, ...blockLines);
      return;
    }
  }
  lines.splice(0, 0, ...blockLines);
}

function replaceOrInsertRootScalarWithFormatterAfterAny(
  lines,
  key,
  value,
  afterKeys,
  formatter,
) {
  const index = lines.findIndex((line) => line.startsWith(`${key}:`));
  const line = `${key}: ${formatter(value)}`;
  if (index >= 0) {
    lines[index] = line;
    return;
  }
  for (const afterKey of afterKeys) {
    const afterBlock = rootYamlBlock(lines, afterKey);
    if (afterBlock) {
      lines.splice(afterBlock.end, 0, line);
      return;
    }
    const afterIndex = lines.findIndex((candidate) =>
      candidate.startsWith(`${afterKey}:`),
    );
    if (afterIndex >= 0) {
      lines.splice(afterIndex + 1, 0, line);
      return;
    }
  }
  lines.splice(0, 0, line);
}

function removeRootYamlNode(lines, key) {
  const existing = rootYamlBlock(lines, key);
  if (!existing) {
    return;
  }
  lines.splice(existing.start, existing.end - existing.start);
}

function parseMultiMaterialLines(lines) {
  const materials = [];
  let current = null;
  for (const line of lines) {
    const partMatch = line.match(/^\s{4}-\s+part_id:\s*(.*?)\s*$/);
    if (partMatch) {
      current = {
        partId: parseYamlScalar(partMatch[1]),
        materialId: "",
      };
      materials.push(current);
      continue;
    }
    const materialMatch = line.match(/^\s{6}material_id:\s*(.*?)\s*$/);
    if (materialMatch && current) {
      current.materialId = parseYamlScalar(materialMatch[1]);
    }
  }
  return materials;
}

function parseYamlScalar(value) {
  const trimmed = stripYamlInlineComment(value).trim();
  if (
    (trimmed.startsWith("\"") && trimmed.endsWith("\"")) ||
    (trimmed.startsWith("'") && trimmed.endsWith("'"))
  ) {
    return trimmed.slice(1, -1);
  }
  return trimmed;
}

function rootYamlScalarValue(lines, key) {
  const match = lines
    .find((line) => line.startsWith(`${key}:`))
    ?.match(/^[A-Za-z0-9_-]+:\s*(.*?)\s*$/);
  return match ? parseYamlScalar(match[1]) : null;
}

function stripYamlInlineComment(value) {
  const index = value.search(/\s#/);
  return index >= 0 ? value.slice(0, index) : value;
}

function rootYamlBlock(lines, key) {
  const start = lines.findIndex((line) => line.startsWith(`${key}:`));
  if (start < 0) {
    return null;
  }
  let end = lines.length;
  for (let index = start + 1; index < lines.length; index += 1) {
    if (/^[A-Za-z0-9_-]+:/.test(lines[index])) {
      end = index;
      break;
    }
  }
  return { start, end };
}

function normalizedMaterializedBrickDraft(draft) {
  const materializationType =
    draft.materializationType === "multi" ? "multi" : "single";
  const materials =
    materializationType === "multi"
      ? (draft.materials || []).map((assignment) => ({
          partId: assignment.partId || "",
          materialId: assignment.materialId || "",
        }))
      : [
          {
            partId: null,
            materialId: draft.materials?.[0]?.materialId || "",
          },
        ];
  return {
    geometryId: draft.geometryId || "",
    materializationType,
    materials,
  };
}

function replaceOrInsertRootScalar(lines, key, value, afterKey) {
  replaceOrInsertRootScalarWithFormatter(
    lines,
    key,
    value,
    afterKey,
    formatYamlScalar,
  );
}

function replaceOrInsertRootScalarWithFormatter(lines, key, value, afterKey, formatter) {
  const index = lines.findIndex((line) => line.startsWith(`${key}:`));
  const line = `${key}: ${formatter(value)}`;
  if (index >= 0) {
    lines[index] = line;
    return;
  }
  const afterIndex = lines.findIndex((candidate) => candidate.startsWith(`${afterKey}:`));
  lines.splice(afterIndex >= 0 ? afterIndex + 1 : 0, 0, line);
}

function formatYamlScalar(value) {
  const textValue = String(value || "");
  if (/^[A-Za-z0-9_-]+$/.test(textValue)) {
    return textValue;
  }
  return formatYamlQuotedScalar(textValue);
}

function formatYamlFormulaScalar(value) {
  return formatYamlQuotedScalar(value);
}

function formatYamlQuotedScalar(value) {
  return `"${String(value || "").replaceAll("\\", "\\\\").replaceAll("\"", "\\\"")}"`;
}

function formatYamlNullableScalar(value) {
  const textValue = String(value || "").trim();
  return textValue ? formatYamlQuotedScalar(textValue) : "null";
}

function nullableTextValue(value) {
  const textValue = String(value || "").trim();
  return textValue || null;
}

function formatYamlNumberScalar(value) {
  const text = String(value ?? "").trim();
  return text || "0";
}

function normalizedSceneEnvironmentDraft(environment = {}) {
  return {
    shadowsEnabled: Boolean(environment.shadowsEnabled),
    floorEnabled: Boolean(environment.floorEnabled),
    floorOffsetZ: normalizeSceneDistance(environment.floorOffsetZ, sceneDistance("0")),
    floorPadding: normalizeSceneDistance(environment.floorPadding, sceneDistance("40")),
  };
}

function sceneEdgeShadingTypes() {
  return ["relative", "fixed", "natural-chamfer", "no-lines"];
}

function normalizeSceneEdgeShadingType(value) {
  const text = String(value || "").trim();
  if (text === "fixed" || text === "fixed-edge-shading") {
    return "fixed";
  }
  if (text === "natural-chamfer" || text === "natural-chamfer-shading") {
    return "natural-chamfer";
  }
  if (text === "no-lines" || text === "no-edge-shading") {
    return "no-lines";
  }
  return "relative";
}

function normalizePageFormatDpi(value) {
  const parsed = Number.parseInt(value, 10);
  return String(Number.isFinite(parsed) && parsed > 0 ? parsed : 300);
}

function zeroPageFormatPadding() {
  return {
    top: pageFormatDistance("0"),
    right: pageFormatDistance("0"),
    bottom: pageFormatDistance("0"),
    left: pageFormatDistance("0"),
  };
}

function pageFormatDistance(value, unit = "millimeters") {
  return {
    value: String(value ?? "0"),
    unit: normalizePageFormatDistanceUnit(unit),
  };
}

function normalizePageFormatDistance(distance, fallback = pageFormatDistance("0")) {
  const normalizedFallback = pageFormatDistance(fallback.value, fallback.unit);
  if (typeof distance === "string" || typeof distance === "number") {
    return pageFormatDistance(distance, normalizedFallback.unit);
  }
  if (!distance || typeof distance !== "object") {
    return normalizedFallback;
  }
  return pageFormatDistance(
    distance.value ?? normalizedFallback.value,
    distance.unit ?? normalizedFallback.unit,
  );
}

function normalizePageFormatDistanceUnit(value) {
  const text = String(value ?? "").trim().toLowerCase();
  if (text === "4" || text === "meter" || text === "meters" || text === "m") {
    return "meters";
  }
  return "millimeters";
}

function formatYamlBoolean(value) {
  return value ? "true" : "false";
}

function sceneDistance(value, unit = "millimeters") {
  return { value: String(value ?? "0"), unit: normalizeSceneDistanceUnit(unit) };
}

function normalizeSceneDistance(distance, fallback = sceneDistance("0")) {
  const normalizedFallback = sceneDistance(fallback.value, fallback.unit);
  if (typeof distance === "string" || typeof distance === "number") {
    return sceneDistance(distance, normalizedFallback.unit);
  }
  if (!distance || typeof distance !== "object") {
    return normalizedFallback;
  }
  return sceneDistance(
    distance.value ?? normalizedFallback.value,
    distance.unit ?? normalizedFallback.unit,
  );
}

function sceneDistanceFromDetail(value, fallback) {
  return normalizeSceneDistance(value, fallback);
}

function normalizeSceneDistanceUnit(value) {
  const text = String(value ?? "").trim().toLowerCase();
  if (text === "4" || text === "meter" || text === "meters") {
    return "meters";
  }
  return "millimeters";
}

function splitRgbaHexColor(value) {
  const normalized = normalizeRgbaHexColor(value) || "#000000FF";
  const alpha = parseInt(normalized.slice(7, 9), 16);
  return {
    rgb: normalized.slice(0, 7),
    opacity: alpha / 255,
  };
}

function normalizeRgbaHexColor(value) {
  if (typeof value !== "string") {
    return null;
  }
  const match = /^#([0-9a-fA-F]{6})([0-9a-fA-F]{2})?$/.exec(value.trim());
  if (!match) {
    return null;
  }
  return `#${match[1].toUpperCase()}${(match[2] || "FF").toUpperCase()}`;
}

function rgbaHexFromRgbAndOpacity(rgb, opacity) {
  const normalizedRgb = normalizeRgbHexColor(rgb) || "#000000";
  const alpha = Math.round(normalizeMaterialOpacity(opacity) * 255)
    .toString(16)
    .toUpperCase()
    .padStart(2, "0");
  return `${normalizedRgb}${alpha}`;
}

function renderSceneEdgeFixedSwatch(tab, draft) {
  const swatch = renderMaterialSwatch(
    draft.edgeStyle.fixedColor,
    draft.edgeStyle.fixedOpacity,
  );
  swatch.dataset.sceneEdgeSwatchTabId = tab.tabId;
  return swatch;
}

function stableStringHash(value) {
  let hash = 2166136261;
  for (let index = 0; index < value.length; index += 1) {
    hash ^= value.charCodeAt(index);
    hash = Math.imul(hash, 16777619);
  }
  return (hash >>> 0).toString(16);
}

function clearBamsStepAutoRefresh(tab) {
  clearTimeout(tab.companionState?.bamsAutoRefreshTimer);
}

function assetDetailData(tab) {
  return tab.details?.data || null;
}

function selectedPortMap(tab) {
  tab.companionState ||= {};
  tab.companionState.selectedPorts ||= {};
  return tab.companionState.selectedPorts;
}

function portPreviewState(tab) {
  tab.companionState ||= {};
  tab.companionState.portPreview ||= {};
  const preview = tab.companionState.portPreview;
  preview.selectedMatches ||= {};
  preview.mainOpacity =
    Number.isFinite(preview.mainOpacity) ? preview.mainOpacity : 0.5;
  preview.matchingOpacity =
    Number.isFinite(preview.matchingOpacity) ? preview.matchingOpacity : 1;
  preview.enact = Boolean(preview.enact);
  return preview;
}

function portPreviewOptionsAreCurrent(tab, preview = portPreviewState(tab)) {
  return Boolean(
    preview.options &&
      preview.optionsContentHash === stableStringHash(tab.content),
  );
}

function initializePortPreviewSelections(tab, groups) {
  const preview = portPreviewState(tab);
  for (const group of groups) {
    const current = preview.selectedMatches[group.connection_port_id] || {};
    const geometry =
      group.compatible_geometries?.find(
        (candidate) => candidate.asset_id === current.geometryId,
      ) || group.compatible_geometries?.[0];
    if (!geometry) {
      delete preview.selectedMatches[group.connection_port_id];
      continue;
    }
    const connection =
      geometry.connections?.find(
        (candidate) => candidate.name === current.connectionName,
      ) || geometry.connections?.[0];
    preview.selectedMatches[group.connection_port_id] = {
      geometryId: geometry.asset_id,
      connectionName: connection?.name || "",
    };
  }
}

function portPreviewSelectionForGroup(tab, group) {
  initializePortPreviewSelections(tab, [group]);
  return (
    portPreviewState(tab).selectedMatches[group.connection_port_id] || {
      geometryId: "",
      connectionName: "",
    }
  );
}

function portPreviewConnectionKey(connection) {
  return `${connection.name}:${connection.connection_port_id || ""}`;
}

function portPreviewConnectionSelected(selectedPorts, key) {
  return selectedPorts[key] !== false;
}

function portPreviewMainOpacity(tab) {
  return Math.max(0, Math.min(1, portPreviewState(tab).mainOpacity));
}

function portPreviewMatchingOpacity(tab) {
  return Math.max(0, Math.min(1, portPreviewState(tab).matchingOpacity));
}

function portPreviewEnact(tab) {
  return Boolean(portPreviewState(tab).enact);
}

function rgbToHsl(red, green, blue) {
  const max = Math.max(red, green, blue);
  const min = Math.min(red, green, blue);
  const lightness = (max + min) / 2;
  if (max === min) {
    return { h: 0, s: 0, l: lightness };
  }
  const delta = max - min;
  const saturation =
    lightness > 0.5 ? delta / (2 - max - min) : delta / (max + min);
  let hue;
  if (max === red) {
    hue = (green - blue) / delta + (green < blue ? 6 : 0);
  } else if (max === green) {
    hue = (blue - red) / delta + 2;
  } else {
    hue = (red - green) / delta + 4;
  }
  return { h: hue / 6, s: saturation, l: lightness };
}

function hslToHex(hue, saturation, lightness) {
  const channel = (offset) => {
    const k = (offset + hue * 12) % 12;
    const a = saturation * Math.min(lightness, 1 - lightness);
    return lightness - a * Math.max(-1, Math.min(k - 3, 9 - k, 1));
  };
  const toHex = (value) =>
    Math.round(Math.max(0, Math.min(1, value)) * 255)
      .toString(16)
      .padStart(2, "0")
      .toUpperCase();
  return `#${toHex(channel(0))}${toHex(channel(8))}${toHex(channel(4))}`;
}

function renderMaterialSwatch(color, opacity = 1, specks = [], size = 18) {
  const swatch = makeElement("span", { className: "material-swatch" });
  const normalizedHex = typeof color === "string" ? color.trim() : "";
  const match = normalizedHex.match(/^#?([0-9a-fA-F]{6})$/);
  if (match) {
    const fill = makeElement("span", { className: "material-swatch-fill" });
    fill.style.backgroundColor = materialPreviewFillColor(normalizedHex, opacity);
    applySpeckTexture(fill, "#" + match[1], opacity, specks, size);
    swatch.appendChild(fill);
  }
  return swatch;
}

function positionEditorTabContextMenu(menu, x, y) {
  const margin = 8;
  const rect = menu.getBoundingClientRect();
  const left = Math.min(x, window.innerWidth - rect.width - margin);
  const top = Math.min(y, window.innerHeight - rect.height - margin);
  menu.style.left = `${Math.max(margin, left)}px`;
  menu.style.top = `${Math.max(margin, top)}px`;
}

function addDetail(list, label, value) {
  list.appendChild(makeElement("dt", { text: label }));
  list.appendChild(makeElement("dd", { text: text(value) }));
}

function restoreMainPanelMode() {
  const mode = localStorage.getItem(mainPanelModeStorageKey) || "overview";
  setMainPanelMode(mode);
}

export { activeTab, addDetail, applyAssetSourceMetadata, assetDetailData, assetFromRef, assetFromTreeNode, assetIdDraft, assetKey, assetRefKey, assetRefQuery, assetSourceLocation, brickGeometryPreviewColor, clearBamsStepAutoRefresh, clearEditorPreviewAutoRefresh, clearPendingStructuredDraft, clearTagCloudLayoutObserver, cloneStructuredDraft, cloneTransformationSteps, closeStructureContextMenu, closeStructureContextMenuElement, configuredAssetPreviewHeight, countLeadingSpaces, defaultManualBufferLayout, defaultManualComplexFrame, defaultManualComplexOverlay, defaultManualFont, defaultManualFramedTileLayout, defaultManualFraming, defaultManualFramingTarget, defaultPrimaryViewForAsset, defaultTransformationStep, editorMode, expandSelectedTreePath, formatYamlBoolean, formatYamlFormulaScalar, formatYamlNullableScalar, formatYamlNumberScalar, formatYamlQuotedScalar, formatYamlScalar, hslToHex, initializePortPreviewSelections, integerValue, isAssetIdDirty, isBrowserAsset, isDefaultPreviewViewState, isSourceDirty, isSourcePathDirty, isTagCloudTab, loadAssetContent, loadAssetDetails, loadAssetMetadata, loadProjectFileContent, makeElement, manualBufferLayoutFromYaml, manualComplexFrameFromYaml, manualFontFromYaml, manualFramedTileLayoutFromYaml, manualPixelPaddingFromYaml, manualRenderOutputLengthUnit, manualTextPlacementFromYaml, materialCoefficientToPercent, materialOpacityToPercent, materialPreviewDisplayHex, materialPreviewFillColor, materializedBrickFallbackDraft, nextBrickGeometryConnectionKey, nextSourceDraftSequence, normalizeAssetRef, normalizeBrickGeometryConnection, normalizeHexColor, normalizeManualAdditionSymbol, normalizeManualCollageContentFit, normalizeManualComplexFrame, normalizeManualComplexOverlay, normalizeManualEmphasis, normalizeManualEnvironmentOverride, normalizeManualFont, normalizeManualFraming, normalizeManualImagePlacement, normalizeManualPhysicalPadding, normalizeManualPixelPadding, normalizeManualTextPlacement, normalizeManualTextStyle, normalizeMaterialCoefficient, normalizeMaterialOpacity, normalizePageFormatDistance, normalizePageFormatDistanceUnit, normalizePageFormatDpi, normalizePreviewViewState, normalizeRgbHexColor, normalizeRgbaHexColor, normalizeSceneDistance, normalizeSceneDistanceUnit, normalizeSceneEdgeShadingType, normalizeTransformationStep, normalizeVideoAnimationTimingDraft, normalizeVideoCameraFramingDraft, normalizeVideoCameraFramingTransitionDraft, normalizeVideoConnectionMotion, normalizeVideoConnectionStyleDraft, normalizeVideoExportProfileDraft, normalizeVideoFrameRelativeImagePlacementDraft, normalizeVideoFrameRelativeTextPlacementDraft, normalizeVideoFrameRelativeTextStyleDraft, normalizeVideoFrameSizeDraft, normalizeVideoImagePlacementDraft, normalizeVideoTargetSizeDraft, normalizeVideoTransitionAnimationDraft, normalizedDocumentExportOutputIntent, normalizedDocumentExportProfileDraft, normalizedMaterialDraft, normalizedMaterializedBrickDraft, normalizedOpacityPercent, normalizedSceneEnvironmentDraft, normalizedTransformationSteps, nullableTextValue, numberValue, opacityPercentToMaterialValue, pageFormatDistance, parseIndentedScalarBlock, parseMultiMaterialLines, parseYamlNullableScalar, parseYamlScalar, pendingStructuredDraft, portPreviewConnectionKey, portPreviewConnectionSelected, portPreviewEnact, portPreviewMainOpacity, portPreviewMatchingOpacity, portPreviewOptionsAreCurrent, portPreviewSelectionForGroup, portPreviewState, positionEditorTabContextMenu, positiveIntegerValue, previewModesForTab, previewRenderScale, previewViewModesForTab, projectFileKey, ratioToPercentString, removeRootYamlNode, renderManualEnumSelect, renderManualOutputNumberControl, renderManualOutputSubBox, renderManualRgbColorEditor, renderMaterialSwatch, renderSceneEdgeFixedSwatch, renderStructuredCheckbox, renderStructuredNumberInput, replaceOrInsertRootBlock, replaceOrInsertRootBlockAfterAny, replaceOrInsertRootScalar, replaceOrInsertRootScalarWithFormatter, replaceOrInsertRootScalarWithFormatterAfterAny, resetBamsStepPreviewQueue, resetMetadataDrafts, restoreMainPanelMode, rgbToHsl, rgbaHexFromRgbAndOpacity, rootYamlBlock, rootYamlScalarValue, saveTreeExpansion, sceneDistance, sceneDistanceFromDetail, sceneEdgeShadingTypes, selectedPortMap, selectedPreviewMode, serializeDocumentExportOutputIntentBlock, setMainPanelMode, sourcePathDraftName, splitRgbaHexColor, splitSimpleYamlFlowParts, stableStringHash, stripYamlInlineComment, structuredEditorAvailableForAsset, text, titleCase, updateTreeAssetTags, videoCameraFramingFromYaml, videoFrameRelativeImagePlacementFromYaml, videoFrameRelativeTextPlacementFromYaml, videoFrameSizeSourceObject, videoTimingFromYaml, zeroManualPhysicalPadding, zeroManualPixelPadding, zeroPageFormatPadding };
