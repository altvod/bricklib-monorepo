import { assetDetailData, defaultManualComplexFrame, makeElement, manualRenderOutputLengthUnit, normalizeManualComplexFrame, normalizeManualComplexOverlay, normalizeManualPhysicalPadding, normalizeManualPixelPadding, nullableTextValue, pendingStructuredDraft, renderManualEnumSelect, renderManualOutputNumberControl, renderManualOutputSubBox, renderStructuredCheckbox, renderStructuredNumberInput, sceneDistance } from "./foundation.js";
import { collapsibleCompanionSectionExpanded, setCollapsibleCompanionSectionExpanded } from "./preview-controls.js";
import { documentLayerDragMimeType, state } from "./state.js";
import { manualRenderOutputWithLengthUnit, rememberManualRenderOutputDraft, rememberedManualRenderOutputDraft } from "./style-editor.js";
import { defaultManualRenderOutput, normalizeManualRenderOutput, renderManualOutputBoxBox, renderManualRgbaColorEditor, serializeSimpleYamlDocument } from "./values.js";

function documentLayerSummary(layer) {
  if ((layer.type || "text") === "image") {
    return layer.path || "No image path";
  }
  const textValue = String(layer.text || "").replace(/\s+/g, " ").trim();
  if (!textValue) {
    return "No text";
  }
  return textValue.length > 72 ? `${textValue.slice(0, 69)}...` : textValue;
}

function documentLayerExpanded(tab, sectionIndex, layerIndex) {
  return collapsibleCompanionSectionExpanded(
    tab,
    documentLayerCollapseKey(sectionIndex, layerIndex),
    false,
  );
}

function setDocumentLayerExpanded(tab, sectionIndex, layerIndex, expanded) {
  setCollapsibleCompanionSectionExpanded(
    tab,
    documentLayerCollapseKey(sectionIndex, layerIndex),
    expanded,
  );
}

function documentLayerCollapseKey(sectionIndex, layerIndex) {
  return `document:section:${sectionIndex}:layer:${layerIndex}`;
}

function setupDocumentLayerDragSource(handle, tab, sectionIndex, layerIndex) {
  handle.draggable = true;
  handle.addEventListener("dragstart", (event) => {
    const row = handle.closest(".document-layer-item");
    if (row) {
      const rect = row.getBoundingClientRect();
      event.dataTransfer.setDragImage(
        row,
        event.clientX - rect.left,
        event.clientY - rect.top,
      );
    }
    const payload = { tabId: tab.tabId, sectionIndex, layerIndex };
    state.activeDocumentLayerDrag = payload;
    event.dataTransfer.effectAllowed = "copyMove";
    event.dataTransfer.setData(documentLayerDragMimeType, JSON.stringify(payload));
    row?.classList.add("dragging");
  });
  handle.addEventListener("dragend", () => {
    handle.closest(".document-layer-item")?.classList.remove("dragging");
    state.activeDocumentLayerDrag = null;
    document.querySelectorAll(".document-layer-drag-over").forEach((element) => {
      element.classList.remove("document-layer-drag-over");
    });
  });
}

function documentLayerDropAccepted(event, tab, sectionIndex) {
  if (!eventHasDocumentLayerDrag(event)) {
    return false;
  }
  const payload = documentLayerDropPayload(event);
  return payload?.tabId === tab.tabId && payload.sectionIndex === sectionIndex;
}

function eventHasDocumentLayerDrag(event) {
  return (
    Boolean(state.activeDocumentLayerDrag) ||
    Array.from(event.dataTransfer?.types || []).includes(documentLayerDragMimeType)
  );
}

function documentLayerDropPayload(event) {
  const raw = event.dataTransfer?.getData(documentLayerDragMimeType);
  if (!raw) {
    return state.activeDocumentLayerDrag;
  }
  try {
    return JSON.parse(raw);
  } catch (_error) {
    return null;
  }
}

function copyDocumentLayer(draft, sectionIndex, fromIndex, targetIndex) {
  const next = cloneDocumentDraft(draft);
  const sections = documentSections(next);
  next.spec.sections = sections;
  const section = sections[sectionIndex];
  if (!section) {
    return next;
  }
  section.layers = documentLayers(section.layers || []);
  if (fromIndex < 0 || fromIndex >= section.layers.length) {
    return next;
  }
  const layer = JSON.parse(JSON.stringify(section.layers[fromIndex]));
  section.layers.splice(
    Math.max(0, Math.min(targetIndex, section.layers.length)),
    0,
    layer,
  );
  return next;
}

