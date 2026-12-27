import { uniqueCopiedName } from "./assets.js";
import { assetDetailData, cloneTransformationSteps, defaultTransformationStep, formatYamlScalar, nextBrickGeometryConnectionKey, normalizeTransformationStep, normalizedTransformationSteps, parseYamlScalar, pendingStructuredDraft, replaceOrInsertRootBlock, rootYamlBlock, stripYamlInlineComment } from "./foundation.js";
import { brickGeometryConnectionDragMimeType, state } from "./state.js";
import { assetDropAccepted, eventHasAssetDrag } from "./structure.js";
import { assetReferenceDetail, defaultBrickGeometryConnection, normalizedBrickGeometryDraft, serializeTransformationBlock } from "./values.js";

function normalizedTransformTemplateDraft(draft) {
  return {
    steps: normalizedTransformationSteps(draft.steps || []),
  };
}

function setTransformationStepFormula(step, path, value) {
  let target = step;
  for (const segment of path.slice(0, -1)) {
    target = target?.[segment];
  }
  if (target) {
    target[path.at(-1)] = value;
  }
}

function transformTemplateSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const transformation = serializeTransformationBlock(draft);
  const existing = rootYamlBlock(lines, "transformation");
  if (existing) {
    lines.splice(existing.start, existing.end - existing.start, ...transformation);
  } else {
    const idIndex = lines.findIndex((line) => line.startsWith("id:"));
    lines.splice(idIndex >= 0 ? idIndex + 1 : 0, 0, ...transformation);
  }
  return `${lines.join("\n")}\n`;
}

function transformTemplateSourceObject(draft) {
  return {
    transformation: transformationSourceObject(draft),
  };
}

function transformationSourceObject(draft) {
  return {
    steps: normalizedTransformationSteps(draft.steps || []).map(
      transformationStepSourceObject,
    ),
  };
}

function transformationStepSourceObject(step) {
  const normalized = normalizeTransformationStep(step);
  if (normalized.type === "translation") {
    return {
      type: "translation",
      vector: { ...normalized.vector },
    };
  }
  if (normalized.type === "rotation") {
    return {
      type: "rotation",
      axis: {
        origin: { ...normalized.axis.origin },
        vector: { ...normalized.axis.direction },
      },
      angle: normalized.angle,
    };
  }
  return { type: "identity" };
}

function transformTemplateDetailDataFromDraft(draft) {
  const steps = normalizedTransformationSteps(draft.steps || []);
  return {
    transformation_steps: cloneTransformationSteps(steps),
    preview: {
      type: "transformation",
      steps: steps.map(transformTemplatePreviewStepFromDraft),
    },
  };
}

function transformTemplatePreviewStepFromDraft(step) {
  if (step.type === "translation") {
    return {
      type: "translation",
      label: "Translation",
      parameters: [
        `dx: ${step.vector.dx}`,
        `dy: ${step.vector.dy}`,
        `dz: ${step.vector.dz}`,
      ],
    };
  }
  if (step.type === "rotation") {
    return {
      type: "rotation",
      label: "Rotation",
      parameters: [
        `origin: (${step.axis.origin.x}, ${step.axis.origin.y}, ${step.axis.origin.z})`,
        `axis: (${step.axis.direction.dx}, ${step.axis.direction.dy}, ${step.axis.direction.dz})`,
        `angle: ${step.angle}`,
      ],
    };
  }
  return {
    type: "identity",
    label: "Identity",
    parameters: [],
  };
}

function brickGeometryDraft(tab) {
  const pending = pendingStructuredDraft(tab, "brick-geometry");
  if (pending) {
    return cloneBrickGeometryDraft(pending);
  }
  const cached = tab.companionState?.brickGeometryDraft;
  if (cached?.content === tab.content) {
    return cloneBrickGeometryDraft(cached.draft);
  }
  const draft = brickGeometryFallbackDraft(tab);
  cacheBrickGeometryDraft(tab, draft);
  return cloneBrickGeometryDraft(draft);
}

function brickGeometryFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return normalizedBrickGeometryDraft({
    bevel_radius_mm: data.bevel_radius_mm,
    print_direction: data.print_direction,
    filename: data.authored_filename || data.filename || data.model_file || "",
    offsetSteps: data.offset_steps || [],
    connections: (data.connections || []).map((connection) => ({
      name: connection.name || "",
      connectionPortId:
        connection.connection_port_id || connection.port?.asset_id || "",
      offsetSteps: connection.offset_steps || [],
    })),
  });
}

function cacheBrickGeometryDraft(tab, draft) {
  tab.companionState ||= {};
  tab.companionState.brickGeometryDraft = {
    content: tab.content,
    draft: cloneBrickGeometryDraft(draft),
  };
}

function cloneBrickGeometryDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedBrickGeometryDraft(draft)));
}

function brickGeometrySourceObject(draft) {
  const normalized = normalizedBrickGeometryDraft(draft);
  return {
    filename: normalized.filename,
    ...(normalized.bevel_radius_mm != null ? {bevel_radius_mm: normalized.bevel_radius_mm} : {}),
    ...(normalized.print_direction ? { print_direction: normalized.print_direction } : {}),
    offset: transformationSourceObject({ steps: normalized.offsetSteps }),
    connections: normalized.connections.map((connection) => ({
      name: connection.name,
      offset: transformationSourceObject({ steps: connection.offsetSteps }),
      connection_port_id: connection.connectionPortId,
    })),
  };
}

function setupBrickGeometryConnectionDragSource(element, tab, index) {
  element.draggable = true;
  element.addEventListener("dragstart", (event) => {
    const row = element.closest(".brick-geometry-connection-editor");
    if (row) {
      const rect = row.getBoundingClientRect();
      event.dataTransfer.setDragImage(
        row,
        event.clientX - rect.left,
        event.clientY - rect.top,
      );
    }
    const payload = { tabId: tab.tabId, index };
    state.activeBrickGeometryConnectionDrag = payload;
    event.dataTransfer.effectAllowed = "copyMove";
    event.dataTransfer.setData(
      brickGeometryConnectionDragMimeType,
      JSON.stringify(payload),
    );
    row?.classList.add("dragging");
  });
  element.addEventListener("dragend", () => {
    element.closest(".brick-geometry-connection-editor")?.classList.remove("dragging");
    state.activeBrickGeometryConnectionDrag = null;
  });
}

function brickGeometryConnectionDropMode(event, tab) {
  if (eventHasBrickGeometryConnectionDrag(event)) {
    const payload = brickGeometryConnectionDropPayload(event);
    return payload?.tabId === tab.tabId ? "move" : "rejected";
  }
  if (eventHasAssetDrag(event)) {
    return assetDropAccepted(event, ["connection-port"]) ? "copy" : "rejected";
  }
  return null;
}

function brickGeometryConnectionRowDropMode(event, tab) {
  if (eventHasBrickGeometryConnectionDrag(event)) {
    const payload = brickGeometryConnectionDropPayload(event);
    return payload?.tabId === tab.tabId ? "move" : "rejected";
  }
  if (eventHasAssetDrag(event) && assetDropAccepted(event, ["connection-port"])) {
    return "copy";
  }
  return null;
}

function brickGeometryConnectionRowDropIndex(row, event, index) {
  const rect = row.getBoundingClientRect();
  return event.clientY < rect.top + rect.height / 2 ? index : index + 1;
}

function eventHasBrickGeometryConnectionDrag(event) {
  return (
    Boolean(state.activeBrickGeometryConnectionDrag) ||
    Array.from(event.dataTransfer?.types || []).includes(
      brickGeometryConnectionDragMimeType,
    )
  );
}

function brickGeometryConnectionDropPayload(event) {
  const raw = event.dataTransfer?.getData(brickGeometryConnectionDragMimeType);
  if (!raw) {
    return state.activeBrickGeometryConnectionDrag;
  }
  try {
    const payload = JSON.parse(raw);
    return payload.tabId && Number.isInteger(payload.index)
      ? payload
      : state.activeBrickGeometryConnectionDrag;
  } catch (_error) {
    return state.activeBrickGeometryConnectionDrag;
  }
}

