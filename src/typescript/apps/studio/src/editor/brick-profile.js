import { previewImageUrl } from "../browser.js";
import { tabSourceReady } from "../editing.js";
import { brickGeometryPreviewColor, makeElement } from "../foundation.js";
import { loadAssetPreview } from "../models.js";
import { currentEditorExportSnapshot, editorPreviewRenderSnapshot, previewAssetGeneration } from "../preview.js";
import { makeActionButton } from "../preview-controls.js";
import { previewAvailableForTab } from "../values.js";
import { state } from "../state.js";
import { runStill, exportRendererField } from "./still-render.js";

const previews = new WeakMap();

function profileViewer(dialog, image, save) {
  dialog.classList.add("profile-dialog");
  const viewport = makeElement("div", { className: "profile-viewport" });
  viewport.tabIndex = 0;
  viewport.append(image);
  dialog.append(viewport);
  let zoom = null;
  function resize(value) {
    zoom = value;
    const fit = Math.min(viewport.clientWidth / image.naturalWidth, viewport.clientHeight / image.naturalHeight);
    const x = (viewport.scrollLeft + viewport.clientWidth / 2) / viewport.scrollWidth;
    const y = (viewport.scrollTop + viewport.clientHeight / 2) / viewport.scrollHeight;
    image.style.width = Math.round(image.naturalWidth * (zoom ?? fit)) + "px";
    viewport.scrollLeft = viewport.scrollWidth * x - viewport.clientWidth / 2;
    viewport.scrollTop = viewport.scrollHeight * y - viewport.clientHeight / 2;
  }
  for (const [label, value] of [["Fit", null], ["−", 0.8], ["+", 1.25], ["100%", 1]]) {
    const button = makeElement("button", { className: "action-button compact", text: label });
    button.type = "button";
    button.setAttribute("aria-label", ({ "−": "Zoom out", "+": "Zoom in" })[label] || label);
    button.onclick = () => resize(value === null || value === 1 ? value :
      Math.max(.05, Math.min(4, image.width / image.naturalWidth * value)));
    save.before(button);
  }
  image.draggable = false;
  viewport.onpointerdown = event => {
    if (event.button !== 0) return;
    viewport.setPointerCapture(event.pointerId);
    const x = viewport.scrollLeft + event.clientX;
    const y = viewport.scrollTop + event.clientY;
    viewport.onpointermove = move => viewport.scrollTo(x - move.clientX, y - move.clientY);
  };
  viewport.onlostpointercapture = () => { viewport.onpointermove = null; };
  const observer = new ResizeObserver(() => { if (zoom === null) resize(null); });
  observer.observe(viewport);
  dialog.addEventListener("close", () => observer.disconnect(), { once: true });
  resize(null);
}

export function brickProfile(tab) {
  const panel = makeElement("section", { className: "brick-profile" });
  if (!tabSourceReady(tab) || !previewAvailableForTab(tab)) {
    panel.textContent = tabSourceReady(tab) ? "Profile preview unavailable." : "Loading brick…";
    return panel;
  }
  const tools = makeElement("div", { className: "profile-tools" });
  const result = makeElement("div", { className: "profile-result" });
  result.setAttribute("aria-live", "polite");
  panel.append(tools, result);
  const settings = {};
  for (const [field, title, choices] of [
    ["layout", "Layout", ["Landscape", "Portrait", "Square"]],
    ["connections", "Connections", ["Standard", "None", "Detailed", "Auto"]],
  ]) {
    const key = "bricklib.profile." + field;
    const label = makeElement("label", { text: title });
    const select = makeElement("select", { className: "structured-input" });
    select.setAttribute("aria-label", title);
    for (const name of choices) select.add(new Option(name, name.toLowerCase()));
    const saved = localStorage.getItem(key);
    if (choices.some(name => name.toLowerCase() === saved)) select.value = saved;
    settings[field] = select.value;
    select.onchange = () => {
      settings[field] = select.value;
      localStorage.setItem(key, select.value);
      refresh();
    };
    label.append(select);
    tools.append(label);
  }
  const id = tab.asset.asset_id;
  const selection = tab.companionState.profileSelection ??= {};
  const scene = makeElement("select", {className:"structured-input"});
  scene.setAttribute("aria-label","Scene preset");
  const fallback = state.project.studio?.brick_profile?.scene_preset_id ?? state.project.default_scene_preset_id;
  scene.add(new Option("Default · " + fallback,""));
  for (const value of state.project.scene_preset_ids) scene.add(new Option(value,value));
  scene.value = selection.sceneId ?? "";
  scene.onchange = () => { selection.sceneId = scene.value; refresh(); };
  const rendererField = exportRendererField("brick_profile",selection);
  tools.append(scene,rendererField);
  async function render(snapshot, signal, exporting=false) {
    const response = await loadAssetPreview(tab.asset, {}, {
      rendererSelection: {
        scene_preset_id:scene.value || undefined,
        ...(exporting && selection.rendererPresetId ? {renderer_preset_id:selection.rendererPresetId} :
          {render_role:exporting ? "export" : signal || tab.companionState.explicitPreview ? "preview" : "automatic"}),
      },
      draftContent: snapshot.content, brickProfile: { ...settings }, signal,
    });
    if (!response.preview_url) throw new Error(response.message || "Profile unavailable.");
    return { url: previewImageUrl(response.preview_url), filename: id + "-profile.png", viewer: profileViewer };
  }
  function open(preview) {
    runStill(async (_, all, signal) => {
      const snapshot = await currentEditorExportSnapshot(tab);
      signal.throwIfAborted();
      const result = render(snapshot, signal,!preview);
      if (!preview) {
        delete selection.rendererPresetId;
        rendererField.querySelector("select").selectedIndex = 0;
      }
      return result;
    }, {}, id + " profile", preview, false);
  }
  const actions = makeElement("div", { className: "profile-tools" });
  for (const [label, icon, preview] of [["Expand", "expand", true], ["Export PNG", "download", false]]) {
    const button = makeActionButton("compact", label, icon);
    button.type = "button";
    button.onclick = () => open(preview);
    actions.append(button);
  }
  panel.insertBefore(actions, result);
  let sequence = 0;
  async function refresh() {
    const current = ++sequence;
    const snapshot = editorPreviewRenderSnapshot(tab);
    const key = JSON.stringify([scene.value, tab.companionState.explicitPreview, settings, brickGeometryPreviewColor(), state.previewGeneration, previewAssetGeneration(tab.asset)]);
    let cached = previews.get(tab);
    if (cached?.snapshot !== snapshot || cached.key !== key) {
      cached = { snapshot, key, promise: render(snapshot) };
      previews.set(tab, cached);
    }
    result.textContent = "Rendering profile…";
    try {
      const { url } = await cached.promise;
      if (sequence !== current) return;
      const button = makeElement("button", { className: "profile-card" });
      button.type = "button";
      button.setAttribute("aria-label", "Expand brick profile");
      button.onclick = () => open(true);
      const image = makeElement("img");
      image.alt = id + " brick profile";
      image.src = url;
      await image.decode();
      if (sequence !== current) return;
      button.append(image);
      result.replaceChildren(button);
    } catch (error) {
      if (sequence !== current) return;
      if (previews.get(tab) === cached) previews.delete(tab);
      result.textContent = error.message;
    }
  }
  refresh();
  return panel;
}
