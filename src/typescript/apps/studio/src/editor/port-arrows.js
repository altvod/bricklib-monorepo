import { previewImageUrl, saveEditorWorkspace } from "../browser.js";
import { tabSourceReady } from "../editing.js";
import { brickGeometryPreviewColor, makeElement } from "../foundation.js";
import { createIcon } from "../icons.ts";
import { loadAssetPreview } from "../models.js";
import { editorPreviewRenderSnapshot, previewAssetGeneration, previewViewControlsEnabled } from "../preview.js";
import { showError } from "../shell.js";
import { state } from "../state.js";
import { previewAvailableForTab, previewViewStateForTab } from "../values.js";
import { createViewControls } from "../view-controls.js";

const requests = new WeakMap();
const el = (tag, className, text) => makeElement(tag, { className, text });

async function image(src) {
  const img = new Image();
  img.src = src;
  await img.decode();
  return img;
}

async function loadLayers(tab, snapshot, view, size) {
  const result = await loadAssetPreview(tab.asset, {}, {
    draftContent: snapshot.content, viewState: view, portArrows: { size },
  });
  if (!result.port_layers) throw new Error(result.message || "Ports unavailable.");
  const [solid, ghost] = await Promise.all([
    image(previewImageUrl(result.preview_url)),
    image("data:image/png;base64," + result.port_layers.xray),
  ]);
  const ports = result.port_layers.ports.map(port => ({
    ...port, samples: new DataView(Uint8Array.from(atob(port.samples), c => c.charCodeAt(0)).buffer),
  }));
  return { solid, ghost, ports };
}

function drawLabels(ctx, ports, highlight) {
  const side = Math.min(ctx.canvas.clientWidth, ctx.canvas.clientHeight);
  const font = Math.max(26, Math.min(56, Math.round(11 * ctx.canvas.width / side)));
  const height = font + 16;
  ctx.font = `600 ${font}px system-ui`;
  ctx.textBaseline = "middle";
  const boxes = [];
  for (const { name, tail: [x, y] } of ports) {
    const w = Math.min(ctx.canvas.width - 12, ctx.measureText(name).width + 26);
    const left = Math.max(6, Math.min(ctx.canvas.width - w - 6, x - w / 2));
    let top = Math.max(6, Math.min(ctx.canvas.height - height - 6, y + (y < ctx.canvas.height / 2 ? -height - 12 : 12)));
    for (let step = 0; step < 18; step++) {
      if (!boxes.some(b => left < b.right && left + w > b.left && Math.abs(top - b.top) < height + 4)) break;
      top = (top + height + 6) % (ctx.canvas.height - height - 6);
    }
    boxes.push({ left, right: left + w, top });
    ctx.fillStyle = name === highlight ? "#a33b00" : "#143053ed";
    ctx.beginPath();
    ctx.roundRect(left, top, w, height, 9);
    ctx.fill();
    ctx.fillStyle = "white";
    ctx.fillText(name, left + 13, top + height / 2, w - 26);
  }
}

function paint(canvas, layers, settings, highlight) {
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  const { solid, ghost, ports } = layers;
  const { width, height } = canvas;
  const opacity = settings.opacity / 100;
  ctx.clearRect(0, 0, width, height);
  ctx.globalAlpha = Math.min(1, opacity / .2);
  ctx.drawImage(ghost, 0, 0);
  ctx.globalAlpha = Math.max(0, (opacity - .2) / .8);
  ctx.drawImage(solid, 0, 0);
  ctx.globalAlpha = 1;
  const pixels = ctx.getImageData(0, 0, width, height);
  const surface = pixels.data.slice();
  const nearest = new Float32Array(width * height).fill(Infinity);
  const labels = [];
  for (const port of ports) {
    if (!selected(settings, port.name)) continue;
    const ink = port.name === highlight ? [246, 85, 8] : [23, 94, 201];
    const data = port.samples;
    let visible = false;
    // Each 10-byte record contains a pixel, clip depth, crossing count and ink flag.
    for (let i = 0; i < data.byteLength; i += 10) {
      const index = data.getUint32(i, true);
      const depth = data.getFloat32(i + 4, true);
      if (depth >= nearest[index]) continue;
      const transmission = (1 - opacity) ** (2.5 * data.getUint8(i + 8));
      if (transmission < 1 / 255) continue;
      nearest[index] = depth;
      visible = true;
      const p = index * 4;
      const colored = data.getUint8(i + 9);
      for (let channel = 0; channel < 3; channel++) {
        const color = colored ? ink[channel] : 255;
        const face = 255 + (surface[p + channel] - 255) * surface[p + 3] / 255;
        pixels.data[p + channel] = transmission * color + (1 - transmission) * face;
      }
      pixels.data[p + 3] = 255;
    }
    if (visible && settings.names) labels.push(port);
  }
  ctx.putImageData(pixels, 0, 0);
  drawLabels(ctx, labels, highlight);
}

function selected(settings, name) {
  return settings.isolated === null ? !settings.hidden.has(name) : settings.isolated === name;
}

