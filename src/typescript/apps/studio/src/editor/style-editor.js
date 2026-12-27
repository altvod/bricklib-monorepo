import { state } from "../state.js";
import { renderFormulaGroup, renderSceneDistanceInput } from "../controls.js";
import { updateManualRepetitionAt } from "../document-editor.js";
import { makeElement, normalizeManualAdditionSymbol, normalizeRgbHexColor, nullableTextValue, renderSceneEdgeFixedSwatch, renderStructuredCheckbox, renderStructuredNumberInput, sceneEdgeShadingTypes } from "../foundation.js";
import { createIcon } from "../icons.ts";
import { cameraPresetDraft, cloneCameraPresetDraft, cloneLightingPresetLights, defaultCameraPresetDraft, defaultLightingPresetLight, lightingPresetDraft, normalizedLightingPresetLights, setNestedValue } from "../lighting.js";
import { renderManualEdgeStyleEditor, scenePresetDraft } from "../models.js";
import { cameraTypeIconName, cameraTypeLabel, defaultSceneEdgeStyle, lightTypeIconName, lightTypeLabel, sceneEdgeShadingLabel } from "../page-format.js";
import { makeCompanionSection, makeIconButton } from "../preview-controls.js";
import { copyLightingPresetLight, lightingPresetLightDropMode, lightingPresetLightDropPayload, moveLightingPresetLight, renderManualEmphasisEditor, renderManualTextStyleEditor, renderStructuredTextInput, setupLightingPresetLightDragSource } from "../style-editor.js";
import { defaultManualRenderStyle, normalizeManualRenderStyle, renderSceneOpacityEditor } from "../values.js";

