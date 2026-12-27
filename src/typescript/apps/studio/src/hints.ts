// One overlay outside scrolling panes. Dynamic editors replace their controls frequently.
const labels: Record<string, string> = {
  Reload: "Read the saved file again from disk.",
  Revert: "Discard draft changes and restore the loaded version.",
  Check: "Validate selected changes without writing files.",
  Save: "Validate and write selected changes to disk.",
  "Tag cloud": "Open the project tag cloud in a workspace tab.",
  "Expand all": "Show all entries in this panel.",
  "Collapse all": "Fold all entries in this panel.",
  "Clear document cache": "Remove cached document previews and request the pages again.",
};

const byId: Record<string, string> = {
  "overview-tab": "Show project details and tools.",
  "structure-tab": "Browse the project tree. Right-click a category or asset for actions.",
  "assets-tab": "Filter assets and drag them into compatible editors.",
  "stashes-tab": "Collect bricks locally. Drag over this tab to choose a stash.",
  "operations-tab": "Track background work and download completed exports.",
  "settings-tab": "Change Studio preferences and manage caches.",
  "refresh-assets": "Refresh assets and filter options.",
  "clear-asset-filters": "Clear all filters and keep the selected item type.",
  "refresh-preview-images": "Reload preview images in Studio.",
  "clear-preview-cache": "Remove cached previews for this project.",
  "clear-all-caches": "Remove all project caches, including rendered output caches.",
  "clear-completed-operations": "Remove completed operations from this list.",
};

function hintFor(node: HTMLElement) {
  if (node.dataset.hint) return node.dataset.hint;
  if (node.title || node.closest(".preview-view-controls, .asset-card")) return "";
  if (byId[node.id]) return byId[node.id];
  const text = node.textContent?.trim() || "";
  if (node.matches(".transformation-add-button")) {
    const item = text.replace(/^Add /, "").toLowerCase();
    const acceptsRows = node.closest(".transformation-step-add-box, .document-section-add-box, .set-brick-add-box, .brick-geometry-connection-add-box, .connection-port-placement-add-box, .lighting-preset-light-add-box");
    return "Append " + item + "." + (acceptsRows ? " Drop a row on this area to duplicate it." : "");
  }
  if (node.matches(".primary-editor-tab, .preview-mode-tab")) return "Show " + text;
  if (node.matches(".editor-tab")) return "Switch to this tab. Right-click for closing options.";
  if (node.matches(".asset-drag-source")) return "Open this asset or drag it to a compatible target.";
  return labels[text] || node.getAttribute("aria-label") || "";
}

export function installHints() {
  const hint = document.createElement("div");
  hint.className = "studio-hint";
  hint.id = "studio-hint";
  hint.setAttribute("role", "tooltip");
  hint.hidden = true;
  document.body.append(hint);
  let current: HTMLElement | null = null;
  let timer: number | undefined;
  function hide() {
    window.clearTimeout(timer);
    if (current?.getAttribute("aria-describedby") === hint.id) current.removeAttribute("aria-describedby");
    current = null;
    hint.hidden = true;
  }
  function show(event: Event) {
    if (!(event.target instanceof Element)) return;
    const node = event.target.closest<HTMLElement>("[data-hint],button,.asset-drag-source");
    if (current === node) return;
    hide();
    if (!node) return;
    const text = hintFor(node);
    if (!text) return;
    current = node;
    timer = window.setTimeout(() => {
      if (!node.isConnected) return hide();
      hint.textContent = text;
      hint.hidden = false;
      if (!node.hasAttribute("aria-describedby") && text !== node.getAttribute("aria-label")) {
        node.setAttribute("aria-describedby", hint.id);
      }
      const rect = node.getBoundingClientRect();
      const left = rect.left + (rect.width - hint.offsetWidth) / 2;
      const top = rect.bottom + 6;
      hint.style.left = Math.max(6, Math.min(left, innerWidth - hint.offsetWidth - 6)) + "px";
      hint.style.top = (top + hint.offsetHeight < innerHeight ? top : Math.max(6, rect.top - hint.offsetHeight - 6)) + "px";
    }, event.type === "focusin" ? 0 : 400);
  }
  document.addEventListener("pointerover", show);
  document.addEventListener("focusin", show);
  for (const event of ["pointerdown", "dragstart", "scroll", "focusout"]) {
    document.addEventListener(event, hide, true);
  }
  document.addEventListener("pointerout", (event) => {
    if (!(event.relatedTarget instanceof Node && current?.contains(event.relatedTarget))) hide();
  });
  document.addEventListener("keydown", (event) => { if (event.key === "Escape") hide(); });
  window.addEventListener("blur", hide);
  window.addEventListener("resize", hide);
  new MutationObserver(() => {
    if (current && !current.isConnected) hide();
  }).observe(document.body, { childList: true, subtree: true });
}
