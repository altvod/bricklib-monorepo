import { assetKey, makeElement } from "../foundation.js";
import { createIcon } from "../icons.ts";
import { makeIconButton } from "../preview-controls.js";
import { assetDropPayload, setupAssetDropTarget } from "../structure.js";
import { knownAssetsOfType } from "../values.js";

const node = (tag, className, text) => makeElement(tag, { className, text });
const qualified = (asset) => asset.library_id + "." + asset.asset_id;
const display = (number) => String(Number(number.toFixed(3)));

function numericAxis(vector, index, unit, commit) {
  const axis = "XYZ"[index];
  const label = node("label", "formula-input");
  const input = node("input", "formula-input-control");
  input.type = "number";
  input.step = "any";
  input.required = true;
  input.setAttribute("aria-label", (unit === "mm" ? "Position " : "Rotation ") + axis);
  const show = () => {
    input.value = display(vector[index]);
  };
  show();
  input.onfocus = () => {
    input.value = String(vector[index]);
  };
  input.onkeydown = (event) => {
    if (event.key === "Escape") input.value = String(vector[index]);
    if (event.key === "Enter" || event.key === "Escape") input.blur();
  };
  input.onchange = () => {
    const n = input.valueAsNumber;
    if (Number.isFinite(n) && n !== vector[index]) {
      vector[index] = n;
      commit();
    }
  };
  input.onblur = show;
  label.append(node("span", "", axis), input, node("span", "", unit));
  return label;
}

