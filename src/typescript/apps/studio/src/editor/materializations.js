import { sendJson } from "../api.ts";
import {
  assetKey,
  isAssetIdDirty,
  makeElement,
  renderMaterialSwatch,
  setMainPanelMode,
} from "../foundation.js";
import { makeActionButton, makeIconButton } from "../preview-controls.js";
import { showError } from "../shell.js";
import { elements, state } from "../state.js";
import { assetDropPayload, setupAssetDragSource } from "../structure.js";

const el = (tag, className, text) => makeElement(tag, { className, text });
const materialItems = () =>
  state.allBrowserItems.filter((item) => item.asset_type === "material");
function related(tab) {
  if (tab.creation) return [];
  return state.allBrowserItems
    .filter(
      (item) =>
        item.asset_type === "materialized-brick" &&
        item.preview?.geometry_library_id === tab.asset.library_id &&
        item.preview.brick_geometry_id === tab.asset.asset_id,
    )
    .sort((a, b) =>
      a.asset_id.localeCompare(b.asset_id, undefined, { numeric: true }),
    );
}

function brickCard(item, materials, openAsset) {
  const card = el("button", "materialization-card");
  card.type = "button";
  card.dataset.assetKey = assetKey(item);
  setupAssetDragSource(card, item);
  const preview = el("div", "asset-card-preview materialization-preview");
  const info = el("span", "materialization-swatches");
  const hints = [item.asset_id];
  for (const { part_id, material_ref } of item.preview.assignments) {
    const material = materials.get(assetKey(material_ref));
    const appearance = material?.preview;
    const swatch = appearance?.specks?.length
      ? renderMaterialSwatch(appearance.color, appearance.opacity, appearance.specks, 14)
      : el("span", "materialization-swatch");
    swatch.classList.add("materialization-swatch");
    if (!appearance?.specks?.length) swatch.style.backgroundColor = appearance?.color || "transparent";
    info.append(swatch);
    hints.push(
      (part_id == null ? "" : "Part " + part_id + ": ") + material_ref.id,
    );
  }
  info.append(
    el(
      "small",
      "",
      item.preview.materialization_type === "multi"
        ? "Multi"
        : item.preview.assignments[0].material_ref.id,
    ),
  );
  card.dataset.hint = hints.join(" · ");
  card.setAttribute("aria-label", card.dataset.hint);
  card.onclick = () => openAsset(item).catch(showError);
  card.append(preview, el("strong", "", item.asset_id), info);
  return card;
}

