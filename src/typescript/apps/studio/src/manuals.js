import { assetDetailData, defaultManualBufferLayout, defaultManualFramedTileLayout, formatYamlBoolean, formatYamlNumberScalar, formatYamlQuotedScalar, formatYamlScalar, integerValue, normalizeManualAdditionSymbol, normalizeManualComplexFrame, normalizeManualComplexOverlay, normalizeManualEmphasis, normalizeManualEnvironmentOverride, normalizeManualFont, normalizeManualFraming, normalizeManualImagePlacement, normalizeManualPhysicalPadding, normalizeManualPixelPadding, normalizeManualTextPlacement, normalizeManualTextStyle, normalizedTransformationSteps, nullableTextValue, numberValue, pendingStructuredDraft, positiveIntegerValue, replaceOrInsertRootBlock, replaceOrInsertRootBlockAfterAny, rgbaHexFromRgbAndOpacity, rootYamlBlock } from "./foundation.js";
import { normalizedTransformTemplateDraft } from "./geometry.js";
import { sceneEdgeStyleSourceObject } from "./lighting.js";
import { normalizeManualComplex, normalizedManualStyleDraft } from "./models.js";
import { formatSceneDistance } from "./page-format.js";
import { assetReferenceDetail, normalizeManualBufferPresentation, normalizeManualCountLabel, normalizeManualRenderOutput, normalizeManualRenderStyle, normalizeManualRenderStyleSet, normalizedSceneEdgeStyleDraft, parseTransformationSteps } from "./values.js";
import { nonNegativeIntegerValue } from "./video.js";

function defaultManualEmphasis(type, previous = {}) {
  if (type === "faded") {
    return normalizeManualEmphasis({
      type,
      targetColor: previous.targetColor || "#DBDBDB",
      coefficient: previous.coefficient ?? "0.7",
    });
  }
  if (type === "transparent") {
    return normalizeManualEmphasis({
      type,
      opacity: previous.opacity ?? 0.5,
    });
  }
  return normalizeManualEmphasis({ type });
}

function manualStyleSourceObject(draft) {
  const normalized = normalizedManualStyleDraft(draft);
  return {
    subassembly: manualSubassemblySourceObject(normalized.subassembly),
    buffer: manualBufferSourceObject(normalized.buffer),
    repetition: manualRepetitionSourceObject(normalized.repetition),
    complex: manualComplexSourceObject(normalized.complex),
    render_style: manualRenderStyleSetSourceObject(normalized.renderStyle),
  };
}

function manualSubassemblySourceObject(value) {
  return {
    scene_preset_id: nullableTextValue(value.scenePresetId),
    output: manualRenderOutputSourceObject(value.output),
    background: value.background,
    framing: value.framing ? manualFramingSourceObject(value.framing) : null,
    environment: manualEnvironmentOverrideSourceObject(value.environment),
  };
}

function manualBufferSourceObject(value) {
  return {
    view: {
      kind: value.view.kind,
    },
    scene_preset_id: nullableTextValue(value.scenePresetId),
    environment: manualEnvironmentOverrideSourceObject(value.environment),
    tile_output: value.tileOutput ? manualRenderOutputSourceObject(value.tileOutput) : null,
    tile_background: value.tileBackground,
    tile_framing: value.tileFraming ? manualFramingSourceObject(value.tileFraming) : null,
    tile_scale_mode: value.tileScaleMode,
    presentation: manualBufferPresentationSourceObject(value.presentation),
  };
}

function manualBufferPresentationSourceObject(value) {
  const normalized = normalizeManualBufferPresentation(value);
  const source = {
    type: normalized.type,
    count_label: manualCountLabelSourceObject(normalized.countLabel),
    collage_output: normalized.collageOutput
      ? manualRenderOutputSourceObject(normalized.collageOutput)
      : null,
    collage_content_fit: normalized.collageContentFit,
    collage_background: normalized.collageBackground,
    collage_padding: manualPixelPaddingSourceObject(normalized.collagePadding),
  };
  if (normalized.type === "framed-tiles") {
    source.tile = {
      frame: normalized.tile?.frame
        ? manualComplexFrameSourceObject(normalized.tile.frame)
        : null,
    };
    source.layout = manualFramedTileLayoutSourceObject(normalized.layout);
  } else {
    source.layout = manualBufferLayoutSourceObject(normalized.layout);
  }
  source.frame = normalized.frame
    ? manualComplexFrameSourceObject(normalized.frame)
    : null;
  return source;
}

