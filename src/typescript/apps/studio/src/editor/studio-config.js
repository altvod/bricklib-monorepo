import { sendJson } from "../api.ts";
import { saveEditorWorkspace } from "../browser.js";
import { makeElement, nextSourceDraftSequence } from "../foundation.js";
import { makeCompanionSection } from "../preview-controls.js";
import { syncTabDirty } from "../values.js";

const sections = [
  ["defaults", "Default presets", ["scene", "camera", "lighting"]],
  ["brick_profile", "Brick Profile", ["scene"]],
  ["composition", "Composition", ["scene"]],
];

function change(tab, group, key, value, renderEditor) {
  const detail = structuredClone(tab.studioDraft);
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
  for (const [group, title, types] of sections) {
    const section = makeCompanionSection(title);
    for (const type of types) {
      const field = makeElement("div", { className: "structured-field" });
      const key = type + "_preset_id";
      const inherited = group !== "defaults" && draft.defaults?.scene_preset_id;
      const update = value => change(tab, group, key, value, renderEditor);
      field.append(makeElement("span", { text: type[0].toUpperCase() + type.slice(1) + " preset" }),
        reference(tab, {
          assetType: type + "-preset", value: draft[group]?.[key],
          placeholder: inherited ? "Use default (" + inherited + ")" :
            type === "scene" ? "First available scene" : "No default",
          onChange: update, onClear: () => update(null), searchable: true,
        }));
      section.append(field);
    }
    if (group === "defaults") {
      section.append(makeElement("p", { className: "status-line",
        text: "The scene applies to previews. Apply camera and lighting defaults in the scene preset editor." }));
    }
    panel.append(section);
  }
  return panel;
}
