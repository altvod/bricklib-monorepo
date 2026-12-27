import { normalizedSetBrickCountNumber, setDraft } from "./assets.js";
import { transformationStepIconName, transformationStepLabel } from "./browser.js";
import { assetFromRef, assetKey, cloneTransformationSteps, defaultTransformationStep, loadAssetDetails, makeElement, materialPreviewDisplayHex, normalizePageFormatDistance, normalizedTransformationSteps, renderMaterialSwatch, titleCase } from "./foundation.js";
import { setTransformationStepFormula } from "./geometry.js";
import { createIcon } from "./icons.ts";
import { pageFormatDistanceUnitLabel, sceneDistanceUnitLabel } from "./page-format.js";
import { assetIconName, makeIconButton, materialPreviewForId } from "./preview-controls.js";
import { assetOwnerLabel } from "./references.js";
import { showError } from "./shell.js";
import { state, transformationStepDragMimeType } from "./state.js";
import { assetDropAccepted, assetDropPayload, eventHasAssetDrag } from "./structure.js";
import { assetReferenceDetail, knownAssetsOfType } from "./values.js";

function renderSceneDistanceInput(label, distance, onInput) {
  const field = makeElement("label", { className: "structured-field scene-distance-field" });
  field.appendChild(makeElement("span", { text: label }));
  const controls = makeElement("div", { className: "scene-distance-controls" });
  const input = makeElement("input", { className: "structured-input" });
  input.type = "number";
  input.min = "0";
  input.step = "1";
  input.value = distance.value;
  input.addEventListener("input", () => onInput(input.value));
  controls.appendChild(input);
  controls.appendChild(
    makeElement("span", {
      className: "scene-distance-unit",
      text: sceneDistanceUnitLabel(distance.unit),
    }),
  );
  field.appendChild(controls);
  return field;
}

function renderPageFormatDistanceInput(label, distance, onInput) {
  const normalized = normalizePageFormatDistance(distance);
  const field = makeElement("label", {
    className: "structured-field page-format-distance-field",
  });
  field.appendChild(makeElement("span", { text: label }));
  const controls = makeElement("div", { className: "page-format-distance-controls" });
  const input = makeElement("input", { className: "structured-input" });
  input.type = "number";
  input.min = "0";
  input.step = "0.1";
  input.value = normalized.value;
  const unitSelect = makeElement("select", {
    className: "structured-select page-format-distance-unit",
  });
  for (const unit of ["millimeters", "meters"]) {
    unitSelect.appendChild(new Option(pageFormatDistanceUnitLabel(unit), unit));
  }
  unitSelect.value = normalized.unit;
  const emit = () =>
    onInput(normalizePageFormatDistance({ value: input.value, unit: unitSelect.value }));
  input.addEventListener("input", emit);
  unitSelect.addEventListener("change", emit);
  controls.appendChild(input);
  controls.appendChild(unitSelect);
  field.appendChild(controls);
  return field;
}

function renderTransformationEditor(tab, options) {
  const steps = normalizedTransformationSteps(options.steps || []);
  const scopeKey = options.scopeKey || `${tab.tabId}:transformation`;
  const editor = makeElement("div", { className: "transformation-editor" });
  const list = makeElement("div", { className: "transformation-step-list" });
  for (const [index, step] of steps.entries()) {
    list.appendChild(
      renderTransformationStepInsertZone(
        tab,
        scopeKey,
        steps,
        index,
        options.onChange,
        options,
      ),
    );
    list.appendChild(
      renderTransformationStepEditor(tab, scopeKey, steps, step, index, options),
    );
  }
  list.appendChild(
    renderTransformationStepAddBox(tab, scopeKey, steps, options.onChange, options),
  );
  editor.appendChild(list);
  return editor;
}

