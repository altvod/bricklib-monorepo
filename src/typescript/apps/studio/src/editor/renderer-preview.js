import { searchableFilter } from "../asset-filters.js";
import { makeElement } from "../foundation.js";
import { rendererSubject } from "../preview.js";
import { state } from "../state.js";
import { setupAssetDropTarget } from "../structure.js";
import { knownAssetsOfType } from "../values.js";

const qualified = asset => asset.library_id + "." + asset.asset_id;

export function rendererPreview(tab, viewport, refresh) {
  const panel = makeElement("div", { className: "renderer-preview" });
  const controls = makeElement("div", { className: "renderer-subject" });
  const selection = rendererSubject(tab);
  const options = [{ value: "", label: "Sample" }];
  for (const asset of knownAssetsOfType("materialized-brick")) {
    options.push({ value: qualified(asset), label: qualified(asset) });
  }
  const choose = id => {
    tab.companionState.inspection = null;
    tab.companionState.rendererBrick = id;
    refresh();
  };
  const selected = options.find(o => o.value === (selection.materialized_brick_id || ""));
  const [picker, popup] = searchableFilter(
    { label: "Subject", options }, selected || { label: "Missing brick" }, choose,
  );
  const subject = makeElement("div", { className: "structured-field" });
  subject.append(makeElement("span", { text: "Subject" }), picker, popup);
  const scene = makeElement("label", { className: "structured-field" });
  const select = makeElement("select", { className: "structured-input" });
  for (const id of Object.keys(state.project.scene_renderers)) select.add(new Option(id, id));
  select.value = selection.scene_preset_id;
  select.onchange = () => {
    tab.companionState.rendererScene = select.value;
    refresh();
  };
  scene.append(makeElement("span", { text: "Scene" }), select);
  controls.append(subject, scene);
  const result = makeElement("div", { className: "renderer-result" });
  result.setAttribute("role", "status");
  inspect(viewport, tab.companionState);
  panel.append(controls, viewport, result);
  setupAssetDropTarget(panel, ["materialized-brick"], asset => choose(qualified(asset)));
  return panel;
}

// Inspect the rendered pixels locally. No new render is needed for magnification.
function inspect(viewport, ui) {
  const pose = ui.inspection ||= { zoom: 1, x: 0, y: 0 };
  function apply() {
    viewport.style.setProperty("--inspect-scale", pose.zoom);
    for (const [axis, size] of [["x", viewport.clientWidth], ["y", viewport.clientHeight]]) {
      const bound = (pose.zoom - 1) * size / 2;
      if (size) pose[axis] = Math.max(-bound, Math.min(bound, pose[axis]));
      viewport.style.setProperty("--inspect-" + axis, pose[axis] + "px");
    }
  }
  viewport.onwheel = event => {
    event.preventDefault();
    const previous = pose.zoom;
    pose.zoom = Math.max(1, Math.min(8, previous * Math.exp(-event.deltaY * 0.002)));
    const rect = viewport.getBoundingClientRect();
    pose.x += (event.clientX - rect.left - rect.width / 2 - pose.x) * (1 - pose.zoom / previous);
    pose.y += (event.clientY - rect.top - rect.height / 2 - pose.y) * (1 - pose.zoom / previous);
    apply();
  };
  viewport.onpointerdown = event => {
    if (pose.zoom === 1 || event.target.tagName !== "IMG") return;
    event.preventDefault();
    viewport.setPointerCapture(event.pointerId);
  };
  viewport.onpointermove = event => {
    if (!viewport.hasPointerCapture(event.pointerId)) return;
    pose.x += event.movementX;
    pose.y += event.movementY;
    apply();
  };
  viewport.ondblclick = event => {
    if (event.target.tagName !== "IMG") return;
    Object.assign(pose, {zoom: 1, x: 0, y: 0});
    apply();
  };
  apply();
}

export function rendererStatus(viewport, result, options) {
  const bar = viewport.parentElement?.querySelector(".renderer-result");
  if (!bar) return;
  const job = options.tab.companionState.rendererRequest;
  bar.replaceChildren();
  if (result?.status === "ready") {
    const engine = state.project.render_engines.find(item => item.id === result.engine);
    const parts = [engine?.name || result.engine, result.size];
    if (result.seconds != null) parts.push(result.seconds.toFixed(2) + " s");
    if (result.cached) parts.push("Cached");
    if (options.rendererSelection.render_role === "navigation") parts.unshift("Navigation preview");
    bar.textContent = parts.join(" · ");
  } else if (job && ["rendering", "queued"].includes(result?.status)) {
    const cancel = makeElement("button", {className:"action-button compact", text:"Cancel"});
    cancel.type = "button";
    cancel.onclick = () => job.abort();
    bar.append(cancel);
  }
}