function manualRepetitionSourceObject(value) {
  return {
    presentation: value.presentation,
    hide_original: Boolean(value.hideOriginal),
    count_label: manualCountLabelSourceObject(value.countLabel),
    addition_symbol: manualAdditionSymbolSourceObject(value.additionSymbol),
    scene_preset_id: nullableTextValue(value.scenePresetId),
    environment: manualEnvironmentOverrideSourceObject(value.environment),
    tile_output: value.tileOutput ? manualRenderOutputSourceObject(value.tileOutput) : null,
    tile_background: value.tileBackground,
    tile_framing: value.tileFraming ? manualFramingSourceObject(value.tileFraming) : null,
    frame: value.frame ? manualComplexFrameSourceObject(value.frame) : null,
    collage_output: value.collageOutput
      ? manualRenderOutputSourceObject(value.collageOutput)
      : null,
    collage_content_fit: value.collageContentFit,
    collage_background: value.collageBackground,
    collage_padding: manualPixelPaddingSourceObject(value.collagePadding),
  };
}

function manualComplexSourceObject(value) {
  const normalized = normalizeManualComplex(value);
  return {
    allow: normalized.allow,
    repetition_with_subassembly: normalized.repetitionWithSubassembly,
    buffer: manualBufferSourceObject(normalized.buffer),
    repetition: manualRepetitionSourceObject(normalized.repetition),
    base_margin_ratio: numberValue(normalized.baseMarginRatio, 0.1),
    buffer_overlay: manualComplexOverlaySourceObject(normalized.bufferOverlay),
    repetition_overlay: manualComplexOverlaySourceObject(
      normalized.repetitionOverlay,
    ),
  };
}

function manualComplexOverlaySourceObject(value) {
  const normalized = normalizeManualComplexOverlay(value);
  return {
    placement: manualImagePlacementSourceObject(normalized.placement),
    scale: numberValue(normalized.scale, 0.35),
    aspect_ratio:
      normalized.aspectRatio === null
        ? null
        : numberValue(normalized.aspectRatio, 1),
  };
}

function manualComplexFrameSourceObject(value) {
  const normalized = normalizeManualComplexFrame(value);
  return {
    border: {
      thickness_px: numberValue(normalized.border.thicknessPx, 1),
      color: normalized.border.color,
      style: normalized.border.style,
    },
    corners: {
      shape: normalized.corners.shape,
      size_px: numberValue(normalized.corners.sizePx, 0),
    },
  };
}

function manualRenderOutputSourceObject(value) {
  const normalized = normalizeManualRenderOutput(value);
  if (normalized.type === "physical") {
    return {
      type: "physical",
      size: {
        width: normalized.size.width,
        height: normalized.size.height,
      },
      resolution: { dpi: positiveIntegerValue(normalized.resolutionDpi, 300) },
      padding: manualPhysicalPaddingSourceObject(normalized.padding),
    };
  }
  return {
    type: "pixel",
    size: {
      width_px: positiveIntegerValue(normalized.size.widthPx, 640),
      height_px: positiveIntegerValue(normalized.size.heightPx, 480),
    },
    padding: manualPixelPaddingSourceObject(normalized.padding),
  };
}

function manualBufferLayoutSourceObject(value) {
  const normalized = defaultManualBufferLayout(value.type, value);
  const result = {
    type: normalized.type,
    spacing_px: nonNegativeIntegerValue(normalized.spacingPx, 24),
  };
  if (normalized.type === "grid") {
    result.columns = positiveIntegerValue(normalized.columns, 2);
  }
  return result;
}

function manualFramedTileLayoutSourceObject(value) {
  const normalized = defaultManualFramedTileLayout(value?.type, value);
  const result = {
    type: normalized.type,
    spacing_px: nonNegativeIntegerValue(normalized.spacingPx, 24),
  };
  result.horizontal_alignment = normalized.horizontalAlignment;
  result.vertical_alignment = normalized.verticalAlignment;
  return result;
}

function manualCountLabelSourceObject(value) {
  const normalized = normalizeManualCountLabel(value);
  return {
    mode: normalized.mode,
    style: manualTextStyleSourceObject(normalized.style),
    placement: manualTextPlacementSourceObject(normalized.placement),
  };
}

function manualAdditionSymbolSourceObject(value) {
  const normalized = normalizeManualAdditionSymbol(value);
  return {
    text: normalized.text,
    style: manualTextStyleSourceObject(normalized.style),
  };
}

