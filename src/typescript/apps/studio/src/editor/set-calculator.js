import { sendJson } from "../api.ts";
import { setDraft, setSourceObject } from "../assets.js";
import { renderSetBrickThumbnail } from "../controls.js";
import { tabSourceReady } from "../editing.js";
import { makeElement } from "../foundation.js";
import { makeIconButton } from "../preview-controls.js";
import { calculateCounts } from "../set-counts.js";
import { state } from "../state.js";

// Never serialize combinations or cached manual usage with the workspace.
const sessions = new WeakMap();
const el = (tag, text = "", className = "") => makeElement(tag, { text, className });
function button(label, action) {
  const node = el("button", label, "action-button");
  node.type = "button";
  node.onclick = action;
  return node;
}
function cell(row, value, cls = "") {
  const td = el("td", String(value), cls);
  row.append(td);
  return td;
}
function filterRows(container, label) {
  const input = el("input");
  input.type = "search";
  input.placeholder = label;
  input.setAttribute("aria-label", label);
  input.oninput = () => {
    const query = input.value.toLowerCase().trim();
    for (const row of container.querySelectorAll("tbody tr")) {
      row.hidden = !row.dataset.search.toLowerCase().includes(query);
    }
  };
  return input;
}
function option(label, checked, change, type = "checkbox") {
  const input = el("input");
  input.type = type;
  if (type === "radio") input.name = "set-count-mode";
  input.checked = checked;
  input.onchange = () => change(input.checked);
  const field = el("label");
  field.append(input, " " + label);
  return field;
}

