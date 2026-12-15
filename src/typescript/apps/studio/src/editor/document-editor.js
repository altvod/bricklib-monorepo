import { createIcon } from "../icons.ts";
import { saveEditorWorkspace } from "../browser.js";
import { cloneDocumentDraft, copyDocumentLayer, copyDocumentSection, defaultDocumentImageLayer, defaultDocumentSection, defaultDocumentTextLayer, documentDraft, documentLayerDropAccepted, documentLayerDropPayload, documentLayerExpanded, documentLayerSummary, documentSections, documentSourceObject, ensureNestedPath, manualBufferAt, manualRepetitionAt, moveArrayItem, normalizeDocumentDistance, normalizeDocumentDraft, renderManualComplexFrameEditor, renderManualComplexOverlayEditor, renderManualInlineSection, renderManualOptionalRenderOutputEditor, renderManualRenderOutputEditor, setDocumentLayerExpanded, setupDocumentLayerDragSource, updateManualBufferAt, updateManualRepetitionAt } from "../document-editor.js";
import { defaultManualBufferLayout, defaultManualFramedTileLayout, makeElement, renderManualEnumSelect, renderStructuredCheckbox, renderStructuredNumberInput, titleCase } from "../foundation.js";
import { setNestedValue } from "../lighting.js";
import { defaultManualBufferPresentation } from "../models.js";
import { makeIconButton } from "../preview-controls.js";
import { state } from "../state.js";
import { renderManualCountLabelEditor, renderManualEnvironmentOverrideEditor, renderManualFramingEditor, renderManualPixelPaddingEditor, renderStructuredTextInput, renderStructuredTextarea } from "../style-editor.js";
import { captureEditorLeftScroll } from "../tags.js";
import { assetReferenceDetail, renderManualOptionalRgbaColorEditor, renderManualRgbaColorEditor } from "../values.js";
import { manualStyleDraft } from "../video.js";