function documentSectionExpanded(tab, sectionIndex) {
  return collapsibleCompanionSectionExpanded(
    tab,
    `document:section:${sectionIndex}`,
    true,
  );
}

function setDocumentSectionExpanded(tab, sectionIndex, expanded) {
  setCollapsibleCompanionSectionExpanded(
    tab,
    `document:section:${sectionIndex}`,
    expanded,
  );
}

function setupDocumentSectionDragSource(handle, tab, index) {
  handle.draggable = true;
  handle.addEventListener("dragstart", (event) => {
    state.activeDocumentSectionDrag = { tabId: tab.tabId, index };
    event.dataTransfer.effectAllowed = "copyMove";
    event.dataTransfer.setData("text/plain", `document-section:${index}`);
    handle.closest(".document-section-editor")?.classList.add("dragging");
  });
  handle.addEventListener("dragend", () => {
    handle.closest(".document-section-editor")?.classList.remove("dragging");
    state.activeDocumentSectionDrag = null;
    document.querySelectorAll(".document-section-drag-over").forEach((element) => {
      element.classList.remove("document-section-drag-over");
    });
  });
}

function copyDocumentSection(draft, fromIndex, targetIndex) {
  const next = cloneDocumentDraft(draft);
  const sections = documentSections(next);
  if (fromIndex < 0 || fromIndex >= sections.length) {
    next.spec.sections = sections;
    return next;
  }
  const section = JSON.parse(JSON.stringify(sections[fromIndex]));
  sections.splice(Math.max(0, Math.min(targetIndex, sections.length)), 0, section);
  next.spec.sections = sections;
  return next;
}

function documentDraft(tab) {
  const pending = pendingStructuredDraft(tab, "document");
  if (pending) {
    return cloneDocumentDraft(pending);
  }
  const cached = tab.companionState?.documentDraft;
  if (cached?.content === tab.content) {
    return cloneDocumentDraft(cached.draft);
  }
  const data = assetDetailData(tab) || {};
  const draft = normalizeDocumentDraft({
    id: data.id || tab.asset?.asset_id || "document",
    description: data.description || "",
    tags: Array.isArray(data.tags) ? data.tags : tab.asset?.tags || [],
    spec: data.spec || {
      page_format: data.page_format?.asset_id || data.page_format || "",
      sections: data.sections || [],
    },
  });
  tab.companionState ||= {};
  tab.companionState.documentDraft = {
    content: tab.content,
    draft: cloneDocumentDraft(draft),
  };
  return draft;
}

function normalizeDocumentDraft(draft = {}) {
  const spec = draft.spec || {};
  return {
    id: draft.id || "",
    description: draft.description || null,
    tags: Array.isArray(draft.tags) ? draft.tags : [],
    spec: {
      page_format: spec.page_format || null,
      page_setup: spec.page_setup || null,
      page_count_policy: spec.page_count_policy || {},
      raster_image_policy: spec.raster_image_policy || {},
      background: spec.background || null,
      sections: documentSections({ spec }),
    },
  };
}

function documentSections(draft) {
  const sections = draft?.spec?.sections;
  if (!Array.isArray(sections) || sections.length === 0) {
    return [defaultDocumentSection("gallery")];
  }
  return sections.map((section) => normalizeDocumentSection(section));
}

function normalizeDocumentSection(section = {}) {
  const common = {
    name: section.name || null,
    background: section.background || null,
    page_numbering: section.page_numbering || {},
    pagination: section.pagination || {},
  };
  if (section.type === "layered-page") {
    return {
      type: "layered-page",
      ...common,
      layers: documentLayers(section.layers || []),
    };
  }
  if (section.type === "manual") {
    return {
      type: "manual",
      ...common,
      manual: section.manual || { id: "" },
      manual_style: section.manual_style || null,
      layout: defaultDocumentSectionLayout(section.layout || {}),
    };
  }
  if (section.type === "set-inventory") {
    return {
      type: "set-inventory",
      ...common,
      set_id: section.set_id || null,
      include_extras: section.include_extras ?? false,
      layout: defaultDocumentInventoryLayout(section.layout || {}),
      rendering: defaultDocumentInventoryRendering(section.rendering || {}),
      tile_style: defaultDocumentInventoryTileStyle(section.tile_style || {}),
      count_label: defaultDocumentInventoryCountLabel(section.count_label || {}),
    };
  }
  return {
    type: "gallery",
    ...common,
    source: defaultDocumentSectionSource(
      section.source?.type || "image-directory",
      section.source,
    ),
    layout: defaultDocumentSectionLayout(section.layout || {}),
  };
}