function renderTransformationStepAddBox(tab, scopeKey, steps, onChange, options = {}) {
  const box = makeElement("section", {
    className: "transformation-step-editor transformation-step-add-box",
  });
  const actions = makeElement("div", { className: "transformation-step-add-actions" });
  for (const type of ["identity", "translation", "rotation"]) {
    const button = makeElement("button", { className: "transformation-add-button" });
    button.type = "button";
    button.dataset.hint = `Append ${transformationStepLabel(type)}. Drop a template here to append its steps or a row to copy it.`;
    button.appendChild(
      createIcon(transformationStepIconName(type), "transformation-add-button-icon"),
    );
    button.appendChild(
      makeElement("span", { text: `Add ${transformationStepLabel(type)}` }),
    );
    button.addEventListener("click", () => {
      const currentSteps = cloneTransformationSteps(
        currentTransformationDropSteps(steps, options),
      );
      onChange(
        [...currentSteps, defaultTransformationStep(type)],
        `${transformationStepLabel(type)} step added.`,
      );
    });
    actions.appendChild(button);
  }
  box.appendChild(actions);
  setupTransformationStepDropTarget(
    box,
    tab,
    scopeKey,
    steps,
    steps.length,
    onChange,
    { ...options, internalDropBehavior: "copy" },
  );
  return box;
}

function renderTransformationStepEditor(tab, scopeKey, steps, step, index, options) {
  const row = makeElement("section", {
    className: `transformation-step-editor transformation-step-${step.type}`,
  });
  const handle = makeIconButton("drag-handle", "Drag to reorder");
  handle.dataset.hint = "Drag between steps to move or onto Add to duplicate. Drop a template on a step to replace it.";
  handle.classList.add("transformation-step-drag-handle");
  setupTransformationStepDragSource(handle, tab, scopeKey, index);
  row.appendChild(handle);

  const typeCell = makeElement("div", { className: "transformation-step-type-cell" });
  typeCell.appendChild(
    createIcon(transformationStepIconName(step.type), "transformation-step-editor-icon"),
  );

  const typeSelect = makeElement("select", {
    className: "structured-select transformation-step-type-select",
  });
  for (const type of ["identity", "translation", "rotation"]) {
    typeSelect.appendChild(new Option(transformationStepLabel(type), type));
  }
  typeSelect.value = step.type;
  typeSelect.addEventListener("change", () => {
    const next = cloneTransformationSteps(
      currentTransformationDropSteps(steps, options),
    );
    next[index] = defaultTransformationStep(typeSelect.value);
    options.onChange(
      next,
      `${transformationStepLabel(typeSelect.value)} step selected.`,
    );
  });
  typeCell.appendChild(typeSelect);
  row.appendChild(typeCell);

  const details = renderTransformationStepDetails(tab, steps, step, index, options);
  if (details) {
    row.appendChild(details);
  }

  const removeButton = makeIconButton("trash", "Remove transformation step");
  removeButton.classList.add("danger");
  removeButton.addEventListener("click", () => {
    const next = cloneTransformationSteps(
      currentTransformationDropSteps(steps, options),
    );
    next.splice(index, 1);
    options.onChange(next, "Transformation step removed.");
  });
  row.appendChild(removeButton);
  setupTransformationStepReplacementDropTarget(
    row,
    steps,
    index,
    options.onChange,
    options,
  );
  return row;
}

