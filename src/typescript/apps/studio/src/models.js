import { loadJson, sendJson } from "./api.ts";
import { clearStructuredDraftCaches, structuredEditorAvailableForAsset, applyAssetSourceMetadata, assetDetailData, assetFromRef, assetKey, assetSourceLocation, brickGeometryPreviewColor, cloneStructuredDraft, cloneTransformationSteps, configuredAssetPreviewHeight, defaultManualBufferLayout, defaultManualComplexOverlay, defaultManualFramedTileLayout, defaultManualFraming, isDefaultPreviewViewState, loadAssetContent, loadProjectFileContent, makeElement, manualBufferLayoutFromYaml, manualComplexFrameFromYaml, manualFramedTileLayoutFromYaml, manualPixelPaddingFromYaml, nextSourceDraftSequence, normalizeAssetRef, normalizeHexColor, normalizeManualAdditionSymbol, normalizeManualCollageContentFit, normalizeManualComplexFrame, normalizeManualComplexOverlay, normalizeManualEnvironmentOverride, normalizeManualFraming, normalizeManualPixelPadding, normalizeRgbaHexColor, pendingStructuredDraft, portPreviewEnact, portPreviewMainOpacity, portPreviewMatchingOpacity, previewRenderScale, renderManualEnumSelect, renderManualRgbColorEditor, renderSceneEdgeFixedSwatch, renderStructuredCheckbox, renderStructuredNumberInput, sceneEdgeShadingTypes, videoFrameRelativeTextPlacementFromYaml, zeroManualPixelPadding } from "./foundation.js";
import { defaultGeneratedObjectSize, elements, generatedPreviewAssetTypes, minAssetPreviewHeight, state } from "./state.js";
import { applyAssetTagState, assetCardPreviewDimensions, assetReferenceDetail, cloneScenePresetDraft, defaultManualAdditionSymbol, defaultManualCountLabel, defaultManualEdgeStyle, defaultManualRenderOutput, defaultManualRenderStyle, defaultManualScenePresetId, findKnownAsset, loadAssetAnnotations, makeSourceTab, manualCountLabelFromYaml, manualRenderOutputFromYaml, normalizeManualBufferPresentation, normalizeManualCountLabel, normalizeManualRenderOutput, normalizeManualRenderStyleSet, normalizeManualSubassembly, normalizeVideoBufferPopupDraft, normalizeVideoCameraDraft, normalizeVideoConnectionStylesDraft, normalizeVideoOverlayTextDraft, normalizeVideoSubassemblyRotationDraft, normalizedBrickGeometryDraft, normalizedSceneEdgeStyleDraft, normalizedScenePresetDraft, portPreviewMatchingColor, portPreviewSelectedMatches, previewElementAsset, previewViewStateForTab, renderSceneEdgeCommonFieldsForManual, renderSceneOpacityEditor, resetBamsStepInspection, sceneEdgeStyleDraftFromDetail, sceneEnvironmentDraftFromDetail, serializeSimpleYamlDocument, syncTabDirty, videoBufferPopupFromYaml, videoCameraFromYaml, videoConnectionStylesFromYaml, videoExportProfileSourceObject, videoFrameRelativeTextStyleFromYaml, videoSubassemblyRotationFromYaml, videoTransitionAnimationFromYaml } from "./values.js";

