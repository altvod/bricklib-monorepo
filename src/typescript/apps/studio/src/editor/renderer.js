import { assetDetailData, makeElement, pendingStructuredDraft } from "../foundation.js";
import { makeCompanionSection } from "../preview-controls.js";
import { state } from "../state.js";

export function rendererEditor(tab, apply) {
  const section = makeCompanionSection("Renderer");
  const engines = state.project.render_engines;
  const draft = pendingStructuredDraft(tab, "renderer-preset") || assetDetailData(tab);
  if (!draft) return section;
  const engine = engines.find(item => item.id === draft.engine);
  const settings = draft.settings ?? {};
  const closed = tab.companionState.closedRendererGroups ??= {};
  function update(id, values) {
    apply(tab, {engine: id, settings: values}, "Renderer updated.", {
      draftKey: "renderer-preset", normalizedDraft: {engine: id, settings: values},
    });
  }
  function select(parent, label, options, value, change) {
    const field = makeElement("label", {className: "structured-field"});
    const control = makeElement("select", {className: "structured-input"});
    for (const [key, name] of options) control.add(new Option(name, String(key)));
    control.value = String(value);
    control.onchange = () => change(options[control.selectedIndex][0]);
    field.append(makeElement("span", {text: label}), control);
    parent.append(field);
    return control;
  }
  select(section, "Engine", engines.map(item => [item.id, item.name]), draft.engine,
    id => update(id, {}));
  if (!engine) return section;
  section.append(makeElement("p", {className: "status-line", text: engine.description}));
  if (!engine.available) section.append(makeElement("p", {text: engine.reason}));
  if (engine.automatic && engine.settings.some(f =>
    f.manual_only.includes(settings[f.key] ?? f.default))) {
    section.append(makeElement("p", {className:"status-line",
      text:"Automatic previews use the default renderer. Refresh or render once for these settings."}));
  }
  const groups = new Map();
  const values = {...Object.fromEntries(engine.settings.map(f => [f.key, f.default])), ...settings};
  function change(key, value) {
    const next = {...settings};
    if (value === undefined) delete next[key];
    else next[key] = value;
    const limit = value ?? engine.settings.find(f => f.key === key).default;
    for (const f of engine.settings) {
      if (f.limited_by === key && typeof limit === "number" && next[f.key] > limit) delete next[f.key];
    }
    update(engine.id, next);
  }
  for (const f of engine.settings) {
    if (!groups.has(f.group)) {
      const group = makeElement("details", {className: "renderer-group"});
      group.open = !closed[f.group];
      group.ontoggle = () => { closed[f.group] = !group.open; };
      group.append(makeElement("summary", {text: f.group}));
      section.append(group);
      const fields = makeElement("div", {className:"renderer-fields"});
      group.append(fields);
      groups.set(f.group, fields);
    }
    const row = makeElement("div", {className: "renderer-setting"});
    groups.get(f.group).append(row);
    const choices = typeof f.default === "boolean" ? [[true, "On"], [false, "Off"]]
      : f.choices.map((value, i) => [value, f.labels[i] ?? (value === "auto" ? "Auto" : String(value))]);
    const control = select(row, f.label, choices, values[f.key], value => change(f.key, value));
    row.title = f.description;
    control.disabled = !!f.enabled_by && !values[f.enabled_by];
    if (f.limited_by) choices.forEach(([value], i) => {
      control.options[i].disabled = value > values[f.limited_by];
    });
    const reset = makeElement("button", {className: "action-button compact", text: "↺"});
    reset.type = "button";
    reset.title = "Reset " + f.label + " to " + f.default;
    reset.setAttribute("aria-label", "Reset " + f.label);
    reset.disabled = !(f.key in settings);
    reset.onclick = () => change(f.key, undefined);
    row.append(reset);
  }
  if (groups.size) {
    const reset = makeElement("button", {className: "action-button compact", text: "Reset to defaults"});
    reset.type = "button";
    reset.disabled = !Object.keys(settings).length;
    reset.onclick = () => update(engine.id, {});
    section.append(reset);
  }
  return section;
}