function manualTextStyleSourceObject(value) {
  const normalized = normalizeManualTextStyle(value);
  return {
    color: normalized.color,
    font_size_px: positiveIntegerValue(normalized.fontSizePx, 24),
    font: manualFontSourceObject(normalized.font),
  };
}

function manualFontSourceObject(value) {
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
    return { type: "file", path: normalized.path };
  }
  return { type: "default" };
}

function manualTextPlacementSourceObject(value) {
  const normalized = normalizeManualTextPlacement(value);
  return {
    anchor: normalized.anchor,
    offset_x_px: integerValue(normalized.offsetXPx, -12),
    offset_y_px: integerValue(normalized.offsetYPx, -10),
  };
}

function manualImagePlacementSourceObject(value) {
  const normalized = normalizeManualImagePlacement(value);
  return {
    anchor: normalized.anchor,
    offset_x_px: integerValue(normalized.offsetXPx, 0),
    offset_y_px: integerValue(normalized.offsetYPx, 0),
  };
}

function manualEnvironmentOverrideSourceObject(value) {
  const normalized = normalizeManualEnvironmentOverride(value);
  return normalized.floorColor
    ? { floor: { color: normalized.floorColor } }
    : null;
}

function manualFramingSourceObject(value) {
  const normalized = normalizeManualFraming(value);
  const target = { type: normalized.target.type };
  if (normalized.target.type === "objects") {
    target.object_ids = normalized.target.objectIds;
  }
  return {
    type: "fit",
    target,
    margin_ratio: numberValue(normalized.marginRatio, 0.1),
  };
}

function manualPixelPaddingSourceObject(value) {
  const normalized = normalizeManualPixelPadding(value);
  return {
    top_px: integerValue(normalized.topPx, 0),
    right_px: integerValue(normalized.rightPx, 0),
    bottom_px: integerValue(normalized.bottomPx, 0),
    left_px: integerValue(normalized.leftPx, 0),
  };
}

function manualPhysicalPaddingSourceObject(value) {
  const normalized = normalizeManualPhysicalPadding(value);
  return {
    top: normalized.top,
    right: normalized.right,
    bottom: normalized.bottom,
    left: normalized.left,
  };
}

function manualRenderStyleSetSourceObject(value) {
  const normalized = normalizeManualRenderStyleSet(value);
  return {
    default: manualRenderStyleSourceObject(normalized.default),
    new: normalized.new ? manualRenderStyleSourceObject(normalized.new) : null,
    old: normalized.old ? manualRenderStyleSourceObject(normalized.old) : null,
    "enactment-base": normalized.enactmentBase
      ? manualRenderStyleSourceObject(normalized.enactmentBase)
      : null,
    "enactment-moving": normalized.enactmentMoving
      ? manualRenderStyleSourceObject(normalized.enactmentMoving)
      : null,
  };
}

function manualRenderStyleSourceObject(value) {
  const normalized = normalizeManualRenderStyle(value);
  return {
    emphasis: manualEmphasisSourceObject(normalized.emphasis),
    edge_style: normalized.edgeStyle
      ? sceneEdgeStyleSourceObject(normalized.edgeStyle)
      : null,
  };
}

function manualEmphasisSourceObject(value) {
  const normalized = normalizeManualEmphasis(value);
  if (normalized.type === "faded") {
    return {
      type: "faded",
      target_color: normalized.targetColor,
      coefficient: numberValue(normalized.coefficient, 0.7),
    };
  }
  if (normalized.type === "transparent") {
    return {
      type: "transparent",
      opacity: numberValue(normalized.opacity, 0.5),
    };
  }
  return { type: normalized.type };
}

function manualStyleSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const normalized = normalizedManualStyleDraft(draft);
  replaceOrInsertRootBlockAfterAny(
    lines,
    "subassembly",
    serializeManualSubassemblyBlock(normalized.subassembly),
    ["tags", "id"],
  );
  replaceOrInsertRootBlock(
    lines,
    "buffer",
    serializeManualBufferBlock(normalized.buffer),
    "subassembly",
  );
  replaceOrInsertRootBlock(
    lines,
    "repetition",
    serializeManualRepetitionBlock(normalized.repetition),
    "buffer",
  );
  replaceOrInsertRootBlock(
    lines,
    "complex",
    serializeManualComplexBlock(normalized.complex),
    "repetition",
  );
  replaceOrInsertRootBlock(
    lines,
    "render_style",
    serializeManualRenderStyleSetBlock(normalized.renderStyle),
    "complex",
  );
  return `${lines.join("\n")}\n`;
}

