import { assetDetailData, formatYamlBoolean, formatYamlFormulaScalar, formatYamlNumberScalar, formatYamlQuotedScalar, formatYamlScalar, normalizeRgbHexColor, normalizeSceneEdgeShadingType, normalizedMaterializedBrickDraft, normalizedSceneEnvironmentDraft, numberValue, parseYamlNullableScalar, parseYamlScalar, pendingStructuredDraft, removeRootYamlNode, replaceOrInsertRootBlock, replaceOrInsertRootScalar, rgbaHexFromRgbAndOpacity, rootYamlBlock, rootYamlScalarValue, sceneDistance, splitRgbaHexColor, stripYamlInlineComment } from "./foundation.js";
import { formatSceneDistance, parseSceneDistance, parseYamlBoolean, sceneDistanceDetail } from "./page-format.js";
import { parseSimpleYamlDocument, assetReferenceDetail, normalizedSceneEdgeStyleDraft, normalizedScenePresetDraft } from "./values.js";

function orderedMaterializedBrickAssignments(tab, draft) {
  if (draft.materializationType !== "multi") {
    return draft.materials;
  }
  const inspection = tab.companionState?.modelPartsInspection;
  if (inspection?.status !== "ready" || !Array.isArray(inspection.parts)) {
    return draft.materials;
  }
  const assignmentsByPart = new Map(
    (draft.materials || [])
      .filter((assignment) => assignment.partId)
      .map((assignment) => [assignment.partId, assignment]),
  );
  const ordered = [];
  for (const part of inspection.parts) {
    const assignment = assignmentsByPart.get(part.id);
    if (assignment) {
      ordered.push(assignment);
      assignmentsByPart.delete(part.id);
    }
  }
  for (const assignment of draft.materials || []) {
    if (assignment.partId && assignmentsByPart.has(assignment.partId)) {
      ordered.push(assignment);
      assignmentsByPart.delete(assignment.partId);
    }
  }
  return ordered;
}

function materializedBrickSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  replaceOrInsertRootScalar(lines, "geometry_id", draft.geometryId, "id");
  const materialization = serializeMaterializationBlock(draft);
  const existing = rootYamlBlock(lines, "materialization");
  if (existing) {
    lines.splice(existing.start, existing.end - existing.start, ...materialization);
  } else {
    const geometryIndex = lines.findIndex((line) => line.startsWith("geometry_id:"));
    lines.splice(Math.max(geometryIndex + 1, 0), 0, ...materialization);
  }
  return `${lines.join("\n")}\n`;
}

function materializedBrickSourceObject(draft) {
  const normalized = normalizedMaterializedBrickDraft(draft);
  return {
    geometry_id: normalized.geometryId,
    materialization: materializationSourceObject(normalized),
  };
}

function materializationSourceObject(draft) {
  if (draft.materializationType === "multi") {
    return {
      type: "multi",
      materialized_parts: (draft.materials || [])
        .filter((item) => item.partId && item.materialId)
        .map((assignment) => ({
          part_id: assignment.partId || "",
          material_id: assignment.materialId || "",
        })),
    };
  }
  return {
    type: "single",
    material_id: draft.materials?.[0]?.materialId || "",
  };
}

function serializeMaterializationBlock(draft) {
  if (draft.materializationType === "multi") {
    const lines = ["materialization:", "  type: multi", "  materialized_parts:"];
    for (const assignment of (draft.materials || []).filter(
      (item) => item.partId && item.materialId,
    )) {
      lines.push(`    - part_id: ${formatYamlQuotedScalar(assignment.partId || "")}`);
      lines.push(`      material_id: ${formatYamlScalar(assignment.materialId || "")}`);
    }
    return lines;
  }
  return [
    "materialization:",
    "  type: single",
    `  material_id: ${formatYamlScalar(draft.materials?.[0]?.materialId || "")}`,
  ];
}

function parseYamlFormulaScalar(value) {
  const parsed = parseYamlScalar(value);
  return parsed === "null" ? "" : parsed;
}