function renderTransformationStepDetails(tab, steps, step, index, options) {
  if (step.type === "identity") {
    const fields = makeElement("div", {
      className: "transformation-step-fields transformation-step-fields-identity",
    });
    fields.appendChild(
      makeElement("span", {
        className: "transformation-step-no-params",
        text: "No parameters",
      }),
    );
    return fields;
  }
  const fields = makeElement("div", {
    className: `transformation-step-fields transformation-step-fields-${step.type}`,
  });
  const updateField = (path, value) => {
    const currentSteps =
      typeof options.getSteps === "function" ? options.getSteps() : steps;
    const next = cloneTransformationSteps(currentSteps);
    const target = next[index];
    if (!target) {
      return;
    }
    setTransformationStepFormula(target, path, value);
    options.onChange(next, "Transformation step updated.", { rerender: false });
  };
  if (step.type === "translation") {
    fields.appendChild(
      renderFormulaGroup("Offset", [
        ["dx", step.vector.dx, (value) => updateField(["vector", "dx"], value)],
        ["dy", step.vector.dy, (value) => updateField(["vector", "dy"], value)],
        ["dz", step.vector.dz, (value) => updateField(["vector", "dz"], value)],
      ]),
    );
    return fields;
  }
  if (step.type === "rotation") {
    fields.appendChild(
      renderFormulaGroup("Axis point", [
        ["x", step.axis.origin.x, (value) => updateField(["axis", "origin", "x"], value)],
        ["y", step.axis.origin.y, (value) => updateField(["axis", "origin", "y"], value)],
        ["z", step.axis.origin.z, (value) => updateField(["axis", "origin", "z"], value)],
      ]),
    );
    fields.appendChild(
      renderFormulaGroup("Axis direction", [
        ["dx", step.axis.direction.dx, (value) =>
          updateField(["axis", "direction", "dx"], value)],
        ["dy", step.axis.direction.dy, (value) =>
          updateField(["axis", "direction", "dy"], value)],
        ["dz", step.axis.direction.dz, (value) =>
          updateField(["axis", "direction", "dz"], value)],
      ]),
    );
    fields.appendChild(
      renderFormulaGroup("Angle", [
        ["angle", step.angle, (value) => updateField(["angle"], value)],
      ]),
    );
    return fields;
  }
  return null;
}

function renderFormulaGroup(title, fields) {
  const group = makeElement("div", { className: "formula-input-group" });
  group.appendChild(
    makeElement("span", { className: "formula-input-group-title", text: title }),
  );
  for (const [label, value, onInput] of fields) {
    group.appendChild(renderFormulaInput(label, value, onInput));
  }
  return group;
}

function renderFormulaInput(label, value, onInput) {
  const wrapper = makeElement("label", { className: "formula-input" });
  wrapper.appendChild(makeElement("span", { text: label }));
  const input = makeElement("input", { className: "formula-input-control" });
  input.type = "text";
  input.value = value || "";
  input.addEventListener("input", () => onInput(input.value));
  wrapper.appendChild(input);
  return wrapper;
}

function renderTransformationStepInsertZone(
  tab,
  scopeKey,
  steps,
  index,
  onChange,
  options = {},
) {
  const zone = makeElement("div", { className: "transformation-step-insert-zone" });
  setupTransformationStepDropTarget(zone, tab, scopeKey, steps, index, onChange, options);
  return zone;
}

function setupTransformationStepDragSource(element, tab, scopeKey, index) {
  element.draggable = true;
  element.addEventListener("dragstart", (event) => {
    const row = element.closest(".transformation-step-editor");
    if (row) {
      const rect = row.getBoundingClientRect();
      event.dataTransfer.setDragImage(
        row,
        event.clientX - rect.left,
        event.clientY - rect.top,
      );
    }
    const payload = { tabId: tab.tabId, scopeKey, index };
    state.activeTransformationStepDrag = payload;
    event.dataTransfer.effectAllowed = "copyMove";
    event.dataTransfer.setData(
      transformationStepDragMimeType,
      JSON.stringify(payload),
    );
    row?.classList.add("dragging");
  });
  element.addEventListener("dragend", () => {
    element.closest(".transformation-step-editor")?.classList.remove("dragging");
    state.activeTransformationStepDrag = null;
  });
}

