import { defaultManualFont, defaultManualFraming, defaultManualFramingTarget, makeElement, normalizeManualEmphasis, normalizeManualEnvironmentOverride, normalizeManualFraming, normalizeManualPhysicalPadding, normalizeManualPixelPadding, normalizeManualTextPlacement, normalizeManualTextStyle, normalizeSceneDistanceUnit, renderManualEnumSelect, renderManualRgbColorEditor, renderStructuredCheckbox, renderStructuredNumberInput, sceneDistance, titleCase } from "./foundation.js";
import { cloneLightingPresetLights } from "./lighting.js";
import { defaultManualEmphasis } from "./manuals.js";
import { lightingPresetLightDragMimeType, state } from "./state.js";
import { normalizeManualCountLabel, normalizeManualRenderOutput, renderManualRgbaColorEditor, renderSceneOpacityEditor } from "./values.js";

function manualRenderOutputWithLengthUnit(output, unit) {
  const normalizedUnit = normalizeSceneDistanceUnit(unit);
  const normalized = normalizeManualRenderOutput(output);
  if (normalized.type !== "physical") {
    return normalized;
  }
  return {
    ...normalized,
    size: {
      width: sceneDistance(normalized.size.width.value, normalizedUnit),
      height: sceneDistance(normalized.size.height.value, normalizedUnit),
    },
    padding: manualPhysicalPaddingWithUnit(normalized.padding, normalizedUnit),
  };
}

function manualPhysicalPaddingWithUnit(padding, unit) {
  const normalizedUnit = normalizeSceneDistanceUnit(unit);
  const normalized = normalizeManualPhysicalPadding(padding);
  return {
    top: sceneDistance(normalized.top.value, normalizedUnit),
    right: sceneDistance(normalized.right.value, normalizedUnit),
    bottom: sceneDistance(normalized.bottom.value, normalizedUnit),
    left: sceneDistance(normalized.left.value, normalizedUnit),
  };
}

function rememberManualRenderOutputDraft(tab, stateKey, output) {
  if (!tab || !stateKey || !output) {
    return;
  }
  const normalized = normalizeManualRenderOutput(output);
  tab.companionState ||= {};
  tab.companionState.manualRenderOutputModes ||= {};
  tab.companionState.manualRenderOutputModes[stateKey] ||= {};
  tab.companionState.manualRenderOutputModes[stateKey][normalized.type] = normalized;
}

function rememberedManualRenderOutputDraft(tab, stateKey, type) {
  return tab?.companionState?.manualRenderOutputModes?.[stateKey]?.[type] || null;
}

function renderManualEnvironmentOverrideEditor(tab, environment, onChange) {
  const normalized = normalizeManualEnvironmentOverride(environment);
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Environment overrides" }));
  group.appendChild(
    renderStructuredCheckbox(
      "Floor color override",
      Boolean(normalized.floorColor),
      (checked) => {
        onChange(
          { floorColor: checked ? normalized.floorColor || "#F2F2F2" : null },
          `Floor color override ${checked ? "enabled" : "disabled"}.`,
        );
      },
    ),
  );
  if (normalized.floorColor) {
    group.appendChild(
      renderManualRgbColorEditor("Floor color", normalized.floorColor, (color, status, options) =>
        onChange({ floorColor: color }, status, options),
      ),
    );
  }
  return group;
}