export function renderMaterializations(tab, actions) {
  const pane = el("section", "materializations");
  const items = related(tab);
  const tools = el("div", "materializations-tools");
  const find = makeIconButton("material", "Find materials in Assets");
  find.onclick = () => {
    setMainPanelMode("assets");
    elements.assetTypeFilter.value = "material";
    elements.libraryFilter.value = "";
    elements.tagFilter.value = "";
    actions.loadBrowserItems({ preserveScroll: false }).catch(showError);
  };
  const refresh = makeIconButton("refresh", "Refresh materializations");
  refresh.onclick = async () => {
    refresh.disabled = true;
    try {
      await actions.reloadProjectData();
      actions.redrawPreviewContent(tab);
    } catch (error) {
      showError(error);
    } finally {
      refresh.disabled = false;
    }
  };
  tools.append(
    el(
      "strong",
      "",
      items.length + " " + (items.length === 1 ? "brick" : "bricks"),
    ),
    find,
    refresh,
  );
  pane.append(tools);
  const blocked = tab.creation || isAssetIdDirty(tab);
  if (blocked) {
    pane.append(
      el(
        "p",
        "status-line",
        tab.creation
          ? "Save this geometry before creating materialized bricks."
          : "Save the geometry ID change before adding materializations.",
      ),
    );
    const save = makeActionButton("save", "Save geometry", "save");
    save.disabled = tab.busy;
    save.onclick = () => actions.saveActiveTab().catch(showError);
    pane.append(save);
  } else if (tab.dirty) {
    pane.append(
      el("p", "status-line", "Materializations use the saved geometry."),
    );
  }
  const grid = el("div", "materializations-grid");
  const materials = new Map(materialItems().map((m) => [assetKey(m), m]));
  // The standard preview queue should only receive cards as they enter the pane.
  const observer = new IntersectionObserver((entries) => {
    if (!pane.isConnected) {
      observer.disconnect();
      return;
    }
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      const card = entry.target;
      observer.unobserve(card);
      if (!card.isConnected) continue;
      card.querySelector(".asset-card-preview").dataset.previewAssetKey =
        card.dataset.assetKey;
      actions.initializeAssetPreviewsIn(card);
    }
  });
  for (const item of items) {
    const card = brickCard(item, materials, actions.openAsset);
    grid.append(card);
    observer.observe(card);
  }
  pane.append(grid);
  if (blocked) return pane;
  if (!items.length)
    pane.append(el("p", "status-line", "No materializations yet."));
  const add = makeActionButton(
    "materialization-add",
    "Add materialized brick",
    "plus",
  );
  add.dataset.hint =
    "Choose a material or drop one anywhere in this list to create a brick.";
  add.onclick = () => openDialog(tab, null, actions);
  pane.append(add, el("small", "materialization-help", "Drop a material here"));
  const clear = () => pane.classList.remove("drag-over", "drag-rejected");
  pane.ondragover = (event) => {
    const asset = assetDropPayload(event);
    if (!asset) return;
    const valid =
      asset.asset_type === "material" && materials.has(assetKey(asset));
    if (valid) event.preventDefault();
    event.dataTransfer.dropEffect = valid ? "copy" : "none";
    pane.classList.toggle("drag-over", valid);
    pane.classList.toggle("drag-rejected", !valid);
  };
  pane.ondragleave = (event) => {
    if (!pane.contains(event.relatedTarget)) clear();
  };
  pane.ondrop = (event) => {
    clear();
    const asset = assetDropPayload(event);
    if (asset?.asset_type !== "material" || !materials.has(assetKey(asset)))
      return;
    event.preventDefault();
    event.stopPropagation();
    openDialog(tab, asset, actions);
  };
  return pane;
}

