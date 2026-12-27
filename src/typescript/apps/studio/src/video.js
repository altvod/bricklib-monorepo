import { assetDetailData, cloneStructuredDraft, defaultManualComplexOverlay, integerValue, manualComplexFrameFromYaml, manualPixelPaddingFromYaml, manualTextPlacementFromYaml, normalizeManualAdditionSymbol, normalizeManualComplexOverlay, normalizeManualEmphasis, normalizeManualEnvironmentOverride, normalizeManualFont, normalizeManualFraming, normalizeManualImagePlacement, normalizeManualTextPlacement, normalizeManualTextStyle, normalizeRgbaHexColor, normalizeVideoAnimationTimingDraft, normalizeVideoCameraFramingDraft, normalizeVideoCameraFramingTransitionDraft, normalizeVideoConnectionStyleDraft, normalizeVideoFrameRelativeImagePlacementDraft, normalizeVideoFrameRelativeTextPlacementDraft, normalizeVideoFrameRelativeTextStyleDraft, normalizeVideoImagePlacementDraft, normalizeVideoTargetSizeDraft, normalizeVideoTransitionAnimationDraft, nullableTextValue, numberValue, pendingStructuredDraft, positiveIntegerValue } from "./foundation.js";
import { manualBufferPresentationFromYaml, manualStyleFallbackDraft, normalizeManualAnimationStyleDraft, normalizeManualAnimationTagOverrideDraft, normalizedManualStyleDraft } from "./models.js";
import { knownAssetsOfType, assetReferenceDetail, manualCountLabelFromYaml, manualRenderOutputFromYaml, manualTextStyleFromYaml, normalizeManualRenderStyle, normalizeVideoBufferPopupDraft, normalizeVideoCameraDraft, normalizeVideoConnectionStylesDraft, normalizeVideoLayerDraft, normalizeVideoOverlayTextDraft, normalizeVideoSubassemblyRotationDraft, parseSimpleYamlDocument, sceneEdgeStyleDraftFromDetail, serializeSimpleYamlDocument } from "./values.js";

function manualAnimationStyleSourceWithDraft(draft) {
  return `${serializeSimpleYamlDocument(manualAnimationStyleSourceObject(draft)).join("\n")}\n`;
}

function manualAnimationStyleSourceObject(draft) {
  const normalized = normalizeManualAnimationStyleDraft(draft);
  return {
    id: normalized.id,
    description: nullableTextValue(normalized.description) || undefined,
    manual_style: nullableTextValue(normalized.manualStyleId) || undefined,
    connections: videoConnectionStylesSourceObject(normalized.connections),
    subassembly_rotation: videoSubassemblyRotationSourceObject(
      normalized.subassemblyRotation,
    ),
    buffer_popup: videoBufferPopupSourceObject(normalized.bufferPopup),
    overlay_text: videoOverlayTextSourceObject(normalized.overlayText),
    camera: videoCameraSourceObject(normalized.camera),
    tag_overrides:
      normalized.tagOverrides.length > 0
        ? manualAnimationTagOverridesSourceObject(normalized.tagOverrides)
        : undefined,
    tags: normalized.tags,
  };
}

function manualAnimationStyleDetailDataFromDraft(tab, draft) {
  const normalized = normalizeManualAnimationStyleDraft(draft);
  return {
    id: normalized.id,
    description: nullableTextValue(normalized.description),
    tags: normalized.tags,
    manual_style: normalized.manualStyleId
      ? assetReferenceDetail(tab, "manual-style", normalized.manualStyleId)
      : null,
    connections: videoConnectionStylesSourceObject(normalized.connections),
    subassembly_rotation: videoSubassemblyRotationSourceObject(
      normalized.subassemblyRotation,
    ),
    buffer_popup: videoBufferPopupSourceObject(normalized.bufferPopup),
    overlay_text: videoOverlayTextSourceObject(normalized.overlayText),
    camera: videoCameraSourceObject(normalized.camera),
    tag_overrides: manualAnimationTagOverridesSourceObject(
      normalized.tagOverrides,
    ),
  };
}

function defaultVideoConnectionStylesDraft() {
  return normalizeVideoConnectionStylesDraft({});
}

function videoConnectionStylesSourceObject(value) {
  const normalized = normalizeVideoConnectionStylesDraft(value);
  return {
    direct: videoConnectionStyleSourceObject(normalized.direct),
    enacted: videoConnectionStyleSourceObject(normalized.enacted),
  };
}