function setupTransformationStepDropTarget(
  zone,
  tab,
  scopeKey,
  steps,
  index,
  onChange,
  options = {},
) {
  const leaveTarget = () => {
    zone.classList.remove("drag-over", "drag-rejected");
  };
  const dropMode = (event) => transformationStepDropMode(event, tab, scopeKey);
  const internalDropBehavior = options.internalDropBehavior || "move";
  zone.addEventListener("dragenter", (event) => {
    const mode = dropMode(event);
    if (!mode) {
      return;
    }
    zone.classList.toggle("drag-over", mode !== "rejected");
    zone.classList.toggle("drag-rejected", mode === "rejected");
  });
  zone.addEventListener("dragover", (event) => {
    const mode = dropMode(event);
    if (!mode) {
      return;
    }
    if (mode !== "rejected") {
      event.preventDefault();
      event.dataTransfer.dropEffect =
        mode === "move" && internalDropBehavior === "copy" ? "copy" : mode;
    } else {
      event.dataTransfer.dropEffect = "none";
    }
    zone.classList.toggle("drag-over", mode !== "rejected");
    zone.classList.toggle("drag-rejected", mode === "rejected");
  });
  zone.addEventListener("dragleave", (event) => {
    if (!zone.contains(event.relatedTarget)) {
      leaveTarget();
    }
  });
  zone.addEventListener("drop", (event) => {
    const mode = dropMode(event);
    leaveTarget();
    if (!mode || mode === "rejected") {
      return;
    }
    event.preventDefault();
    if (mode === "move") {
      const payload = transformationStepDropPayload(event);
      if (!payload || payload.tabId !== tab.tabId || payload.scopeKey !== scopeKey) {
        return;
      }
      const currentSteps = currentTransformationDropSteps(steps, options);
      const targetIndex =
        internalDropBehavior === "copy" ? currentSteps.length : index;
      const next =
        internalDropBehavior === "copy"
          ? copyTransformationStep(currentSteps, payload.index, targetIndex)
          : moveTransformationStep(currentSteps, payload.index, targetIndex);
      onChange(
        next,
        internalDropBehavior === "copy"
          ? "Transformation step copied."
          : "Transformation step moved.",
      );
      return;
    }
    const payload = assetDropPayload(event);
    if (!payload || payload.asset_type !== "transform-template") {
      return;
    }
    loadTransformTemplateSteps(payload)
      .then((insertedSteps) => {
        if (insertedSteps.length === 0) {
          return;
        }
        const next = cloneTransformationSteps(
          currentTransformationDropSteps(steps, options),
        );
        next.splice(index, 0, ...insertedSteps);
        onChange(
          next,
          `${insertedSteps.length} transformation ${
            insertedSteps.length === 1 ? "step" : "steps"
          } inserted.`,
        );
      })
      .catch(showError);
  });
}

