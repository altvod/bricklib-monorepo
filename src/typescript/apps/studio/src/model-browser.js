import { loadJson, sendJson } from "./api.ts";
import { previewImageUrl, saveEditorWorkspace } from "./browser.js";
import { applyEditResult, applyRequestError } from "./editing.js";
import {
  assetFromRef,
  activeTab,
  brickGeometryPreviewColor,
  makeElement,
  nextSourceDraftSequence,
  setMainPanelMode,
} from "./foundation.js";
import { makeIconButton } from "./preview-controls.js";
import { showError } from "./shell.js";
import { state } from "./state.js";
import { makeSourceTab, cleanupClosedTab, syncTabDirty } from "./values.js";

const field = (name) => document.querySelector("#models-" + name);
const reference = (library, id) => ({
  owner: { type: "library", id: library },
  kind: "brick-geometry",
  id,
});
const collator = new Intl.Collator(undefined, {
  numeric: true,
  sensitivity: "base",
});
const thumbnails = new Map();
const queue = new Map();
const modelType = "application/x-bricklib-model";
let renderedKey,
  actions,
  libraries = [],
  observer,
  loading = 0,
  activeDrag,
  revision = 0;
export const libraryFor = (id) =>
  libraries.find((library) => library.id === id);
const selected = () => libraryFor(field("library").value);
const draftFor = (library, file) =>
  state.openTabs.find(
    (tab) =>
      tab.creation &&
      tab.asset.library_id === library &&
      tab.creation.filename === file,
  );

export function setupModels(editorActions) {
  actions = editorActions;
  observer = new IntersectionObserver((entries) => {
    for (const { target, isIntersecting } of entries) {
      if (isIntersecting && target.isConnected) queue.set(target, target.model);
      else queue.delete(target);
    }
    pump();
  });
  document.querySelector("#models-tab").onclick = () => {
    setMainPanelMode("models");
    renderModels();
  };
  document.querySelector("#refresh-models").onclick = () => {
    thumbnails.clear();
    loadModels().catch(showError);
  };
  field("library").onchange = () => chooseLibrary();
  for (const id of ["search", "directory", "status"])
    field(id).oninput = () => renderModels(true);
  const workspace = document.querySelector(".workspace");
  workspace.addEventListener("dragover", (event) => {
    if (activeDrag && event.target.closest(".empty-editor"))
      event.preventDefault();
  });
  workspace.addEventListener("drop", (event) => {
    if (!activeDrag || !event.target.closest(".empty-editor")) return;
    event.preventDefault();
    openModel(activeDrag, true).catch(showError);
  });
}

export async function loadModels() {
  const request = ++revision;
  try {
    const data = await loadJson("/api/libraries/models");
    if (request !== revision) return;
    renderedKey = null;
    libraries = data.libraries;
    for (const library of libraries) {
      library.models.sort((a, b) => collator.compare(a.filename, b.filename));
      for (const model of library.models) model.library = library.id;
    }
    const library = field("library");
    const previous = library.value;
    library.replaceChildren(
      ...libraries.map((item) => new Option(item.id, item.id)),
    );
    library.value =
      libraryFor(previous)?.id ||
      libraries.find((item) => item.directories.length)?.id ||
      libraries[0]?.id ||
      "";
    chooseLibrary(true);
  } catch (error) {
    field("count").textContent = error.message;
  }
}

function chooseLibrary(keep = false) {
  const directories = field("directory");
  const old = directories.value;
  const library = selected();
  directories.replaceChildren(new Option("All directories", ""));
  if (library) {
    for (const name of new Set(
      library.models.map((m) =>
        m.filename.slice(0, m.filename.lastIndexOf("/")),
      ),
    )) {
      if (name) directories.add(new Option(name, name));
    }
  }
  if (keep && [...directories.options].some((o) => o.value === old))
    directories.value = old;
  directories.hidden = directories.options.length < 3;
  renderModels(!keep);
}