function serializeManualSubassemblyBlock(value) {
  const lines = ["subassembly:"];
  if (value.scenePresetId) lines.push(`  scene_preset_id: ${formatYamlScalar(value.scenePresetId)}`);
  lines.push(...serializeManualRenderOutputBlock("output", value.output, 2));
  lines.push(`  background: ${formatYamlQuotedScalar(value.background)}`);
  if (value.framing) {
    lines.push(...serializeManualFramingBlock("framing", value.framing, 2));
  }
  lines.push(...serializeManualEnvironmentOverrideBlock(value.environment, 2));
  return lines;
}

function serializeManualBufferBlock(value) {
  const lines = ["buffer:", "  view:"];
  lines.push(`    kind: ${formatYamlScalar(value.view.kind)}`);
  if (value.scenePresetId) {
    if (value.scenePresetId) lines.push(`  scene_preset_id: ${formatYamlScalar(value.scenePresetId)}`);
  }
  lines.push(...serializeManualEnvironmentOverrideBlock(value.environment, 2));
  if (value.tileOutput) {
    lines.push(...serializeManualRenderOutputBlock("tile_output", value.tileOutput, 2));
  }
  if (value.tileBackground) {
    lines.push(`  tile_background: ${formatYamlQuotedScalar(value.tileBackground)}`);
  }
  if (value.tileFraming) {
    lines.push(...serializeManualFramingBlock("tile_framing", value.tileFraming, 2));
  }
  lines.push(`  tile_scale_mode: ${formatYamlScalar(value.tileScaleMode)}`);
  lines.push(...serializeManualBufferPresentationBlock(value.presentation, 2));
  return lines;
}

function serializeManualBufferPresentationBlock(value, indent) {
  const normalized = normalizeManualBufferPresentation(value);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const lines = [
    `${prefix}presentation:`,
    `${nested}type: ${formatYamlScalar(normalized.type)}`,
  ];
  if (normalized.type === "framed-tiles") {
    lines.push(`${nested}tile:`);
    if (normalized.tile?.frame) {
      lines.push(...serializeManualComplexFrameBlock(normalized.tile.frame, indent + 4));
    } else {
      lines.push(`${" ".repeat(indent + 4)}frame: null`);
    }
    lines.push(...serializeManualFramedTileLayoutBlock(normalized.layout, indent + 2));
  } else {
    lines.push(...serializeManualBufferLayoutBlock(normalized.layout, indent + 2));
  }
  if (normalized.frame) {
    lines.push(...serializeManualComplexFrameBlock(normalized.frame, indent + 2));
  }
  lines.push(
    ...serializeManualCountLabelBlock(
      "count_label",
      normalized.countLabel,
      indent + 2,
    ),
  );
  if (normalized.collageOutput) {
    lines.push(
      ...serializeManualRenderOutputBlock(
        "collage_output",
        normalized.collageOutput,
        indent + 2,
      ),
    );
  }
  lines.push(
    `${nested}collage_content_fit: ${formatYamlScalar(
      normalized.collageContentFit,
    )}`,
  );
  if (normalized.collageBackground) {
    lines.push(
      `${nested}collage_background: ${formatYamlQuotedScalar(
        normalized.collageBackground,
      )}`,
    );
  }
  lines.push(
    ...serializeManualPixelPaddingBlock(
      "collage_padding",
      normalized.collagePadding,
      indent + 2,
    ),
  );
  return lines;
}

function serializeManualBufferLayoutBlock(value, indent) {
  const normalized = defaultManualBufferLayout(value?.type, value);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const lines = [
    `${prefix}layout:`,
    `${nested}type: ${formatYamlScalar(normalized.type)}`,
    `${nested}spacing_px: ${formatYamlNumberScalar(normalized.spacingPx)}`,
  ];
  if (normalized.type === "grid") {
    lines.push(`${nested}columns: ${formatYamlNumberScalar(normalized.columns)}`);
  }
  return lines;
}

