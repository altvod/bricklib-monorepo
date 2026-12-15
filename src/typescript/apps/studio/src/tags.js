import { normalizedPrimaryView } from "./editing.js";
import { assetFromRef, clearTagCloudLayoutObserver, isBrowserAsset, makeElement } from "./foundation.js";
import { elements, state } from "./state.js";
import { assetDropPayload } from "./structure.js";

function scheduleTagCloudLayout(root) {
  const canvas = root.querySelector("[data-tag-cloud-canvas]");
  if (!canvas) {
    return;
  }
  queueTagCloudLayout(canvas);
  clearTagCloudLayoutObserver();
  state.tagCloudObservedWidth = null;
  if (typeof ResizeObserver !== "function") {
    return;
  }
  state.tagCloudResizeObserver = new ResizeObserver((entries) => {
    const width = Math.round(entries[0]?.contentRect?.width || 0);
    if (width === state.tagCloudObservedWidth) {
      return;
    }
    state.tagCloudObservedWidth = width;
    queueTagCloudLayout(canvas);
  });
  state.tagCloudResizeObserver.observe(canvas);
}

function queueTagCloudLayout(canvas) {
  if (state.tagCloudLayoutFrame) {
    cancelAnimationFrame(state.tagCloudLayoutFrame);
  }
  state.tagCloudLayoutFrame = requestAnimationFrame(() => {
    state.tagCloudLayoutFrame = null;
    layoutTagCloud(canvas);
  });
}

function layoutTagCloud(canvas) {
  const elements = [...canvas.querySelectorAll("[data-tag-cloud-item]")];
  if (elements.length === 0) {
    return;
  }
  const width = Math.floor(canvas.clientWidth || canvas.parentElement?.clientWidth || 0);
  if (width <= 0) {
    queueTagCloudLayout(canvas);
    return;
  }

  canvas.dataset.layoutReady = "false";
  canvas.style.height = "";
  const items = elements.map((element) => {
    element.style.left = "0px";
    element.style.top = "0px";
    return {
      element,
      width: element.offsetWidth,
      height: element.offsetHeight,
    };
  });
  const placed = placeTagCloudItems(items, width);
  applyTagCloudPlacement(canvas, placed, width);
}

function placeTagCloudItems(items, width) {
  const padding = 14;
  const collisionPadding = 4;
  const halfWidth = Math.max(120, width / 2 - padding);
  const placed = [];
  for (const item of items) {
    const placement =
      placed.length === 0
        ? tagCloudCandidateBox(item, 0, 0)
        : findTagCloudPlacement(item, placed, halfWidth, collisionPadding);
    placed.push(placement);
  }
  return placed;
}

function findTagCloudPlacement(item, placed, halfWidth, collisionPadding) {
  const maxSteps = 7000;
  for (let step = 1; step <= maxSteps; step += 1) {
    const angle = step * 0.41;
    const radius = 3.7 * Math.sqrt(step);
    const x = Math.cos(angle) * radius;
    const y = Math.sin(angle) * radius * 0.72;
    const candidate = tagCloudCandidateBox(item, x, y);
    if (candidate.left < -halfWidth || candidate.right > halfWidth) {
      continue;
    }
    if (!placed.some((box) => tagCloudBoxesOverlap(candidate, box, collisionPadding))) {
      return candidate;
    }
  }
  return tagCloudFallbackPlacement(item, placed);
}

function tagCloudCandidateBox(item, x, y) {
  const halfWidth = item.width / 2;
  const halfHeight = item.height / 2;
  return {
    ...item,
    x,
    y,
    left: x - halfWidth,
    right: x + halfWidth,
    top: y - halfHeight,
    bottom: y + halfHeight,
  };
}

function tagCloudBoxesOverlap(left, right, padding) {
  return !(
    left.right + padding <= right.left ||
    left.left - padding >= right.right ||
    left.bottom + padding <= right.top ||
    left.top - padding >= right.bottom
  );
}

function tagCloudFallbackPlacement(item, placed) {
  const bottom = Math.max(...placed.map((box) => box.bottom), 0);
  return tagCloudCandidateBox(item, 0, bottom + item.height);
}