export function portArrows(tab, { openAsset, renderEditor }) {
  const panel = el("section", "port-arrows");
  if (!tabSourceReady(tab) || !previewAvailableForTab(tab)) {
    panel.textContent = tabSourceReady(tab) ? "Ports unavailable." : "Loading brick…";
    return panel;
  }
  const snapshot = editorPreviewRenderSnapshot(tab);
  const view = previewViewStateForTab(tab);
  const settings = tab.companionState.arrows ||= {
    opacity: 20, size: 100, names: false, hidden: new Set(), isolated: null,
  };
  const host = el("div", "editor-preview port-viewport preview-fit");
  host.tabIndex = 0;
  const canvas = el("canvas", "port-canvas preview-frame");
  canvas.setAttribute("aria-label", "Connection positions on " + tab.asset.asset_id);
  const status = el("span", "port-status");
  status.setAttribute("role", "status");
  host.append(canvas, status);
  if (previewViewControlsEnabled()) host.append(createViewControls({
    view, modes: ["camera", "object"], keyboardTarget: host,
    onChange(next) {
      tab.companionState.previewView = next;
      saveEditorWorkspace();
      renderEditor();
    },
  }));
  panel.append(host);
  let layers;
  let highlight = null;
  let timer;
  const redraw = () => { if (layers) paint(canvas, layers, settings, highlight); };
  function slider(label, key, min, max) {
    const row = el("label", "port-slider");
    const input = el("input", "companion-slider");
    Object.assign(input, { type: "range", min, max, step: 5, value: settings[key] });
    input.setAttribute("aria-label", label);
    const value = el("output", "", settings[key] + "%");
    input.oninput = () => {
      settings[key] = Number(input.value);
      value.textContent = input.value + "%";
      if (key === "opacity") redraw();
      else {
        clearTimeout(timer);
        timer = setTimeout(() => { if (panel.isConnected) refresh(); }, 180);
      }
    };
    row.append(label, input, value);
    panel.append(row);
  }
  slider("Brick opacity", "opacity", 0, 100);
  slider("Arrow size", "size", 50, 150);
  const names = el("label", "preview-auto-refresh");
  const checkbox = el("input");
  checkbox.type = "checkbox";
  checkbox.checked = settings.names;
  checkbox.onchange = () => { settings.names = checkbox.checked; redraw(); };
  names.append(checkbox, "Show names");
  const actions = el("div", "port-actions");
  const list = el("div", "port-rows");
  actions.append(names);
  list.setAttribute("aria-label", "Connections");
  list.setAttribute("role", "group");
  for (const label of ["All", "None"]) {
    const button = el("button", "action-button compact", label);
    button.type = "button";
    button.onclick = () => {
      settings.isolated = null;
      settings.hidden = new Set(label === "All" ? [] : layers.ports.map(p => p.name));
      sync();
    };
    actions.append(button);
  }
  panel.append(actions, list);
  function sync() {
    for (const row of list.children) {
      const name = row.dataset.name;
      row.querySelector("input").checked = selected(settings, name);
      row.querySelector(".port-name").setAttribute("aria-pressed", String(settings.isolated === name));
      row.classList.toggle("highlight", name === highlight);
    }
    redraw();
  }
  function focus(name) {
    highlight = name;
    sync();
  }
  panel.addEventListener("port-highlight", event => focus(event.detail));
  function connectionRow({ name, port }) {
    const row = el("div", "port-row");
    row.dataset.name = name;
    row.onmouseenter = () => focus(name);
    row.onmouseleave = () => focus(null);
    const check = el("input");
    check.type = "checkbox";
    check.setAttribute("aria-label", "Show " + name);
    check.onchange = () => {
      if (settings.isolated !== null) {
        settings.hidden = new Set(layers.ports.filter(p => p.name !== settings.isolated).map(p => p.name));
        settings.isolated = null;
      }
      if (check.checked) settings.hidden.delete(name);
      else settings.hidden.add(name);
      sync();
    };
    const isolate = el("button", "port-name", name);
    isolate.type = "button";
    isolate.dataset.hint = "Isolate this connection. Click again to restore the previous selection.";
    isolate.onclick = () => { settings.isolated = settings.isolated === name ? null : name; sync(); };
    isolate.onfocus = () => focus(name);
    isolate.onblur = () => focus(null);
    const reference = el("button", "companion-reference");
    reference.type = "button";
    reference.append(createIcon("connection-port", "companion-reference-icon"), port);
    reference.onclick = () => openAsset({ owner: tab.asset.asset_ref.owner, kind: "connection-port", id: port }).catch(showError);
    row.append(check, isolate, reference);
    return row;
  }
  let sequence = 0;
  async function refresh() {
    const current = ++sequence;
    status.textContent = "Rendering ports…";
    actions.hidden = !layers;
    const key = JSON.stringify([view, settings.size, brickGeometryPreviewColor(), state.previewGeneration, previewAssetGeneration(tab.asset)]);
    let cached = requests.get(tab);
    if (cached?.snapshot !== snapshot || cached.key !== key) {
      cached = { key, snapshot, promise: loadLayers(tab, snapshot, view, settings.size) };
      requests.set(tab, cached);
    }
    try {
      const next = await cached.promise;
      if (current !== sequence || !panel.isConnected) return;
      layers = next;
      canvas.width = layers.solid.naturalWidth;
      canvas.height = layers.solid.naturalHeight;
      if (!layers.ports.some(p => p.name === settings.isolated)) settings.isolated = null;
      list.replaceChildren(...layers.ports.map(connectionRow));
      actions.hidden = !layers.ports.length;
      status.textContent = layers.ports.length ? "" : "No ports.";
      sync();
    } catch (error) {
      if (sequence !== current) return;
      if (requests.get(tab) === cached) requests.delete(tab);
      status.textContent = error.message;
    }
  }
  refresh();
  return panel;
}