function defaultDocumentSection(type = "gallery", previous = {}) {
  if (type === "layered-page") {
    return normalizeDocumentSection({
      name: previous.name || "",
      type: "layered-page",
      layers: Array.isArray(previous.layers) ? previous.layers : [defaultDocumentTextLayer()],
      background: previous.background || null,
      page_numbering: previous.page_numbering || {},
      pagination: previous.pagination || {},
    });
  }
  if (type === "set-inventory") {
    return normalizeDocumentSection({
      name: previous.name || "",
      type: "set-inventory",
      set_id: previous.set_id || null,
      include_extras: previous.include_extras ?? false,
      layout: defaultDocumentInventoryLayout(previous.layout || {}),
      rendering: defaultDocumentInventoryRendering(previous.rendering || {}),
      tile_style: defaultDocumentInventoryTileStyle(previous.tile_style || {}),
      count_label: defaultDocumentInventoryCountLabel(previous.count_label || {}),
      background: previous.background || null,
      page_numbering: previous.page_numbering || {},
      pagination: previous.pagination || {},
    });
  }
  if (type === "manual") {
    return normalizeDocumentSection({
      name: previous.name || "",
      type: "manual",
      manual: previous.manual || previous.source?.manual || { id: "" },
      manual_style: previous.manual_style || null,
      layout: defaultDocumentSectionLayout(previous.layout || {}),
      background: previous.background || null,
      page_numbering: previous.page_numbering || {},
      pagination: previous.pagination || {},
    });
  }
  return normalizeDocumentSection({
    name: previous.name || "",
    type: "gallery",
    source: defaultDocumentSectionSource(
      previous.source?.type || "image-directory",
      previous.source,
    ),
    layout: defaultDocumentSectionLayout(previous.layout || {}),
    background: previous.background || null,
    page_numbering: previous.page_numbering || {},
    pagination: previous.pagination || {},
  });
}

function defaultDocumentInventoryLayout(previous = {}) {
  return {
    type: "auto-tile-grid",
    tile_size: documentDistanceOrDefault(previous.tile_size, "20"),
    min_column_gap: documentDistanceOrDefault(previous.min_column_gap, "2"),
    min_row_gap: documentDistanceOrDefault(previous.min_row_gap, "2"),
    outer_gutters: previous.outer_gutters !== false,
    alignment: previous.alignment || { horizontal: "center", vertical: "top" },
    section_padding: previous.section_padding || documentPadding("0"),
  };
}

function documentDistanceOrDefault(value, defaultValue) {
  return value && typeof value === "object" && "value" in value
    ? value
    : documentDistance(defaultValue);
}

function defaultDocumentInventoryRendering(previous = {}) {
  return {
    scene_preset_id: previous.scene_preset_id || null,
    output: {
      type: "pixel",
      size: {
        width_px: previous.output?.size?.width_px || 256,
        height_px: previous.output?.size?.height_px || 256,
      },
    },
    background: previous.background || "#FFFFFF00",
    framing: previous.framing || {
      type: "fit",
      target: { type: "visible-objects" },
      margin_ratio: 0.08,
    },
  };
}

function defaultDocumentInventoryTileStyle(previous = {}) {
  return {
    spacing: defaultDocumentTileSpacing(previous.spacing, previous.padding),
    frame: {
      border: previous.frame?.border || defaultDocumentTileBorder(),
      corners: previous.frame?.corners || {
        shape: "square",
        radius: documentDistance("0"),
      },
    },
  };
}

function defaultDocumentTileSpacing(spacing = null, legacyPadding = null) {
  if (spacing) {
    return {
      horizontal: documentDistanceOrDefault(spacing.horizontal, "1"),
      vertical: documentDistanceOrDefault(spacing.vertical, "1"),
    };
  }
  if (legacyPadding) {
    return {
      horizontal: documentMaxDistance(
        legacyPadding.left,
        legacyPadding.right,
        "1",
      ),
      vertical: documentMaxDistance(
        legacyPadding.top,
        legacyPadding.bottom,
        "1",
      ),
    };
  }
  return {
    horizontal: documentDistance("1"),
    vertical: documentDistance("1"),
  };
}

