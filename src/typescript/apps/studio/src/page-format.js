import { assetDetailData, formatYamlNumberScalar, formatYamlQuotedScalar, formatYamlScalar, normalizePageFormatDistance, normalizePageFormatDistanceUnit, normalizeSceneDistance, normalizeSceneDistanceUnit, normalizeSceneEdgeShadingType, pageFormatDistance, parseYamlScalar, pendingStructuredDraft, replaceOrInsertRootBlock, replaceOrInsertRootBlockAfterAny, rootYamlBlock, sceneDistance, stripYamlInlineComment, titleCase } from "./foundation.js";
import { materialPreviewForId } from "./preview-controls.js";
import { assetReferenceDetail, normalizePageFormatPadding, normalizedPageFormatDraft, normalizedSceneEdgeStyleDraft } from "./values.js";

function sceneEdgeShadingLabel(type) {
  return {
    relative: "Relative",
    fixed: "Fixed color",
    "natural-chamfer": "Natural chamfer",
    "no-lines": "No lines",
  }[type] || "Relative";
}

function defaultSceneEdgeStyle(type, previous = {}) {
  const normalizedPrevious = normalizedSceneEdgeStyleDraft(previous);
  return normalizedSceneEdgeStyleDraft({
    ...normalizedPrevious,
    shadingType: normalizeSceneEdgeShadingType(type),
  });
}

function pageFormatDraft(tab) {
  const pending = pendingStructuredDraft(tab, "page-format");
  if (pending) {
    return clonePageFormatDraft(pending);
  }
  const data = assetDetailData(tab) || {};
  return normalizedPageFormatDraft({
    description: data.description,
    pageSize: pageFormatSizeDraftFromDetail(data.page_size),
    resolutionDpi: data.resolution?.dpi,
    margins: pageFormatMarginsDraftFromDetail(data.margins),
    bleed: pageFormatPaddingDraftFromDetail(data.bleed),
    safeArea: pageFormatPaddingDraftFromDetail(data.safe_area),
  });
}

function parsePageFormatSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  return {
    pageSize: parsePageFormatSizeBlock(lines),
    resolutionDpi: parsePageFormatResolutionBlock(lines),
    margins: parsePageFormatMarginsBlock(lines),
    bleed: parsePageFormatPaddingRootBlock(lines, "bleed"),
    safeArea: parsePageFormatPaddingRootBlock(lines, "safe_area"),
  };
}

function parsePageFormatSizeBlock(lines) {
  const block = rootYamlBlock(lines, "page_size");
  if (!block) {
    return {};
  }
  return parsePageFormatDistanceFields(lines.slice(block.start + 1, block.end), [
    "width",
    "height",
  ]);
}

function parsePageFormatResolutionBlock(lines) {
  const block = rootYamlBlock(lines, "resolution");
  if (!block) {
    return null;
  }
  for (const line of lines.slice(block.start + 1, block.end)) {
    const match = stripYamlInlineComment(line).match(/^\s+dpi:\s*(.*?)\s*$/);
    if (match) {
      return parseYamlScalar(match[1]);
    }
  }
  return null;
}

function parsePageFormatMarginsBlock(lines) {
  const block = rootYamlBlock(lines, "margins");
  if (!block) {
    return {};
  }
  const blockLines = lines.slice(block.start + 1, block.end);
  const directPadding = parsePageFormatPaddingLines(blockLines, 2);
  const result = {
    default: directPadding || null,
    odd: null,
    even: null,
  };
  for (const section of ["default", "odd", "even"]) {
    const sectionLines = pageFormatNestedBlockLines(blockLines, section, 2);
    if (sectionLines) {
      result[section] = parsePageFormatPaddingLines(sectionLines, 4);
    }
  }
  return result;
}

function parsePageFormatPaddingRootBlock(lines, key) {
  const block = rootYamlBlock(lines, key);
  if (!block) {
    return null;
  }
  return parsePageFormatPaddingLines(lines.slice(block.start + 1, block.end), 2);
}

function pageFormatNestedBlockLines(lines, key, indent) {
  const prefix = " ".repeat(indent);
  const start = lines.findIndex((line) =>
    stripYamlInlineComment(line).startsWith(`${prefix}${key}:`),
  );
  if (start < 0) {
    return null;
  }
  let end = lines.length;
  for (let index = start + 1; index < lines.length; index += 1) {
    const clean = stripYamlInlineComment(lines[index]);
    if (clean.startsWith(prefix) && !clean.startsWith(`${prefix} `)) {
      end = index;
      break;
    }
  }
  return lines.slice(start + 1, end);
}

function parsePageFormatPaddingLines(lines, indent) {
  const fields = parsePageFormatDistanceFields(lines, [
    "top",
    "right",
    "bottom",
    "left",
  ], indent);
  if (Object.keys(fields).length === 0) {
    return null;
  }
  return fields;
}

