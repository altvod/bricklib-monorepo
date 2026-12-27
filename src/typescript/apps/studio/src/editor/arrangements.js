import { state } from "../state.js";
import { sendJson } from "../api.ts";
import { pendingStructuredDraft, titleCase } from "../foundation.js";
import { knownAssetsOfType } from "../values.js";
import { videoClipSourceObject, videoDraft } from "../video.js";
import { videoExportState } from "../exports.js";

const easing = "linear ease-in ease-out ease-in-out";
const ids = kind => knownAssetsOfType(kind).map(asset => asset.asset_id);

function element(tag, text = "", cls = "") {
  const node = document.createElement(tag);
  node.className = cls;
  node.textContent = text;
  return node;
}

function button(label, action, disabled = false) {
  const node = element("button", label, "action-button");
  node.type = "button";
  node.disabled = disabled;
  node.onclick = action;
  return node;
}

const previews = new WeakMap();

function editorRoot(tab, key) {
  tab.companionState ||= {};
  const panels = tab.companionState.arrangementPanels ||= {};
  const root = element("div", "", "arrangement-editor");
  root.panels = panels[key] ||= {};
  root.panelPath = "";
  return root;
}

function section(parent, label, open = true) {
  const node = element("details", "", "arrangement-section");
  node.panels = parent.panels;
  node.panelPath = parent.panelPath + "/" + label.split(" · ")[0];
  node.open = node.panels[node.panelPath] ?? open;
  node.ontoggle = () => { if (node.isConnected) node.panels[node.panelPath] = node.open; };
  node.append(element("summary", label));
  parent.append(node);
  return node;
}

// Keep unedited overrides absent so inherited style values continue to apply.
function fields(parent, draft, save) {
  const grid = element("div", "", "arrangement-fields");
  parent.append(grid);
  return (label, path, options = null, after = null, hint = "Default") => {
    const parts = path.split(".");
    const key = parts.pop();
    const get = () => parts.reduce((obj, k) => obj?.[k], draft);
    const value = get()?.[key];
    const field = element("label", label, "structured-field");
    const numeric = options === null;
    const select = !numeric && options !== "text" && options !== "vector" && options !== "indices";
    const input = element(select ? "select" : "input", "", select ? "structured-select" : "structured-input");
    if (select) {
      input.add(new Option(hint, ""));
      const values = Array.isArray(options) ? options : options.split(" ");
      for (const id of values) input.add(new Option(Array.isArray(options) ? id : titleCase(id), id));
      if (value != null && !values.includes(String(value))) input.add(new Option(String(value), String(value)));
    } else {
      input.placeholder = options === "vector" ? "x, y, z" : hint;
      if (numeric) {
        input.type = "number";
        input.step = "any";
      }
    }
    input.value = Array.isArray(value) ? value.join(", ") : value ?? "";
    input.onchange = () => {
      let next = input.value.trim();
      input.setCustomValidity("");
      if (next && options === "vector") {
        next = next.split(/[ ,]+/).map(Number);
        if (next.length !== 3 || !next.every(Number.isFinite)) {
          input.setCustomValidity("Enter three coordinates.");
          input.reportValidity();
          return;
        }
      } else if (options === "indices" && next && next !== "all") {
        if (!/^\d+(?:[ ,]+\d+)*$/.test(next)) {
          input.setCustomValidity("Enter all or a list of zero-based indices.");
          input.reportValidity();
          return;
        }
        next = next.split(/[ ,]+/).map(Number);
      } else if (numeric && next) next = Number(next);
      else if (options === "true false" && next) next = next === "true";
      const obj = parts.reduce((o, k) => (o[k] ??= {}), draft);
      if (next === "") delete obj[key];
      else obj[key] = next;
      after?.(obj, next);
      if (!Object.keys(obj).length && parts.length) {
        const last = parts.pop();
        delete parts.reduce((o, k) => o[k], draft)[last];
      }
      save();
    };
    field.append(input);
    grid.append(field);
  };
}

