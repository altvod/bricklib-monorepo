import { appendExternalApps } from "./external-apps.js";
import { sendJson } from "./api.ts";
import { normalizedSetDraft, setSourceObject, uniqueSetBrickAlias } from "./assets.js";
import { saveEditorWorkspace } from "./browser.js";
import {
  activeTab,
  assetKey,
  brickGeometryPreviewColor,
  positionEditorTabContextMenu,
  selectedPreviewMode,
  normalizePreviewViewState,
  setMainPanelMode,
} from "./foundation.js";
import { elements, state, editorPreviewRefreshDelayMs } from "./state.js";
import { makeIconButton, makePreviewToolbar } from "./preview-controls.js";
import { assetDropAccepted, setupAssetDropTarget } from "./structure.js";
import { defaultCompositionSceneId, knownAssetsOfType, findKnownAsset } from "./values.js";
import { createViewControls } from "./view-controls.js";
import { previewViewControlsEnabled } from "./preview.js";
import { changeCount, inventory, key, moveRow, validStash } from "./stash-model.js";

import { node, button, input, field, dialog, select, placementSelect } from "./stash-controls.js";
import { copyDialog, combineDialog, conversionDialog, setDialog } from "./stash-operations.js";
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
    stored = undefined;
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
        create({
          name: name.value.trim(),
          kind: type.value,
          placement: placement.value,
          spacing: 2,
          bricks: [],
        });
      },
    );
  };
  renderList();
}

function create(data) {
  const stash = structuredClone(data);
  stash.id = crypto.randomUUID?.() ?? crypto.getRandomValues(new Uint32Array(4)).join("-");
  persist([...stashes, stash]);
  open(stash);
}