function serializeManualFramedTileLayoutBlock(value, indent) {
  const normalized = defaultManualFramedTileLayout(value?.type, value);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const lines = [
    `${prefix}layout:`,
    `${nested}type: ${formatYamlScalar(normalized.type)}`,
    `${nested}spacing_px: ${formatYamlNumberScalar(normalized.spacingPx)}`,
  ];
  lines.push(
    `${nested}horizontal_alignment: ${formatYamlScalar(
      normalized.horizontalAlignment,
    )}`,
  );
  lines.push(
    `${nested}vertical_alignment: ${formatYamlScalar(
      normalized.verticalAlignment,
    )}`,
  );
  return lines;
}

function serializeManualRepetitionBlock(value) {
  const lines = ["repetition:"];
  lines.push(`  presentation: ${formatYamlScalar(value.presentation)}`);
  if (value.hideOriginal) {
    lines.push("  hide_original: true");
  }
  if (value.scenePresetId) {
    if (value.scenePresetId) lines.push(`  scene_preset_id: ${formatYamlScalar(value.scenePresetId)}`);
  }
  lines.push(...serializeManualCountLabelBlock("count_label", value.countLabel, 2));
  lines.push(...serializeManualAdditionSymbolBlock(value.additionSymbol, 2));
  lines.push(...serializeManualEnvironmentOverrideBlock(value.environment, 2));
  if (value.tileOutput) {
    lines.push(...serializeManualRenderOutputBlock("tile_output", value.tileOutput, 2));
  }
  if (value.tileBackground) {
    lines.push(`  tile_background: ${formatYamlQuotedScalar(value.tileBackground)}`);
  }
  if (value.tileFraming) {
    lines.push(...serializeManualFramingBlock("tile_framing", value.tileFraming, 2));
  }
  if (value.frame) {
    lines.push(...serializeManualComplexFrameBlock(value.frame, 2));
  }
  if (value.collageOutput) {
    lines.push(...serializeManualRenderOutputBlock("collage_output", value.collageOutput, 2));
  }
  lines.push(`  collage_content_fit: ${formatYamlScalar(value.collageContentFit)}`);
  if (value.collageBackground) {
    lines.push(`  collage_background: ${formatYamlQuotedScalar(value.collageBackground)}`);
  }
  lines.push(...serializeManualPixelPaddingBlock("collage_padding", value.collagePadding, 2));
  return lines;
}

function serializeManualComplexBlock(value) {
  const normalized = normalizeManualComplex(value);
  const lines = ["complex:"];
  lines.push(`  allow: ${formatYamlBoolean(normalized.allow)}`);
  lines.push(`  repetition_with_subassembly: ${formatYamlBoolean(normalized.repetitionWithSubassembly)}`);
  lines.push(...serializeManualBufferBlock(normalized.buffer).map((line, index) =>
    index === 0 ? "  buffer:" : `  ${line}`,
  ));
  lines.push(...serializeManualRepetitionBlock(normalized.repetition).map((line, index) =>
    index === 0 ? "  repetition:" : `  ${line}`,
  ));
  lines.push(
    `  base_margin_ratio: ${formatYamlNumberScalar(
      normalized.baseMarginRatio,
    )}`,
  );
  lines.push(
    ...serializeManualComplexOverlayBlock(
      "buffer_overlay",
      normalized.bufferOverlay,
      2,
    ),
  );
  lines.push(
    ...serializeManualComplexOverlayBlock(
      "repetition_overlay",
      normalized.repetitionOverlay,
      2,
    ),
  );
  return lines;
}

function serializeManualComplexOverlayBlock(key, overlay, indent) {
  const normalized = normalizeManualComplexOverlay(overlay);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const deep = " ".repeat(indent + 4);
  const lines = [`${prefix}${key}:`, `${nested}placement:`];
  lines.push(`${deep}anchor: ${formatYamlScalar(normalized.placement.anchor)}`);
  lines.push(
    `${deep}offset_x_px: ${formatYamlNumberScalar(
      normalized.placement.offsetXPx,
    )}`,
  );
  lines.push(
    `${deep}offset_y_px: ${formatYamlNumberScalar(
      normalized.placement.offsetYPx,
    )}`,
  );
  lines.push(`${nested}scale: ${formatYamlNumberScalar(normalized.scale)}`);
  if (normalized.aspectRatio !== null) {
    lines.push(
      `${nested}aspect_ratio: ${formatYamlNumberScalar(
        normalized.aspectRatio,
      )}`,
    );
  }
  return lines;
}