function setNestedValue(target, path, value) {
  let current = target;
  for (const segment of path.slice(0, -1)) {
    current = current?.[segment];
  }
  if (current) {
    current[path.at(-1)] = value;
  }
}

function getNestedValue(target, path) {
  let current = target;
  for (const segment of path) {
    current = current?.[segment];
  }
  return current;
}

function cameraPresetDraft(tab) {
  const pending = pendingStructuredDraft(tab, "camera-preset");
  if (pending) {
    return cloneCameraPresetDraft(pending);
  }
  return cameraPresetFallbackDraft(tab);
}

function cameraPresetFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return normalizedCameraPresetDraft(data.camera_definition || data.camera || {});
}

function parseCameraPresetSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  const result = { camera: null };
  const block = rootYamlBlock(lines, "camera");
  if (block) {
    result.camera = parseCameraBlock(lines.slice(block.start + 1, block.end));
  }
  return result;
}

function parseCameraBlock(blockLines) {
  let draft = null;
  let section = null;
  for (const line of blockLines) {
    const trimmed = stripYamlInlineComment(line).trim();
    if (!trimmed) {
      continue;
    }
    const fieldMatch = trimmed.match(/^([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$/);
    if (!fieldMatch) {
      continue;
    }
    const [, key, rawValue] = fieldMatch;
    if (!rawValue) {
      if (["direction", "position", "target", "up"].includes(key)) {
        section = key;
      }
      continue;
    }
    if (key === "type") {
      draft = defaultCameraPresetDraft(parseYamlScalar(rawValue));
      section = null;
      continue;
    }
    if (!draft) {
      continue;
    }
    const value = parseYamlFormulaScalar(rawValue);
    if (key === "field_of_view") {
      draft.fieldOfView = value;
      continue;
    }
    if (section && ["x", "y", "z", "dx", "dy", "dz"].includes(key)) {
      draft[section][key] = value;
    }
  }
  return draft;
}

function normalizedCameraPresetDraft(draft) {
  const type = draft?.type === "positional" ? "positional" : "directional";
  if (type === "positional") {
    return {
      type,
      position: normalizeFormulaPoint(draft.position),
      target: normalizeFormulaPoint(draft.target),
      up: normalizeFormulaVector(draft.up, { dx: "0", dy: "0", dz: "1" }),
      fieldOfView: draft.fieldOfView || draft.field_of_view || "",
    };
  }
  return {
    type,
    direction: normalizeFormulaVector(draft.direction, {
      dx: "1",
      dy: "-1",
      dz: "0.8",
    }),
    up: normalizeFormulaVector(draft.up, { dx: "0", dy: "0", dz: "1" }),
  };
}

function normalizeFormulaPoint(value = {}, fallback = { x: "0", y: "0", z: "0" }) {
  value ||= {};
  return {
    x: value.x || fallback.x,
    y: value.y || fallback.y,
    z: value.z || fallback.z,
  };
}

function normalizeFormulaVector(
  value = {},
  fallback = { dx: "0", dy: "0", dz: "1" },
) {
  value ||= {};
  return {
    dx: value.dx || fallback.dx,
    dy: value.dy || fallback.dy,
    dz: value.dz || fallback.dz,
  };
}

function defaultCameraPresetDraft(type, previous = {}) {
  const normalized = normalizedCameraPresetDraft(previous);
  if (type === "positional") {
    return normalizedCameraPresetDraft({
      type: "positional",
      position: previous.position || { x: "40 mm", y: "-40 mm", z: "30 mm" },
      target: previous.target || { x: "0", y: "0", z: "0" },
      up: normalized.up,
      fieldOfView: previous.fieldOfView || previous.field_of_view || "35 deg",
    });
  }
  return normalizedCameraPresetDraft({
    type: "directional",
    direction: previous.direction || { dx: "1", dy: "-1", dz: "0.8" },
    up: normalized.up,
  });
}

function cloneCameraPresetDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedCameraPresetDraft(draft)));
}

function cameraPresetSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  replaceOrInsertRootBlock(lines, "camera", serializeCameraPresetBlock(draft), "id");
  return `${lines.join("\n")}\n`;
}