function setupTransformationStepReplacementDropTarget(
  row,
  steps,
  index,
  onChange,
  options = {},
) {
  const leaveTarget = () => {
    row.classList.remove("drag-over", "drag-rejected");
  };
  const acceptsTemplate = (event) =>
    eventHasAssetDrag(event) && assetDropAccepted(event, ["transform-template"]);
  row.addEventListener("dragenter", (event) => {
    if (!eventHasAssetDrag(event)) {
      return;
    }
    const accepted = acceptsTemplate(event);
    row.classList.toggle("drag-over", accepted);
    row.classList.toggle("drag-rejected", !accepted);
  });
  row.addEventListener("dragover", (event) => {
    if (!eventHasAssetDrag(event)) {
      return;
    }
    const accepted = acceptsTemplate(event);
    if (accepted) {
      event.preventDefault();
      event.dataTransfer.dropEffect = "copy";
    } else {
      event.dataTransfer.dropEffect = "none";
    }
    row.classList.toggle("drag-over", accepted);
    row.classList.toggle("drag-rejected", !accepted);
  });
  row.addEventListener("dragleave", (event) => {
    if (!row.contains(event.relatedTarget)) {
      leaveTarget();
    }
  });
  row.addEventListener("drop", (event) => {
    const payload = assetDropPayload(event);
    leaveTarget();
    if (!payload || payload.asset_type !== "transform-template") {
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    loadTransformTemplateSteps(payload)
      .then((replacementSteps) => {
        if (replacementSteps.length === 0) {
          return;
        }
        const next = cloneTransformationSteps(
          currentTransformationDropSteps(steps, options),
        );
        next.splice(index, 1, ...replacementSteps);
        onChange(
          next,
          `Transformation step replaced with ${replacementSteps.length} ${
            replacementSteps.length === 1 ? "step" : "steps"
          }.`,
        );
      })
      .catch(showError);
  });
}

function transformationStepDropMode(event, tab, scopeKey) {
  if (eventHasTransformationStepDrag(event)) {
    const payload = transformationStepDropPayload(event);
    return payload?.tabId === tab.tabId && payload.scopeKey === scopeKey
      ? "move"
      : "rejected";
  }
  if (eventHasAssetDrag(event)) {
    return assetDropAccepted(event, ["transform-template"]) ? "copy" : "rejected";
  }
  return null;
}

function eventHasTransformationStepDrag(event) {
  return (
    Boolean(state.activeTransformationStepDrag) ||
    Array.from(event.dataTransfer?.types || []).includes(transformationStepDragMimeType)
  );
}

function transformationStepDropPayload(event) {
  const raw = event.dataTransfer?.getData(transformationStepDragMimeType);
  if (!raw) {
    return state.activeTransformationStepDrag;
  }
  try {
    const payload = JSON.parse(raw);
    return Number.isInteger(payload.index) && payload.tabId && payload.scopeKey
      ? payload
      : state.activeTransformationStepDrag;
  } catch (_error) {
    return state.activeTransformationStepDrag;
  }
}

function currentTransformationDropSteps(steps, options = {}) {
  return typeof options.getSteps === "function" ? options.getSteps() : steps;
}

function moveTransformationStep(steps, fromIndex, targetIndex) {
  const next = cloneTransformationSteps(steps);
  if (fromIndex < 0 || fromIndex >= next.length) {
    return next;
  }
  const [step] = next.splice(fromIndex, 1);
  const adjustedIndex = fromIndex < targetIndex ? targetIndex - 1 : targetIndex;
  next.splice(Math.max(0, Math.min(adjustedIndex, next.length)), 0, step);
  return next;
}

function copyTransformationStep(steps, fromIndex, targetIndex) {
  const next = cloneTransformationSteps(steps);
  if (fromIndex < 0 || fromIndex >= next.length) {
    return next;
  }
  const step = JSON.parse(JSON.stringify(next[fromIndex]));
  next.splice(Math.max(0, Math.min(targetIndex, next.length)), 0, step);
  return next;
}

async function loadTransformTemplateSteps(payload) {
  const details = await loadAssetDetails(assetFromRef(payload.asset_ref, payload));
  return cloneTransformationSteps(details.data?.transformation_steps || []);
}

function renderBrickGeometryPortRenderedPreview(tab) {
  const preview = makeElement("div", {
    className: "editor-preview brick-geometry-port-rendered-preview",
  });
  preview.dataset.previewAssetKey = assetKey(tab.asset);
  preview.dataset.previewTabId = tab.tabId;
  preview.dataset.portPreview = "true";
  return preview;
}

function renderPortPreviewOpacitySlider(labelText, value, onChange) {
  const label = makeElement("label", { className: "port-preview-slider-row" });
  label.appendChild(makeElement("span", { text: labelText }));
  const slider = makeElement("input", { className: "companion-slider" });
  slider.type = "range";
  slider.min = "0";
  slider.max = "100";
  slider.step = "5";
  slider.value = String(Math.round(value * 100));
  slider.addEventListener("input", () => {
    onChange(Number.parseInt(slider.value, 10) / 100);
  });
  label.appendChild(slider);
  return label;
}

function withMaterialAssignment(materials, partId, materialId, fallbackIndex) {
  const next = [...(materials || [])];
  if (!partId) {
    next[fallbackIndex] = {
      ...(next[fallbackIndex] || { partId: null }),
      materialId,
    };
    return next;
  }
  const index = next.findIndex((assignment) => assignment.partId === partId);
  if (index >= 0) {
    next[index] = {
      ...next[index],
      materialId,
    };
    return next;
  }
  next.push({ partId, materialId });
  return next;
}

function renderMaterialAssignmentPreview(tab, materialId) {
  const preview = makeElement("div", { className: "material-assignment-preview" });
  const material = materialPreviewForId(tab, materialId);
  preview.appendChild(renderMaterialSwatch(material.color, material.opacity, material.specks));
  const hex = materialPreviewDisplayHex(material.color);
  if (Number.isFinite(Number(material.opacity))) {
    preview.title = `${hex}, ${Math.round(Number(material.opacity) * 100)}% opacity`;
  } else if (hex !== "-") {
    preview.title = hex;
  }
  return preview;
}

function makeAssetReferenceAlignedActions(...buttons) {
  const wrapper = makeElement("div", {
    className: "asset-reference-aligned-actions",
  });
  for (const button of buttons) {
    wrapper.appendChild(button);
  }
  return wrapper;
}

function renderEditableAssetReferencePicker(tab, options) {
  const picker = makeElement("div", {
    className: "asset-reference-picker",
  });
  picker.hidden = true;
  picker.tabIndex = -1;
  picker.addEventListener("click", (event) => event.stopPropagation());
  picker.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      picker.hidden = true;
    }
  });
  const assets = options.assets || knownAssetsOfType(options.assetType, tab.asset?.owner_id);
  if (assets.length === 0) {
    picker.appendChild(
      makeElement("p", {
        className: "asset-reference-picker-empty",
        text: `No ${titleCase(options.assetType)} assets found.`,
      }),
    );
    return picker;
  }
  if (options.searchable) {
    const search = makeElement("input", { className: "structured-input" });
    search.type = "search";
    search.placeholder = "Filter presets";
    search.oninput = () => {
      for (const option of picker.querySelectorAll("button")) {
        option.hidden = !option.textContent.toLowerCase().includes(search.value.toLowerCase());
      }
    };
    picker.append(search);
  }
  for (const asset of assets) {
    const button = makeElement("button", {
      className: `asset-reference-picker-option${
        asset.asset_id === options.value ? " selected" : ""
      }`,
    });
    button.type = "button";
    button.appendChild(
      createIcon(assetIconName(options.assetType), "asset-reference-picker-icon"),
    );
    button.appendChild(
      makeElement("span", {
        className: "asset-reference-picker-id",
        text: asset.asset_id,
      }),
    );
    button.appendChild(
      makeElement("span", {
        className: "asset-reference-picker-owner",
        text: assetOwnerLabel(asset),
      }),
    );
    button.addEventListener("click", () => {
      picker.hidden = true;
      if (asset.asset_id !== options.value) {
        options.onChange(asset.asset_id, asset);
      }
    });
    picker.appendChild(button);
  }
  return picker;
}

