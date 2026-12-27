import { instanceList } from "./composition-instances.js";
import { sendJson } from "../api.ts";
import { activeTab, pendingStructuredDraft } from "../foundation.js";
import { defaultCompositionSceneId, findKnownAsset, knownAssetsOfType } from "../values.js";

function element(tag, text = "", className = "") {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

function button(text, run, disabled = false) {
  const node = element("button", text, "action-button");
  node.type = "button";
  node.disabled = disabled;
  node.onclick = run;
  return node;
}

function field(title, value, change, options = null) {
  const label = element("label", title, "structured-field");
  const input = element(options ? "select" : "input");
  input.className = options ? "structured-select" : "structured-input";
  if (options) {
    for (const option of options) {
      const [id, name] = Array.isArray(option) ? option : [option, option];
      input.add(new Option(name, id));
    }
  } else if (typeof value === "number") {
    input.type = "number";
    input.step = "any";
  }
  input.value = value;
  input.onchange = () => {
    if (input.type === "number" && !Number.isFinite(input.valueAsNumber)) {
      input.value = value;
      return;
    }
    change(input.type === "number" ? input.valueAsNumber : input.value);
  };
  label.append(input);
  return label;
}

function presets(kind) {
  return knownAssetsOfType(kind).map((asset) => asset.asset_id);
}

async function openGenerated(tab, actions, result, parent, changes, message) {
  const name = result.detail.id;
  const ref = { owner: tab.asset.asset_ref.owner, kind: "composition", id: name };
  if (!result.existing) {
    const created = await sendJson("/api/assets/create", {
      asset_ref: ref,
      structural_parent: parent,
      source_path_name: name + ".yaml",
      detail_data: result.detail,
    });
    if (!created.can_save) throw new Error(created.diagnostics.map((item) => item.message).join(" "));
    await actions.reloadProjectData();
  }
  await actions.openAsset(findKnownAsset(ref) || { asset_ref: ref });
  if (result.existing) {
    const target = activeTab();
    if (target?.asset.asset_type !== "composition" || target.asset.asset_id !== name) {
      throw new Error("Could not open the target composition.");
    }
    if (target.dirty || target.pendingStructuredSourcePromise) {
      throw new Error("Save or revert the existing composition draft before updating its placements.");
    }
    actions.applyStructuredAssetDraft(
      target,
      { ...target.details.data, instances: result.detail.instances, ...changes },
      message,
      { draftKey: "composition" },
    );
  }
}

export function scatterButton(tab, actions) {
  return button("Scatter bricks", () => {
    const dialog = element("dialog", "", "composition-dialog");
    const inputs = element("div", "", "composition-fields");
    const status = element("p", "Preview a pile from the saved set. Change the seed for another arrangement.");
    status.setAttribute("role", "status");
    const preview = element("img");
    preview.alt = "Scattering preview";
    preview.hidden = true;
    preview.style.width = "100%";
    const controller = new AbortController();
    const request = {
      set_id: tab.asset.asset_id,
      composition_id: "",
      seed: 0,
      scene_preset_id: defaultCompositionSceneId(),
      include_extras: false,
    };
    let result;
    function invalidate() {
      result = null;
      preview.hidden = true;
      save.disabled = true;
      status.textContent = "Generate a preview to review this arrangement.";
    }
    inputs.oninput = invalidate;
    inputs.append(
      field("Composition ID", request.composition_id, (v) => { request.composition_id = v.trim(); }),
      field("Seed", 0, (v) => { request.seed = v; }),
      field("New composition scene preset", request.scene_preset_id, (v) => { request.scene_preset_id = v; },
        presets("scene-preset")),
      field("Inventory", "regular", (v) => { request.include_extras = v === "all"; },
        [["regular", "Standard quantities"], ["all", "Include extras"]]),
    );
    function busy(value) {
      inputs.querySelectorAll("input,select").forEach((input) => { input.disabled = value; });
      generate.disabled = value;
      save.disabled = value || !result;
    }
    const generate = button("Preview", async () => {
      invalidate();
      busy(true);
      try {
        if (tab.dirty || tab.pendingStructuredSourcePromise) throw new Error("Save or revert the set before scattering.");
        if (!Number.isSafeInteger(request.seed)) throw new Error("Enter a whole number for the seed.");
        status.textContent = "Scattering bricks…";
        const draft = await sendJson("/api/sets/scatter", request, controller.signal);
        const view = draft.detail.views[0];
        const width = view.width_px ?? draft.detail.width_px;
        const height = view.height_px ?? draft.detail.height_px;
        const scale = Math.min(1, 720 / Math.max(width, height));
        const first = { ...view, width_px: Math.max(1, Math.round(width * scale)), height_px: Math.max(1, Math.round(height * scale)) };
        const rendered = await sendJson("/api/previews/composition", {
          detail: { ...draft.detail, views: [first] }, view_id: view.id,
        }, controller.signal);
        preview.src = rendered.image;
        preview.hidden = false;
        result = draft;
        status.textContent = draft.detail.instances.length + " bricks · " + draft.detail.scene_preset_id +
          (draft.existing ? ". Keep saved views and update placements and floor in a draft." : ". Create with cover and overview views.");
        save.textContent = draft.existing ? "Update draft" : "Create composition";
      } catch (error) {
        status.textContent = error.message;
      } finally {
        busy(false);
      }
    });
    const save = button("Create composition", async () => {
      busy(true);
      try {
        await openGenerated(tab, actions, result, { type: "asset", asset_ref: tab.asset.asset_ref },
          { floor_position: "fixed", floor_z_mm: 0 }, "Composition placements updated.");
        dialog.close();
      } catch (error) {
        status.textContent = error.message;
      } finally {
        busy(false);
      }
    }, true);
    const footer = element("div", "", "composition-actions");
    footer.append(button("Cancel", () => dialog.close()), generate, save);
    dialog.append(element("h2", "Scatter bricks"), inputs, status, preview, footer);
    dialog.onclose = () => {
      controller.abort();
      dialog.remove();
    };
    document.body.append(dialog);
    dialog.showModal();
  });
}

export function exportComposition(tab, payload, actions) {
  const dialog = element("dialog", "", "composition-dialog");
  const status = element("p", "Use the final assembly of the entire manual draft.");
  let name = tab.asset.asset_id + "-assembled";
  let preset = "";
  let group;
  let result;
  const inputs = element("div", "", "composition-fields");
  inputs.append(
    field("Composition ID", name, (value) => {
      name = value.trim();
    }),
    field(
      "Scene preset",
      "",
      (value) => {
        preset = value;
      },
      [["", "Manual style"], ...presets("scene-preset")],
    ),
  );
  const submit = button("Prepare", async () => {
    submit.disabled = true;
    try {
      if (tab.content !== payload.updated_content) throw new Error("The manual changed. Reopen export.");
      if (!result) {
        status.textContent = "Assembling…";
        result = await sendJson("/api/manuals/composition", {
          ...payload,
          composition_id: name,
          scene_preset_id: preset,
          group,
        });
        if (result.groups) {
          group = result.groups[0];
          inputs.append(
            field(
              "Final subassembly",
              group,
              (value) => {
                group = value;
              },
              result.groups,
            ),
          );
          status.textContent = "Choose one of the independent final subassemblies.";
          result = null;
          return;
        }
        inputs.querySelectorAll("input,select").forEach((input) => {
          input.disabled = true;
        });
        status.textContent = [
          result.detail.instances.length + " placed bricks in " + result.group + ".",
          result.buffered ? result.buffered + " buffered bricks excluded." : "",
          result.existing
            ? "Replace placements in the existing composition draft and keep its views. Review before saving."
            : "Create a composition with four editable views.",
        ].join(" ");
        submit.textContent = result.existing ? "Update draft" : "Create composition";
        return;
      }
      await openGenerated(tab, actions, result, tab.structuralParent || tab.asset.structural_parent,
        {}, "Updated placements from manual.");
      dialog.close();
    } catch (error) {
      status.textContent = error.message;
    } finally {
      submit.disabled = false;
    }
  });
  const footer = element("div", "", "composition-actions");
  footer.append(
    button("Cancel", () => dialog.close()),
    submit,
  );
  dialog.append(element("h2", "Export as composition"), inputs, status, footer);
  dialog.onclose = () => dialog.remove();
  document.body.append(dialog);
  dialog.showModal();
}

export function nextId(items, base) {
  let index = 1;
  while (items.some((item) => item.id === base + index)) index++;
  return base + index;
}

export function compositionEditor(tab, data, apply, initialize) {
  const root = element("section", "", "composition-editor");
  const ui = (tab.companionState.composition ||= { view: 0 });
  const draft = structuredClone(pendingStructuredDraft(tab, "composition") || data);
  const { views, instances } = draft;
  const save = (rerender = true) =>
    apply(tab, draft, "Edited composition.", { draftKey: "composition", rerender });
  const rail = element("div", "", "composition-rail");
  const content = element("div", "", "composition-section");
  root.append(rail, content);
  const tabs = ["View", "Instances", "Defaults"].map((name, index) => {
    const choice = button(name, () => {
      ui.section = index;
      redraw();
      initialize(content);
    });
    rail.append(choice);
    return choice;
  });
  const actions = (...buttons) => {
    const row = element("div", "", "composition-actions");
    row.append(...buttons);
    return row;
  };
  function section(title, ...fields) {
    const grid = element("div", "", "composition-fields");
    for (const item of fields) {
      if (!item.querySelector('input[type="number"]')) item.classList.add("composition-wide");
      grid.append(item);
    }
    content.append(element("h3", title), grid);
    return grid;
  }
  function edit(obj, key, title, options, fallback) {
    return field(
      title,
      obj[key] ?? fallback ?? "",
      (value) => {
        if (options && !value) delete obj[key];
        else obj[key] = value;
        save();
      },
      options,
    );
  }
  function redraw() {
    content.replaceChildren();
    ui.section ??= 0;
    tabs.forEach((tab, i) => tab.setAttribute("aria-pressed", String(i === ui.section)));
    tabs[1].textContent = "Instances · " + instances.length;
    ui.view = Math.max(0, Math.min(views.length - 1, ui.view));
    const view = views[ui.view];
    const settings = { ...draft, ...view };
    if (ui.section === 1) {
      content.append(instanceList(draft, ui, save, initialize, tabs[1]));
    } else if (ui.section === 2) {
      renderDefaults();
    } else {
      renderViewSettings();
      renderFraming();
    }

    function renderViewSettings() {
      section(
        "View",
        edit(view, "id", "View ID"),
        edit(view, "yaw_degrees", "Yaw (°)"),
        edit(view, "pitch_degrees", "Pitch (°)"),
        edit(view, "scene_preset_id", "Scene preset", [["", "Use default"], ...presets("scene-preset")]),
        edit(view, "camera_preset_id", "Camera", [["", "Use default"], ...presets("camera-preset")]),
      );
      const custom = ["width_px", "height_px", "background", "floor_color"].some((key) => key in view);
      const output = field(
        "View output",
        custom ? "custom" : "default",
        (mode) => {
          for (const key of ["width_px", "height_px", "background", "floor_color"]) {
            if (mode === "custom" && key in settings) view[key] = settings[key];
            else delete view[key];
          }
          save();
        },
        [
          ["default", "Use defaults"],
          ["custom", "Custom"],
        ],
      );
      const overrides = element("details", "", "composition-output");
      overrides.open = custom;
      const outputs = element("div", "", "composition-fields");
      outputs.append(output);
      overrides.append(
        element("summary", "Output · " + settings.width_px + " × " + settings.height_px + " px"),
        outputs,
      );
      content.append(overrides);
      if (custom) {
        outputs.append(
          edit(view, "width_px", "View width (px)", null, settings.width_px),
          edit(view, "height_px", "View height (px)", null, settings.height_px),
          edit(view, "background", "View background (RGBA)", null, settings.background),
          field("View floor (RGB)", view.floor_color || "", (value) => {
            if (value) view.floor_color = value;
            else delete view.floor_color;
            save();
          }),
        );
      }
      const move = (offset) => {
        const [item] = views.splice(ui.view, 1);
        ui.view += offset;
        views.splice(ui.view, 0, item);
        save();
      };
      content.append(
        actions(
          button("Duplicate", () => {
            ui.view = views.push({ ...structuredClone(view), id: nextId(views, "view-") }) - 1;
            save();
          }),
          button("Earlier", () => move(-1), !ui.view),
          button("Later", () => move(1), ui.view === views.length - 1),
          button(
            "Remove view",
            () => {
              views.splice(ui.view, 1);
              save();
            },
            views.length === 1,
          ),
        ),
      );
    }

    function renderFraming() {
      const frame = structuredClone(settings.framing);
      const commitFrame = () => {
        view.framing = frame;
        save();
      };
      section(
        "Framing",
        field(
          "Mode",
          view.framing?.type || "",
          (value) => {
            if (!value) {
              delete view.framing;
              save();
              return;
            }
            frame.type = value;
            if (value === "fixed" && ui.crop) Object.assign(frame, ui.crop);
            commitFrame();
          },
          [
            ["", "Use default"],
            ["fit", "Fit"],
            ["fixed", "Fixed"],
          ],
        ),
        ...(frame.type === "fit"
          ? [
              field("Margin ratio", frame.margin_ratio, (value) => {
                frame.margin_ratio = value;
                commitFrame();
              }),
              field("Target IDs (blank for all)", frame.object_ids.join(", "), (value) => {
                frame.object_ids = value
                  .split(",")
                  .map((id) => id.trim())
                  .filter(Boolean);
                commitFrame();
              }),
            ]
          : [
              field("Width (mm)", frame.width_mm, (value) => {
                frame.width_mm = value;
                commitFrame();
              }),
              ...["X", "Y", "Z"].map((axis, i) =>
                field("Center " + axis + " (mm)", frame.center_mm[i], (value) => {
                  frame.center_mm[i] = value;
                  commitFrame();
                }),
              ),
            ]),
      );
    }

    function renderDefaults() {
      const defaults = section(
        "Rendering defaults",
        edit(draft, "scene_preset_id", "Scene preset", presets("scene-preset")),
        edit(draft, "camera_preset_id", "Camera", [["", "Scene camera"], ...presets("camera-preset")]),
        edit(draft.framing, "margin_ratio", "Default fit margin"),
        edit(draft, "width_px", "Width (px)"),
        edit(draft, "height_px", "Height (px)"),
        edit(draft, "background", "Background (RGBA)"),
        field("Floor color (RGB)", draft.floor_color || "", (value) => {
          if (value) draft.floor_color = value;
          else delete draft.floor_color;
          save();
        }),
        field(
          "Floor position",
          draft.floor_position ?? "bounds",
          (mode) => {
            draft.floor_position = mode;
            if (mode === "fixed") draft.floor_z_mm ??= 0;
            else delete draft.floor_z_mm;
            save();
          },
          [
            ["bounds", "Bounding box"],
            ["geometry", "Lowest vertex"],
            ["fixed", "Fixed world Z"],
          ],
        ),
      );
      if (draft.floor_position === "fixed") {
        defaults.append(edit(draft, "floor_z_mm", "Floor Z (mm)"));
      }
    }
  }
  redraw();
  return root;
}