export function exportSetAsStash(tab) {
  setDialog(tab, stashes, create);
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

function deleteButton(s, menu) {
  const action = button("Delete stash", () => {
    menu?.hidePopover();
    remove(s);
  });
  action.classList.add("danger");
  if (menu) action.classList.add("editor-tab-context-menu-item");
  return action;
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

export function restoreStash(id, previewMode) {
  const stash = stashes.find((s) => s.id === id);
  if (!stash) return;
  const existing = state.openTabs.find((t) => t.stash === stash);
  if (existing) return existing;
  const tab = {
    scope: "stash",
    tabId: "stash:" + id,
    stash,
    primaryView: "editor",
    companionState: { previewMode },
    ui: { auto: false, pose: normalizePreviewViewState() },
  };
  state.openTabs.push(tab);
  return tab;
}

function open(s) {
  const tab = restoreStash(s.id);
  state.activeTabId = tab.tabId;
  actions.syncAndRenderSelection();
  actions.renderEditor();
  saveEditorWorkspace();
  return tab;
}

function drop(target, s) {
  setupAssetDropTarget(target, [s.kind], (asset) => {
    edit(s, { bricks: changeCount(s.bricks, asset.asset_ref, 1) });
  });
}

function renderList() {
  const list = document.querySelector("#stash-list");
  list.replaceChildren(node("p", "Stored in this browser for this project.", "status-line"));
  list.append(button("Combine stashes", () => combineDialog(stashes, create)));
  for (const s of stashes) {
    const card = button(s.name, () => open(s));
    card.classList.add("stash-card");
    card.append(node("small", kinds.find(([k]) => k === s.kind)[1] + " · " + total(s) + " bricks"));
    card.oncontextmenu = (event) => {
      event.preventDefault();
      const menu = node("div", "", "editor-tab-context-menu stash-menu");
      menu.popover = "auto";
      const add = (title, run, disabled = false) => {
        const action = button(title, () => {
          menu.hidePopover();
          run();
        });
        action.className = "editor-tab-context-menu-item";
        action.disabled = disabled;
        menu.append(action);
      };
      add("Open", () => open(s));
      stashActions(s, add);
      if (s.kind === "materialized-brick") {
        const available = new Set(knownAssetsOfType(s.kind).map((a) => key(a.asset_ref)));
        const blocked = !s.bricks.length || s.bricks.some((r) => !available.has(key(r.asset_ref)));
        for (const kind of ["set", "composition"])
          add(
            "Create " + kind,
            () => {
              createAsset(open(s), kind);
            },
            blocked || (kind === "composition" && !knownAssetsOfType("scene-preset").length),
          );
      }
      menu.append(deleteButton(s, menu));
      menu.ontoggle = (event) => {
        if (event.newState === "closed") menu.remove();
      };
      document.body.append(menu);
      menu.showPopover();
      positionEditorTabContextMenu(menu, event.clientX, event.clientY);
      menu.firstChild.focus();
    };
    drop(card, s);
    list.append(card);
  }
}

function stashActions(s, add) {
  add("Copy stash", () => copyDialog(s, stashes, create));
  add("Combine stashes", () => combineDialog(stashes, create, s));
  add(
    s.kind === "brick-geometry" ? "Materialize" : "Dematerialize",
    () => conversionDialog(s, stashes, create, actions),
    !s.bricks.length,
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
  const root = node("div", "", "asset-editor-view editor-mode-stash has-preview-pane");
  const editor = node("section", "", "stash-editor");
  const panel = node("section", "", "composition-preview stash-preview");
  const header = node("div", "", "editor-header");
  const identity = node("div");
  identity.append(
    node("h2", s.name),
    node("p", "Local stash / " + kinds.find(([kind]) => kind === s.kind)[1]),
  );
  const commands = node("div", "", "editor-actions");
  appendExternalApps(commands, tab, !rows.length || missing);
  stashActions(s, (title, run, disabled) => {
    const action = button(title, run);
    action.disabled = !!disabled;
    commands.append(action);
  });
  commands.append(deleteButton(s));
  header.append(identity, commands);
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
  editor.append(fields, node("h3", "Bricks · " + total(s)));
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
      ui.navigate = true;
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
  const selectedScene = stashScene(tab);
  const scene = select(
    scenes.map((id) => [id, id]),
    selectedScene,
  );
  scene.onchange = () => {
    ui.scene = scene.value;
    actions.renderEditor();
  };
  const companion = { content: panel, resizable: true };
  if (selectedPreviewMode(tab) === "inventory") {
    panel.append(node("strong", "Total bricks " + total(s)), list);
  } else {
    panel.append(field("Scene preset", scene));
    if (rows.length && !missing && selectedScene) companion.toolbar = viewport(panel, tab);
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
      (kind === "composition" && !selectedScene);
    if (s.kind !== "materialized-brick") b.title = "Requires materialized bricks.";
    bar.append(b);
  }
  editor.append(bar);
  root.append(header, actions.renderEditorWorkspace(tab, editor, true, companion));
  elements.editorContent.replaceChildren(root);
  actions.initializeAssetPreviewsIn(root);
}

function stashScene({ stash, ui }) {
  if (ui.scene) return ui.scene;
  return stash.kind === "materialized-brick" ? defaultCompositionSceneId() : state.project.default_scene_preset_id;
}

function request(tab) {
  const { stash: s, ui } = tab;
  const ref = s.bricks.find((r) => key(r.asset_ref) === ui.highlight)?.asset_ref;
  return {
    bricks: s.bricks,
    placement: s.placement,
    spacing_mm: s.spacing,
    scene_preset_id: stashScene(tab),
    preview_color: brickGeometryPreviewColor(),
    yaw_degrees: ui.pose.yaw,
    pitch_degrees: ui.pose.pitch,
    highlight: ref ? [ref.owner.id, ref.id] : null,
  };
}

function viewport(panel, tab) {
  const { ui } = tab;
  const stage = node("div", "", "composition-stage preview-fit");
  stage.tabIndex = 0;
  const image = node("img");
  image.draggable = false;
  image.alt = "Stash 3D preview";
  image.hidden = true;
  const status = node("div", "", "status-line");
  status.setAttribute("role", "status");
  const toolbar = makePreviewToolbar({
    automatic: ui.auto,
    onRefresh: () => refresh(),
    onAutomatic: (enabled) => {
      ui.auto = enabled;
      schedule();
    },
  });
  toolbar.append(button("Full screen", () => stage.requestFullscreen()));
  panel.append(stage);
  status.className = "preview-toolbar-status";
  toolbar.append(status);
  const frame = node("div", "", "preview-frame");
  frame.append(image);
  stage.append(frame);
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
    status.textContent = "Stale";
    if (force || ui.auto || !ui.result)
      timer = setTimeout(() => refresh(force ? "navigation" : "automatic"), force ? 200 : editorPreviewRefreshDelayMs);
  }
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
  schedule(ui.navigate);
  ui.navigate = false;
  return toolbar;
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