async function loadAssetPreview(asset, dimensions, options = {}) {
  if (options.portPreview && options.tab) {
    return sendJson(
      "/api/previews/brick-geometry/ports/draft",
      portPreviewRequestPayload(options.tab, dimensions, options),
    );
  }
  if (typeof options.draftContent === "string") {
    const payload = {
      asset_ref: asset.asset_ref,
      updated_content: options.draftContent,
      original_model: options.originalModel,
      brick_profile: options.brickProfile,
      port_arrows: options.portArrows,
      ...options.rendererSelection,
      preview_width: dimensions.width,
      preview_height: dimensions.height,
      preview_scale: dimensions.scale,
    };
    if (asset.asset_type === "brick-geometry") {
      payload.preview_color = brickGeometryPreviewColor();
    }
    if (generatedPreviewAssetTypes.has(asset.asset_type) && !payload.materialized_brick_id) {
      payload.preview_color = brickGeometryPreviewColor();
      payload.generated_object_shape = options.generatedObjectShape || "cube";
      payload.generated_object_size =
        options.generatedObjectSize || defaultGeneratedObjectSize;
    }
    const viewState = options.viewState || null;
    if (viewState && !isDefaultPreviewViewState(viewState)) {
      payload.preview_view_mode = viewState.mode;
      payload.preview_yaw = viewState.yaw;
      payload.preview_pitch = viewState.pitch;
    }
    return sendJson("/api/previews/asset/draft", payload, options.signal);
  }
  const params = new URLSearchParams({
    library_id: asset.library_id,
    asset_type: asset.asset_type,
    asset_id: asset.asset_id,
    preview_width: String(dimensions.width),
    preview_height: String(dimensions.height),
    preview_scale: String(dimensions.scale),
  });
  if (asset.asset_type === "brick-geometry") {
    params.set("preview_color", brickGeometryPreviewColor());
  }
  if (generatedPreviewAssetTypes.has(asset.asset_type)) {
    params.set("preview_color", brickGeometryPreviewColor());
    params.set("generated_object_shape", options.generatedObjectShape || "cube");
    params.set(
      "generated_object_size",
      String(options.generatedObjectSize || defaultGeneratedObjectSize),
    );
  }
  const viewState = options.viewState || null;
  if (viewState && !isDefaultPreviewViewState(viewState)) {
    params.set("preview_view_mode", viewState.mode);
    params.set("preview_yaw", String(viewState.yaw));
    params.set("preview_pitch", String(viewState.pitch));
  }
  return loadJson(`/api/previews/asset?${params.toString()}`);
}

function previewDimensionsForElement(element) {
  if (element.classList.contains("asset-card-preview")) {
    return assetCardPreviewDimensions(previewElementAsset(element));
  }
  // Match the image area inside the viewport border.
  const width = element.clientWidth || elements.assetList.clientWidth || 360;
  const height = element.clientHeight || configuredAssetPreviewHeight();
  return {
    width: Math.max(96, width),
    height: Math.max(minAssetPreviewHeight, height),
    scale: previewRenderScale(),
  };
}

export async function readStructuredSource(tab) {
  const sequence = tab.sourceDraftSequence;
  if (tab.fileRef?.kind === "studio-config") {
    const result = await sendJson("/api/config-files/check-update", {
      config_ref: tab.fileRef, updated_content: tab.content,
    });
    if (sequence !== tab.sourceDraftSequence) throw new Error("Source changed during validation.");
    tab.diagnostics = result.diagnostics;
    if (!result.detail) throw new Error(result.diagnostics[0]?.message || "Invalid configuration.");
    tab.studioDraft = result.detail;
    tab.sourceNeedsParsing = false;
    return;
  }
  const result = await sendJson("/api/assets/render-structured-source", {
    asset_ref: tab.asset.asset_ref,
    content: tab.content,
  });
  if (sequence !== tab.sourceDraftSequence || result.content !== tab.content) {
    throw new Error("Source changed during validation.");
  }
  if (!result.data || !Object.keys(result.data).length) {
    throw new Error("Missing structured editor data.");
  }
  clearStructuredDraftCaches(tab);
  tab.details = { ...tab.details, data: result.data };
  if (Array.isArray(result.data.tags)) tab.tagDraft = result.data.tags;
  tab.sourceNeedsParsing = false;
}