function parsePageFormatDistanceFields(lines, keys, indent = 2) {
  const result = {};
  const prefix = " ".repeat(indent);
  for (const line of lines) {
    const clean = stripYamlInlineComment(line);
    for (const key of keys) {
      const match = clean.match(new RegExp(`^${prefix}${key}:\\s*(.*?)\\s*$`));
      if (match) {
        result[key] = parsePageFormatDistance(match[1], pageFormatDistance("0"));
      }
    }
  }
  return result;
}

function clonePageFormatPadding(padding) {
  return JSON.parse(JSON.stringify(normalizePageFormatPadding(padding)));
}

function clonePageFormatDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedPageFormatDraft(draft)));
}

function pageFormatMarginMode(draft) {
  return draft.margins?.odd || draft.margins?.even ? "odd-even" : "default";
}

function pageFormatSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const normalized = normalizedPageFormatDraft(draft);
  replaceOrInsertRootBlockAfterAny(
    lines,
    "page_size",
    serializePageFormatSizeBlock(normalized),
    ["description", "id"],
  );
  replaceOrInsertRootBlock(
    lines,
    "resolution",
    serializePageFormatResolutionBlock(normalized),
    "page_size",
  );
  replaceOrInsertRootBlock(
    lines,
    "margins",
    serializePageFormatMarginsBlock(normalized),
    "resolution",
  );
  replaceOrInsertRootBlock(
    lines,
    "bleed",
    serializePageFormatPaddingBlock("bleed", normalized.bleed),
    "margins",
  );
  replaceOrInsertRootBlock(
    lines,
    "safe_area",
    serializePageFormatPaddingBlock("safe_area", normalized.safeArea),
    "bleed",
  );
  return `${lines.join("\n")}\n`;
}

function serializePageFormatSizeBlock(draft) {
  return [
    "page_size:",
    `  width: ${formatPageFormatDistance(draft.pageSize.width)}`,
    `  height: ${formatPageFormatDistance(draft.pageSize.height)}`,
  ];
}

function serializePageFormatResolutionBlock(draft) {
  return ["resolution:", `  dpi: ${formatYamlNumberScalar(draft.resolutionDpi)}`];
}

function serializePageFormatMarginsBlock(draft) {
  const lines = ["margins:"];
  lines.push(...serializePageFormatPaddingNestedBlock("default", draft.margins.default));
  if (pageFormatMarginMode(draft) === "odd-even") {
    lines.push(
      ...serializePageFormatPaddingNestedBlock(
        "odd",
        draft.margins.odd || draft.margins.default,
      ),
    );
    lines.push(
      ...serializePageFormatPaddingNestedBlock(
        "even",
        draft.margins.even || draft.margins.default,
      ),
    );
  }
  return lines;
}

function serializePageFormatPaddingNestedBlock(key, padding) {
  const normalized = normalizePageFormatPadding(padding);
  return [
    `  ${key}:`,
    `    top: ${formatPageFormatDistance(normalized.top)}`,
    `    right: ${formatPageFormatDistance(normalized.right)}`,
    `    bottom: ${formatPageFormatDistance(normalized.bottom)}`,
    `    left: ${formatPageFormatDistance(normalized.left)}`,
  ];
}

function serializePageFormatPaddingBlock(key, padding) {
  const normalized = normalizePageFormatPadding(padding);
  return [
    `${key}:`,
    `  top: ${formatPageFormatDistance(normalized.top)}`,
    `  right: ${formatPageFormatDistance(normalized.right)}`,
    `  bottom: ${formatPageFormatDistance(normalized.bottom)}`,
    `  left: ${formatPageFormatDistance(normalized.left)}`,
  ];
}

function pageFormatDetailDataFromDraft(draft) {
  const normalized = normalizedPageFormatDraft(draft);
  return {
    page_size: {
      width: pageFormatDistanceDetail(normalized.pageSize.width),
      height: pageFormatDistanceDetail(normalized.pageSize.height),
    },
    resolution: {
      dpi: Number.parseInt(normalized.resolutionDpi, 10),
    },
    margins: {
      default: pageFormatPaddingDetail(normalized.margins.default),
      odd: normalized.margins.odd
        ? pageFormatPaddingDetail(normalized.margins.odd)
        : null,
      even: normalized.margins.even
        ? pageFormatPaddingDetail(normalized.margins.even)
        : null,
    },
    bleed: pageFormatPaddingDetail(normalized.bleed),
    safe_area: pageFormatPaddingDetail(normalized.safeArea),
  };
}

function pageFormatPaddingDetail(padding) {
  const normalized = normalizePageFormatPadding(padding);
  return {
    top: pageFormatDistanceDetail(normalized.top),
    right: pageFormatDistanceDetail(normalized.right),
    bottom: pageFormatDistanceDetail(normalized.bottom),
    left: pageFormatDistanceDetail(normalized.left),
  };
}

function pageFormatSizeDraftFromDetail(pageSize = {}) {
  return {
    width: pageFormatDistanceDraftFromDetail(pageSize?.width, pageFormatDistance("210")),
    height: pageFormatDistanceDraftFromDetail(pageSize?.height, pageFormatDistance("297")),
  };
}