function documentMaxDistance(first, second, defaultValue) {
  const left = documentDistanceOrDefault(first, defaultValue);
  const right = documentDistanceOrDefault(second, defaultValue);
  if (left.unit === right.unit && Number(left.value) < Number(right.value)) {
    return right;
  }
  return left;
}

function defaultDocumentTileBorder() {
  return {
    width: documentDistance("0.25"),
    color: "#808080FF",
    style: "solid",
  };
}

function defaultDocumentInventoryCountLabel(previous = {}) {
  return {
    mode: previous.mode || "only-multiple",
    template: previous.template || "x {count}",
    placement: defaultDocumentInventoryCountLabelPlacement(previous.placement || {}),
    style: previous.style || {
      color: "#202020FF",
      font_size_pt: "8",
      font: { type: "system", family: "system-sans" },
    },
  };
}

function defaultDocumentInventoryCountLabelPlacement(previous = {}) {
  return {
    anchor: previous.anchor || "bottom-right",
    offset_x: previous.offset_x || documentDistance("-1"),
    offset_y: previous.offset_y || documentDistance("-1"),
  };
}

function defaultDocumentSectionSource(type, previous = {}) {
  if (type === "image-directory") {
    return { type, path: previous.path || "" };
  }
  if (type === "image-list") {
    return { type, paths: Array.isArray(previous.paths) ? previous.paths : [] };
  }
  return { type: "image-directory", path: "" };
}

function defaultDocumentSectionLayout(previous = {}) {
  return {
    type: "grid",
    columns: previous.columns || 1,
    rows: previous.rows || 1,
    image_scaling: previous.image_scaling || { mode: "fit" },
    require_aspect_match: Boolean(previous.require_aspect_match),
    fill_mode: previous.fill_mode || "sticky",
    alignment: previous.alignment || { horizontal: "center", vertical: "center" },
    column_gap: previous.column_gap || documentDistance("0"),
    row_gap: previous.row_gap || documentDistance("0"),
    cell_padding: previous.cell_padding || documentPadding("0"),
    tile_border: previous.tile_border || null,
  };
}

function documentLayers(layers = []) {
  if (!Array.isArray(layers)) {
    return [];
  }
  return layers.map((layer) =>
    (layer.type || "text") === "image"
      ? normalizeDocumentImageLayer(layer)
      : normalizeDocumentTextLayer(layer),
  );
}

function defaultDocumentTextLayer() {
  return normalizeDocumentTextLayer({
    type: "text",
    text: "Text",
    placement: {
      anchor: "center",
      offset: { x: documentDistance("0"), y: documentDistance("0") },
      box: {
        width: documentDistance("40"),
        height: documentDistance("10"),
      },
      text_alignment: { horizontal: "center", vertical: "middle" },
    },
    style: {
      color: "#202020FF",
      font_size_pt: "12",
      font: { type: "system", family: "system-sans" },
    },
  });
}

function defaultDocumentImageLayer() {
  return normalizeDocumentImageLayer({
    type: "image",
    path: "",
    box: {
      x: documentDistance("0"),
      y: documentDistance("0"),
      width: documentDistance("10"),
      height: documentDistance("10"),
    },
    image_scaling: { mode: "fit" },
    opacity: 1,
  });
}

function normalizeDocumentTextLayer(layer = {}) {
  return {
    type: "text",
    text: layer.text || "Text",
    placement: layer.placement || {
      anchor: "center",
      offset: { x: documentDistance("0"), y: documentDistance("0") },
      box: {
        width: documentDistance("40"),
        height: documentDistance("10"),
      },
      text_alignment: { horizontal: "center", vertical: "middle" },
    },
    style: layer.style || {
      color: "#202020FF",
      font_size_pt: "12",
      font: { type: "system", family: "system-sans" },
    },
  };
}

function normalizeDocumentImageLayer(layer = {}) {
  return {
    type: "image",
    path: layer.path || "",
    box: layer.box || {
      x: documentDistance("0"),
      y: documentDistance("0"),
      width: documentDistance("10"),
      height: documentDistance("10"),
    },
    image_scaling: layer.image_scaling || { mode: "fit" },
    require_aspect_match: Boolean(layer.require_aspect_match),
    opacity: layer.opacity ?? 1,
  };
}