async function restoreAssetTab(assetRef, primaryView = null, fallback = {}) {
  const normalizedRef = normalizeAssetRef(assetRef);
  const asset =
    findKnownAsset(normalizedRef) ||
    assetFromRef(normalizedRef, {
      source_filename: fallback.source_filename || assetRef.source_filename,
      source_location: fallback.source_location || assetRef.source_location,
      structural_parent: fallback.structural_parent || assetRef.structural_parent,
      capabilities: fallback.capabilities || assetRef.capabilities,
      tags: fallback.tags || assetRef.tags || [],
    });
  const tabId = assetKey(asset);
  if (state.openTabs.some((candidate) => candidate.tabId === tabId)) {
    return;
  }
  const tab = makeSourceTab({
    tabId,
    scope: "asset",
    asset,
    sourceFilename: asset.source_filename,
    sourceLocation: asset.source_location,
    structuralParent: asset.structural_parent,
    capabilities: asset.capabilities,
    primaryView,
    previewMode: fallback.preview_mode,
    previewView: fallback.preview_view,
    generatedObjectShape: fallback.generated_object_shape,
    rendererBrick: fallback.renderer_brick,
    rendererScene: fallback.renderer_scene,
  });
  state.openTabs.push(tab);
  await reloadTabSource(tab);
  if (typeof fallback.content === "string") {
    tab.content = fallback.content;
    if (Array.isArray(fallback.tags)) {
      tab.tagDraft = fallback.tags;
    }
    if (tab.content !== tab.originalContent && structuredEditorAvailableForAsset(asset)) {
      tab.sourceNeedsParsing = true;
      try {
        await readStructuredSource(tab);
      } catch (error) {
        tab.primaryView = "source";
        tab.sourceParseError = error.message;
      }
    }
  }
  if (typeof fallback.source_path_draft === "string") {
    tab.sourcePathRenameName = fallback.source_path_draft;
  }
  if (typeof fallback.asset_id_draft === "string") {
    tab.assetIdRenameName = fallback.asset_id_draft;
  }
  syncTabDirty(tab);
}

export async function restoreStudioDraft(tab) {
  if (tab.fileRef?.kind !== "studio-config") return;
  try {
    await readStructuredSource(tab);
    delete tab.sourceParseError;
  } catch (error) {
    tab.sourceParseError = error.message;
    tab.sourceNeedsParsing = true;
    tab.primaryView = "source";
  }
}

async function reloadTabSource(tab) {
  try {
    const source =
      tab.scope === "config-file"
        ? await loadProjectFileContent(tab.fileRef)
        : await loadAssetContent(tab.asset);
    tab.content = source.content;
    tab.originalContent = source.content;
    tab.sourceFile = source.source_file;
    tab.sourceFilename = source.source_filename;
    if (tab.scope === "asset") {
      applyAssetSourceMetadata(tab, source);
    }
    resetBamsStepInspection(tab);
    if (tab.scope === "asset") {
      await loadAssetAnnotations(tab);
    }
    tab.status = "Source loaded.";
    tab.diagnostics = [];
    await restoreStudioDraft(tab);
  } catch (error) {
    tab.content = "";
    tab.originalContent = "";
    tab.status = "Source restore failed.";
    tab.diagnostics = [
      {
        severity: "error",
        message: error.message,
      },
    ];
    tab.primaryView = "diagnostics";
  }
}

function updateTabAfterAssetMutation(tab, result) {
  if (typeof result.updated_content === "string") {
    nextSourceDraftSequence(tab);
    tab.content = result.updated_content;
    tab.originalContent = result.updated_content;
    resetBamsStepInspection(tab);
  }
  if (result.updated_asset_ref) {
    tab.asset = assetFromRef(result.updated_asset_ref, {
      ...tab.asset,
      asset_ref: result.updated_asset_ref,
      source_filename: result.source_filename || tab.asset.source_filename,
      tags: tab.tagDraft || result.updated_asset?.tags || tab.asset.tags || [],
    });
    tab.tabId = assetKey(tab.asset);
    state.activeTabId = tab.tabId;
  }
  if (result.updated_asset) {
    applyAssetTagState(
      tab,
      tab.tagDraft || result.updated_asset.tags || tab.asset.tags || [],
    );
    tab.asset.source_filename =
      result.updated_asset.source_filename || tab.asset.source_filename;
  }
  if (result.source_filename) {
    tab.sourceFilename = result.source_filename;
    tab.asset.source_filename = result.source_filename;
  }
  if (result.changes?.path?.target_name) {
    tab.sourceLocation = {
      ...(tab.sourceLocation || tab.asset.source_location || {}),
      path_kind: result.changes.path.path_kind || result.path_kind || "file",
      source_name: result.changes.path.target_name,
      source_path: result.target_path || result.source_path || null,
    };
    tab.asset.source_location = tab.sourceLocation;
    if (tab.sourceLocation.path_kind === "file") {
      tab.sourceFilename = result.changes.path.target_name;
      tab.asset.source_filename = result.changes.path.target_name;
    }
  }
  tab.assetIdRenameName = tab.asset.asset_id;
  tab.sourcePathRenameName = assetSourceLocation(tab)?.source_name || tab.sourceFilename;
  syncTabDirty(tab);
  state.selectedAssetKey = assetKey(tab.asset);
  state.selectedBrowserItemKey = `asset:${state.selectedAssetKey}`;
}