function serializeCameraPresetBlock(draft) {
  const normalized = normalizedCameraPresetDraft(draft);
  const lines = ["camera:", `  type: ${formatYamlScalar(normalized.type)}`];
  if (normalized.type === "positional") {
    lines.push("  position:");
    lines.push(`    x: ${formatYamlFormulaScalar(normalized.position.x)}`);
    lines.push(`    y: ${formatYamlFormulaScalar(normalized.position.y)}`);
    lines.push(`    z: ${formatYamlFormulaScalar(normalized.position.z)}`);
    lines.push("  target:");
    lines.push(`    x: ${formatYamlFormulaScalar(normalized.target.x)}`);
    lines.push(`    y: ${formatYamlFormulaScalar(normalized.target.y)}`);
    lines.push(`    z: ${formatYamlFormulaScalar(normalized.target.z)}`);
  } else {
    lines.push("  direction:");
    lines.push(`    dx: ${formatYamlFormulaScalar(normalized.direction.dx)}`);
    lines.push(`    dy: ${formatYamlFormulaScalar(normalized.direction.dy)}`);
    lines.push(`    dz: ${formatYamlFormulaScalar(normalized.direction.dz)}`);
  }
  lines.push("  up:");
  lines.push(`    dx: ${formatYamlFormulaScalar(normalized.up.dx)}`);
  lines.push(`    dy: ${formatYamlFormulaScalar(normalized.up.dy)}`);
  lines.push(`    dz: ${formatYamlFormulaScalar(normalized.up.dz)}`);
  if (normalized.type === "positional" && normalized.fieldOfView) {
    lines.push(`  field_of_view: ${formatYamlFormulaScalar(normalized.fieldOfView)}`);
  }
  return lines;
}

function cameraPresetSourceObject(draft) {
  return {
    camera: cameraPresetDetailDataFromDraft(draft).camera,
  };
}

function cameraPresetDetailDataFromDraft(draft) {
  const normalized = normalizedCameraPresetDraft(draft);
  const camera =
    normalized.type === "positional"
      ? {
          type: "positional",
          position: { ...normalized.position },
          target: { ...normalized.target },
          up: { ...normalized.up },
          field_of_view: normalized.fieldOfView || null,
        }
      : {
          type: "directional",
          direction: { ...normalized.direction },
          up: { ...normalized.up },
        };
  return {
    camera_type: normalized.type,
    camera,
    camera_definition: camera,
  };
}

function lightingPresetDraft(tab) {
  const pending = pendingStructuredDraft(tab, "lighting-preset");
  if (pending) {
    return normalizedLightingPresetDraft(pending);
  }
  return lightingPresetFallbackDraft(tab);
}

function lightingPresetFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return normalizedLightingPresetDraft({
    reflection_environment: data.reflection_environment,
    lights: (data.lights || []).map((light) => light.definition || light),
  });
}

function parseLightingPresetSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  const result = { lights: null, reflection_environment: parseSimpleYamlDocument(content).reflection_environment };
  const block = rootYamlBlock(lines, "lights");
  if (!block) {
    return result;
  }
  if (/^lights:\s*\[\]\s*$/.test(stripYamlInlineComment(lines[block.start]).trim())) {
    result.lights = [];
  } else {
    result.lights = parseLightingPresetLights(lines.slice(block.start + 1, block.end));
  }
  return result;
}

function parseLightingPresetLights(lines) {
  const lights = [];
  let current = null;
  let section = null;
  for (const line of lines) {
    const trimmed = stripYamlInlineComment(line).trim();
    if (!trimmed) {
      continue;
    }
    const itemMatch = trimmed.match(/^-\s+type:\s*(.*?)\s*$/);
    if (itemMatch) {
      current = defaultLightingPresetLight(parseYamlScalar(itemMatch[1]));
      lights.push(current);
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
      if (["direction", "position"].includes(key)) {
        section = key;
      }
      continue;
    }
    if (key === "color") {
      current.color = parseYamlScalar(rawValue);
    } else if (key === "intensity") {
      current.intensity = parseYamlScalar(rawValue);
    } else if (key === "hemisphere_strength" || key === "occlusion_strength" || key === "reflection_strength") {
      current[key] = parseYamlScalar(rawValue);
    } else if (key === "casts_shadows") {
      current.casts_shadows = parseYamlBoolean(rawValue);
    } else if (key === "angular_size_degrees") {
      current.angular_size_degrees = parseYamlScalar(rawValue);
    } else if (section && ["x", "y", "z", "dx", "dy", "dz"].includes(key)) {
      current[section][key] = parseYamlFormulaScalar(rawValue);
    }
  }
  return lights;
}

