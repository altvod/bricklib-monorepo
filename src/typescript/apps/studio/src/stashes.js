import { appendExternalApps } from "./external-apps.js";
import { sendJson } from "./api.ts";
import { normalizedSetDraft, setSourceObject, uniqueSetBrickAlias } from "./assets.js";
import { saveEditorWorkspace } from "./browser.js";
import {
  activeTab,
  assetKey,
  brickGeometryPreviewColor,
  makeElement,
  normalizePreviewViewState,
  setMainPanelMode,
} from "./foundation.js";
import { elements, state } from "./state.js";
import { makeIconButton } from "./preview-controls.js";
import { assetDropAccepted, setupAssetDropTarget } from "./structure.js";
import { knownAssetsOfType, findKnownAsset } from "./values.js";
import { createViewControls } from "./view-controls.js";
import { previewViewControlsEnabled } from "./preview.js";
import { changeCount, inventory, key, moveRow, validStash } from "./stash-model.js";

const node = (tag, text = "", className = "") => makeElement(tag, { text, className });
const kinds = [
  ["materialized-brick", "Materialized"],
  ["brick-geometry", "Geometry"],
];
const label = (ref) => ref.owner.id + "." + ref.id;
const total = (s) => s.bricks.reduce((n, r) => n + r.count, 0);
let actions, storageKey, stashes, stored;
let cancel = () => {};
export function cancelStashPreview() {
  cancel();
  cancel = () => {};
}

function button(text, run, hint = text) {
  const b = node("button", text, "action-button");
  b.type = "button";
  b.title = hint;
  b.setAttribute("aria-label", hint);
  b.onclick = run;
  return b;
}

function select(options, value) {
  const el = node("select", "", "structured-select");
  for (const [id, name] of options) el.add(new Option(name, id));
  el.value = value;
  return el;
}

function input(value, type = "text", min = 0) {
  const el = node("input", "", "structured-input");
  el.type = type;
  el.value = value;
  if (type === "number") el.min = min;
  el.required = true;
  return el;
}

function field(title, control) {
  const el = node("label", title, "structured-field");
  el.append(control);
  return el;
}

function dialog(title, fields, submit) {
  const box = node("dialog", "", "composition-dialog");
  const form = node("form", "", "stash-form");
  const error = node("div", "", "status-line");
  error.setAttribute("role", "alert");
  const ok = button("Create");
  ok.type = "submit";
  const dismiss = button("Cancel", () => box.close());
  form.append(node("h2", title), ...fields, error, ok, dismiss);
  box.oncancel = (event) => {
    if (ok.disabled) event.preventDefault();
  };
  form.onsubmit = async (event) => {
    event.preventDefault();
    ok.disabled = dismiss.disabled = true;
    try {
      await submit();
      box.close();
    } catch (e) {
      error.textContent = e.message;
      ok.disabled = dismiss.disabled = false;
    }
  };
  box.append(form);
  document.body.append(box);
  box.onclose = () => box.remove();
  box.showModal();
}

export function setupStashes(editorActions) {
  actions = editorActions;
  storageKey = "bricklib.stashes.v1." + state.project.id;
  const list = document.querySelector("#stash-list");
  const rail = document.querySelector("#stashes-tab");
  rail.onclick = () => setMainPanelMode("stashes");
  rail.ondragenter = (event) => {
    if (
      assetDropAccepted(
        event,
        kinds.map(([kind]) => kind),
      )
    )
      setMainPanelMode("stashes");
  };
  try {
    stored = localStorage.getItem(storageKey);
    stashes = JSON.parse(stored ?? "[]");
    if (!Array.isArray(stashes) || !stashes.every(validStash)) throw Error();
  } catch {
    stashes = [];
    list.textContent = "Cannot read local stashes. Stored data has been preserved.";
    document.querySelector("#new-stash").disabled = true;
    return;
  }
  document.querySelector("#new-stash").onclick = () => {
    const name = input("");
    const type = select(kinds, kinds[0][0]);
    const placement = placementSelect("linear");
    dialog(
      "New stash",
      [field("Name", name), field("Type", type), field("Placement", placement)],
      () => {
        const stash = {
          id: crypto.randomUUID?.() ?? crypto.getRandomValues(new Uint32Array(4)).join("-"),
          name: name.value.trim(),
          kind: type.value,
          placement: placement.value,
          spacing: 2,
          bricks: [],
        };
        persist([...stashes, stash]);
        open(stash);
      },
    );
  };
  renderList();
}