function documentDistance(value, unit = "millimeters") {
  return { value: String(value), unit };
}

function normalizeDocumentDistance(value) {
  if (value && typeof value === "object") {
    return {
      value: value.value ?? "0",
      unit: value.unit || "millimeters",
    };
  }
  return documentDistance(value || "0");
}

function documentPadding(value) {
  return {
    top: documentDistance(value),
    right: documentDistance(value),
    bottom: documentDistance(value),
    left: documentDistance(value),
  };
}

function cloneDocumentDraft(draft) {
  return JSON.parse(JSON.stringify(normalizeDocumentDraft(draft)));
}

function documentSourceWithDraft(draft) {
  return `${serializeSimpleYamlDocument(normalizeDocumentDraft(draft)).join("\n")}\n`;
}

function documentSourceObject(draft) {
  return normalizeDocumentDraft(draft);
}

function ensureNestedPath(target, path) {
  let current = target;
  for (let index = 0; index < path.length - 1; index += 1) {
    const segment = path[index];
    const nextSegment = path[index + 1];
    if (current[segment] === undefined || current[segment] === null) {
      current[segment] = typeof nextSegment === "number" ? [] : {};
    }
    current = current[segment];
  }
}

function moveArrayItem(items, fromIndex, toIndex) {
  if (fromIndex === toIndex || fromIndex < 0 || fromIndex >= items.length) {
    return;
  }
  const [item] = items.splice(fromIndex, 1);
  const adjusted = fromIndex < toIndex ? toIndex - 1 : toIndex;
  items.splice(Math.max(0, Math.min(items.length, adjusted)), 0, item);
}

function manualBufferAt(draft, path = "buffer") {
  return path === "complex.buffer" ? draft.complex.buffer : draft.buffer;
}

function updateManualBufferAt(next, path, updater) {
  updater(manualBufferAt(next, path), next);
}

function manualRepetitionAt(draft, path = "repetition") {
  return path === "complex.repetition" ? draft.complex.repetition : draft.repetition;
}

function updateManualRepetitionAt(next, path, updater) {
  updater(manualRepetitionAt(next, path), next);
}

function renderManualComplexOverlayEditor(tab, title, overlay, onChange) {
  let current = normalizeManualComplexOverlay(overlay);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeManualComplexOverlay({ ...current, ...patch });
    onChange(current, status, options);
  };
  const emitPlacement = (patch, status) => {
    emit(
      { placement: { ...current.placement, ...patch } },
      status,
      { rerender: false },
    );
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: title }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualEnumSelect(
      "Anchor",
      [
        "top-left",
        "top-center",
        "top-right",
        "center-left",
        "center",
        "center-right",
        "bottom-left",
        "bottom-center",
        "bottom-right",
      ],
      current.placement.anchor,
      (value) => emitPlacement({ anchor: value }, `${title} anchor updated.`),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Offset X px",
      current.placement.offsetXPx,
      { step: "1" },
      (value) => emitPlacement({ offsetXPx: value }, `${title} X offset updated.`),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Offset Y px",
      current.placement.offsetYPx,
      { step: "1" },
      (value) => emitPlacement({ offsetYPx: value }, `${title} Y offset updated.`),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Scale",
      current.scale,
      { min: "0.01", step: "0.01" },
      (value) => emit({ scale: value }, `${title} scale updated.`),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Aspect ratio",
      current.aspectRatio ?? "",
      { min: "0.01", step: "0.01", placeholder: "auto" },
      (value) =>
        emit({ aspectRatio: nullableTextValue(value) }, `${title} aspect ratio updated.`),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderManualComplexFrameEditor(tab, title, frame, onChange) {
  const group = makeElement("div", { className: "manual-output-subbox" });
  group.appendChild(makeElement("h4", { text: "Frame" }));
  group.appendChild(
    renderStructuredCheckbox("Enable frame", Boolean(frame), (checked) => {
      onChange(
        checked ? defaultManualComplexFrame() : null,
        `${title} frame ${checked ? "enabled" : "disabled"}.`,
      );
    }),
  );
  if (!frame) {
    return group;
  }
  let current = normalizeManualComplexFrame(frame);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeManualComplexFrame({ ...current, ...patch });
    onChange(current, status, options);
  };
  const emitBorder = (patch, status, options = { rerender: false }) => {
    emit({ border: { ...current.border, ...patch } }, status, options);
  };
  const emitCorners = (patch, status, options = { rerender: false }) => {
    emit({ corners: { ...current.corners, ...patch } }, status, options);
  };
  const controls = makeElement("div", {
    className: "manual-complex-frame-grid",
  });
  controls.appendChild(
    renderStructuredNumberInput(
      "Border px",
      current.border.thicknessPx,
      { min: "0", step: "1" },
      (value) => emitBorder({ thicknessPx: value }, `${title} border thickness updated.`),
    ),
  );
  controls.appendChild(
    renderManualRgbaColorEditor(tab, "Border", current.border.color, (color, status, options) =>
      emitBorder({ color }, status, options),
    ),
  );
  controls.appendChild(
    renderManualEnumSelect(
      "Border style",
      ["solid", "dotted", "dashed", "long-dashed", "dash-dot", "dash-dot-dot"],
      current.border.style,
      (value) => emitBorder({ style: value }, `${title} border style updated.`),
    ),
  );
  controls.appendChild(
    renderManualEnumSelect(
      "Corners",
      ["square", "rounded", "cut"],
      current.corners.shape,
      (value) => emitCorners({ shape: value }, `${title} corners updated.`),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Corner px",
      current.corners.sizePx,
      { min: "0", step: "1" },
      (value) => emitCorners({ sizePx: value }, `${title} corner size updated.`),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderManualInlineSection(title, content) {
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: title }));
  const children = Array.isArray(content) ? content : [content];
  for (const child of children) {
    if (child) {
      group.appendChild(child);
    }
  }
  return group;
}

