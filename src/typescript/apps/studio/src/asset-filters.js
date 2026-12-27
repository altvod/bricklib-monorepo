import { assetKey, makeElement, renderMaterialSwatch } from "./foundation.js";
import { createIcon } from "./icons.ts";
import { elements, state } from "./state.js";

const fields = {
  "materialized-brick": ["material", "geometry", "port", "set", "assignment"],
  "brick-geometry": ["port", "materializations"],
};

function choices(items, kind, placeholder, extra = {}) {
  const options = Object.entries({ "": placeholder, ...extra })
    .map(([value, label]) => ({ value, label }));
  const assets = items.filter(item => item.asset_type === kind)
    .sort((a, b) => a.asset_id.localeCompare(b.asset_id, undefined, { numeric: true }));
  const ids = new Set();
  const duplicates = new Set();
  for (const asset of assets) {
    if (ids.has(asset.asset_id)) duplicates.add(asset.asset_id);
    ids.add(asset.asset_id);
  }
  for (const asset of assets) {
    options.push({
      value: assetKey(asset),
      label: duplicates.has(asset.asset_id)
        ? asset.asset_id + " (" + asset.owner_id + ")" : asset.asset_id,
      swatch: kind === "material" ? asset.preview : null,
    });
  }
  return options;
}

function geometryKey(item) {
  if (item.asset_type === "brick-geometry") return assetKey(item);
  return assetKey({
    owner: { type: "library", id: item.preview.geometry_library_id },
    kind: "brick-geometry", id: item.preview.brick_geometry_id,
  });
}

// Build relationships before applying owner, type or tag restrictions.
export function buildAssetFilters(items) {
  const materialized = new Set();
  const memberships = new Map();
  const ports = new Map();
  for (const item of items) {
    if (item.asset_type === "materialized-brick") materialized.add(geometryKey(item));
    if (item.asset_type === "brick-geometry") {
      ports.set(assetKey(item), new Set(item.preview.port_refs.map(assetKey)));
    }
    if (item.asset_type === "set") {
      for (const ref of item.preview.brick_refs) {
        const key = assetKey(ref);
        if (!memberships.has(key)) memberships.set(key, new Set());
        memberships.get(key).add(assetKey(item));
      }
    }
  }

  return {
    material: {
      label: "Material", options: choices(items, "material", "All materials"),
      matches: (item, value) => item.preview.assignments.some(
        part => assetKey(part.material_ref) === value),
    },
    geometry: {
      label: "Geometry", options: choices(items, "brick-geometry", "All geometries"),
      matches: (item, value) => geometryKey(item) === value,
    },
    port: {
      label: "Port", options: choices(items, "connection-port", "All ports",
        { with: "With ports", without: "Without ports" }),
      matches(item, value) {
        if (value === "with") return item.preview.connections.length > 0;
        if (value === "without") return item.preview.connections.length === 0;
        return ports.get(geometryKey(item))?.has(value);
      },
    },
    set: {
      label: "In set", options: choices(items, "set", "All sets",
        { with: "In any set", without: "Not in any set" }),
      matches(item, value) {
        const sets = memberships.get(assetKey(item));
        if (value === "with") return Boolean(sets);
        if (value === "without") return !sets;
        return sets?.has(value);
      },
    },
    assignment: {
      label: "Assignment", simple: true,
      options: [{ value: "", label: "Any" }, { value: "single", label: "Single material" },
        { value: "multi", label: "Multi-material" }],
      matches: (item, value) => item.preview.materialization_type === value,
    },
    materializations: {
      label: "Materializations", simple: true,
      options: [{ value: "", label: "Any" }, { value: "with", label: "With materializations" },
        { value: "without", label: "Without materializations" }],
      matches: (item, value) => materialized.has(assetKey(item)) === (value === "with"),
    },
  };
}

function optionContent(option) {
  const text = makeElement("span", { text: option.label });
  return option.swatch
    ? [renderMaterialSwatch(option.swatch.color, option.swatch.opacity), text]
    : [text];
}