function persist(next) {
  if (!next.every(validStash))
    throw Error("Enter a name, valid spacing and positive whole counts.");
  if (localStorage.getItem(storageKey) !== stored)
    throw Error("Stashes changed in another window. Reload before editing.");
  const value = JSON.stringify(next);
  localStorage.setItem(storageKey, value);
  stored = value;
  stashes = next;
  for (const tab of state.openTabs) {
    if (tab.scope === "stash") tab.stash = next.find((s) => s.id === tab.stash.id) || tab.stash;
  }
  renderList();
}

function edit(s, patch) {
  try {
    persist(stashes.map((item) => (item === s ? { ...s, ...patch } : item)));
  } catch (error) {
    alert("Could not save stash. " + error.message);
  }
  actions.renderEditor();
}

function remove(s) {
  if (!confirm('Delete stash "' + s.name + '" from this browser?')) return;
  try {
    persist(stashes.filter((item) => item !== s));
    const tab = state.openTabs.find((t) => t.stash === s);
    if (tab) actions.closeTab(tab.tabId);
  } catch (e) {
    alert(e.message);
  }
}

export function restoreStash(id) {
  const stash = stashes.find((s) => s.id === id);
  if (!stash) return;
  const existing = state.openTabs.find((t) => t.stash === stash);
  if (existing) return existing;
  const tab = {
    scope: "stash",
    tabId: "stash:" + id,
    stash,
    ui: { auto: true, pose: normalizePreviewViewState() },
  };
  state.openTabs.push(tab);
  return tab;
}

function open(s) {
  state.activeTabId = restoreStash(s.id).tabId;
  actions.syncAndRenderSelection();
  actions.renderEditor();
  saveEditorWorkspace();
}

function drop(target, s) {
  setupAssetDropTarget(target, [s.kind], (asset) => {
    edit(s, { bricks: changeCount(s.bricks, asset.asset_ref, 1) });
  });
}

function renderList() {
  const list = document.querySelector("#stash-list");
  list.replaceChildren(node("p", "Stored in this browser for this project.", "status-line"));
  for (const s of stashes) {
    const card = button(s.name, () => open(s));
    card.classList.add("stash-card");
    card.append(node("small", kinds.find(([k]) => k === s.kind)[1] + " · " + total(s) + " bricks"));
    drop(card, s);
    list.append(card);
  }
}

function placementSelect(value) {
  return select(
    [
      ["linear", "Linear"],
      ["square", "Square"],
    ],
    value,
  );
}

function thumbnail(ref, known) {
  const frame = node("div", "", "asset-card-preview materialization-preview set-brick-thumbnail");
  if (known) frame.dataset.lazyPreviewAssetKey = assetKey(ref);
  else frame.textContent = "Missing";
  return frame;
}

