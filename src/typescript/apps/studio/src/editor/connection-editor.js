import { directionField, refreshDirection } from "../print-direction.js";
import { draftIdentity, modelField, templateBank } from "../model-controls.js";
import { appendList } from "../append-list.js";
import { coefficientPercentToMaterialValue, defaultDocumentExportOutputIntent, documentExportProfileDraft, variableDraft } from "../assets.js";
import { saveEditorWorkspace } from "../browser.js";
import { brickGeometryConnectionExpanded, connectionPortPlacementDropMode, connectionPortPlacementDropPayload, copyConnectionPortPlacement, insertConnectionPortPrimitivePlacement, moveConnectionPortPlacement, setBrickGeometryConnectionExpanded, setConnectionPortPlacementValue, setupConnectionPortPlacementDragSource } from "../connection-editor.js";
import { makeAssetReferenceAlignedActions, renderFormulaGroup, renderFormulaInput, renderTransformationEditor } from "../controls.js";
import { normalizeSurfaceTexture, renderStructuredNumberInput, makeElement, materialCoefficientToPercent, materialOpacityToPercent, normalizeRgbHexColor, normalizedOpacityPercent, opacityPercentToMaterialValue, titleCase } from "../foundation.js";
import { brickGeometryDraft, cloneBrickGeometryDraft, cloneConnectionPortDraft, connectionPortDraft, connectionPortListProperty, connectionPrimitiveDraft, defaultConnectionPortEnactment, insertBrickGeometryConnection, setupBrickGeometryConnectionDragSource } from "../geometry.js";
import { createIcon } from "../icons.ts";
import { makeCompanionSection, makeIconButton } from "../preview-controls.js";
import { assetDropPayload } from "../structure.js";
import { renderStructuredTextInput, renderStructuredTextarea } from "../style-editor.js";
import { materialDraft } from "../values.js";