function matches(model, status = field("status").value) {
  const directory = field("directory").value;
  if (directory && !model.filename.startsWith(directory + "/")) return false;
  const terms = [
    model.filename,
    draftFor(model.library, model.filename)?.asset.asset_id,
    model.suggestion,
    ...model.geometries.flatMap((g) => [g.id, ...g.tags]),
  ];
  if (
    !terms
      .join(" ")
      .toLowerCase()
      .includes(field("search").value.trim().toLowerCase())
  )
    return false;
  switch (status) {
    case "missing":
      return !model.geometries.length;
    case "defined":
      return model.geometries.length > 0;
    case "multiple":
      return model.geometries.length > 1;
    case "draft":
      return Boolean(draftFor(model.library, model.filename));
    case "issues":
      return Boolean(model.error);
    default:
      return true;
  }
}

export function renderModels(reset = false) {
  const library = selected();
  const grid = field("list");
  const current = activeTab();
  const key = JSON.stringify([
    revision,
    library?.id,
    field("search").value,
    field("status").value,
    field("directory").value,
    state.openTabs
      .filter((t) => t.creation)
      .map((t) => [t.creation.filename, t.asset.asset_id, t.asset.library_id]),
  ]);
  const isSelected = (model) =>
    current?.asset?.asset_type === "brick-geometry" &&
    current.asset.library_id === model.library &&
    (current.creation
      ? current.creation.filename === model.filename
      : model.geometries.some((g) => g.id === current.asset.asset_id));
  if (!reset && renderedKey === key) {
    for (const card of grid.querySelectorAll(".model-card"))
      card.classList.toggle("selected", isSelected(card.model));
    return;
  }
  renderedKey = key;
  const top = reset ? 0 : grid.scrollTop;
  observer.disconnect();
  queue.clear();
  grid.replaceChildren();
  if (!library?.directories.length) {
    field("count").textContent =
      "Configure model_directories for this library in project.yaml.";
    return;
  }
  const visible = library.models.filter((model) => matches(model));
  field("count").textContent =
    `${visible.length} of ${library.models.length} models · ${library.models.filter((m) => !m.geometries.length).length} missing`;
  for (const error of library.errors)
    grid.append(makeElement("p", { className: "model-issue", text: error }));
  if (!visible.length && !library.errors.length)
    grid.append(
      makeElement("p", {
        className: "model-empty",
        text: "No matching models.",
      }),
    );
  for (const model of visible) {
    const draft = draftFor(library.id, model.filename);
    const card = makeElement("div", { className: "model-card" });
    const count = model.geometries.length;
    const title =
      draft?.asset.asset_id || model.geometries[0]?.id || model.suggestion;
    const button = makeElement("button", { className: "model-open" });
    const label = draft
      ? "Draft"
      : count > 1
        ? `${count} geometries`
        : count
          ? "Defined"
          : "Missing";
    button.dataset.hint = [
      model.filename,
      ...model.geometries.map((g) => g.id),
      "Drag onto the Model field to assign.",
    ].join(" · ");
    button.setAttribute("aria-label", `${model.filename}, ${label}`);
    const image = makeElement("span", { className: "model-thumb" });
    image.model = model;
    const name = makeElement("strong", { text: title });
    const filename = makeElement("span", {
      className: "model-filename",
      text: model.filename.split("/").pop(),
    });
    const subtitle = makeElement("small", { text: label });
    button.append(image, name, filename, subtitle);
    card.append(button);
    card.classList.toggle("defined", count > 0);
    card.model = model;
    card.classList.toggle("selected", isSelected(model));
    if (count) {
      const plus = makeIconButton(
        draft ? "models" : "plus",
        draft ? "Resume new geometry" : "New geometry from model",
      );
      plus.onclick = () => openModel(model, true).catch(showError);
      card.append(plus);
    }
    button.draggable = true;
    button.ondragstart = (event) => {
      activeDrag = model;
      event.dataTransfer.effectAllowed = "copy";
      event.dataTransfer.setData(
        modelType,
        JSON.stringify({ library: library.id, filename: model.filename }),
      );
    };
    button.ondragend = () => {
      activeDrag = null;
    };
    button.onclick = () => openModel(model).catch(showError);
    grid.append(card);
    observer.observe(image);
  }
  grid.scrollTop = top;
}

