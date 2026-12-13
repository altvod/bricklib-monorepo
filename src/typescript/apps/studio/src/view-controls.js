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

// The host owns the view and redraws the controls when it changes.
export function createViewControls({ view, modes = ["camera"], onChange, onReset, actions = [], keyboardTarget }) {
  const controls = makeElement("div", { className: "preview-view-controls" });
  const pad = makeElement("div", { className: "preview-view-pad" });
  controls.append(pad);
  const current = normalizePreviewViewState(view, modes[0]);
  const change = (patch) => onChange(normalizePreviewViewState({ ...current, ...patch }));

  const shortcuts = new Map();
  function button({ label, icon, onClick, active, disabled, key }, position) {
    const node = document.createElement("button");
    node.type = "button";
    node.className = position
      ? "preview-view-button preview-view-" + position
      : "preview-view-mode-button";
    node.setAttribute("aria-label", label);
    if (key && keyboardTarget) {
      shortcuts.set(key, node);
      node.setAttribute("aria-keyshortcuts", key);
    }
    if (active !== undefined) node.setAttribute("aria-pressed", String(active));
    if (disabled) node.setAttribute("aria-disabled", "true");
    node.append(createIcon(icon, position ? "preview-view-icon" : "preview-view-mode-icon"));
    node.onclick = (event) => {
      event.preventDefault();
      event.stopPropagation();
      if (!disabled) onClick();
    };
    return node;
  }

  for (const [position, label, yaw, pitch] of directions) {
    const reset = position === "reset";
    pad.append(button({
      label,
      key: reset ? "Home" : "Arrow" + position[0].toUpperCase() + position.slice(1),
      icon: reset ? "refresh" : "view-" + position,
      onClick: reset
        ? onReset || (() => change({ yaw: 0, pitch: 0 }))
        : () => change({ yaw: current.yaw + yaw, pitch: current.pitch + pitch }),
    }, position));
  }
  if (modes.length > 1) {
    const next = current.mode === "camera" ? "object" : "camera";
    controls.append(button({
      label: "Switch to " + next + " rotation",
      icon: current.mode === "camera" ? "camera-preset" : "brick-geometry",
      onClick: () => change({ mode: next }),
    }));
  }
  for (const action of actions) controls.append(button(action));
  keyboardTarget?.addEventListener("keydown", (event) => {
    const target = shortcuts.get(event.key);
    if (!target || event.metaKey || event.ctrlKey || event.altKey) return;
    event.preventDefault();
    target.click();
  });
  return controls;
}