export function createDocumentEditor({applyStructuredAssetDraft, makeCollapsibleCompanionSection, renderEditableAssetReference, renderEditor, renderManualAdditionSymbolEditor, renderManualRenderStyleSetEditor, updateManualStyleDraft}) {
  function renderDocumentLayerList(tab, layers, sectionIndex) {
    const box = makeElement("div", { className: "document-layer-list" });
    for (const [layerIndex, layer] of layers.entries()) {
      box.appendChild(renderDocumentLayerInsertZone(tab, sectionIndex, layerIndex));
      const layerType = (layer.type || "text") === "image" ? "image" : "text";
      const expanded = documentLayerExpanded(tab, sectionIndex, layerIndex);
      const row = makeElement("section", {
        className: `document-layer-item document-layer-item-${layerType} ${
          expanded ? "expanded" : "collapsed"
        }`,
      });
      setupDocumentLayerDropTarget(row, tab, sectionIndex, layerIndex);
      const header = makeElement("div", { className: "document-layer-item-header" });
      const handle = makeIconButton("drag-handle", "Drag layer to reorder");
      handle.classList.add("document-layer-drag-handle");
      setupDocumentLayerDragSource(handle, tab, sectionIndex, layerIndex);
      header.appendChild(handle);
      header.appendChild(makeElement("h4", { text: titleCase(layerType) }));
      header.appendChild(
        makeElement("span", {
          className: "document-layer-summary",
          text: documentLayerSummary(layer),
        }),
      );
      const toggle = makeIconButton(
        expanded ? "minus" : "plus",
        `${expanded ? "Collapse" : "Expand"} ${titleCase(layerType)} layer`,
      );
      toggle.classList.add("document-layer-toggle");
      toggle.addEventListener("click", () => {
        setDocumentLayerExpanded(tab, sectionIndex, layerIndex, !expanded);
        captureEditorLeftScroll(tab);
        renderEditor();
        saveEditorWorkspace();
      });
      header.appendChild(toggle);
      header.appendChild(renderDocumentLayerDeleteButton(tab, sectionIndex, layerIndex));
      row.appendChild(header);
      if (!expanded) {
        box.appendChild(row);
        continue;
      }
      const content = makeElement("div", {
        className: `document-layer-content document-layer-content-${layerType}`,
      });
      if ((layer.type || "text") === "image") {
        const sourceBox = makeElement("div", {
          className: "document-layer-subbox document-layer-source-subbox",
        });
        sourceBox.appendChild(makeElement("h4", { text: "Source" }));
        sourceBox.appendChild(
          renderStructuredTextInput("Path", layer.path || "", (value) =>
            updateDocumentLayer(
              tab,
              sectionIndex,
              layerIndex,
              (nextLayer) => {
                nextLayer.path = value;
              },
              "Image layer path updated.",
              { rerender: false },
            ),
          ),
        );
        sourceBox.appendChild(
          renderDocumentSectionEnumField(
            tab,
            sectionIndex,
            ["layers", layerIndex, "image_scaling", "mode"],
            "Scaling",
            ["fit", "actual-size"],
            layer.image_scaling?.mode || "fit",
          ),
        );
        content.appendChild(sourceBox);
        content.appendChild(renderDocumentImageLayerBoxEditor(tab, sectionIndex, layerIndex, layer));
      } else {
        const textBox = makeElement("div", {
          className: "document-layer-subbox document-layer-text-subbox",
        });
        textBox.appendChild(makeElement("h4", { text: "Content" }));
        textBox.appendChild(
          renderStructuredTextarea("Text", layer.text || "", (value) =>
            updateDocumentLayer(
              tab,
              sectionIndex,
              layerIndex,
              (nextLayer) => {
                nextLayer.text = value;
              },
              "Text layer updated.",
              { rerender: false },
            ),
          ),
        );
        content.appendChild(textBox);
        content.appendChild(renderDocumentTextLayerStyleEditor(tab, sectionIndex, layerIndex, layer));
        content.appendChild(renderDocumentTextLayerPlacementEditor(tab, sectionIndex, layerIndex, layer));
      }
      row.appendChild(content);
      box.appendChild(row);
    }
    const actions = makeElement("div", { className: "transformation-step-add-actions" });
    setupDocumentLayerDropTarget(actions, tab, sectionIndex, layers.length, {
      internalDropBehavior: "copy",
    });
    actions.appendChild(renderDocumentLayerAddButton(tab, sectionIndex, "text", "Add text"));
    actions.appendChild(renderDocumentLayerAddButton(tab, sectionIndex, "image", "Add image"));
    box.appendChild(actions);
    return box;
  }

  function renderDocumentImageLayerBoxEditor(tab, sectionIndex, layerIndex, layer) {
    const box = makeElement("div", {
      className: "document-layer-subbox document-layer-image-box-subbox",
    });
    box.appendChild(makeElement("h4", { text: "Box" }));
    const controls = makeElement("div", { className: "document-layout-grid" });
    for (const [field, label] of [
      ["x", "X"],
      ["y", "Y"],
      ["width", "Width"],
      ["height", "Height"],
    ]) {
      controls.appendChild(
        renderDocumentDistanceField(
          tab,
          sectionIndex,
          ["layers", layerIndex, "box", field],
          label,
          layer.box?.[field],
        ),
      );
    }
    controls.appendChild(
      renderStructuredNumberInput(
        "Opacity",
        layer.opacity ?? 1,
        { min: "0", max: "1", step: "0.05" },
        (value) =>
          updateDocumentLayer(
            tab,
            sectionIndex,
            layerIndex,
            (nextLayer) => {
              nextLayer.opacity = value;
            },
            "Image layer opacity updated.",
            { rerender: false },
          ),
      ),
    );
    controls.appendChild(
      renderStructuredCheckbox(
        "Require aspect match",
        Boolean(layer.require_aspect_match),
        (checked) =>
          updateDocumentLayer(
            tab,
            sectionIndex,
            layerIndex,
            (nextLayer) => {
              nextLayer.require_aspect_match = checked;
            },
            "Image layer aspect matching updated.",
            { rerender: false },
          ),
      ),
    );
    box.appendChild(controls);
    return box;
  }

  function renderDocumentTextLayerPlacementEditor(tab, sectionIndex, layerIndex, layer) {
    const placement = layer.placement || {};
    const box = makeElement("div", {
      className: "document-layer-subbox document-layer-placement-subbox",
    });
    box.appendChild(makeElement("h4", { text: "Placement" }));
    const controls = makeElement("div", { className: "manual-style-grid" });
    controls.appendChild(
      renderDocumentSectionEnumField(
        tab,
        sectionIndex,
        ["layers", layerIndex, "placement", "anchor"],
        "Anchor",
        ["top-left", "top-center", "top-right", "center-left", "center", "center-right", "bottom-left", "bottom-center", "bottom-right"],
        placement.anchor || "center",
      ),
    );
    controls.appendChild(renderDocumentDistanceField(tab, sectionIndex, ["layers", layerIndex, "placement", "offset", "x"], "Offset X", placement.offset?.x));
    controls.appendChild(renderDocumentDistanceField(tab, sectionIndex, ["layers", layerIndex, "placement", "offset", "y"], "Offset Y", placement.offset?.y));
    controls.appendChild(renderDocumentDistanceField(tab, sectionIndex, ["layers", layerIndex, "placement", "box", "width"], "Box width", placement.box?.width));
    controls.appendChild(renderDocumentDistanceField(tab, sectionIndex, ["layers", layerIndex, "placement", "box", "height"], "Box height", placement.box?.height));
    controls.appendChild(
      renderDocumentSectionEnumField(
        tab,
        sectionIndex,
        ["layers", layerIndex, "placement", "text_alignment", "horizontal"],
        "Text align X",
        ["left", "center", "right"],
        placement.text_alignment?.horizontal || "center",
      ),
    );
    controls.appendChild(
      renderDocumentSectionEnumField(
        tab,
        sectionIndex,
        ["layers", layerIndex, "placement", "text_alignment", "vertical"],
        "Text align Y",
        ["top", "middle", "bottom"],
        placement.text_alignment?.vertical || "middle",
      ),
    );
    box.appendChild(controls);
    return box;
  }

  function renderDocumentTextLayerStyleEditor(tab, sectionIndex, layerIndex, layer) {
    const style = layer.style || {};
    const box = makeElement("div", {
      className: "document-layer-subbox document-layer-style-subbox",
    });
    box.appendChild(makeElement("h4", { text: "Style" }));
    const controls = makeElement("div", { className: "manual-style-grid" });
    controls.appendChild(
      renderManualRgbaColorEditor(null, "Text", style.color || "#202020FF", (color, status, options) =>
        updateDocumentLayer(
          tab,
          sectionIndex,
          layerIndex,
          (nextLayer) => {
            nextLayer.style ||= {};
            nextLayer.style.color = color;
          },
          status,
          options,
        ),
      ),
    );
    controls.appendChild(
      renderStructuredNumberInput("Font size pt", style.font_size_pt || "12", { min: "1", step: "1" }, (value) =>
        updateDocumentLayer(
          tab,
          sectionIndex,
          layerIndex,
          (nextLayer) => {
            nextLayer.style ||= {};
            nextLayer.style.font_size_pt = value;
          },
          "Text font size updated.",
          { rerender: false },
        ),
      ),
    );
    box.appendChild(controls);
    return box;
  }

  function renderDocumentLayerDeleteButton(tab, sectionIndex, layerIndex) {
    const button = makeIconButton("trash", "Delete layer");
    button.addEventListener("click", () =>
      updateDocumentSection(
        tab,
        sectionIndex,
        (nextSection) => {
          nextSection.layers.splice(layerIndex, 1);
        },
        "Layer deleted.",
      ),
    );
    return button;
  }

  function renderDocumentLayerAddButton(tab, sectionIndex, type, label) {
    const button = makeElement("button", { className: "transformation-add-button", text: label });
    button.type = "button";
    button.prepend(createIcon(type === "text" ? "pencil" : "file", "transformation-add-button-icon"));
    button.addEventListener("click", () =>
      updateDocumentSection(
        tab,
        sectionIndex,
        (nextSection) => {
          nextSection.layers ||= [];
          nextSection.layers.push(
            type === "text" ? defaultDocumentTextLayer() : defaultDocumentImageLayer(),
          );
        },
        "Layer added.",
      ),
    );
    return button;
  }

  function renderDocumentLayerInsertZone(tab, sectionIndex, layerIndex) {
    const zone = makeElement("div", {
      className: "document-layer-insert-zone",
    });
    setupDocumentLayerDropTarget(zone, tab, sectionIndex, layerIndex);
    return zone;
  }

  function setupDocumentLayerDropTarget(
    element,
    tab,
    sectionIndex,
    targetLayerIndex,
    options = {},
  ) {
    const leaveTarget = () => element.classList.remove("document-layer-drag-over");
    const internalDropBehavior = options.internalDropBehavior || "move";
    element.addEventListener("dragenter", (event) => {
      if (!documentLayerDropAccepted(event, tab, sectionIndex)) {
        return;
      }
      element.classList.add("document-layer-drag-over");
    });
    element.addEventListener("dragover", (event) => {
      if (!documentLayerDropAccepted(event, tab, sectionIndex)) {
        return;
      }
      event.preventDefault();
      event.dataTransfer.dropEffect =
        internalDropBehavior === "copy" ? "copy" : "move";
      element.classList.add("document-layer-drag-over");
    });
    element.addEventListener("dragleave", (event) => {
      if (!element.contains(event.relatedTarget)) {
        leaveTarget();
      }
    });
    element.addEventListener("drop", (event) => {
      if (!documentLayerDropAccepted(event, tab, sectionIndex)) {
        return;
      }
      event.preventDefault();
      leaveTarget();
      const payload = documentLayerDropPayload(event);
      if (
        !payload ||
        payload.tabId !== tab.tabId ||
        payload.sectionIndex !== sectionIndex
      ) {
        return;
      }
      if (internalDropBehavior === "copy") {
        const currentDraft = documentDraft(tab);
        const targetSection = documentSections(currentDraft)[sectionIndex];
        applyDocumentDraft(
          tab,
          copyDocumentLayer(
            currentDraft,
            sectionIndex,
            payload.layerIndex,
            targetSection?.layers?.length || targetLayerIndex,
          ),
          "Document layer copied.",
        );
        return;
      }
      updateDocumentSection(
        tab,
        sectionIndex,
        (nextSection) => {
          moveArrayItem(nextSection.layers, payload.layerIndex, targetLayerIndex);
        },
        "Document layer reordered.",
      );
    });
  }

  function renderDocumentSectionPageNumberingEditor(tab, section, index) {
    const pageNumbering = section.page_numbering || {};
    const wrapper = makeElement("div", {
      className: "manual-style-optional-section document-section-page-numbering-editor",
    });
    wrapper.appendChild(
      renderStructuredCheckbox("Page numbering", Boolean(pageNumbering.enabled), (checked) =>
        updateDocumentSection(
          tab,
          index,
          (nextSection) => {
            nextSection.page_numbering ||= {};
            nextSection.page_numbering.enabled = checked;
          },
          `Page numbering ${checked ? "enabled" : "disabled"}.`,
        ),
      ),
    );
    if (!pageNumbering.enabled) {
      return wrapper;
    }
    const group = makeElement("div", { className: "manual-style-inline-section" });
    const controls = makeElement("div", { className: "document-layout-grid" });
    controls.appendChild(renderDocumentSectionEnumField(tab, index, ["page_numbering", "visibility", "mode"], "Visibility", ["none", "odd", "even", "all"], pageNumbering.visibility?.mode || "all"));
    controls.appendChild(renderDocumentSectionEnumField(tab, index, ["page_numbering", "style"], "Style", ["arabic", "roman-lower", "roman-upper", "alpha"], pageNumbering.style || "arabic"));
    controls.appendChild(renderDocumentSectionEnumField(tab, index, ["page_numbering", "continuity"], "Continuity", ["continuous", "independent"], pageNumbering.continuity || "continuous"));
    controls.appendChild(renderDocumentTextField(tab, index, ["page_numbering", "template"], "Template", pageNumbering.template || "{page}"));
    controls.appendChild(renderDocumentNumberField(tab, index, ["page_numbering", "first_value"], "First value", pageNumbering.first_value || 1, { min: "1", step: "1" }));
    group.appendChild(controls);
    wrapper.appendChild(group);
    return wrapper;
  }

  function renderDocumentSectionPaginationEditor(tab, section, index) {
    const stretch = section.pagination?.stretch || {};
    const wrapper = makeElement("div", {
      className: "manual-style-optional-section document-section-stretch-editor",
    });
    const row = makeElement("div", { className: "document-section-stretch-row" });
    row.appendChild(
      renderStructuredCheckbox("Stretch pagination", Boolean(stretch.enabled), (checked) =>
        updateDocumentSection(
          tab,
          index,
          (nextSection) => {
            nextSection.pagination ||= {};
            nextSection.pagination.stretch ||= {};
            nextSection.pagination.stretch.enabled = checked;
          },
          `Stretch pagination ${checked ? "enabled" : "disabled"}.`,
        ),
      ),
    );
    if (stretch.enabled) {
      row.appendChild(
        renderStructuredNumberInput("Weight", stretch.weight || 1, { min: "1", step: "1" }, (value) =>
          updateDocumentSection(
            tab,
            index,
            (nextSection) => {
              nextSection.pagination ||= {};
              nextSection.pagination.stretch ||= {};
              nextSection.pagination.stretch.weight = value;
            },
            "Stretch weight updated.",
            { rerender: false },
          ),
        ),
      );
    }
    wrapper.appendChild(row);
    return wrapper;
  }

  function renderDocumentTextField(tab, sectionIndex, path, label, value) {
    return renderStructuredTextInput(label, value || "", (nextValue) =>
      updateDocumentSectionPath(tab, sectionIndex, path, nextValue, `${label} updated.`, { rerender: false }),
    );
  }

  function renderDocumentNumberField(tab, sectionIndex, path, label, value, attributes) {
    return renderStructuredNumberInput(label, value, attributes, (nextValue) =>
      updateDocumentSectionPath(tab, sectionIndex, path, nextValue, `${label} updated.`, { rerender: false }),
    );
  }

  function renderDocumentDistanceField(tab, sectionIndex, path, label, value) {
    const distance = normalizeDocumentDistance(value);
    const field = makeElement("label", { className: "structured-field scene-distance-field" });
    field.appendChild(makeElement("span", { text: label }));
    const controls = makeElement("div", { className: "scene-distance-controls" });
    const input = makeElement("input", { className: "structured-input" });
    input.type = "number";
    input.step = "0.1";
    input.value = distance.value;
    input.addEventListener("input", () =>
      updateDocumentSectionPath(
        tab,
        sectionIndex,
        path,
        { value: input.value, unit: select.value },
        `${label} updated.`,
        { rerender: false },
      ),
    );
    const select = makeElement("select", { className: "structured-select" });
    for (const unit of ["millimeters", "meters"]) {
      select.appendChild(new Option(unit === "millimeters" ? "mm" : "m", unit));
    }
    select.value = distance.unit;
    select.addEventListener("change", () =>
      updateDocumentSectionPath(
        tab,
        sectionIndex,
        path,
        { value: input.value, unit: select.value },
        `${label} unit updated.`,
        { rerender: false },
      ),
    );
    controls.appendChild(input);
    controls.appendChild(select);
    field.appendChild(controls);
    return field;
  }

  function renderDocumentSectionEnumField(tab, sectionIndex, path, label, values, currentValue) {
    return renderManualEnumSelect(label, values, currentValue, (value) =>
      updateDocumentSectionPath(tab, sectionIndex, path, value, `${label} updated.`),
    );
  }

  function renderDocumentSectionAddBox(tab, draft) {
    const box = makeElement("section", {
      className: "document-section-editor document-section-add-box",
    });
    const actions = makeElement("div", { className: "transformation-step-add-actions" });
    for (const [label, sectionType] of [
      ["Add manual", "manual"],
      ["Add gallery", "gallery"],
      ["Add layered page", "layered-page"],
      ["Add set inventory", "set-inventory"],
    ]) {
      const button = makeElement("button", { className: "transformation-add-button", text: label });
      button.type = "button";
      const icon = { manual: "manual", gallery: "assets", "layered-page": "page-format", "set-inventory": "set" }[sectionType];
      button.prepend(createIcon(icon, "transformation-add-button-icon"));
      button.addEventListener("click", () =>
        updateDocumentDraft(
          tab,
          (next) => {
            next.spec.sections.push(defaultDocumentSection(sectionType));
          },
          "Document section added.",
        ),
      );
      actions.appendChild(button);
    }
    box.appendChild(actions);
    setupDocumentSectionDropTarget(box, tab, draft, documentSections(draft).length, {
      internalDropBehavior: "copy",
    });
    return box;
  }

  function renderDocumentSectionInsertZone(tab, draft, index) {
    const zone = makeElement("div", {
      className: "document-section-insert-zone",
    });
    setupDocumentSectionDropTarget(zone, tab, draft, index);
    return zone;
  }

  function setupDocumentSectionDropTarget(element, tab, draft, targetIndex, options = {}) {
    const internalDropBehavior = options.internalDropBehavior || "move";
    element.addEventListener("dragover", (event) => {
      const drag = state.activeDocumentSectionDrag;
      if (!drag || drag.tabId !== tab.tabId) {
        return;
      }
      event.preventDefault();
      event.dataTransfer.dropEffect =
        internalDropBehavior === "copy" ? "copy" : "move";
      element.classList.add("document-section-drag-over");
    });
    element.addEventListener("dragleave", () => {
      element.classList.remove("document-section-drag-over");
    });
    element.addEventListener("drop", (event) => {
      const drag = state.activeDocumentSectionDrag;
      if (!drag || drag.tabId !== tab.tabId) {
        return;
      }
      event.preventDefault();
      element.classList.remove("document-section-drag-over");
      if (internalDropBehavior === "copy") {
        const currentDraft = documentDraft(tab);
        applyDocumentDraft(
          tab,
          copyDocumentSection(
            currentDraft,
            drag.index,
            documentSections(currentDraft).length,
          ),
          "Document section copied.",
        );
        return;
      }
      updateDocumentDraft(
        tab,
        (next) => {
          moveArrayItem(next.spec.sections, drag.index, targetIndex);
        },
        "Document section reordered.",
      );
    });
  }

  function updateDocumentSectionSourceField(tab, sectionIndex, key, value) {
    updateDocumentSection(
      tab,
      sectionIndex,
      (nextSection) => {
        nextSection.source[key] = value;
      },
      `${titleCase(key.replaceAll("_", " "))} updated.`,
      { rerender: false },
    );
  }

  function updateDocumentSectionPath(tab, sectionIndex, path, value, status, options = {}) {
    updateDocumentSection(
      tab,
      sectionIndex,
      (nextSection) => {
        ensureNestedPath(nextSection, path);
        setNestedValue(nextSection, path, value);
      },
      status,
      options,
    );
  }

  function updateDocumentLayer(tab, sectionIndex, layerIndex, updater, status, options = {}) {
    updateDocumentSection(
      tab,
      sectionIndex,
      (nextSection) => {
        nextSection.layers ||= [];
        updater(nextSection.layers[layerIndex]);
      },
      status,
      options,
    );
  }

  function updateDocumentSection(tab, sectionIndex, updater, status, options = {}) {
    updateDocumentDraft(
      tab,
      (next) => {
        updater(next.spec.sections[sectionIndex]);
      },
      status,
      options,
    );
  }

  function updateDocumentDraft(tab, updater, status, options = {}) {
    const next = cloneDocumentDraft(documentDraft(tab));
    updater(next);
    applyDocumentDraft(tab, next, status, options);
  }

  function applyDocumentDraft(tab, draft, status, options = {}) {
    const shouldRerender = options.rerender !== false;
    if (shouldRerender) {
      captureEditorLeftScroll(tab);
    }
    const normalized = normalizeDocumentDraft(draft);
    applyStructuredAssetDraft(
      tab,
      documentSourceObject(normalized),
      {
        description: normalized.description || null,
        sections: normalized.spec.sections,
        page_format: assetReferenceDetail(tab, "page-format", normalized.spec.page_format),
      },
      status,
      {
        ...options,
        rerender: shouldRerender,
        draftKey: "document",
        normalizedDraft: normalized,
      },
    );
  }

  function renderManualStyleEditor(tab) {
    const draft = manualStyleDraft(tab);
    const fragment = document.createDocumentFragment();
    fragment.appendChild(renderManualSubassemblyEditor(tab, draft));
    fragment.appendChild(renderManualBufferEditor(tab, draft));
    fragment.appendChild(
      renderManualBufferEditor(tab, draft, {
        path: "complex.buffer",
        sectionId: "manual-style:complex-buffer",
        title: "Complex buffer",
        statusPrefix: "Complex buffer",
      }),
    );
    fragment.appendChild(renderManualRepetitionEditor(tab, draft));
    fragment.appendChild(
      renderManualRepetitionEditor(tab, draft, {
        path: "complex.repetition",
        sectionId: "manual-style:complex-repetition",
        title: "Complex repetition",
        statusPrefix: "Complex repetition",
      }),
    );
    fragment.appendChild(renderManualComplexEditor(tab, draft));
    fragment.appendChild(renderManualRenderStyleSetEditor(tab, draft));
    return fragment;
  }

  function renderManualSubassemblyEditor(tab, draft) {
    const { section, body, expanded } = makeCollapsibleCompanionSection(
      tab,
      "manual-style:subassembly",
      "Subassembly",
      true,
    );
    if (!expanded) {
      return section;
    }
    const editor = makeElement("div", { className: "manual-style-block-editor" });
    const sceneEnvironmentRow = makeElement("div", {
      className: "manual-style-compact-grid",
    });
    sceneEnvironmentRow.appendChild(
      renderManualScenePresetReference(
        tab,
        "Scene preset",
        draft.subassembly.scenePresetId,
        false,
        (assetId) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              next.subassembly.scenePresetId = assetId;
            },
            "Subassembly scene preset updated.",
          ),
      ),
    );
    sceneEnvironmentRow.appendChild(
      renderManualEnvironmentOverrideEditor(
        tab,
        draft.subassembly.environment,
        (environment, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              next.subassembly.environment = environment;
            },
            status,
            options,
          ),
      ),
    );
    editor.appendChild(sceneEnvironmentRow);
    editor.appendChild(
      renderManualRenderOutputEditor(
        tab,
        "Output",
        draft.subassembly.output,
        (output, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              next.subassembly.output = output;
            },
            status,
            options,
          ),
        "subassembly.output",
      ),
    );
    const compact = makeElement("div", { className: "manual-style-compact-grid" });
    compact.appendChild(
      renderManualInlineSection(
        "Background",
        renderManualRgbaColorEditor(
          tab,
          "Background",
          draft.subassembly.background,
          (color, status, options = {}) =>
            updateManualStyleDraft(
              tab,
              (next) => {
                next.subassembly.background = color;
              },
              status,
              options,
            ),
        ),
      ),
    );
    compact.appendChild(
      renderManualFramingEditor(
        tab,
        "Framing",
        draft.subassembly.framing,
        false,
        (framing, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              next.subassembly.framing = framing;
            },
            status,
            options,
          ),
      ),
    );
    editor.appendChild(compact);
    body.appendChild(editor);
    return section;
  }

  function renderManualBufferEditor(tab, draft, options = {}) {
    const bufferPath = options.path || "buffer";
    const buffer = manualBufferAt(draft, bufferPath);
    const title = options.title || "Buffer";
    const statusPrefix = options.statusPrefix || title;
    const sectionId = options.sectionId || "manual-style:buffer";
    const { section, body, expanded } = makeCollapsibleCompanionSection(
      tab,
      sectionId,
      title,
    );
    if (!expanded) {
      return section;
    }
    const editor = makeElement("div", { className: "manual-style-block-editor" });
    editor.appendChild(renderManualBufferViewEditor(tab, draft, options));
    const sceneEnvironmentRow = makeElement("div", {
      className: "manual-style-compact-grid",
    });
    sceneEnvironmentRow.appendChild(
      renderManualScenePresetReference(
        tab,
        "Scene preset override",
        buffer.scenePresetId,
        true,
        (assetId) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.scenePresetId = assetId;
              });
            },
            `${statusPrefix} scene preset override updated.`,
          ),
        () =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.scenePresetId = "";
              });
            },
            `${statusPrefix} scene preset override cleared.`,
          ),
      ),
    );
    sceneEnvironmentRow.appendChild(
      renderManualEnvironmentOverrideEditor(
        tab,
        buffer.environment,
        (environment, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.environment = environment;
              });
            },
            status,
            options,
          ),
      ),
    );
    editor.appendChild(sceneEnvironmentRow);
    editor.appendChild(renderManualBufferPresentationEditor(tab, draft, options));
    editor.appendChild(renderManualBufferPresentationLayoutEditor(tab, draft, options));
    const presentation = buffer.presentation;
    editor.appendChild(
      renderManualCountLabelEditor(tab, "Count label", presentation.countLabel, (value, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualBufferAt(next, bufferPath, (bufferDraft) => {
              bufferDraft.presentation.countLabel = value;
            });
          },
          status,
          options,
        ),
      ),
    );
    const compact = makeElement("div", { className: "manual-style-compact-grid" });
    compact.appendChild(
      renderManualOptionalRenderOutputEditor(
        tab,
        "Tile output",
        buffer.tileOutput,
        (output, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.tileOutput = output;
              });
            },
            status,
            options,
          ),
        `${bufferPath}.tile_output`,
      ),
    );
    compact.appendChild(
      renderManualOptionalRgbaColorEditor(
        tab,
        "Tile background",
        buffer.tileBackground,
        (color, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.tileBackground = color;
              });
            },
            status,
            options,
          ),
      ),
    );
    compact.appendChild(
      renderManualFramingEditor(
        tab,
        "Tile framing",
        buffer.tileFraming,
        true,
        (framing, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.tileFraming = framing;
              });
            },
            status,
            options,
          ),
      ),
    );
    compact.appendChild(renderManualBufferTileScaleEditor(tab, draft, options));
    compact.appendChild(
      renderManualOptionalRenderOutputEditor(
        tab,
        "Collage output",
        presentation.collageOutput,
        (output, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.presentation.collageOutput = output;
              });
            },
            status,
            options,
          ),
        `${bufferPath}.presentation.collage_output`,
      ),
    );
    compact.appendChild(
      renderManualCollageContentFitEditor(
        tab,
        "buffer",
        presentation,
        (next, value) => {
          updateManualBufferAt(next, bufferPath, (bufferDraft) => {
            bufferDraft.presentation.collageContentFit = value;
          });
        },
      ),
    );
    compact.appendChild(
      renderManualOptionalRgbaColorEditor(
        tab,
        "Collage background",
        presentation.collageBackground,
        (color, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.presentation.collageBackground = color;
              });
            },
            status,
            options,
          ),
      ),
    );
    compact.appendChild(
      renderManualPixelPaddingEditor(
        "Collage padding",
        presentation.collagePadding,
        (padding, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.presentation.collagePadding = padding;
              });
            },
            status,
            options,
          ),
      ),
    );
    editor.appendChild(compact);
    editor.appendChild(
      renderManualComplexFrameEditor(
        tab,
        "Buffer composition",
        presentation.frame || null,
        (frame, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.presentation.frame = frame;
              });
            },
            status,
            options,
          ),
      ),
    );
    if (presentation.type === "framed-tiles") {
      editor.appendChild(
        renderManualComplexFrameEditor(
          tab,
          "Buffer tile",
          presentation.tile?.frame || null,
          (frame, status, options = {}) =>
            updateManualStyleDraft(
              tab,
              (next) => {
                updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                  bufferDraft.presentation.tile.frame = frame;
                });
              },
              status,
              options,
            ),
        ),
      );
    }
    body.appendChild(editor);
    return section;
  }

  function renderManualBufferPresentationEditor(tab, draft, options = {}) {
    const bufferPath = options.path || "buffer";
    const statusPrefix = options.statusPrefix || "Buffer";
    const presentation = manualBufferAt(draft, bufferPath).presentation;
    const group = makeElement("div", { className: "manual-style-compact-grid" });
    group.appendChild(
      renderManualEnumSelect(
        "Presentation",
        ["collage", "framed-tiles"],
        presentation.type,
        (value) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.presentation = defaultManualBufferPresentation(
                  value,
                  bufferDraft.presentation,
                );
              });
            },
            `${statusPrefix} presentation updated.`,
          ),
      ),
    );
    return group;
  }

  function renderManualBufferPresentationLayoutEditor(tab, draft, options = {}) {
    const bufferPath = options.path || "buffer";
    const statusPrefix = options.statusPrefix || "Buffer";
    const presentation = manualBufferAt(draft, bufferPath).presentation;
    const group = makeElement("div", { className: "manual-style-inline-section" });
    group.appendChild(makeElement("h4", { text: "Tile layout" }));
    const controls = makeElement("div", { className: "manual-style-grid" });
    const isFramed = presentation.type === "framed-tiles";
    const layout = isFramed
      ? presentation.layout || defaultManualFramedTileLayout("horizontal")
      : presentation.layout || defaultManualBufferLayout("horizontal");
    controls.appendChild(
      renderManualEnumSelect(
        "Layout",
        ["horizontal", "vertical", "grid"],
        layout.type,
        (value) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.presentation.layout = isFramed
                  ? defaultManualFramedTileLayout(value, bufferDraft.presentation.layout)
                  : defaultManualBufferLayout(value, bufferDraft.presentation.layout);
              });
            },
            `${statusPrefix} tile layout updated.`,
          ),
      ),
    );
    controls.appendChild(
      renderStructuredNumberInput(
        "Spacing px",
        layout.spacingPx,
        { min: "0", step: "1" },
        (value) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                bufferDraft.presentation.layout.spacingPx = value;
              });
            },
            `${statusPrefix} tile spacing updated.`,
            { rerender: false },
          ),
      ),
    );
    if (!isFramed && layout.type === "grid") {
      controls.appendChild(
        renderStructuredNumberInput(
          "Columns",
          layout.columns,
          { min: "1", step: "1" },
          (value) =>
            updateManualStyleDraft(
              tab,
              (next) => {
                updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                  bufferDraft.presentation.layout.columns = value;
                });
              },
              `${statusPrefix} tile column count updated.`,
              { rerender: false },
            ),
        ),
      );
    }
    if (isFramed) {
      controls.appendChild(
        renderManualEnumSelect(
          "Horizontal align",
          ["left", "center", "right", "stretch"],
          layout.horizontalAlignment || "center",
          (value) =>
            updateManualStyleDraft(
              tab,
              (next) => {
                updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                  bufferDraft.presentation.layout.horizontalAlignment = value;
                });
              },
              `${statusPrefix} framed tile horizontal alignment updated.`,
              { rerender: false },
            ),
        ),
      );
    }
    if (isFramed) {
      controls.appendChild(
        renderManualEnumSelect(
          "Vertical align",
          ["top", "center", "bottom", "stretch"],
          layout.verticalAlignment || "center",
          (value) =>
            updateManualStyleDraft(
              tab,
              (next) => {
                updateManualBufferAt(next, bufferPath, (bufferDraft) => {
                  bufferDraft.presentation.layout.verticalAlignment = value;
                });
              },
              `${statusPrefix} framed tile vertical alignment updated.`,
              { rerender: false },
            ),
        ),
      );
    }
    group.appendChild(controls);
    return group;
  }

  function renderManualRepetitionEditor(tab, draft, options = {}) {
    const repetitionPath = options.path || "repetition";
    const repetition = manualRepetitionAt(draft, repetitionPath);
    const title = options.title || "Repetition";
    const statusPrefix = options.statusPrefix || title;
    const sectionId = options.sectionId || "manual-style:repetition";
    const { section, body, expanded } = makeCollapsibleCompanionSection(
      tab,
      sectionId,
      title,
    );
    if (!expanded) {
      return section;
    }
    const editor = makeElement("div", { className: "manual-style-block-editor" });
    editor.appendChild(renderManualRepetitionPresentationEditor(tab, draft, options));
    editor.appendChild(renderManualRepetitionHideOriginalEditor(tab, draft, options));
    const sceneEnvironmentRow = makeElement("div", {
      className: "manual-style-compact-grid",
    });
    sceneEnvironmentRow.appendChild(
      renderManualScenePresetReference(
        tab,
        "Scene preset override",
        repetition.scenePresetId,
        true,
        (assetId) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
                repetitionDraft.scenePresetId = assetId;
              });
            },
            `${statusPrefix} scene preset override updated.`,
          ),
        () =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
                repetitionDraft.scenePresetId = "";
              });
            },
            `${statusPrefix} scene preset override cleared.`,
          ),
      ),
    );
    sceneEnvironmentRow.appendChild(
      renderManualEnvironmentOverrideEditor(
        tab,
        repetition.environment,
        (environment, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
                repetitionDraft.environment = environment;
              });
            },
            status,
            options,
          ),
      ),
    );
    editor.appendChild(sceneEnvironmentRow);
    editor.appendChild(
      renderManualCountLabelEditor(tab, "Count label", repetition.countLabel, (value, status, options = {}) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
              repetitionDraft.countLabel = value;
            });
          },
          status,
          options,
        ),
      ),
    );
    editor.appendChild(
      renderManualAdditionSymbolEditor(tab, repetition.additionSymbol, options),
    );
    const compact = makeElement("div", { className: "manual-style-compact-grid" });
    compact.appendChild(
      renderManualOptionalRenderOutputEditor(
        tab,
        "Tile output",
        repetition.tileOutput,
        (output, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
                repetitionDraft.tileOutput = output;
              });
            },
            status,
            options,
          ),
        `${repetitionPath}.tile_output`,
      ),
    );
    compact.appendChild(
      renderManualOptionalRgbaColorEditor(
        tab,
        "Tile background",
        repetition.tileBackground,
        (color, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
                repetitionDraft.tileBackground = color;
              });
            },
            status,
            options,
          ),
      ),
    );
    compact.appendChild(
      renderManualFramingEditor(
        tab,
        "Tile framing",
        repetition.tileFraming,
        true,
        (framing, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
                repetitionDraft.tileFraming = framing;
              });
            },
            status,
            options,
          ),
      ),
    );
    compact.appendChild(
      renderManualOptionalRenderOutputEditor(
        tab,
        "Collage output",
        repetition.collageOutput,
        (output, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
                repetitionDraft.collageOutput = output;
              });
            },
            status,
            options,
          ),
        `${repetitionPath}.collage_output`,
      ),
    );
    compact.appendChild(
      renderManualCollageContentFitEditor(
        tab,
        "repetition",
        repetition,
        (next, value) => {
          updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
            repetitionDraft.collageContentFit = value;
          });
        },
      ),
    );
    compact.appendChild(
      renderManualOptionalRgbaColorEditor(
        tab,
        "Collage background",
        repetition.collageBackground,
        (color, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
                repetitionDraft.collageBackground = color;
              });
            },
            status,
            options,
          ),
      ),
    );
    compact.appendChild(
      renderManualPixelPaddingEditor(
        "Collage padding",
        repetition.collagePadding,
        (padding, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
                repetitionDraft.collagePadding = padding;
              });
            },
            status,
            options,
          ),
      ),
    );
    editor.appendChild(compact);
    editor.appendChild(
      renderManualComplexFrameEditor(
        tab,
        `${statusPrefix} composition`,
        repetition.frame || null,
        (frame, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
                repetitionDraft.frame = frame;
              });
            },
            status,
            options,
          ),
      ),
    );
    body.appendChild(editor);
    return section;
  }

  function renderManualComplexEditor(tab, draft) {
    const { section, body, expanded } = makeCollapsibleCompanionSection(
      tab,
      "manual-style:complex",
      "Complex",
    );
    if (!expanded) {
      return section;
    }
    const editor = makeElement("div", { className: "manual-style-block-editor" });
    const compact = makeElement("div", { className: "manual-style-compact-grid" });
    compact.appendChild(
      renderStructuredCheckbox("Allow complex step results", draft.complex.allow, (checked) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            next.complex.allow = checked;
          },
          `Complex step results ${checked ? "enabled" : "disabled"}.`,
        ),
      ),
    );
    const repetitionBase = renderStructuredCheckbox(
      "Show original assembly behind repetitions",
      draft.complex.repetitionWithSubassembly,
      (checked) => updateManualStyleDraft(
        tab,
        (next) => {
          next.complex.repetitionWithSubassembly = checked;
        },
        "Repetition layout updated.",
      ),
    );
    repetitionBase.querySelector("input").disabled = !draft.complex.allow;
    compact.appendChild(repetitionBase);
    compact.appendChild(
      renderStructuredNumberInput(
        "Base margin ratio",
        draft.complex.baseMarginRatio,
        { min: "0", step: "0.01" },
        (value) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              next.complex.baseMarginRatio = value;
            },
            "Complex base margin updated.",
            { rerender: false },
          ),
      ),
    );
    editor.appendChild(compact);
    editor.appendChild(
      renderManualComplexOverlayEditor(
        tab,
        "Buffer overlay",
        draft.complex.bufferOverlay,
        (overlay, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              next.complex.bufferOverlay = overlay;
            },
            status,
            options,
          ),
      ),
    );
    editor.appendChild(
      renderManualComplexOverlayEditor(
        tab,
        "Repetition overlay",
        draft.complex.repetitionOverlay,
        (overlay, status, options = {}) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              next.complex.repetitionOverlay = overlay;
            },
            status,
            options,
          ),
      ),
    );
    body.appendChild(editor);
    return section;
  }

  function renderManualScenePresetReference(
    tab,
    label,
    value,
    optional,
    onChange,
    onClear = null,
  ) {
    const group = makeElement("div", { className: "manual-style-inline-section" });
    group.appendChild(makeElement("h4", { text: label }));
    group.appendChild(
      renderEditableAssetReference(tab, {
        assetType: "scene-preset",
        value,
        required: !optional,
        placeholder: optional ? "Use default scene preset" : "Select scene preset",
        onChange,
        onClear: optional ? onClear : null,
      }),
    );
    return group;
  }

  function renderManualBufferViewEditor(tab, draft, options = {}) {
    const bufferPath = options.path || "buffer";
    const statusPrefix = options.statusPrefix || "Buffer";
    const buffer = manualBufferAt(draft, bufferPath);
    const group = makeElement("div", { className: "manual-style-inline-section" });
    group.appendChild(makeElement("h4", { text: "View" }));
    const controls = makeElement("div", { className: "manual-style-grid" });
    const kindField = makeElement("label", { className: "structured-field" });
    kindField.appendChild(makeElement("span", { text: "Kind" }));
    const kindSelect = makeElement("select", { className: "structured-select" });
    for (const value of ["loose", "counted"]) {
      kindSelect.appendChild(new Option(titleCase(value), value));
    }
    kindSelect.value = buffer.view.kind;
    kindSelect.addEventListener("change", () => {
      updateManualStyleDraft(
        tab,
        (next) => {
          updateManualBufferAt(next, bufferPath, (bufferDraft) => {
            bufferDraft.view.kind = kindSelect.value;
          });
        },
        `${statusPrefix} view kind updated.`,
        { rerender: false },
      );
    });
    kindField.appendChild(kindSelect);
    controls.appendChild(kindField);
    group.appendChild(controls);
    return group;
  }

  function renderManualBufferTileScaleEditor(tab, draft, options = {}) {
    const bufferPath = options.path || "buffer";
    const statusPrefix = options.statusPrefix || "Buffer";
    const buffer = manualBufferAt(draft, bufferPath);
    const field = makeElement("label", { className: "structured-field" });
    field.appendChild(makeElement("span", { text: "Mode" }));
    const select = makeElement("select", { className: "structured-select" });
    for (const value of ["fit-each", "same-scale-step"]) {
      select.appendChild(new Option(titleCase(value.replaceAll("-", " ")), value));
    }
    select.value = buffer.tileScaleMode;
    select.addEventListener("change", () => {
      updateManualStyleDraft(
        tab,
        (next) => {
          updateManualBufferAt(next, bufferPath, (bufferDraft) => {
            bufferDraft.tileScaleMode = select.value;
          });
        },
        `${statusPrefix} tile scale mode updated.`,
        { rerender: false },
      );
    });
    field.appendChild(select);
    return renderManualInlineSection("Tile scale", field);
  }

  function renderManualCollageContentFitEditor(tab, sectionKey, draftSection, applyValue = null) {
    const field = makeElement("label", { className: "structured-field" });
    field.appendChild(makeElement("span", { text: "Mode" }));
    const select = makeElement("select", { className: "structured-select" });
    for (const value of ["none", "shrink-to-fit", "fit-to-canvas"]) {
      select.appendChild(new Option(titleCase(value.replaceAll("-", " ")), value));
    }
    select.value = draftSection.collageContentFit;
    select.addEventListener("change", () => {
      updateManualStyleDraft(
        tab,
        (next) => {
          if (applyValue) {
            applyValue(next, select.value);
          } else {
            next[sectionKey].collageContentFit = select.value;
          }
        },
        "Collage content fit updated.",
        { rerender: false },
      );
    });
    field.appendChild(select);
    return renderManualInlineSection("Collage content fit", field);
  }

  function renderManualRepetitionPresentationEditor(tab, draft, options = {}) {
    const repetitionPath = options.path || "repetition";
    const statusPrefix = options.statusPrefix || "Repetition";
    const repetition = manualRepetitionAt(draft, repetitionPath);
    const field = makeElement("label", { className: "structured-field" });
    field.appendChild(makeElement("span", { text: "Mode" }));
    const select = makeElement("select", { className: "structured-select" });
    for (const value of ["multiplication", "counted-addition", "loose-addition"]) {
      select.appendChild(new Option(titleCase(value.replaceAll("-", " ")), value));
    }
    select.value = repetition.presentation;
    select.addEventListener("change", () => {
      updateManualStyleDraft(
        tab,
        (next) => {
          updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
            repetitionDraft.presentation = select.value;
          });
        },
        `${statusPrefix} presentation updated.`,
        { rerender: false },
      );
    });
    field.appendChild(select);
    return renderManualInlineSection("Presentation", field);
  }

  function renderManualRepetitionHideOriginalEditor(tab, draft, options = {}) {
    const repetitionPath = options.path || "repetition";
    const repetition = manualRepetitionAt(draft, repetitionPath);
    return renderManualInlineSection(
      "Addition modes",
      renderStructuredCheckbox(
        "Hide original",
        repetition.hideOriginal,
        (checked) =>
          updateManualStyleDraft(
            tab,
            (next) => {
              updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
                repetitionDraft.hideOriginal = checked;
              });
            },
            `Hide original ${checked ? "enabled" : "disabled"}.`,
            { rerender: false },
          ),
      ),
    );
  }

  return { renderDocumentDistanceField, renderDocumentLayerList, renderDocumentNumberField, renderDocumentSectionAddBox, renderDocumentSectionEnumField, renderDocumentSectionInsertZone, renderDocumentSectionPageNumberingEditor, renderDocumentSectionPaginationEditor, renderDocumentTextField, renderManualStyleEditor, setupDocumentSectionDropTarget, updateDocumentDraft, updateDocumentSection, updateDocumentSectionPath, updateDocumentSectionSourceField };
}