function serializeManualComplexFrameBlock(frame, indent) {
  const normalized = normalizeManualComplexFrame(frame);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const deep = " ".repeat(indent + 4);
  return [
    `${prefix}frame:`,
    `${nested}border:`,
    `${deep}thickness_px: ${formatYamlNumberScalar(
      normalized.border.thicknessPx,
    )}`,
    `${deep}color: ${formatYamlQuotedScalar(normalized.border.color)}`,
    `${deep}style: ${formatYamlScalar(normalized.border.style)}`,
    `${nested}corners:`,
    `${deep}shape: ${formatYamlScalar(normalized.corners.shape)}`,
    `${deep}size_px: ${formatYamlNumberScalar(normalized.corners.sizePx)}`,
  ];
}

function serializeManualRenderOutputBlock(key, value, indent) {
  const normalized = normalizeManualRenderOutput(value);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const deep = " ".repeat(indent + 4);
  const lines = [`${prefix}${key}:`, `${nested}type: ${formatYamlScalar(normalized.type)}`];
  lines.push(`${nested}size:`);
  if (normalized.type === "physical") {
    lines.push(`${deep}width: ${formatSceneDistance(normalized.size.width)}`);
    lines.push(`${deep}height: ${formatSceneDistance(normalized.size.height)}`);
    lines.push(`${nested}resolution:`);
    lines.push(`${deep}dpi: ${formatYamlNumberScalar(normalized.resolutionDpi)}`);
    if (!manualPhysicalPaddingIsZero(normalized.padding)) {
      lines.push(...serializeManualPhysicalPaddingBlock("padding", normalized.padding, indent + 2));
    }
    return lines;
  }
  lines.push(`${deep}width_px: ${formatYamlNumberScalar(normalized.size.widthPx)}`);
  lines.push(`${deep}height_px: ${formatYamlNumberScalar(normalized.size.heightPx)}`);
  if (!manualPixelPaddingIsZero(normalized.padding)) {
    lines.push(...serializeManualPixelPaddingBlock("padding", normalized.padding, indent + 2));
  }
  return lines;
}

function serializeManualPixelPaddingBlock(key, padding, indent) {
  const normalized = normalizeManualPixelPadding(padding);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  return [
    `${prefix}${key}:`,
    `${nested}top_px: ${formatYamlNumberScalar(normalized.topPx)}`,
    `${nested}right_px: ${formatYamlNumberScalar(normalized.rightPx)}`,
    `${nested}bottom_px: ${formatYamlNumberScalar(normalized.bottomPx)}`,
    `${nested}left_px: ${formatYamlNumberScalar(normalized.leftPx)}`,
  ];
}

function serializeManualPhysicalPaddingBlock(key, padding, indent) {
  const normalized = normalizeManualPhysicalPadding(padding);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  return [
    `${prefix}${key}:`,
    `${nested}top: ${formatSceneDistance(normalized.top)}`,
    `${nested}right: ${formatSceneDistance(normalized.right)}`,
    `${nested}bottom: ${formatSceneDistance(normalized.bottom)}`,
    `${nested}left: ${formatSceneDistance(normalized.left)}`,
  ];
}

function manualPixelPaddingIsZero(padding) {
  const normalized = normalizeManualPixelPadding(padding);
  return ["topPx", "rightPx", "bottomPx", "leftPx"].every(
    (key) => Number(normalized[key]) === 0,
  );
}

function manualPhysicalPaddingIsZero(padding) {
  const normalized = normalizeManualPhysicalPadding(padding);
  return ["top", "right", "bottom", "left"].every(
    (key) => Number(normalized[key].value) === 0,
  );
}

function serializeManualEnvironmentOverrideBlock(environment, indent) {
  const normalized = normalizeManualEnvironmentOverride(environment);
  if (!normalized.floorColor) {
    return [];
  }
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const deep = " ".repeat(indent + 4);
  return [
    `${prefix}environment:`,
    `${nested}floor:`,
    `${deep}color: ${formatYamlQuotedScalar(normalized.floorColor)}`,
  ];
}

function serializeManualFramingBlock(key, framing, indent) {
  const normalized = normalizeManualFraming(framing);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const deep = " ".repeat(indent + 4);
  const lines = [
    `${prefix}${key}:`,
    `${nested}type: fit`,
    `${nested}target:`,
    `${deep}type: ${formatYamlScalar(normalized.target.type)}`,
  ];
  if (normalized.target.type === "objects") {
    if (normalized.target.objectIds.length === 0) {
      lines.push(`${deep}object_ids: []`);
    } else {
      lines.push(`${deep}object_ids:`);
      for (const objectId of normalized.target.objectIds) {
        lines.push(`${deep}  - ${formatYamlScalar(objectId)}`);
      }
    }
  }
  lines.push(`${nested}margin_ratio: ${formatYamlNumberScalar(normalized.marginRatio)}`);
  return lines;
}