function renderManualEdgeStyleEditor(tab, edgeStyle, onChange) {
  const wrapper = makeElement("div", { className: "manual-style-inline-section" });
  wrapper.appendChild(makeElement("h4", { text: "Edge style" }));
  wrapper.appendChild(
    renderStructuredCheckbox("Override edges", Boolean(edgeStyle), (checked) => {
      onChange(
        checked ? defaultManualEdgeStyle() : null,
        `Edge override ${checked ? "enabled" : "disabled"}.`,
      );
    }),
  );
  if (!edgeStyle) {
    return wrapper;
  }
  let current = normalizedSceneEdgeStyleDraft(edgeStyle);
  const apply = (next, status, options = {}) => {
    current = normalizedSceneEdgeStyleDraft(next);
    onChange(current, status, options);
  };
  const emit = (patch, status, options = { rerender: false }) => {
    apply({ ...current, ...patch }, status, options);
  };
  const controls = makeElement("div", { className: "scene-edge-editor manual-edge-style-editor" });
  const typeCell = makeElement("div", { className: "preset-type-cell" });
  typeCell.appendChild(
    renderManualEnumSelect(
      "Type",
      sceneEdgeShadingTypes(),
      current.shadingType,
      (value) =>
        apply({ ...current, shadingType: value }, "Edge shading updated."),
    ),
  );
  controls.appendChild(typeCell);
  const detailFields = makeElement("div", { className: "scene-edge-detail-fields" });
  if (current.shadingType === "fixed") {
    detailFields.appendChild(
      renderManualRgbColorEditor("Color", current.fixedColor, (color, status, options) =>
        emit({ fixedColor: color }, status, options),
      ),
    );
    detailFields.appendChild(
      renderSceneOpacityEditor(tab, current.fixedOpacity, (opacity) =>
        emit({ fixedOpacity: opacity }, "Edge opacity updated."),
      ),
    );
  } else if (current.shadingType === "relative") {
    detailFields.appendChild(
      renderStructuredNumberInput(
        "Lightness delta",
        current.lightnessDelta,
        { min: "-1", max: "1", step: "0.05" },
        (value) => emit({ lightnessDelta: value }, "Edge lightness updated."),
      ),
    );
  }
  detailFields.appendChild(renderSceneEdgeCommonFieldsForManual(current, apply));
  controls.appendChild(detailFields);
  wrapper.appendChild(controls);
  return wrapper;
}

function videoExportProfileSourceWithDraft(draft) {
  return `${serializeSimpleYamlDocument(videoExportProfileSourceObject(draft)).join("\n")}\n`;
}

