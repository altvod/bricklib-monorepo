import { makeElement, normalizeVideoCameraFramingDraft, normalizeVideoConnectionStyleDraft, normalizeVideoFrameRelativeImagePlacementDraft, normalizeVideoFrameRelativeTextPlacementDraft, normalizeVideoFrameRelativeTextStyleDraft, normalizeVideoImagePlacementDraft, normalizeVideoTargetSizeDraft, normalizeVideoTransitionAnimationDraft, renderManualEnumSelect, renderStructuredCheckbox, renderStructuredNumberInput } from "./foundation.js";
import { makeCompanionSection } from "./preview-controls.js";
import { renderManualTextPlacementEditor, renderManualTextStyleEditor, renderStructuredTextInput } from "./style-editor.js";
import { normalizeVideoBufferPopupDraft, normalizeVideoCameraDraft, normalizeVideoConnectionStylesDraft, normalizeVideoOverlayTextDraft, normalizeVideoSubassemblyRotationDraft, renderManualOptionalRgbaColorEditor } from "./values.js";
import { defaultVideoCameraFramingTransitionDraft, defaultVideoTargetSizeDraft, splitTagList } from "./video.js";

function renderVideoConnectionAnimationStylesEditor(tab, title, value, onChange) {
  let current = normalizeVideoConnectionStylesDraft(value);
  const emit = (patch, status, options = {}) => {
    current = normalizeVideoConnectionStylesDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const section = makeCompanionSection(title);
  const editor = makeElement("div", {
    className: "manual-style-block-editor video-animation-connections-editor",
  });
  for (const [key, label] of [
    ["direct", "Direct"],
    ["enacted", "Enacted"],
  ]) {
    editor.appendChild(
      renderVideoConnectionAnimationStyleEditor(
        `${label} connection`,
        current[key],
        (connection, status, options) =>
          emit({ [key]: connection }, status, options),
      ),
    );
  }
  section.appendChild(editor);
  return section;
}

function renderVideoSubassemblyRotationStyleEditor(value, onChange) {
  let current = normalizeVideoSubassemblyRotationDraft(value);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeVideoSubassemblyRotationDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const section = makeCompanionSection("Subassembly rotation");
  const editor = makeElement("div", {
    className: "manual-style-block-editor video-subassembly-rotation-editor",
  });
  editor.appendChild(
    renderVideoConnectionAnimationStyleEditor(
      "Rotation",
      current,
      (rotation, status, options) => emit(rotation, status, options),
    ),
  );
  editor.appendChild(
    renderStructuredNumberInput(
      "Pause after rotation (seconds)",
      current.pauseSeconds,
      { min: "0", step: "0.01" },
      (pauseSeconds) =>
        emit(
          { pauseSeconds },
          "Subassembly rotation pause updated.",
          { rerender: false },
        ),
    ),
  );
  section.appendChild(editor);
  return section;
}

function renderVideoConnectionAnimationStyleEditor(title, value, onChange) {
  let current = normalizeVideoConnectionStyleDraft(value);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeVideoConnectionStyleDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const emitTiming = (patch, status, options = { rerender: false }) => {
    emit({ timing: { ...current.timing, ...patch } }, status, options);
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: title }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualEnumSelect(
      "Motion",
      ["static", "animated"],
      current.motion,
      (value) =>
        emit({ motion: value }, `${title} motion updated.`),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Duration seconds",
      current.timing.durationSeconds,
      { min: "0", step: "0.01" },
      (value) =>
        emitTiming({ durationSeconds: value }, `${title} duration updated.`),
    ),
  );
  controls.appendChild(
    renderManualEnumSelect(
      "Easing",
      ["linear", "ease-in", "ease-out", "ease-in-out"],
      current.timing.easing,
      (value) =>
        emitTiming({ easing: value }, `${title} easing updated.`),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderVideoTransitionAnimationEditor(title, animation, onChange) {
  let current = normalizeVideoTransitionAnimationDraft(animation);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeVideoTransitionAnimationDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const emitTiming = (patch, status, options = { rerender: false }) => {
    emit({ timing: { ...current.timing, ...patch } }, status, options);
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: title }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualEnumSelect(
      "Enter",
      ["cut", "dissolve", "fade", "slide"],
      current.enter,
      (value) =>
        emit({ enter: value }, `${title} enter transition updated.`),
    ),
  );
  controls.appendChild(
    renderManualEnumSelect(
      "Exit",
      ["cut", "dissolve", "fade", "slide"],
      current.exit,
      (value) =>
        emit({ exit: value }, `${title} exit transition updated.`),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Slide distance (% of short edge)",
      current.slideDistancePercent,
      { min: "0", step: "0.01" },
      (value) =>
        emit(
          { slideDistancePercent: value },
          `${title} slide distance updated.`,
        ),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Duration seconds",
      current.timing.durationSeconds,
      { min: "0", step: "0.01" },
      (value) =>
        emitTiming({ durationSeconds: value }, `${title} duration updated.`),
    ),
  );
  controls.appendChild(
    renderManualEnumSelect(
      "Easing",
      ["linear", "ease-in", "ease-out", "ease-in-out"],
      current.timing.easing,
      (value) =>
        emitTiming({ easing: value }, `${title} easing updated.`),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderVideoBufferPopupStyleEditor(tab, value, onChange) {
  let current = normalizeVideoBufferPopupDraft(value);
  const emit = (patch, status, options = {}) => {
    current = normalizeVideoBufferPopupDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const section = makeCompanionSection("Buffer popup");
  const editor = makeElement("div", {
    className: "manual-style-block-editor video-buffer-popup-editor",
  });
  editor.appendChild(
    renderStructuredNumberInput(
      "Maximum frame ratio",
      current.maxFrameRatio,
      { min: "0.01", max: "1", step: "0.01" },
      (maxFrameRatio) =>
        emit(
          { maxFrameRatio },
          "Buffer popup maximum frame ratio updated.",
          { rerender: false },
        ),
    ),
  );
  editor.appendChild(
    renderVideoFrameRelativeImagePlacementEditor(current.placement, (placement, status, options) =>
      emit({ placement }, status, options),
    ),
  );
  editor.appendChild(
    renderVideoTransitionAnimationEditor("Popup animation", current.animation, (animation, status, options) =>
      emit({ animation }, status, options),
    ),
  );
  editor.appendChild(
    renderManualOptionalRgbaColorEditor(tab, "Popup background", current.background, (background, status, options) =>
      emit({ background }, status, options),
    ),
  );
  section.appendChild(editor);
  return section;
}

function renderVideoFrameRelativeTextStyleEditor(tab, value, onChange) {
  const normalized = normalizeVideoFrameRelativeTextStyleDraft(value);
  return renderManualTextStyleEditor(
    tab,
    {
      color: normalized.color,
      fontSizePx: normalized.fontSizePercent,
      font: normalized.font,
    },
    (style, status, options) =>
      onChange(
        normalizeVideoFrameRelativeTextStyleDraft({
          color: style.color,
          fontSizePercent: style.fontSizePx,
          font: style.font,
        }),
        status,
        options,
      ),
    {
      fontSizeLabel: "Font size (% of short edge)",
      fontSizeMin: "0.01",
      fontSizeStep: "0.01",
    },
  );
}

function renderVideoFrameRelativeTextPlacementEditor(value, onChange) {
  const normalized = normalizeVideoFrameRelativeTextPlacementDraft(value);
  return renderManualTextPlacementEditor(
    {
      anchor: normalized.anchor,
      offsetXPx: normalized.offsetXPercent,
      offsetYPx: normalized.offsetYPercent,
    },
    (placement, status, options) =>
      onChange(
        normalizeVideoFrameRelativeTextPlacementDraft({
          anchor: placement.anchor,
          offsetXPercent: placement.offsetXPx,
          offsetYPercent: placement.offsetYPx,
        }),
        status,
        options,
      ),
    {
      offsetXLabel: "Offset X (% of short edge)",
      offsetYLabel: "Offset Y (% of short edge)",
      offsetStep: "0.01",
    },
  );
}

function renderVideoOverlayTextStyleEditor(tab, value, onChange) {
  let current = normalizeVideoOverlayTextDraft(value);
  const emit = (patch, status, options = {}) => {
    current = normalizeVideoOverlayTextDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const section = makeCompanionSection("Overlay text");
  const editor = makeElement("div", {
    className: "manual-style-block-editor video-overlay-text-editor",
  });
  editor.appendChild(
    renderStructuredNumberInput(
      "Visible duration seconds",
      current.durationSeconds,
      { min: "0", step: "0.01" },
      (durationSeconds) =>
        emit(
          { durationSeconds },
          "Overlay text visible duration updated.",
          { rerender: false },
        ),
    ),
  );
  editor.appendChild(
    renderVideoFrameRelativeTextStyleEditor(tab, current.style, (style, status, options) =>
      emit({ style }, status, options),
    ),
  );
  editor.appendChild(
    renderVideoFrameRelativeTextPlacementEditor(current.placement, (placement, status, options) =>
      emit({ placement }, status, options),
    ),
  );
  editor.appendChild(
    renderVideoTransitionAnimationEditor("Text animation", current.animation, (animation, status, options) =>
      emit({ animation }, status, options),
    ),
  );
  section.appendChild(editor);
  return section;
}

function renderVideoCameraAnimationStyleEditor(tab, value, onChange) {
  let current = normalizeVideoCameraDraft(value);
  const emit = (patch, status, options = {}) => {
    current = normalizeVideoCameraDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const emitTiming = (patch, status, options = { rerender: false }) => {
    emit({ timing: { ...current.timing, ...patch } }, status, options);
  };
  const section = makeCompanionSection("Camera");
  const editor = makeElement("div", {
    className: "structured-editor-controls video-camera-animation-editor",
  });
  editor.appendChild(
    renderManualEnumSelect(
      "Transition",
      ["cut", "dissolve", "reposition"],
      current.mode,
      (value) => emit({ mode: value }, "Camera mode updated."),
    ),
  );
  editor.appendChild(
    renderStructuredNumberInput(
      "Duration seconds",
      current.timing.durationSeconds,
      { min: "0", step: "0.01" },
      (value) =>
        emitTiming({ durationSeconds: value }, "Camera duration updated."),
    ),
  );
  editor.appendChild(
    renderManualEnumSelect(
      "Easing",
      ["linear", "ease-in", "ease-out", "ease-in-out"],
      current.timing.easing,
      (value) =>
        emitTiming({ easing: value }, "Camera easing updated."),
    ),
  );
  editor.appendChild(
    renderVideoCameraFramingStyleEditor(current.framing, (framing, status, options) =>
      emit({ framing }, status, options),
    ),
  );
  section.appendChild(editor);
  return section;
}

function renderVideoCameraFramingStyleEditor(value, onChange) {
  let current = normalizeVideoCameraFramingDraft(value);
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeVideoCameraFramingDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const emitTransition = (patch, status, options = { rerender: false }) => {
    emit({ transition: { ...current.transition, ...patch } }, status, options);
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Framing" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualEnumSelect(
      "Mode",
      ["dynamic-step", "static-step", "key-step"],
      current.mode,
      (value) =>
        emit({ mode: value }, "Camera framing mode updated.", {}),
    ),
  );
  if (current.mode === "key-step") {
    controls.appendChild(
      renderStructuredTextInput(
        "Key tags",
        current.keyTags.join(", "),
        (value) =>
          emit({ keyTags: splitTagList(value) }, "Camera framing key tags updated."),
      ),
    );
  }
  controls.appendChild(
    renderStructuredNumberInput(
      "Margin ratio",
      current.marginRatio,
      { min: "0", step: "0.01" },
      (value) =>
        emit({ marginRatio: value }, "Camera framing margin updated."),
    ),
  );
  controls.appendChild(
    renderStructuredCheckbox(
      "Include motion extents",
      current.includeMotionExtents,
      (value) =>
        emit(
          { includeMotionExtents: value },
          "Camera framing motion extents updated.",
        ),
    ),
  );
  controls.appendChild(
    renderManualEnumSelect(
      "Transition",
      ["cut", "linear"],
      current.transition.mode,
      (value) =>
        emit(
          {
            transition: defaultVideoCameraFramingTransitionDraft(value, current.transition),
          },
          "Camera framing transition updated.",
          {},
        ),
    ),
  );
  if (current.transition.mode === "linear") {
    controls.appendChild(
      renderStructuredNumberInput(
        "Duration seconds",
        current.transition.durationSeconds,
        { min: "0", step: "0.01" },
        (value) =>
          emitTransition(
            { durationSeconds: value },
            "Camera framing transition duration updated.",
          ),
      ),
    );
    controls.appendChild(
      renderStructuredNumberInput(
        "Lead seconds",
        current.transition.leadSeconds,
        { min: "0", step: "0.01" },
        (value) =>
          emitTransition(
            { leadSeconds: value },
            "Camera framing transition lead updated.",
          ),
      ),
    );
  }
  group.appendChild(controls);
  return group;
}

function renderVideoImagePlacementEditor(placement, onChange) {
  let current = normalizeVideoImagePlacementDraft(placement);
  const emit = (patch, status) => {
    current = normalizeVideoImagePlacementDraft({ ...current, ...patch });
    onChange(current, status, { rerender: false });
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Placement" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualEnumSelect(
      "Anchor",
      ["top-left", "top-right", "bottom-left", "bottom-right", "center"],
      current.anchor,
      (value) => emit({ anchor: value }, "Image anchor updated."),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Offset X px",
      current.offsetXPx,
      { step: "1" },
      (value) => emit({ offsetXPx: value }, "Image X offset updated."),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Offset Y px",
      current.offsetYPx,
      { step: "1" },
      (value) => emit({ offsetYPx: value }, "Image Y offset updated."),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderVideoFrameRelativeImagePlacementEditor(placement, onChange) {
  let current = normalizeVideoFrameRelativeImagePlacementDraft(placement);
  const emit = (patch, status) => {
    current = normalizeVideoFrameRelativeImagePlacementDraft({
      ...current,
      ...patch,
    });
    onChange(current, status, { rerender: false });
  };
  const group = makeElement("div", { className: "manual-style-inline-section" });
  group.appendChild(makeElement("h4", { text: "Placement" }));
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderManualEnumSelect(
      "Anchor",
      ["top-left", "top-right", "bottom-left", "bottom-right", "center"],
      current.anchor,
      (value) => emit({ anchor: value }, "Image anchor updated."),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Offset X (% of short edge)",
      current.offsetXPercent,
      { step: "0.01" },
      (value) => emit({ offsetXPercent: value }, "Image X offset updated."),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Offset Y (% of short edge)",
      current.offsetYPercent,
      { step: "0.01" },
      (value) => emit({ offsetYPercent: value }, "Image Y offset updated."),
    ),
  );
  group.appendChild(controls);
  return group;
}

function renderVideoTargetSizeEditor(value, onChange) {
  let current = value ? normalizeVideoTargetSizeDraft(value) : null;
  const emit = (patch, status, options = { rerender: false }) => {
    current = normalizeVideoTargetSizeDraft({ ...current, ...patch });
    onChange(current, status, options);
  };
  const group = makeElement("div", { className: "manual-style-optional-section" });
  group.appendChild(
    renderStructuredCheckbox("Target size", Boolean(current), (checked) =>
      onChange(
        checked ? defaultVideoTargetSizeDraft() : null,
        `Target size ${checked ? "enabled" : "disabled"}.`,
      ),
    ),
  );
  if (!current) {
    return group;
  }
  const controls = makeElement("div", { className: "manual-style-grid" });
  controls.appendChild(
    renderStructuredNumberInput(
      "Width px",
      current.widthPx,
      { min: "1", step: "1" },
      (value) => emit({ widthPx: value }, "Target width updated."),
    ),
  );
  controls.appendChild(
    renderStructuredNumberInput(
      "Height px",
      current.heightPx,
      { min: "1", step: "1" },
      (value) => emit({ heightPx: value }, "Target height updated."),
    ),
  );
  group.appendChild(controls);
  return group;
}

export { renderVideoBufferPopupStyleEditor, renderVideoCameraAnimationStyleEditor, renderVideoConnectionAnimationStylesEditor, renderVideoImagePlacementEditor, renderVideoOverlayTextStyleEditor, renderVideoSubassemblyRotationStyleEditor, renderVideoTargetSizeEditor };