function applyTagCloudPlacement(canvas, placed, width) {
  const padding = 14;
  const minLeft = Math.min(...placed.map((box) => box.left));
  const maxRight = Math.max(...placed.map((box) => box.right));
  const minTop = Math.min(...placed.map((box) => box.top));
  const maxBottom = Math.max(...placed.map((box) => box.bottom));
  const horizontalOffset = width / 2 - (minLeft + maxRight) / 2;
  for (const box of placed) {
    const left = Math.round(box.left + horizontalOffset);
    const top = Math.round(box.top - minTop + padding);
    box.element.style.left = `${left}px`;
    box.element.style.top = `${top}px`;
  }
  canvas.style.height = `${Math.ceil(maxBottom - minTop + padding * 2)}px`;
  canvas.dataset.layoutReady = "true";
}

function tagCloudEntries() {
  const counts = new Map();
  for (const item of state.allBrowserItems) {
    if (!isBrowserAsset(item) || !Array.isArray(item.tags)) {
      continue;
    }
    for (const tag of new Set(item.tags.filter(Boolean))) {
      counts.set(tag, (counts.get(tag) || 0) + 1);
    }
  }
  return [...counts.entries()]
    .map(([tag, count]) => ({ tag, count }))
    .sort((left, right) => right.count - left.count || left.tag.localeCompare(right.tag));
}

function taggableAssetCount() {
  return state.allBrowserItems.filter(
    (item) => isBrowserAsset(item) && Array.isArray(item.tags) && item.tags.length > 0,
  ).length;
}

function tagCloudFontSize(count, minCount, maxCount) {
  if (maxCount === minCount) {
    return "20px";
  }
  const ratio = (count - minCount) / (maxCount - minCount);
  const eased = Math.sqrt(ratio);
  return `${Math.round(14 + eased * 22)}px`;
}

function captureActiveEditorScroll() {
  const snapshot = {
    editorContent: scrollPosition(elements.editorContent),
    leftContent: scrollPosition(
      elements.editorContent.querySelector(".editor-left-content"),
    ),
    previewContent: scrollPosition(
      elements.editorContent.querySelector(".preview-pane-content"),
    ),
    sourceEditor: null,
  };
  const sourceEditor = elements.editorContent.querySelector(".source-editor");
  if (sourceEditor) {
    snapshot.sourceEditor = {
      ...scrollPosition(sourceEditor),
      selectionStart: sourceEditor.selectionStart,
      selectionEnd: sourceEditor.selectionEnd,
      selectionDirection: sourceEditor.selectionDirection,
      focused: document.activeElement === sourceEditor,
    };
  }
  return snapshot;
}

function restoreActiveEditorScroll(snapshot) {
  if (!snapshot) {
    return;
  }
  const restore = () => {
    restoreScrollPosition(elements.editorContent, snapshot.editorContent);
    restoreScrollPosition(
      elements.editorContent.querySelector(".editor-left-content"),
      snapshot.leftContent,
    );
    restoreScrollPosition(
      elements.editorContent.querySelector(".preview-pane-content"),
      snapshot.previewContent,
    );
    const sourceEditor = elements.editorContent.querySelector(".source-editor");
    if (sourceEditor && snapshot.sourceEditor) {
      restoreScrollPosition(sourceEditor, snapshot.sourceEditor);
      restoreSourceEditorSelection(sourceEditor, snapshot.sourceEditor);
    }
  };
  restore();
  if (typeof requestAnimationFrame === "function") {
    requestAnimationFrame(restore);
  }
}

function scrollPosition(element) {
  if (!element) {
    return null;
  }
  return {
    top: element.scrollTop,
    left: element.scrollLeft,
  };
}

function restoreScrollPosition(element, position) {
  if (!element || !position) {
    return;
  }
  element.scrollTop = position.top || 0;
  element.scrollLeft = position.left || 0;
}

function restoreSourceEditorSelection(editor, snapshot) {
  if (
    typeof snapshot.selectionStart !== "number" ||
    typeof snapshot.selectionEnd !== "number"
  ) {
    return;
  }
  const selectionStart = Math.min(snapshot.selectionStart, editor.value.length);
  const selectionEnd = Math.min(snapshot.selectionEnd, editor.value.length);
  editor.setSelectionRange(
    selectionStart,
    selectionEnd,
    snapshot.selectionDirection || "none",
  );
  if (snapshot.focused) {
    editor.focus();
  }
}

