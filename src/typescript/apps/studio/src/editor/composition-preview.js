import { stillActions } from "./still-render.js";
import { sendJson } from "../api.ts";
import { makeElement, normalizePreviewViewState, pendingStructuredDraft } from "../foundation.js";
import { createIcon } from "../icons.ts";
import { readStructuredSource } from "../models.js";
import { previewViewControlsEnabled } from "../preview.js";
import { createViewAction, createViewControls } from "../view-controls.js";
import { nextId } from "./composition.js";

const node = (tag, className, text) => makeElement(tag, { className, text });
const render = (data, signal) => sendJson("/api/previews/composition", data, signal);

function action(label, run, icon) {
  const button = node("button", "action-button", label);
  button.type = "button";
  if (icon) button.prepend(createIcon(icon));
  button.onclick = run;
  return button;
}

export function compositionPreview(tab, apply, renderEditor) {
  const ui = (tab.companionState.composition ||= { view: 0 });
  ui.abort?.();
  const current = () => pendingStructuredDraft(tab, "composition") || tab.details?.data;
  const root = node("div", "composition-preview");
  const toolbar = node("div", "composition-actions composition-toolbar");
  const auto = node("input");
  auto.type = "checkbox";
  auto.checked = ui.auto ?? true;
  auto.onchange = () => {
    ui.auto = auto.checked;
    highlighted = null;
    if (ui.auto || (!ui.stale && !result)) refresh();
  };
  const label = node("label", "preview-auto-refresh");
  label.append(auto, "Auto-refresh");
  const status = node("div", "status-line");
  status.setAttribute("role", "status");
  toolbar.append(
    action(
      "Refresh",
      () => {
        ui.thumbnails.clear();
        refresh(false, "preview");
      },
      "refresh",
    ),
    label,
  );
  const viewer = node("div", "composition-viewer");
  const stage = node("div", "composition-stage preview-fit");
  const frame = node("div", "preview-frame");
  stage.tabIndex = 0;
  const image = node("img");
  frame.append(image);
  image.onload = () => frame.style.setProperty("--preview-ratio", image.naturalWidth / image.naturalHeight);
  image.alt = "Composition preview";
  image.draggable = false;
  image.hidden = true;
  image.title = "Drag to orbit · Shift-drag to pan · Scroll to zoom · F to expand";
  const badge = node("span", "composition-view-badge");
  const strip = node("div", "composition-filmstrip");
  const dialog = node("dialog", "composition-fullscreen");
  dialog.setAttribute("aria-label", "Composition preview");
  viewer.append(stage, status, strip);
  root.append(toolbar, viewer, dialog);

  let timer, controller, highlighted, result, pose, view, settings, drag;
  let stripKey, thumbs;
  const thumbnails = (ui.thumbnails ||= new Map());
  const abort = () => {
    clearTimeout(timer);
    controller?.abort();
  };
  ui.abort = abort;
  function edit(change) {
    if (tab.sourceNeedsParsing) return;
    if (!current()?.views?.length) return;
    const draft = structuredClone(current());
    change(draft.views);
    ui.pose = null;
    apply(tab, draft, "Edited composition views.", { draftKey: "composition" });
  }
  function select(index) {
    if (index === ui.view || tab.sourceNeedsParsing) return;
    ui.stale = false;
    ui.view = index;
    ui.pose = null;
    ui.focusViewer = true;
    renderEditor();
  }
  function filmstrip(views) {
    const key = JSON.stringify([ui.view, views]);
    if (key === stripKey) return thumbs;
    stripKey = key;
    strip.replaceChildren();
    let from;
    thumbs = views.map((item, index) => {
      const button = action(item.id, () => select(index));
      button.setAttribute("aria-pressed", String(index === ui.view));
      button.title = item.id;
      const thumb = node("img");
      thumb.alt = "";
      if (thumbnails.has(item.id)) thumb.src = thumbnails.get(item.id).image;
      thumb.draggable = false;
      const slot = node("span", "preview-fit");
      thumb.className = "preview-frame";
      const config = { ...current(), ...item };
      thumb.style.setProperty("--preview-ratio", config.width_px / config.height_px);
      thumb.onload = () => thumb.style.setProperty("--preview-ratio", thumb.naturalWidth / thumb.naturalHeight);
      slot.append(thumb);
      button.prepend(slot);
      button.draggable = true;
      button.ondragstart = (event) => {
        from = index;
        event.dataTransfer.setData("text/plain", item.id);
        event.dataTransfer.effectAllowed = "move";
      };
      button.ondragend = () => {
        from = undefined;
      };
      button.ondragover = (event) => {
        if (from !== undefined) event.preventDefault();
      };
      button.ondrop = (event) => {
        if (from === undefined || from === index) return;
        event.preventDefault();
        edit((items) => {
          const selected = items[ui.view];
          items.splice(index, 0, items.splice(from, 1)[0]);
          ui.view = items.indexOf(selected);
        });
      };
      strip.append(button);
      return thumb;
    });
    strip.append(
      action(
        "View",
        () =>
          edit((items) => {
            ui.view = items.push({ id: nextId(items, "view-"), yaw_degrees: 0, pitch_degrees: 0 }) - 1;
          }),
        "plus",
      ),
    );
    const ids = new Set(views.map((item) => item.id));
    for (const id of thumbnails.keys()) if (!ids.has(id)) thumbnails.delete(id);
    badge.textContent = views[ui.view]?.id + "  ·  " + (ui.view + 1) + " / " + views.length;
    const selected = strip.children[ui.view];
    requestAnimationFrame(() => {
      if (
        selected?.isConnected &&
        (selected.offsetLeft < strip.scrollLeft ||
          selected.offsetLeft + selected.offsetWidth > strip.scrollLeft + strip.clientWidth)
      ) {
        strip.scrollLeft = selected.offsetLeft - strip.clientWidth / 2 + selected.offsetWidth / 2;
      }
    });
    return thumbs;
  }
  function expand(open) {
    ui.fullscreen = open;
    if (open) {
      dialog.append(viewer);
      dialog.showModal();
    } else {
      dialog.close();
      dialog.before(viewer);
    }
    toggle.setAttribute("aria-label", open ? "Exit full window" : "Full window");
    toggle.replaceChildren(createIcon(open ? "collapse" : "expand", "preview-view-mode-icon"));
    stage.focus();
  }
  dialog.oncancel = (event) => {
    event.preventDefault();
    expand(false);
  };
  const toggle = createViewAction({
    label: "Full window", icon: "expand", onClick: () => expand(!dialog.open),
  });
  toggle.setAttribute("aria-keyshortcuts", "F");
  const corner = node("div", "preview-view-overlay preview-view-corner");
  corner.append(toggle);
  const capture = action(
    "Capture current view",
    () =>
      edit((views) => {
        const target = views[ui.view];
        Object.assign(target, pose);
        if (result.crop) target.framing = { ...settings.framing, ...result.crop };
      }),
    "camera-preset",
  );
  function adjust(changes) {
    if (!pose || tab.sourceNeedsParsing || ui.stale) return;
    ui.pose = { key: JSON.stringify(view), value: { ...pose, ...changes } };
    pose = ui.pose.value;
    refresh(false, "navigation");
  }
  function zoom(scale) {
    const crop = result?.crop;
    if (!crop) return;
    adjust({ framing: { ...settings.framing, ...crop, width_mm: crop.width_mm * scale } });
  }
  function setAngles({ yaw, pitch }) {
    adjust({ yaw_degrees: yaw, pitch_degrees: pitch });
  }
  const controls = createViewControls({
    view: () => pose,
    keyboardTarget: viewer,
    arrowKeys: false, // Left and right select filmstrip views.
    inlineActions: true,
    onChange: setAngles,
    onReset: () => {
      ui.pose = null;
      refresh(false, "navigation");
    },
    actions: [
      { label: "Zoom out", icon: "minus", key: "-", disabled: true, onClick: () => zoom(1.2) },
      { label: "Zoom in", icon: "plus", key: "+", disabled: true, onClick: () => zoom(1 / 1.2) },
    ],
  });
  capture.classList.add("composition-capture");
  stage.append(frame, badge, capture, corner);
  if (previewViewControlsEnabled()) stage.append(controls);
  viewer.onkeydown = (event) => {
    if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey) return;
    const count = current()?.views?.length;
    if (!count) return;
    switch (event.key.toLowerCase()) {
      case "f":
        expand(!dialog.open);
        break;
      case "arrowleft":
        select((ui.view + count - 1) % count);
        break;
      case "arrowright":
        select((ui.view + 1) % count);
        break;
      case "=":
        zoom(1 / 1.2);
        break;
      default:
        return;
    }
    event.preventDefault();
    event.stopPropagation();
  };
  image.onpointerdown = (event) => {
    image.setPointerCapture(event.pointerId);
    drag = [event.clientX, event.clientY];
    stage.focus();
  };
  image.onpointercancel = () => {
    drag = null;
  };
  image.onpointerup = (event) => {
    if (!drag) return;
    const dx = event.clientX - drag[0],
      dy = event.clientY - drag[1];
    drag = null;
    if (!dx && !dy) return;
    if (!pose) return;
    if (!event.shiftKey) {
      return setAngles(normalizePreviewViewState({
        yaw: pose.yaw_degrees + dx / 2,
        pitch: pose.pitch_degrees - dy / 2,
      }));
    }
    if (!result?.axes) return;
    const {
      crop,
      axes: [right, up],
    } = result;
    const width = Math.min(image.clientWidth, (image.clientHeight * settings.width_px) / settings.height_px);
    const center_mm = crop.center_mm.map(
      (x, i) => x + ((dy * up[i] - dx * right[i]) * crop.width_mm) / width,
    );
    adjust({ framing: { ...settings.framing, ...crop, center_mm } });
  };
  image.onwheel = (event) => {
    if (!result?.crop) return;
    event.preventDefault();
    zoom(event.deltaY > 0 ? 1.2 : 1 / 1.2);
  };

  const still = stillActions(tab, async (selection, all, signal) => {
    if (tab.sourceNeedsParsing) await readStructuredSource(tab);
    signal.throwIfAborted();
    const detail = current();
    if (!detail?.views?.length) throw new Error("No composition views available.");
    if (!detail.instances.length) throw new Error("Add a brick to render this composition.");
    if (all) {
      const response = await render({ detail, all: true, ...selection }, signal);
      return { url: response.archive, filename: detail.id + ".zip" };
    }
    const selected = detail.views[Math.min(ui.view, detail.views.length - 1)];
    const camera = ui.pose?.key === JSON.stringify(selected) ? ui.pose.value : selected;
    const filename = detail.id + "-" + selected.id + ".png";
    const response = await render({
      detail: { ...detail, views: [camera] }, view_id: selected.id, ...selection,
    }, signal);
    return { url: response.image, filename };
  }, () => {
    const draft = current();
    return draft?.views?.[ui.view]?.scene_preset_id || draft?.scene_preset_id;
  });
  toolbar.append(still.button, still.menu);

  function invalidate() {
    abort();
    result = ui.crop = null;
    still.setAvailable(tab.sourceNeedsParsing || Boolean(current()?.views?.length && current()?.instances?.length));
    capture.disabled = true;
    controls.setActionsDisabled(true);
  }
  function refresh(overlayOnly = false, role = "automatic") {
    if (overlayOnly) abort();
    else invalidate();
    ui.stale = false;
    controller = new AbortController();
    const { signal } = controller;
    status.textContent = "Rendering…";
    timer = setTimeout(async () => {
      if (!root.isConnected) return;
      try {
        if (tab.sourceNeedsParsing) await readStructuredSource(tab);
        if (signal.aborted || !root.isConnected) return;
        const draft = current();
        if (!draft?.views?.length) throw new Error("No composition views available.");
        ui.view = Math.min(ui.view, draft.views.length - 1);
        view = draft.views[ui.view];
        if (ui.pose?.key !== JSON.stringify(view)) ui.pose = null;
        pose = ui.pose?.value || view;
        settings = { ...draft, ...pose };
        if (image.hidden) frame.style.setProperty("--preview-ratio", settings.width_px / settings.height_px);
        filmstrip(draft.views);
        if (!draft.instances.length) {
          ui.lastImage = null;
          thumbnails.clear();
          for (const thumb of thumbs) thumb.removeAttribute("src");
          image.hidden = true;
          status.textContent = "Add a brick to preview this composition.";
          return;
        }
        const detail = { ...draft, views: [pose] };
        const response = await render({ detail, view_id: view.id, highlight_id: highlighted, render_role: role }, signal);
        if (signal.aborted || !root.isConnected) return;
        status.removeAttribute("title");
        result = response;
        ui.lastImage = result.image;
        ui.crop = result.crop;
        image.src = result.image;
        image.hidden = false;
        still.setAvailable(true);
        capture.disabled = false;
        controls.setActionsDisabled(!result.crop);
        status.textContent =
          settings.width_px +
          " × " +
          settings.height_px +
          " px" +
          (ui.pose ? " · Temporary view" : "") +
          (highlighted ? " · " + highlighted : "");
        const common = JSON.stringify({ ...draft, views: undefined });
        for (const [i, item] of draft.views.entries()) {
          if (signal.aborted || !root.isConnected) break;
          const key = JSON.stringify(item);
          const cached = thumbnails.get(item.id);
          if (cached?.common === common && cached.key === key) {
            thumbs[i].src = cached.image;
            continue;
          }
          const config = { ...draft, ...item };
          const scale = Math.min(1, 180 / Math.max(config.width_px, config.height_px));
          const thumbnail = {
            ...item,
            width_px: Math.max(1, Math.round(config.width_px * scale)),
            height_px: Math.max(1, Math.round(config.height_px * scale)),
          };
          try {
            const response = await render(
              { detail: { ...draft, views: [thumbnail] }, view_id: item.id, render_role: "navigation" },
              signal,
            );
            if (signal.aborted || !root.isConnected) break;
            thumbnails.set(item.id, { common, key, image: response.image });
            thumbs[i].src = response.image;
          } catch (error) {
            thumbs[i].title = error.message;
          }
        }
      } catch (error) {
        if (!signal.aborted) {
          status.title = error.message;
          status.textContent = error.message.split("\n").filter(Boolean).at(-1);
        }
      }
    }, 175);
  }
  ui.highlight = (id) => {
    if (highlighted === id || !auto.checked) return;
    highlighted = id;
    refresh(true);
  };
  ui.changed = () => {
    if (auto.checked) refresh();
    else {
      invalidate();
      ui.stale = true;
      status.textContent = "Draft changed · Refresh to preview";
    }
  };
  // Restore the modal after the viewer mounts and before the next key event.
  if (ui.fullscreen) {
    queueMicrotask(() => {
      if (ui.fullscreen && root.isConnected) expand(true);
    });
  } else if (ui.focusViewer) requestAnimationFrame(() => stage.focus());
  ui.focusViewer = false;
  if (ui.lastImage) {
    image.src = ui.lastImage;
    image.hidden = false;
  }
  if (current()?.views?.length) filmstrip(current().views);
  if (!auto.checked && (ui.stale || tab.sourceNeedsParsing || pendingStructuredDraft(tab, "composition"))) {
    ui.changed();
  } else refresh();
  return root;
}
