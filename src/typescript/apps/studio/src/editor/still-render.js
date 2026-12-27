import { makeElement } from "../foundation.js";
import { makeActionButton } from "../preview-controls.js";

import { state } from "../state.js";


function download(url, filename) {
  const link = document.createElement("a");
  link.download = filename;
  link.href = url;
  link.click();
}

// A one-shot render has its own lifetime. It never writes to the editor's
// automatic preview, the selected pose, or the thumbnail queue.
export async function runStill(request, selection, title, preview, all) {
  const controller = new AbortController();
  const dialog = makeElement("dialog", { className: "still-render-dialog" });
  const heading = preview ? title + " preview" : "Export " + (all ? "ZIP" : "PNG") + " · " + title;
  dialog.setAttribute("aria-label", heading);
  const close = makeElement("button", { className: "action-button compact", text: "Cancel" });
  close.type = "button";
  close.onclick = () => dialog.close();
  const bar = makeElement("div", { className: "still-render-bar" });
  bar.append(makeElement("strong", { text: heading }), close);
  const status = makeElement("div", { className: "still-render-status" });
  status.setAttribute("role", "status");
  status.textContent = all ? "Rendering all views…" : "Rendering current view…";
  const progress = makeElement("progress");
  progress.setAttribute("aria-label", "Rendering");
  dialog.append(bar, status, progress);
  dialog.onclose = () => {
    controller.abort();
    dialog.remove();
  };
  dialog.addEventListener("keydown", (event) => event.stopPropagation());
  document.body.append(dialog);
  dialog.showModal();
  try {
    const { url, filename, viewer } = await request(selection, all, controller.signal);
    if (!dialog.open) return;
    if (!preview) {
      download(url, filename);
      dialog.close();
      return;
    }
    const image = makeElement("img");
    image.alt = title + " rendering of " + filename;
    image.src = url;
    await image.decode();
    if (!dialog.open) return;
    const save = makeActionButton("compact", "Download PNG", "download");
    save.type = "button";
    save.onclick = () => download(url, filename);
    close.before(save);
    status.textContent = image.naturalWidth + " × " + image.naturalHeight + " px";
    if (viewer) viewer(dialog, image, save);
    else dialog.append(image);
  } catch (error) {
    if (!dialog.open) return;
    const message = error.message?.split(/:\s*Traceback \(most recent call last\)/)[0];
    status.textContent = message || "Rendering failed.";
    status.setAttribute("role", "alert");
  } finally {
    progress.remove();
    close.textContent = "Close";
  }
}

function rendererRoles(context) {
  const config = state.project.studio;
  const get = key => config?.[context]?.[key] ?? config?.defaults?.[key];
  return {preview:get("preview_renderer_preset_id"), export:get("export_renderer_preset_id")};
}

export function exportRendererField(context, draft) {
  const field = makeElement("label", {className:"structured-field"});
  const select = makeElement("select", {className:"structured-input"});
  const project = state.project;
  const fallback = rendererRoles(context).export;
  const options = [undefined, ...project.renderer_presets.map(item => item.id)];
  for (const [index, value] of options.entries()) {
    const id = value ?? fallback;
    const preset = project.renderer_presets.find(item => item.id === id);
    const engine = project.render_engines.find(item => id ? item.id === preset?.engine : item.default);
    const option = new Option((index ? "" : "Default · ") + (id ?? engine?.name ?? "Built-in renderer"), String(index));
    if (engine && !engine.available) {
      option.disabled = true;
      option.text += " (unavailable)";
      option.title = engine.reason;
    }
    select.add(option);
  }
  select.selectedIndex = Math.max(0, options.indexOf(draft.rendererPresetId));
  select.onchange = () => { draft.rendererPresetId = options[select.selectedIndex]; };
  field.append(makeElement("span",{text:"Export renderer"}),select);
  return field;
}

export function stillActions(tab, request, currentScene) {
  const button = makeActionButton("compact still-trigger", "Render ▾", "camera-preset");
  button.type = "button";
  button.setAttribute("aria-label", "Render");
  const menu = makeElement("div", {className: "still-menu"});
  menu.popover = "auto";
  button.popoverTargetElement = menu;

  function populate() {
    const project = state.project;
    const roles = rendererRoles(tab.asset.asset_type.replaceAll("-", "_"));
    const label = makeElement("label", {text: "Renderer"});
    const select = makeElement("select", {className: "structured-input"});
    select.setAttribute("aria-label", "Renderer");
    label.append(select);
    const description = makeElement("p");
    const options = [];
    function add(group, title, id, selection) {
      const preset = project.renderer_presets.find(p => p.id === id);
      const engine = id ? project.render_engines.find(e => e.id === preset?.engine)
        : project.render_engines.find(e => e.default);
      const name = id || engine?.name || "Default";
      const text = title ? title + " · " + name : name;
      const key = id && !title ? "preset:" + id : selection.render_role;
      options.push({selection, engine, preset, text});
      group.append(new Option(text, key));
    }
    add(select, "Preview", roles.preview, {render_role: "preview"});
    add(select, "Export", roles.export, {render_role: "export"});
    if (project.renderer_presets.length) {
      const group = makeElement("optgroup");
      group.label = "Renderer presets";
      for (const preset of project.renderer_presets) {
        add(group, "", preset.id, {renderer_preset_id: preset.id});
      }
      select.append(group);
    }
    select.value = "export";
    if (select.selectedIndex < 0) select.value = "export";
    menu.replaceChildren(label, description);
    const scene = makeElement("select", {className:"structured-input"});
    if (tab.asset.asset_type === "materialized-brick") {
      const field = makeElement("label", {text:"Scene preset"});
      const fallback = project.studio?.materialized_brick?.scene_preset_id ?? project.default_scene_preset_id;
      scene.add(new Option("Default · " + fallback, ""));
      for (const id of project.scene_preset_ids) scene.add(new Option(id, id));
      field.append(scene);
      menu.append(field);
    }
    function action(text, icon, preview, all = false) {
      const item = makeActionButton("compact", text, icon);
      item.type = "button";
      item.onclick = () => {
        const choice = options[select.selectedIndex];
        menu.hidePopover();
        runStill(request, scene.value ? {...choice.selection, scene_preset_id:scene.value} : choice.selection, choice.text, preview, all);
      };
      menu.append(item);
    }
    action("Render once", "camera-preset", true);
    action("Download PNG", "download", false);
    if (currentScene) action("Export all views (ZIP)", "download", false, true);
    function describe() {
      const {engine, preset} = options[select.selectedIndex];
      const details = engine?.settings.filter(field =>
        field.key in (preset?.settings ?? {}) && (!field.enabled_by || preset.settings[field.enabled_by] !== false)
      ).slice(0, 2).map(field => {
        const value = preset.settings[field.key];
        return field.label + " " + (field.labels[field.choices.indexOf(value)] ?? value);
      });
      description.textContent = engine
        ? [engine.name, ...details, engine.reason].filter(Boolean).join(" · ")
        : "Preset unavailable";
    }
    select.onchange = describe;
    describe();
  }

  menu.onbeforetoggle = event => {
    if (event.newState === "open") populate();
  };
  menu.ontoggle = event => {
    if (event.newState !== "open") return;
    const rect = button.getBoundingClientRect();
    menu.style.left = Math.max(6, Math.min(rect.right - menu.offsetWidth, innerWidth - menu.offsetWidth - 6)) + "px";
    menu.style.top = Math.max(6, Math.min(rect.bottom + 5, innerHeight - menu.offsetHeight - 6)) + "px";
  };
  return {button, menu, setAvailable(ready) { button.disabled = !ready; }};
}