function videoConnectionStyleSourceObject(value) {
  const normalized = normalizeVideoConnectionStyleDraft(value);
  return {
    timing: videoTimingSourceObject(normalized.timing),
    motion: normalized.motion,
  };
}

function defaultVideoSubassemblyRotationDraft() {
  return normalizeVideoSubassemblyRotationDraft({});
}

function videoSubassemblyRotationSourceObject(value) {
  const normalized = normalizeVideoSubassemblyRotationDraft(value);
  return {
    ...videoConnectionStyleSourceObject(normalized),
    pause_seconds: numberValue(normalized.pauseSeconds, 0),
  };
}

function videoTimingSourceObject(value) {
  const normalized = normalizeVideoAnimationTimingDraft(value);
  return {
    duration_seconds: numberValue(normalized.durationSeconds, 0),
    easing: normalized.easing,
  };
}

function videoTransitionAnimationSourceObject(value) {
  const normalized = normalizeVideoTransitionAnimationDraft(value);
  return {
    enter: normalized.enter,
    exit: normalized.exit,
    timing: videoTimingSourceObject(normalized.timing),
    slide_distance_ratio: percentValueToRatio(
      normalized.slideDistancePercent,
      40 / 1080,
    ),
  };
}

function defaultVideoBufferPopupDraft() {
  return normalizeVideoBufferPopupDraft({});
}

function videoBufferPopupSourceObject(value) {
  const normalized = normalizeVideoBufferPopupDraft(value);
  return {
    max_frame_ratio: numberValue(normalized.maxFrameRatio, 0.35),
    placement: videoFrameRelativeImagePlacementSourceObject(normalized.placement),
    animation: videoTransitionAnimationSourceObject(normalized.animation),
    background: normalized.background || undefined,
  };
}

function defaultVideoOverlayTextDraft() {
  return normalizeVideoOverlayTextDraft({});
}

function videoOverlayTextSourceObject(value) {
  const normalized = normalizeVideoOverlayTextDraft(value);
  return {
    duration_seconds: numberValue(normalized.durationSeconds, 0),
    style: videoFrameRelativeTextStyleSourceObject(normalized.style),
    placement: videoFrameRelativeTextPlacementSourceObject(normalized.placement),
    animation: videoTransitionAnimationSourceObject(normalized.animation),
  };
}

function defaultVideoCameraDraft() {
  return normalizeVideoCameraDraft({});
}

function videoCameraSourceObject(value) {
  const normalized = normalizeVideoCameraDraft(value);
  return {
    mode: normalized.mode,
    timing: videoTimingSourceObject(normalized.timing),
    framing: videoCameraFramingSourceObject(normalized.framing),
  };
}

function defaultVideoCameraFramingDraft() {
  return normalizeVideoCameraFramingDraft({});
}

function videoCameraFramingSourceObject(value) {
  const normalized = normalizeVideoCameraFramingDraft(value);
  return {
    mode: normalized.mode,
    key_tags: normalized.keyTags,
    margin_ratio: numberValue(normalized.marginRatio, 0.12),
    include_motion_extents: normalized.includeMotionExtents,
    transition: videoCameraFramingTransitionSourceObject(normalized.transition),
  };
}

function defaultVideoCameraFramingTransitionDraft(mode = "cut", previous = {}) {
  return normalizeVideoCameraFramingTransitionDraft({
    mode,
    durationSeconds: previous.durationSeconds || "0",
    leadSeconds: previous.leadSeconds || "0",
  });
}

function videoCameraFramingTransitionSourceObject(value) {
  const normalized = normalizeVideoCameraFramingTransitionDraft(value);
  const result = { mode: normalized.mode };
  if (normalized.mode === "linear") {
    result.duration_seconds = numberValue(normalized.durationSeconds, 0);
    result.lead_seconds = numberValue(normalized.leadSeconds, 0);
  }
  return result;
}

function defaultManualAnimationTagOverrideDraft() {
  return normalizeManualAnimationTagOverrideDraft({
    tag: "tag",
    connections: defaultVideoConnectionStylesDraft(),
  });
}