function rotation(parent, obj, key, label, save) {
  const field = fields(parent, obj, save);
  field(label + " (degrees)", key + ".angle_degrees", null, (item, v) => {
    if (v === "") { for (const k of Object.keys(item)) delete item[k]; }
  });
  if (!key.split(".").reduce((o,k) => o?.[k], obj)) return;
  for (const [title, name, options] of [
    ["Axis", "axis", "x y z"], ["Easing", "easing", easing], ["Start ratio", "start_ratio"],
    ["End ratio", "end_ratio"], ["Pivot (mm)", "pivot_mm", "vector"],
  ]) field(title, key + "." + name, options);
}

function motion(parent, draft, save) {
  const timing = section(parent, "Timing and paths", false);
  const f = fields(timing, draft, save);
  f("Flight (seconds)", "timing.duration_seconds");
  f("Connection delay (seconds)", "timing.delay_seconds");
  f("Subassembly lead (seconds)", "timing.subassembly_lead_seconds");
  f("Easing", "timing.easing", easing);
  f("Repeated copies", "repetition.mode", "independent assembled");
  f("Reference frame", "trajectory.reference_frame", "subassembly final");
  for (const name of ["departure", "approach"]) {
    f(titleCase(name), "trajectory." + name + ".mode", "direction full none");
    if (draft.trajectory?.[name]?.mode === "direction") f("Distance (mm)", "trajectory." + name + ".distance_mm");
  }
  f("Path", "trajectory.path.type", "straight curved spiral");
  const path = draft.trajectory?.path?.type;
  if (path !== "straight") {
    f("Curvature ratio", "trajectory.path.curvature_ratio");
    f("Variation", "trajectory.path.variation");
  }
  if (path === "spiral") {
    f("Turns", "trajectory.path.turns");
    f("Radius (mm)", "trajectory.path.radius_mm");
    f("Handedness", "trajectory.path.handedness", "left right");
  }
  if (!draft.destination || draft.scheduling === "sequential") {
    f("Sequential order", "timing.order", "random left-to-right bottom-to-top outside-in inside-out distance projection");
    f("Coordinates", "timing.coordinates", "source destination");
    f("Projection vector", "timing.vector", "vector");
    f("Origin (mm)", "timing.point_mm", "vector");
  }
  f("Seed", "seed");
  for (const enter of [true, false]) {
    const key = enter ? "incoming_bricks" : "outgoing_bricks";
    const pane = section(parent, enter ? "Incoming bricks" : "Outgoing bricks", false);
    const field = fields(pane, draft, save);
    field("Behavior", key + ".mode", enter ? "fly-in materialize error" : "fly-away fade error");
    field("Timing", key + ".timing", "distributed start end");
    field("Flight offset (mm)", key + ".offset_mm", "vector");
    field("Visibility", key + ".appearance.type", "visible instant fade", (o,v) => {
      if (!v) delete draft[key].appearance;
      if (v === "instant") delete o.end_ratio;
    });
    const kind = draft[key]?.appearance?.type;
    if (kind === "fade" || kind === "instant") field("Start ratio", key + ".appearance.start_ratio");
    if (kind === "fade") {
      field("End ratio", key + ".appearance.end_ratio");
      field("Easing", key + ".appearance.easing", easing);
    }
  }
  const turns = section(parent, "Rotation", false);
  rotation(turns, draft, "model_rotation", "Model rotation", save);
  rotation(turns, draft, "spin", "Individual spin", save);
}

function placement(parent, draft, save) {
  const f = fields(parent, draft, save);
  f("Placement", "placement.mode", "original offset adjacent");
  f("Offset (mm)", "placement.offset_mm", "vector");
  f("Rotation (degrees)", "placement.rotation_degrees", "vector");
  f("Alignment", "placement.alignment", "floor center");
  if (draft.placement?.mode === "adjacent") {
    f("Direction", "placement.direction", "left right above below x -x y -y z -z");
    f("Gap (mm)", "placement.gap_mm");
    if (draft.type !== "scatter" && !draft.reserve) f("Relative to index", "placement.relative_to");
  }
}