export function renderStash(tab) {
  const { stash: s, ui } = tab;
  const rows = inventory(s.bricks);
  const assets = knownAssetsOfType(s.kind);
  const known = new Set(assets.map((a) => key(a.asset_ref)));
  const missing = rows.some((r) => !known.has(key(r.asset_ref)));
  const root = node("div", "", "stash-workspace");
  const editor = node("section", "", "stash-editor");
  const panel = node("section", "", "composition-preview stash-preview");
  const header = node("div", "", "editor-header");
  header.append(
    node("h2", s.name),
    button("Delete stash", () => remove(s)),
  );
  const fields = node("div", "", "stash-fields");
  const name = input(s.name);
  name.onchange = () => edit(s, { name: name.value.trim() });
  const type = select(kinds, s.kind);
  type.disabled = !!rows.length;
  type.onchange = () => edit(s, { kind: type.value });
  const placement = placementSelect(s.placement);
  placement.onchange = () => edit(s, { placement: placement.value });
  const spacing = input(s.spacing, "number");
  spacing.step = "any";
  spacing.onchange = () => edit(s, { spacing: spacing.valueAsNumber });
  fields.append(
    field("Name", name),
    field("Type", type),
    field("Placement", placement),
    field("Spacing (mm)", spacing),
  );
  editor.append(header, fields, node("h3", "Bricks · " + total(s)));
  const scroll = node("div", "", "stash-rows");
  const list = node("div", "", "set-inventory-list");
  for (const [index, item] of rows.entries()) {
    const { asset_ref: ref, count } = item;
    const row = node("div", "", "stash-row");
    const present = known.has(key(ref));
    const change = (delta) => edit(s, { bricks: changeCount(s.bricks, ref, delta) });
    const quantity = input(count, "number", 1);
    quantity.setAttribute("aria-label", "Count for " + label(ref));
    quantity.onchange = () => {
      if (quantity.checkValidity()) change(quantity.valueAsNumber - count);
      else quantity.value = count;
    };
    const highlight = button(label(ref), () => {
      ui.highlight = ui.highlight === key(ref) ? null : key(ref);
      actions.renderEditor();
    });
    highlight.setAttribute("aria-pressed", ui.highlight === key(ref));
    const control = (icon, title, run, disabled = false) => {
      const b = makeIconButton(icon, title + " " + label(ref));
      b.disabled = disabled;
      b.onclick = run;
      return b;
    };
    const order = node("div", "", "stash-order");
    order.append(
      control(
        "view-up",
        "Move earlier",
        () => edit(s, { bricks: moveRow(s.bricks, item, rows[index - 1]) }),
        index === 0,
      ),
      control(
        "view-down",
        "Move later",
        () => edit(s, { bricks: moveRow(s.bricks, item, rows[index + 2]) }),
        index === rows.length - 1,
      ),
    );
    row.append(
      order,
      thumbnail(ref, present),
      highlight,
      control("minus", "Decrease", () => change(-1), count === 1),
      quantity,
      control("plus", "Increase", () => change(1)),
      control("trash", "Remove", () => change(-count)),
    );
    scroll.append(row);
    const tile = node("div", "", "set-inventory-item");
    tile.title = label(ref);
    const frame = node("div", "", "set-inventory-frame");
    frame.append(thumbnail(ref, present), node("span", "×" + count, "set-inventory-count"));
    tile.append(
      frame,
      node("strong", ref.id, "set-inventory-alias"),
      node("span", ref.owner.id, "set-inventory-id"),
    );
    list.append(tile);
  }
  const picker = select(
    [["", "Add brick…"], ...assets.map((a, i) => [String(i), label(a.asset_ref)])],
    "",
  );
  picker.setAttribute("aria-label", "Add brick");
  picker.onchange = () => {
    if (picker.value)
      edit(s, { bricks: changeCount(s.bricks, assets[Number(picker.value)].asset_ref, 1) });
  };
  editor.append(
    scroll,
    picker,
    node(
      "div",
      missing
        ? "Remove missing references to continue."
        : "Drop " +
            (s.kind === "brick-geometry" ? "brick geometries" : "materialized bricks") +
            " here.",
      "stash-drop",
    ),
  );
  drop(editor, s);
  const scenes = knownAssetsOfType("scene-preset").map((a) => a.asset_id);
  if (!scenes.includes(ui.scene)) ui.scene = scenes[0];
  const scene = select(
    scenes.map((id) => [id, id]),
    ui.scene,
  );
  scene.onchange = () => {
    ui.scene = scene.value;
    actions.renderEditor();
  };
  const rail = node("div", "", "composition-rail");
  for (const mode of ["3D preview", "Inventory"]) {
    const b = button(mode, () => {
      ui.mode = mode;
      actions.renderEditor();
    });
    b.setAttribute("aria-pressed", (ui.mode || "3D preview") === mode);
    rail.append(b);
  }
  panel.append(rail);
  if (ui.mode === "Inventory") {
    panel.append(node("strong", "Total bricks " + total(s)), list);
  } else {
    panel.append(field("Scene preset", scene));
    if (rows.length && !missing && ui.scene) viewport(panel, tab);
    else
      panel.append(
        node(
          "p",
          !rows.length
            ? "Add bricks to preview the layout."
            : missing
              ? "Resolve missing bricks to preview."
              : "A scene preset is required.",
        ),
      );
  }
  const bar = node("div", "", "composition-actions");
  for (const kind of ["set", "composition"]) {
    const b = button("Create " + kind, () => createAsset(tab, kind));
    b.disabled =
      !rows.length ||
      missing ||
      s.kind !== "materialized-brick" ||
      (kind === "composition" && !ui.scene);
    if (s.kind !== "materialized-brick") b.title = "Requires materialized bricks.";
    bar.append(b);
  }
  appendExternalApps(bar, tab, !rows.length || missing);
  editor.append(bar);
  root.append(editor, panel);
  const previous = elements.editorContent.querySelector(".stash-editor");
  const offset = previous?.dataset.stashId === s.id ? previous.scrollTop : 0;
  editor.dataset.stashId = s.id;
  elements.editorContent.replaceChildren(root);
  editor.scrollTop = offset;
  actions.initializeAssetPreviewsIn(root);
}