function manualAnimationTagOverridesSourceObject(overrides) {
  const result = {};
  for (const override of overrides.map((item) =>
    normalizeManualAnimationTagOverrideDraft(item),
  )) {
    const tag = nullableTextValue(override.tag) || "tag";
    const value = {};
    if (override.connections) {
      value.connections = videoConnectionStylesSourceObject(override.connections);
    }
    if (override.subassemblyRotation) {
      value.subassembly_rotation = videoSubassemblyRotationSourceObject(
        override.subassemblyRotation,
      );
    }
    if (override.bufferPopup) {
      value.buffer_popup = videoBufferPopupSourceObject(override.bufferPopup);
    }
    if (override.overlayText) {
      value.overlay_text = videoOverlayTextSourceObject(override.overlayText);
    }
    if (override.camera) {
      value.camera = videoCameraSourceObject(override.camera);
    }
    result[tag] = value;
  }
  return result;
}

function videoDraft(tab) {
  const pending = pendingStructuredDraft(tab, "video");
  if (pending) {
    return cloneVideoDraft(pending);
  }
  const cached = tab.companionState?.videoDraft;
  if (cached?.content === tab.content) {
    return cloneVideoDraft(cached.draft);
  }
  const data = assetDetailData(tab) || {};
  const draft = normalizeVideoDraft({
    id: tab.asset?.asset_id || data.id || "video",
    description: data.description ?? "",
    tags: data.tags || tab.asset?.tags || [],
    canvas: videoCanvasFromYaml(data.canvas),
    clips: Array.isArray(data.clips) ? data.clips.map(videoClipFromYaml) : [],
  });
  tab.companionState ||= {};
  tab.companionState.videoDraft = {
    content: tab.content,
    draft: cloneVideoDraft(draft),
  };
  return draft;
}

function normalizeVideoDraft(draft = {}) {
  return {
    id: draft.id || "",
    description: String(draft.description ?? ""),
    tags: Array.isArray(draft.tags) ? draft.tags : [],
    canvas: normalizeVideoCanvasDraft(draft.canvas),
    clips:
      Array.isArray(draft.clips) && draft.clips.length > 0
        ? draft.clips.map((clip) => normalizeVideoClipDraft(clip))
        : [defaultVideoClipDraft("composition")],
  };
}

function cloneVideoDraft(draft) {
  return JSON.parse(JSON.stringify(normalizeVideoDraft(draft)));
}

function videoSourceWithDraft(draft) {
  return `${serializeSimpleYamlDocument(videoSourceObject(draft)).join("\n")}\n`;
}

function videoSourceObject(draft) {
  const normalized = normalizeVideoDraft(draft);
  return {
    id: normalized.id,
    description: nullableTextValue(normalized.description) || undefined,
    canvas: videoCanvasSourceObject(normalized.canvas),
    clips: normalized.clips.map(videoClipSourceObject),
    tags: normalized.tags,
  };
}

function videoDetailDataFromDraft(tab, draft) {
  const normalized = normalizeVideoDraft(draft);
  return {
    id: normalized.id,
    description: nullableTextValue(normalized.description),
    tags: normalized.tags,
    canvas: videoCanvasDetailFromDraft(normalized.canvas),
    clips: normalized.clips.map((clip) => videoClipDetailFromDraft(tab, clip)),
  };
}

function videoCanvasFromYaml(value = {}) {
  const [width, height] = String(value?.aspect_ratio || "16:9")
    .split(":")
    .map((item) => item.trim());
  return normalizeVideoCanvasDraft({
    aspectWidth: width || "16",
    aspectHeight: height || "9",
    background: value?.background || null,
  });
}

function normalizeVideoCanvasDraft(value = {}) {
  return {
    aspectWidth: String(value?.aspectWidth ?? "16"),
    aspectHeight: String(value?.aspectHeight ?? "9"),
    background: value?.background
      ? normalizeRgbaHexColor(value.background) || "#FFFFFFFF"
      : null,
  };
}

function videoCanvasSourceObject(value) {
  const normalized = normalizeVideoCanvasDraft(value);
  return {
    aspect_ratio: `${positiveIntegerValue(
      normalized.aspectWidth,
      16,
    )}:${positiveIntegerValue(normalized.aspectHeight, 9)}`,
    background: normalized.background || undefined,
  };
}

