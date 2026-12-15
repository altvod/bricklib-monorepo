import { renderTransformTemplatePreview } from "./browser.js";
import { loadTransformTemplateSteps } from "./controls.js";
import { makeElement } from "./foundation.js";
import {
  changeDraftId,
  libraryFor,
  locateModel,
  modelDropTarget,
} from "./model-browser.js";
import { makeIconButton } from "./preview-controls.js";
import { showError } from "./shell.js";
import { state } from "./state.js";
import { setupAssetDragSource } from "./structure.js";
import { knownAssetsOfType } from "./values.js";

export function draftIdentity(tab) {
  const field = makeElement("label", {
    className: "structured-field",
    text: "Geometry ID",
  });
  const input = makeElement("input", {
    className: "structured-input geometry-id-input",
  });
  input.value = tab.asset.asset_id;
  input.setAttribute("aria-label", "Geometry ID");
  const hint = makeElement("small");
  const validate = () => {
    const id = input.value.trim();
    const library = libraryFor(tab.asset.library_id);
    const conflict =
      library?.reserved.includes(id.toLowerCase()) ||
      state.openTabs.some(
        (other) =>
          other !== tab &&
          other.creation &&
          other.asset.asset_id.toLowerCase() === id.toLowerCase(),
      );
    const error =
      !id || /[./\\]/.test(id)
        ? "Enter an ID without dots or slashes."
        : conflict
          ? "This ID or source filename is already in use."
          : "";
    input.setCustomValidity(error);
    tab.idError = error;
    hint.textContent = error || "brick-geometries/" + id + ".yaml";
    hint.classList.toggle("error-line", !!error);
  };
  input.oninput = validate;
  input.onchange = () => {
    const id = input.value.trim();
    if (id && !/[./\\]/.test(id)) changeDraftId(tab, id);
  };
  validate();
  field.append(input, hint);
  return field;
}

export function modelField(tab, filename, assign) {
  const row = makeElement("div", { className: "model-reference" });
  const input = makeElement("input", {
    className: "structured-input brick-geometry-filename-input",
  });
  input.setAttribute("aria-label", "Filename");
  input.value = filename;
  const library = libraryFor(tab.asset.library_id);
  if (library?.directories.length) {
    const picker = makeElement("select", {
      className: "structured-select brick-geometry-filename-input",
    });
    picker.setAttribute("aria-label", "Model file");
    for (const model of library.models)
      picker.add(new Option(model.filename, model.filename));
    if (![...picker.options].some((option) => option.value === filename))
      picker.add(new Option(filename, filename));
    picker.value = filename;
    picker.onchange = () => assign(picker.value);
    const locate = makeIconButton("models", "Find in Models");
    locate.onclick = () => locateModel(tab, filename);
    row.dataset.hint =
      "Choose a model or drop one from Models. Existing offsets and connections are preserved.";
    row.append(picker, locate);
    modelDropTarget(row, tab.asset.library_id, assign);
  } else {
    input.onchange = () => assign(input.value);
    row.append(input);
  }
  return row;
}

export function templateBank(tab, append, open) {
  const bank = makeElement("details", { className: "template-bank" });
  bank.open = Boolean(tab.companionState.bankOpen);
  const summary = makeElement("summary", { text: "Transformation templates" });
  const filter = makeElement("input", { className: "structured-input" });
  filter.type = "search";
  filter.placeholder = "Search templates";
  filter.setAttribute("aria-label", filter.placeholder);
  filter.value = tab.companionState.bankFilter || "";
  const cards = makeElement("div", { className: "template-grid" });
  const draw = () => {
    cards.replaceChildren();
    for (const template of knownAssetsOfType(
      "transform-template",
      tab.asset.library_id,
    )) {
      if (!template.asset_id.toLowerCase().includes(filter.value.toLowerCase()))
        continue;
      const item = makeElement("div", { className: "template-item" });
      const card = makeElement("button", { className: "template-card" });
      card.dataset.hint =
        "Open template or drag it to insert or replace steps.";
      setupAssetDragSource(card, template);
      const preview = makeElement("div");
      renderTransformTemplatePreview(template, preview);
      card.append(preview, makeElement("strong", { text: template.asset_id }));
      card.onclick = () => open(template).catch(showError);
      const add = makeIconButton(
        "plus",
        "Append " + template.asset_id + " to Offset",
      );
      add.onclick = () =>
        loadTransformTemplateSteps(template).then(append).catch(showError);
      item.append(card, add);
      cards.append(item);
    }
    if (!cards.childElementCount) cards.textContent = "No matching templates.";
  };
  bank.ontoggle = () => {
    tab.companionState.bankOpen = bank.open;
    if (bank.open) draw();
  };
  filter.oninput = () => {
    tab.companionState.bankFilter = filter.value;
    draw();
  };
  bank.append(summary, filter, cards);
  if (bank.open) draw();
  return bank;
}