function normalizedLightingPresetDraft(draft) {
  const rig = draft.reflection_environment;
  return {
    reflection_environment: rig ? {
      mode: rig.mode,
      exposure_ev: Number(rig.exposure_ev ?? 0),
      rotation_degrees: Number(rig.rotation_degrees ?? 0),
      contrast: Number(rig.contrast ?? 1),
      strip_intensity: Number(rig.strip_intensity ?? 1),
      orientation: rig.orientation ?? "world",
    } : null,
    lights: normalizedLightingPresetLights(draft.lights || []),
  };
}

function normalizedLightingPresetLights(lights) {
  return (lights || []).map((light) => normalizeLightingPresetLight(light));
}

function normalizeLightingPresetLight(light) {
  const type = ["ambient", "directional", "point"].includes(light?.type)
    ? light.type
    : "ambient";
  const base = {
    type,
    color: normalizeRgbHexColor(light?.color) || "#FFFFFF",
    intensity: String(light?.intensity ?? "1"),
  };
  if (type === "directional") {
    return {
      ...base,
      casts_shadows: light.casts_shadows ?? true,
      angular_size_degrees: String(light.angular_size_degrees ?? 6),
      direction: normalizeFormulaVector(light.direction, {
        dx: "-1",
        dy: "-1",
        dz: "-1",
      }),
    };
  }
  if (type === "point") {
    return {
      ...base,
      casts_shadows: light.casts_shadows ?? true,
      position: normalizeFormulaPoint(light.position, {
        x: "30 mm",
        y: "-30 mm",
        z: "40 mm",
      }),
    };
  }
  return {
    ...base,
    hemisphere_strength: String(light?.hemisphere_strength ?? 0.65),
    occlusion_strength: String(light?.occlusion_strength ?? 0.85),
    reflection_strength: String(light?.reflection_strength ?? 0.65),
  };
}

function defaultLightingPresetLight(type, previous = {}) {
  return normalizeLightingPresetLight({
    type,
    color: normalizeRgbHexColor(previous.color) || "#FFFFFF",
    intensity: previous.intensity ?? "1",
    hemisphere_strength: previous.hemisphere_strength,
    occlusion_strength: previous.occlusion_strength,
    reflection_strength: previous.reflection_strength,
    casts_shadows: previous.casts_shadows,
    angular_size_degrees: previous.angular_size_degrees,
    direction: previous.direction,
    position: previous.position,
  });
}

function cloneLightingPresetLights(lights) {
  return normalizedLightingPresetLights(lights).map((light) =>
    JSON.parse(JSON.stringify(light)),
  );
}

function lightingPresetSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const rig = normalizedLightingPresetDraft(draft).reflection_environment;
  if (rig) {
    replaceOrInsertRootBlock(lines, "reflection_environment", [
      "reflection_environment:",
      ...Object.entries(rig).map(([key, value]) => `  ${key}: ${value}`),
    ], "id");
  } else {
    removeRootYamlNode(lines, "reflection_environment");
  }
  replaceOrInsertRootBlock(lines, "lights", serializeLightingPresetBlock(draft), "id");
  return `${lines.join("\n")}\n`;
}