function openDialog(tab, dropped, actions) {
  if (tab.creation || isAssetIdDirty(tab))
    return actions.redrawPreviewContent(tab);
  const materials = materialItems();
  const geometry = tab.asset.asset_ref;
  const dialog = el("dialog", "materialization-dialog");
  dialog.setAttribute("aria-label", "New materialized brick");
  const form = el("form", "materialization-form");
  const picker = el("select", "structured-select");
  picker.setAttribute("aria-label", "Material");
  const id = el("input", "structured-input");
  id.spellcheck = false;
  const file = el("small", "materialization-file");
  const warning = el("div", "materialization-duplicates");
  const status = el("div", "status-line");
  status.setAttribute("role", "status");
  const check = el("input");
  check.type = "checkbox";
  const label = el("label", "preview-auto-refresh");
  label.append(check, "Open in a new tab");
  const cancel = makeActionButton("", "Cancel", "close-tab");
  cancel.type = "button";
  cancel.onclick = () => dialog.close();
  const create = makeActionButton("save", "Create", "plus");
  create.type = "submit";
  create.disabled = true;
  const footer = el("div", "materialization-footer");
  footer.append(cancel, create);
  const field = (title, input) => {
    const row = el("label", "structured-field", title);
    row.append(input);
    return row;
  };
  form.append(
    el("h3", "", "New materialized brick"),
    el("div", "", "Geometry · " + geometry.id),
    field("Material", picker),
    field("ID", id),
    file,
    warning,
    status,
    label,
    footer,
  );
  dialog.append(form);
  dialog.addEventListener("keydown", (event) => {
    event.stopPropagation();
    if (
      (event.metaKey || event.ctrlKey) &&
      ["s", "w"].includes(event.key.toLowerCase())
    )
      event.preventDefault();
  });
  document.body.append(dialog);
  for (const material of materials) {
    picker.add(
      new Option(
        material.asset_id + " · " + material.library_id,
        assetKey(material),
      ),
    );
  }
  if (dropped) picker.value = assetKey(dropped);
  const chosen = () => materials[picker.selectedIndex];
  const payload = () => ({
    materialization: { geometry, material: chosen().asset_ref },
  });
  const target = () => ({
    owner: geometry.owner,
    kind: "materialized-brick",
    id: id.value.trim(),
  });
  let edited = false,
    revision = 0,
    timer,
    saving = false;
  function message(text, error = false) {
    status.textContent = text;
    status.classList.toggle("error-line", error);
  }
  function update(suggest) {
    clearTimeout(timer);
    const seq = ++revision;
    create.disabled = true;
    warning.replaceChildren();
    file.textContent = "";
    if (!chosen()) return message("Create a material first.", true);
    for (const item of related(tab)) {
      if (
        item.preview.materialization_type !== "single" ||
        assetKey(item.preview.assignments[0].material_ref) !== picker.value
      )
        continue;
      const open = makeActionButton(
        "compact",
        "Open " + item.asset_id,
        "materialized-brick",
      );
      open.type = "button";
      open.onclick = () => {
        dialog.close();
        actions.openAsset(item).catch(showError);
      };
      warning.append(
        el(
          "div",
          "",
          "This material is already used by " + item.asset_id + ".",
        ),
        open,
      );
    }
    const auto = suggest && !edited;
    if (!auto)
      file.textContent = "materialized-bricks/" + target().id + ".yaml";
    message("Checking…");
    timer = setTimeout(
      async () => {
        try {
          if (auto) {
            const result = await sendJson(
              "/api/assets/check-create",
              payload(),
            );
            if (seq !== revision) return;
            id.value = result.suggestion;
            file.textContent = "materialized-bricks/" + target().id + ".yaml";
            if (document.activeElement === id) id.select();
          }
          if (!target().id || /[./\\]/.test(id.value))
            return message("Enter an ID without dots or slashes.", true);
          const result = await sendJson("/api/assets/check-create", {
            ...payload(),
            asset_ref: target(),
          });
          if (seq !== revision) return;
          if (!result.can_save)
            return message(
              result.diagnostics[0]?.message || "Creation blocked.",
              true,
            );
          create.disabled = false;
          message("Ready.");
        } catch (error) {
          if (seq === revision) message(error.message, true);
        }
      },
      auto ? 0 : 250,
    );
  }
  id.oninput = () => {
    edited = true;
    update(false);
  };
  picker.onchange = () => update(true);
  dialog.oncancel = (event) => {
    if (saving) event.preventDefault();
  };
  dialog.onclose = () => {
    revision++;
    clearTimeout(timer);
    dialog.remove();
  };
  form.onsubmit = async (event) => {
    event.preventDefault();
    if (saving || create.disabled) return;
    saving = true;
    const ref = target();
    for (const input of form.elements) input.disabled = true;
    message("Creating…");
    try {
      const result = await sendJson("/api/assets/create", {
        ...payload(),
        asset_ref: ref,
      });
      if (!result.can_save)
        throw new Error(result.diagnostics[0]?.message || "Creation blocked.");
    } catch (error) {
      saving = false;
      for (const input of form.elements) input.disabled = false;
      message(error.message, true);
      return;
    }
    dialog.close();
    try {
      await actions.reloadProjectData();
      actions.redrawPreviewContent(tab);
      const card = [...document.querySelectorAll(".materialization-card")].find(
        (node) => node.dataset.assetKey === assetKey(ref),
      );
      if (card) {
        card.classList.add("created");
        card.scrollIntoView({ block: "nearest" });
      }
      if (check.checked) await actions.openAsset(ref);
    } catch (error) {
      showError(new Error("Brick created. " + error.message));
    }
  };
  dialog.showModal();
  id.focus();
  update(true);
}