function request(tab) {
  const { stash: s, ui } = tab;
  const ref = s.bricks.find((r) => key(r.asset_ref) === ui.highlight)?.asset_ref;
  return {
    bricks: s.bricks,
    placement: s.placement,
    spacing_mm: s.spacing,
    scene_preset_id: ui.scene,
    preview_color: brickGeometryPreviewColor(),
    yaw_degrees: ui.pose.yaw,
    pitch_degrees: ui.pose.pitch,
    highlight: ref ? [ref.owner.id, ref.id] : null,
  };
}

function viewport(panel, tab) {
  const { ui } = tab;
  const stage = node("div", "", "composition-stage");
  stage.tabIndex = 0;
  const image = node("img");
  image.draggable = false;
  image.alt = "Stash 3D preview";
  image.hidden = true;
  const status = node("div", "", "status-line");
  status.setAttribute("role", "status");
  const toolbar = node("div", "", "composition-actions");
  const auto = node("input");
  auto.type = "checkbox";
  auto.checked = ui.auto;
  const toggle = node("label", "Auto-refresh", "preview-auto-refresh");
  toggle.prepend(auto);
  toolbar.append(
    button("Refresh", () => refresh()),
    toggle,
    button("Full screen", () => stage.requestFullscreen()),
  );
  panel.append(toolbar, stage, status);
  stage.append(image);
  let timer, controller;
  cancel = () => {
    clearTimeout(timer);
    controller?.abort();
  };
  function show() {
    if (ui.result) {
      image.src = ui.result.image;
      image.hidden = false;
    }
  }
  async function refresh(role = "preview") {
    cancel();
    controller = new AbortController();
    const { signal } = controller;
    status.textContent = "Rendering…";
    const payload = request(tab);
    try {
      const result = await sendJson(
        "/api/previews/brick-layout",
        { ...payload, render_role: role },
        signal,
      );
      if (signal.aborted || !stage.isConnected) return;
      ui.result = result;
      ui.rendered = JSON.stringify(payload);
      show();
      status.textContent = "";
    } catch (e) {
      if (!signal.aborted) status.textContent = e.message;
    }
  }
  function schedule(force = false) {
    cancel();
    if (ui.rendered === JSON.stringify(request(tab))) {
      status.textContent = "";
      return;
    }
    status.textContent = "Preview out of date";
    if (force || ui.auto)
      timer = setTimeout(() => refresh(force ? "navigation" : "automatic"), 200);
  }
  auto.onchange = () => {
    ui.auto = auto.checked;
    schedule();
  };
  const move = (pose) => {
    ui.pose = normalizePreviewViewState(pose);
    schedule(true);
  };
  const transform = () => {
    image.style.transform = "translate(" + ui.x + "px," + ui.y + "px) scale(" + ui.zoom + ")";
  };
  function reset() {
    ui.zoom = 1;
    ui.x = ui.y = 0;
    transform();
    move({});
  }
  if (previewViewControlsEnabled())
    stage.append(
      createViewControls({
        keyboardTarget: stage,
        view: () => ui.pose,
        onChange: move,
        onReset: reset,
      }),
    );
  ui.zoom ??= 1;
  ui.x ??= 0;
  ui.y ??= 0;
  transform();
  stage.onwheel = (event) => {
    event.preventDefault();
    ui.zoom = Math.max(0.2, Math.min(8, ui.zoom * Math.exp(-event.deltaY / 500)));
    transform();
  };
  image.title = "Drag to orbit · Shift-drag to pan · Scroll to zoom · Double-click to reset";
  image.ondblclick = reset;
  image.onpointerdown = (e) => {
    image.setPointerCapture(e.pointerId);
    const { x, y, pose } = ui;
    image.onpointermove = (event) => {
      const dx = event.clientX - e.clientX,
        dy = event.clientY - e.clientY;
      if (e.shiftKey) {
        ui.x = x + dx;
        ui.y = y + dy;
        transform();
      } else move({ yaw: pose.yaw + dx / 3, pitch: pose.pitch - dy / 3 });
    };
  };
  image.onlostpointercapture = () => {
    image.onpointermove = null;
  };
  show();
  schedule();
}