function serializeLightingPresetBlock(draft) {
  const lights = normalizedLightingPresetLights(draft.lights || []);
  if (lights.length === 0) {
    return ["lights: []"];
  }
  const lines = ["lights:"];
  for (const light of lights) {
    lines.push(`  - type: ${formatYamlScalar(light.type)}`);
    lines.push(
      `    color: ${formatYamlQuotedScalar(normalizeRgbHexColor(light.color) || "#FFFFFF")}`,
    );
    lines.push(`    intensity: ${formatYamlNumberScalar(light.intensity)}`);
    if (light.type === "ambient") {
      lines.push(`    hemisphere_strength: ${formatYamlNumberScalar(light.hemisphere_strength)}`);
      lines.push(`    occlusion_strength: ${formatYamlNumberScalar(light.occlusion_strength)}`);
      lines.push(`    reflection_strength: ${formatYamlNumberScalar(light.reflection_strength)}`);
    } else if (light.type === "directional") {
      lines.push(`    casts_shadows: ${formatYamlBoolean(light.casts_shadows)}`);
      lines.push(`    angular_size_degrees: ${formatYamlNumberScalar(light.angular_size_degrees)}`);
      lines.push("    direction:");
      lines.push(`      dx: ${formatYamlFormulaScalar(light.direction.dx)}`);
      lines.push(`      dy: ${formatYamlFormulaScalar(light.direction.dy)}`);
      lines.push(`      dz: ${formatYamlFormulaScalar(light.direction.dz)}`);
    } else if (light.type === "point") {
      lines.push(`    casts_shadows: ${formatYamlBoolean(light.casts_shadows)}`);
      lines.push("    position:");
      lines.push(`      x: ${formatYamlFormulaScalar(light.position.x)}`);
      lines.push(`      y: ${formatYamlFormulaScalar(light.position.y)}`);
      lines.push(`      z: ${formatYamlFormulaScalar(light.position.z)}`);
    }
  }
  return lines;
}

function lightingPresetSourceObject(draft) {
  const rig = normalizedLightingPresetDraft(draft).reflection_environment;
  return {
    ...(rig ? { reflection_environment: rig } : {}),
    lights: normalizedLightingPresetLights(draft.lights || []).map(
      lightDefinitionDetailFromDraft,
    ),
  };
}

function lightingPresetDetailDataFromDraft(draft) {
  const lights = normalizedLightingPresetLights(draft.lights || []);
  return {
    reflection_environment: normalizedLightingPresetDraft(draft).reflection_environment,
    lights: lights.map((light, index) => ({
      index,
      type: light.type,
      light_type: light.type,
      definition: lightDefinitionDetailFromDraft(light),
    })),
  };
}

function lightDefinitionDetailFromDraft(light) {
  if (light.type === "directional") {
    return {
      type: "directional",
      color: light.color,
      intensity: Number(light.intensity),
      casts_shadows: light.casts_shadows,
      angular_size_degrees: Number(light.angular_size_degrees),
      direction: { ...light.direction },
    };
  }
  if (light.type === "point") {
    return {
      type: "point",
      color: light.color,
      intensity: Number(light.intensity),
      casts_shadows: light.casts_shadows,
      position: { ...light.position },
    };
  }
  return {
    type: "ambient",
    hemisphere_strength: Number(light.hemisphere_strength),
    occlusion_strength: Number(light.occlusion_strength),
    reflection_strength: Number(light.reflection_strength),
    color: light.color,
    intensity: Number(light.intensity),
  };
}

function parseScenePresetSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  return {
    cameraPresetId: rootYamlScalarValue(lines, "camera_preset_id"),
    lightingPresetId: rootYamlScalarValue(lines, "lighting_preset_id"),
    previewRendererPresetId: rootYamlScalarValue(lines, "preview_renderer_preset_id"),
    exportRendererPresetId: rootYamlScalarValue(lines, "export_renderer_preset_id"),
    environment: parseSceneEnvironmentBlock(lines),
    edgeStyle: parseSceneEdgeStyleBlock(lines),
  };
}

