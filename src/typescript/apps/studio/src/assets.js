import { assetDetailData, formatYamlFormulaScalar, formatYamlNumberScalar, formatYamlQuotedScalar, formatYamlScalar, normalizeMaterialCoefficient, normalizeMaterialOpacity, normalizeVideoExportProfileDraft, normalizeVideoFrameSizeDraft, normalizedDocumentExportOutputIntent, normalizedDocumentExportProfileDraft, normalizedMaterialDraft, normalizedOpacityPercent, nullableTextValue, numberValue, parseIndentedScalarBlock, parseYamlNullableScalar, pendingStructuredDraft, replaceOrInsertRootBlock, replaceOrInsertRootScalar, replaceOrInsertRootScalarWithFormatter, rootYamlBlock, rootYamlScalarValue, videoFrameSizeSourceObject } from "./foundation.js";
import { assetReferenceDetail, renderMaterialPreviewSummary, serializeMaterialVendorInfoBlock } from "./values.js";

function setDraft(tab) {
  const pending = pendingStructuredDraft(tab, "set");
  if (pending) {
    return normalizedSetDraft(pending, tab);
  }
  return normalizedSetDraft(assetDetailData(tab) || {}, tab);
}

function normalizedSetDraft(draft = {}, tab = null) {
  return {
    id: String(draft.id || tab?.asset?.asset_id || ""),
    description:
      draft.description === null || draft.description === undefined
        ? ""
        : String(draft.description),
    tags: Array.isArray(draft.tags)
      ? draft.tags.map((tag) => String(tag)).filter(Boolean)
      : [],
    bricks: Array.isArray(draft.bricks)
      ? draft.bricks.map(normalizedSetBrickDraft)
      : [],
  };
}

function normalizedSetBrickDraft(brick = {}) {
  return {
    alias: String(brick.alias || ""),
    materializedBrickId: String(
      brick.materializedBrickId || brick.materialized_brick_id || "",
    ),
    extraCount: String(brick.extraCount ?? brick.extra_count ?? 0),
    count:
      brick.count === "" || brick.count === null || brick.count === undefined
        ? ""
        : String(brick.count),
  };
}

function cloneSetDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedSetDraft(draft)));
}

function setSourceWithDraft(draft) {
  const normalized = normalizedSetDraft(draft);
  const lines = [
    `id: ${formatYamlScalar(normalized.id)}`,
  ];
  if (normalized.description.trim()) {
    lines.push(`description: ${formatYamlQuotedScalar(normalized.description)}`);
  }
  if (normalized.tags.length > 0) {
    lines.push("tags:");
    for (const tag of normalized.tags) {
      lines.push(`  - ${formatYamlScalar(tag)}`);
    }
  }
  if (normalized.bricks.length === 0) {
    lines.push("bricks: []");
  } else {
    lines.push("bricks:");
    for (const brick of normalized.bricks) {
      lines.push(`  - alias: ${formatYamlScalar(brick.alias)}`);
      lines.push(
        `    materialized_brick_id: ${formatYamlScalar(
          brick.materializedBrickId,
        )}`,
      );
      lines.push(`    count: ${formatYamlNumberScalar(brick.count)}`);
      if (Number(brick.extraCount)) lines.push(`    extra_count: ${formatYamlNumberScalar(brick.extraCount)}`);
    }
  }
  return `${lines.join("\n")}\n`;
}

function setSourceObject(draft) {
  const normalized = normalizedSetDraft(draft);
  return {
    id: normalized.id,
    description: nullableTextValue(normalized.description),
    tags: normalized.tags,
    bricks: normalized.bricks.map((brick) => ({
      alias: brick.alias,
      materialized_brick_id: brick.materializedBrickId,
      count: normalizedSetBrickCountNumber(brick.count),
      extra_count: normalizedSetBrickCountNumber(brick.extraCount),
    })),
  };
}

