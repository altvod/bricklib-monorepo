import { startOperation } from "./drafts.js";
import { makeElement } from "./foundation.js";
import { operationIsActive, subscribeOperation, trackOperation } from "./operations.js";
import { state } from "./state.js";

const launches = new WeakMap();

export function appendExternalApps(bar, tab, unavailable = false) {
  if (tab.creation) return;
  const stash = tab.scope === "stash" ? tab.stash : null;
  const ref = tab.asset?.asset_ref;
  const kind = stash ? "brick-layout" : ref?.kind;
  const choices = [];
  for (const app of state.project?.external_apps || []) {
    if (app.capabilities.includes(kind)) {
      choices.push({ app, kind, label: app.name + (kind === "composition" ? " · Assembled" : "") });
    }
    if (kind === "composition" && app.capabilities.includes("composition-bricks")) {
      choices.push({ app, kind: "composition-bricks", label: app.name + " · Individual bricks" });
    }
  }
  if (!choices.length) return;

  const ui = launches.get(tab) || { busy: false, message: "" };
  launches.set(tab, ui);
  const select = document.createElement("select");
  select.setAttribute("aria-label", "External application and layout");
  if (choices.length > 1) {
    for (const choice of choices) {
      const key = JSON.stringify([choice.app.id, choice.kind]);
      select.add(new Option(choice.label, key, false, ui.choice === key));
    }
    select.onchange = () => { ui.choice = select.value; };
    bar.append(select);
  }
  const label = choices.length === 1 ? "Open in " + choices[0].label : "Open in…";
  const button = makeElement("button", { className: "action-button", text: label });
  button.type = "button";
  button.dataset.hint = tab.dirty ? "Save changes before opening." : "Open the saved models in a desktop application.";
  const status = makeElement("span");
  status.setAttribute("role", "status");
  ui.update = (message, busy) => {
    ui.busy = busy;
    ui.message = message;
    button.disabled = unavailable || busy || tab.busy || tab.dirty;
    select.disabled = busy;
    status.textContent = message;
  };
  ui.update(ui.message, ui.busy);
  bar.append(button, status);
  button.onclick = async () => {
    if (tab.dirty || tab.busy) {
      status.textContent = "Save changes before opening.";
      return;
    }
    const choice = choices[Math.max(0, select.selectedIndex)];
    const scene = stash
      ? { kind, bricks: stash.bricks, placement: stash.placement, spacing_mm: stash.spacing }
      : { kind: choice.kind, asset_ref: ref };
    ui.update("Preparing scene…", true);
    try {
      const operation = await startOperation({
        type: "open-external-app",
        application_id: choice.app.id,
        scene,
      });
      trackOperation(operation);
      let unsubscribe;
      unsubscribe = subscribeOperation(operation.operation_id, (snapshot) => {
        if (operationIsActive(snapshot)) {
          ui.update(snapshot.progress?.stage_label || "Preparing scene…", true);
          return;
        }
        queueMicrotask(() => unsubscribe());
        ui.update(snapshot.error || snapshot.progress?.message ||
          (snapshot.status === "cancelled" ? "Cancelled" : "Opened in " + choice.app.name), false);
      });
    } catch (error) {
      ui.update(error.message, false);
    }
  };
}