function renderManualFramingEditor(tab, title, framing, optional, onChange) {
  let current = normalizeManualFraming(framing);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeManualFraming({ ...current, ...patch });
    onChange(current, status, options);
  };
  const wrapper = makeElement("div", { className: "manual-style-inline-section" });
  wrapper.appendChild(makeElement("h4", { text: title }));
  if (optional) {
    wrapper.appendChild(
      renderStructuredCheckbox(title, Boolean(framing), (checked) => {
        onChange(
          checked ? defaultManualFraming() : null,
          `${title} ${checked ? "enabled" : "disabled"}.`,
        );
      }),
    );
    if (!framing) {
      return wrapper;
    }
  }
  const fields = makeElement("div", { className: "manual-style-grid" });
  const targetField = makeElement("label", { className: "structured-field" });
  targetField.appendChild(makeElement("span", { text: "Target" }));
  const targetSelect = makeElement("select", { className: "structured-select" });
  for (const value of ["visible-objects", "whole-scene", "objects"]) {
    targetSelect.appendChild(new Option(titleCase(value.replaceAll("-", " ")), value));
  }
  targetSelect.value = current.target.type;
  targetSelect.addEventListener("change", () => {
    emit(
      {
        target: defaultManualFramingTarget(targetSelect.value, current.target),
      },
      `${title} target updated.`,
      {},
    );
  });
  targetField.appendChild(targetSelect);
  fields.appendChild(targetField);
  fields.appendChild(
    renderStructuredNumberInput(
      "Margin ratio",
      current.marginRatio,
      { min: "0", step: "0.01" },
      (value) => emit({ marginRatio: value }, `${title} margin updated.`),
    ),
  );
  if (current.target.type === "objects") {
    fields.appendChild(
      renderStructuredTextInput("Object IDs", current.target.objectIds.join(", "), (value) =>
        emit(
          {
            target: {
              type: "objects",
              objectIds: value
                .split(",")
                .map((item) => item.trim())
                .filter(Boolean),
            },
          },
          `${title} object IDs updated.`,
        ),
      ),
    );
  }
  wrapper.appendChild(fields);
  return wrapper;
}

