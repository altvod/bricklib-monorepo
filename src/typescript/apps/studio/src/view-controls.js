import { makeElement, normalizePreviewViewState } from "./foundation.js";
import { createIcon } from "./icons.ts";
import { previewViewStepDegrees as step } from "./state.js";

const directions = [
  ["up", "Tilt up", 0, step],
  ["left", "Rotate left", -step, 0],
  ["reset", "Reset view", 0, 0],
  ["right", "Rotate right", step, 0],
  ["down", "Tilt down", 0, -step],
];

export function createViewAction({ label, icon, onClick, active, disabled }, position) {
  const node = document.createElement("button");
  node.type = "button";
  node.className = position
    ? "preview-view-button preview-view-" + position
    : "preview-view-mode-button";
  node.setAttribute("aria-label", label);
  if (active !== undefined) node.setAttribute("aria-pressed", String(active));
  if (disabled) node.setAttribute("aria-disabled", "true");
  node.append(createIcon(icon, position ? "preview-view-icon" : "preview-view-mode-icon"));
  node.onclick = (event) => {
    event.preventDefault();
    event.stopPropagation();
    if (node.getAttribute("aria-disabled") !== "true") onClick();
  };
  return node;
}

// A persistent viewport can supply its latest pose without replacing focused buttons.
export function createViewControls({
  view, modes = ["camera"], onChange, onReset, actions = [], keyboardTarget,
  inlineActions = false, arrowKeys = true,
}) {
  const controls = makeElement("div", { className: "preview-view-controls preview-view-overlay" });
  const pad = makeElement("div", { className: "preview-view-pad" });
  controls.append(pad);
  const current = () => normalizePreviewViewState(typeof view === "function" ? view() : view, modes[0]);
  const change = (patch) => onChange(normalizePreviewViewState({ ...current(), ...patch }));

  const shortcuts = new Map();
  function button(action, position) {
    const node = createViewAction(action, position);
    if (action.key && keyboardTarget) {
      shortcuts.set(action.key, node);
      node.setAttribute("aria-keyshortcuts", action.key);
    }
    return node;
  }

  for (const [position, label, yaw, pitch] of directions) {
    const reset = position === "reset";
    pad.append(button({
      label,
      key: reset ? "Home" : arrowKeys && "Arrow" + position[0].toUpperCase() + position.slice(1),
      icon: reset ? "refresh" : "view-" + position,
      onClick: reset
        ? onReset || (() => change({ yaw: 0, pitch: 0 }))
        : () => {
            const pose = current();
            change({ yaw: pose.yaw + yaw, pitch: pose.pitch + pitch });
          },
    }, position));
  }
  if (modes.length > 1) {
    const { mode } = current();
    const next = mode === "camera" ? "object" : "camera";
    controls.append(button({
      label: "Switch to " + next + " rotation",
      icon: mode === "camera" ? "camera-preset" : "brick-geometry",
      onClick: () => change({ mode: next }),
    }));
  }
  const group = inlineActions ? makeElement("div", { className: "preview-view-row" }) : controls;
  if (inlineActions) controls.append(group);
  const extraButtons = actions.map((action) => button(action));
  group.append(...extraButtons);
  controls.setActionsDisabled = (disabled) => {
    for (const node of extraButtons) node.setAttribute("aria-disabled", String(disabled));
  };
  keyboardTarget?.addEventListener("keydown", (event) => {
    const target = shortcuts.get(event.key);
    if (!target || event.defaultPrevented || event.metaKey || event.ctrlKey || event.altKey) return;
    event.preventDefault();
    target.click();
  });
  return controls;
}