function moveBrickGeometryConnection(draft, fromIndex, targetIndex) {
  const next = cloneBrickGeometryDraft(draft);
  if (fromIndex < 0 || fromIndex >= next.connections.length) {
    return next;
  }
  const [connection] = next.connections.splice(fromIndex, 1);
  const adjustedIndex = fromIndex < targetIndex ? targetIndex - 1 : targetIndex;
  next.connections.splice(
    Math.max(0, Math.min(adjustedIndex, next.connections.length)),
    0,
    connection,
  );
  return next;
}

function copyBrickGeometryConnection(draft, fromIndex, targetIndex) {
  const next = cloneBrickGeometryDraft(draft);
  if (fromIndex < 0 || fromIndex >= next.connections.length) {
    return next;
  }
  const connection = JSON.parse(JSON.stringify(next.connections[fromIndex]));
  connection.uiKey = nextBrickGeometryConnectionKey();
  connection.name = uniqueBrickGeometryConnectionCopyName(
    connection.name || connection.connectionPortId,
    next.connections,
  );
  next.connections.splice(
    Math.max(0, Math.min(targetIndex, next.connections.length)),
    0,
    connection,
  );
  return next;
}

function insertBrickGeometryConnection(draft, index, connectionPortId) {
  const next = cloneBrickGeometryDraft(draft);
  const name = uniqueBrickGeometryConnectionName(connectionPortId, next.connections);
  next.connections.splice(
    Math.max(0, Math.min(index, next.connections.length)),
    0,
    defaultBrickGeometryConnection(connectionPortId, name),
  );
  return next;
}

function uniqueBrickGeometryConnectionName(baseName, connections) {
  const base = baseName || "connection";
  const existing = new Set((connections || []).map((connection) => connection.name));
  if (!existing.has(base)) {
    return base;
  }
  let suffix = 2;
  while (existing.has(`${base}-${suffix}`)) {
    suffix += 1;
  }
  return `${base}-${suffix}`;
}

function uniqueBrickGeometryConnectionCopyName(baseName, connections) {
  return uniqueCopiedName(
    String(baseName || "connection").trim() || "connection",
    (connections || []).map((connection) => connection.name),
    "connection",
  );
}

function connectionPrimitiveDraft(tab) {
  const pending = pendingStructuredDraft(tab, "connection-primitive");
  if (pending) {
    return normalizedConnectionPrimitiveDraft(pending);
  }
  return connectionPrimitiveFallbackDraft(tab);
}

function connectionPrimitiveFallbackDraft(tab) {
  const symmetry = assetDetailData(tab)?.rotation_symmetry || {};
  return normalizedConnectionPrimitiveDraft({
    rotationSymmetryType: symmetry.type || "continuous",
    rotationCount: symmetry.rotation_count,
  });
}

function parseConnectionPrimitiveSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  const result = {
    rotationSymmetryType: null,
    rotationCount: null,
  };
  const block = rootYamlBlock(lines, "rotation_symmetry");
  if (!block) {
    return result;
  }
  const blockLines = lines.slice(block.start + 1, block.end);
  for (const line of blockLines) {
    const typeMatch = line.match(/^\s{2}type:\s*(.*?)\s*$/);
    if (typeMatch) {
      result.rotationSymmetryType = parseYamlScalar(typeMatch[1]);
      continue;
    }
    const countMatch = line.match(/^\s{2}rotation_count:\s*(.*?)\s*$/);
    if (countMatch) {
      result.rotationCount = parseYamlScalar(countMatch[1]);
    }
  }
  return result;
}

function normalizedConnectionPrimitiveDraft(draft) {
  const rotationSymmetryType =
    draft.rotationSymmetryType === "discrete" ? "discrete" : "continuous";
  return {
    rotationSymmetryType,
    rotationCount: normalizedPositiveInteger(
      draft.rotationCount,
      defaultConnectionPrimitiveRotationCount(),
    ),
  };
}

function defaultConnectionPrimitiveRotationCount() {
  return 2;
}

function normalizedPositiveInteger(value, fallback) {
  const parsed = Number.parseInt(String(value ?? ""), 10);
  return Number.isFinite(parsed) && parsed >= 1 ? parsed : fallback;
}

function connectionPrimitiveSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const symmetry = serializeRotationSymmetryBlock(draft);
  const existing = rootYamlBlock(lines, "rotation_symmetry");
  if (existing) {
    lines.splice(existing.start, existing.end - existing.start, ...symmetry);
  } else {
    const idIndex = lines.findIndex((line) => line.startsWith("id:"));
    lines.splice(idIndex >= 0 ? idIndex + 1 : 0, 0, ...symmetry);
  }
  return `${lines.join("\n")}\n`;
}

function serializeRotationSymmetryBlock(draft) {
  const lines = ["rotation_symmetry:", `  type: ${draft.rotationSymmetryType}`];
  if (draft.rotationSymmetryType === "discrete") {
    lines.push(`  rotation_count: ${draft.rotationCount}`);
  }
  return lines;
}

function connectionPrimitiveSourceObject(draft) {
  return {
    rotation_symmetry: connectionPrimitiveDetailDataFromDraft(
      normalizedConnectionPrimitiveDraft(draft),
    ),
  };
}

function connectionPrimitiveDetailDataFromDraft(draft) {
  if (draft.rotationSymmetryType === "discrete") {
    return {
      type: "discrete",
      rotation_count: draft.rotationCount,
    };
  }
  return { type: "continuous" };
}

function connectionPortDraft(tab) {
  const pending = pendingStructuredDraft(tab, "connection-port");
  if (pending) {
    return cloneConnectionPortDraft(pending);
  }
  return connectionPortFallbackDraft(tab);
}

function connectionPortFallbackDraft(tab) {
  const data = assetDetailData(tab) || {};
  return normalizedConnectionPortDraft({
    providedPrimitives: data.provided_primitives || [],
    acceptedPrimitives: data.accepted_primitives || [],
    enactments: data.enactments || [],
  });
}

function parseConnectionPortSource(content) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  return {
    providedPrimitives: parseConnectionPortPlacementList(
      lines,
      "provided_primitives",
    ),
    acceptedPrimitives: parseConnectionPortPlacementList(
      lines,
      "accepted_primitives",
    ),
  };
}