function videoCanvasDetailFromDraft(value) {
  const normalized = normalizeVideoCanvasDraft(value);
  return {
    type: "video-canvas",
    aspect_ratio: {
      type: "aspect-ratio",
      width: positiveIntegerValue(normalized.aspectWidth, 16),
      height: positiveIntegerValue(normalized.aspectHeight, 9),
    },
    background: normalized.background,
  };
}

function normalizeVideoClipType(value) {
  if (value === "arrangement") return value;
  if (value === "manual" || value === "manual-clip" || value === "manual-animation-clip") {
    return "manual";
  }
  if (value === "hold" || value === "hold-clip") {
    return "hold";
  }
  if (value === "composition" || value === "composition-clip") {
    return "composition";
  }
  return "composition";
}

function videoAssetReferenceIdValue(value) {
  if (value === null || value === undefined) {
    return "";
  }
  if (typeof value === "string") {
    return value;
  }
  if (typeof value === "object") {
    return value.asset_id || value.id || "";
  }
  return "";
}

function videoClipFromYaml(value = {}) {
  const clipType = normalizeVideoClipType(value.type);
  if (value.type === "text") {
    return normalizeVideoClipDraft({
      type: "composition",
      name: value.name || null,
      durationSeconds: value.duration_seconds || "1",
      background: value.background || null,
      layers: [
        {
          type: "text",
          text: value.text || "Text",
          placement: manualTextPlacementFromYaml(value.placement || { anchor: "center" }),
          style: value.style ? manualTextStyleFromYaml(value.style) : null,
        },
      ],
    });
  }
  if (value.type === "image") {
    return normalizeVideoClipDraft({
      type: "composition",
      name: value.name || null,
      durationSeconds: value.duration_seconds || "1",
      background: value.background || null,
      layers: [
        {
          type: "image",
          path: value.path || "image.png",
          placement: videoImagePlacementFromYaml(value.placement),
          opacity: value.opacity ?? 1,
          targetSize: value.target_size
            ? videoTargetSizeFromYaml(value.target_size)
            : null,
        },
      ],
    });
  }
  return normalizeVideoClipDraft({
    type: clipType,
    arrangement: value,
    name: value.name || null,
    manualId: videoAssetReferenceIdValue(value.manual || value.manual_id),
    manualStyleId: videoAssetReferenceIdValue(
      value.manual_style || value.manual_style_id,
    ),
    animationStyleId: videoAssetReferenceIdValue(
      value.animation_style || value.animation_style_id,
    ),
    stepRange: videoStepRangeFromYaml(value.step_range),
    excludeTags: Array.isArray(value.exclude_tags) ? value.exclude_tags : [],
    durationSeconds: value.duration_seconds || "1",
    background: value.background || null,
    layers: Array.isArray(value.layers) ? value.layers.map(videoLayerFromYaml) : [],
  });
}

function normalizeVideoClipDraft(value = {}) {
  const type = normalizeVideoClipType(value?.type);
  const common = {
    type,
    name: nullableTextValue(value?.name),
    background: value?.background
      ? normalizeRgbaHexColor(value.background) || "#FFFFFFFF"
      : null,
    layers: Array.isArray(value?.layers)
      ? value.layers.map((layer) => normalizeVideoLayerDraft(layer))
      : [],
  };
  if (type === "arrangement") {
    const { initial, transitions, inventory, leftovers, seed, camera, playback, scene_preset_id } = value.arrangement;
    return { ...common, arrangement: { initial, transitions, inventory, leftovers, seed, camera, playback, scene_preset_id } };
  }
  if (type === "manual") {
    return {
      ...common,
      manualId: videoAssetReferenceIdValue(value.manualId),
      manualStyleId: videoAssetReferenceIdValue(value.manualStyleId),
      animationStyleId: videoAssetReferenceIdValue(value.animationStyleId),
      stepRange: normalizeVideoStepRangeDraft(value.stepRange),
      excludeTags: Array.isArray(value.excludeTags) ? value.excludeTags : [],
    };
  }
  return {
    ...common,
    durationSeconds: String(value.durationSeconds ?? "1"),
  };
}