// Thumbnails use untransformed identity drafts. Keep the queue shallow for active editors.
function pump() {
  while (loading < 2 && queue.size) {
    const [target, model] = queue.entries().next().value;
    queue.delete(target);
    if (!target.isConnected) continue;
    const key = JSON.stringify([
      model.library,
      model.filename,
      model.fingerprint,
      brickGeometryPreviewColor(),
    ]);
    if (thumbnails.has(key)) {
      showThumbnail(target, thumbnails.get(key));
      continue;
    }
    loading++;
    sendJson("/api/previews/asset/draft", {
      asset_ref: reference(model.library, model.suggestion),
      updated_content: model.content,
      preview_width: 128,
      preview_height: 112,
      preview_scale: 1,
      preview_color: brickGeometryPreviewColor(),
    })
      .then((result) => {
        if (!result.preview_url)
          throw new Error(result.message || "Preview unavailable");
        thumbnails.set(key, result.preview_url);
        showThumbnail(target, result.preview_url);
      })
      .catch((error) => {
        model.error = error.message;
        target.textContent = "Preview unavailable";
        target.parentElement?.classList.add("model-error");
        target.parentElement.dataset.hint =
          model.filename + " · " + error.message;
      })
      .finally(() => {
        loading--;
        pump();
      });
  }
}

function showThumbnail(target, url) {
  const image = document.createElement("img");
  image.alt = "";
  image.src = previewImageUrl(url);
  target.replaceChildren(image);
}

export function modelDropTarget(node, library, assign) {
  node.ondragover = (event) => {
    if (!activeDrag) return;
    const ok = activeDrag.library === library;
    if (ok) event.preventDefault();
    event.dataTransfer.dropEffect = ok ? "copy" : "none";
    node.classList.toggle("drag-over", ok);
    node.classList.toggle("drag-rejected", !ok);
  };
  node.ondragleave = () => node.classList.remove("drag-over", "drag-rejected");
  node.ondrop = (event) => {
    node.ondragleave();
    if (!activeDrag || activeDrag.library !== library) return;
    event.preventDefault();
    assign(activeDrag.filename);
  };
}

export function locateModel(tab, filename) {
  setMainPanelMode("models");
  field("library").value = tab.asset.library_id;
  const models = libraryFor(tab.asset.library_id)?.models || [];
  const model =
    models.find((m) => m.filename === filename) ||
    models.find((m) => m.geometries.some((g) => g.id === tab.asset.asset_id));
  field("search").value = model?.filename || filename;
  field("status").value = "all";
  chooseLibrary();
}

function activate(tab) {
  state.activeTabId = tab.tabId;
  actions.renderEditor();
  saveEditorWorkspace();
}

function suggested(model) {
  const used = new Set(libraryFor(model.library).reserved);
  for (const tab of state.openTabs)
    if (tab.creation) used.add(tab.asset.asset_id.toLowerCase());
  let candidate = model.suggestion;
  for (let i = 2; used.has(candidate.toLowerCase()); i++)
    candidate = model.suggestion + "-" + i;
  return candidate;
}