function parseSceneEnvironmentBlock(lines) {
  const block = rootYamlBlock(lines, "environment");
  if (!block) {
    return null;
  }
  const environment = {
    shadowsEnabled: null,
    floorEnabled: null,
    floorOffsetZ: null,
    floorPadding: null,
  };
  let section = null;
  for (const line of lines.slice(block.start + 1, block.end)) {
    const clean = stripYamlInlineComment(line);
    const sectionMatch = clean.match(/^\s{2}(shadows|floor):\s*$/);
    if (sectionMatch) {
      section = sectionMatch[1];
      continue;
    }
    const fieldMatch = clean.match(/^\s{4}([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$/);
    if (!fieldMatch) {
      continue;
    }
    const [, key, rawValue] = fieldMatch;
    if (section === "shadows" && key === "enabled") {
      environment.shadowsEnabled = parseYamlBoolean(rawValue);
    } else if (section === "floor" && key === "enabled") {
      environment.floorEnabled = parseYamlBoolean(rawValue);
    } else if (section === "floor" && key === "offset_z") {
      environment.floorOffsetZ = parseSceneDistance(rawValue, sceneDistance("0"));
    } else if (section === "floor" && key === "padding") {
      environment.floorPadding = parseSceneDistance(rawValue, sceneDistance("40"));
    }
  }
  return environment;
}

function parseSceneEdgeStyleBlock(lines) {
  const block = rootYamlBlock(lines, "edge_style");
  if (!block) {
    return null;
  }
  const edgeStyle = {
    shadingType: null,
    fixedColor: null,
    fixedOpacity: null,
    lightnessDelta: null,
    creaseAngleDegrees: null,
    includeBoundaryEdges: null,
    surfaceOffsetMm: null,
    widthMm: null,
  };
  let section = null;
  for (const line of lines.slice(block.start + 1, block.end)) {
    const clean = stripYamlInlineComment(line);
    const sectionMatch = clean.match(/^\s{2}(shading):\s*$/);
    if (sectionMatch) {
      section = sectionMatch[1];
      continue;
    }
    const shadingFieldMatch = clean.match(/^\s{4}([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$/);
    if (section === "shading" && shadingFieldMatch) {
      const [, key, rawValue] = shadingFieldMatch;
      if (key === "type") {
        edgeStyle.shadingType = normalizeSceneEdgeShadingType(parseYamlScalar(rawValue));
      } else if (key === "color") {
        const split = splitRgbaHexColor(parseYamlScalar(rawValue));
        edgeStyle.fixedColor = split.rgb;
        edgeStyle.fixedOpacity = split.opacity;
      } else if (key === "lightness_delta") {
        edgeStyle.lightnessDelta = parseYamlScalar(rawValue);
      }
      continue;
    }
    const fieldMatch = clean.match(/^\s{2}([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$/);
    if (!fieldMatch) {
      continue;
    }
    const [, key, rawValue] = fieldMatch;
    if (key === "crease_angle_degrees") {
      edgeStyle.creaseAngleDegrees = parseYamlScalar(rawValue);
    } else if (key === "include_boundary_edges") {
      edgeStyle.includeBoundaryEdges = parseYamlBoolean(rawValue);
    } else if (key === "surface_offset_mm") {
      edgeStyle.surfaceOffsetMm = parseYamlScalar(rawValue);
    } else if (key === "width_mm") {
      edgeStyle.widthMm = parseYamlNullableScalar(rawValue);
    }
  }
  return edgeStyle;
}

function mergeSceneEnvironmentDraft(parsed, fallback) {
  const normalizedFallback = normalizedSceneEnvironmentDraft(fallback);
  if (!parsed) {
    return normalizedFallback;
  }
  return normalizedSceneEnvironmentDraft({
    shadowsEnabled: parsed.shadowsEnabled ?? normalizedFallback.shadowsEnabled,
    floorEnabled: parsed.floorEnabled ?? normalizedFallback.floorEnabled,
    floorOffsetZ: parsed.floorOffsetZ ?? normalizedFallback.floorOffsetZ,
    floorPadding: parsed.floorPadding ?? normalizedFallback.floorPadding,
  });
}

function mergeSceneEdgeStyleDraft(parsed, fallback) {
  const normalizedFallback = normalizedSceneEdgeStyleDraft(fallback);
  if (!parsed) {
    return normalizedFallback;
  }
  return normalizedSceneEdgeStyleDraft({
    shadingType: parsed.shadingType ?? normalizedFallback.shadingType,
    fixedColor: parsed.fixedColor ?? normalizedFallback.fixedColor,
    fixedOpacity: parsed.fixedOpacity ?? normalizedFallback.fixedOpacity,
    lightnessDelta: parsed.lightnessDelta ?? normalizedFallback.lightnessDelta,
    creaseAngleDegrees:
      parsed.creaseAngleDegrees ?? normalizedFallback.creaseAngleDegrees,
    includeBoundaryEdges:
      parsed.includeBoundaryEdges ?? normalizedFallback.includeBoundaryEdges,
    surfaceOffsetMm: parsed.surfaceOffsetMm ?? normalizedFallback.surfaceOffsetMm,
    widthMm: parsed.widthMm ?? normalizedFallback.widthMm,
  });
}

function scenePresetSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const normalized = normalizedScenePresetDraft(draft);
  replaceOrInsertRootScalar(
    lines,
    "camera_preset_id",
    normalized.cameraPresetId,
    "id",
  );
  replaceOrInsertRootScalar(
    lines,
    "lighting_preset_id",
    normalized.lightingPresetId,
    "camera_preset_id",
  );
  replaceOrInsertRootBlock(
    lines,
    "environment",
    serializeSceneEnvironmentBlock(normalized.environment),
    "lighting_preset_id",
  );
  replaceOrInsertRootBlock(
    lines,
    "edge_style",
    serializeSceneEdgeStyleBlock(normalized.edgeStyle),
    "environment",
  );
  return `${lines.join("\n")}\n`;
}

function serializeSceneEnvironmentBlock(environment) {
  const normalized = normalizedSceneEnvironmentDraft(environment);
  return [
    "environment:",
    "  shadows:",
    `    enabled: ${formatYamlBoolean(normalized.shadowsEnabled)}`,
    "  floor:",
    `    enabled: ${formatYamlBoolean(normalized.floorEnabled)}`,
    `    offset_z: ${formatSceneDistance(normalized.floorOffsetZ)}`,
    `    padding: ${formatSceneDistance(normalized.floorPadding)}`,
  ];
}

function serializeSceneEdgeStyleBlock(edgeStyle) {
  const normalized = normalizedSceneEdgeStyleDraft(edgeStyle);
  const lines = ["edge_style:", "  shading:"];
  lines.push(`    type: ${formatYamlScalar(normalized.shadingType)}`);
  if (normalized.shadingType === "fixed") {
    lines.push(
      `    color: ${formatYamlQuotedScalar(
        rgbaHexFromRgbAndOpacity(normalized.fixedColor, normalized.fixedOpacity),
      )}`,
    );
  } else if (normalized.shadingType === "relative") {
    lines.push(`    lightness_delta: ${formatYamlNumberScalar(normalized.lightnessDelta)}`);
  }
  lines.push(
    `  crease_angle_degrees: ${formatYamlNumberScalar(
      normalized.creaseAngleDegrees,
    )}`,
  );
  lines.push(
    `  include_boundary_edges: ${formatYamlBoolean(
      normalized.includeBoundaryEdges,
    )}`,
  );
  lines.push(
    `  surface_offset_mm: ${formatYamlNumberScalar(normalized.surfaceOffsetMm)}`,
  );
  lines.push(
    `  width_mm: ${
      normalized.widthMm === null
        ? "null"
        : formatYamlNumberScalar(normalized.widthMm)
    }`,
  );
  return lines;
}

function scenePresetSourceObject(draft) {
  const normalized = normalizedScenePresetDraft(draft);
  return {
    camera_preset_id: normalized.cameraPresetId,
    lighting_preset_id: normalized.lightingPresetId,
    preview_renderer_preset_id: normalized.previewRendererPresetId || undefined,
    export_renderer_preset_id: normalized.exportRendererPresetId || undefined,
    environment: sceneEnvironmentSourceObject(normalized.environment),
    edge_style: sceneEdgeStyleSourceObject(normalized.edgeStyle),
  };
}

function sceneEnvironmentSourceObject(environment) {
  const normalized = normalizedSceneEnvironmentDraft(environment);
  return {
    shadows: { enabled: normalized.shadowsEnabled },
    floor: {
      enabled: normalized.floorEnabled,
      offset_z: normalized.floorOffsetZ,
      padding: normalized.floorPadding,
    },
  };
}

function sceneEdgeStyleSourceObject(edgeStyle) {
  const normalized = normalizedSceneEdgeStyleDraft(edgeStyle);
  const shading =
    normalized.shadingType === "fixed"
      ? {
          type: "fixed",
          color: rgbaHexFromRgbAndOpacity(
            normalized.fixedColor,
            normalized.fixedOpacity,
          ),
        }
      : normalized.shadingType === "relative"
        ? {
            type: "relative",
            lightness_delta: numberValue(normalized.lightnessDelta, -0.25),
          }
        : { type: normalized.shadingType };
  return {
    shading,
    crease_angle_degrees: numberValue(normalized.creaseAngleDegrees, 30),
    include_boundary_edges: normalized.includeBoundaryEdges,
    surface_offset_mm: numberValue(normalized.surfaceOffsetMm, 0.03),
    width_mm: normalized.widthMm === null ? null : numberValue(normalized.widthMm, 0),
  };
}

function scenePresetDetailDataFromDraft(tab, draft) {
  const normalized = normalizedScenePresetDraft(draft);
  return {
    preview_renderer_preset_id: normalized.previewRendererPresetId,
    export_renderer_preset_id: normalized.exportRendererPresetId,
    camera: assetReferenceDetail(tab, "camera-preset", normalized.cameraPresetId),
    lighting: assetReferenceDetail(
      tab,
      "lighting-preset",
      normalized.lightingPresetId,
    ),
    environment: sceneEnvironmentDetailFromDraft(normalized.environment),
    edge_style: sceneEdgeStyleDetailFromDraft(normalized.edgeStyle),
  };
}

function sceneEnvironmentDetailFromDraft(environment) {
  const normalized = normalizedSceneEnvironmentDraft(environment);
  return {
    type: "scene-environment",
    shadows: {
      type: "scene-shadow",
      enabled: normalized.shadowsEnabled,
    },
    floor: {
      type: "scene-floor",
      enabled: normalized.floorEnabled,
      offset_z: sceneDistanceDetail(normalized.floorOffsetZ),
      padding: sceneDistanceDetail(normalized.floorPadding),
    },
  };
}

function sceneEdgeStyleDetailFromDraft(edgeStyle) {
  const normalized = normalizedSceneEdgeStyleDraft(edgeStyle);
  return {
    type: "edge-style",
    shading: sceneEdgeShadingDetailFromDraft(normalized),
    crease_angle_degrees: Number(formatYamlNumberScalar(normalized.creaseAngleDegrees)),
    include_boundary_edges: normalized.includeBoundaryEdges,
    surface_offset_mm: Number(formatYamlNumberScalar(normalized.surfaceOffsetMm)),
    width_mm:
      normalized.widthMm === null
        ? null
        : Number(formatYamlNumberScalar(normalized.widthMm)),
  };
}

function sceneEdgeShadingDetailFromDraft(edgeStyle) {
  if (edgeStyle.shadingType === "fixed") {
    return {
      type: "fixed",
      color: rgbaHexFromRgbAndOpacity(edgeStyle.fixedColor, edgeStyle.fixedOpacity),
    };
  }
  if (edgeStyle.shadingType === "relative") {
    return {
      type: "relative",
      lightness_delta: Number(formatYamlNumberScalar(edgeStyle.lightnessDelta)),
    };
  }
  return { type: edgeStyle.shadingType };
}

export { cameraPresetDetailDataFromDraft, cameraPresetDraft, cameraPresetSourceObject, cloneCameraPresetDraft, cloneLightingPresetLights, defaultCameraPresetDraft, defaultLightingPresetLight, getNestedValue, lightingPresetDetailDataFromDraft, lightingPresetDraft, lightingPresetSourceObject, materializedBrickSourceObject, normalizedCameraPresetDraft, normalizedLightingPresetDraft, normalizedLightingPresetLights, orderedMaterializedBrickAssignments, sceneEdgeStyleSourceObject, scenePresetDetailDataFromDraft, scenePresetSourceObject, setNestedValue };