function defaultVideoClipDraft(type = "composition", previous = {}) {
  if (type === "arrangement") {
    return normalizeVideoClipDraft({ ...previous, type, arrangement: {
      initial: { type: "empty" },
      transitions: [{ destination: { type: "manual", manual: knownAssetsOfType("manual")[0]?.asset_id || "build", group: "all" } }],
    } });
  }
  if (type === "manual") {
    return normalizeVideoClipDraft({
      type,
      name: previous.name || null,
      background: previous.background || null,
      manualId: previous.manualId || "",
      manualStyleId: previous.manualStyleId || "",
      animationStyleId: previous.animationStyleId || "",
      stepRange: previous.stepRange || null,
      excludeTags: previous.excludeTags || [],
      layers: previous.layers || [],
    });
  }
  return normalizeVideoClipDraft({
    type: type === "hold" ? "hold" : "composition",
    name: previous.name || null,
    durationSeconds: previous.durationSeconds || "1",
    background: previous.background || null,
    layers: previous.layers || [],
  });
}

function videoClipSourceObject(value) {
  const normalized = normalizeVideoClipDraft(value);
  const common = {
    name: normalized.name || undefined,
    background: normalized.background || undefined,
    layers:
      normalized.layers.length > 0
        ? normalized.layers.map(videoLayerSourceObject)
        : undefined,
  };
  if (normalized.type === "arrangement") return { type: normalized.type, ...normalized.arrangement, ...common };
  if (normalized.type === "manual") {
    return {
      type: "manual",
      name: common.name,
      manual: normalized.manualId,
      manual_style: nullableTextValue(normalized.manualStyleId) || undefined,
      animation_style:
        nullableTextValue(normalized.animationStyleId) || undefined,
      step_range: videoStepRangeSourceObject(normalized.stepRange),
      exclude_tags:
        normalized.excludeTags.length > 0 ? normalized.excludeTags : undefined,
      background: common.background,
      layers: common.layers,
    };
  }
  return {
    type: normalized.type,
    name: common.name,
    duration_seconds: numberValue(normalized.durationSeconds, 1),
    background: common.background,
    layers: common.layers,
  };
}

function videoClipDetailFromDraft(tab, value) {
  const normalized = normalizeVideoClipDraft(value);
  const detail = videoClipSourceObject(normalized);
  detail.type = normalized.type;
  if (normalized.type === "manual") {
    detail.manual = assetReferenceDetail(tab, "manual", normalized.manualId);
    detail.manual_style = normalized.manualStyleId
      ? assetReferenceDetail(tab, "manual-style", normalized.manualStyleId)
      : null;
    detail.animation_style = normalized.animationStyleId
      ? assetReferenceDetail(
          tab,
          "manual-animation-style",
          normalized.animationStyleId,
        )
      : null;
    detail.step_range = videoStepRangeDetailFromDraft(normalized.stepRange);
  }
  return detail;
}

function videoStepRangeFromYaml(value) {
  if (!value || typeof value !== "object") {
    return normalizeVideoStepRangeDraft({ enabled: false });
  }
  return normalizeVideoStepRangeDraft({
    enabled: true,
    fromStep: value.from ?? value.from_step ?? "1",
    toStep: value.to ?? value.to_step ?? "1",
  });
}

function normalizeVideoStepRangeDraft(value = {}) {
  const enabled = Boolean(value?.enabled);
  return {
    enabled,
    fromStep: String(value?.fromStep ?? value?.from ?? "1"),
    toStep: String(value?.toStep ?? value?.to ?? "1"),
  };
}

function videoStepRangeSourceObject(value) {
  const normalized = normalizeVideoStepRangeDraft(value);
  if (!normalized.enabled) {
    return undefined;
  }
  return {
    from: positiveIntegerValue(normalized.fromStep, 1),
    to: positiveIntegerValue(normalized.toStep, 1),
  };
}

function videoStepRangeDetailFromDraft(value) {
  return videoStepRangeSourceObject(value) || null;
}

function videoLayerFromYaml(value = {}) {
  return normalizeVideoLayerDraft({
    type: value.type || "text",
    text: value.text || "Text",
    path: value.path || "image.png",
    placement:
      value.type === "image"
        ? videoImagePlacementFromYaml(value.placement)
        : manualTextPlacementFromYaml(value.placement || { anchor: "center" }),
    style: value.style ? manualTextStyleFromYaml(value.style) : null,
    opacity: value.opacity ?? 1,
    targetSize: value.target_size ? videoTargetSizeFromYaml(value.target_size) : null,
  });
}

