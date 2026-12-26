import { renderFormulaInput } from "./controls.js";
import { makeElement, renderStructuredNumberInput } from "./foundation.js";

const components = ["dx", "dy", "dz"];
const presets = {
  x: { dx: 1, dy: 0, dz: 0 },
  y: { dx: 0, dy: 1, dz: 0 },
  z: { dx: 0, dy: 0, dz: 1 },
};

export function directionField(direction, geometry, update) {
  const box = makeElement("div", { className: "print-direction" });
  const label = makeElement("label", { className: "structured-field" });
  const title = geometry ? "Print direction" : "Default print direction";
  const select = makeElement("select", { className: "structured-input" });
  if (geometry) select.add(new Option("Material default", "inherit"));
  for (const axis of Object.keys(presets)) select.add(new Option(axis.toUpperCase(), axis));
  select.add(new Option("Custom", "custom"));
  let vector = typeof direction === "string" ? presets[direction] : direction;
  const preset = Object.keys(presets).find(axis =>
    components.every(key => String(vector?.[key]) === String(presets[axis][key])));
  select.value = !vector ? "inherit" : preset || "custom";
  label.append(makeElement("span", { text: title }), select);
  const fields = makeElement("div", { className: "print-components" });
  const message = makeElement("span", { className: "status-line" });
  message.setAttribute("role", "status");
  function edit(key, value) {
    vector = { ...vector, [key]: geometry ? value : Number(value) };
    if (!geometry && (value === "" || !components.some(k => vector[k]))) {
      message.textContent = "Enter a nonzero vector to apply the new direction.";
      return;
    }
    message.textContent = "";
    update(vector);
  }
  function showFields() {
    fields.replaceChildren();
    message.textContent = "";
    if (select.value !== "custom") return;
    for (const key of components) {
      const change = value => edit(key, value);
      fields.append(geometry
        ? renderFormulaInput(key, String(vector[key]), change)
        : renderStructuredNumberInput(key, vector[key], { step: "any" }, change));
    }
    if (geometry) message.textContent = "Use unitless numbers or formulas in the original model coordinates.";
  }
  select.onchange = () => {
    if (select.value === "custom") {
      vector ||= presets.z;
    } else {
      vector = presets[select.value] ?? null;
    }
    showFields();
    update(vector);
  };
  showFields();
  box.append(label, fields, message);
  return box;
}

// This diagram has a fixed model-local frame, independent of the preview camera.
function drawDirection(container, tab) {
  const data = tab.details?.data || {};
  const material = tab.asset.asset_type === "material";
  const layers = data.print_layers;
  const raw = layers?.direction ?? "z";
  const vector = typeof raw === "string" ? presets[raw] : raw;
  const values = material ? components.map(key => Number(vector[key])) : data.resolved_print_direction;
  container.replaceChildren();
  if (!values || (material && !layers?.enabled && !data.transmission?.layer_height_mm)) {
    container.textContent = data.print_direction_error ||
      (material ? "Print layers are off." : "Each material supplies its own direction.");
    return;
  }
  const scale = Math.max(...values.map(Math.abs));
  const unit = values.map(x => x / scale);
  const length = Math.hypot(...unit);
  const [x, y, z] = unit.map(n => n / length);
  const canvas = makeElement("canvas");
  canvas.width = canvas.height = 208;
  const ctx = canvas.getContext("2d");
  ctx.scale(2, 2);
  ctx.translate(52, 52);
  ctx.font = "11px system-ui";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  const project = (a, b, c) => [0.866 * (a - b), 0.5 * (a + b) - c];
  for (const [label, axis] of Object.entries(presets)) {
    const [u,v] = project(axis.dx, axis.dy, axis.dz);
    ctx.strokeStyle = ctx.fillStyle = getComputedStyle(container).color;
    ctx.beginPath();
    ctx.moveTo(-26*u, -26*v);
    ctx.lineTo(35*u, 35*v);
    ctx.stroke();
    ctx.fillText(label.toUpperCase(), 44*u, 44*v);
  }
  const [u,v] = project(x, y, z);
  const size = 31 * Math.hypot(u, v);
  ctx.rotate(Math.atan2(v, u));
  ctx.strokeStyle = ctx.fillStyle = "#1487cb";
  ctx.lineWidth = 3;
  ctx.beginPath();
  if (size < 4) {
    ctx.arc(0, 0, 4, 0, Math.PI*2);
  } else {
    ctx.moveTo(0, 0);
    ctx.lineTo(size, 0);
    ctx.lineTo(size-6, -4);
    ctx.moveTo(size, 0);
    ctx.lineTo(size-6, 4);
  }
  ctx.stroke();
  const text = [x, y, z].map(n => Number(n.toFixed(4))).join(", ");
  container.append(canvas, makeElement("span", { text: 'Model-local unit vector (' + text + ')' }));
}

export function directionPreview(tab) {
  const panel = makeElement("details", { className: "direction-preview" });
  panel.dataset.directionTab = tab.tabId;
  panel.open = Boolean(tab.companionState?.showDirection);
  const diagram = makeElement("div");
  panel.append(makeElement("summary", { text: "Build direction" }), diagram);
  panel.ontoggle = () => {
    tab.companionState ||= {};
    tab.companionState.showDirection = panel.open;
    if (panel.open) drawDirection(diagram, tab);
  };
  if (panel.open) drawDirection(diagram, tab);
  return panel;
}

export function refreshDirection(tab) {
  const panel = document.querySelector(".direction-preview[open]");
  if (panel?.dataset.directionTab === String(tab.tabId)) drawDirection(panel.lastChild, tab);
}