function setDetailDataFromDraft(tab, draft) {
  const normalized = normalizedSetDraft(draft, tab);
  return {
    id: normalized.id,
    description: nullableTextValue(normalized.description),
    tags: normalized.tags,
    bricks: normalized.bricks.map((brick) => ({
      alias: brick.alias,
      materialized_brick: assetReferenceDetail(
        tab,
        "materialized-brick",
        brick.materializedBrickId,
      ),
      count: normalizedSetBrickCountNumber(brick.count),
      extra_count: normalizedSetBrickCountNumber(brick.extraCount),
    })),
  };
}

function setBrickAliases(draft) {
  return (draft.bricks || []).map((brick) => String(brick.alias || "").trim());
}

function setBrickHasErrors(brick, aliases) {
  return setBrickErrors(brick, aliases).length > 0;
}

function setBrickErrors(brick, aliases) {
  const errors = [];
  const alias = String(brick.alias || "").trim();
  if (!alias) {
    errors.push("Alias is required.");
  } else if (aliases.filter((candidate) => candidate === alias).length > 1) {
    errors.push("Alias must be unique.");
  }
  if (!String(brick.materializedBrickId || "").trim()) {
    errors.push("Materialized brick is required.");
  }
  for (const [label, value] of [["Count", brick.count], ["Extra", brick.extraCount ?? 0]]) {
    if (!Number.isSafeInteger(normalizedSetBrickCountNumber(value)) || Number(value) < 0) {
      errors.push(label + " must be a non-negative integer.");
    }
  }
  return errors;
}

function normalizedSetBrickCountNumber(value) {
  const parsed = Number(value);
  return String(value ?? "").trim() && Number.isSafeInteger(parsed) ? parsed : null;
}

function setBrickAliasBase(materializedBrickId) {
  const base = String(materializedBrickId || "brick")
    .trim()
    .toLowerCase()
    .replaceAll(/[^a-z0-9_-]+/g, "-")
    .replaceAll(/^-+|-+$/g, "");
  return base || "brick";
}

function uniqueCopiedName(baseName, existingNames, fallbackName = "item") {
  const base = String(baseName || fallbackName).trim() || fallbackName;
  const copyBase = `${base}-copy`;
  const existing = new Set(
    (existingNames || []).map((name) => String(name || "").trim()),
  );
  if (!existing.has(copyBase)) {
    return copyBase;
  }
  let suffix = 2;
  while (existing.has(`${copyBase}-${suffix}`)) {
    suffix += 1;
  }
  return `${copyBase}-${suffix}`;
}

function uniqueSetBrickAlias(base, aliases) {
  const normalizedBase = setBrickAliasBase(base);
  const existing = new Set(aliases.map((alias) => String(alias || "").trim()));
  if (!existing.has(normalizedBase)) {
    return normalizedBase;
  }
  let suffix = 2;
  while (existing.has(`${normalizedBase}-${suffix}`)) {
    suffix += 1;
  }
  return `${normalizedBase}-${suffix}`;
}

function uniqueSetBrickCopyAlias(base, aliases) {
  return uniqueCopiedName(setBrickAliasBase(base), aliases, "brick");
}

function refreshMaterialPreviewSummaries(tab) {
  document
    .querySelectorAll(
      `[data-material-preview-summary-tab-id="${CSS.escape(tab.tabId)}"]`,
    )
    .forEach((element) => {
      element.replaceWith(renderMaterialPreviewSummary(tab));
    });
}

function coefficientPercentToMaterialValue(percent) {
  return normalizedOpacityPercent(percent) / 100;
}

function formatMaterialOpacity(value) {
  const normalized = normalizeMaterialOpacity(value);
  return String(Number(normalized.toFixed(4)));
}

function formatMaterialCoefficient(value, fallback) {
  const normalized = normalizeMaterialCoefficient(value, fallback);
  return String(Number(normalized.toFixed(4)));
}

function materialSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const normalized = normalizedMaterialDraft(draft);
  replaceOrInsertRootScalar(lines, "type", normalized.type, "id");
  replaceOrInsertRootBlock(
    lines,
    "vendor_info",
    serializeMaterialVendorInfoBlock(normalized),
    "type",
  );
  replaceOrInsertRootBlock(
    lines,
    "representation",
    serializeMaterialRepresentationBlock(normalized),
    "vendor_info",
  );
  return `${lines.join("\n")}\n`;
}