export function setCalculator(tab, { openAsset, applyStructuredAssetDraft, initializeAssetPreviewsIn }) {
  const root = el("div", "", "set-calculator");
  if (!tabSourceReady(tab)) return el("p", "Loading set…");
  const session = sessions.get(tab) ?? { groups: [new Map()], exact: false, changes: false };
  sessions.set(tab, session);
  const draft = setDraft(tab);
  const { bricks } = setSourceObject(draft);
  const usage = new Map();
  const errors = new Map();
  const pending = new Set();
  let ids = [], keys = [], proposal;
  const matrix = el("div", "", "calculator-scroll");
  const results = el("div", "", "calculator-scroll");
  const manualFilter = filterRows(matrix, "Find manual");
  const brickFilter = filterRows(results, "Find brick");
  const summary = el("span", "Loading manuals…");
  summary.setAttribute("role", "status");
  const footer = el("div", "", "calculator-bar calculator-footer");
  const apply = button("Apply counts", () => {
    if (!proposal || tab.busy || tab.pendingStructuredSourcePromise) return;
    const updated = { ...draft, bricks: draft.bricks.map((brick, i) =>
      ({ ...brick, count: String(proposal.counts[i]) })) };
    applyStructuredAssetDraft(tab, setSourceObject(updated), "Set counts updated.",
      { draftKey: "set", normalizedDraft: updated });
  });
  apply.disabled = true;
  apply.classList.add("save");
  footer.append(summary, apply);
  root.append(footer);

  function request(manuals) {
    return sendJson("/api/sets/usage", { asset_ref: tab.asset.asset_ref, bricks, manuals });
  }

  function replaceGroups(groups) {
    session.groups = groups.length ? groups : [new Map()];
    renderMatrix();
    refresh();
  }

  function renderMatrix() {
    const table = el("table");
    const header = table.createTHead().insertRow();
    header.append(el("th", "Manual"));
    session.groups.forEach((group, i) => {
      const title = el("th", "Group " + (i + 1));
      const duplicate = makeIconButton("plus", "Duplicate group " + (i + 1));
      duplicate.onclick = () => replaceGroups([...session.groups, new Map(group)]);
      const remove = makeIconButton("trash", "Remove group " + (i + 1));
      remove.onclick = () => replaceGroups(session.groups.filter(other => other !== group));
      title.append(duplicate, remove);
      header.append(title);
    });
    const body = table.createTBody();
    for (const id of ids) {
      const row = body.insertRow();
      row.dataset.search = id;
      const link = button(id, () => openAsset({ owner: tab.asset.asset_ref.owner, kind: "manual", id }));
      cell(row, "").append(link);
      session.groups.forEach((group, i) => {
        const input = el("input");
        input.type = "number";
        input.min = "0";
        input.step = "1";
        input.placeholder = "–";
        input.setAttribute("aria-label", id + ", group " + (i + 1));
        input.value = group.get(id) ?? "";
        input.oninput = () => {
          if (!input.validity.valid || !Number.isSafeInteger(Number(input.value))) group.set(id, NaN);
          else if (input.valueAsNumber > 0) group.set(id, input.valueAsNumber);
          else group.delete(id);
          refresh();
        };
        input.onkeydown = event => {
          if (event.key === "Enter") {
            event.preventDefault();
            row.nextElementSibling?.cells[i + 1].querySelector("input").focus();
          }
        };
        cell(row, "").append(input);
      });
    }
    matrix.replaceChildren(table);
    manualFilter.oninput();
  }

  function refresh() {
    proposal = null;
    apply.disabled = true;
    results.replaceChildren();
    const selected = new Set(session.groups.flatMap(group => [...group.keys()]));
    if (!selected.size) {
      summary.textContent = ids.length ? "Enter a build count to calculate quantities." : "This set has no manuals.";
      return;
    }
    if (session.groups.some(group => [...group.values()].some(n => !Number.isSafeInteger(n)))) {
      summary.textContent = "Build counts must be non-negative whole numbers.";
      return;
    }
    const missing = [...selected].filter(id => !usage.has(id) && !pending.has(id) && !errors.has(id));
    if (missing.length) {
      const manuals = Object.fromEntries(missing.map(id => {
        pending.add(id);
        const manual = state.openTabs.find(t => t.asset?.asset_type === "manual" && t.asset.asset_id === id);
        return [id, manual && tabSourceReady(manual) ? manual.content : null];
      }));
      request(manuals).then(data => {
        for (const id of missing) {
          if (Object.hasOwn(data.errors, id)) errors.set(id, data.errors[id]);
          else usage.set(id, data.usage[id]);
        }
      }).catch(error => {
        for (const id of missing) errors.set(id, error.message);
      }).finally(() => {
        missing.forEach(id => pending.delete(id));
        if (root.isConnected) refresh();
      });
    }
    const failed = [...selected].filter(id => errors.has(id));
    if (failed.length) {
      summary.textContent = failed.map(id => id + " — " + errors.get(id)).join(" · ");
      return;
    }
    if ([...selected].some(id => pending.has(id))) {
      summary.textContent = "Evaluating manuals…";
      return;
    }
    try {
      proposal = calculateCounts(draft.bricks, keys, session.groups, usage, session.exact);
      renderResults(proposal);
    } catch (error) {
      summary.textContent = error.message;
    }
  }

  function renderResults({ rows, counts }) {
    const table = el("table");
    const header = table.createTHead().insertRow();
    const titles = ["Brick", "Current", ...session.groups.map((_, i) => "G" + (i + 1)), "Required", "New", "Change"];
    header.append(...titles.map(title => el("th", title)));
    const totals = Array(titles.length - 1).fill(0);
    let added = 0, removed = 0, changed = 0;
    const body = table.createTBody();
    for (const row of rows) {
      const values = [row.current, ...row.quantities, row.required, row.next, row.change];
      values.forEach((v, i) => totals[i] += v);
      if (row.change) changed++;
      added += Math.max(0, row.change);
      removed += Math.max(0, -row.change);
      if (session.changes && !row.change) continue;
      const tr = body.insertRow();
      tr.dataset.search = [row.key, ...row.indices.map(i => draft.bricks[i].alias)].join(" ");
      const label = cell(tr, "");
      const names = row.indices.map(i => {
        const brick = draft.bricks[i];
        return row.indices.length === 1 ? brick.alias : `${brick.alias} ${brick.count} → ${counts[i]}`;
      });
      const ref = el("div", "", "calculator-brick");
      ref.append(renderSetBrickThumbnail(tab, draft.bricks[row.indices[0]]), el("span", names.join(", ")));
      ref.title = row.key;
      label.append(ref);
      cell(tr, row.current);
      row.quantities.forEach(n => cell(tr, n || "–", n && n === row.required ? "maximum" : ""));
      cell(tr, row.required);
      cell(tr, row.next);
      cell(tr, row.change > 0 ? "+" + row.change : row.change || "–",
        row.change > 0 ? "increase" : row.change < 0 ? "decrease" : "");
    }
    if (!totals.every(Number.isSafeInteger)) throw new Error("Inventory total is too large.");
    const total = table.createTFoot().insertRow();
    cell(total, "All bricks");
    totals.forEach(n => cell(total, n));
    results.append(table);
    brickFilter.oninput();
    initializeAssetPreviewsIn(results);
    summary.textContent = `${changed} brick types changed · ${added} added · ${removed} removed`;
    apply.disabled = !changed || tab.busy;
  }

  request({}).then(data => {
    if (!root.isConnected) return;
    ids = data.manual_ids;
    keys = data.keys;
    const stale = session.groups.some(group => [...group.keys()].some(id => !ids.includes(id)));
    if (stale) {
      session.groups = [new Map()];
      root.prepend(el("p", "A selected manual was removed or renamed. Choose the combinations again."));
    }
    const actions = el("div", "", "calculator-bar");
    actions.append(el("h3", "Build combinations"), manualFilter,
      button("Each separately", () => replaceGroups(ids.map(id => new Map([[id, 1]])))),
      button("All together", () => replaceGroups([new Map(ids.map(id => [id, 1]))])),
      button("Clear", () => replaceGroups([])),
      button("Add group", () => replaceGroups([...session.groups, new Map()])));
    const modes = el("div", "", "calculator-bar");
    modes.append(el("h3", "Brick counts"), brickFilter,
      option("Increase only", !session.exact, () => { session.exact = false; refresh(); }, "radio"),
      option("Set exactly", session.exact, () => { session.exact = true; refresh(); }, "radio"),
      option("Changes only", session.changes, value => { session.changes = value; refresh(); }));
    footer.before(actions, el("p", "Build models in each group together. Different groups share the same bricks."),
      matrix, modes, el("p", "Extra counts stay unchanged and are excluded from all quantities."), results);
    renderMatrix();
    refresh();
  }).catch(error => { summary.textContent = error.message; });
  return root;
}
