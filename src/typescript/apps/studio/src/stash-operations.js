import { sendJson } from "./api.ts";
import { setDraft, setSourceObject, setBrickAliases, setBrickHasErrors } from "./assets.js";
import { searchableFilter } from "./asset-filters.js";
import { assetKey, activeTab } from "./foundation.js";
import { materializationCatalog } from "./materialization-catalog.js";
import { saveEditorWorkspace } from "./browser.js";
import { setupAssetDropTarget } from "./structure.js";
import { state } from "./state.js";
import { node, button, field, dialog, input, select, placementSelect } from "./stash-controls.js";
import { inventory, combineRuns, convertRuns, setRuns, suggestedName } from "./stash-model.js";

const label = (ref) => ref.owner.id + "." + ref.id;
const count = (runs) => runs.reduce((n, r) => n + r.count, 0);
const summary = (runs) => inventory(runs).length + " distinct · " + count(runs) + " total";
const kindName = (s) => (s.kind === "brick-geometry" ? "Geometry" : "Materialized");

function layout(source) {
  const placement = placementSelect(source.placement);
  const spacing = input(source.spacing, "number");
  spacing.step = "any";
  return {
    fields: [field("Placement", placement), field("Spacing (mm)", spacing)],
    set(s) {
      placement.value = s.placement;
      spacing.value = s.spacing;
    },
    read() {
      return { placement: placement.value, spacing: spacing.valueAsNumber };
    },
  };
}

export function copyDialog(s, stashes, create) {
  const name = input(suggestedName(stashes, s.name + " copy"));
  dialog(
    "Copy stash",
    [
      node("strong", s.name),
      node("span", kindName(s) + " · " + summary(s.bricks)),
      field("Name", name),
    ],
    () => create({ ...s, name: name.value.trim() }),
    "Copy",
  );
  name.select();
}

export function combineDialog(stashes, create, initial) {
  const name = input(suggestedName(stashes, "Combined parts"));
  const type = select(
    [
      ["materialized-brick", "Materialized"],
      ["brick-geometry", "Geometry"],
    ],
    initial?.kind || stashes[0]?.kind || "materialized-brick",
  );
  type.disabled = !!initial;
  let sources = initial ? [initial] : [];
  const included = node("div");
  const picker = select([], "");
  picker.setAttribute("aria-label", "Add stash");
  const controls = layout(initial || { placement: "linear", spacing: 2 });
  const totals = node("strong");
  const { ok } = dialog(
    "Combine stashes",
    [field("Name", name), field("Type", type), included, picker, ...controls.fields, totals],
    () =>
      create({
        name: name.value.trim(),
        kind: type.value,
        ...controls.read(),
        bricks: combineRuns(sources),
      }),
    "Combine",
  );
  function draw() {
    included.replaceChildren();
    sources.forEach((s, i) => {
      const row = node("div", "", "stash-option");
      function move(delta) {
        sources.splice(i, 1);
        sources.splice(i + delta, 0, s);
        draw();
      }
      const up = button("↑", () => move(-1), "Move earlier " + s.name);
      const down = button("↓", () => move(1), "Move later " + s.name);
      up.disabled = !i;
      down.disabled = i === sources.length - 1;
      row.append(
        node("span", s.name + " · " + count(s.bricks)),
        up,
        down,
        button(
          "×",
          () => {
            sources.splice(i, 1);
            draw();
          },
          "Remove " + s.name,
        ),
      );
      included.append(row);
    });
    const compatible = stashes.filter((s) => s.kind === type.value);
    picker.replaceChildren(new Option("Add stash…", ""));
    for (const s of compatible) if (!sources.includes(s)) picker.add(new Option(s.name, s.id));
    picker.disabled = picker.length === 1;
    ok.disabled = sources.length < 2;
    totals.textContent =
      compatible.length < 2
        ? "Two stashes of this type are required."
        : summary(sources.flatMap((s) => s.bricks));
  }
  type.onchange = () => {
    sources = [];
    draw();
  };
  picker.onchange = () => {
    const s = stashes.find((s) => s.id === picker.value);
    if (!s) return;
    if (!sources.length) controls.set(s);
    sources.push(s);
    draw();
  };
  draw();
}

export function setDialog(tab, stashes, create) {
  const draft = setDraft(tab);
  const name = input(suggestedName(stashes, draft.id));
  const controls = layout({ placement: "linear", spacing: 2 });
  const extra = node("input");
  extra.type = "checkbox";
  const toggle = node("label", "", "preview-auto-refresh");
  toggle.append(extra, "Include extras");
  const totals = node("strong", "Resolving inventory…");
  const { bricks } = setSourceObject(draft);
  let refs;
  const runs = () => setRuns(bricks, refs, extra.checked);
  const { box, ok, error } = dialog(
    "Export as stash",
    [field("Name", name), ...controls.fields, toggle, totals],
    () =>
      create({
        name: name.value.trim(),
        kind: "materialized-brick",
        ...controls.read(),
        bricks: runs(),
      }),
    "Create stash",
  );
  ok.disabled = true;
  const aliases = setBrickAliases(draft);
  if (draft.bricks.some((row) => setBrickHasErrors(row, aliases))) {
    totals.textContent = "Fix invalid inventory rows before exporting.";
    return;
  }
  extra.onchange = () => {
    if (refs) totals.textContent = summary(runs());
  };
  sendJson("/api/sets/usage", { asset_ref: tab.asset.asset_ref, bricks, manuals: {} })
    .then(({ keys }) => {
      if (!box.open) return;
      const known = new Map(
        state.allBrowserItems
          .filter((i) => i.asset_type === "materialized-brick")
          .map((i) => [label(i.asset_ref), i.asset_ref]),
      );
      refs = keys.map((id) => known.get(id));
      if (refs.some((ref) => !ref)) throw Error("Refresh Assets to resolve the set inventory.");
      totals.textContent = summary(runs());
      ok.disabled = false;
    })
    .catch((e) => {
      totals.textContent = "Could not resolve the inventory.";
      error.textContent = e.message;
    });
}