function manualAnimationStyleDraft(tab) {
  const pending = pendingStructuredDraft(tab, "manual-animation-style");
  if (pending) {
    return cloneManualAnimationStyleDraft(pending);
  }
  const cached = tab.companionState?.manualAnimationStyleDraft;
  if (cached?.content === tab.content) {
    return cloneManualAnimationStyleDraft(cached.draft);
  }
  const data = assetDetailData(tab) || {};
  const draft = normalizeManualAnimationStyleDraft({
    id: tab.asset?.asset_id || data.id || "",
    description: data.description ?? "",
    tags: data.tags || tab.asset?.tags || [],
    manualStyleId:
      data.manual_style?.asset_id || data.manual_style || data.manual_style_id || "",
    connections: videoConnectionStylesFromYaml(data.connections),
    subassemblyRotation: videoSubassemblyRotationFromYaml(
      data.subassembly_rotation,
    ),
    bufferPopup: videoBufferPopupFromYaml(data.buffer_popup),
    overlayText: videoOverlayTextFromYaml(data.overlay_text),
    camera: videoCameraFromYaml(data.camera),
    tagOverrides: manualAnimationTagOverridesFromYaml(data.tag_overrides),
  });
  tab.companionState ||= {};
  tab.companionState.manualAnimationStyleDraft = {
    content: tab.content,
    draft: cloneManualAnimationStyleDraft(draft),
  };
  return draft;
}

function normalizeManualAnimationStyleDraft(draft = {}) {
  return {
    id: draft.id || "",
    description: String(draft.description ?? ""),
    tags: Array.isArray(draft.tags) ? draft.tags : [],
    manualStyleId: String(draft.manualStyleId || ""),
    connections: normalizeVideoConnectionStylesDraft(draft.connections),
    subassemblyRotation: normalizeVideoSubassemblyRotationDraft(
      draft.subassemblyRotation,
    ),
    bufferPopup: normalizeVideoBufferPopupDraft(draft.bufferPopup),
    overlayText: normalizeVideoOverlayTextDraft(draft.overlayText),
    camera: normalizeVideoCameraDraft(draft.camera),
    tagOverrides: Array.isArray(draft.tagOverrides)
      ? draft.tagOverrides.map((item) => normalizeManualAnimationTagOverrideDraft(item))
      : [],
  };
}

function cloneManualAnimationStyleDraft(draft) {
  return JSON.parse(JSON.stringify(normalizeManualAnimationStyleDraft(draft)));
}

function videoOverlayTextFromYaml(value = {}) {
  return normalizeVideoOverlayTextDraft({
    durationSeconds: value?.duration_seconds ?? "0",
    style: videoFrameRelativeTextStyleFromYaml(value?.style),
    placement: videoFrameRelativeTextPlacementFromYaml(
      value?.placement || { anchor: "center" },
    ),
    animation: videoTransitionAnimationFromYaml(value?.animation, "0.35"),
  });
}

function manualAnimationTagOverridesFromYaml(value = {}) {
  if (!value || typeof value !== "object") {
    return [];
  }
  return Object.entries(value).map(([tag, override]) =>
    normalizeManualAnimationTagOverrideDraft({
      tag,
      connections: override?.connections
        ? videoConnectionStylesFromYaml(override.connections)
        : null,
      subassemblyRotation: override?.subassembly_rotation
        ? videoSubassemblyRotationFromYaml(override.subassembly_rotation)
        : null,
      bufferPopup: override?.buffer_popup
        ? videoBufferPopupFromYaml(override.buffer_popup)
        : null,
      overlayText: override?.overlay_text
        ? videoOverlayTextFromYaml(override.overlay_text)
        : null,
      camera: override?.camera ? videoCameraFromYaml(override.camera) : null,
    }),
  );
}

function normalizeManualAnimationTagOverrideDraft(value = {}) {
  return {
    tag: String(value?.tag || "tag"),
    connections: value?.connections
      ? normalizeVideoConnectionStylesDraft(value.connections)
      : null,
    subassemblyRotation: value?.subassemblyRotation
      ? normalizeVideoSubassemblyRotationDraft(value.subassemblyRotation)
      : null,
    bufferPopup: value?.bufferPopup
      ? normalizeVideoBufferPopupDraft(value.bufferPopup)
      : null,
    overlayText: value?.overlayText
      ? normalizeVideoOverlayTextDraft(value.overlayText)
      : null,
    camera: value?.camera ? normalizeVideoCameraDraft(value.camera) : null,
  };
}

