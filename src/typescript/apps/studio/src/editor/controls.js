import { saveEditorWorkspace } from "../browser.js";
import { closeAssetReferencePickers, renderBrickGeometryPortRenderedPreview, renderEditableAssetReferencePicker, renderMaterialAssignmentPreview, renderPageFormatDistanceInput, renderPortPreviewOpacitySlider, renderTransformationEditor, withMaterialAssignment } from "../controls.js";
import { loadAssetModelParts } from "../editing.js";
import { setPageFormatPreviewPage } from "../exports.js";
import { assetRefKey, makeElement, normalizeHexColor, portPreviewConnectionKey, portPreviewConnectionSelected, portPreviewEnact, portPreviewMainOpacity, portPreviewMatchingOpacity, portPreviewSelectionForGroup, portPreviewState, renderStructuredNumberInput, selectedPortMap, titleCase, zeroPageFormatPadding } from "../foundation.js";
import { createIcon } from "../icons.ts";
import { getNestedValue } from "../lighting.js";
import { transformTemplateDraft } from "../manuals.js";
import { clonePageFormatPadding, pageFormatDraft, pageFormatMarginMode } from "../page-format.js";
import { updatePreviewToolbarStatus } from "../preview.js";
import { assetIconName, makeCompanionSection, makeIconButton, portPreviewGeometryOptionAsset } from "../preview-controls.js";
import { showError } from "../shell.js";
import { setupAssetDropTarget } from "../structure.js";
import { assetReferenceDetail, materializedBrickDraft, portPreviewMatchingColor } from "../values.js";