function serializeManualCountLabelBlock(key, countLabel, indent) {
  const normalized = normalizeManualCountLabel(countLabel);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const lines = [`${prefix}${key}:`, `${nested}mode: ${formatYamlScalar(normalized.mode)}`];
  lines.push(...serializeManualTextStyleBlock("style", normalized.style, indent + 2));
  lines.push(...serializeManualTextPlacementBlock("placement", normalized.placement, indent + 2));
  return lines;
}

function serializeManualAdditionSymbolBlock(value, indent) {
  const normalized = normalizeManualAdditionSymbol(value);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const lines = [
    `${prefix}addition_symbol:`,
    `${nested}text: ${formatYamlQuotedScalar(normalized.text)}`,
  ];
  lines.push(...serializeManualTextStyleBlock("style", normalized.style, indent + 2));
  return lines;
}

function serializeManualTextStyleBlock(key, style, indent) {
  const normalized = normalizeManualTextStyle(style);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const lines = [
    `${prefix}${key}:`,
    `${nested}color: ${formatYamlQuotedScalar(normalized.color)}`,
    `${nested}font_size_px: ${formatYamlNumberScalar(normalized.fontSizePx)}`,
  ];
  lines.push(...serializeManualFontBlock("font", normalized.font, indent + 2));
  return lines;
}

function serializeManualFontBlock(key, font, indent) {
  const normalized = normalizeManualFont(font);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const lines = [`${prefix}${key}:`, `${nested}type: ${formatYamlScalar(normalized.type)}`];
  if (normalized.type === "system") {
    lines.push(`${nested}family: ${formatYamlScalar(normalized.family)}`);
    if (normalized.fallbacks.length === 0) {
      lines.push(`${nested}fallbacks: []`);
    } else {
      lines.push(`${nested}fallbacks:`);
      for (const fallback of normalized.fallbacks) {
        lines.push(`${nested}  - ${formatYamlScalar(fallback)}`);
      }
    }
    lines.push(`${nested}weight: ${formatYamlScalar(normalized.weight)}`);
    lines.push(`${nested}slant: ${formatYamlScalar(normalized.slant)}`);
  } else if (normalized.type === "file") {
    lines.push(`${nested}path: ${formatYamlQuotedScalar(normalized.path)}`);
  }
  return lines;
}

function serializeManualTextPlacementBlock(key, placement, indent) {
  const normalized = normalizeManualTextPlacement(placement);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  return [
    `${prefix}${key}:`,
    `${nested}anchor: ${formatYamlScalar(normalized.anchor)}`,
    `${nested}offset_x_px: ${formatYamlNumberScalar(normalized.offsetXPx)}`,
    `${nested}offset_y_px: ${formatYamlNumberScalar(normalized.offsetYPx)}`,
  ];
}

function serializeManualRenderStyleSetBlock(value) {
  const normalized = normalizeManualRenderStyleSet(value);
  const lines = ["render_style:"];
  lines.push(...serializeManualRenderStyleBlock("default", normalized.default, 2));
  if (normalized.new) {
    lines.push(...serializeManualRenderStyleBlock("new", normalized.new, 2));
  }
  if (normalized.old) {
    lines.push(...serializeManualRenderStyleBlock("old", normalized.old, 2));
  }
  if (normalized.enactmentBase) {
    lines.push(
      ...serializeManualRenderStyleBlock(
        "enactment-base",
        normalized.enactmentBase,
        2,
      ),
    );
  }
  if (normalized.enactmentMoving) {
    lines.push(
      ...serializeManualRenderStyleBlock(
        "enactment-moving",
        normalized.enactmentMoving,
        2,
      ),
    );
  }
  return lines;
}

function serializeManualRenderStyleBlock(key, style, indent) {
  const normalized = normalizeManualRenderStyle(style);
  const prefix = " ".repeat(indent);
  const lines = [`${prefix}${key}:`];
  lines.push(...serializeManualEmphasisBlock(normalized.emphasis, indent + 2));
  if (normalized.edgeStyle) {
    lines.push(...serializeManualEdgeStyleBlock(normalized.edgeStyle, indent + 2));
  }
  return lines;
}