async function openModel(model, create = false, reuse = null) {
  const draft = draftFor(model.library, model.filename);
  if (
    draft &&
    (create || !model.geometries.length || field("status").value === "draft")
  )
    return activate(draft);
  if (!create && model.geometries.length) {
    if (model.geometries.length === 1)
      return actions.openAsset(
        assetFromRef(reference(model.library, model.geometries[0].id)),
      );
    const dialog = document.createElement("dialog");
    dialog.className = "model-chooser";
    dialog.append(makeElement("h3", { text: "Choose geometry" }));
    for (const geometry of model.geometries) {
      const option = makeElement("button", {
        className: "action-button",
        text: geometry.id,
      });
      option.onclick = () => {
        dialog.close();
        actions
          .openAsset(assetFromRef(reference(model.library, geometry.id)))
          .catch(showError);
      };
      dialog.append(option);
    }
    const cancel = makeIconButton("close-tab", "Cancel");
    cancel.onclick = () => dialog.close();
    dialog.append(cancel);
    dialog.onclose = () => dialog.remove();
    document.body.append(dialog);
    dialog.showModal();
    return;
  }
  const id = suggested(model);
  const parsed = await parse(model.library, model.content, id);
  if (draftFor(model.library, model.filename)) return;
  const tab = makeSourceTab({
    scope: "asset",
    tabId: "new:" + (crypto.randomUUID?.() || String(Date.now())),
    asset: assetFromRef(reference(model.library, id)),
  });
  tab.creation = {
    filename: model.filename,
    initial: parsed,
    project: state.project.id,
  };
  tab.originalContent = parsed.content;
  tab.companionState.bankOpen = reuse?.companionState.bankOpen;
  tab.companionState.editorPreviewAutoRefresh =
    reuse?.companionState.editorPreviewAutoRefresh || false;
  setParsed(tab, parsed);
  tab.companionState.editorPreviewDraft = { content: tab.content };
  if (reuse) state.openTabs.splice(state.openTabs.indexOf(reuse), 1, tab);
  else state.openTabs.push(tab);
  activate(tab);
  if (reuse)
    field("list")
      .querySelector(".selected")
      ?.scrollIntoView({ block: "nearest" });
}

export function restoreGeometryDraft(saved) {
  if (saved.creation.project !== state.project.id) return;
  const tab = makeSourceTab({
    scope: "asset",
    tabId: saved.tabId,
    asset: assetFromRef(saved.asset_ref),
    primaryView: saved.primary,
  });
  tab.creation = saved.creation;
  tab.originalContent = saved.creation.initial.content;
  setParsed(tab, {
    id: saved.asset_ref.id,
    content: saved.content,
    data: saved.data,
  });
  tab.geometryRaw = saved.raw;
  tab.companionState.editorPreviewDraft = { content: tab.content };
  state.openTabs.push(tab);
}

function parse(library, content, id) {
  return sendJson("/api/assets/geometry-draft", {
    library_id: library,
    content,
    new_id: id,
  });
}

function setParsed(tab, parsed) {
  if (tab.creation)
    tab.asset = assetFromRef(reference(tab.asset.library_id, parsed.id), {
      tags: parsed.data.tags || [],
    });
  tab.content = parsed.content;
  tab.details = { data: parsed.data };
  tab.status = tab.creation ? "New geometry" : "Source loaded.";
  tab.geometryRaw = false;
  if (tab.creation) {
    tab.capabilities = { tags: true };
    tab.creation.filename =
      parsed.data.authored_filename || parsed.data.filename;
    tab.idError = "";
  }
  syncTabDirty(tab);
  delete tab.companionState.brickGeometryDraft;
}

export async function readGeometrySource(tab) {
  const content = tab.content;
  const parsed = await parse(tab.asset.library_id, content);
  if (tab.content !== content)
    throw new Error("Source changed during validation.");
  if (!tab.creation && parsed.id !== tab.asset.asset_id)
    throw new Error("Use Metadata to rename the asset.");
  setParsed(tab, parsed);
  tab.tagDraft = parsed.data.tags || [];
}