export function instanceList(draft, ui, save, initialize, countLabel) {
  const { instances } = draft;
  const assets = new Map(knownAssetsOfType("materialized-brick").map((b) => [qualified(b), b]));
  const root = node("div", "instance-list");
  const bar = node("div", "composition-actions");
  const search = node("input", "structured-input");
  search.type = "search";
  search.placeholder = "Filter by instance ID or brick";
  search.setAttribute("aria-label", "Filter instances");
  search.value = ui.filter || "";
  const count = node("small", "status-line");
  const compact = node("button", "action-button", "Compact");
  const rows = node("div", "instance-rows");
  rows.onscroll = () => {
    ui.scroll = rows.scrollTop;
  };
  const add = node("button", "set-brick-add-box asset-copy-target");
  add.append(createIcon("plus"), "Add brick");
  add.disabled = !assets.size;
  bar.append(search, count, compact);
  root.append(bar, rows, add);

  let dragging;
  function replaceTargets(oldId, newId) {
    for (const item of [draft, ...draft.views]) {
      const frame = item.framing;
      if (frame?.object_ids)
        frame.object_ids = frame.object_ids.flatMap((id) => (id !== oldId ? [id] : newId ? [newId] : []));
    }
  }
  function commit() {
    save(false);
    draw();
  }
  function insert(at, brick, original) {
    let n = 1;
    const ids = new Set(instances.map((item) => item.id));
    while (ids.has("brick-" + n)) n++;
    const item = original
      ? structuredClone(original)
      : {
          materialized_brick_id: brick,
          position_mm: [0, 0, 0],
          rotation_degrees: [0, 0, 0],
        };
    item.id = "brick-" + n;
    instances.splice(at, 0, item);
    search.value = ui.filter = "";
    ui.expanded = item.id;
    commit();
    const input = rows.querySelectorAll(".instance-id")[at];
    input.select();
    input.closest(".instance-card").scrollIntoView({ block: "nearest" });
  }
  function move(from, to) {
    if (from === to || to < 0 || to >= instances.length) return;
    instances.splice(to, 0, instances.splice(from, 1)[0]);
    commit();
  }
  add.onclick = () => insert(instances.length, assets.keys().next().value);
  function dropTarget(target, index, duplicate = false) {
    const clear = () => target.classList.remove("drag-over");
    target.ondragover = (event) => {
      if (!dragging && assetDropPayload(event)?.asset_type !== "materialized-brick") return;
      event.preventDefault();
      event.dataTransfer.dropEffect = dragging && !duplicate ? "move" : "copy";
      target.classList.add("drag-over");
    };
    target.ondragleave = clear;
    target.ondrop = (event) => {
      clear();
      const asset = assetDropPayload(event);
      event.preventDefault();
      if (dragging) {
        const from = instances.indexOf(dragging);
        if (duplicate) insert(index, null, dragging);
        else move(from, index - Number(from < index));
      } else if (asset?.asset_type === "materialized-brick") insert(index, qualified(asset));
      dragging = null;
    };
  }
  function row(item, index) {
    const card = node("div", "instance-card");
    const handle = makeIconButton("drag-handle", "Drag to reorder");
    handle.draggable = true;
    handle.ondragstart = (event) => {
      dragging = item;
      event.dataTransfer.effectAllowed = "copyMove";
      event.dataTransfer.setData("text/plain", item.id);
      card.classList.add("dragging");
    };
    handle.ondragend = () => {
      dragging = null;
      card.classList.remove("dragging");
      root.querySelectorAll(".drag-over").forEach((el) => el.classList.remove("drag-over"));
    };
    handle.onkeydown = (event) => {
      if (!event.altKey || !["ArrowUp", "ArrowDown"].includes(event.key)) return;
      event.preventDefault();
      const target =
        event.key === "ArrowUp"
          ? card.previousElementSibling.previousElementSibling
          : card.nextElementSibling.nextElementSibling;
      if (!target?.matches(".instance-card")) return;
      move(index, Number(target.dataset.index));
      rows.querySelector('[data-index="' + instances.indexOf(item) + '"] button')?.focus();
    };
    card.dataset.index = index;
    const thumb = node("div", "asset-card-preview materialization-preview set-brick-thumbnail");
    const key = item.materialized_brick_id;
    const asset =
      assets.get(key) || (!key.includes(".") && [...assets.values()].find((b) => b.asset_id === key));
    if (asset) thumb.dataset.lazyPreviewAssetKey = assetKey(asset);
    else thumb.append(createIcon("materialized-brick"));
    const fields = node("div", "instance-fields");
    const id = node("input", "structured-input instance-id");
    id.value = item.id;
    id.setAttribute("aria-label", "Instance ID");
    id.onchange = () => {
      const next = id.value.trim();
      if (!/^\S+$/.test(next) || instances.some((b) => b !== item && b.id === next)) {
        id.setCustomValidity("Use a unique ID without spaces.");
        id.reportValidity();
        id.value = item.id;
        return;
      }
      replaceTargets(item.id, next);
      if (ui.expanded === item.id) ui.expanded = next;
      item.id = id.value = next;
      if (card.contains(document.activeElement)) ui.highlight?.(next);
      save(false);
    };
    id.oninput = () => id.setCustomValidity("");
    const select = node("select", "structured-select");
    select.setAttribute("aria-label", "Materialized brick");
    select.add(new Option(key, key));
    // Populate on demand. A large set otherwise mounts the whole library on every row.
    const populate = () => {
      if (select.options.length > 1) return;
      for (const name of assets.keys()) if (name !== key) select.add(new Option(name, name));
    };
    select.onfocus = select.onpointerdown = populate;
    const replace = (value) => {
      item.materialized_brick_id = value;
      commit();
    };
    select.onchange = () => replace(select.value);
    setupAssetDropTarget(select, ["materialized-brick"], (payload) => replace(qualified(payload)));
    fields.append(id, select);
    for (const [vector, unit, icon] of [
      [item.position_mm, "mm", "transformation-translation"],
      [item.rotation_degrees, "°", "transformation-rotation"],
    ]) {
      if (ui.compact && ui.expanded !== item.id) {
        const summary = node("button", "instance-summary");
        summary.title = vector.join(", ") + " " + unit;
        summary.append(createIcon(icon), node("span", "", vector.map(display).join(" · ") + " " + unit));
        summary.onclick = () => {
          ui.expanded = item.id;
          draw();
          rows.querySelectorAll(".formula-input-control")[unit === "mm" ? 0 : 3].focus();
        };
        fields.append(summary);
      } else {
        const group = node("div", "formula-input-group");
        vector.forEach((_, i) => group.append(numericAxis(vector, i, unit, () => save(false))));
        fields.append(group);
      }
    }
    const remove = makeIconButton("trash", "Remove brick");
    remove.classList.add("danger");
    remove.onclick = () => {
      replaceTargets(item.id, null);
      instances.splice(index, 1);
      commit();
    };
    card.addEventListener("focusin", () => ui.highlight?.(item.id));
    card.addEventListener("focusout", (event) => {
      if (!card.contains(event.relatedTarget)) ui.highlight?.(null);
    });
    card.append(handle, thumb, fields, remove);
    return card;
  }
  function draw() {
    const fragment = document.createDocumentFragment();
    let matches = 0;
    const gap = (index) => {
      const zone = node("div", "set-brick-insert-zone");
      dropTarget(zone, index);
      fragment.append(zone);
    };
    instances.forEach((item, index) => {
      if (
        !(item.id + " " + item.materialized_brick_id)
          .toLowerCase()
          .includes(search.value.trim().toLowerCase())
      )
        return;
      gap(index);
      fragment.append(row(item, index));
      matches++;
    });
    gap(instances.length);
    dropTarget(add, instances.length, true);
    if (!matches)
      fragment.append(
        node("p", "status-line", instances.length ? "No matching bricks." : "Add a brick to start."),
      );
    if (rows.contains(document.activeElement)) ui.highlight?.(null);
    rows.replaceChildren(fragment);
    compact.setAttribute("aria-pressed", String(!!ui.compact));
    countLabel.textContent = "Instances · " + instances.length;
    count.textContent = search.value ? matches + " / " + instances.length : "";
    if (root.isConnected) {
      rows.scrollTop = ui.scroll || 0;
      initialize(rows);
    } else
      requestAnimationFrame(() => {
        if (rows.isConnected) rows.scrollTop = ui.scroll || 0;
      });
  }
  search.oninput = () => {
    ui.filter = search.value;
    ui.scroll = 0;
    draw();
  };
  compact.onclick = () => {
    ui.compact = !ui.compact;
    ui.expanded = null;
    draw();
  };
  draw();
  return root;
}