export function createConnectionEditor({openAsset, applyBrickGeometryDraft, applyConnectionPortDraft, applyConnectionPrimitiveDraft, applyVariableDraft, renderEditableAssetReference, renderEditor, setupBrickGeometryConnectionDropTarget, setupBrickGeometryConnectionRowDropTarget, updateDocumentExportProfileDraft, updateMaterialDraft}) {
  function renderConnectionPrimitiveEditor(tab) {
    const section = makeCompanionSection("Rotation symmetry");
    const draft = connectionPrimitiveDraft(tab);
    const controls = makeElement("div", {
      className: "structured-editor-controls connection-primitive-editor",
    });

    const typeField = makeElement("label", { className: "structured-field" });
    typeField.appendChild(makeElement("span", { text: "Type" }));
    const typeSelect = makeElement("select", {
      className: "structured-select rotation-symmetry-type-select",
    });
    for (const type of ["continuous", "discrete"]) {
      const option = makeElement("option", { text: titleCase(type) });
      option.value = type;
      option.selected = draft.rotationSymmetryType === type;
      typeSelect.appendChild(option);
    }
    typeSelect.addEventListener("change", () => {
      applyConnectionPrimitiveDraft(
        tab,
        {
          ...connectionPrimitiveDraft(tab),
          rotationSymmetryType: typeSelect.value,
        },
        "Rotation symmetry updated.",
      );
    });
    typeField.appendChild(typeSelect);
    controls.appendChild(typeField);

    if (draft.rotationSymmetryType === "discrete") {
      const countField = makeElement("label", { className: "structured-field" });
      countField.appendChild(makeElement("span", { text: "Rotation count" }));
      const countInput = makeElement("input", {
        className: "structured-input rotation-count-input",
      });
      countInput.type = "number";
      countInput.min = "1";
      countInput.step = "1";
      countInput.value = String(draft.rotationCount);
      countInput.addEventListener("change", () => {
        applyConnectionPrimitiveDraft(
          tab,
          {
            ...connectionPrimitiveDraft(tab),
            rotationSymmetryType: "discrete",
            rotationCount: countInput.value,
          },
          "Rotation count updated.",
        );
      });
      countField.appendChild(countInput);
      controls.appendChild(countField);
    }

    section.appendChild(controls);
    return section;
  }

  function renderConnectionPortEditor(tab) {
    const draft = connectionPortDraft(tab);
    return [
      renderConnectionPortPlacementSection(
        tab,
        draft,
        "provided",
        "Provided primitives",
      ),
      renderConnectionPortPlacementSection(
        tab,
        draft,
        "accepted",
        "Accepted primitives",
      ),
      renderConnectionPortEnactmentsSection(tab, draft),
    ];
  }

  function renderConnectionPortEnactmentsSection(tab, draft) {
    const section = makeCompanionSection("Enactments");
    const list = makeElement("div", {
      className: "connection-port-placement-list connection-port-enactment-list",
    });
    const addBox = makeElement("section", {
      className: "connection-port-enactment-add-box transformation-step-add-box",
    });
    const actions = makeElement("div", { className: "transformation-step-add-actions" });
    const button = makeElement("button", { className: "transformation-add-button" });
    button.type = "button";
    button.appendChild(createIcon("connection-port", "transformation-add-button-icon"));
    button.appendChild(makeElement("span", { text: "Add enactment" }));
    button.addEventListener("click", () => {
      updateConnectionPortDraft(
        tab,
        (next) => {
          next.enactments.push(defaultConnectionPortEnactment());
        },
        "Connection enactment added.",
      );
    });
    actions.appendChild(button);
    addBox.appendChild(actions);
    const append = appendList({
      list, add: addBox, noun: "enactment",
      update: (apply, status) => updateConnectionPortDraft(tab, (next) => apply(next.enactments), status),
    });
    for (const [index, enactment] of (draft.enactments || []).entries()) {
      const row = renderConnectionPortEnactmentEditor(tab, draft, enactment, index);
      append(row, row.querySelector(".connection-port-enactment-header"), index);
    }
    list.appendChild(addBox);
    section.appendChild(list);
    return section;
  }

  function renderConnectionPortEnactmentEditor(tab, draft, enactment, index) {
    const row = makeElement("section", { className: "connection-port-enactment" });
    const header = makeElement("div", { className: "connection-port-enactment-header" });
    const nameField = makeElement("label", { className: "structured-field" });
    nameField.appendChild(makeElement("span", { text: "Name" }));
    const nameInput = makeElement("input", {
      className: "structured-input connection-port-enactment-name-input",
    });
    nameInput.value = enactment.name || "";
    nameInput.placeholder = "Default";
    nameInput.addEventListener("change", () => {
      updateConnectionPortEnactment(
        tab,
        draft,
        index,
        (nextEnactment) => {
          nextEnactment.name = nameInput.value.trim();
        },
        "Connection enactment name updated.",
      );
    });
    nameField.appendChild(nameInput);
    header.appendChild(nameField);
    const roleField = makeElement("label", { className: "structured-field" });
    roleField.appendChild(makeElement("span", { text: "Role" }));
    const roleSelect = makeElement("select", { className: "structured-select" });
    for (const role of ["provider", "acceptor"]) {
      const option = makeElement("option", { text: titleCase(role) });
      option.value = role;
      option.selected = enactment.subjectRole === role;
      roleSelect.appendChild(option);
    }
    roleSelect.addEventListener("change", () => {
      updateConnectionPortEnactment(
        tab,
        draft,
        index,
        (nextEnactment) => {
          nextEnactment.subjectRole = roleSelect.value;
        },
        "Connection enactment role updated.",
      );
    });
    roleField.appendChild(roleSelect);
    header.appendChild(roleField);
    const removeButton = makeIconButton("trash", "Remove enactment");
    removeButton.classList.add("danger");
    removeButton.addEventListener("click", () => {
      updateConnectionPortDraft(
        tab,
        (next) => {
          next.enactments.splice(index, 1);
        },
        "Connection enactment removed.",
      );
    });
    header.appendChild(removeButton);
    row.appendChild(header);
    const steps = renderTransformationEditor(tab, {
      scopeKey: `${tab.tabId}:connection-port-enactment:${index}`,
      steps: enactment.steps,
      getSteps: () => connectionPortDraft(tab).enactments[index]?.steps || [],
      onChange: (steps, status, options = {}) => {
        updateConnectionPortEnactment(
          tab,
          draft,
          index,
          (nextEnactment) => {
            nextEnactment.steps = steps;
          },
          status,
          options,
        );
      },
    });
    const transformation = makeElement("div", {
      className: "connection-port-enactment-transformation",
    });
    transformation.appendChild(steps);
    row.appendChild(transformation);
    return row;
  }

  function renderConnectionPortPlacementSection(tab, draft, listKey, title) {
    const section = makeCompanionSection(title);
    const placements = draft[connectionPortListProperty(listKey)] || [];
    const list = makeElement("div", {
      className: `connection-port-placement-list connection-port-placement-list-${listKey}`,
    });
    for (const [index, placement] of placements.entries()) {
      list.appendChild(
        renderConnectionPortPlacementInsertZone(tab, draft, listKey, index),
      );
      list.appendChild(
        renderConnectionPortPlacementEditor(tab, draft, listKey, placement, index),
      );
    }
    list.appendChild(renderConnectionPortPlacementAddBox(tab, draft, listKey, placements));
    section.appendChild(list);
    return section;
  }

  function renderConnectionPortPlacementAddBox(tab, draft, listKey, placements) {
    const box = makeElement("section", {
      className: "connection-port-placement connection-port-placement-add-box",
    });
    const actions = makeElement("div", { className: "transformation-step-add-actions" });
    const button = makeElement("button", { className: "transformation-add-button" });
    button.type = "button";
    button.appendChild(
      createIcon("connection-primitive", "transformation-add-button-icon"),
    );
    button.appendChild(makeElement("span", { text: "Add primitive" }));
    button.addEventListener("click", () => {
      const currentDraft = connectionPortDraft(tab);
      applyConnectionPortDraft(
        tab,
        insertConnectionPortPrimitivePlacement(
          currentDraft,
          listKey,
          currentDraft[connectionPortListProperty(listKey)].length,
          "",
        ),
        "Connection primitive placement added.",
      );
    });
    actions.appendChild(button);
    box.appendChild(actions);
    setupConnectionPortPlacementDropTarget(
      box,
      tab,
      draft,
      listKey,
      placements.length,
      { internalDropBehavior: "copy" },
    );
    return box;
  }

  function renderConnectionPortPlacementEditor(tab, draft, listKey, placement, index) {
    const row = makeElement("section", { className: "connection-port-placement" });
    const handle = makeIconButton("drag-handle", "Drag to reorder");
    handle.classList.add("connection-port-placement-drag-handle");
    setupConnectionPortPlacementDragSource(handle, tab, listKey, index);
    row.appendChild(handle);

    row.appendChild(
      renderEditableAssetReference(tab, {
        assetType: "connection-primitive",
        value: placement.primitiveId,
        required: true,
        placeholder: "Select connection primitive",
        onChange: (assetId) => {
          updateConnectionPortPlacement(
            tab,
            draft,
            listKey,
            index,
            (nextPlacement) => {
              nextPlacement.primitiveId = assetId;
            },
            "Connection primitive reference updated.",
          );
        },
      }),
    );
    row.appendChild(makeElement("div", { className: "connection-port-placement-separator" }));
    row.appendChild(
      renderFormulaGroup("Frame origin", [
        ["x", placement.frame.origin.x, (value) =>
          updateConnectionPortPlacementFormula(
            tab,
            draft,
            listKey,
            index,
            ["frame", "origin", "x"],
            value,
          )],
        ["y", placement.frame.origin.y, (value) =>
          updateConnectionPortPlacementFormula(
            tab,
            draft,
            listKey,
            index,
            ["frame", "origin", "y"],
            value,
          )],
        ["z", placement.frame.origin.z, (value) =>
          updateConnectionPortPlacementFormula(
            tab,
            draft,
            listKey,
            index,
            ["frame", "origin", "z"],
            value,
          )],
      ]),
    );
    row.appendChild(makeElement("div", { className: "connection-port-placement-separator" }));
    row.appendChild(
      renderFormulaGroup("Frame direction", [
        ["dx", placement.frame.direction.dx, (value) =>
          updateConnectionPortPlacementFormula(
            tab,
            draft,
            listKey,
            index,
            ["frame", "direction", "dx"],
            value,
          )],
        ["dy", placement.frame.direction.dy, (value) =>
          updateConnectionPortPlacementFormula(
            tab,
            draft,
            listKey,
            index,
            ["frame", "direction", "dy"],
            value,
          )],
        ["dz", placement.frame.direction.dz, (value) =>
          updateConnectionPortPlacementFormula(
            tab,
            draft,
            listKey,
            index,
            ["frame", "direction", "dz"],
            value,
          )],
      ]),
    );
    row.appendChild(makeElement("div", { className: "connection-port-placement-separator" }));
    row.appendChild(
      renderFormulaGroup("Reference direction", [
        ["dx", placement.frame.referenceDirection.dx, (value) =>
          updateConnectionPortPlacementFormula(
            tab,
            draft,
            listKey,
            index,
            ["frame", "referenceDirection", "dx"],
            value,
          )],
        ["dy", placement.frame.referenceDirection.dy, (value) =>
          updateConnectionPortPlacementFormula(
            tab,
            draft,
            listKey,
            index,
            ["frame", "referenceDirection", "dy"],
            value,
          )],
        ["dz", placement.frame.referenceDirection.dz, (value) =>
          updateConnectionPortPlacementFormula(
            tab,
            draft,
            listKey,
            index,
            ["frame", "referenceDirection", "dz"],
            value,
          )],
      ]),
    );
    row.appendChild(makeElement("div", { className: "connection-port-placement-separator" }));
    row.appendChild(
      renderFormulaGroup("Rotation", [
        ["angle", placement.rotationOffset, (value) =>
          updateConnectionPortPlacementFormula(
            tab,
            draft,
            listKey,
            index,
            ["rotationOffset"],
            value,
          )],
      ]),
    );

    const removeButton = makeIconButton("trash", "Remove primitive placement");
    removeButton.classList.add("danger");
    removeButton.addEventListener("click", () => {
      updateConnectionPortDraft(
        tab,
        (next) => {
          next[connectionPortListProperty(listKey)].splice(index, 1);
        },
        "Connection primitive placement removed.",
      );
    });
    row.appendChild(makeAssetReferenceAlignedActions(removeButton));
    return row;
  }

  function updateConnectionPortPlacementFormula(
    tab,
    draft,
    listKey,
    index,
    path,
    value,
  ) {
    updateConnectionPortPlacement(
      tab,
      draft,
      listKey,
      index,
      (placement) => setConnectionPortPlacementValue(placement, path, value),
      "Connection primitive placement updated.",
      { rerender: false },
    );
  }

  function updateConnectionPortPlacement(
    tab,
    draft,
    listKey,
    index,
    updater,
    status,
    options = {},
  ) {
    const next = cloneConnectionPortDraft(connectionPortDraft(tab));
    const placement = next[connectionPortListProperty(listKey)]?.[index];
    if (!placement) {
      return;
    }
    updater(placement);
    applyConnectionPortDraft(tab, next, status, options);
  }

  function updateConnectionPortEnactment(
    tab,
    draft,
    index,
    updater,
    status,
    options = {},
  ) {
    const next = cloneConnectionPortDraft(connectionPortDraft(tab));
    const enactment = next.enactments?.[index];
    if (!enactment) {
      return;
    }
    updater(enactment);
    applyConnectionPortDraft(tab, next, status, options);
  }

  function updateConnectionPortDraft(tab, updater, status, options = {}) {
    const next = cloneConnectionPortDraft(connectionPortDraft(tab));
    updater(next);
    applyConnectionPortDraft(tab, next, status, options);
  }

  function renderConnectionPortPlacementInsertZone(
    tab,
    draft,
    listKey,
    index,
  ) {
    const zone = makeElement("div", {
      className: "connection-port-placement-insert-zone",
    });
    setupConnectionPortPlacementDropTarget(zone, tab, draft, listKey, index);
    return zone;
  }

  function setupConnectionPortPlacementDropTarget(
    zone,
    tab,
    draft,
    listKey,
    index,
    options = {},
  ) {
    const leaveTarget = () => {
      zone.classList.remove("drag-over", "drag-rejected");
    };
    const dropMode = (event) => connectionPortPlacementDropMode(event, tab);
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
      event.stopPropagation();
      if (mode === "move") {
        const payload = connectionPortPlacementDropPayload(event);
        if (!payload || payload.tabId !== tab.tabId) {
          return;
        }
        const currentDraft = connectionPortDraft(tab);
        const targetIndex =
          internalDropBehavior === "copy"
            ? currentDraft[connectionPortListProperty(listKey)].length
            : index;
        applyConnectionPortDraft(
          tab,
          internalDropBehavior === "copy"
            ? copyConnectionPortPlacement(
                currentDraft,
                payload.listKey,
                payload.index,
                listKey,
                targetIndex,
              )
            : moveConnectionPortPlacement(
                currentDraft,
                payload.listKey,
                payload.index,
                listKey,
                targetIndex,
              ),
          internalDropBehavior === "copy"
            ? "Connection primitive placement copied."
            : "Connection primitive placement moved.",
        );
        return;
      }
      const payload = assetDropPayload(event);
      if (!payload || payload.asset_type !== "connection-primitive") {
        return;
      }
      applyConnectionPortDraft(
        tab,
        insertConnectionPortPrimitivePlacement(
          connectionPortDraft(tab),
          listKey,
          index,
          payload.asset_id,
        ),
        "Connection primitive placement added.",
      );
    });
  }

  function renderBrickGeometryEditor(tab) {
    const draft = brickGeometryDraft(tab);
    const fragment = document.createDocumentFragment();

    const modelSection = makeCompanionSection("Model");
    if (tab.creation) modelSection.append(draftIdentity(tab));
    modelSection.append(modelField(tab, draft.filename, filename => {
      if (tab.creation) tab.creation.filename = filename;
      updateBrickGeometryDraft(tab, draft, next => {
        next.filename = filename;
      }, "Model filename updated.");
    }));
    modelSection.append(directionField(draft.print_direction, true, (direction) => {
      updateBrickGeometryDraft(tab, draft, next => {
        next.print_direction = direction;
      }, "Print direction updated.", { rerender: false, onApplied: () => refreshDirection(tab) });
    }));
    modelSection.append(renderRounding(draft.bevel_radius_mm, true, (value, rerender) =>
      updateBrickGeometryDraft(tab, draft, next => {
        next.bevel_radius_mm = value;
      }, "Edge rounding updated.", {rerender})));
    fragment.appendChild(modelSection);

    const offsetSection = makeCompanionSection("Offset");
    offsetSection.appendChild(
      renderTransformationEditor(tab, {
        scopeKey: `${tab.tabId}:brick-geometry-offset`,
        steps: draft.offsetSteps,
        getSteps: () => brickGeometryDraft(tab).offsetSteps,
        onChange: (steps, status, options = {}) =>
          updateBrickGeometryDraft(
            tab,
            draft,
            (next) => {
              next.offsetSteps = steps;
            },
            status,
            options,
          ),
      }),
    );
    fragment.appendChild(offsetSection);
    fragment.append(templateBank(tab, steps => {
      updateBrickGeometryDraft(tab, draft, next => {
        next.offsetSteps.push(...steps);
      }, "Template steps appended.");
    }, openAsset));

    const portsSection = makeCompanionSection("Connection ports");
    portsSection.appendChild(renderBrickGeometryConnectionList(tab, draft));
    fragment.appendChild(portsSection);
    return fragment;
  }

  function renderBrickGeometryConnectionList(tab, draft) {
    const list = makeElement("div", { className: "brick-geometry-connection-list" });
    for (const [index, connection] of draft.connections.entries()) {
      list.appendChild(renderBrickGeometryConnectionInsertZone(tab, draft, index));
      list.appendChild(renderBrickGeometryConnectionEditor(tab, draft, connection, index));
    }
    list.appendChild(renderBrickGeometryConnectionAddBox(tab, draft));
    return list;
  }

  function renderBrickGeometryConnectionAddBox(tab, draft) {
    const box = makeElement("section", {
      className: "brick-geometry-connection-editor brick-geometry-connection-add-box",
    });
    const actions = makeElement("div", { className: "transformation-step-add-actions" });
    const button = makeElement("button", { className: "transformation-add-button" });
    button.type = "button";
    button.appendChild(createIcon("connection-port", "transformation-add-button-icon"));
    button.appendChild(makeElement("span", { text: "Add connection port" }));
    button.addEventListener("click", () => {
      const currentDraft = brickGeometryDraft(tab);
      applyBrickGeometryDraft(
        tab,
        insertBrickGeometryConnection(currentDraft, currentDraft.connections.length, ""),
        "Connection port added.",
      );
    });
    actions.appendChild(button);
    box.appendChild(actions);
    setupBrickGeometryConnectionDropTarget(box, tab, draft, draft.connections.length, {
      internalDropBehavior: "copy",
    });
    return box;
  }

  function renderBrickGeometryConnectionEditor(tab, draft, connection, index) {
    const expanded = brickGeometryConnectionExpanded(tab, connection);
    const row = makeElement("section", {
      className: `brick-geometry-connection-editor${expanded ? " expanded" : ""}`,
    });
    const header = makeElement("div", {
      className: "brick-geometry-connection-header",
    });

    const handle = makeIconButton("drag-handle", "Drag to reorder");
    handle.classList.add("brick-geometry-connection-drag-handle");
    setupBrickGeometryConnectionDragSource(handle, tab, index);
    header.appendChild(handle);

    const nameField = makeElement("label", {
      className: "structured-field brick-geometry-connection-name-field",
    });
    nameField.appendChild(makeElement("span", { text: "Name" }));
    const nameInput = makeElement("input", {
      className: "structured-input brick-geometry-connection-name-input",
    });
    nameInput.type = "text";
    nameInput.value = connection.name;
    const highlight = detail => document.querySelector(".port-arrows")
      ?.dispatchEvent(new CustomEvent("port-highlight", { detail }));
    row.addEventListener("mouseenter", () => highlight(nameInput.value));
    row.addEventListener("mouseleave", () => highlight(null));
    nameInput.addEventListener("input", () => {
      updateBrickGeometryConnection(
        tab,
        draft,
        index,
        (nextConnection) => {
          nextConnection.name = nameInput.value;
        },
        "Connection name updated.",
        { rerender: false },
      );
    });
    nameField.appendChild(nameInput);
    header.appendChild(nameField);

    header.appendChild(
      renderEditableAssetReference(tab, {
        assetType: "connection-port",
        value: connection.connectionPortId,
        required: true,
        placeholder: "Select connection port",
        onChange: (assetId) => {
          updateBrickGeometryConnection(
            tab,
            draft,
            index,
            (nextConnection) => {
              nextConnection.connectionPortId = assetId;
            },
            "Connection port reference updated.",
          );
        },
      }),
    );

    const expandButton = makeIconButton(
      "transform-template",
      expanded ? "Collapse transformation" : "Expand transformation",
    );
    expandButton.classList.add("brick-geometry-connection-transform-toggle");
    expandButton.classList.toggle("active", expanded);
    expandButton.setAttribute("aria-pressed", expanded ? "true" : "false");
    expandButton.setAttribute("aria-expanded", String(expanded));
    expandButton.addEventListener("click", () => {
      setBrickGeometryConnectionExpanded(tab, connection.uiKey, !expanded);
      renderEditor();
      saveEditorWorkspace();
    });

    const removeButton = makeIconButton("trash", "Remove connection port");
    removeButton.classList.add("danger");
    removeButton.addEventListener("click", () => {
      updateBrickGeometryDraft(
        tab,
        draft,
        (next) => {
          next.connections.splice(index, 1);
        },
        "Connection port removed.",
      );
    });
    header.appendChild(makeAssetReferenceAlignedActions(expandButton, removeButton));
    row.appendChild(header);

    if (expanded) {
      const transform = makeElement("div", {
        className: "brick-geometry-connection-transformation",
      });
      transform.appendChild(
        renderTransformationEditor(tab, {
          scopeKey: `${tab.tabId}:brick-geometry-connection:${connection.uiKey}`,
          steps: connection.offsetSteps,
          getSteps: () => brickGeometryDraft(tab).connections[index]?.offsetSteps || [],
          onChange: (steps, status, options = {}) =>
            updateBrickGeometryConnection(
              tab,
              draft,
              index,
              (nextConnection) => {
                nextConnection.offsetSteps = steps;
              },
              status,
              options,
            ),
        }),
      );
      row.appendChild(transform);
    }

    setupBrickGeometryConnectionRowDropTarget(row, tab, draft, index);
    return row;
  }

  function renderBrickGeometryConnectionInsertZone(tab, draft, index) {
    const zone = makeElement("div", {
      className: "brick-geometry-connection-insert-zone",
    });
    setupBrickGeometryConnectionDropTarget(zone, tab, draft, index);
    return zone;
  }

  function updateBrickGeometryConnection(tab, draft, index, updater, status, options = {}) {
    updateBrickGeometryDraft(
      tab,
      draft,
      (next) => {
        const connection = next.connections[index];
        if (connection) {
          updater(connection);
        }
      },
      status,
      options,
    );
  }

  function updateBrickGeometryDraft(tab, draft, updater, status, options = {}) {
    const next = cloneBrickGeometryDraft(brickGeometryDraft(tab));
    updater(next);
    applyBrickGeometryDraft(tab, next, status, options);
  }

  function renderMaterialEditor(tab) {
    const section = makeCompanionSection("Material");
    const draft = materialDraft(tab);
    const editor = makeElement("div", {
      className: "structured-editor-controls material-editor",
    });

    editor.appendChild(
      renderStructuredTextInput("Type", draft.type, (value) => {
        updateMaterialDraft(
          tab,
          (next) => {
            next.type = value;
          },
          "Material type updated.",
          { rerender: false },
        );
      }),
    );

    const colorField = makeElement("label", {
      className: "structured-field material-color-field",
    });
    colorField.appendChild(makeElement("span", { text: "Color" }));
    const colorControls = makeElement("div", { className: "material-color-controls" });
    const colorInput = makeElement("input", { className: "material-color-picker" });
    colorInput.type = "color";
    colorInput.value = draft.color;
    colorInput.addEventListener("input", () => {
      updateMaterialDraft(
        tab,
        (next) => {
          next.color = normalizeRgbHexColor(colorInput.value) || "#FFFFFF";
        },
        "Material color updated.",
        { rerender: false },
      );
    });
    colorControls.appendChild(colorInput);
    colorField.appendChild(colorControls);
    editor.appendChild(colorField);

    editor.appendChild(renderMaterialOpacityEditor(tab, draft));
    editor.appendChild(
      renderMaterialCoefficientEditor(tab, draft, {
        label: "Metallic",
        field: "metallic",
        fallback: 0,
        status: "Material metallic coefficient updated.",
      }),
    );
    editor.appendChild(
      renderMaterialCoefficientEditor(tab, draft, {
        label: "Roughness",
        field: "roughness",
        fallback: 0.65,
        status: "Material roughness coefficient updated.",
      }),
    );
    editor.appendChild(
      renderMaterialCoefficientEditor(tab, draft, {
        label: "Specular strength",
        field: "specular_strength",
        fallback: 0.5,
        status: "Surface reflection strength updated.",
      }),
    );
    section.appendChild(editor);
    section.appendChild(makeElement("p", { className: "status-line",
      text: "50% gives the natural reflection strength. Lower roughness sharpens reflections.",
    }));

    const vendor = makeCompanionSection("Vendor info");
    const vendorEditor = makeElement("div", {
      className: "structured-editor-controls material-vendor-editor",
    });
    vendorEditor.appendChild(
      renderStructuredTextInput(
        "Vendor name",
        draft.vendorInfo.vendorName,
        (value) => {
          updateMaterialDraft(
            tab,
            (next) => {
              next.vendorInfo.vendorName = value;
            },
            "Vendor name updated.",
            { rerender: false },
          );
        },
      ),
    );
    vendorEditor.appendChild(
      renderStructuredTextInput(
        "Material ID",
        draft.vendorInfo.vendorMaterialId,
        (value) => {
          updateMaterialDraft(
            tab,
            (next) => {
              next.vendorInfo.vendorMaterialId = value;
            },
            "Vendor material ID updated.",
            { rerender: false },
          );
        },
      ),
    );
    vendorEditor.appendChild(
      renderStructuredTextInput(
        "Material name",
        draft.vendorInfo.vendorMaterialName,
        (value) => {
          updateMaterialDraft(
            tab,
            (next) => {
              next.vendorInfo.vendorMaterialName = value;
            },
            "Vendor material name updated.",
            { rerender: false },
          );
        },
      ),
    );
    vendor.appendChild(vendorEditor);
    const fragment = document.createDocumentFragment();
    fragment.appendChild(section);
    fragment.appendChild(renderTransmission(tab, draft));
    const finish = makeCompanionSection("Surface finish");
    finish.append(renderRounding(draft.bevel_radius_mm, false, (value, rerender) =>
      updateMaterialDraft(tab, next => {
        next.bevel_radius_mm = value;
      }, "Edge rounding updated.", {rerender})));
    fragment.appendChild(finish);
    fragment.appendChild(renderSurfaceTexture(tab, draft));
    fragment.appendChild(renderPrintLayers(tab, draft));
    fragment.appendChild(renderSpecks(tab, draft));
    fragment.appendChild(vendor);
    return fragment;
  }

  function renderTransmission(tab, draft) {
    const section = makeCompanionSection("Light transmission");
    const fields = makeElement("div", { className: "structured-editor-controls material-editor" });
    const label = makeElement("label", { className: "structured-field" });
    const mode = makeElement("select", { className: "structured-input" });
    mode.append(new Option("Off", "off"), new Option("On", "on"));
    mode.value = draft.transmission ? "on" : "off";
    mode.onchange = () => {
      updateMaterialDraft(tab, (next) => {
        next.transmission = mode.value === "on" ? { weight: 0.9, ior: 1.47, haze: 0 } : null;
      }, "Light transmission updated.", { rerender: false });
      // Keep newly focused numeric inputs mounted when the source response arrives.
      section.replaceWith(renderTransmission(tab, materialDraft(tab)));
    };
    label.append(makeElement("span", { text: "Transmission" }), mode);
    fields.appendChild(label);
    if (draft.transmission) {
      for (const [key, title, min, max] of [
        ["weight", "Transmission weight", "0", "1"],
        ["ior", "Index of refraction", "1", "3"],
        ["haze", "Transmission haze", "0", "1"],
      ]) {
        fields.appendChild(renderStructuredNumberInput(title, draft.transmission[key] ?? 0,
          { min, max, step: "any" }, (value) => updateMaterialDraft(tab, (next) => {
            next.transmission[key] = Number(value);
          }, "Light transmission updated.", { rerender: false })));
      }
    }
    section.appendChild(fields);
    if (draft.transmission) {
      section.appendChild(makeElement("p", { className: "status-line",
        text: "Haze (0–1) blurs the view through the material while keeping the front surface glossy. Roughness also softens reflections.",
      }));
    }
    return section;
  }

  function renderRounding(radius, geometry, update) {
    const controls = makeElement("div", {className: "structured-editor-controls material-editor"});
    const field = makeElement("label", {className: "structured-field"});
    const mode = makeElement("select", {className: "structured-input"});
    mode.add(new Option(geometry ? "From material" : "Default (0.12 mm)", "inherit"));
    mode.add(new Option("Disabled", "off"));
    mode.add(new Option("Custom", "custom"));
    mode.value = radius == null ? "inherit" : radius === 0 ? "off" : "custom";
    mode.onchange = () => update(mode.value === "inherit" ? null : mode.value === "off" ? 0 : 0.12, true);
    field.append(makeElement("span", {text:"Edge rounding"}), mode);
    controls.append(field);
    if (mode.value === "custom") {
      const row = makeElement("div", {className: "structured-field material-coefficient-field"});
      row.append(makeElement("span", {text:"Bevel radius (mm)"}));
      const pair = makeElement("div", {className:"material-opacity-controls"});
      const slider = makeElement("input", {className:"material-opacity-slider"});
      const number = makeElement("input", {className:"structured-input material-opacity-number"});
      slider.type = "range";
      number.type = "number";
      slider.min = number.min = "0";
      slider.max = String(Math.max(1, radius));
      slider.step = number.step = "0.01";
      slider.value = number.value = String(radius);
      slider.setAttribute("aria-label", "Bevel radius slider");
      number.setAttribute("aria-label", "Bevel radius (mm)");
      slider.oninput = () => {
        number.value = slider.value;
        update(slider.valueAsNumber, false);
      };
      number.oninput = () => {
        if (!(number.valueAsNumber >= 0)) return;
        slider.max = String(Math.max(1, number.valueAsNumber));
        slider.value = number.value;
        update(number.valueAsNumber, false);
      };
      slider.onchange = number.onchange = () => {
        if (number.valueAsNumber === 0) update(0, true);
        else if (!(number.valueAsNumber > 0)) number.value = slider.value;
      };
      pair.append(slider, number);
      row.append(pair);
      controls.append(row);
    }
    controls.title = geometry
      ? "Override the simulated radius for every part of this geometry. The model stays unchanged."
      : "Simulate rounded edges unless the brick geometry supplies its own radius.";
    return controls;
  }

  function renderPrintLayers(tab, draft) {
    const section = makeCompanionSection("Print layers");
    const fields = makeElement("div", { className: "structured-editor-controls material-editor" });
    const layers = draft.print_layers;
    function select(title, value, options, update) {
      const field = makeElement("label", { className: "structured-field" });
      const input = makeElement("select", { className: "structured-input" });
      for (const [label, key] of options) input.append(new Option(label, key));
      input.value = value;
      input.onchange = () => updateMaterialDraft(tab, (next) => {
        update(next, input.value);
      }, "Print layers updated.");
      field.append(makeElement("span", { text: title }), input);
      fields.appendChild(field);
    }
    select("Layers", layers?.enabled ? "on" : "off", [["Off", "off"], ["On", "on"]], (next, value) => {
      next.print_layers = { ...next.print_layers, enabled: value === "on" };
    });
    if (layers?.enabled) {
      for (const [key, title, min, max] of [
        ["layer_height_mm", "Layer height (mm)", "0.001", "10"],
        ["strength", "Layer strength", "0", "5"],
      ]) {
        fields.appendChild(renderStructuredNumberInput(title, layers[key],
          { min, max, step: "any" }, (value) => updateMaterialDraft(tab, (next) => {
            next.print_layers[key] = Number(value);
          }, "Print layers updated.", { rerender: false })));
      }
      fields.append(directionField(layers.direction, false, (direction) => {
        updateMaterialDraft(tab, next => {
          next.print_layers.direction = direction;
        }, "Default print direction updated.", { rerender: false, onApplied: () => refreshDirection(tab) });
      }));
    }
    section.appendChild(fields);
    section.appendChild(makeElement("p", { className: "status-line",
      text: "A geometry can override this direction. Turning layers off keeps your settings.",
    }));
    return section;
  }

  function renderSurfaceTexture(tab, draft) {
    const section = makeCompanionSection("Surface texture");
    const fields = makeElement("div", { className: "structured-editor-controls material-editor" });
    const field = makeElement("label", { className: "structured-field" });
    field.appendChild(makeElement("span", { text: "Finish" }));
    const mode = makeElement("select", { className: "structured-input" });
    mode.append(new Option("Automatic", "auto"), new Option("Smooth", "smooth"), new Option("Fine grain", "grain"));
    mode.title = "Automatic applies fine grain to opaque PLA and leaves other materials smooth.";
    const texture = draft.surface_texture;
    mode.value = !texture ? "auto" : texture.enabled ? "grain" : "smooth";
    mode.onchange = () => updateMaterialDraft(tab, (next) => {
      next.surface_texture = mode.value === "auto" ? null : normalizeSurfaceTexture({
        ...next.surface_texture, enabled: mode.value === "grain",
      });
    }, "Surface texture updated.");
    field.appendChild(mode);
    fields.appendChild(field);
    if (texture?.enabled) {
      for (const [key, label] of [
        ["scale_mm", "Grain size (mm)"],
        ["color_variation", "Color variation"],
        ["roughness_variation", "Roughness variation"],
        ["normal_strength", "Normal strength"],
      ]) {
        const range = key === "scale_mm" ? { min: "0.001", max: "1000" } : { min: "0", max: "1" };
        fields.appendChild(renderStructuredNumberInput(label, texture[key], { ...range, step: "any" },
          (value) => updateMaterialDraft(tab, (next) => {
            next.surface_texture[key] = Number(value);
          }, "Surface texture updated.", { rerender: false }),
        ));
      }
    }
    section.appendChild(fields);
    return section;
  }

  function renderSpecks(tab, draft) {
    const section = makeCompanionSection("Specks");
    const list = makeElement("div", { className: "material-specks" });
    const add = makeElement("button", { className: "transformation-add-button", text: "Add speck" });
    add.type = "button";
    const update = (apply, status, options = {}) =>
      updateMaterialDraft(tab, (next) => apply(next.specks), status, options);
    add.onclick = () => update((items) => {
      items.push({ color: "#FFFFFF", size: 0.25, coverage: 0.05 });
    }, "Speck added.");
    const append = appendList({ list, add, noun: "speck", update });
    draft.specks.forEach((item, index) => {
      const row = makeElement("div", { className: "material-speck-row" });
      for (const [key, title] of [["color", "Color"], ["size", "Size (mm)"], ["coverage", "Coverage (%)"]]) {
        const label = makeElement("label", { className: "structured-field" });
        label.appendChild(makeElement("span", { text: title }));
        const color = key === "color";
        const percent = key === "coverage";
        const input = makeElement("input", { className: color ? "material-color-picker" : "structured-input" });
        input.type = color ? "color" : "number";
        if (!color) {
          input.step = "any";
          input.min = "0";
          input.required = true;
          if (percent) input.max = "100";
        }
        input.value = percent ? String(Number((item.coverage * 100).toPrecision(12))) : String(item[key]);
        // A partially typed decimal (for example "0.") is not a valid diameter.
        input.addEventListener(color ? "input" : "change", () => {
          const value = color ? input.value : input.valueAsNumber / (percent ? 100 : 1);
          update((items) => { items[index][key] = value; }, "Speck updated.", { rerender: false });
        });
        label.appendChild(input);
        row.appendChild(label);
      }
      const remove = makeIconButton("trash", "Remove speck");
      remove.onclick = () => update((items) => items.splice(index, 1), "Speck removed.");
      row.appendChild(remove);
      append(row, row, index);
    });
    list.appendChild(add);
    section.appendChild(list);
    return section;
  }

  function renderMaterialOpacityEditor(tab, draft) {
    const field = makeElement("label", {
      className: "structured-field material-opacity-field",
    });
    field.appendChild(makeElement("span", { text: "Opacity" }));
    const controls = makeElement("div", { className: "material-opacity-controls" });
    const percent = materialOpacityToPercent(draft.opacity);
    const slider = makeElement("input", { className: "material-opacity-slider" });
    slider.type = "range";
    slider.min = "0";
    slider.max = "100";
    slider.step = "1";
    slider.value = String(percent);
    const number = makeElement("input", { className: "structured-input material-opacity-number" });
    number.type = "number";
    number.min = "0";
    number.max = "100";
    number.step = "1";
    number.value = String(percent);
    const updateOpacity = (rawValue) => {
      const nextPercent = normalizedOpacityPercent(rawValue);
      slider.value = String(nextPercent);
      number.value = String(nextPercent);
      updateMaterialDraft(
        tab,
        (next) => {
          next.opacity = opacityPercentToMaterialValue(nextPercent);
        },
        "Material opacity updated.",
        { rerender: false },
      );
    };
    slider.addEventListener("input", () => updateOpacity(slider.value));
    number.addEventListener("input", () => updateOpacity(number.value));
    controls.appendChild(slider);
    controls.appendChild(number);
    controls.appendChild(makeElement("span", { className: "material-opacity-percent", text: "%" }));
    field.appendChild(controls);
    return field;
  }

  function renderMaterialCoefficientEditor(tab, draft, config) {
    const field = makeElement("label", {
      className: "structured-field material-coefficient-field",
    });
    field.appendChild(makeElement("span", { text: config.label }));
    const controls = makeElement("div", { className: "material-opacity-controls" });
    const percent = materialCoefficientToPercent(draft[config.field], config.fallback);
    const slider = makeElement("input", { className: "material-opacity-slider" });
    slider.type = "range";
    slider.min = "0";
    slider.max = "100";
    slider.step = "1";
    slider.value = String(percent);
    const number = makeElement("input", {
      className: "structured-input material-opacity-number",
    });
    number.type = "number";
    number.min = "0";
    number.max = "100";
    number.step = "1";
    number.value = String(percent);
    const updateCoefficient = (rawValue) => {
      const nextPercent = normalizedOpacityPercent(rawValue);
      slider.value = String(nextPercent);
      number.value = String(nextPercent);
      updateMaterialDraft(
        tab,
        (next) => {
          next[config.field] = coefficientPercentToMaterialValue(nextPercent);
        },
        config.status,
        { rerender: false },
      );
    };
    slider.addEventListener("input", () => updateCoefficient(slider.value));
    number.addEventListener("input", () => updateCoefficient(number.value));
    controls.appendChild(slider);
    controls.appendChild(number);
    controls.appendChild(makeElement("span", { className: "material-opacity-percent", text: "%" }));
    field.appendChild(controls);
    return field;
  }

  function renderVariableEditor(tab) {
    const section = makeCompanionSection("Variable");
    const draft = variableDraft(tab);
    const editor = makeElement("div", {
      className: "structured-editor-controls variable-editor",
    });
    editor.appendChild(
      renderFormulaInput("Formula", draft.value, (value) => {
        applyVariableDraft(tab, { value }, "Variable formula updated.", {
          rerender: false,
        });
      }),
    );
    section.appendChild(editor);
    return section;
  }

  function renderDocumentExportProfileEditor(tab) {
    const draft = documentExportProfileDraft(tab);
    const fragment = document.createDocumentFragment();

    const profileSection = makeCompanionSection("Profile");
    const profileEditor = makeElement("div", {
      className:
        "structured-editor-controls document-export-profile-profile-editor",
    });
    const formatField = makeElement("label", { className: "structured-field" });
    formatField.appendChild(makeElement("span", { text: "Format" }));
    const formatSelect = makeElement("select", {
      className: "structured-select",
    });
    formatSelect.appendChild(new Option("PDF", "pdf"));
    formatSelect.value = "pdf";
    formatSelect.disabled = true;
    formatField.appendChild(formatSelect);
    profileEditor.appendChild(formatField);
    profileEditor.appendChild(
      renderStructuredTextarea("Description", draft.description, (value) => {
        updateDocumentExportProfileDraft(
          tab,
          (next) => {
            next.description = value;
          },
          "Description updated.",
          { rerender: false },
        );
      }),
    );
    profileSection.appendChild(profileEditor);
    fragment.appendChild(profileSection);

    const pdfSection = makeCompanionSection("PDF");
    const pdfEditor = makeElement("div", {
      className: "structured-editor-controls document-export-profile-pdf-editor",
    });
    const conformanceField = makeElement("label", { className: "structured-field" });
    conformanceField.appendChild(makeElement("span", { text: "Conformance" }));
    const conformanceSelect = makeElement("select", {
      className: "structured-select",
    });
    conformanceSelect.appendChild(new Option("Standard", "standard"));
    conformanceSelect.appendChild(new Option("PDF/X-1a:2003", "pdf-x-1a-2003"));
    conformanceSelect.value = draft.conformance;
    conformanceSelect.addEventListener("change", () => {
      updateDocumentExportProfileDraft(
        tab,
        (next) => {
          next.conformance = conformanceSelect.value;
          if (next.conformance === "pdf-x-1a-2003") {
            next.outputIntent ||= defaultDocumentExportOutputIntent();
            if (
              next.outputIntent.source === "registered" &&
              !next.outputIntent.registered
            ) {
              next.outputIntent.registered = "FOGRA27";
            }
          }
        },
        "PDF conformance updated.",
      );
    });
    conformanceField.appendChild(conformanceSelect);
    pdfEditor.appendChild(conformanceField);
    pdfSection.appendChild(pdfEditor);
    fragment.appendChild(pdfSection);

    if (draft.conformance === "pdf-x-1a-2003") {
      const outputIntentSection = makeCompanionSection("Output intent");
      const outputIntentEditor = makeElement("div", {
        className:
          "structured-editor-controls document-export-profile-output-intent-editor",
      });
      const sourceField = makeElement("label", { className: "structured-field" });
      sourceField.appendChild(makeElement("span", { text: "Source" }));
      const sourceSelect = makeElement("select", {
        className: "structured-select",
      });
      sourceSelect.appendChild(new Option("Registered condition", "registered"));
      sourceSelect.appendChild(new Option("ICC profile path", "icc-profile"));
      sourceSelect.value = draft.outputIntent.source;
      sourceField.appendChild(sourceSelect);
      outputIntentEditor.appendChild(sourceField);

      // Selecting a blank ICC path is an intermediate UI state. Keep the
      // existing intent until the user supplies a valid replacement.
      const intent = draft.outputIntent;
      function updateIntent() {
        const icc = intent.source === "icc-profile";
        const value = icc ? intent.iccProfile : intent.registered;
        if (!value.trim()) return;
        updateDocumentExportProfileDraft(
          tab,
          (next) => {
            next.outputIntent = { ...intent };
          },
          "Output intent updated.",
          { rerender: false },
        );
      }
      function renderIntentField() {
        const icc = intent.source === "icc-profile";
        const key = icc ? "iccProfile" : "registered";
        const field = renderStructuredTextInput(
          icc ? "ICC profile" : "Registered condition",
          intent[key],
          (value) => {
            intent[key] = value;
            updateIntent();
          },
        );
        const input = field.querySelector("input");
        input.required = true;
        input.placeholder = "Enter a value to apply this change";
        outputIntentEditor.replaceChildren(sourceField, field);
      }
      sourceSelect.addEventListener("change", () => {
        intent.source = sourceSelect.value;
        if (intent.source === "registered" && !intent.registered) {
          intent.registered = "FOGRA27";
        }
        renderIntentField();
        updateIntent();
      });
      renderIntentField();
      outputIntentSection.appendChild(outputIntentEditor);
      fragment.appendChild(outputIntentSection);
    }

    return fragment;
  }

  return { renderBrickGeometryEditor, renderConnectionPortEditor, renderConnectionPrimitiveEditor, renderDocumentExportProfileEditor, renderMaterialEditor, renderVariableEditor };
}