function serializeMaterialRepresentationBlock(draft) {
  const normalized = normalizedMaterialDraft(draft);
  return [
    "representation:",
    `  color: ${formatYamlQuotedScalar(normalized.color)}`,
    `  opacity: ${formatMaterialOpacity(normalized.opacity)}`,
    `  metallic: ${formatMaterialCoefficient(normalized.metallic, 0)}`,
    `  roughness: ${formatMaterialCoefficient(normalized.roughness, 0.65)}`,
    ...(normalized.bevel_radius_mm != null ? [`  bevel_radius_mm: ${normalized.bevel_radius_mm}`] : []),
    ...(normalized.specular_strength !== 0.5 ? [`  specular_strength: ${normalized.specular_strength}`] : []),
    ...(normalized.transmission ? ["  transmission:",
      ...Object.entries(normalized.transmission).map(([key, value]) => `    ${key}: ${value}`),
    ] : []),
    ...(normalized.surface_texture ? ["  surface_texture:",
      ...Object.entries(normalized.surface_texture).map(([key, value]) => `    ${key}: ${value}`),
    ] : []),
    ...(normalized.print_layers ? ["  print_layers:",
      ...Object.entries(normalized.print_layers).flatMap(([key, value]) =>
        typeof value === "object"
          ? [`    ${key}:`, ...Object.entries(value).map(([axis, n]) => `      ${axis}: ${n}`)]
          : [`    ${key}: ${value}`]),

    ] : []),
    ...(normalized.specks.length ? ["  specks:", ...normalized.specks.flatMap((item) => [
      `    - color: ${formatYamlQuotedScalar(item.color)}`,
      `      size: ${item.size}`,
      `      coverage: ${item.coverage}`,
    ])] : []),
  ];
}

function materialSourceObject(draft) {
  const normalized = normalizedMaterialDraft(draft);
  return {
    type: normalized.type,
    vendor_info: materialDetailDataFromDraft(normalized).vendor_info,
    representation: {
      color: normalized.color,
      opacity: normalized.opacity,
      metallic: normalized.metallic,
      roughness: normalized.roughness,
      ...(normalized.bevel_radius_mm != null ? {bevel_radius_mm: normalized.bevel_radius_mm} : {}),
      ...(normalized.specular_strength !== 0.5 ? { specular_strength: normalized.specular_strength } : {}),
      ...(normalized.transmission ? { transmission: normalized.transmission } : {}),
      ...(normalized.surface_texture ? { surface_texture: normalized.surface_texture } : {}),
      ...(normalized.print_layers ? { print_layers: normalized.print_layers } : {}),
      ...(normalized.specks.length ? { specks: normalized.specks } : {}),
    },
  };
}

function materialDetailDataFromDraft(draft) {
  const normalized = normalizedMaterialDraft(draft);
  return {
    type: normalized.type,
    color: normalized.color,
    opacity: normalized.opacity,
    metallic: normalized.metallic,
    roughness: normalized.roughness,
    bevel_radius_mm: normalized.bevel_radius_mm,
    specular_strength: normalized.specular_strength,
    transmission: normalized.transmission,
    surface_texture: normalized.surface_texture,
    print_layers: normalized.print_layers,
    specks: normalized.specks,
    vendor_info: {
      vendor_name: nullableTextValue(normalized.vendorInfo.vendorName),
      vendor_material_id: nullableTextValue(normalized.vendorInfo.vendorMaterialId),
      vendor_material_name: nullableTextValue(normalized.vendorInfo.vendorMaterialName),
    },
  };
}

function variableDraft(tab) {
  const pending = pendingStructuredDraft(tab, "variable-definition");
  if (pending) {
    return normalizedVariableDraft(pending);
  }
  return variableFallbackDraft(tab);
}

function variableFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return normalizedVariableDraft({
    value: data.formula || data.preview?.formula || "",
  });
}

function parseVariableSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  return {
    value: rootYamlScalarValue(lines, "value"),
  };
}

function normalizedVariableDraft(draft) {
  return {
    value: draft.value || "",
  };
}

function variableSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  replaceOrInsertRootScalarWithFormatter(
    lines,
    "value",
    normalizedVariableDraft(draft).value,
    "id",
    formatYamlFormulaScalar,
  );
  return `${lines.join("\n")}\n`;
}

function variableSourceObject(draft) {
  return {
    value: normalizedVariableDraft(draft).value,
  };
}

function variableDetailDataFromDraft(draft) {
  const normalized = normalizedVariableDraft(draft);
  return {
    formula: normalized.value,
    preview: {
      formula: normalized.value,
      value: null,
      unit: null,
      formatted_value: null,
      error: null,
    },
  };
}

function documentExportProfileDraft(tab) {
  const pending = pendingStructuredDraft(tab, "document-export-profile");
  if (pending) {
    return cloneDocumentExportProfileDraft(pending);
  }
  return documentExportProfileFallbackDraft(tab);
}

function documentExportProfileFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return normalizedDocumentExportProfileDraft({
    format: data.format || "pdf",
    description: data.description || "",
    conformance: data.conformance || "standard",
    outputIntent: documentExportOutputIntentFromDetail(data["output-intent"]),
  });
}

function parseDocumentExportProfileSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  const result = {
    format: rootYamlScalarValue(lines, "format"),
    description: rootYamlScalarValue(lines, "description"),
    conformance: rootYamlScalarValue(lines, "conformance"),
    outputIntent: null,
  };
  const outputIntentBlock = rootYamlBlock(lines, "output-intent");
  if (outputIntentBlock) {
    const fields = parseIndentedScalarBlock(
      lines.slice(outputIntentBlock.start + 1, outputIntentBlock.end),
    );
    const hasIccProfile = Object.hasOwn(fields, "icc-profile");
    const registered = parseYamlNullableScalar(fields.registered);
    const iccProfile = parseYamlNullableScalar(fields["icc-profile"]);
    result.outputIntent = normalizedDocumentExportOutputIntent({
      source: hasIccProfile ? "icc-profile" : "registered",
      registered: registered ?? "",
      iccProfile: iccProfile ?? "",
    });
  }
  return result;
}

function documentExportOutputIntentFromDetail(outputIntent) {
  if (!outputIntent) {
    return defaultDocumentExportOutputIntent();
  }
  const hasIccProfile =
    outputIntent["icc-profile"] !== undefined && outputIntent["icc-profile"] !== null;
  return normalizedDocumentExportOutputIntent({
    source: hasIccProfile ? "icc-profile" : "registered",
    registered: outputIntent.registered || "",
    iccProfile: outputIntent["icc-profile"] || "",
  });
}

function defaultDocumentExportOutputIntent() {
  return {
    source: "registered",
    registered: "FOGRA27",
    iccProfile: "",
  };
}

function cloneDocumentExportProfileDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedDocumentExportProfileDraft(draft)));
}

function documentExportProfileSourceObject(draft) {
  const normalized = normalizedDocumentExportProfileDraft(draft);
  const data = {
    format: normalized.format,
    description: nullableTextValue(normalized.description),
  };
  if (normalized.conformance === "pdf-x-1a-2003") {
    data.conformance = normalized.conformance;
    data["output-intent"] = documentExportOutputIntentDetailFromDraft(
      normalized.outputIntent,
    );
  }
  return data;
}

function documentExportProfileDetailDataFromDraft(draft) {
  const normalized = normalizedDocumentExportProfileDraft(draft);
  return {
    format: normalized.format,
    description: nullableTextValue(normalized.description),
    conformance: normalized.conformance,
    "output-intent":
      normalized.conformance === "pdf-x-1a-2003"
        ? documentExportOutputIntentDetailFromDraft(normalized.outputIntent)
        : null,
  };
}