export function searchableFilter(field, selected, change) {
  const trigger = makeElement("button", { className: "filter-picker" });
  trigger.type = "button";
  trigger.append(...optionContent(selected), createIcon("chevron-down"));
  trigger.setAttribute("aria-label", field.label + ", " + selected.label);
  const popup = makeElement("div", { className: "filter-options" });
  popup.popover = "auto";
  trigger.popoverTargetElement = popup;
  const search = makeElement("input");
  search.type = "search";
  search.placeholder = "Search " + field.label.toLowerCase();
  search.setAttribute("aria-label", search.placeholder);
  const list = makeElement("div");
  popup.append(search, list);
  function update() {
    const query = search.value.trim().toLowerCase();
    list.replaceChildren();
    for (const option of field.options) {
      if (!option.label.toLowerCase().includes(query)) continue;
      const button = makeElement("button");
      button.type = "button";
      button.append(...optionContent(option));
      button.setAttribute("aria-pressed", String(selected === option));
      button.onclick = () => {
        popup.hidePopover();
        trigger.focus({ preventScroll: true });
        change(option.value);
      };
      list.append(button);
    }
    if (!list.childElementCount) list.textContent = "No matches";
    list.scrollTop = 0;
  }
  search.oninput = update;
  popup.onkeydown = event => {
    if (event.key === "Enter" && event.target === search) {
      event.preventDefault();
      list.querySelector("button")?.click();
    }
    if (!["ArrowDown", "ArrowUp"].includes(event.key)) return;
    event.preventDefault();
    const down = event.key === "ArrowDown";
    if (event.target === search) {
      (down ? list.firstElementChild : list.lastElementChild)?.focus();
    } else {
      (down ? event.target.nextElementSibling : event.target.previousElementSibling)?.focus();
      if (!down && !event.target.previousElementSibling) search.focus();
    }
  };
  popup.onbeforetoggle = event => {
    if (event.newState !== "open") return;
    search.value = "";
    update();
    const rect = trigger.getBoundingClientRect();
    const above = innerHeight - rect.bottom < 260 && rect.top > innerHeight - rect.bottom;
    const width = Math.min(innerWidth - 16, Math.max(rect.width, 260));
    Object.assign(popup.style, {
      width: width + "px", left: Math.min(rect.left, innerWidth - width - 8) + "px",
      top: above ? "auto" : rect.bottom + 4 + "px",
      bottom: above ? innerHeight - rect.top + 4 + "px" : "auto",
      maxHeight: Math.min(320, (above ? rect.top : innerHeight - rect.bottom) - 12) + "px",
    });
  };
  // Keep the popup beside its trigger when the pane scrolls or resizes.
  const close = () => popup.hidePopover();
  const pane = elements.assetsPanel.querySelector(".assets-content");
  popup.ontoggle = event => {
    if (event.newState === "open") {
      pane.addEventListener("scroll", close);
      window.addEventListener("resize", close);
    } else {
      pane.removeEventListener("scroll", close);
      window.removeEventListener("resize", close);
    }
  };
  search.autofocus = true;
  return [trigger, popup];
}

export function renderSpecificFilters(filters, chips, apply, locate) {
  const host = elements.specificFilters;
  const focused = host.contains(document.activeElement) ? document.activeElement.id : null;
  host.replaceChildren();
  const tests = [];
  for (const key of fields[elements.assetTypeFilter.value] || []) {
    if (locate) delete state.refinements[key];
    const field = filters[key];
    const selected = field.options.find(o => o.value === state.refinements[key]) || field.options[0];
    const change = value => {
      state.refinements[key] = value;
      apply();
    };
    const label = makeElement("label", { text: field.label });
    label.htmlFor = "filter-" + key;
    host.append(label);
    if (field.simple) {
      const select = makeElement("select");
      select.id = label.htmlFor;
      for (const option of field.options) select.add(new Option(option.label, option.value));
      select.value = selected.value;
      select.onchange = () => change(select.value);
      host.append(select);
    } else {
      const [trigger, popup] = searchableFilter(field, selected, change);
      trigger.id = label.htmlFor;
      host.append(trigger, popup);
    }
    if (selected.value) {
      tests.push(item => field.matches(item, selected.value));
      chips.push({
        label: field.label, value: selected.label, swatch: selected.swatch,
        remove: () => delete state.refinements[key],
      });
    }
  }
  if (focused) document.getElementById(focused)?.focus({ preventScroll: true });
  return tests;
}