function manualStyleFallbackDraft(tab) {
  const scenePresetId = defaultManualScenePresetId(tab);
  return normalizedManualStyleDraft({
    subassembly: {
      scenePresetId,
      output: defaultManualRenderOutput(),
      background: "#FFFFFFFF",
      framing: defaultManualFraming(),
      environment: { floorColor: "#F2F2F2" },
    },
    buffer: {
      view: {
        kind: "counted",
      },
      scenePresetId: "",
      environment: { floorColor: null },
      tileOutput: null,
      tileBackground: null,
      tileFraming: null,
      tileScaleMode: "same-scale-step",
      presentation: defaultManualBufferPresentation("collage", {
        countLabel: defaultManualCountLabel({ fontSizePx: "42" }),
        collageOutput: defaultManualRenderOutput(),
      }),
    },
    repetition: {
      presentation: "counted-addition",
      hideOriginal: false,
      countLabel: defaultManualCountLabel(),
      additionSymbol: defaultManualAdditionSymbol(),
      scenePresetId: "",
      environment: { floorColor: null },
      tileOutput: null,
      tileBackground: null,
      tileFraming: null,
      frame: null,
      collageOutput: defaultManualRenderOutput(),
      collageContentFit: "shrink-to-fit",
      collageBackground: null,
      collagePadding: zeroManualPixelPadding(),
    },
    complex: defaultManualComplex(),
    renderStyle: {
      default: defaultManualRenderStyle(),
      new: defaultManualRenderStyle(),
      old: {
        emphasis: {
          type: "faded",
          targetColor: "#DBDBDB",
          coefficient: "0.7",
        },
        edgeStyle: null,
      },
      enactmentBase: {
        emphasis: {
          type: "faded",
          targetColor: "#DBDBDB",
          coefficient: "0.25",
        },
        edgeStyle: null,
      },
      enactmentMoving: defaultManualRenderStyle(),
    },
  });
}

function manualBufferPresentationFromYaml(value = {}, legacyView = {}) {
  const type = value.type === "framed-tiles" ? "framed-tiles" : "collage";
  const layout = value.layout || legacyView.layout;
  return defaultManualBufferPresentation(type, {
    tile: value.tile
      ? {
          frame: value.tile.frame ? manualComplexFrameFromYaml(value.tile.frame) : null,
        }
      : null,
    layout:
      type === "framed-tiles"
        ? manualFramedTileLayoutFromYaml(layout)
        : manualBufferLayoutFromYaml(layout),
    frame: value.frame ? manualComplexFrameFromYaml(value.frame) : null,
    countLabel: manualCountLabelFromYaml(value.count_label),
    collageOutput: manualRenderOutputFromYaml(value.collage_output, null),
    collageContentFit: value.collage_content_fit || "shrink-to-fit",
    collageBackground: value.collage_background || null,
    collagePadding: manualPixelPaddingFromYaml(value.collage_padding),
  });
}

function normalizedManualStyleDraft(draft = {}) {
  const buffer = normalizeManualBuffer(draft.buffer);
  const repetition = normalizeManualRepetition(draft.repetition);
  return {
    subassembly: normalizeManualSubassembly(draft.subassembly),
    buffer,
    repetition,
    complex: normalizeManualComplex(draft.complex, buffer, repetition),
    renderStyle: normalizeManualRenderStyleSet(draft.renderStyle),
  };
}

function normalizeManualBuffer(value = {}) {
  value ||= {};
  return {
    view: {
      kind: value.view?.kind === "loose" ? "loose" : "counted",
    },
    scenePresetId: value.scenePresetId || "",
    environment: normalizeManualEnvironmentOverride(value.environment),
    tileOutput: value.tileOutput ? normalizeManualRenderOutput(value.tileOutput) : null,
    tileBackground: value.tileBackground
      ? normalizeRgbaHexColor(value.tileBackground) || "#FFFFFFFF"
      : null,
    tileFraming: value.tileFraming ? normalizeManualFraming(value.tileFraming) : null,
    tileScaleMode:
      value.tileScaleMode === "fit-each" ? "fit-each" : "same-scale-step",
    presentation: normalizeManualBufferPresentation(value.presentation),
  };
}