export function conversionDialog(s, stashes, create, actions) {
  const items = state.allBrowserItems;
  const catalog = materializationCatalog(items, assetKey);
  const geometries = new Map(
    items.filter((i) => i.asset_type === "brick-geometry").map((i) => [assetKey(i), i]),
  );
  const rows = inventory(s.bricks);
  if (s.kind === "materialized-brick") {
    const name = input(suggestedName(stashes, s.name + " geometries"));
    const resolve = (ref) => {
      const geo = catalog.geometry(ref);
      return geo && geometries.get(assetKey(geo))?.asset_ref;
    };
    const missing = rows.filter((r) => !resolve(r.asset_ref));
    const bricks = missing.length ? [] : convertRuns(s.bricks, resolve);
    const message = missing.length
      ? "Cannot resolve " + missing.map((r) => label(r.asset_ref)).join(", ")
      : rows.length +
        " distinct materialized bricks → " +
        inventory(bricks).length +
        " geometries · " +
        count(bricks) +
        " total";
    const { ok } = dialog(
      "Dematerialize stash",
      [field("Name", name), node("p", message)],
      () => create({ ...s, kind: "brick-geometry", name: name.value.trim(), bricks }),
      "Dematerialize",
    );
    ok.disabled = !!missing.length;
    return;
  }

  // Keep the asset browser available for material drops.
  document.querySelector(".stash-conversion")?.close();
  const options = items
    .filter((i) => i.asset_type === "material")
    .map((i) => {
      const ref = i.asset_ref;
      const coverage = rows.filter((row) => geometries.has(assetKey(row.asset_ref)) && catalog.matches(row.asset_ref, ref).length).length;
      return {
        value: assetKey(ref),
        ref,
        swatch: i.preview,
        coverage,
        label: label(ref) + " · " + coverage + "/" + rows.length,
      };
    })
    .sort((a, b) => b.coverage - a.coverage || a.label.localeCompare(b.label));
  const name = input("");
  const picker = node("div", "", "structured-field");
  const table = node("div");
  const summaryLine = node("strong");
  const choices = new Map();
  const { box, ok } = dialog(
    "Materialize stash",
    [
      node("strong", s.name),
      field("Name", name),
      picker,
      node("small", "Choose a material or drop one from Assets."),
      table,
      summaryLine,
    ],
    () => {
      if (items !== state.allBrowserItems)
        throw Error("The catalogue changed. Reopen Materialize to refresh matches.");
      create({
        ...s,
        kind: "materialized-brick",
        name: name.value.trim(),
        bricks: convertRuns(s.bricks, (ref) => choices.get(assetKey(ref))),
      });
    },
    "Materialize",
    true,
  );
  ok.disabled = true;
  if (!options.length) {
    summaryLine.textContent = "No materials available.";
    return;
  }
  let suggested = "";
  function choose(value) {
    const current = options.find((o) => o.value === value);
    if (!current) return;
    if (name.value === suggested)
      name.value = suggested = suggestedName(stashes, s.name + " " + current.ref.id);
    picker.replaceChildren(
      "Material",
      ...searchableFilter({ label: "Material", options }, current, choose),
    );
    choices.clear();
    table.replaceChildren();
    const update = () => {
      ok.disabled = choices.size !== rows.length;
    };
    for (const { asset_ref: ref, count } of rows) {
      const id = assetKey(ref);
      const matches = geometries.has(id) ? catalog.matches(ref, current.ref) : [];
      const line = node("div", "", "stash-option");
      line.append(node("span", label(ref) + " ×" + count));
      if (matches.length === 1) {
        choices.set(id, matches[0]);
        line.append(node("span", label(matches[0])));
      } else if (matches.length > 1) {
        const selectBrick = select(
          [["", "Choose brick…"], ...matches.map((r) => [assetKey(r), label(r)])],
          "",
        );
        selectBrick.setAttribute("aria-label", "Materialization for " + label(ref));
        selectBrick.onchange = () => {
          if (selectBrick.value)
            choices.set(
              id,
              matches.find((r) => assetKey(r) === selectBrick.value),
            );
          else choices.delete(id);
          update();
        };
        line.append(selectBrick);
      } else {
        const geometry = geometries.get(id);
        line.append(node("small", "No match", "error-line"));
        if (geometry)
          line.append(
            button("Materializations", async () => {
              box.close();
              await actions.openAsset(geometry);
              const target = activeTab();
              if (target?.asset && assetKey(target.asset) === id) {
                target.companionState.previewMode = "materializations";
                actions.renderEditor();
                saveEditorWorkspace();
              }
            }),
          );
      }
      table.append(line);
    }
    summaryLine.textContent = current.coverage + " of " + rows.length + " geometries matched";
    update();
  }
  setupAssetDropTarget(box, ["material"], (item) => choose(assetKey(item)));
  choose(options[0].value);
}