export function createControls({applyMaterializedBrickDraft, applyTransformTemplateDraft, ensurePortMatchOptions, openReferenceItem, renderCompanionReferenceButton, renderEditor, scheduleEditorPreviewAutoRefresh, updatePageFormatDraft}) {
  function renderPageFormatEditor(tab) {
    const draft = pageFormatDraft(tab);
    const fragment = document.createDocumentFragment();

    const pageSection = makeCompanionSection("Page");
    const pageEditor = makeElement("div", {
      className: "structured-editor-controls page-format-page-editor",
    });
    pageEditor.appendChild(
      renderPageFormatDistanceInput("Width", draft.pageSize.width, (distance) => {
        updatePageFormatDraft(
          tab,
          (next) => {
            next.pageSize.width = distance;
          },
          "Page width updated.",
          { rerender: false },
        );
      }),
    );
    pageEditor.appendChild(
      renderPageFormatDistanceInput("Height", draft.pageSize.height, (distance) => {
        updatePageFormatDraft(
          tab,
          (next) => {
            next.pageSize.height = distance;
          },
          "Page height updated.",
          { rerender: false },
        );
      }),
    );
    pageEditor.appendChild(
      renderStructuredNumberInput(
        "DPI",
        draft.resolutionDpi,
        { min: "1", step: "1" },
        (value) => {
          updatePageFormatDraft(
            tab,
            (next) => {
              next.resolutionDpi = value;
            },
            "Resolution updated.",
            { rerender: false },
          );
        },
      ),
    );
    pageSection.appendChild(pageEditor);
    fragment.appendChild(pageSection);

    const marginsSection = makeCompanionSection("Margins");
    const marginModeField = makeElement("label", {
      className: "structured-field page-format-margin-mode-field",
    });
    marginModeField.appendChild(makeElement("span", { text: "Mode" }));
    const marginModeSelect = makeElement("select", {
      className: "structured-select page-format-margin-mode-select",
    });
    marginModeSelect.appendChild(new Option("Default", "default"));
    marginModeSelect.appendChild(new Option("Odd / even", "odd-even"));
    marginModeSelect.value = pageFormatMarginMode(draft);
    marginModeSelect.addEventListener("change", () => {
      updatePageFormatDraft(
        tab,
        (next) => {
          if (marginModeSelect.value === "odd-even") {
            next.margins.odd ||= clonePageFormatPadding(next.margins.default);
            next.margins.even ||= clonePageFormatPadding(next.margins.default);
          } else {
            next.margins.odd = null;
            next.margins.even = null;
            setPageFormatPreviewPage(tab, "default");
          }
        },
        "Margin mode updated.",
      );
    });
    marginModeField.appendChild(marginModeSelect);
    marginsSection.appendChild(marginModeField);
    marginsSection.appendChild(
      renderPageFormatPaddingEditor(tab, draft, "Default", ["margins", "default"]),
    );
    if (pageFormatMarginMode(draft) === "odd-even") {
      marginsSection.appendChild(
        renderPageFormatPaddingEditor(tab, draft, "Odd pages", ["margins", "odd"]),
      );
      marginsSection.appendChild(
        renderPageFormatPaddingEditor(tab, draft, "Even pages", ["margins", "even"]),
      );
    }
    fragment.appendChild(marginsSection);

    const bleedSection = makeCompanionSection("Bleed");
    bleedSection.appendChild(renderPageFormatPaddingEditor(tab, draft, null, ["bleed"]));
    fragment.appendChild(bleedSection);

    const safeSection = makeCompanionSection("Safe area");
    safeSection.appendChild(
      renderPageFormatPaddingEditor(tab, draft, null, ["safeArea"]),
    );
    fragment.appendChild(safeSection);

    return fragment;
  }

  function renderPageFormatPaddingEditor(tab, draft, title, path) {
    const padding = getNestedValue(draft, path) || zeroPageFormatPadding();
    const editor = makeElement("div", { className: "page-format-padding-editor" });
    if (title) {
      editor.appendChild(makeElement("h4", { text: title }));
    }
    const grid = makeElement("div", { className: "page-format-padding-grid" });
    for (const side of ["top", "right", "bottom", "left"]) {
      grid.appendChild(
        renderPageFormatDistanceInput(titleCase(side), padding[side], (distance) => {
          updatePageFormatDraft(
            tab,
            (next) => {
              const target = getNestedValue(next, path);
              if (target) {
                target[side] = distance;
              }
            },
            `${title ? `${title} ` : ""}${side} updated.`,
            { rerender: false },
          );
        }),
      );
    }
    editor.appendChild(grid);
    return editor;
  }

  function renderTransformTemplateEditor(tab) {
    const section = makeCompanionSection("Transformation");
    const draft = transformTemplateDraft(tab);
    section.appendChild(
      renderTransformationEditor(tab, {
        scopeKey: `${tab.tabId}:transform-template`,
        steps: draft.steps,
        getSteps: () => transformTemplateDraft(tab).steps,
        onChange: (steps, status, options = {}) =>
          applyTransformTemplateDraft(tab, { steps }, status, options),
      }),
    );
    return section;
  }

  function renderBrickGeometryCompanion(tab) {
    ensurePortMatchOptions(tab);
    const pane = makeElement("div", { className: "brick-geometry-port-preview-pane" });
    pane.appendChild(renderBrickGeometryPortRenderedPreview(tab));
    pane.appendChild(renderPortPreviewControls(tab));

    const preview = portPreviewState(tab);
    if (preview.optionsStatus === "loading" || !preview.options) {
      pane.appendChild(
        makeElement("p", {
          className: "status-line",
          text: preview.optionsError || "Loading port matches...",
        }),
      );
      return pane;
    }
    if (preview.options.status === "blocked") {
      pane.appendChild(
        makeElement("p", {
          className: "status-line error",
          text: preview.options.message || "Port match options are unavailable.",
        }),
      );
      return pane;
    }

    const groups = preview.options.groups || [];
    if (groups.length === 0) {
      pane.appendChild(makeElement("p", { className: "status-line", text: "No ports." }));
      return pane;
    }
    pane.appendChild(renderPortMatchSelectors(tab, groups));
    pane.appendChild(renderPortPreviewConnectionList(tab, groups));
    return pane;
  }

  function renderPortPreviewControls(tab) {
    const controls = makeElement("div", { className: "port-preview-controls" });
    controls.appendChild(
      renderPortPreviewOpacitySlider(
        "Main opacity",
        portPreviewMainOpacity(tab),
        (value) => {
          portPreviewState(tab).mainOpacity = value;
          handlePortPreviewSettingsChange(tab, { rerender: false });
        },
      ),
    );
    controls.appendChild(
      renderPortPreviewOpacitySlider(
        "Matching opacity",
        portPreviewMatchingOpacity(tab),
        (value) => {
          portPreviewState(tab).matchingOpacity = value;
          handlePortPreviewSettingsChange(tab, { rerender: false });
        },
      ),
    );
    const enactLabel = makeElement("label", {
      className: "companion-row companion-checkbox-row",
    });
    const enactCheckbox = makeElement("input");
    enactCheckbox.type = "checkbox";
    enactCheckbox.checked = portPreviewEnact(tab);
    enactCheckbox.addEventListener("change", () => {
      portPreviewState(tab).enact = enactCheckbox.checked;
      handlePortPreviewSettingsChange(tab, { rerender: false });
    });
    enactLabel.appendChild(enactCheckbox);
    enactLabel.appendChild(makeElement("span", { text: "Enact" }));
    controls.appendChild(enactLabel);
    const colorLabel = makeElement("label", { className: "port-preview-color-row" });
    colorLabel.appendChild(makeElement("span", { text: "Matching color" }));
    const colorInput = makeElement("input", { className: "structured-color-input" });
    colorInput.type = "color";
    colorInput.value = portPreviewMatchingColor(tab);
    colorInput.addEventListener("input", () => {
      const normalized = normalizeHexColor(colorInput.value);
      if (!normalized) {
        return;
      }
      const preview = portPreviewState(tab);
      preview.matchingColor = normalized;
      preview.matchingColorTouched = true;
      handlePortPreviewSettingsChange(tab, { rerender: false });
    });
    colorLabel.appendChild(colorInput);
    controls.appendChild(colorLabel);
    return controls;
  }

  function handlePortPreviewSettingsChange(tab, options = {}) {
    scheduleEditorPreviewAutoRefresh(tab);
    if (options.rerender === false) {
      updatePreviewToolbarStatus(tab);
      saveEditorWorkspace();
      return;
    }
    renderEditor();
    saveEditorWorkspace();
  }

  function renderPortMatchSelectors(tab, groups) {
    const list = makeElement("div", { className: "port-match-selector-list" });
    for (const group of groups) {
      const section = makeElement("section", { className: "port-match-selector" });
      const header = makeElement("div", { className: "port-match-selector-header" });
      header.appendChild(createIcon("connection-port", "companion-row-icon"));
      header.appendChild(
        makeElement("span", {
          className: "companion-row-title",
          text: group.connection_port_id || "-",
        }),
      );
      section.appendChild(header);
      if (!group.compatible_geometries?.length) {
        section.appendChild(
          makeElement("p", {
            className: "status-line",
            text: "No compatible ports.",
          }),
        );
        list.appendChild(section);
        continue;
      }

      const selection = portPreviewSelectionForGroup(tab, group);
      section.appendChild(
        renderEditableAssetReference(tab, {
          assetType: "brick-geometry",
          value: selection.geometryId,
          placeholder: "Select matching geometry",
          assets: group.compatible_geometries.map(portPreviewGeometryOptionAsset),
          onChange: (assetId) => {
            const nextGeometry = group.compatible_geometries.find(
              (geometry) => geometry.asset_id === assetId,
            );
            if (!nextGeometry) {
              return;
            }
            const nextConnection = nextGeometry?.connections?.[0]?.name || "";
            portPreviewState(tab).selectedMatches[group.connection_port_id] = {
              geometryId: assetId,
              connectionName: nextConnection,
            };
            handlePortPreviewSettingsChange(tab);
          },
        }),
      );
      section.appendChild(renderPortMatchConnectionSelect(tab, group, selection));
      list.appendChild(section);
    }
    return list;
  }

  function renderPortMatchConnectionSelect(tab, group, selection) {
    const geometry = group.compatible_geometries.find(
      (candidate) => candidate.asset_id === selection.geometryId,
    );
    const select = makeElement("select", { className: "structured-select port-match-port-select" });
    for (const connection of geometry?.connections || []) {
      const option = makeElement("option", {
        text: connection.name,
        value: connection.name,
      });
      select.appendChild(option);
    }
    select.value = selection.connectionName;
    select.disabled = !geometry?.connections?.length;
    select.addEventListener("change", () => {
      portPreviewState(tab).selectedMatches[group.connection_port_id] = {
        geometryId: selection.geometryId,
        connectionName: select.value,
      };
      handlePortPreviewSettingsChange(tab, { rerender: false });
    });
    return select;
  }

  function renderPortPreviewConnectionList(tab, groups) {
    const selectedPorts = selectedPortMap(tab);
    const list = makeElement("div", { className: "companion-list port-preview-connection-list" });
    for (const group of groups) {
      const hasMatch = Boolean(portPreviewSelectionForGroup(tab, group).geometryId);
      for (const connection of group.target_connections || []) {
        const key = portPreviewConnectionKey(connection);
        const row = makeElement("label", { className: "companion-row companion-checkbox-row" });
        const checkbox = makeElement("input");
        checkbox.type = "checkbox";
        checkbox.checked = portPreviewConnectionSelected(selectedPorts, key);
        checkbox.disabled = !hasMatch;
        checkbox.addEventListener("change", () => {
          selectedPorts[key] = checkbox.checked;
          handlePortPreviewSettingsChange(tab, { rerender: false });
        });
        row.appendChild(checkbox);
        row.appendChild(createIcon("connection-port", "companion-row-icon"));
        row.appendChild(makeElement("span", { className: "companion-row-title", text: connection.name || "-" }));
        row.appendChild(renderCompanionReferenceButton(connection.port, "connection-port"));
        list.appendChild(row);
      }
    }
    return list;
  }

  function renderMaterializedBrickCompanion(tab) {
    const draft = materializedBrickDraft(tab);
    return [
      renderMaterializedBrickGeometryEditor(tab, draft),
      renderMaterializedBrickMaterializationEditor(tab, draft),
    ];
  }

  function renderMaterializedBrickGeometryEditor(tab, draft) {
    const section = makeCompanionSection("Geometry");
    section.appendChild(
      renderEditableAssetReference(tab, {
        assetType: "brick-geometry",
        value: draft.geometryId,
        required: true,
        placeholder: "Select brick geometry",
        onChange: (assetId) => {
          const next = materializedBrickDraft(tab);
          next.geometryId = assetId;
          applyMaterializedBrickDraft(tab, next, "Geometry reference updated.");
        },
      }),
    );
    return section;
  }

  function renderMaterializedBrickMaterializationEditor(tab, draft) {
    const section = makeCompanionSection("Materialization");
    const controls = makeElement("div", { className: "structured-editor-controls" });
    const typeField = makeElement("label", { className: "structured-field" });
    typeField.appendChild(makeElement("span", { text: "Type" }));
    const typeSelect = makeElement("select", {
      className: "structured-select materialization-type-select",
    });
    typeSelect.appendChild(new Option("Single", "single"));
    typeSelect.appendChild(new Option("Multi", "multi"));
    typeSelect.value = draft.materializationType;
    typeSelect.addEventListener("change", () => {
      const next = materializedBrickDraft(tab);
      next.materializationType = typeSelect.value;
      if (next.materializationType === "single") {
        next.materials = [
          {
            partId: null,
            materialId: next.materials[0]?.materialId || "",
          },
        ];
      } else if (next.materials.length === 0) {
        next.materials = [{ partId: "", materialId: "" }];
      } else {
        next.materials = next.materials.map((assignment) => ({
          partId: assignment.partId || "",
          materialId: assignment.materialId || "",
        }));
      }
      applyMaterializedBrickDraft(tab, next, "Materialization type updated.");
    });
    typeField.appendChild(typeSelect);
    controls.appendChild(typeField);
    section.appendChild(controls);

    if (draft.materializationType === "multi") {
      section.appendChild(renderMultiMaterialEditor(tab, draft));
    } else {
      section.appendChild(renderSingleMaterialEditor(tab, draft));
    }
    return section;
  }

  function renderSingleMaterialEditor(tab, draft) {
    const container = makeElement("div", { className: "material-assignment-list" });
    const assignment = draft.materials[0] || { partId: null, materialId: "" };
    container.appendChild(
      renderMaterialAssignmentEditor(tab, draft, assignment, 0, {
        showPart: false,
        canRemove: false,
      }),
    );
    return container;
  }

  function renderMultiMaterialEditor(tab, draft) {
    const container = makeElement("div", { className: "material-assignment-list" });
    const inspection = ensureMaterializedBrickModelParts(tab, draft);
    if (inspection.status === "loading" || inspection.status === "initial") {
      container.appendChild(
        makeElement("p", { className: "status-line", text: "Loading model parts..." }),
      );
      return container;
    }
    if (inspection.status === "error") {
      container.appendChild(
        makeElement("p", {
          className: "status-line error",
          text: inspection.message || "Model part inspection failed.",
        }),
      );
    }
    const assignmentsByPart = new Map(
      (draft.materials || [])
        .filter((assignment) => assignment.partId)
        .map((assignment) => [assignment.partId, assignment]),
    );
    for (const [index, part] of (inspection.parts || []).entries()) {
      const assignment = assignmentsByPart.get(part.id) || {
        partId: part.id,
        materialId: "",
      };
      container.appendChild(
        renderMaterialAssignmentEditor(tab, draft, assignment, index, {
          showPart: true,
          readOnlyPart: true,
          canRemove: false,
        }),
      );
    }
    const knownPartIds = new Set((inspection.parts || []).map((part) => part.id));
    const unknownAssignments = (draft.materials || []).filter(
      (assignment) => assignment.partId && !knownPartIds.has(assignment.partId),
    );
    if (unknownAssignments.length > 0) {
      container.appendChild(
        makeElement("p", {
          className: "structured-editor-warning",
          text: "Assignments for parts not found in the inspected model.",
        }),
      );
      unknownAssignments.forEach((assignment, index) => {
        container.appendChild(
          renderMaterialAssignmentEditor(tab, draft, assignment, index, {
            showPart: true,
            readOnlyPart: true,
            canRemove: true,
          }),
        );
      });
    }
    return container;
  }

  function renderMaterialAssignmentEditor(tab, draft, assignment, index, options) {
    const row = makeElement("div", { className: "material-assignment-editor" });
    if (options.canRemove) {
      row.classList.add("can-remove");
    }
    if (options.showPart) {
      const partValue = makeElement("div", { className: "material-assignment-part" });
      partValue.appendChild(makeElement("span", { text: "Part" }));
      partValue.appendChild(makeElement("strong", { text: assignment.partId || "-" }));
      row.appendChild(partValue);
    } else {
      row.appendChild(
        makeElement("span", {
          className: "material-assignment-scope",
          text: "Whole brick",
        }),
      );
    }

    row.appendChild(
      renderEditableAssetReference(tab, {
        assetType: "material",
        value: assignment.materialId,
        required: true,
        placeholder: "Select material",
        onChange: (assetId) => {
          const next = materializedBrickDraft(tab);
          next.materials = withMaterialAssignment(
            next.materials,
            assignment.partId,
            assetId,
            index,
          );
          applyMaterializedBrickDraft(tab, next, "Material reference updated.");
        },
        onClear: () => {
          const next = materializedBrickDraft(tab);
          next.materials = withMaterialAssignment(
            next.materials,
            assignment.partId,
            "",
            index,
          );
          applyMaterializedBrickDraft(tab, next, "Material reference cleared.");
        },
      }),
    );

    row.appendChild(renderMaterialAssignmentPreview(tab, assignment.materialId));

    if (options.canRemove) {
      const removeButton = makeIconButton("trash", "Remove material assignment");
      removeButton.classList.add("danger");
      removeButton.addEventListener("click", () => {
        const next = materializedBrickDraft(tab);
        next.materials = (next.materials || []).filter(
          (item) => item.partId !== assignment.partId,
        );
        applyMaterializedBrickDraft(tab, next, "Material assignment removed.");
      });
      row.appendChild(removeButton);
    }
    return row;
  }

  function ensureMaterializedBrickModelParts(tab, draft) {
    tab.companionState ||= {};
    const geometry = assetReferenceDetail(tab, "brick-geometry", draft.geometryId);
    const geometryRef = geometry?.asset_ref || null;
    const geometryKey = geometryRef ? assetRefKey(geometryRef) : null;
    const current = tab.companionState.modelPartsInspection;
    if (!geometryKey) {
      tab.companionState.modelPartsInspection = {
        geometryKey: null,
        status: "error",
        parts: [],
        message: draft.geometryId
          ? `Brick geometry ${draft.geometryId} is unresolved.`
          : "Select a brick geometry before assigning part materials.",
      };
      return tab.companionState.modelPartsInspection;
    }
    if (current?.geometryKey === geometryKey) {
      return current;
    }
    const loading = {
      geometryKey,
      status: "loading",
      parts: [],
      message: null,
    };
    tab.companionState.modelPartsInspection = loading;
    loadAssetModelParts(geometryRef)
      .then((payload) => {
        const active = tab.companionState?.modelPartsInspection;
        if (active?.geometryKey !== geometryKey) {
          return;
        }
        tab.companionState.modelPartsInspection = {
          geometryKey,
          status: payload.status || "ready",
          parts: payload.parts || [],
          diagnostics: payload.diagnostics || [],
          message:
            payload.message ||
            payload.diagnostics?.[0]?.message ||
            (payload.status === "error" ? "Model part inspection failed." : null),
        };
        renderEditor();
      })
      .catch((error) => {
        const active = tab.companionState?.modelPartsInspection;
        if (active?.geometryKey !== geometryKey) {
          return;
        }
        tab.companionState.modelPartsInspection = {
          geometryKey,
          status: "error",
          parts: [],
          diagnostics: [{ severity: "error", message: error.message }],
          message: error.message,
        };
        renderEditor();
      });
    return loading;
  }

  function renderEditableAssetReference(tab, options) {
    const wrapper = makeElement("div", {
      className: `editable-asset-reference accepts-${options.assetType}`,
    });
    wrapper.dataset.hint = `Select or drop a ${options.assetType.replaceAll("-", " ")} here.`;
    const value = (options.value || "").trim();
    if (options.onClear && value) {
      wrapper.classList.add("can-clear");
    }
    const reference = assetReferenceDetail(
      tab,
      options.assetType,
      options.value,
    );
    wrapper.appendChild(
      createIcon(assetIconName(options.assetType), "editable-asset-reference-icon"),
    );
    const label = makeElement("span", {
      className: `editable-asset-reference-value${
        value ? "" : " placeholder"
      }${reference?.resolved === false ? " unresolved" : ""}`,
      text: value || options.placeholder || `Select ${titleCase(options.assetType)}`,
    });
    wrapper.appendChild(label);

    const picker = renderEditableAssetReferencePicker(tab, options);
    const editButton = makeIconButton("pencil", "Replace asset reference");
    editButton.addEventListener("click", (event) => {
      event.stopPropagation();
      const isHidden = picker.hidden;
      closeAssetReferencePickers();
      picker.hidden = !isHidden;
      if (!picker.hidden) {
        const selected = picker.querySelector(".asset-reference-picker-option.selected");
        const first = picker.querySelector(".asset-reference-picker-option");
        (picker.querySelector("input") || selected || first || picker).focus();
      }
    });
    wrapper.appendChild(editButton);

    const openButton = makeIconButton("open-in-tab", "Open asset");
    openButton.disabled = !reference || reference.resolved === false;
    if (openButton.disabled) {
      openButton.dataset.hint = value ? "This reference could not be resolved." : "Select an asset first.";
    }
    if (!openButton.disabled) {
      openButton.addEventListener("click", () =>
        openReferenceItem(reference).catch(showError),
      );
    }
    wrapper.appendChild(openButton);

    if (options.onClear && value) {
      const clearButton = makeIconButton("close-tab", "Clear asset reference");
      clearButton.addEventListener("click", options.onClear);
      wrapper.appendChild(clearButton);
    }
    wrapper.appendChild(picker);
    setupAssetDropTarget(
      wrapper,
      [options.assetType],
      (payload) => {
        options.onChange(payload.asset_id, payload);
      },
      { stopPropagation: true },
    );
    return wrapper;
  }

  return { renderBrickGeometryCompanion, renderEditableAssetReference, renderMaterializedBrickCompanion, renderPageFormatEditor, renderTransformTemplateEditor };
}