function parseConnectionPortPlacementList(lines, key) {
  const block = rootYamlBlock(lines, key);
  if (!block) {
    return null;
  }
  if (/\[\]\s*(?:#.*)?$/.test(stripYamlInlineComment(lines[block.start]))) {
    return [];
  }
  const placements = [];
  let current = null;
  let frameSection = null;
  for (const line of lines.slice(block.start + 1, block.end)) {
    const trimmed = stripYamlInlineComment(line).trim();
    if (!trimmed) {
      continue;
    }
    const primitiveMatch = trimmed.match(/^-\s+primitive_id:\s*(.*?)\s*$/);
    if (primitiveMatch) {
      current = defaultConnectionPortPlacement(parseYamlScalar(primitiveMatch[1]));
      placements.push(current);
      frameSection = null;
      continue;
    }
    if (!current) {
      continue;
    }
    const fieldMatch = trimmed.match(/^([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$/);
    if (!fieldMatch) {
      continue;
    }
    const [, field, rawValue] = fieldMatch;
    if (!rawValue) {
      if (field === "frame") {
        frameSection = "frame";
      } else if (field === "origin") {
        frameSection = "origin";
      } else if (field === "direction") {
        frameSection = "direction";
      } else if (field === "reference_direction") {
        frameSection = "referenceDirection";
      }
      continue;
    }
    const value = parseYamlScalar(rawValue);
    if (field === "rotation_offset") {
      current.rotationOffset = value;
    } else if (frameSection === "origin" && ["x", "y", "z"].includes(field)) {
      current.frame.origin[field] = value;
    } else if (
      frameSection === "direction" &&
      ["dx", "dy", "dz"].includes(field)
    ) {
      current.frame.direction[field] = value;
    } else if (
      frameSection === "referenceDirection" &&
      ["dx", "dy", "dz"].includes(field)
    ) {
      current.frame.referenceDirection[field] = value;
    }
  }
  return placements;
}

function normalizedConnectionPortDraft(draft) {
  return {
    providedPrimitives: normalizedConnectionPortPlacements(
      draft.providedPrimitives || [],
    ),
    acceptedPrimitives: normalizedConnectionPortPlacements(
      draft.acceptedPrimitives || [],
    ),
    enactments: normalizedConnectionPortEnactments(draft.enactments || []),
  };
}

function normalizedConnectionPortPlacements(placements) {
  return (placements || []).map((placement) =>
    normalizeConnectionPortPlacement(placement),
  );
}

function normalizeConnectionPortPlacement(placement) {
  return {
    primitiveId:
      placement.primitiveId ||
      placement.primitive_id ||
      placement.primitive?.asset_id ||
      "",
    frame: {
      origin: {
        x: placement.frame?.origin?.x || "0",
        y: placement.frame?.origin?.y || "0",
        z: placement.frame?.origin?.z || "0",
      },
      direction: {
        dx: placement.frame?.direction?.dx || "0",
        dy: placement.frame?.direction?.dy || "0",
        dz: placement.frame?.direction?.dz || "1",
      },
      referenceDirection: {
        dx:
          placement.frame?.referenceDirection?.dx ||
          placement.frame?.reference_direction?.dx ||
          "1",
        dy:
          placement.frame?.referenceDirection?.dy ||
          placement.frame?.reference_direction?.dy ||
          "0",
        dz:
          placement.frame?.referenceDirection?.dz ||
          placement.frame?.reference_direction?.dz ||
          "0",
      },
    },
    rotationOffset:
      placement.rotationOffset || placement.rotation_offset || "0 deg",
  };
}

function defaultConnectionPortPlacement(primitiveId = "") {
  return normalizeConnectionPortPlacement({ primitiveId });
}

function normalizedConnectionPortEnactments(enactments) {
  return (enactments || []).map((enactment) =>
    normalizeConnectionPortEnactment(enactment),
  );
}

function normalizeConnectionPortEnactment(enactment = {}) {
  return {
    name: enactment.name || "",
    subjectRole:
      enactment.subjectRole === "acceptor" ||
      enactment.subject_role === "acceptor"
        ? "acceptor"
        : "provider",
    steps: normalizedTransformationSteps(enactment.steps || []),
  };
}

function defaultConnectionPortEnactment() {
  return normalizeConnectionPortEnactment({
    subjectRole: "provider",
    steps: [defaultTransformationStep("translation")],
  });
}

function cloneConnectionPortDraft(draft) {
  return JSON.parse(JSON.stringify(normalizedConnectionPortDraft(draft)));
}

function connectionPortListProperty(listKey) {
  return listKey === "accepted" ? "acceptedPrimitives" : "providedPrimitives";
}

function connectionPortSourceWithDraft(content, draft) {
  const lines = content.replaceAll("\r\n", "\n").split("\n");
  if (lines.at(-1) === "") {
    lines.pop();
  }
  const normalized = normalizedConnectionPortDraft(draft);
  replaceOrInsertRootBlock(
    lines,
    "provided_primitives",
    serializeConnectionPortPlacementList(
      "provided_primitives",
      normalized.providedPrimitives,
    ),
    "id",
  );
  replaceOrInsertRootBlock(
    lines,
    "accepted_primitives",
    serializeConnectionPortPlacementList(
      "accepted_primitives",
      normalized.acceptedPrimitives,
    ),
    "provided_primitives",
  );
  return `${lines.join("\n")}\n`;
}

function connectionPortSourceObject(draft) {
  const normalized = normalizedConnectionPortDraft(draft);
  return {
    provided_primitives: normalized.providedPrimitives.map(
      connectionPortPlacementSourceObject,
    ),
    accepted_primitives: normalized.acceptedPrimitives.map(
      connectionPortPlacementSourceObject,
    ),
    enactments: normalized.enactments.map(connectionPortEnactmentSourceObject),
  };
}

function connectionPortPlacementSourceObject(placement) {
  return {
    primitive_id: placement.primitiveId,
    frame: {
      origin: { ...placement.frame.origin },
      direction: { ...placement.frame.direction },
      reference_direction: { ...placement.frame.referenceDirection },
    },
    rotation_offset: placement.rotationOffset,
  };
}

function connectionPortEnactmentSourceObject(enactment) {
  const result = {
    subject_role: enactment.subjectRole,
    steps: normalizedTransformationSteps(enactment.steps || []).map(
      transformationStepSourceObject,
    ),
  };
  if (enactment.name) {
    result.name = enactment.name;
  }
  return result;
}

function serializeConnectionPortPlacementList(key, placements) {
  const normalized = normalizedConnectionPortPlacements(placements || []);
  if (normalized.length === 0) {
    return [`${key}: []`];
  }
  const lines = [`${key}:`];
  for (const placement of normalized) {
    lines.push(`  - primitive_id: ${formatYamlScalar(placement.primitiveId)}`);
    lines.push("    frame:");
    lines.push("      origin:");
    lines.push(`        x: ${formatYamlScalar(placement.frame.origin.x)}`);
    lines.push(`        y: ${formatYamlScalar(placement.frame.origin.y)}`);
    lines.push(`        z: ${formatYamlScalar(placement.frame.origin.z)}`);
    lines.push("      direction:");
    lines.push(`        dx: ${formatYamlScalar(placement.frame.direction.dx)}`);
    lines.push(`        dy: ${formatYamlScalar(placement.frame.direction.dy)}`);
    lines.push(`        dz: ${formatYamlScalar(placement.frame.direction.dz)}`);
    lines.push("      reference_direction:");
    lines.push(`        dx: ${formatYamlScalar(placement.frame.referenceDirection.dx)}`);
    lines.push(`        dy: ${formatYamlScalar(placement.frame.referenceDirection.dy)}`);
    lines.push(`        dz: ${formatYamlScalar(placement.frame.referenceDirection.dz)}`);
    lines.push(`    rotation_offset: ${formatYamlScalar(placement.rotationOffset)}`);
  }
  return lines;
}

function connectionPortDetailDataFromDraft(tab, draft) {
  const normalized = normalizedConnectionPortDraft(draft);
  return {
    provided_primitives: normalized.providedPrimitives.map((placement) =>
      connectionPortPlacementDetailFromDraft(tab, placement),
    ),
    accepted_primitives: normalized.acceptedPrimitives.map((placement) =>
      connectionPortPlacementDetailFromDraft(tab, placement),
    ),
    enactments: normalized.enactments.map((enactment) =>
      connectionPortEnactmentDetailFromDraft(tab, enactment),
    ),
  };
}

function connectionPortPlacementDetailFromDraft(tab, placement) {
  return {
    primitive_id: placement.primitiveId,
    primitive: assetReferenceDetail(
      tab,
      "connection-primitive",
      placement.primitiveId,
    ),
    frame: {
      origin: { ...placement.frame.origin },
      direction: { ...placement.frame.direction },
      reference_direction: { ...placement.frame.referenceDirection },
    },
    rotation_offset: placement.rotationOffset,
  };
}

function connectionPortEnactmentDetailFromDraft(tab, enactment) {
  return {
    name: enactment.name || "",
    subject_role: enactment.subjectRole,
    steps: normalizedTransformationSteps(enactment.steps || []).map(
      transformationStepSourceObject,
    ),
  };
}

export { brickGeometryConnectionDropMode, brickGeometryConnectionDropPayload, brickGeometryConnectionRowDropIndex, brickGeometryConnectionRowDropMode, brickGeometryDraft, brickGeometrySourceObject, cacheBrickGeometryDraft, cloneBrickGeometryDraft, cloneConnectionPortDraft, connectionPortDetailDataFromDraft, connectionPortDraft, connectionPortListProperty, connectionPortSourceObject, connectionPrimitiveDetailDataFromDraft, connectionPrimitiveDraft, connectionPrimitiveSourceObject, copyBrickGeometryConnection, defaultConnectionPortEnactment, defaultConnectionPortPlacement, insertBrickGeometryConnection, moveBrickGeometryConnection, normalizeConnectionPortPlacement, normalizedConnectionPortDraft, normalizedConnectionPrimitiveDraft, normalizedTransformTemplateDraft, setTransformationStepFormula, setupBrickGeometryConnectionDragSource, transformTemplateDetailDataFromDraft, transformTemplateSourceObject };
