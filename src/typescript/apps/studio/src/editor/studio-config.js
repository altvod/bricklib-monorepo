import { sendJson } from "../api.ts";
import { saveEditorWorkspace } from "../browser.js";
import { makeElement, nextSourceDraftSequence } from "../foundation.js";
import { makeCompanionSection } from "../preview-controls.js";
import { syncTabDirty } from "../values.js";

import { state } from "../state.js";

function fieldLabel(key) {
  const name = key.replace("_renderer_preset_id", " renderer").replace("_preset_id"," preset");
  return name[0].toUpperCase()+name.slice(1);
}

function change(tab, group, key, value, renderEditor) {
  const detail = structuredClone(tab.studioDraft);
  detail.version = 2;
  detail[group] ||= {};
  if (value) detail[group][key] = value;
  else delete detail[group][key];
  if (!Object.keys(detail[group]).length) delete detail[group];
  tab.studioDraft = detail;
  nextSourceDraftSequence(tab);
  const pending = sendJson("/api/config-files/check-update", {
    config_ref: tab.fileRef, updated_content: tab.content, detail,
  }).then(result => {
    if (pending !== tab.pendingStructuredSourcePromise) return;
    tab.content = result.updated_content;
    tab.diagnostics = result.diagnostics;
    tab.lastResult = null;
    syncTabDirty(tab);
    saveEditorWorkspace();
  }).catch(error => {
    if (pending !== tab.pendingStructuredSourcePromise) return;
    tab.sourceNeedsParsing = true;
    tab.primaryView = "diagnostics";
    tab.diagnostics = [{severity: "error", message: error.message}];
    throw error;
  }).finally(() => {
    if (pending !== tab.pendingStructuredSourcePromise) return;
    delete tab.pendingStructuredSourcePromise;
    renderEditor();
  });
  tab.pendingStructuredSourcePromise = pending;
  // Tab switches and save await this promise. Diagnostics also cover idle edits.
  pending.catch(() => {});
  renderEditor();
}

export function studioConfigEditor(tab, reference, renderEditor) {
  const panel = makeElement("section", { className: "asset-editor-card structured-editor-panel" });
  panel.inert = tab.busy;
  const draft = tab.studioDraft;
  if (!draft) return panel;
  const contexts = state.project.render_contexts;
  for (const [group, types] of Object.entries(contexts)) {
    const title = group === "defaults" ? "Default presets" :
      group.split("_").map(word => word[0].toUpperCase() + word.slice(1)).join(" ");
    const section = makeCompanionSection(title);
    const row = makeElement("div", {className:"render-defaults-row"});
    section.append(row);
    for (const key of types) {
      if (key === "camera_preset_id") row.append(makeElement("strong", {text:"New scene presets"}));
      const type = key.includes("renderer") ? "renderer" : key.split("_")[0];
      const field = makeElement("div", { className: "structured-field" });

      const inherited = group !== "defaults" && draft.defaults?.[key];
      const update = value => change(tab, group, key, value, renderEditor);
      field.append(makeElement("span", { text: fieldLabel(key) }),
        reference(tab, {
          assetType: type + "-preset", value: draft[group]?.[key],
          placeholder: inherited ? "Use default (" + inherited + ")" :
            type === "renderer" ? "Built-in renderer" : "First available " + type,
          onChange: update, onClear: () => update(null), searchable: true,
        }));
      row.append(field);
    }
    if (group === "defaults") {
      section.append(makeElement("p", { className: "status-line",
        text: "The scene applies to previews. Apply camera and lighting defaults in the scene preset editor." }));
    }
    panel.append(section);
  }
  return panel;
}