function reserves(parent, obj, save) {
  const box = section(parent, "Leftovers", false);
  const f = fields(box, obj, save);
  f("Layout", "leftovers.type", "hidden keep scatter composition", (_, v) => {
    if (!v) delete obj.leftovers;
    else obj.leftovers = v === "composition" ? { type: v, composition: ids(v)[0] || "" } : { type: v };
  });
  const mode = obj.leftovers?.type;
  if (mode === "keep") f("First placement", "leftovers.fallback", "hidden scatter");
  if (mode === "composition") f("Reserve composition", "leftovers.composition", ids("composition"));
  if (mode === "scatter") {
    f("Gravity", "leftovers.gravity", "true false", (o,v) => { if (v) o.shared=false; });
    if (!obj.leftovers.gravity) f("Shared positions", "leftovers.shared", "true false");
    f("Scatter seed", "leftovers.seed");
  }
  if (mode === "scatter" || mode === "composition") placement(box, obj.leftovers, save);
}

function endpoint(parent, obj, index, last, save) {
  const box = section(parent, "Arrangement " + index + " · " + (obj.manual || obj.composition || "Empty"));
  const f = fields(box, obj, save);
  f("Source", "type", index === 0 || last ? "manual composition empty" : "manual composition", (o,v) => {
    const hold = o.hold_seconds;
    for (const k of Object.keys(o)) delete o[k];
    o.type = v || "manual";
    if (hold) o.hold_seconds = hold;
    if (o.type !== "empty") o[o.type] = ids(o.type)[0] || "";
    if (o.type === "manual") o.group = "all";
  });
  if (obj.type !== "empty") f(titleCase(obj.type), obj.type, ids(obj.type));
  f("Hold (seconds)", "hold_seconds");
  if (obj.type === "empty") return;
  if (obj.type === "manual") f("Final group", "group", "text", null, "Group ID or all");
  if (obj.type === "composition" && !last) f("Omit unused bricks", "omit_unused", "true false");
  placement(section(box, "Placement", false), obj, save);
  reserves(box, obj, save);
}

function preview(tab, clip, parent, index) {
  if (!previews.has(tab)) previews.set(tab, new Map());
  const states = previews.get(tab);
  if (!states.has(index)) states.set(index, {});
  const ui = states.get(index);
  ui.controller?.abort();
  clearTimeout(ui.timer);
  const pane = section(parent, "Motion preview and inventory");
  const message = element("div", "", "status-line");
  const img = element("img");
  img.alt = "Arrangement preview";
  img.hidden = true;
  const slider = element("input");
  slider.type = "range";
  slider.min = "0";
  slider.value = "0";
  slider.disabled = true;
  slider.setAttribute("aria-label", "Preview frame");
  const marks = element("div", "", "composition-actions");
  const report = element("div", "", "arrangement-report");
  const auto = element("input");
  auto.type = "checkbox";
  auto.checked = ui.auto ?? false;
  const label = element("label", "", "preview-auto-refresh");
  label.append(auto, "Auto-refresh");
  const canvas = videoDraft(tab).canvas;
  const request = {
    clip: videoClipSourceObject(clip),
    aspect: Number(canvas.aspectWidth) / Number(canvas.aspectHeight),
    profile: videoExportState(tab).exportProfileId,
  };
  const key = JSON.stringify([request, state.previewGeneration]);
  async function load(frame, render_role = "preview") {
    clearTimeout(ui.timer);
    ui.controller?.abort();
    const current = ui.controller = new AbortController();
    message.textContent = "Rendering preview…";
    try {
      await tab.pendingStructuredSourcePromise;
      if (!pane.isConnected || current.signal.aborted) return;
      const result = await sendJson("/api/previews/arrangement", { ...request, frame, render_role }, current.signal);
      if (current.signal.aborted || !pane.isConnected) return;
      ui.key = key;
      ui.result = result;
      show(result);
    } catch (error) {
      if (!current.signal.aborted) message.textContent = error.message;
    }
  }
  function show(result) {
      slider.disabled = false;
      slider.max = result.frames - 1;
      slider.value = result.frame;
      message.textContent = "Frame " + (result.frame + 1) + " of " + result.frames + " · " + result.seconds.toFixed(2) + " s" + (result.image ? "" : " · Empty");
      img.hidden = !result.image;
      if (result.image) img.src = "data:image/png;base64," + result.image;
      marks.replaceChildren(...result.markers.map((n,i) => button("Arrangement " + i, () => load(n))));
      const table = element("table");
      const row = element("tr");
      for (const key of ["Index", "Brick", "Stock", "Primary", "Leftover", "Hidden", "In", "Out"]) row.append(element("th", key));
      table.append(row);
      for (const item of result.inventory) {
        const tr = element("tr");
        for (const key of ["arrangement","brick","available","primary","leftover","hidden","incoming","outgoing"]) tr.append(element("td", String(item[key])));
        table.append(tr);
      }
      report.replaceChildren(...result.warnings.map(text => element("p", text)), table);
  }
  if (ui.result) {
    show(ui.result);
    if (ui.key !== key) message.textContent = "Preview out of date.";
  }
  if (auto.checked && ui.key !== key) ui.timer = setTimeout(() => load(Number(slider.value), "automatic"), 650);
  auto.onchange = () => {
    ui.auto = auto.checked;
    clearTimeout(ui.timer);
    if (ui.auto) load(Number(slider.value), "automatic");
  };
  slider.onchange = () => load(Number(slider.value));
  pane.append(button("Preview clip", () => load(Number(slider.value))), label, message, img, slider, marks, report);
}