function documentExportOutputIntentDetailFromDraft(outputIntent) {
  const normalized = normalizedDocumentExportOutputIntent(outputIntent);
  if (normalized.source === "icc-profile") {
    return {
      registered: null,
      "icc-profile": nullableTextValue(normalized.iccProfile),
    };
  }
  return {
    registered: nullableTextValue(normalized.registered),
    "icc-profile": null,
  };
}

function videoExportProfileDraft(tab) {
  const pending = pendingStructuredDraft(tab, "video-export-profile");
  if (pending) {
    return cloneVideoExportProfileDraft(pending);
  }
  const cached = tab.companionState?.videoExportProfileDraft;
  if (cached?.content === tab.content) {
    return cloneVideoExportProfileDraft(cached.draft);
  }
  const data = assetDetailData(tab) || {};
  const draft = normalizeVideoExportProfileDraft({
    id: tab.asset?.asset_id || data.id || "video-profile",
    description: data.description ?? "",
    tags: data.tags || tab.asset?.tags || [],
    frameSize: videoFrameSizeDraftFromYaml(data.frame_size),
    frameRate: data.frame_rate ?? "30",
    container: data.container ?? "mp4",
    codec: data.codec ?? "h264",
    bitrate: data.bitrate ?? "",
    pixelFormat: data.pixel_format ?? "",
  });
  tab.companionState ||= {};
  tab.companionState.videoExportProfileDraft = {
    content: tab.content,
    draft: cloneVideoExportProfileDraft(draft),
  };
  return draft;
}

function cloneVideoExportProfileDraft(draft) {
  return JSON.parse(JSON.stringify(normalizeVideoExportProfileDraft(draft)));
}

function videoExportProfileDetailDataFromDraft(draft) {
  const normalized = normalizeVideoExportProfileDraft(draft);
  return {
    id: normalized.id,
    description: nullableTextValue(normalized.description),
    tags: normalized.tags,
    frame_size: videoFrameSizeDetailFromDraft(normalized.frameSize),
    frame_rate: numberValue(normalized.frameRate, 30),
    container: normalized.container,
    codec: normalized.codec,
    bitrate: nullableTextValue(normalized.bitrate),
    pixel_format: nullableTextValue(normalized.pixelFormat),
  };
}

function videoFrameSizeDraftFromYaml(value = {}) {
  if (!value) {
    return defaultVideoFrameSizeDraft();
  }
  return normalizeVideoFrameSizeDraft({
    type: String(value.type || "").replace("-video-frame-size", ""),
    heightPx: value.height_px ?? value.heightPx,
    widthPx: value.width_px ?? value.widthPx,
  });
}

function defaultVideoFrameSizeDraft(type = "height", previous = {}) {
  return normalizeVideoFrameSizeDraft({
    type,
    heightPx: previous.heightPx || "1080",
    widthPx: previous.widthPx || "1920",
  });
}

function videoFrameSizeDetailFromDraft(value) {
  const source = videoFrameSizeSourceObject(value);
  return {
    type: `${source.type}-video-frame-size`,
    ...source,
  };
}

export { cloneDocumentExportProfileDraft, cloneSetDraft, cloneVideoExportProfileDraft, coefficientPercentToMaterialValue, defaultDocumentExportOutputIntent, defaultVideoFrameSizeDraft, documentExportProfileDetailDataFromDraft, documentExportProfileDraft, documentExportProfileSourceObject, materialDetailDataFromDraft, materialSourceObject, normalizedSetBrickCountNumber, normalizedSetDraft, normalizedVariableDraft, refreshMaterialPreviewSummaries, setBrickAliasBase, setBrickAliases, setBrickErrors, setBrickHasErrors, setDetailDataFromDraft, setDraft, setSourceObject, uniqueCopiedName, uniqueSetBrickAlias, uniqueSetBrickCopyAlias, variableDetailDataFromDraft, variableDraft, variableSourceObject, videoExportProfileDetailDataFromDraft, videoExportProfileDraft };