function closeAssetReferencePickers() {
  document
    .querySelectorAll(".asset-reference-picker:not([hidden])")
    .forEach((picker) => {
      picker.hidden = true;
    });
}

export function renderSetBrickThumbnail(tab, brick) {
  const ref = assetReferenceDetail(tab, "materialized-brick", brick.materializedBrickId);
  const preview = makeElement("div", {
    className: "asset-card-preview materialization-preview set-brick-thumbnail",
  });
  if (ref.resolved) {
    preview.dataset.lazyPreviewAssetKey = assetKey(ref);
  } else {
    preview.classList.add("unresolved");
    preview.title = brick.materializedBrickId
      ? `Unknown materialized brick: ${brick.materializedBrickId}`
      : "Missing materialized brick";
    preview.appendChild(createIcon("materialized-brick", "asset-card-preview-icon"));
  }
  return preview;
}

function inventoryTotal(draft) {
  return draft.bricks.reduce(
    (total, brick) => total + normalizedSetBrickCountNumber(brick.count),
    0,
  );
}

function renderSetInventoryPreviewPane(tab) {
  const draft = setDraft(tab);
  const pane = makeElement("div", { className: "set-inventory-preview-pane" });
  const summary = makeElement("div", { className: "set-inventory-summary" });
  summary.append(
    makeElement("span", { text: `Entries ${draft.bricks.length}` }),
    makeElement("span", { className: "set-inventory-total", text: `Total bricks ${inventoryTotal(draft)}` }),
  );
  const toggle = makeElement("input");
  toggle.type = "checkbox";
  toggle.checked = Boolean(tab.includeSetExtras);
  const label = makeElement("label");
  label.append(toggle, " Include extras");
  summary.append(makeElement("span", { className: "set-packed-total" }), label);
  toggle.onchange = () => {
    tab.includeSetExtras = toggle.checked;
    const current = setDraft(tab);
    pane.querySelectorAll(".set-inventory-item").forEach((item, index) =>
      updateInventoryLabels(item, current.bricks[index], toggle.checked));
  };
  pane.appendChild(summary);
  updateInventoryTotals(pane, draft);
  if (!draft.bricks.length) {
    pane.appendChild(makeElement("p", { className: "status-line", text: "Set has no bricks." }));
    return pane;
  }
  const list = makeElement("div", { className: "set-inventory-list" });
  for (const brick of draft.bricks) {
    const item = makeElement("div", { className: "set-inventory-item" });
    const frame = makeElement("div", { className: "set-inventory-frame" });
    frame.append(renderSetBrickThumbnail(tab, brick), makeElement("span", { className: "set-inventory-count" }));
    const id = makeElement("span", {
      className: "set-inventory-id",
      text: brick.materializedBrickId || "Missing materialized brick",
    });
    id.title = id.textContent;
    item.append(frame, makeElement("strong", { className: "set-inventory-alias" }), id);
    updateInventoryLabels(item, brick, toggle.checked);
    list.appendChild(item);
  }
  pane.appendChild(list);
  return pane;
}