function cameraFields(settings, draft, save) {
  const panel = section(settings, "Camera framing", true);
  const field = fields(panel, draft, save);
  const f = (label, key, ...args) => field(label, "camera.framing." + key, ...args);
  const config = draft.camera?.framing ?? {};
  const mode = config.mode ?? (config.bounds ? "static" : "");
  const bounds = config.bounds ?? "motion";
  f("Framing", "mode", "static dynamic cinematic", (o, value) => {
    for (const key of Object.keys(o)) {
      if (key !== "mode" && (!value || key !== "margin_ratio")) delete o[key];
    }
  }, "Default (legacy scene)");
  if (mode === "static") {
    f("Fit to", "bounds", "motion arrangements explicit", (o, value) => {
      for (const key of Object.keys(o)) {
        if (!["mode", "bounds", "margin_ratio", "include_leftovers"].includes(key)) delete o[key];
      }
      if (value === "explicit") {
        delete o.margin_ratio;
        delete o.include_leftovers;
        o.target_mm = [0, 0, 0];
        o.width_mm = 500;
      }
    }, "Motion");
    if (bounds === "explicit") {
      f("Target (mm)", "target_mm", "vector");
      f("Viewport width (mm)", "width_mm");
      return;
    }
    if (bounds === "arrangements") {
      f("Arrangement indices", "arrangements", "indices", null, "all or 0, 2");
    }
  }
  f("Margin ratio", "margin_ratio", null, null, "0.1");
  if (mode === "static-model") f("Arrangement index", "arrangement");
  if (!["static", "dynamic", "cinematic"].includes(mode)) return;
  f("Include leftovers", "include_leftovers", "true false", null, "True");
  if (mode !== "static" || bounds === "motion") {
    f("Include entrances", "include_entrances", "true false", null, "False");
    f("Include exits", "include_exits", "true false", null, "False");
  }
  if (mode === "static") return;
  f("Minimum ratio", "minimum_ratio", null, null, "0.3");
  f("Containment", "containment", "visible none", null, "Visible");
  if (mode === "dynamic") {
    f("Tracking", "tracking", "weighted settled all", null, "Weighted");
    f("Position smoothing (seconds)", "smoothing.position_seconds", null, null, "1.5");
    f("Zoom smoothing (seconds)", "smoothing.zoom_seconds", null, null, "2");
    f("Position tolerance ratio", "stability.position_tolerance_ratio", null, null, "0");
    f("Zoom tolerance ratio", "stability.zoom_tolerance_ratio", null, null, "0");
  } else {
    f("Pull back start", "pull_back.start_ratio", null, null, "0");
    f("Pull back end", "pull_back.end_ratio", null, null, "0.25");
    f("Push in start", "push_in.start_ratio", null, null, "0.7");
    f("Push in end", "push_in.end_ratio", null, null, "1");
    f("Camera easing", "easing", "linear ease-in ease-out ease-in-out", null, "Ease In Out");
  }
}