function renderManualCountLabelEditor(tab, title, value, onChange) {
  let current = normalizeManualCountLabel(value);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeManualCountLabel({ ...current, ...patch });
    onChange(current, status, options);
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: title }));
  const controls = makeElement("div", { className: "manual-style-count-label-editor" });
  const modeField = makeElement("label", { className: "structured-field" });
  modeField.appendChild(makeElement("span", { text: "Mode" }));
  const modeSelect = makeElement("select", { className: "structured-select" });
  for (const value of ["always", "only-multiple"]) {
    modeSelect.appendChild(new Option(titleCase(value.replaceAll("-", " ")), value));
  }
  modeSelect.value = current.mode;
  modeSelect.addEventListener("change", () => {
    emit({ mode: modeSelect.value }, `${title} mode updated.`);
  });
  modeField.appendChild(modeSelect);
  controls.appendChild(modeField);
  controls.appendChild(
    renderManualTextStyleEditor(tab, current.style, (style, status, options) =>
      emit({ style }, status, options),
    ),
  );
  controls.appendChild(
    renderManualTextPlacementEditor(current.placement, (placement, status, options) =>
      emit({ placement }, status, options),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderManualTextStyleEditor(tab, style, onChange, editorOptions = {}) {
  let current = normalizeManualTextStyle(style);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeManualTextStyle({ ...current, ...patch });
    onChange(current, status, options);
  };
  const emitFont = (patch, status, options = { rerender: false }) => {
    emit({ font: { ...current.font, ...patch } }, status, options);
  };
  const group = makeElement("div", { className: "manual-style-inline-section manual-text-style-editor" });
  group.appendChild(makeElement("h4", { text: "Text style" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualRgbaColorEditor(tab, "Text", current.color, (color, status, options) =>
      emit({ color }, status, options),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      editorOptions.fontSizeLabel || "Font size px",
      current.fontSizePx,
      {
        min: editorOptions.fontSizeMin || "1",
        step: editorOptions.fontSizeStep || "1",
      },
      (value) => emit({ fontSizePx: value }, "Font size updated."),
    ),
  );
  const typeField = makeElement("label", { className: "structured-field" });
  typeField.appendChild(makeElement("span", { text: "Font type" }));
  const typeSelect = makeElement("select", { className: "structured-select" });
  for (const value of ["default", "system", "file"]) {
    typeSelect.appendChild(new Option(titleCase(value), value));
  }
  typeSelect.value = current.font.type;
  typeSelect.addEventListener("change", () => {
    emit(
      { font: defaultManualFont(typeSelect.value, current.font) },
      "Font type updated.",
    );
  });
  typeField.appendChild(typeSelect);
  controls.appendChild(typeField);
  if (current.font.type === "system") {
    controls.appendChild(
      renderStructuredTextInput("Family", current.font.family, (value) =>
        emitFont({ family: value }, "Font family updated."),
      ),
    );
    controls.appendChild(
      renderStructuredTextInput("Fallbacks", current.font.fallbacks.join(", "), (value) =>
        emitFont(
          {
            fallbacks: value
              .split(",")
              .map((item) => item.trim())
              .filter(Boolean),
          },
          "Font fallbacks updated.",
        ),
      ),
    );
    controls.appendChild(renderManualEnumSelect("Weight", ["normal", "bold"], current.font.weight, (value) =>
      emitFont({ weight: value }, "Font weight updated."),
    ));
    controls.appendChild(renderManualEnumSelect("Slant", ["roman", "italic", "oblique"], current.font.slant, (value) =>
      emitFont({ slant: value }, "Font slant updated."),
    ));
  } else if (current.font.type === "file") {
    controls.appendChild(
      renderStructuredTextInput("Path", current.font.path, (value) =>
        emitFont({ path: value }, "Font path updated."),
      ),
    );
  }
  group.appendChild(controls);
  return group;
}

function renderManualTextPlacementEditor(placement, onChange, editorOptions = {}) {
  let current = normalizeManualTextPlacement(placement);
  const emit = (patch, status) => {
    current = normalizeManualTextPlacement({ ...current, ...patch });
    onChange(current, status, { rerender: false });
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Placement" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(renderManualEnumSelect(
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
    current.anchor,
    (value) => emit({ anchor: value }, "Text anchor updated."),
  ));
  controls.appendChild(
    renderStructuredNumberInput(
      editorOptions.offsetXLabel || "Offset X px",
      current.offsetXPx,
      { step: editorOptions.offsetStep || "1" },
      (value) => emit({ offsetXPx: value }, "Text X offset updated."),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      editorOptions.offsetYLabel || "Offset Y px",
      current.offsetYPx,
      { step: editorOptions.offsetStep || "1" },
      (value) => emit({ offsetYPx: value }, "Text Y offset updated."),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderManualPixelPaddingEditor(title, padding, onChange) {
  const normalized = normalizeManualPixelPadding(padding);
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: title }));
  group.appendChild(renderManualPixelPaddingControls(title, normalized, onChange));
  return group;
}

function renderManualPixelPaddingControls(title, padding, onChange) {
  let current = normalizeManualPixelPadding(padding);
  const emit = (patch) => {
    current = normalizeManualPixelPadding({ ...current, ...patch });
    onChange(current, `${title} updated.`, { rerender: false });
  };
  const controls = makeElement("div", { className: "manual-style-padding-row" });
  for (const [label, key] of [
    ["Top", "topPx"],
    ["Right", "rightPx"],
    ["Bottom", "bottomPx"],
    ["Left", "leftPx"],
  ]) {
    controls.appendChild(
      renderStructuredNumberInput(
        `${label} px`,
        current[key],
        { min: "0", step: "1" },
        (value) => emit({ [key]: value }),
      ),
    );
  }
  return controls;
}

function renderManualEmphasisEditor(tab, emphasis, onChange) {
  let current = normalizeManualEmphasis(emphasis);
  const apply = (next, status, options = {}) => {
    current = normalizeManualEmphasis(next);
    onChange(current, status, options);
  };
  const emit = (patch, status, options = { rerender: false }) => {
    apply({ ...current, ...patch }, status, options);
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Emphasis" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualEnumSelect(
      "Type",
      ["normal", "faded", "transparent", "invisible"],
      current.type,
      (value) => apply(defaultManualEmphasis(value, current), "Emphasis updated."),
    ),
  );
  if (current.type === "faded") {
    controls.appendChild(
      renderManualRgbColorEditor("Target color", current.targetColor, (color, status, options) =>
        emit({ targetColor: color }, status, options),
      ),
    );
    controls.appendChild(
      renderStructuredNumberInput(
        "Coefficient",
        current.coefficient,
        { min: "0", max: "1", step: "0.05" },
        (value) => emit({ coefficient: value }, "Fade coefficient updated."),
      ),
    );
  } else if (current.type === "transparent") {
    controls.appendChild(
      renderSceneOpacityEditor(tab, current.opacity, (opacity) =>
        emit({ opacity }, "Transparency updated."),
      ),
    );
  }
  group.appendChild(controls);
  return group;
}

function renderStructuredTextInput(label, value, onInput) {
  const field = makeElement("label", { className: "structured-field" });
  field.appendChild(makeElement("span", { text: label }));
  const input = makeElement("input", { className: "structured-input" });
  input.type = "text";
  input.value = value || "";
  input.addEventListener("input", () => onInput(input.value));
  field.appendChild(input);
  return field;
}

function renderStructuredTextarea(label, value, onInput) {
  const field = makeElement("label", { className: "structured-field" });
  field.appendChild(makeElement("span", { text: label }));
  const input = makeElement("textarea", {
    className: "structured-input structured-textarea",
  });
  input.value = value || "";
  input.addEventListener("input", () => onInput(input.value));
  field.appendChild(input);
  return field;
}

function setupLightingPresetLightDragSource(element, tab, index) {
  element.draggable = true;
  element.addEventListener("dragstart", (event) => {
    const row = element.closest(".lighting-preset-light-editor");
    if (row) {
      const rect = row.getBoundingClientRect();
      event.dataTransfer.setDragImage(
        row,
        event.clientX - rect.left,
        event.clientY - rect.top,
      );
    }
    const payload = { tabId: tab.tabId, index };
    state.activeLightingPresetLightDrag = payload;
    event.dataTransfer.effectAllowed = "copyMove";
    event.dataTransfer.setData(
      lightingPresetLightDragMimeType,
      JSON.stringify(payload),
    );
    row?.classList.add("dragging");
  });
  element.addEventListener("dragend", () => {
    element.closest(".lighting-preset-light-editor")?.classList.remove("dragging");
    state.activeLightingPresetLightDrag = null;
  });
}

function lightingPresetLightDropMode(event, tab) {
  if (!eventHasLightingPresetLightDrag(event)) {
    return null;
  }
  const payload = lightingPresetLightDropPayload(event);
  return payload?.tabId === tab.tabId ? "move" : "rejected";
}

function eventHasLightingPresetLightDrag(event) {
  return (
    Boolean(state.activeLightingPresetLightDrag) ||
    Array.from(event.dataTransfer?.types || []).includes(lightingPresetLightDragMimeType)
  );
}

function lightingPresetLightDropPayload(event) {
  const raw = event.dataTransfer?.getData(lightingPresetLightDragMimeType);
  if (!raw) {
    return state.activeLightingPresetLightDrag;
  }
  try {
    return JSON.parse(raw);
  } catch (_error) {
    return null;
  }
}

function moveLightingPresetLight(lights, fromIndex, toIndex) {
  const next = cloneLightingPresetLights(lights);
  if (fromIndex < 0 || fromIndex >= next.length) {
    return next;
  }
  const [item] = next.splice(fromIndex, 1);
  const target = fromIndex < toIndex ? toIndex - 1 : toIndex;
  next.splice(Math.max(0, Math.min(target, next.length)), 0, item);
  return next;
}

function copyLightingPresetLight(lights, fromIndex, targetIndex) {
  const next = cloneLightingPresetLights(lights);
  if (fromIndex < 0 || fromIndex >= next.length) {
    return next;
  }
  const item = JSON.parse(JSON.stringify(next[fromIndex]));
  next.splice(Math.max(0, Math.min(targetIndex, next.length)), 0, item);
  return next;
}

export { copyLightingPresetLight, lightingPresetLightDropMode, lightingPresetLightDropPayload, manualRenderOutputWithLengthUnit, moveLightingPresetLight, rememberManualRenderOutputDraft, rememberedManualRenderOutputDraft, renderManualCountLabelEditor, renderManualEmphasisEditor, renderManualEnvironmentOverrideEditor, renderManualFramingEditor, renderManualPixelPaddingEditor, renderManualTextPlacementEditor, renderManualTextStyleEditor, renderStructuredTextInput, renderStructuredTextarea, setupLightingPresetLightDragSource };