function serializeManualEmphasisBlock(emphasis, indent) {
  const normalized = normalizeManualEmphasis(emphasis);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const lines = [
    `${prefix}emphasis:`,
    `${nested}type: ${formatYamlScalar(normalized.type)}`,
  ];
  if (normalized.type === "faded") {
    lines.push(`${nested}target_color: ${formatYamlQuotedScalar(normalized.targetColor)}`);
    lines.push(`${nested}coefficient: ${formatYamlNumberScalar(normalized.coefficient)}`);
  } else if (normalized.type === "transparent") {
    lines.push(`${nested}opacity: ${formatYamlNumberScalar(normalized.opacity)}`);
  }
  return lines;
}

function serializeManualEdgeStyleBlock(edgeStyle, indent) {
  const normalized = normalizedSceneEdgeStyleDraft(edgeStyle);
  const prefix = " ".repeat(indent);
  const nested = " ".repeat(indent + 2);
  const deep = " ".repeat(indent + 4);
  const lines = [`${prefix}edge_style:`, `${nested}shading:`];
  lines.push(`${deep}type: ${formatYamlScalar(normalized.shadingType)}`);
  if (normalized.shadingType === "fixed") {
    lines.push(
      `${deep}color: ${formatYamlQuotedScalar(
        rgbaHexFromRgbAndOpacity(normalized.fixedColor, normalized.fixedOpacity),
      )}`,
    );
  } else if (normalized.shadingType === "relative") {
    lines.push(`${deep}lightness_delta: ${formatYamlNumberScalar(normalized.lightnessDelta)}`);
  }
  lines.push(`${nested}crease_angle_degrees: ${formatYamlNumberScalar(normalized.creaseAngleDegrees)}`);
  lines.push(`${nested}include_boundary_edges: ${formatYamlBoolean(normalized.includeBoundaryEdges)}`);
  lines.push(`${nested}surface_offset_mm: ${formatYamlNumberScalar(normalized.surfaceOffsetMm)}`);
  lines.push(
    `${nested}width_mm: ${
      normalized.widthMm === null ? "null" : formatYamlNumberScalar(normalized.widthMm)
    }`,
  );
  return lines;
}

function manualStyleDetailDataFromDraft(tab, draft) {
  const normalized = normalizedManualStyleDraft(draft);
  return {
    subassembly: {
      scene_preset: normalized.subassembly.scenePresetId ? assetReferenceDetail(tab, "scene-preset", normalized.subassembly.scenePresetId) : null,
      background: normalized.subassembly.background,
    },
    buffer: {
      scene_preset: normalized.buffer.scenePresetId
        ? assetReferenceDetail(tab, "scene-preset", normalized.buffer.scenePresetId)
        : null,
      view: normalized.buffer.view,
      presentation: normalized.buffer.presentation,
    },
    repetition: {
      scene_preset: normalized.repetition.scenePresetId
        ? assetReferenceDetail(
            tab,
            "scene-preset",
            normalized.repetition.scenePresetId,
          )
        : null,
      presentation: normalized.repetition.presentation,
      hide_original: normalized.repetition.hideOriginal,
      frame: normalized.repetition.frame,
    },
    complex: {
      allow: normalized.complex.allow,
      repetition_with_subassembly: normalized.complex.repetitionWithSubassembly,
      buffer: normalized.complex.buffer,
      repetition: normalized.complex.repetition,
      base_margin_ratio: normalized.complex.baseMarginRatio,
      buffer_overlay: normalized.complex.bufferOverlay,
      repetition_overlay: normalized.complex.repetitionOverlay,
    },
    render_style: normalized.renderStyle,
  };
}

function transformTemplateDraft(tab) {
  const pending = pendingStructuredDraft(tab, "transform-template");
  if (pending) {
    return normalizedTransformTemplateDraft(pending);
  }
  return transformTemplateFallbackDraft(tab);
}

function transformTemplateFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return {
    steps: normalizedTransformationSteps(data.transformation_steps || []),
  };
}

function parseTransformTemplateSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  const result = { steps: null };
  const block = rootYamlBlock(lines, "transformation");
  if (!block) {
    return result;
  }
  result.steps = parseTransformationSteps(lines.slice(block.start + 1, block.end));
  return result;
}

export { defaultManualEmphasis, manualStyleDetailDataFromDraft, manualStyleSourceObject, transformTemplateDraft };