export function arrangementEditor(tab, clip, index, update) {
  const draft = structuredClone(clip.arrangement);
  const root = editorRoot(tab, index);
  const save = () => {
    // A control change can redraw the editor before the queued toggle event.
    for (const panel of root.querySelectorAll("details.arrangement-section")) {
      panel.panels[panel.panelPath] = panel.open;
    }
    let source = draft.initial;
    for (const t of draft.transitions) {
      if ((t.scheduling === "source" && source.type !== "manual") ||
          (t.scheduling === "destination" && t.destination.type !== "manual")) delete t.scheduling;
      source = t.destination;
    }
    update(tab,index,next => { next.arrangement = draft; },"Arrangement updated.");
  };
  preview(tab, clip, root, index);
  const settings = section(root, "Clip settings", false);
  const f = fields(settings,draft,save);
  f("Playback","playback","forward reverse");
  f("Scene preset","scene_preset_id",ids("scene-preset"));
  f("Seed","seed");
  f("Inventory","inventory.type","automatic set composition",(o,v) => {
    delete o.set;
    delete o.composition;
    if (v === "set" || v === "composition") o[v] = ids(v)[0] || "";
  });
  const kind=draft.inventory?.type;
  if (kind === "set" || kind === "composition") f("Inventory source","inventory."+kind,ids(kind));
  if (kind === "set") f("Include extras","inventory.include_extras","true false");
  f("Visibility","inventory.mode","flexible conserved");
  cameraFields(settings, draft, save);
  rotation(settings,draft,"camera.orbit","Camera orbit",save);
  reserves(settings,draft,save);
  endpoint(root,draft.initial,0,false,save);
  const list=draft.transitions;
  for (const [i,t] of list.entries()) {
    const source=i ? list[i-1].destination : draft.initial;
    const authority=t.scheduling && t.scheduling !== "automatic" ? t.scheduling :
      t.destination.type === "manual" ? "destination" : source.type === "manual" ? "source" : "simultaneous";
    const box=section(root,"Transition " + (i+1) + " · " + authority);
    const tf=fields(box,t,save);
    tf("Style","style",ids("transition-style"));
    tf("Scheduling","scheduling",["automatic","simultaneous","sequential",
      ...(source.type==="manual"?["source"]:[]),...(t.destination.type==="manual"?["destination"]:[])]);
    tf("Matching","matching","nearest random");
    motion(box,t,save);
    const actions=element("div","","composition-actions");
    for (const delta of [-1,1]) {
      const j=i+delta;
      actions.append(button(delta<0?"Move up":"Move down",()=>{
        [list[i],list[j]]=[list[j],list[i]];
        save();
      }, !list[j] || [list[j]?.destination.type,t.destination.type].includes("empty")));
    }
    actions.append(button("Remove",()=>{list.splice(i,1);save();},list.length===1));
    box.append(actions);
    endpoint(root,t.destination,i+1,i===list.length-1,save);
  }
  root.append(button("Add transition",()=>{
    const j=list.length-Number(list.at(-1).destination.type==="empty");
    list.splice(j,0,{destination:{type:"manual",manual:ids("manual")[0] || "",group:"all"}});
    save();
  }));
  return root;
}

export function transitionStyleEditor(tab,data,apply) {
  const draft=structuredClone(pendingStructuredDraft(tab,"transition-style") || data);
  const root=editorRoot(tab, "style");
  const save=()=>apply(tab,draft,"Transition style updated.",{ draftKey:"transition-style" });
  fields(root,draft,save)("Description","description","text");
  motion(root,draft,save);
  return root;
}