function normalizeManualRepetition(value = {}) {
  value ||= {};
  const presentation = [
    "multiplication",
    "counted-addition",
    "loose-addition",
  ].includes(value.presentation)
    ? value.presentation
    : "counted-addition";
  return {
    presentation,
    hideOriginal: Boolean(value.hideOriginal),
    countLabel: normalizeManualCountLabel(value.countLabel),
    additionSymbol: normalizeManualAdditionSymbol(value.additionSymbol),
    scenePresetId: value.scenePresetId || "",
    environment: normalizeManualEnvironmentOverride(value.environment),
    tileOutput: value.tileOutput ? normalizeManualRenderOutput(value.tileOutput) : null,
    tileBackground: value.tileBackground
      ? normalizeRgbaHexColor(value.tileBackground) || "#FFFFFFFF"
      : null,
    tileFraming: value.tileFraming ? normalizeManualFraming(value.tileFraming) : null,
    frame: value.frame ? normalizeManualComplexFrame(value.frame) : null,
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

function defaultManualComplex(buffer = null, repetition = null) {
  return normalizeManualComplex({
    allow: false,
    repetitionWithSubassembly: false,
    buffer,
    repetition,
    baseMarginRatio: "0.1",
    bufferOverlay: defaultManualComplexOverlay("buffer"),
    repetitionOverlay: defaultManualComplexOverlay("repetition"),
  });
}

function normalizeManualComplex(value = {}, fallbackBuffer = null, fallbackRepetition = null) {
  value ||= {};
  return {
    allow: Boolean(value.allow),
    repetitionWithSubassembly: Boolean(value.repetitionWithSubassembly),
    buffer: normalizeManualBuffer(value.buffer || cloneStructuredDraft(fallbackBuffer)),
    repetition: normalizeManualRepetition(
      value.repetition || cloneStructuredDraft(fallbackRepetition),
    ),
    baseMarginRatio: String(value.baseMarginRatio ?? "0.1"),
    bufferOverlay: normalizeManualComplexOverlay(
      value.bufferOverlay || defaultManualComplexOverlay("buffer"),
    ),
    repetitionOverlay: normalizeManualComplexOverlay(
      value.repetitionOverlay || defaultManualComplexOverlay("repetition"),
    ),
  };
}

function defaultManualBufferPresentation(type = "collage", previous = {}) {
  previous ||= {};
  const normalizedType = type === "framed-tiles" ? "framed-tiles" : "collage";
  return normalizeManualBufferPresentation({
    type: normalizedType,
    tile:
      normalizedType === "framed-tiles"
        ? previous.tile || { frame: null }
        : null,
    layout:
      normalizedType === "framed-tiles"
        ? defaultManualFramedTileLayout(previous.layout?.type, previous.layout)
        : defaultManualBufferLayout(previous.layout?.type, previous.layout),
    frame: previous.frame || null,
    countLabel: previous.countLabel || defaultManualCountLabel(),
    collageOutput:
      previous.collageOutput === undefined
        ? null
        : previous.collageOutput,
    collageContentFit: previous.collageContentFit || "shrink-to-fit",
    collageBackground: previous.collageBackground || null,
    collagePadding: previous.collagePadding || zeroManualPixelPadding(),
  });
}

function brickGeometryDetailDataFromDraft(tab, draft) {
  const normalized = normalizedBrickGeometryDraft(draft);
  return {
    filename: normalized.filename,
    model_file: normalized.filename,
    bevel_radius_mm: normalized.bevel_radius_mm,
    print_direction: normalized.print_direction,
    offset_steps: cloneTransformationSteps(normalized.offsetSteps),
    connections: normalized.connections.map((connection) => ({
      name: connection.name,
      connection_port_id: connection.connectionPortId,
      port: assetReferenceDetail(tab, "connection-port", connection.connectionPortId),
      offset_steps: cloneTransformationSteps(connection.offsetSteps),
    })),
  };
}

function scenePresetDraft(tab) {
  const pending = pendingStructuredDraft(tab, "scene-preset");
  if (pending) {
    return cloneScenePresetDraft(pending);
  }
  return scenePresetFallbackDraft(tab);
}

function scenePresetFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return normalizedScenePresetDraft({
    cameraPresetId: data.camera?.asset_id || data.camera_preset_id || "",
    lightingPresetId: data.lighting?.asset_id || data.lighting_preset_id || "",
    previewRendererPresetId: data.preview_renderer_preset_id,
    exportRendererPresetId: data.export_renderer_preset_id,
    environment: sceneEnvironmentDraftFromDetail(data.environment),
    edgeStyle: sceneEdgeStyleDraftFromDetail(data.edge_style),
  });
}

function refreshSceneEdgeSwatches(tab) {
  document
    .querySelectorAll(`[data-scene-edge-swatch-tab-id="${CSS.escape(tab.tabId)}"]`)
    .forEach((element) => {
      const draft = scenePresetDraft(tab);
      element.replaceWith(renderSceneEdgeFixedSwatch(tab, draft));
    });
}

function portPreviewRequestPayload(tab, dimensions, options = {}) {
  const viewState = options.viewState || previewViewStateForTab(tab);
  const variant = normalizePortPreviewVariant(options.portPreviewVariant, tab);
  const payload = {
    asset_ref: tab.asset.asset_ref,
    updated_content: options.draftContent || tab.content,
    preview_width: dimensions.width,
    preview_height: dimensions.height,
    preview_scale: dimensions.scale,
    preview_color: brickGeometryPreviewColor(),
    matching_preview_color: variant.matchingColor,
    main_opacity: variant.mainOpacity,
    matching_opacity: variant.matchingOpacity,
    enact: variant.enact,
    matches: variant.matches,
  };
  if (viewState && !isDefaultPreviewViewState(viewState)) {
    payload.preview_view_mode = viewState.mode;
    payload.preview_yaw = viewState.yaw;
    payload.preview_pitch = viewState.pitch;
  }
  return payload;
}

function normalizePortPreviewVariant(variant, tab) {
  const source =
    variant && typeof variant === "object" ? variant : portPreviewVariant(tab);
  const mainOpacity = Number(source.mainOpacity);
  const matchingOpacity = Number(source.matchingOpacity);
  const matchingColor = normalizeHexColor(source.matchingColor);
  return {
    mainOpacity: Number.isFinite(mainOpacity)
      ? Math.max(0, Math.min(1, mainOpacity))
      : portPreviewMainOpacity(tab),
    matchingOpacity: Number.isFinite(matchingOpacity)
      ? Math.max(0, Math.min(1, matchingOpacity))
      : portPreviewMatchingOpacity(tab),
    matchingColor: matchingColor || portPreviewMatchingColor(tab),
    enact: Boolean(source.enact),
    matches: Array.isArray(source.matches)
      ? source.matches.map((match) => ({ ...match }))
      : [],
  };
}

function portPreviewVariant(tab) {
  return {
    mainOpacity: portPreviewMainOpacity(tab),
    matchingOpacity: portPreviewMatchingOpacity(tab),
    matchingColor: portPreviewMatchingColor(tab),
    enact: portPreviewEnact(tab),
    matches: portPreviewSelectedMatches(tab),
  };
}

export { brickGeometryDetailDataFromDraft, cloneManualAnimationStyleDraft, defaultManualBufferPresentation, loadAssetPreview, manualAnimationStyleDraft, manualBufferPresentationFromYaml, manualStyleFallbackDraft, normalizeManualAnimationStyleDraft, normalizeManualAnimationTagOverrideDraft, normalizeManualComplex, normalizedManualStyleDraft, portPreviewVariant, previewDimensionsForElement, refreshSceneEdgeSwatches, reloadTabSource, renderManualEdgeStyleEditor, restoreAssetTab, scenePresetDraft, updateTabAfterAssetMutation };