function updateInventoryLabels(item, brick, includeExtras) {
  const alias = item.querySelector(".set-inventory-alias");
  alias.textContent = brick.alias || "-";
  alias.title = alias.textContent;
  item.querySelector(".set-inventory-count").textContent = `×${Number(brick.count) + (includeExtras ? Number(brick.extraCount) : 0)}`;
}

export function updateSetInventoryEntry(draft, index) {
  const pane = document.querySelector(".set-inventory-preview-pane");
  const item = pane?.querySelector(".set-inventory-list")?.children[index];
  if (!item) return;
  updateInventoryLabels(item, draft.bricks[index], pane.querySelector("input").checked);
  updateInventoryTotals(pane, draft);
}

function updateInventoryTotals(pane, draft) {
  const extras = draft.bricks.reduce((sum, brick) => sum + Number(brick.extraCount), 0);
  pane.querySelector(".set-packed-total").textContent = `Extra ${extras} · Packed ${inventoryTotal(draft) + extras}`;
  pane.querySelector(".set-inventory-total").textContent = `Total bricks ${inventoryTotal(draft)}`;
}

export { loadTransformTemplateSteps };
export { closeAssetReferencePickers, makeAssetReferenceAlignedActions, renderBrickGeometryPortRenderedPreview, renderEditableAssetReferencePicker, renderFormulaGroup, renderFormulaInput, renderMaterialAssignmentPreview, renderPageFormatDistanceInput, renderPortPreviewOpacitySlider, renderSceneDistanceInput, renderSetInventoryPreviewPane, renderTransformationEditor, withMaterialAssignment };