function renderManualOptionalRenderOutputEditor(tab, title, value, onChange, stateKey = title) {
  const wrapper = makeElement("div", {
    className: "manual-style-optional-section manual-style-optional-output-section",
  });
  wrapper.appendChild(
    renderStructuredCheckbox(title, Boolean(value), (checked) => {
      onChange(
        checked
          ? rememberedManualRenderOutputDraft(tab, stateKey, "pixel") ||
              rememberedManualRenderOutputDraft(tab, stateKey, "physical") ||
              defaultManualRenderOutput(value)
          : null,
        `${title} ${checked ? "enabled" : "disabled"}.`,
      );
    }),
  );
  if (value) {
    wrapper.appendChild(
      renderManualRenderOutputEditor(tab, title, value, onChange, stateKey, {
        showHeading: false,
      }),
    );
  }
  return wrapper;
}

function renderManualRenderOutputEditor(
  tab,
  title,
  output,
  onChange,
  stateKey = title,
  options = {},
) {
  let current = normalizeManualRenderOutput(output);
  rememberManualRenderOutputDraft(tab, stateKey, current);
  const currentOutput = () => current;
  const applyOutput = (nextOutput, status, options = {}) => {
    current = normalizeManualRenderOutput(nextOutput);
    rememberManualRenderOutputDraft(tab, stateKey, current);
    onChange(current, status, options);
  };
  const applyOutputPatch = (patch, status, options = { rerender: false }) => {
    applyOutput({ ...current, ...patch }, status, options);
  };
  const applySizePatch = (patch, status, options = { rerender: false }) => {
    applyOutput(
      { ...current, size: { ...current.size, ...patch } },
      status,
      options,
    );
  };
  const group = makeElement("div", {
    className: "manual-style-inline-section manual-style-output-section",
  });
  if (options.showHeading !== false) {
    group.appendChild(makeElement("h4", { text: title }));
  }
  const controls = makeElement("div", { className: "manual-style-output-editor" });
  const lengthUnit = manualRenderOutputLengthUnit(current);
  controls.appendChild(
    renderManualOutputUnitsBox(
      tab,
      title,
      current,
      lengthUnit,
      stateKey,
      applyOutput,
      currentOutput,
      applyOutputPatch,
    ),
  );
  controls.appendChild(
    renderManualOutputBoxBox(
      title,
      current,
      lengthUnit,
      currentOutput,
      applyOutput,
      applySizePatch,
    ),
  );
  controls.appendChild(
    renderManualOutputPaddingBox(title, current, lengthUnit, (padding, status, options) =>
      applyOutputPatch({ padding }, status, options),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderManualOutputUnitsBox(
  tab,
  title,
  output,
  lengthUnit,
  stateKey,
  applyOutput,
  currentOutput,
  applyOutputPatch,
) {
  const typeSelect = renderManualOutputSelectControl(
    "Type",
    [
      ["pixel", "Pixel"],
      ["physical", "Physical"],
    ],
    output.type,
    (value) =>
      applyOutput(
        rememberedManualRenderOutputDraft(tab, stateKey, value) ||
          defaultManualRenderOutput(null, value),
        `${title} type updated.`,
      ),
  );
  const fields = [{ label: "Type", control: typeSelect }];
  if (output.type === "physical") {
    fields.push({
      label: "Length unit",
      control: renderManualOutputSelectControl(
        "Length unit",
        [
          ["millimeters", "mm"],
          ["meters", "m"],
        ],
        lengthUnit,
        (value) =>
          applyOutput(
            manualRenderOutputWithLengthUnit(currentOutput(), value),
            `${title} length unit updated.`,
          ),
      ),
    });
    fields.push({
      label: "DPI",
      control: renderManualOutputNumberControl(
        "DPI",
        output.resolutionDpi,
        { min: "1", step: "1" },
        (value) =>
          applyOutputPatch({ resolutionDpi: value }, `${title} resolution updated.`),
      ),
    });
  }
  return renderManualOutputSubBox("Units", fields);
}

function renderManualOutputPaddingBox(title, output, lengthUnit, onChange) {
  if (output.type === "physical") {
    let current = normalizeManualPhysicalPadding(output.padding);
    const emit = (patch) => {
      current = normalizeManualPhysicalPadding({ ...current, ...patch });
      onChange(current, `${title} padding updated.`, { rerender: false });
    };
    return renderManualOutputSubBox("Padding", [
      ...[
        ["Top", "top"],
        ["Right", "right"],
        ["Bottom", "bottom"],
        ["Left", "left"],
      ].map(([label, key]) => ({
        label,
        control: renderManualOutputNumberControl(
          label,
          current[key].value,
          { min: "0", step: "0.1" },
          (value) =>
            emit({ [key]: sceneDistance(value, manualRenderOutputLengthUnit(output)) }),
        ),
      })),
    ]);
  }
  let current = normalizeManualPixelPadding(output.padding);
  const emit = (patch) => {
    current = normalizeManualPixelPadding({ ...current, ...patch });
    onChange(current, `${title} padding updated.`, { rerender: false });
  };
  return renderManualOutputSubBox("Padding", [
    ...[
      ["Top", "topPx"],
      ["Right", "rightPx"],
      ["Bottom", "bottomPx"],
      ["Left", "leftPx"],
    ].map(([label, key]) => ({
        label,
        control: renderManualOutputNumberControl(
          label,
          current[key],
          { min: "0", step: "1" },
          (value) => emit({ [key]: value }),
      ),
    })),
  ]);
}

function renderManualOutputSelectControl(label, options, value, onChange) {
  const select = makeElement("select", {
    className: "structured-select manual-output-control",
  });
  select.setAttribute("aria-label", label);
  for (const [optionValue, optionLabel] of options) {
    select.appendChild(new Option(optionLabel, optionValue));
  }
  select.value = value;
  select.addEventListener("change", () => onChange(select.value));
  return select;
}

export { cloneDocumentDraft, copyDocumentLayer, copyDocumentSection, defaultDocumentImageLayer, defaultDocumentSection, defaultDocumentSectionSource, defaultDocumentTextLayer, defaultDocumentTileBorder, documentDraft, documentLayerDropAccepted, documentLayerDropPayload, documentLayerExpanded, documentLayerSummary, documentSectionExpanded, documentSections, documentSourceObject, ensureNestedPath, manualBufferAt, manualRepetitionAt, moveArrayItem, normalizeDocumentDistance, normalizeDocumentDraft, renderManualComplexFrameEditor, renderManualComplexOverlayEditor, renderManualInlineSection, renderManualOptionalRenderOutputEditor, renderManualRenderOutputEditor, setDocumentLayerExpanded, setDocumentSectionExpanded, setupDocumentLayerDragSource, setupDocumentSectionDragSource, updateManualBufferAt, updateManualRepetitionAt };