function createAsset(tab, kind) {
  const { stash: s, ui } = tab;
  const id = input(s.name.toLowerCase().replace(/[^a-z0-9_-]+/g, "-"));
  const path = input(id.value + (kind === "set" ? "" : ".yaml"));
  id.oninput = () => {
    path.value = id.value + (kind === "set" ? "" : ".yaml");
  };
  const fields = [field("Asset ID", id), field(kind === "set" ? "Directory" : "Filename", path)];
  if (kind === "set")
    fields.push(
      node(
        "p",
        "Creates an empty set and opens the inventory as a draft. Save the set to keep its bricks.",
      ),
    );
  dialog("Create " + kind, fields, async () => {
    const owner = { type: "project", id: state.project.id };
    const ref = { owner, kind, id: id.value.trim() };
    const payload = {
      asset_ref: ref,
      structural_parent: owner,
      source_path_name: path.value.trim(),
    };
    if (kind === "composition") {
      const layout = request(tab);
      const result =
        ui.rendered === JSON.stringify(layout)
          ? ui.result
          : await sendJson("/api/previews/brick-layout", layout);
      payload.detail_data = {
        id: ref.id,
        scene_preset_id: layout.scene_preset_id,
        views: [
          { id: "default", yaw_degrees: layout.yaw_degrees, pitch_degrees: layout.pitch_degrees },
        ],
        instances: result.instances,
      };
    }
    const created = await sendJson("/api/assets/create", payload);
    if (!created.can_save) throw Error(created.diagnostics.map((d) => d.message).join(" "));
    await actions.reloadProjectData();
    await actions.openAsset(findKnownAsset(ref) || { asset_ref: ref });
    if (kind === "set") {
      const target = activeTab();
      if (!target?.asset || assetKey(target.asset) !== assetKey(ref) || target.dirty) {
        throw Error("Set created. Could not open a clean inventory draft.");
      }
      const aliases = [];
      const bricks = inventory(s.bricks).map(({ asset_ref: r, count }) => {
        const alias = uniqueSetBrickAlias(r.id, aliases);
        aliases.push(alias);
        return { alias, materializedBrickId: label(r), count };
      });
      const draft = normalizedSetDraft({ id: ref.id, bricks });
      actions.applyStructuredAssetDraft(
        target,
        setSourceObject(draft),
        "Review and save the stash inventory.",
        { draftKey: "set", normalizedDraft: draft },
      );
    }
  });
}