export function changeDraftId(tab, id) {
  if (id === tab.asset.asset_id || tab.idError) return;
  const seq = nextSourceDraftSequence(tab);
  const snapshot = tab.companionState.editorPreviewDraft;
  const change = Promise.all([
    parse(tab.asset.library_id, tab.content, id),
    snapshot && snapshot.content !== tab.content
      ? parse(tab.asset.library_id, snapshot.content, id)
      : null,
  ])
    .then(([parsed, previous]) => {
      if (tab.sourceDraftSequence !== seq) return;
      if (snapshot === tab.companionState.editorPreviewDraft && snapshot)
        snapshot.content = (previous || parsed).content;
      setParsed(tab, parsed);
      actions.handleSourceEditorInput(tab);
      if (activeTab() === tab) {
        const title = document.querySelector(".editor-title span");
        if (title) title.textContent = parsed.id;
      }
      renderModels();
      actions.renderEditorTabsOnly();
      saveEditorWorkspace();
    })
    .catch((error) => {
      tab.idError = error.message;
      applyRequestError(tab, error, "Invalid ID");
      tab.primaryView = "diagnostics";
      actions.renderEditor();
    })
    .finally(() => {
      if (tab.idChange === change) tab.idChange = null;
    });
  tab.idChange = change;
}

export function revertGeometry(tab) {
  if (!window.confirm("Restore the initial geometry draft?")) return;
  nextSourceDraftSequence(tab);
  setParsed(tab, tab.creation.initial);
  tab.companionState.editorPreviewDraft = { content: tab.content };
  tab.tagDraft = [];
  tab.diagnostics = [];
  tab.primaryView = "editor";
  activate(tab);
}

export async function submitGeometry(tab, save, next = false) {
  if (tab.busy) return;
  tab.busy = true;
  try {
    if (
      activeTab() === tab &&
      document.activeElement?.matches(".geometry-id-input")
    ) {
      document.activeElement.blur();
    }
    await tab.idChange;
    await tab.tagChange;
    while (tab.pendingStructuredSourcePromise)
      await tab.pendingStructuredSourcePromise;
    if (tab.geometryRaw) await readGeometrySource(tab);
    if (tab.idError) throw new Error(tab.idError);
    if (
      state.openTabs.some(
        (other) =>
          other !== tab &&
          other.creation &&
          other.asset.asset_id.toLowerCase() ===
            tab.asset.asset_id.toLowerCase(),
      )
    ) {
      throw new Error("Another draft uses this geometry ID.");
    }
    const previous = tab.creation.filename;
    const owner = tab.asset.library_id;
    const sequence = selected()?.id === owner ? selected().models : [];
    const index = sequence.findIndex((m) => m.filename === previous);
    const following = (
      index < 0
        ? []
        : [...sequence.slice(index + 1), ...sequence.slice(0, index)]
    ).filter(
      (m) => matches(m) && !m.geometries.length && !draftFor(owner, m.filename),
    );
    tab.status = save ? "Saving..." : "Checking...";
    actions.renderEditor();
    const result = await sendJson(
      save ? "/api/assets/create" : "/api/assets/check-create",
      {
        asset_ref: tab.asset.asset_ref,
        initial_content: tab.content,
      },
    );
    applyEditResult(
      tab,
      result,
      result.can_save
        ? save
          ? "Saved."
          : "Ready to create."
        : "Creation blocked.",
      save ? "save" : "check",
    );
    if (!save || !result.can_save) {
      tab.primaryView = "diagnostics";
      return;
    }
    const asset = tab.asset;
    await actions.reloadProjectData();
    cleanupClosedTab(tab);
    if (next && following.length) {
      const remaining = new Map(
        libraryFor(owner)
          .models.filter((m) => !m.geometries.length)
          .map((m) => [m.filename, m]),
      );
      const target = following
        .map((f) => remaining.get(f.filename))
        .find(Boolean);
      if (target) return await openModel(target, true, tab);
    }
    state.openTabs.splice(state.openTabs.indexOf(tab), 1);
    await actions.openAsset(asset);
    if (tab.companionState.previewMode === "materializations" && activeTab()?.asset?.asset_id === asset.asset_id) {
      activeTab().companionState.previewMode = "materializations";
    }
  } catch (error) {
    applyRequestError(tab, error, "Geometry creation failed.");
    tab.primaryView = "diagnostics";
  } finally {
    tab.busy = false;
    actions.renderEditor();
    saveEditorWorkspace();
  }
}
