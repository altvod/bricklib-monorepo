import { assetDetailData, makeElement, pendingStructuredDraft } from "../foundation.js";
import { makeCompanionSection } from "../preview-controls.js";
import { state } from "../state.js";

export function rendererEditor(tab, apply) {
  const section = makeCompanionSection("Renderer");
  const engines = state.project.render_engines;
  const draft = pendingStructuredDraft(tab, "renderer-preset") || assetDetailData(tab);
  if (!draft) return section;
  const engine = engines.find(item => item.id === draft.engine);
  const fields = makeElement("div", { className: "reflection-controls" });
  section.append(fields);
  function update(next) {
    apply(tab, next, "Renderer updated.", {draftKey: "renderer-preset", normalizedDraft: next});
  }
  function select(label, options, value, change) {
    const field = makeElement("label", {className: "structured-field"});
    const control = makeElement("select", {className: "structured-input"});
    for (const [key, name] of options) control.add(new Option(name, String(key)));
    control.value = String(value);
    control.onchange = () => change(options[control.selectedIndex][0]);
    field.append(makeElement("span", {text: label}), control);
    fields.append(field);
  }
  select("Engine", engines.map(item => [item.id, item.name]), draft.engine,
    id => update({engine: id, settings: {}}));
  if (!engine) return section;
  for (const setting of engine.settings) {
    const choices = typeof setting.default === "boolean"
      ? [[true, "On"], [false, "Off"]] : setting.choices.map(value => [value, String(value)]);
    select(setting.label, choices, draft.settings?.[setting.key] ?? setting.default,
      value => update({engine: engine.id, settings: {...draft.settings, [setting.key]: value}}));
  }
  section.append(makeElement("p", {className: "status-line", text: engine.description}));
  if (!engine.available) section.append(makeElement("p", {text: engine.reason}));
  return section;
}
