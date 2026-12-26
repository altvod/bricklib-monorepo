import { makeElement } from "../foundation.js";
import { makeActionButton } from "../preview-controls.js";

const profiles = [
  ["interactive", "Interactive"],
  ["realistic-draft", "Realistic Draft"],
  ["realistic", "Realistic"],
  ["realistic-high", "Realistic High"],
];

function download(url, filename) {
  const link = document.createElement("a");
  link.download = filename;
  link.href = url;
  link.click();
}

// A one-shot render has its own lifetime. It never writes to the editor's
// automatic preview, the selected pose, or the thumbnail queue.
async function runStill(request, profile, preview, all) {
  const controller = new AbortController();
  const dialog = makeElement("dialog", { className: "still-render-dialog" });
  const title = profiles.find(([id]) => id === profile)[1];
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
    const { url, filename } = await request(profile, all, controller.signal);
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
    dialog.append(image);
  } catch (error) {
    if (!dialog.open) return;
    const message = error.message?.split(/:\s*Traceback \(most recent call last\)/)[0];
    status.textContent = message?.includes("Realistic profiles require Blender")
      ? "Realistic rendering requires Blender 4.0 or later with Cycles on the render host. Choose Interactive for exports without Blender."
      : message || "Rendering failed.";
    status.setAttribute("role", "alert");
  } finally {
    progress.remove();
    close.textContent = "Close";
  }
}

export function stillActions(tab, request, multiple = false) {
  const state = tab.companionState;
  const select = makeElement("select");
  for (const [id, label] of profiles) select.add(new Option(label, id));
  select.value = state.exportRenderProfile || "interactive";
  const profile = makeElement("label", { className: "still-profile" });
  profile.append("Export profile", select);
  const button = (label, icon, run) => {
    const action = makeActionButton("compact", label, icon);
    action.type = "button";
    action.onclick = run;
    return action;
  };
  // Interactive remains the default for downloads. One-shot inspection
  // always uses Cycles, even before a realistic export profile is selected.
  const quality = () => select.value === "interactive" ? "realistic" : select.value;
  const preview = button("Render realistic", "camera-preset", () => runStill(request, quality(), true, false));
  const updateHint = () => {
    const name = profiles.find(([id]) => id === quality())[1];
    preview.dataset.hint = "Preview once with " + name + ". Refresh and Auto-refresh stay interactive.";
  };
  select.onchange = () => {
    state.exportRenderProfile = select.value;
    updateHint();
  };
  updateHint();
  const png = button("Download PNG", "download", () => runStill(request, select.value, false, false));
  const buttons = [preview, png];
  if (multiple) buttons.push(button("Export all views (ZIP)", "download", () => runStill(request, select.value, false, true)));
  return {
    preview, downloads: [profile, ...buttons.slice(1)],
    setAvailable(ready) {
      for (const action of buttons) action.disabled = !ready;
    },
  };
}