function pageFormatMarginsDraftFromDetail(margins = {}) {
  return {
    default: pageFormatPaddingDraftFromDetail(margins?.default),
    odd: margins?.odd ? pageFormatPaddingDraftFromDetail(margins.odd) : null,
    even: margins?.even ? pageFormatPaddingDraftFromDetail(margins.even) : null,
  };
}

function pageFormatPaddingDraftFromDetail(padding = {}) {
  return {
    top: pageFormatDistanceDraftFromDetail(padding?.top, pageFormatDistance("0")),
    right: pageFormatDistanceDraftFromDetail(padding?.right, pageFormatDistance("0")),
    bottom: pageFormatDistanceDraftFromDetail(padding?.bottom, pageFormatDistance("0")),
    left: pageFormatDistanceDraftFromDetail(padding?.left, pageFormatDistance("0")),
  };
}

function pageFormatDistanceDraftFromDetail(distance, fallback) {
  return normalizePageFormatDistance(distance, fallback);
}

function pageFormatDistanceDetail(distance) {
  const normalized = normalizePageFormatDistance(distance);
  return {
    type: "distance",
    value: normalized.value,
    unit: normalized.unit,
  };
}

function parsePageFormatDistance(rawValue, fallback) {
  return normalizePageFormatDistance(parseSceneDistance(rawValue, fallback), fallback);
}

function pageFormatDistanceUnitLabel(unit) {
  return normalizePageFormatDistanceUnit(unit) === "meters" ? "m" : "mm";
}

function pageFormatDistanceToMillimeters(distance) {
  const normalized = normalizePageFormatDistance(distance);
  const value = Number.parseFloat(normalized.value);
  if (!Number.isFinite(value)) {
    return 0;
  }
  return normalized.unit === "meters" ? value * 1000 : value;
}

function formatPageFormatDistance(distance) {
  const normalized = normalizePageFormatDistance(distance);
  return `{value: ${formatYamlQuotedScalar(normalized.value)}, unit: ${formatYamlScalar(
    normalized.unit,
  )}}`;
}

function parseYamlBoolean(value) {
  const parsed = parseYamlScalar(value).toLowerCase();
  if (parsed === "false" || parsed === "no" || parsed === "0") {
    return false;
  }
  return parsed === "true" || parsed === "yes" || parsed === "1";
}

function parseSceneDistance(rawValue, fallback) {
  const valueMatch = rawValue.match(
    /(?:^|[,{]\s*)value:\s*(?:"([^"]*)"|'([^']*)'|([^,}]+))/,
  );
  const unitMatch = rawValue.match(/(?:^|[,{]\s*)unit:\s*([A-Za-z0-9_-]+)/);
  if (!valueMatch) {
    return sceneDistance(parseYamlScalar(rawValue), fallback.unit);
  }
  return sceneDistance(
    valueMatch[1] ?? valueMatch[2] ?? valueMatch[3]?.trim() ?? fallback.value,
    unitMatch?.[1] || fallback.unit,
  );
}

function sceneDistanceDetail(distance) {
  const normalized = normalizeSceneDistance(distance);
  return {
    type: "distance",
    value: normalized.value,
    unit: normalized.unit,
  };
}

function sceneDistanceUnitLabel(unit) {
  return normalizeSceneDistanceUnit(unit) === "meters" ? "m" : "mm";
}

function formatSceneDistance(distance) {
  const normalized = normalizeSceneDistance(distance);
  return `{value: ${formatYamlQuotedScalar(normalized.value)}, unit: ${formatYamlScalar(
    normalized.unit,
  )}}`;
}

function lightTypeIconName(type) {
  return `light-${["ambient", "directional", "point"].includes(type) ? type : "ambient"}`;
}

function lightTypeLabel(type) {
  return titleCase((type || "ambient").replaceAll("-", " "));
}

function cameraTypeIconName(type) {
  return type === "positional" ? "camera-positional" : "camera-directional";
}

function cameraTypeLabel(type) {
  return titleCase((type || "directional").replaceAll("-", " "));
}

function materializedBrickDetailDataFromDraft(tab, draft) {
  return {
    geometry: assetReferenceDetail(tab, "brick-geometry", draft.geometryId),
    materialization_type: draft.materializationType,
    materials: (draft.materials || []).map((assignment) => {
      const material = materialPreviewForId(tab, assignment.materialId);
      return {
        part_id: assignment.partId || null,
        material: assetReferenceDetail(tab, "material", assignment.materialId),
        color: material.color,
        opacity: material.opacity,
        metallic: material.metallic,
        roughness: material.roughness,
        specks: material.specks,
      };
    }),
  };
}

export { cameraTypeIconName, cameraTypeLabel, clonePageFormatDraft, clonePageFormatPadding, defaultSceneEdgeStyle, formatSceneDistance, lightTypeIconName, lightTypeLabel, materializedBrickDetailDataFromDraft, pageFormatDetailDataFromDraft, pageFormatDistanceToMillimeters, pageFormatDistanceUnitLabel, pageFormatDraft, pageFormatMarginMode, parseSceneDistance, parseYamlBoolean, sceneDistanceDetail, sceneDistanceUnitLabel, sceneEdgeShadingLabel };