function defaultVideoLayerDraft(type = "text", previous = {}) {
  if (type === "image") {
    return normalizeVideoLayerDraft({
      type,
      path: previous.path || "image.png",
      placement: previous.placement || null,
      opacity: previous.opacity ?? 1,
      targetSize: previous.targetSize || null,
    });
  }
  return normalizeVideoLayerDraft({
    type: "text",
    text: previous.text || "Text",
    placement: previous.placement || { anchor: "center" },
    style: previous.style || null,
  });
}

function videoLayerSourceObject(value) {
  const normalized = normalizeVideoLayerDraft(value);
  if (normalized.type === "image") {
    return {
      type: "image",
      path: normalized.path,
      placement: videoImagePlacementSourceObject(normalized.placement),
      opacity: normalized.opacity,
      target_size: normalized.targetSize
        ? videoTargetSizeSourceObject(normalized.targetSize)
        : undefined,
    };
  }
  return {
    type: "text",
    text: normalized.text,
    placement: videoTextPlacementSourceObject(normalized.placement),
    style: videoTextStyleSourceObject(normalized.style),
  };
}

function videoFrameRelativeImagePlacementSourceObject(value) {
  const normalized = normalizeVideoFrameRelativeImagePlacementDraft(value);
  return {
    anchor: normalized.anchor,
    offset_x_ratio: percentValueToRatio(normalized.offsetXPercent),
    offset_y_ratio: percentValueToRatio(normalized.offsetYPercent),
  };
}

function videoFrameRelativeTextStyleSourceObject(value) {
  const normalized = normalizeVideoFrameRelativeTextStyleDraft(value);
  return {
    color: normalized.color,
    font_size_ratio: percentValueToRatio(
      normalized.fontSizePercent,
      96 / 1080,
    ),
    font: videoFontSourceObject(normalized.font),
  };
}

function videoFrameRelativeTextPlacementSourceObject(value) {
  const normalized = normalizeVideoFrameRelativeTextPlacementDraft(value);
  return {
    anchor: normalized.anchor,
    offset_x_ratio: percentValueToRatio(normalized.offsetXPercent),
    offset_y_ratio: percentValueToRatio(normalized.offsetYPercent),
  };
}

function videoImagePlacementFromYaml(value = {}, fallback = {}) {
  return normalizeVideoImagePlacementDraft({
    anchor: value?.anchor || fallback.anchor || "top-left",
    offsetXPx: value?.offset_x_px ?? fallback.offsetXPx ?? "0",
    offsetYPx: value?.offset_y_px ?? fallback.offsetYPx ?? "0",
  });
}

function videoImagePlacementSourceObject(value) {
  const normalized = normalizeVideoImagePlacementDraft(value);
  return {
    anchor: normalized.anchor,
    offset_x_px: integerValue(normalized.offsetXPx, 0),
    offset_y_px: integerValue(normalized.offsetYPx, 0),
  };
}

function videoTextPlacementSourceObject(value) {
  const normalized = normalizeManualTextPlacement(value);
  return {
    anchor: normalized.anchor,
    offset_x_px: integerValue(normalized.offsetXPx, 0),
    offset_y_px: integerValue(normalized.offsetYPx, 0),
  };
}

function videoTextStyleSourceObject(value) {
  const normalized = normalizeManualTextStyle(value);
  return {
    color: normalized.color,
    font_size_px: positiveIntegerValue(normalized.fontSizePx, 24),
    font: videoFontSourceObject(normalized.font),
  };
}

function videoFontSourceObject(value) {
  const normalized = normalizeManualFont(value);
  if (normalized.type === "system") {
    return {
      type: "system",
      family: normalized.family,
      fallbacks: normalized.fallbacks,
      weight: normalized.weight,
      slant: normalized.slant,
    };
  }
  if (normalized.type === "file") {
    return {
      type: "file",
      path: normalized.path,
    };
  }
  return { type: "default" };
}

function videoTargetSizeFromYaml(value = {}) {
  return normalizeVideoTargetSizeDraft({
    widthPx: value?.width_px ?? value?.widthPx ?? "640",
    heightPx: value?.height_px ?? value?.heightPx ?? "480",
  });
}

function defaultVideoTargetSizeDraft() {
  return normalizeVideoTargetSizeDraft({});
}

function videoTargetSizeSourceObject(value) {
  const normalized = normalizeVideoTargetSizeDraft(value);
  return {
    width_px: positiveIntegerValue(normalized.widthPx, 640),
    height_px: positiveIntegerValue(normalized.heightPx, 480),
  };
}