export function createStyleEditor({applyCameraPresetDraft, applyLightingPresetDraft, makeCollapsibleCompanionSection, renderEditableAssetReference, updateManualStyleDraft, updateScenePresetDraft}) {
  function renderManualAdditionSymbolEditor(tab, value, options = {}) {
    const repetitionPath = options.path || "repetition";
    const normalized = normalizeManualAdditionSymbol(value);
    const group = makeElement("div", { className: "manual-style-inline-section" });
    group.appendChild(makeElement("h4", { text: "Addition symbol" }));
    const controls = makeElement("div", { className: "manual-style-count-label-editor" });
    controls.appendChild(
      renderStructuredTextInput("Text", normalized.text, (text) => {
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
              repetitionDraft.additionSymbol.text = text;
            });
          },
          "Addition symbol updated.",
          { rerender: false },
        );
      }),
    );
    controls.appendChild(
      renderManualTextStyleEditor(tab, normalized.style, (style, status, options) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            updateManualRepetitionAt(next, repetitionPath, (repetitionDraft) => {
              repetitionDraft.additionSymbol.style = style;
            });
          },
          status,
          options,
        ),
      ),
    );
    group.appendChild(controls);
    return group;
  }

  function renderManualRenderStyleSetEditor(tab, draft) {
    const { section, body, expanded } = makeCollapsibleCompanionSection(
      tab,
      "manual-style:render-styles",
      "Render styles",
    );
    if (!expanded) {
      return section;
    }
    const list = makeElement("div", { className: "manual-render-style-list" });
    for (const [key, label, optional] of [
      ["default", "Default", false],
      ["new", "New", true],
      ["old", "Old", true],
      ["enactmentBase", "Enactment base", true],
      ["enactmentMoving", "Enactment moving", true],
    ]) {
      list.appendChild(
        renderManualRenderStyleEditor(
          tab,
          key,
          label,
          draft.renderStyle[key],
          optional,
        ),
      );
    }
    body.appendChild(list);
    return section;
  }

  function renderManualRenderStyleEditor(tab, key, label, style, optional) {
    const wrapper = makeElement("div", { className: "manual-render-style-editor" });
    const heading = makeElement("div", { className: "manual-render-style-heading" });
    heading.appendChild(makeElement("h4", { text: label }));
    if (optional) {
      heading.appendChild(
        renderStructuredCheckbox("Enabled", Boolean(style), (checked) => {
          updateManualStyleDraft(
            tab,
            (next) => {
              next.renderStyle[key] = checked ? defaultManualRenderStyle() : null;
            },
            `${label} render style ${checked ? "enabled" : "disabled"}.`,
          );
        }),
      );
    }
    wrapper.appendChild(heading);
    if (optional && !style) {
      return wrapper;
    }
    const normalized = normalizeManualRenderStyle(style);
    const controls = makeElement("div", {
      className: "manual-render-style-controls",
    });
    controls.appendChild(
      renderManualEmphasisEditor(tab, normalized.emphasis, (emphasis, status, options) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            next.renderStyle[key] = {
              ...normalizeManualRenderStyle(next.renderStyle[key]),
              emphasis,
            };
          },
          status,
          options,
        ),
      ),
    );
    controls.appendChild(
      renderManualEdgeStyleEditor(tab, normalized.edgeStyle, (edgeStyle, status, options) =>
        updateManualStyleDraft(
          tab,
          (next) => {
            next.renderStyle[key] = {
              ...normalizeManualRenderStyle(next.renderStyle[key]),
              edgeStyle,
            };
          },
          status,
          options,
        ),
      ),
    );
    wrapper.appendChild(controls);
    return wrapper;
  }

  function renderCameraPresetEditor(tab) {
    const section = makeCompanionSection("Camera");
    const draft = cameraPresetDraft(tab);
    const editor = makeElement("div", { className: "camera-preset-editor" });

    const typeCell = makeElement("div", { className: "preset-type-cell" });
    typeCell.appendChild(
      createIcon(cameraTypeIconName(draft.type), "preset-type-icon"),
    );
    const typeField = makeElement("label", { className: "structured-field" });
    typeField.appendChild(makeElement("span", { text: "Type" }));
    const typeSelect = makeElement("select", {
      className: "structured-select preset-type-select",
    });
    for (const type of ["directional", "positional"]) {
      typeSelect.appendChild(new Option(cameraTypeLabel(type), type));
    }
    typeSelect.value = draft.type;
    typeSelect.addEventListener("change", () => {
      applyCameraPresetDraft(
        tab,
        defaultCameraPresetDraft(typeSelect.value, cameraPresetDraft(tab)),
        `${cameraTypeLabel(typeSelect.value)} camera selected.`,
      );
    });
    typeField.appendChild(typeSelect);
    typeCell.appendChild(typeField);
    editor.appendChild(typeCell);

    const fields = makeElement("div", {
      className: `camera-preset-fields camera-preset-fields-${draft.type}`,
    });
    if (draft.type === "positional") {
      fields.appendChild(
        renderFormulaGroup("Position", [
          ["x", draft.position.x, (value) =>
            updateCameraPresetFormula(tab, ["position", "x"], value)],
          ["y", draft.position.y, (value) =>
            updateCameraPresetFormula(tab, ["position", "y"], value)],
          ["z", draft.position.z, (value) =>
            updateCameraPresetFormula(tab, ["position", "z"], value)],
        ]),
      );
      fields.appendChild(
        renderFormulaGroup("Target", [
          ["x", draft.target.x, (value) =>
            updateCameraPresetFormula(tab, ["target", "x"], value)],
          ["y", draft.target.y, (value) =>
            updateCameraPresetFormula(tab, ["target", "y"], value)],
          ["z", draft.target.z, (value) =>
            updateCameraPresetFormula(tab, ["target", "z"], value)],
        ]),
      );
    } else {
      fields.appendChild(
        renderFormulaGroup("Direction", [
          ["dx", draft.direction.dx, (value) =>
            updateCameraPresetFormula(tab, ["direction", "dx"], value)],
          ["dy", draft.direction.dy, (value) =>
            updateCameraPresetFormula(tab, ["direction", "dy"], value)],
          ["dz", draft.direction.dz, (value) =>
            updateCameraPresetFormula(tab, ["direction", "dz"], value)],
        ]),
      );
    }
    fields.appendChild(
      renderFormulaGroup("Up", [
        ["dx", draft.up.dx, (value) => updateCameraPresetFormula(tab, ["up", "dx"], value)],
        ["dy", draft.up.dy, (value) => updateCameraPresetFormula(tab, ["up", "dy"], value)],
        ["dz", draft.up.dz, (value) => updateCameraPresetFormula(tab, ["up", "dz"], value)],
      ]),
    );
    if (draft.type === "positional") {
      fields.appendChild(
        renderFormulaGroup("Field of view", [
          ["fov", draft.fieldOfView || "", (value) =>
            updateCameraPresetFormula(tab, ["fieldOfView"], value)],
        ]),
      );
    }
    editor.appendChild(fields);
    section.appendChild(editor);
    return section;
  }

  function updateCameraPresetFormula(tab, path, value) {
    const next = cloneCameraPresetDraft(cameraPresetDraft(tab));
    setNestedValue(next, path, value);
    applyCameraPresetDraft(tab, next, "Camera field updated.", { rerender: false });
  }

  function renderLightingPresetEditor(tab) {
    const section = makeCompanionSection("Lights");
    const draft = lightingPresetDraft(tab);
    section.appendChild(renderLightingPresetLightList(tab, draft));
    const editor = document.createDocumentFragment();
    editor.append(renderReflectionEnvironment(tab), section);
    return editor;
  }

  function renderReflectionEnvironment(tab) {
    const section = makeCompanionSection("Reflection environment");
    const fields = makeElement("div", { className: "reflection-controls" });
    const rig = lightingPresetDraft(tab).reflection_environment;
    const mode = rig?.mode ?? "current";
    const change = (patch) => {
      const current = lightingPresetDraft(tab).reflection_environment;
      applyLightingPresetDraft(tab, {
        reflection_environment: patch.mode === "current" ? null : { ...current, ...patch },
      }, "Reflection environment updated.", { rerender: false });
    };
    const choice = (title, value, options, onChange) => {
      const field = makeElement("label", { className: "structured-field" });
      const select = makeElement("select", { className: "structured-input" });
      select.setAttribute("aria-label", title);
      for (const [id, label] of options) select.add(new Option(label, id));
      select.value = value;
      select.onchange = () => onChange(select.value);
      field.append(makeElement("span", { text: title }), select);
      fields.append(field);
    };
    choice("Environment", mode, [
      ["current", "Current"], ["soft-studio", "Soft Studio"],
      ["product-studio", "Product Studio"], ["high-contrast", "High Contrast"],
    ], (value) => {
      change({ mode: value });
      section.replaceWith(renderReflectionEnvironment(tab));
    });
    if (mode !== "current") {
      choice("Orientation", rig.orientation, [["world", "World"], ["camera", "Camera"]],
        (orientation) => change({ orientation }));
      for (const [key, title, min, max] of [
        ["exposure_ev", "Reflection exposure (EV)", -6, 6],
        ["rotation_degrees", "Rotation (°)", -360, 360],
        ["contrast", "Contrast", 0, 1],
        ["strip_intensity", "Strip intensity", 0, 4],
      ]) {
        if (key === "strip_intensity" && mode === "soft-studio") continue;
        fields.append(renderStructuredNumberInput(title, rig[key], { min, max, step: "any" },
          (value) => change({ [key]: Number(value) })));
      }
    }
    section.append(fields, makeElement("p", { className: "status-line",
      text: mode === "current" ? "Use the original studio reflections." :
        "Rotate the panels to move highlights. +1 EV doubles reflected brightness. An ambient light with Environment reflections above zero is required.",
    }));
    return section;
  }

  function renderLightingPresetLightList(tab, draft) {
    const lights = normalizedLightingPresetLights(draft.lights || []);
    const list = makeElement("div", { className: "lighting-preset-light-list" });
    for (const [index, light] of lights.entries()) {
      list.appendChild(renderLightingPresetLightInsertZone(tab, lights, index));
      list.appendChild(renderLightingPresetLightEditor(tab, lights, light, index));
    }
    list.appendChild(renderLightingPresetLightAddBox(tab, lights));
    return list;
  }

  function renderLightingPresetLightAddBox(tab, lights) {
    const box = makeElement("section", {
      className: "lighting-preset-light-editor lighting-preset-light-add-box",
    });
    const actions = makeElement("div", { className: "transformation-step-add-actions" });
    for (const type of ["ambient", "directional", "point"]) {
      const button = makeElement("button", { className: "transformation-add-button" });
      button.type = "button";
      button.appendChild(
        createIcon(lightTypeIconName(type), "transformation-add-button-icon"),
      );
      button.appendChild(makeElement("span", { text: `Add ${lightTypeLabel(type)}` }));
      button.addEventListener("click", () => {
        const currentLights = cloneLightingPresetLights(lightingPresetDraft(tab).lights);
        applyLightingPresetDraft(
          tab,
          { lights: [...currentLights, defaultLightingPresetLight(type)] },
          `${lightTypeLabel(type)} light added.`,
        );
      });
      actions.appendChild(button);
    }
    box.appendChild(actions);
    setupLightingPresetLightDropTarget(box, tab, lights, lights.length, {
      internalDropBehavior: "copy",
    });
    return box;
  }

  function renderLightingPresetLightEditor(tab, lights, light, index) {
    const row = makeElement("section", {
      className: `lighting-preset-light-editor lighting-preset-light-${light.type}`,
    });
    const handle = makeIconButton("drag-handle", "Drag to reorder");
    handle.classList.add("lighting-preset-light-drag-handle");
    setupLightingPresetLightDragSource(handle, tab, index);
    row.appendChild(handle);

    const typeCell = makeElement("div", { className: "preset-type-cell" });
    typeCell.appendChild(createIcon(lightTypeIconName(light.type), "preset-type-icon"));
    const typeField = makeElement("label", { className: "structured-field" });
    typeField.appendChild(makeElement("span", { text: "Type" }));
    const typeSelect = makeElement("select", {
      className: "structured-select preset-type-select",
    });
    for (const type of ["ambient", "directional", "point"]) {
      typeSelect.appendChild(new Option(lightTypeLabel(type), type));
    }
    typeSelect.value = light.type;
    typeSelect.addEventListener("change", () => {
      const next = cloneLightingPresetLights(lightingPresetDraft(tab).lights);
      next[index] = defaultLightingPresetLight(typeSelect.value, next[index] || light);
      applyLightingPresetDraft(
        tab,
        { lights: next },
        `${lightTypeLabel(typeSelect.value)} light selected.`,
      );
    });
    typeField.appendChild(typeSelect);
    typeCell.appendChild(typeField);
    row.appendChild(typeCell);

    row.appendChild(renderLightCommonFields(tab, lights, light, index));

    const details = renderLightTypeFields(tab, lights, light, index);
    if (details) {
      row.appendChild(details);
    }

    const removeButton = makeIconButton("trash", "Remove light");
    removeButton.classList.add("danger");
    removeButton.addEventListener("click", () => {
      const next = cloneLightingPresetLights(lightingPresetDraft(tab).lights);
      next.splice(index, 1);
      applyLightingPresetDraft(tab, { lights: next }, "Light removed.");
    });
    row.appendChild(removeButton);
    return row;
  }

  function renderLightCommonFields(tab, lights, light, index) {
    const fields = makeElement("div", { className: "light-common-fields" });
    const colorField = makeElement("label", {
      className: "structured-field light-color-field",
    });
    colorField.appendChild(makeElement("span", { text: "Color" }));
    const colorControls = makeElement("div", { className: "light-color-controls" });
    const colorInput = makeElement("input", { className: "light-color-picker" });
    colorInput.type = "color";
    colorInput.value = normalizeRgbHexColor(light.color) || "#FFFFFF";
    colorInput.addEventListener("input", () => {
      updateLightingPresetLight(tab, lights, index, (nextLight) => {
        nextLight.color = normalizeRgbHexColor(colorInput.value) || "#FFFFFF";
      }, "Light color updated.", { rerender: false });
    });
    colorControls.appendChild(colorInput);
    colorField.appendChild(colorControls);
    fields.appendChild(colorField);

    const intensityField = makeElement("label", { className: "structured-field" });
    intensityField.appendChild(makeElement("span", { text: "Intensity" }));
    const intensityInput = makeElement("input", { className: "structured-input" });
    intensityInput.type = "number";
    intensityInput.min = "0";
    intensityInput.step = "0.05";
    intensityInput.value = light.intensity;
    intensityInput.addEventListener("input", () => {
      updateLightingPresetLight(tab, lights, index, (nextLight) => {
        nextLight.intensity = intensityInput.value;
      }, "Light intensity updated.", { rerender: false });
    });
    intensityField.appendChild(intensityInput);
    fields.appendChild(intensityField);
    if (light.type === "directional" || light.type === "point") {
      const controls = makeElement("div", { className: "light-shadow-fields" });
      controls.appendChild(renderStructuredCheckbox("Cast shadows", light.casts_shadows, (checked) => {
        updateLightingPresetLight(tab, lights, index, (next) => {
          next.casts_shadows = checked;
        }, "Shadow casting updated.");
      }));
      if (light.type === "point" && light.casts_shadows) {
        const excluded = state.project.render_engines.filter(engine => !engine.point_shadows);
        if (excluded.length) controls.append(makeElement("span", {className:"status-line",
          text: "Disable point shadows for " + excluded.map(engine => engine.name).join(", ") + "."}));
      }
      if (light.type === "directional" && light.casts_shadows) {
        controls.appendChild(renderStructuredNumberInput(
          "Angular size (°)", light.angular_size_degrees,
          { min: "0", max: "90", step: "any", title: "Larger lights soften distant shadows. Use 0 for hard shadows." },
          (value) => updateLightingPresetLight(tab, lights, index, (next) => {
            next.angular_size_degrees = value;
          }, "Light size updated.", { rerender: false }),
        ));
      }
      fields.appendChild(controls);
    }
    return fields;
  }

  function renderLightTypeFields(tab, lights, light, index) {
    if (light.type === "ambient") {
      const fields = makeElement("div", {
        className: "light-type-fields light-type-fields-ambient",
      });
      for (const [key, label, title] of [
        ["hemisphere_strength", "Hemisphere strength", "Darken downward-facing surfaces. Use 0 for uniform light."],
        ["occlusion_strength", "Ambient occlusion", "Darken corners and contact areas. Use 0 to disable."],
        ["reflection_strength", "Environment reflections", "Reflect the studio lights on brick surfaces. Use 0 to disable."],
      ]) {
        fields.appendChild(renderStructuredNumberInput(
          label, light[key], { min: "0", max: "1", step: "any", title },
          (value) => updateLightingPresetLight(tab, lights, index, (next) => {
            next[key] = value;
          }, "Ambient light updated.", { rerender: false }),
        ));
      }
      return fields;
    }
    const fields = makeElement("div", {
      className: `light-type-fields light-type-fields-${light.type}`,
    });
    if (light.type === "directional") {
      fields.appendChild(
        renderFormulaGroup("Direction", [
          ["dx", light.direction.dx, (value) =>
            updateLightingPresetLightFormula(tab, lights, index, ["direction", "dx"], value)],
          ["dy", light.direction.dy, (value) =>
            updateLightingPresetLightFormula(tab, lights, index, ["direction", "dy"], value)],
          ["dz", light.direction.dz, (value) =>
            updateLightingPresetLightFormula(tab, lights, index, ["direction", "dz"], value)],
        ]),
      );
      return fields;
    }
    if (light.type === "point") {
      fields.appendChild(
        renderFormulaGroup("Position", [
          ["x", light.position.x, (value) =>
            updateLightingPresetLightFormula(tab, lights, index, ["position", "x"], value)],
          ["y", light.position.y, (value) =>
            updateLightingPresetLightFormula(tab, lights, index, ["position", "y"], value)],
          ["z", light.position.z, (value) =>
            updateLightingPresetLightFormula(tab, lights, index, ["position", "z"], value)],
        ]),
      );
      return fields;
    }
    return null;
  }

  function updateLightingPresetLightFormula(tab, lights, index, path, value) {
    updateLightingPresetLight(tab, lights, index, (light) => {
      setNestedValue(light, path, value);
    }, "Light field updated.", { rerender: false });
  }

  function updateLightingPresetLight(tab, lights, index, updater, status, options = {}) {
    const next = cloneLightingPresetLights(lightingPresetDraft(tab).lights);
    const light = next[index];
    if (!light) {
      return;
    }
    updater(light);
    applyLightingPresetDraft(tab, { lights: next }, status, options);
  }

  function renderLightingPresetLightInsertZone(tab, lights, index) {
    const zone = makeElement("div", { className: "lighting-preset-light-insert-zone" });
    setupLightingPresetLightDropTarget(zone, tab, lights, index);
    return zone;
  }

  function setupLightingPresetLightDropTarget(zone, tab, lights, index, options = {}) {
    const leaveTarget = () => zone.classList.remove("drag-over", "drag-rejected");
    const dropMode = (event) => lightingPresetLightDropMode(event, tab);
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
      if (mode !== "move") {
        return;
      }
      event.preventDefault();
      const payload = lightingPresetLightDropPayload(event);
      if (!payload || payload.tabId !== tab.tabId) {
        return;
      }
      const currentLights = lightingPresetDraft(tab).lights;
      const targetIndex =
        internalDropBehavior === "copy" ? currentLights.length : index;
      applyLightingPresetDraft(
        tab,
        {
          lights:
            internalDropBehavior === "copy"
              ? copyLightingPresetLight(currentLights, payload.index, targetIndex)
              : moveLightingPresetLight(currentLights, payload.index, targetIndex),
        },
        internalDropBehavior === "copy" ? "Light copied." : "Light moved.",
      );
    });
  }

  function renderScenePresetEditor(tab) {
    const draft = scenePresetDraft(tab);
    const fragment = document.createDocumentFragment();

    fragment.appendChild(
      renderSceneAssetReferenceSection(tab, draft, "Camera", "camera-preset"),
    );
    fragment.appendChild(
      renderSceneAssetReferenceSection(tab, draft, "Lighting", "lighting-preset"),
    );
    fragment.append(
      renderSceneAssetReferenceSection(tab, draft, "Preview renderer", "renderer-preset", "previewRendererPresetId", "Pyrender defaults"),
      renderSceneAssetReferenceSection(tab, draft, "Export renderer", "renderer-preset", "exportRendererPresetId", "Use preview renderer"),
      renderSceneEnvironmentEditor(tab, draft),
    );
    fragment.appendChild(renderSceneEdgeEditor(tab, draft));
    return fragment;
  }

  function renderSceneAssetReferenceSection(tab, draft, title, assetType, key, fallback) {
    const section = makeCompanionSection(title);
    const draftKey = key || (assetType === "camera-preset" ? "cameraPresetId" : "lightingPresetId");
    section.appendChild(
      renderEditableAssetReference(tab, {
        assetType,
        value: draft[draftKey],
        required: !fallback,
        placeholder: fallback || `Select ${title.toLowerCase()} preset`,
        onChange: (assetId) => {
          updateScenePresetDraft(
            tab,
            (next) => {
              next[draftKey] = assetId;
            },
            `${title} preset updated.`,
          );
        },
      }),
    );
    const defaults = state.project.studio?.defaults;
    const preset = assetType === "camera-preset" ? defaults?.camera_preset_id :
      assetType === "lighting-preset" ? defaults?.lighting_preset_id : null;
    if (preset && preset !== draft[draftKey]) {
      const apply = makeElement("button", { className: "action-button", text: "Use Studio default (" + preset + ")" });
      apply.onclick = () => updateScenePresetDraft(tab, next => {
        next[draftKey] = preset;
      }, title + " preset updated.");
      section.append(apply);
    }
    return section;
  }

  function renderSceneEnvironmentEditor(tab, draft) {
    const section = makeCompanionSection("Environment");
    const editor = makeElement("div", {
      className: "structured-editor-controls scene-environment-editor",
    });
    editor.appendChild(
      renderStructuredCheckbox(
        "Direct shadows",
        draft.environment.shadowsEnabled,
        (checked) => {
          updateScenePresetDraft(
            tab,
            (next) => {
              next.environment.shadowsEnabled = checked;
            },
            `Shadows ${checked ? "enabled" : "disabled"}.`,
            { rerender: false },
          );
        },
      ),
    );
    editor.appendChild(
      renderStructuredCheckbox("Floor", draft.environment.floorEnabled, (checked) => {
        updateScenePresetDraft(
          tab,
          (next) => {
            next.environment.floorEnabled = checked;
          },
          `Floor ${checked ? "enabled" : "disabled"}.`,
        );
      }),
    );
    if (draft.environment.floorEnabled) {
      const floorFields = makeElement("div", { className: "scene-floor-fields" });
      floorFields.appendChild(
        renderSceneDistanceInput("Offset Z", draft.environment.floorOffsetZ, (value) => {
          updateScenePresetDraft(
            tab,
            (next) => {
              next.environment.floorOffsetZ = {
                ...next.environment.floorOffsetZ,
                value,
              };
            },
            "Floor offset updated.",
            { rerender: false },
          );
        }),
      );
      floorFields.appendChild(
        renderSceneDistanceInput("Padding", draft.environment.floorPadding, (value) => {
          updateScenePresetDraft(
            tab,
            (next) => {
              next.environment.floorPadding = {
                ...next.environment.floorPadding,
                value,
              };
            },
            "Floor padding updated.",
            { rerender: false },
          );
        }),
      );
      editor.appendChild(floorFields);
    }
    section.appendChild(editor);
    return section;
  }

  function renderSceneEdgeEditor(tab, draft) {
    const section = makeCompanionSection("Edges");
    const editor = makeElement("div", { className: "scene-edge-editor" });
    const typeCell = makeElement("div", { className: "preset-type-cell" });
    const typeField = makeElement("label", { className: "structured-field" });
    typeField.appendChild(makeElement("span", { text: "Type" }));
    const typeSelect = makeElement("select", {
      className: "structured-select preset-type-select",
    });
    for (const type of sceneEdgeShadingTypes()) {
      typeSelect.appendChild(new Option(sceneEdgeShadingLabel(type), type));
    }
    typeSelect.value = draft.edgeStyle.shadingType;
    typeSelect.addEventListener("change", () => {
      updateScenePresetDraft(
        tab,
        (next) => {
          next.edgeStyle = defaultSceneEdgeStyle(typeSelect.value, next.edgeStyle);
        },
        `${sceneEdgeShadingLabel(typeSelect.value)} edge shading selected.`,
      );
    });
    typeField.appendChild(typeSelect);
    typeCell.appendChild(typeField);
    editor.appendChild(typeCell);

    const detailFields = makeElement("div", {
      className: `scene-edge-detail-fields scene-edge-detail-${draft.edgeStyle.shadingType}`,
    });
    const specific = renderSceneEdgeShadingFields(tab, draft);
    if (specific) {
      detailFields.appendChild(specific);
    }
    if (draft.edgeStyle.shadingType !== "no-lines") {
      detailFields.appendChild(renderSceneEdgeCommonFields(tab, draft));
    }
    editor.appendChild(detailFields);
    section.appendChild(editor);
    return section;
  }

  function renderSceneEdgeShadingFields(tab, draft) {
    const edge = draft.edgeStyle;
    if (edge.shadingType === "fixed") {
      const fields = makeElement("div", { className: "scene-edge-fixed-fields" });
      const colorField = makeElement("label", {
        className: "structured-field scene-edge-color-field",
      });
      colorField.appendChild(makeElement("span", { text: "Color" }));
      const colorControls = makeElement("div", { className: "scene-edge-color-controls" });
      const colorInput = makeElement("input", { className: "scene-edge-color-picker" });
      colorInput.type = "color";
      colorInput.value = edge.fixedColor;
      colorInput.addEventListener("input", () => {
        updateScenePresetDraft(
          tab,
          (next) => {
            next.edgeStyle.fixedColor = normalizeRgbHexColor(colorInput.value) || "#000000";
          },
          "Edge color updated.",
          { rerender: false },
        );
      });
      colorControls.appendChild(colorInput);
      colorControls.appendChild(renderSceneEdgeFixedSwatch(tab, draft));
      colorField.appendChild(colorControls);
      fields.appendChild(colorField);
      fields.appendChild(
        renderSceneOpacityEditor(tab, edge.fixedOpacity, (opacity) => {
          updateScenePresetDraft(
            tab,
            (next) => {
              next.edgeStyle.fixedOpacity = opacity;
            },
            "Edge opacity updated.",
            { rerender: false },
          );
        }),
      );
      return fields;
    }
    if (edge.shadingType === "relative") {
      return renderStructuredNumberInput(
        "Lightness delta",
        edge.lightnessDelta,
        { min: "-1", max: "1", step: "0.05" },
        (value) => {
          updateScenePresetDraft(
            tab,
            (next) => {
              next.edgeStyle.lightnessDelta = value;
            },
            "Edge lightness updated.",
            { rerender: false },
          );
        },
      );
    }
    if (edge.shadingType === "natural-chamfer") {
      const fields = makeElement("div", {
        className: "scene-edge-no-extra-fields",
      });
      fields.appendChild(
        makeElement("span", {
          className: "transformation-step-no-params",
          text: "Lighting-based edge shading",
        }),
      );
      return fields;
    }
    return makeElement("span", {
      className: "transformation-step-no-params",
      text: "Edges disabled",
    });
  }

  function renderSceneEdgeCommonFields(tab, draft) {
    const fields = makeElement("div", { className: "scene-edge-common-fields" });
    fields.appendChild(
      renderStructuredNumberInput(
        "Crease angle",
        draft.edgeStyle.creaseAngleDegrees,
        { min: "0", max: "180", step: "1" },
        (value) => {
          updateScenePresetDraft(
            tab,
            (next) => {
              next.edgeStyle.creaseAngleDegrees = value;
            },
            "Edge crease angle updated.",
            { rerender: false },
          );
        },
      ),
    );
    fields.appendChild(
      renderStructuredCheckbox(
        "Boundary edges",
        draft.edgeStyle.includeBoundaryEdges,
        (checked) => {
          updateScenePresetDraft(
            tab,
            (next) => {
              next.edgeStyle.includeBoundaryEdges = checked;
            },
            `Boundary edges ${checked ? "enabled" : "disabled"}.`,
            { rerender: false },
          );
        },
      ),
    );
    fields.appendChild(
      renderStructuredNumberInput(
        "Surface offset",
        draft.edgeStyle.surfaceOffsetMm,
        { min: "0", step: "0.01" },
        (value) => {
          updateScenePresetDraft(
            tab,
            (next) => {
              next.edgeStyle.surfaceOffsetMm = value;
            },
            "Edge surface offset updated.",
            { rerender: false },
          );
        },
      ),
    );
    fields.appendChild(
      renderStructuredNumberInput(
        "Width",
        draft.edgeStyle.widthMm ?? "",
        { min: "0", step: "0.01", placeholder: "none" },
        (value) => {
          updateScenePresetDraft(
            tab,
            (next) => {
              next.edgeStyle.widthMm = nullableTextValue(value);
            },
            "Edge width updated.",
            { rerender: false },
          );
        },
      ),
    );
    return fields;
  }

  return { renderCameraPresetEditor, renderLightingPresetEditor, renderManualAdditionSymbolEditor, renderManualRenderStyleSetEditor, renderScenePresetEditor };
}