function editorLeftScrollKey(tab) {
  return `editor-left:${tab.tabId}:${normalizedPrimaryView(tab)}`;
}

function captureEditorLeftScroll(tab) {
  const leftContent = elements.editorContent.querySelector(".editor-left-content");
  if (!tab || !leftContent) {
    return;
  }
  state.panelScroll[editorLeftScrollKey(tab)] = {
    top: leftContent.scrollTop,
    left: leftContent.scrollLeft,
  };
}

function assetMetadataCapabilities(tab) {
  return (
    tab.metadata?.capabilities ||
    tab.capabilities ||
    tab.asset?.capabilities || {
      source_path_rename: false,
      asset_id_rename: false,
      tags: false,
    }
  );
}

function assetTagDraft(tab) {
  if (Array.isArray(tab.tagDraft)) {
    return [...tab.tagDraft];
  }
  return [...(tab.asset.tags || [])];
}

function validateAssetTagText(tag, existingTags = []) {
  if (!tag) {
    return "Tag cannot be empty.";
  }
  if (!/^[a-z0-9_]+$/.test(tag)) {
    return "Use only lowercase letters, numbers, and underscores.";
  }
  if (existingTags.includes(tag)) {
    return "Tag already exists.";
  }
  return null;
}

function renderTagChips(tags, removeTag = null) {
  const list = makeElement("div", { className: "tag-chip-list" });
  for (const tag of tags) {
    const chip = makeElement("span", { className: "tag-chip" });
    const colors = tagChipColors(tag);
    chip.style.setProperty("--tag-chip-bg", colors.background);
    chip.style.setProperty("--tag-chip-fg", colors.foreground);
    chip.textContent = tag;
    if (removeTag) {
      const button = makeElement("button", { className: "tag-chip-remove", text: "x" });
      button.type = "button";
      button.addEventListener("click", () => removeTag(tag));
      chip.appendChild(button);
    }
    list.appendChild(chip);
  }
  if (tags.length === 0) {
    list.appendChild(makeElement("span", { className: "tag-chip-empty", text: "-" }));
  }
  return list;
}

function tagChipColors(tag) {
  const color = tagHashColor(tag);
  const lightness = Number.parseInt(color.match(/(\d+)%\)$/)?.[1] || "50", 10);
  return {
    background: color,
    foreground: lightness > 56 ? "#171717" : "#ffffff",
  };
}

function tagHashColor(tag) {
  const hash = fnv1aHash(tag);
  const hue = hash % 360;
  const saturation = 48 + ((hash >> 8) % 18);
  const lightness = 50 + ((hash >> 16) % 12);
  return `hsl(${hue} ${saturation}% ${lightness}%)`;
}

function fnv1aHash(value) {
  let hash = 0x811c9dc5;
  for (let index = 0; index < value.length; index += 1) {
    hash ^= value.charCodeAt(index);
    hash = Math.imul(hash, 0x01000193);
  }
  return hash >>> 0;
}

function dragAssetFromEvent(event) {
  return assetDropPayload(event);
}

function assetSupportsTags(asset) {
  const normalized = assetFromRef(asset.asset_ref || asset, asset);
  if (normalized.capabilities) {
    return normalized.capabilities.tags === true;
  }
  return normalized.asset_type !== "manual";
}

function stagedActionLabel(action) {
  return {
    reload: "Reload",
    revert: "Revert",
    check: "Check",
    save: "Save",
  }[action];
}

function stagedActionButtonStyle(action) {
  return {
    reload: "reload",
    revert: "danger",
    check: "check",
    save: "save",
  }[action];
}

function stagedActionIcon(action) {
  return {
    reload: "refresh",
    revert: "revert",
    check: "check",
    save: "save",
  }[action];
}

export { assetMetadataCapabilities, assetSupportsTags, assetTagDraft, captureActiveEditorScroll, captureEditorLeftScroll, dragAssetFromEvent, editorLeftScrollKey, renderTagChips, restoreActiveEditorScroll, restoreScrollPosition, scheduleTagCloudLayout, scrollPosition, stagedActionButtonStyle, stagedActionIcon, stagedActionLabel, tagCloudEntries, tagCloudFontSize, tagHashColor, taggableAssetCount, validateAssetTagText };