function splitCommaSeparatedList(value) {
  return String(value || "")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function splitTagList(value) {
  return String(value || "")
    .split(/[\s,]+/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function percentValueToRatio(value, fallback = 0) {
  return numberValue(value, fallback * 100) / 100;
}

function nonNegativeIntegerValue(value, fallback = 0) {
  return Math.max(0, integerValue(value, fallback));
}

function manualStyleDraft(tab) {
  const pending = pendingStructuredDraft(tab, "manual-style");
  if (pending) {
    return cloneManualStyleDraft(pending);
  }
  const data = assetDetailData(tab) || {};
  const fallback = manualStyleFallbackDraft(tab);
  const buffer = data.buffer ? manualBufferDraftFromYaml(data.buffer) : fallback.buffer;
  const repetition = data.repetition
    ? manualRepetitionDraftFromYaml(data.repetition)
    : fallback.repetition;
  return normalizedManualStyleDraft({
    subassembly: data.subassembly
      ? manualSubassemblyDraftFromYaml(data.subassembly)
      : fallback.subassembly,
    buffer,
    repetition,
    complex: data.complex
      ? manualComplexDraftFromYaml(data.complex, buffer, repetition)
      : fallback.complex,
    renderStyle: data.render_style
      ? manualRenderStyleSetFromYaml(data.render_style)
      : fallback.renderStyle,
  });
}

function parseManualStyleSource(content) {
  const document = parseSimpleYamlDocument(content);
  const buffer = document.buffer ? manualBufferDraftFromYaml(document.buffer) : null;
  const repetition = document.repetition
    ? manualRepetitionDraftFromYaml(document.repetition)
    : null;
  return {
    subassembly: document.subassembly
      ? manualSubassemblyDraftFromYaml(document.subassembly)
      : null,
    buffer,
    repetition,
    complex: document.complex
      ? manualComplexDraftFromYaml(document.complex, buffer, repetition)
      : null,
    renderStyle: document.render_style
      ? manualRenderStyleSetFromYaml(document.render_style)
      : null,
  };
}

function manualSubassemblyDraftFromYaml(value = {}) {
  return {
    scenePresetId: value.scene_preset_id || "",
    output: manualRenderOutputFromYaml(value.output),
    background: value.background || "#FFFFFFFF",
    framing: manualFramingFromYaml(value.framing),
    environment: manualEnvironmentOverrideFromYaml(value.environment),
  };
}

function manualBufferDraftFromYaml(value = {}) {
  const view = value.view || {};
  return {
    view: {
      kind: view.kind || "counted",
    },
    scenePresetId: value.scene_preset_id || "",
    environment: manualEnvironmentOverrideFromYaml(value.environment),
    tileOutput: manualRenderOutputFromYaml(value.tile_output, null),
    tileBackground: value.tile_background || null,
    tileFraming: manualFramingFromYaml(value.tile_framing),
    tileScaleMode: value.tile_scale_mode || "same-scale-step",
    presentation: manualBufferPresentationFromYaml(value.presentation || value, view),
  };
}

function manualRepetitionDraftFromYaml(value = {}) {
  return {
    presentation: value.presentation || "counted-addition",
    hideOriginal: Boolean(value.hide_original),
    countLabel: manualCountLabelFromYaml(value.count_label),
    additionSymbol: manualAdditionSymbolFromYaml(value.addition_symbol),
    scenePresetId: value.scene_preset_id || "",
    environment: manualEnvironmentOverrideFromYaml(value.environment),
    tileOutput: manualRenderOutputFromYaml(value.tile_output, null),
    tileBackground: value.tile_background || null,
    tileFraming: manualFramingFromYaml(value.tile_framing),
    frame: value.frame ? manualComplexFrameFromYaml(value.frame) : null,
    collageOutput: manualRenderOutputFromYaml(value.collage_output, null),
    collageContentFit: value.collage_content_fit || "shrink-to-fit",
    collageBackground: value.collage_background || null,
    collagePadding: manualPixelPaddingFromYaml(value.collage_padding),
  };
}

function manualComplexDraftFromYaml(value = {}, fallbackBuffer = null, fallbackRepetition = null) {
  return {
    allow: Boolean(value.allow),
    repetitionWithSubassembly: Boolean(value.repetition_with_subassembly),
    buffer: value.buffer
      ? manualBufferDraftFromYaml(value.buffer)
      : cloneStructuredDraft(fallbackBuffer),
    repetition: value.repetition
      ? manualRepetitionDraftFromYaml(value.repetition)
      : cloneStructuredDraft(fallbackRepetition),
    baseMarginRatio: value.base_margin_ratio ?? "0.1",
    bufferOverlay: manualComplexOverlayFromYaml(value.buffer_overlay, "buffer"),
    repetitionOverlay: manualComplexOverlayFromYaml(
      value.repetition_overlay,
      "repetition",
    ),
  };
}

function manualComplexOverlayFromYaml(value = {}, kind = "buffer") {
  const fallback = defaultManualComplexOverlay(kind);
  return normalizeManualComplexOverlay({
    placement: manualImagePlacementFromYaml(value?.placement, fallback.placement),
    scale: value?.scale ?? fallback.scale,
    aspectRatio: value?.aspect_ratio ?? fallback.aspectRatio,
  });
}

function manualImagePlacementFromYaml(value = {}, fallback = {}) {
  return normalizeManualImagePlacement({
    anchor: value?.anchor || fallback.anchor || "top-left",
    offsetXPx: value?.offset_x_px ?? fallback.offsetXPx ?? "0",
    offsetYPx: value?.offset_y_px ?? fallback.offsetYPx ?? "0",
  });
}

function manualRenderStyleSetFromYaml(value = {}) {
  return {
    default: manualRenderStyleFromYaml(value.default),
    new: value.new ? manualRenderStyleFromYaml(value.new) : null,
    old: value.old ? manualRenderStyleFromYaml(value.old) : null,
    enactmentBase: value["enactment-base"]
      ? manualRenderStyleFromYaml(value["enactment-base"])
      : null,
    enactmentMoving: value["enactment-moving"]
      ? manualRenderStyleFromYaml(value["enactment-moving"])
      : null,
  };
}

function manualAdditionSymbolFromYaml(value = {}) {
  return normalizeManualAdditionSymbol({
    text: value?.text || "+",
    style: manualTextStyleFromYaml(value?.style, {
      color: "#000000FF",
      fontSizePx: "42",
    }),
  });
}

function manualEnvironmentOverrideFromYaml(value = {}) {
  return normalizeManualEnvironmentOverride({
    floorColor: value?.floor?.color || null,
  });
}

function manualFramingFromYaml(value = null) {
  if (!value) {
    return null;
  }
  const target = value.target || {};
  return normalizeManualFraming({
    type: value.type || "fit",
    target: {
      type: target.type || "visible-objects",
      objectIds: Array.isArray(target.object_ids) ? target.object_ids : [],
    },
    marginRatio: value.margin_ratio ?? "0.1",
  });
}

function manualRenderStyleFromYaml(value = {}) {
  return normalizeManualRenderStyle({
    emphasis: manualEmphasisFromYaml(value.emphasis),
    edgeStyle: value.edge_style ? sceneEdgeStyleDraftFromDetail(value.edge_style) : null,
  });
}

function manualEmphasisFromYaml(value = {}) {
  return normalizeManualEmphasis({
    type: value?.type || "normal",
    targetColor: value?.target_color || "#DBDBDB",
    coefficient: value?.coefficient ?? "0.7",
    opacity: value?.opacity ?? 0.5,
  });
}

function cloneManualStyleDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedManualStyleDraft(draft)));
}

export { videoClipFromYaml, videoClipSourceObject, cloneManualStyleDraft, cloneVideoDraft, defaultManualAnimationTagOverrideDraft, defaultVideoBufferPopupDraft, defaultVideoCameraDraft, defaultVideoCameraFramingTransitionDraft, defaultVideoClipDraft, defaultVideoConnectionStylesDraft, defaultVideoLayerDraft, defaultVideoOverlayTextDraft, defaultVideoSubassemblyRotationDraft, defaultVideoTargetSizeDraft, manualAnimationStyleDetailDataFromDraft, manualAnimationStyleSourceObject, manualStyleDraft, nonNegativeIntegerValue, normalizeVideoClipDraft, normalizeVideoDraft, normalizeVideoStepRangeDraft, splitCommaSeparatedList, splitTagList, videoDetailDataFromDraft, videoDraft, videoSourceObject };
