import { exportRendererField } from "./still-render.js";
import { startOperation } from "../drafts.js";
import { downloadOperationArtifact, operationIsActive, subscribeOperation, trackOperation } from "../operations.js";
import { showError } from "../shell.js";
import { exportComposition } from "./composition.js";
import { createIcon } from "../icons.ts";
import { createViewControls } from "../view-controls.js";
import { previewViewControlsEnabled } from "../preview.js";
import { sendJson } from "../api.ts";
import { saveEditorWorkspace } from "../browser.js";
import { tabRequestPayload, tabSourceReady } from "../editing.js";
import { nextSourceDraftSequence } from "../foundation.js";
import { bamsPreviewManualStyleId } from "../preview-controls.js";
import { syncTabDirty } from "../values.js";
import { ManualViewport } from "./manual-viewport.js";

const editors = new WeakMap();
const unlimitedTabs = new WeakSet();
const actionHints = {
  Undo: "Undo the last confirmed visual edit.",
  Redo: "Reapply the last undone visual edit.",
  Rename: "Apply the name in the Step field.",
  Switch: "Choose another subassembly to work on.",
  Repeat: "Create additional copies of a subassembly.",
  More: "Insert a step, allocate a brick, add a tag or check the buffer.",
  "End step": "Start the next action in a new step.",
  Deselect: "Clear this selection and keep the current action.",
  "Add matching pairs": "Suggest other matching ports for this orientation.",
  "Remove pair": "Remove this secondary connection from the proposal.",
};
const el = (tag, cls = "", text = "") => {
  const node = document.createElement(tag);
  node.className = cls;
  node.textContent = text;
  return node;
};
function button(text, fn, disabled = false, cls = "", title = "") {
  const node = el("button", "action-button " + cls, text);
  node.type = "button";
  node.disabled = !!disabled;
  node.dataset.hint = title || actionHints[text] || text;
  node.onclick = fn;
  return node;
}
function field(label, value, change, type = "text") {
  const row = el("label", "me-field", label);
  const input = el("input");
  input.type = type;
  input.value = value;
  input.oninput = () => change(input.value);
  row.append(input);
  return row;
}
function select(label, entries, value, change) {
  const node = el("select");
  node.setAttribute("aria-label", label);
  entries.forEach(([key, text]) => node.add(new Option(text, key)));
  node.value = value;
  node.onchange = () => change(node.value);
  return node;
}
function nextName(base, names) {
  let name = base;
  for (let i = 2; names.includes(name); i++) name = base + "_" + i;
  return name;
}
export function visitManualStep(tab, index) {
  const editor = editors.get(tab);
  if (editor?.context?.steps[index] && !editor.busy) editor.open(index);
}
export function manualEditor(tab, callbacks) {
  if (!tabSourceReady(tab)) return el("div", "status-line", "Loading manual…");
  let editor = editors.get(tab);
  if (!editor || editor.content !== tab.content || editor.style !== bamsPreviewManualStyleId(tab)) {
    editor?.stop();
    editor = new Editor(tab, callbacks);
    editors.set(tab, editor);
    editor.open();
  } else {
    editor.draw();
  }
  return editor.root;
}

class Editor {
  constructor(tab, callbacks) {
    this.tab = tab;
    this.content = tab.content;
    this.style = bamsPreviewManualStyleId(tab);
    this.callbacks = callbacks;
    this.root = el("section", "manual-editor");
    this.viewport = new ManualViewport();
    this.undo = [];
    this.redo = [];
    this.root.onkeydown = (e) => {
      if (e.key === "Escape" && this.page) {
        e.preventDefault();
        if (e.repeat) return;
        if (this.canDeselect) this.deselect();
        else this.cancel();
        return;
      }
      if (
        e.key === "Enter" &&
        this.page &&
        !this.confirm?.disabled &&
        !e.target.matches("button,textarea,select") &&
        this.confirm?.isConnected
      ) {
        e.preventDefault();
        this.confirm.click();
      }
      if (e.target.matches("input,textarea,select")) return;
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "z") {
        e.preventDefault();
        this.history(e.shiftKey);
      }
      if (e.target.matches(".me-tile") && e.key.startsWith("Arrow")) {
        e.preventDefault();
        const grid = e.target.parentNode;
        const list = [...grid.querySelectorAll("button:not(:disabled):not([hidden])")];
        const cols = getComputedStyle(grid).gridTemplateColumns.split(" ").length;
        const offset = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -cols, ArrowDown: cols }[e.key];
        list[list.indexOf(e.target) + offset]?.focus();
      }
    };
  }
  stop() {
    this.controller?.abort();
    this.viewport.stop();
    clearTimeout(this.timer);
  }
  data() {
    return {
      ...tabRequestPayload(this.tab),
      manual_style_id: this.style || null,
      index: this.context?.index,
      insert: this.context?.insert,
    };
  }
  async request(payload, success) {
    this.controller?.abort();
    const controller = (this.controller = new AbortController());
    const current = () => !controller.signal.aborted && this.tab.content === this.content;
    this.busy = true;
    this.message = "";
    this.draw();
    try {
      const result = await sendJson(
        "/api/manuals/edit",
        { ignore_set_quantities: unlimitedTabs.has(this.tab), ...payload },
        controller.signal,
      );
      if (!current()) return;
      this.busy = false;
      success(result);
    } catch (e) {
      if (!current()) return;
      this.busy = false;
      this.message = e.message;
      this.draw();
    }
  }
  open(index, insert = false, continueAll = false) {
    this.stop();
    this.resetWizard();
    this.request({ ...this.data(), index, insert }, (context) => {
      this.setContext(context);
      this.start = this.snapshot();
      if (continueAll && context.can_continue_all) return this.begin("continue-all");
      this.draw();
    });
  }
  setContext(c) {
    this.context = c;
    this.viewport.cache.clear();
    this.step = c.name || c.suggestion;
    this.group = c.groups.find((g) => g.id === this.group)?.id || c.bricks.find((b) => b.group)?.group;
  }
  snapshot() {
    return { text: this.content, context: this.context, group: this.group };
  }
  restore(snapshot) {
    this.stop();
    this.busy = false;
    this.resetWizard();
    this.group = snapshot.group;
    this.setContext(snapshot.context);
    const tab = this.tab;
    nextSourceDraftSequence(tab);
    this.content = tab.content = snapshot.text;
    syncTabDirty(tab);
    tab.status = "Manual draft updated.";
    this.callbacks.handleSourceEditorInput(tab);
    this.callbacks.renderEditor();
    saveEditorWorkspace();
  }
  history(redo) {
    const from = redo ? this.redo : this.undo;
    if (!from.length || this.busy || this.tab.busy) return;
    (redo ? this.undo : this.redo).push({ ...this.snapshot(), start: this.start });
    const snapshot = from.pop();
    this.start = snapshot.start;
    this.restore(snapshot);
  }
  commit(result = this.preview) {
    if (!result || this.busy || this.tab.busy || this.tab.content !== this.content) return;
    this.undo.push({ ...this.snapshot(), start: this.start });
    this.redo = [];
    const context = { ...result };
    delete context.updated_content;
    const group = this.action?.type === "new" ? context.groups.at(-1)?.id : this.group;
    this.restore({ text: result.updated_content, context, group });
  }
  change(action) {
    this.request({ ...this.data(), action }, (r) => this.commit(r));
  }
  resetWizard() {
    this.page = "";
    this.path = [];
    this.action = {};
    this.preview = null;
    this.options = null;
    this.inventoryList = null;
    this.usage = null;
    this.pairPicker = null;
    this.focusPair = null;
    this.message = "";
    this.selection = null;
    this.query = "";
    this.sort = "Suggested";
    this.scroll = 0;
  }
  cancel() {
    this.stop();
    this.busy = false;
    this.resetWizard();
    this.draw();
  }
  go(page, selection = null) {
    this.path.push({
      page: this.page,
      selection: this.selection,
      action: structuredClone(this.action),
      scroll: this.body?.scrollTop || 0,
      query: this.query,
    });
    this.page = page;
    this.selection = selection;
    this.query = "";
    if (page === "Inventory") this.prepareInventory();
    this.scroll = 0;
    this.message = "";
    this.draw();
  }
  back() {
    this.pairPicker = this.focusPair = null;
    this.stop();
    this.busy = false;
    this.preview = null;
    const last = this.path.pop();
    if (!last?.page) return this.cancel();
    Object.assign(this, last);
    this.draw();
  }
  candidate(message = "") {
    if (this.pairPicker) this.focusPair = this.pairPicker = null;
    this.stop();
    this.preview = null;
    this.request({ ...this.data(), action: { ...this.action, step: this.step } }, (r) => {
      this.preview = r;
      this.message = message;
      this.draw();
    });
  }
  adjust() {
    this.busy = true;
    this.go("Review");
    this.candidate();
  }
  update() {
    if (this.pairPicker) this.focusPair = this.pairPicker = null;
    this.preview = null;
    this.controller?.abort();
    clearTimeout(this.timer);
    this.confirm.disabled = true;
    this.timer = setTimeout(() => this.candidate(), 350);
  }
  brickChoices(base) {
    const group = base ? this.group : this.movingGroup;
    return this.context.bricks.filter((b) =>
      b.group === group && (base || this.options.instances.some((i) => i.id === b.id)),
    );
  }
  selectBrick(base, picked) {
    const first = picked ?? this.brickChoices(base).find((b) => b.ref && b.ports.length)?.id;
    this.go(base ? "Base brick" : "Moving brick", first);
  }
  begin(type, picked) {
    this.resetWizard();
    const names = this.context.names;
    this.action = { type, group: this.group };
    if (type === "connect") return this.selectBrick(true, picked);
    if (type === "switch") return this.go("Switch");
    if (type === "new" || type === "allocate") {
      this.action.name = nextName("assembly", names);
      return this.loadChoices();
    }
    if (type === "repeat") Object.assign(this.action, { count: 1, name: nextName("copies", names) });
    if (type === "rotate") Object.assign(this.action, { axis: [0, 0, 1], angle: 90 });
    if (type === "tag") this.action.name = "important";
    this.adjust();
  }
  setUnlimited(enabled) {
    const apply = () => {
      if (enabled) unlimitedTabs.add(this.tab);
      else unlimitedTabs.delete(this.tab);
      this.draw();
    };
    if (this.page !== "Inventory") return apply();
    this.request({ ...this.choiceRequest(), ignore_set_quantities: enabled }, (options) => {
      this.options = options;
      this.prepareInventory();
      apply();
    });
  }
  choiceRequest() {
    return { ...this.data(), choices: true, base: this.action.base, port: this.action.port };
  }
  loadChoices() {
    this.request(this.choiceRequest(), (r) => {
      this.options = r;
      const onlyGroups = !r.items.length && r.instances.length && r.instances.every((v) => v.group);
      this.go(onlyGroups ? "Subassembly" : "Inventory");
    });
  }
  useInventoryItem(item) {
    if (!item || this.busy || this.tab.busy) return;
    this.selection = item;
    this.moving(item, this.options.items.includes(item));
  }
  moving(item, fromCatalog) {
    const a = this.action;
    delete a.moving;
    delete a.asset;
    if (fromCatalog) {
      a.asset = item.id;
      a.brick_name = nextName("brick", this.context.names);
    } else a.moving = item.id;
    if (a.type === "new" || a.type === "allocate") return this.adjust();
    this.go("Moving port", item.suggested_port ?? item.ports[0]?.name);
  }
  position(info) {
    const a = this.action;
    a.moving_port = info.name;
    a.rotation = 0;
    a.enact = this.context.connection_mode === "enact";
    delete a.motion;
    delete a.extra;
    delete a.name;
    this.adjust();
  }
  currentItem() {
    const a = this.action;
    return a.asset
      ? this.options.items.find((i) => i.id === a.asset)
      : this.options.instances.find((i) => i.id === a.moving);
  }
  accept() {
    const a = this.action;
    const id = this.selection;
    switch (this.page) {
      case "Base brick": {
        const ports = this.context.bricks.find((b) => b.id === id).ports;
        this.action = { type: "connect", group: this.group, base: id };
        return this.go("Base port", ports[0]);
      }
      case "Base port":
        this.action = { type: "connect", group: this.group, base: a.base, port: id };
        return this.loadChoices();
      case "Inventory":
        return this.useInventoryItem(this.selection);
      case "Moving brick":
        return this.moving(
          this.options.instances.find((b) => b.id === id),
          false,
        );
      case "Moving port":
        return this.position(this.currentItem().ports.find((p) => p.name === id));
      case "Review":
        return this.commit();
    }
  }
  draw() {
    const c = this.context;
    this.viewport.stop();
    const root = this.root;
    const inputs = [...root.querySelectorAll("input")];
    const focused = inputs.indexOf(document.activeElement);
    const caret = inputs[focused]?.selectionStart;
    const hadFocus = root.contains(document.activeElement);
    const restoreViewportFocus = root.querySelector(".me-image") === document.activeElement;
    root.replaceChildren();
    if (!c) {
      root.append(
        el("p", "status-line", this.busy ? "Preparing assembly…" : this.message),
        button("Open Source", () => this.source()),
      );
      return;
    }
    const blocked = this.busy || this.tab.busy;
    this.tiles = new Map();
    const stage = el("div", "me-stage preview-fit");
    const viewport = el("div", "me-image preview-frame");
    const camera = el("div", "me-row me-camera");
    const v = this.viewport;
    if (c.groups.length)
      camera.append(
        select(
          "Current subassembly",
          c.groups.map((g) => [g.id, g.ref || g.id]),
          this.group,
          (id) => {
            this.group = id;
            this.cancel();
          },
        ),
      );
    stage.append(viewport, camera);
    const view = this.scene();
    if (view) {
      const controls = createViewControls({
        view: v,
        keyboardTarget: viewport,
        onChange: ({ yaw, pitch }) => {
          Object.assign(v, { yaw, pitch });
          this.draw();
        },
        onReset: () => {
          v.reset();
          this.draw();
        },
        actions: [
          {
            icon: "isolate",
            key: "i",
            label: "Isolate selected brick",
            active: v.isolate,
            disabled: !view.group || !view.focus,
            onClick: () => {
              v.isolate = !v.isolate;
              this.draw();
            },
          },
          {
            icon: "x-ray",
            key: "x",
            label: "X-ray",
            active: v.xray,
            disabled: !view.group && !view.ports?.length,
            onClick: () => {
              v.xray = !v.xray;
              this.draw();
            },
          },
        ],
      });
      if (previewViewControlsEnabled()) stage.append(controls);
      viewport.tabIndex = 0;
      viewport.setAttribute("aria-label", "Assembly view. Arrow keys rotate, Home resets, I isolates, X toggles X-ray.");
    }
    const divider = el("div", "me-divider");
    divider.onpointerdown = (e) => divider.setPointerCapture(e.pointerId);
    divider.onpointermove = (e) => {
      if (divider.hasPointerCapture(e.pointerId))
        root.style.setProperty(
          "--scene-height",
          Math.min(
            76,
            Math.max(28, (100 * (e.clientY - root.getBoundingClientRect().top)) / root.clientHeight),
          ) + "%",
        );
    };
    const header = el("div", "me-row me-header");
    const entries = c.steps.map((name, i) => [i, i + 1 + " · " + name]);
    entries.push(["end", "+ At end"]);
    if (c.insert && c.index < c.steps.length) entries.unshift(["insert", "Before " + c.steps[c.index]]);
    header.append(
      select(
        "Step",
        entries,
        c.insert ? (c.index < c.steps.length ? "insert" : "end") : c.index,
        (id) => {
          if (id !== "insert") this.open(id === "end" ? c.steps.length : Number(id));
        },
      ),
    );
    const title = field("Step", this.step, (value) => {
      this.step = value;
      if (this.page === "Review") this.update();
    });
    title.querySelector("input").disabled = !!this.page && !c.insert;
    header.append(title);
    if (!c.insert)
      header.append(
        button("Rename", () => this.change({ type: "rename", name: this.step }), blocked || this.page),
      );
    header.append(
      button("Compile manual", () => compileManual(this.data()), blocked || this.page),
      button("Export as composition", () => exportComposition(this.tab, this.data(), this.callbacks), blocked || this.page),
      button("Undo", () => this.history(false), blocked || !this.undo.length),
      button("Redo", () => this.history(true), blocked || !this.redo.length),
    );
    if (c.set_id) {
      const label = el("label", "me-limit");
      const toggle = el("input");
      toggle.type = "checkbox";
      toggle.checked = unlimitedTabs.has(this.tab);
      toggle.disabled = blocked || (!!this.page && this.page !== "Inventory");
      label.dataset.hint = "Allow extra copies of bricks in this set for this tab.";
      toggle.onchange = () => this.setUnlimited(toggle.checked);
      label.append(toggle, "Ignore set quantities");
      header.append(
        label,
        button("Usage", () => this.showUsage(), blocked || this.page, "", "Count bricks across all steps"),
      );
    }
    const bar = el("div", "me-row me-bar");
    const body = (this.body = el("div", "me-body"));
    body.tabIndex = -1;
    const note = el("div", "me-note", this.message);
    root.append(stage, divider, header, bar, note, body);
    if (restoreViewportFocus) viewport.focus({ preventScroll: true });
    this.allowed = null;
    this.confirm = null;
    if (!this.page) this.home(bar, body, blocked);
    else {
      bar.append(
        button("← Back", () => this.back()),
        el("strong", "", this.page),
      );
      if (this.selecting || this.focusPair) {
        bar.append(button("Deselect", () => this.deselect(), blocked || !this.canDeselect));
        body.onclick = (event) => {
          if (event.target === body || event.target.classList.contains("me-grid")) this.deselect();
        };
      }
      bar.append(button("Cancel", () => this.cancel()));
      if (this.selecting || this.page === "Review") {
        this.confirm = button(
          "Confirm",
          () => this.accept(),
          blocked || (this.page === "Review" ? !this.preview || !!this.pairPicker : !this.selection),
          "save",
        );
        bar.append(this.confirm);
      }
      this.wizard(body);
    }
    if (this.busy) bar.insertBefore(el("span", "status-line", "Checking…"), this.confirm);
    if (focused >= 0) {
      const input = root.querySelectorAll("input")[focused];
      input?.focus({ preventScroll: true });
      if (input && caret != null && ["text", "search"].includes(input.type)) input.setSelectionRange(caret, caret);
    }
    // Retain keyboard control after replacing a focused tile or wizard button.
    if (hadFocus && !root.contains(document.activeElement)) body.focus({ preventScroll: true });
    body.scrollTop = this.scroll;
    if (this.busy) {
      if (v.last) {
        const img = new Image();
        img.src = v.last;
        viewport.append(img);
      }
      return;
    }
    const draft = this.preview
      ? {
          ...this.data(),
          updated_content: this.preview.updated_content,
          index: this.preview.index,
          insert: false,
        }
      : this.data();
    const pick = (type, id) => {
      if (this.busy) return;
      if (type === "background") return this.deselect();
      if (!this.page && !c.continuation && type === "brick") {
        const brick = c.bricks.find((b) => b.id === id);
        if (brick?.ref && brick.ports.length) this.begin("connect", id);
      } else if (this.selecting && (type === "port") === this.page.endsWith("port") && this.allowed?.has(id))
        this.choose(id);
    };
    v.show(viewport, draft, view, this.tiles, pick, (e) => {
      note.textContent = e.message;
    });
  }
  scene() {
    const a = this.action;
    const v = this.viewport;
    const page = this.page;
    if (page === "Inventory" && this.selection) {
      return this.options.items.includes(this.selection)
        ? { asset: this.selection.id }
        : { focus: this.selection.id, isolate: true };
    }
    const result = this.preview || this.context;
    let group = this.group;
    let focus,
      ports = [],
      port;
    if (page === "Moving brick" || page === "Moving port") group = this.movingGroup;
    if (page.endsWith("brick")) focus = this.selection;
    else if (page === "Base port") {
      focus = a.base;
      ports = this.context.bricks.find((b) => b.id === a.base).ports;
      port = this.selection;
    } else if (page === "Moving port") {
      focus = a.moving;
      ports = this.currentItem().ports.map((p) => p.name);
      port = this.selection;
      if (a.asset) return { asset: a.asset, ports, port, pick: true, xray: v.xray };
      if (!this.context.bricks.find((b) => b.id === focus)?.group)
        return { focus, isolate: true, ports, port, pick: true, xray: v.xray };
    } else if (page === "Review" && this.preview) {
      if (a.type === "new") group = result.groups.at(-1)?.id;
      if (a.type === "allocate") return { asset: a.asset };
      if (a.type === "continue-all") group = this.context.pending[0]?.group;
      if (a.type === "continue") group = this.context.pending.find((m) => m.id === a.motion)?.group;
    } else focus = a.base;
    if (!group) return null;
    const pair = this.preview && this.focusPair;
    return {
      group,
      focus,
      ports,
      port,
      approach: a.enact && !!this.preview && !pair,
      pick: !page || (this.selecting && page !== "Inventory") || !!pair,
      isolate: v.isolate && !!focus,
      xray: v.xray,
      highlight: pair ? [pair.base, pair.moving] : this.preview ? result.new : [],
      pairPorts: pair ? { [pair.base]: pair.port, [pair.moving]: pair.moving_port } : undefined,
    };
  }
  source() {
    this.stop();
    this.tab.primaryView = "source";
    this.callbacks.renderEditor();
  }
  home(bar, body, blocked) {
    const c = this.context;
    const group = c.groups.find((g) => g.id === this.group);
    const locked = !group?.ref || group.locked || !c.can_rotate_or_repeat;
    const due = c.pending.filter((motion) => motion.due);
    const connect = group && c.bricks.some((b) => b.group === group.id);
    bar.append(
      button(
        "Connect",
        () => this.begin("connect"),
        blocked || !connect || c.continuation,
        "",
        c.continuation ? "End the continuation step before connecting" : connect ? "Connect a brick or subassembly" : "Start a subassembly first",
      ),
      button(
        "Rotate",
        () => this.begin("rotate"),
        blocked || locked,
        "",
        "Rotate a named, stationary subassembly",
      ),
      button("Switch", () => this.begin("switch"), blocked || c.groups.length < 2),
      button("New", () => this.begin("new"), blocked || c.continuation, "", "Start a subassembly"),
      button("Repeat", () => this.begin("repeat"), blocked || locked),
      button("More", () => this.go("More"), blocked),
      button(
        "End step",
        () => this.open(c.index + 1, true),
        blocked || c.insert || !c.statements.length || due.length > 0,
        "save",
      ),
      button(
        "Clear step",
        () => {
          this.undo.push({ ...this.snapshot(), start: this.start });
          this.redo = [];
          this.restore(this.start);
        },
        blocked || this.start?.text === this.content,
        "danger",
        "Restore the step as opened",
      ),
    );
    if (c.sequencing_error) body.append(el("p", "error-line", c.sequencing_error));
    if (c.pending.length) {
      const header = el("div", "me-row me-motion");
      header.append(el("strong", "", "Pending enactments · " + c.pending.length));
      if (due.length) {
        header.append(button("Continue all enactments", () => this.begin("continue-all"),
          blocked || !c.can_continue_all, "save", c.can_continue_all
            ? "Continue every pending enactment by one stage"
            : "Continue the remaining named enactments individually"));
      } else if (c.index === c.steps.length - 1 && !c.insert) {
        header.append(button("End step & continue all", () => this.open(c.index + 1, true, true),
          blocked, "", "Review the next step before confirming"));
      }
      body.append(header);
      for (const motion of c.pending) {
        const row = el("div", "me-row me-motion",
          (motion.ref || motion.moving) + " · " + motion.remaining +
          (motion.remaining === 1 ? " stage left" : " stages left"));
        if (motion.due && motion.ref)
          row.append(button("Continue", () => {
            this.action = { type: "continue", motion: motion.id, count: 1 };
            this.adjust();
          }, blocked || (motion.remaining > 1 && due.some((other) => !other.ref)),
          "", "Continue this named enactment"));
        body.append(row);
      }
    }
    if (!c.statements.length)
      body.append(
        el(
          "p",
          "status-line",
          c.groups.length ? "Choose an action to build this step." : "Choose a first brick using New.",
        ),
      );
    c.statements.forEach((s, i) => {
      const row = el("div", "me-row me-statement");
      const label = el("span", "me-description", s.label || s.text);
      label.title = s.text;
      row.append(
        label,
        button(
          "Edit",
          () => {
            this.replacement = null;
            this.statement = i;
            this.go("Edit statement");
          },
          blocked,
        ),
        button("Remove", () => this.change({ type: "remove", statement: i }), blocked),
      );
      body.append(row);
    });
  }
  get selecting() {
    return ["Base brick", "Base port", "Inventory", "Moving brick", "Moving port"].includes(this.page);
  }
  get canDeselect() {
    return this.selecting ? !!this.selection : this.page === "Review" && !!this.focusPair;
  }
  deselect() {
    if (!this.canDeselect || this.busy || this.tab.busy) return;
    if (this.page.endsWith("brick")) this.viewport.isolate = false;
    this.selection = null;
    this.focusPair = null;
    this.scroll = this.body.scrollTop;
    this.draw();
    this.body.focus({ preventScroll: true });
  }
  choose(id) {
    if (this.busy) return;
    if (id === this.selection) return this.deselect();
    this.selection = id;
    this.scroll = this.body.scrollTop;
    this.draw();
    const selected = this.body.querySelector(".chosen");
    selected?.focus({ preventScroll: true });
  }
  tile(grid, label, view, fn, selected = false, title = "", disabled = false) {
    const tile = button("", fn, disabled, "me-tile" + (selected ? " chosen" : ""), title || label);
    const img = new Image();
    img.alt = "";
    this.tiles.set(img, view);
    tile.append(img, el("span", "", label));
    grid.append(tile);
    return tile;
  }
  wizard(body) {
    const c = this.context,
      a = this.action,
      page = this.page;
    const grid = el("div", "me-grid");
    this.allowed = new Set();
    if (a.base && page !== "Base brick") {
      const summary = el("div", "me-row me-summary");
      for (const [id, asset, port] of [
        [a.base, null, a.port],
        [a.moving, a.asset, a.moving_port],
      ]) {
        if (!id && !asset) continue;
        const img = new Image();
        this.tiles.set(img, asset ? { asset } : { focus: id, isolate: true });
        summary.append(
          img,
          el(
            "span",
            "",
            (asset?.split(".").at(-1) || c.bricks.find((b) => b.id === id)?.ref) +
              (port ? " · " + port : ""),
          ),
        );
      }
      body.append(summary);
    }
    if (page === "Usage") return this.usageTable(body);
    if (page === "More") {
      body.append(
        button("Allocate", () => this.begin("allocate"), c.continuation),
        button("Add tag", () => this.begin("tag")),
        button("Check buffer empty", () => this.begin("exhausted")),
        button("Insert before", () => this.open(c.index, true), c.insert),
        button("Open Source", () => this.source()),
      );
      return;
    }
    if (page === "Edit statement") {
      const s = c.statements[this.statement];
      if (s.controls.length) {
        const controls = el("div", "me-row");
        const values = s.controls.map(([label, value]) => field(label, value, () => {}));
        controls.append(
          ...values,
          button(
            "Apply fields",
            () =>
              this.change({
                type: "adjust",
                statement: this.statement,
                values: values.map((node) => node.querySelector("input").value),
              }),
            this.busy,
          ),
        );
        body.append(controls);
      }
      const input = el("textarea", "me-code");
      input.value = this.replacement ?? s.text;
      input.oninput = () => (this.replacement = input.value);
      body.append(
        input,
        button(
          "Apply edit",
          () => this.change({ type: "edit", statement: this.statement, statement_text: input.value }),
          this.busy,
        ),
      );
      if (s.target) {
        const f = field("Name", s.target, () => {});
        body.append(
          f,
          button(
            "Rename binding",
            () =>
              this.change({
                type: "rename-local",
                statement: this.statement,
                name: f.querySelector("input").value,
              }),
            this.busy,
          ),
        );
      }
      body.append(button("Open Source", () => this.source()));
      return;
    }
    if (page === "Review") return this.review(body);
    if (page === "Inventory") return this.inventory(body);
    body.append(grid);
    if (page === "Base brick" || page === "Moving brick") {
      const search = field(
        "Find",
        this.query,
        (value) => {
          this.query = value;
          for (const node of grid.children)
            node.hidden = !node.dataset.search.includes(value.toLowerCase());
        },
        "search",
      );
      body.insertBefore(search, grid);
    }
    if (page === "Subassembly" || page === "Switch") {
      for (const g of c.groups.filter((g) => g.id !== this.group)) {
        if (page === "Subassembly" && !this.options.instances.some((i) => i.group === g.id)) continue;
        this.tile(
          grid,
          (g.ref || g.id) + " · " + c.bricks.filter((b) => b.group === g.id).length,
          { group: g.id },
          () => {
            if (page === "Switch") {
              this.group = g.id;
              this.cancel();
            } else {
              this.movingGroup = g.id;
              this.selectBrick(false);
            }
          },
        );
      }
    } else if (page.endsWith("brick")) {
      const base = page === "Base brick";
      for (const b of this.brickChoices(base)) {
        const enabled = b.ref && b.ports.length;
        if (enabled) this.allowed.add(b.id);
        this.tile(
          grid,
          b.ref || b.id,
          { focus: b.id, isolate: true },
          () => this.choose(b.id),
          this.selection === b.id,
          !b.ref
            ? "No accessible binding. Name this brick in Source."
            : b.asset + " · " + b.ports.length + " free ports",
          !enabled,
        );
        grid.lastChild.dataset.search = [b.id, b.ref, b.asset].join(" ").toLowerCase();
        grid.lastChild.hidden = !grid.lastChild.dataset.search.includes(this.query.toLowerCase());
      }
      if (base && !this.allowed.size) {
        const locked = c.groups.find((g) => g.id === this.group)?.locked;
        const message = locked
          ? "Finish the pending motion before connecting to this subassembly."
          : "No placed brick with a free port is available. Switch subassemblies or start a new one.";
        body.insertBefore(el("p", "status-line", message), grid);
      }
    } else {
      const base = page === "Base port";
      const names = base
        ? c.bricks.find((b) => b.id === a.base).ports
        : this.currentItem().ports.map((p) => p.name);
      for (const port of names) {
        this.allowed.add(port);
        this.tile(
          grid,
          port,
          {
            focus: base ? a.base : a.moving,
            asset: base ? null : a.asset,
            isolate: true,
            port,
            ports: [port],
            xray: this.viewport.xray,
          },
          () => this.choose(port),
          port === this.selection,
        );
      }
    }
  }
  showUsage() {
    this.request({ ...this.data(), usage: true }, ({ usage }) => {
      this.usage = usage;
      this.go("Usage");
    });
  }
  usageTable(body) {
    const table = el("table", "me-usage");
    table.createCaption().textContent = "All steps, including repeated copies and bricks still in the buffer";
    const header = table.createTHead().insertRow();
    for (const name of ["Brick", "Used", "In set", "Additional needed"])
      header.append(el("th", "", name));
    const rows = table.createTBody();
    for (const item of this.usage) {
      const row = rows.insertRow();
      const extra = Math.max(0, item.uses - item.count);
      if (extra) row.className = "me-over";
      row.title = item.id;
      row.append(el("th", "", item.syntax.slice(1)));
      for (const value of [item.uses, item.count, extra]) row.insertCell().textContent = value;
    }
    body.append(table);
  }
  prepareInventory() {
    const query = this.query.toLowerCase();
    const buffered = this.action.type === "allocate" ? [] : this.options.instances.filter(
      (b) => !b.group && b.id.toLowerCase().includes(query),
    );
    const items = this.options.items.filter((item) =>
      [item.id, item.syntax, ...item.tags, ...Object.values(item.parts)]
        .join(" ")
        .toLowerCase()
        .includes(query),
    );
    const key = (b) =>
      ({ Geometry: b.geometry, Material: Object.values(b.parts).join(), Name: b.asset })[this.sort];
    if (this.sort === "Inventory") items.sort((x, y) => x.order - y.order);
    else if (this.sort === "Recent") items.sort((x, y) => y.recent - x.recent);
    else if (this.sort === "Most used") items.sort((x, y) => y.uses - x.uses);
    else if (this.sort !== "Suggested") items.sort((x, y) => key(x).localeCompare(key(y)));
    // Keep the option object so a buffered instance and an asset can share an ID.
    this.inventoryList = { buffered, items };
    this.selection = buffered[0] ?? items[0] ?? null;
    this.scroll = 0;
  }
  inventory(body) {
    const a = this.action;
    const { buffered, items } = this.inventoryList;
    const groups = a.type === "connect" && this.options.instances.some((b) => b.group);
    const addSubassembly = (grid) => {
      const tile = button("", () => this.go("Subassembly"), false, "me-tile me-subassembly",
        "Choose a compatible subassembly");
      tile.append(createIcon("set"), el("span", "", "Subassembly…"));
      grid.append(tile);
    };
    if (buffered.length) {
      const grid = el("div", "me-grid");
      body.append(el("strong", "", groups ? "Subassemblies and buffer" : "In buffer"), grid);
      if (groups) addSubassembly(grid);
      for (const b of buffered)
        this.tile(grid, b.id, { focus: b.id, isolate: true }, () => this.useInventoryItem(b), this.selection === b);
    }
    const controls = el("div", "me-row");
    const grid = el("div", "me-grid");
    const search = field(
      "Search",
      this.query,
      (value) => {
        this.query = value;
        this.prepareInventory();
        this.draw();
      },
      "search",
    );
    const order = ["Suggested", "Recent", "Most used", "Geometry", "Material", "Inventory", "Name"];
    const sort = select(
      "Order",
      order.map((n) => [n, n]),
      this.sort,
      (value) => {
        this.sort = value;
        this.prepareInventory();
        this.draw();
        this.body.querySelector("select").focus({ preventScroll: true });
      },
    );
    controls.append(search, sort);
    body.append(controls, grid);
    if (groups && !buffered.length) addSubassembly(grid);
    for (const b of items) {
      const unlimited = b.remaining != null && unlimitedTabs.has(this.tab);
      const label = b.remaining == null ? b.asset : b.syntax.slice(1);
      const hint = [b.id, b.reason];
      if (unlimited) hint.push(b.uses + " used / " + b.count + " in set");
      if (b.remaining < 0) hint.push(-b.remaining + " additional needed");
      const tile = this.tile(
        grid,
        unlimited || b.remaining == null ? label : label + " × " + b.remaining,
        { asset: b.id },
        () => this.useInventoryItem(b),
        this.selection === b,
        hint.filter(Boolean).join(" · "),
      );
      if (unlimited) {
        tile.append(el("span", "", b.uses + " / " + b.count));
        if (b.remaining < 0) tile.classList.add("me-over");
      }
    }
    if (!items.length) grid.append(el("p", "status-line", "No matching bricks available."));
  }
  findPairs(automatic, index = -1) {
    if (!this.preview || this.busy) return;
    this.stop();
    this.scroll = this.body.scrollTop;
    const a = this.action;
    const extra = (a.extra || []).filter((_, i) => i !== index);
    const action = { ...a, extra, step: this.step };
    this.request({ ...this.data(), action, pair_choices: true }, ({ pairs }) => {
      if (!pairs.length) {
        this.message = "No additional matching pairs at this orientation.";
      } else if (automatic) {
        const additions = pairs.filter((p) => !p.ambiguous);
        const skipped = pairs.length - additions.length;
        const message = "Added " + additions.length + " matching " +
          (additions.length === 1 ? "pair." : "pairs.") +
          (skipped ? " Skipped " + skipped + " ambiguous matches. Use Add port pair to choose." : "");
        if (additions.length) {
          a.extra = extra.concat(additions.map((p) => ({ ...p, suggested: true })));
          this.focusPair = a.extra[extra.length];
          return this.candidate(message);
        }
        this.message = message;
      } else {
        const existing = a.extra?.[index];
        const byBase = new Map();
        for (const p of pairs) byBase.set(p.base + "@" + p.port, p);
        const bases = [...byBase.values()];
        this.pairPicker = { pairs, index, bases };
        this.selectPairBase(existing || (bases.length === 1 ? bases[0] : null), existing);
      }
      this.draw();
    });
  }
  selectPairBase(base, existing) {
    const picker = this.pairPicker;
    const moving = picker.pairs.filter((p) => p.base === base?.base && p.port === base.port);
    picker.base = base;
    picker.moving = moving;
    picker.choice = moving.length === 1 ? moving[0] :
      moving.find((p) => p.moving === existing?.moving && p.moving_port === existing.moving_port);
    this.focusPair = picker.choice;
  }
  connectionPairs(body) {
    const a = this.action;
    const extra = a.extra || [];
    const picker = this.pairPicker;
    const label = (id, port) => this.context.bricks.find((b) => b.id === id).ref + " · " + port;
    const ready = this.preview && !this.busy && !picker;
    const show = (pair) => {
      this.focusPair = this.focusPair === pair ? null : pair;
      this.scroll = body.scrollTop;
      this.draw();
    };
    for (const [index, pair] of [a, ...extra].entries()) {
      const row = el("div", "me-row me-pair");
      const title = label(pair.base, pair.port) + " → " + label(pair.moving, pair.moving_port);
      row.append(
        el("strong", "", !index ? "Primary" : pair.suggested ? "Suggested" : "Manual"),
        button(title, () => show(pair), !ready, this.focusPair === pair ? "chosen" : "", "Highlight port pair"),
      );
      if (index) {
        const change = (value) => {
          pair.rotation = value;
          pair.suggested = false;
          this.focusPair = pair;
        };
        if (pair.rotations > 1) {
          row.append(select("Pair orientation",
            Array.from({ length: pair.rotations }, (_, i) => [i, "Orientation " + (i + 1) + " / " + pair.rotations]),
            pair.rotation, (v) => {
              change(Number(v));
              this.candidate();
            }));
        } else if (!pair.rotations) {
          row.append(field("Degrees", pair.rotation, (v) => {
            change(v);
            this.update();
          }, "number"));
        }
        row.append(
          button("Edit pair", () => this.findPairs(false, index - 1), !ready),
          button("Remove pair", () => {
            extra.splice(index - 1, 1);
            this.focusPair = null;
            this.candidate();
          }, this.busy || picker),
        );
      }
      body.append(row);
    }
    const bar = el("div", "me-row");
    if (picker) {
      const { bases } = picker;
      const current = bases.findIndex((p) => p.base === picker.base?.base && p.port === picker.base.port);
      bar.append(
        select("Base endpoint", [[-1, "Select base port"], ...bases.map((p, i) => [i, label(p.base, p.port)])],
          current, (i) => {
            this.selectPairBase(bases[i]);
            this.draw();
          }),
        select("Moving endpoint", [[-1, "Select moving port"], ...picker.moving.map((p, i) => [i, label(p.moving, p.moving_port)])],
          picker.moving.indexOf(picker.choice), (i) => {
            this.focusPair = picker.choice = picker.moving[i];
            this.draw();
          }),
        button("Use pair", () => {
          const index = picker.index < 0 ? extra.length : picker.index;
          this.focusPair = extra[index] = picker.choice;
          this.pairPicker = null;
          a.extra = extra;
          this.candidate();
        }, !picker.choice),
        button("Discard", () => {
          this.focusPair = this.pairPicker = null;
          this.draw();
        }),
      );
    } else {
      bar.append(
        button("Add port pair", () => this.findPairs(false), !ready),
        button("Add matching pairs", () => this.findPairs(true), !ready),
      );
      if (extra.some((p) => p.suggested)) {
        bar.append(button("Clear suggested pairs", () => {
          a.extra = extra.filter((p) => !p.suggested);
          this.focusPair = null;
          this.candidate();
        }, this.busy));
      }
    }
    body.append(bar);
  }
  review(body) {
    const a = this.action;
    const row = el("div", "me-row me-review");
    body.append(row);
    const input = (key, label, type = "text") => {
      const f = field(
        label,
        a[key],
        (value) => {
          a[key] = value;
          this.update();
        },
        type,
      );
      row.append(f);
    };
    if (a.type === "continue-all")
      row.append(el("strong", "", "Continue all enactments by one stage"));
    if (a.asset) input("brick_name", "Brick name");
    if (a.type === "connect" && !a.asset && !a.enact) {
      a.name ??= nextName("attachment", this.context.names);
      input("name", "Attachment name");
    }
    if (["new", "repeat", "tag"].includes(a.type))
      input("name", a.type === "tag" ? "Tag" : a.type === "new" ? "Subassembly" : "Copies");
    if (a.type === "repeat") {
      const size = this.context.bricks.filter((b) => b.group === a.group).length;
      row.append(el("span", "", size * Number(a.count) + " additional bricks"));
    }
    if (a.type === "continue" || a.type === "repeat")
      input("count", a.type === "repeat" ? "Additional copies" : "Stages", "number");
    if (a.type === "rotate" || a.type === "new") {
      const axes = [
        [1, 0, 0],
        [0, 1, 0],
        [0, 0, 1],
      ];
      a.angle ??= 0;
      a.axis ??= axes[2];
      a.pivot ??= [0, 0, 0];
      row.append(
        select(
          "Axis",
          ["X", "Y", "Z", "Custom"].map((n, i) => [i, n]),
          a.custom ? 3 : axes.findIndex((x) => String(x) === String(a.axis)),
          (i) => {
            a.custom = i === "3";
            a.axis = axes[i] || [1, 1, 0];
            this.candidate();
          },
        ),
      );
      input("angle", "Degrees", "number");
      for (const key of a.custom ? ["axis", "pivot"] : ["pivot"]) {
        for (let i = 0; i < 3; i++)
          row.append(
            field(
              (key === "pivot" ? "Pivot (mm) " : "Axis ") + "XYZ"[i],
              a[key][i],
              (v) => {
                a[key][i] = v;
                this.update();
              },
              "number",
            ),
          );
      }
    }
    if (a.type === "connect") {
      const info = this.currentItem().ports.find((p) => p.name === a.moving_port);
      if (info.rotations > 1) {
        row.append(
          select(
            "Orientation",
            Array.from({ length: info.rotations }, (_, i) => [
              i,
              "Orientation " + (i + 1) + " / " + info.rotations,
            ]),
            a.rotation,
            (value) => {
              a.rotation = Number(value);
              this.candidate();
            },
          ),
        );
      } else if (!info.rotations) input("rotation", "Degrees", "number");
      const mode = this.context.connection_mode;
      const modes = el("div", "me-row");
      modes.setAttribute("role", "group");
      modes.setAttribute("aria-label", "Connection mode");
      modes.append(el("strong", "", "Connection mode"));
      const reason = !info.motions.length ? "Neither port defines an enactment."
        : mode === "immediate" ? "End this step before starting an enactment."
        : mode === "enact" ? "This step contains enactments. Use a new step for immediate connections." : "";
      for (const enact of [false, true]) {
        const active = a.enact === enact;
        const disabled = enact ? !info.motions.length || mode === "immediate" : mode === "enact";
        const choice = button(enact ? "Enact" : "Immediate", () => {
          if (active) return;
          a.enact = enact;
          delete a.name;
          delete a.motion;
          this.candidate();
        }, disabled, active ? "chosen" : "", disabled ? reason : enact
          ? "Show an intermediate pose and continue in the next step" : "Show the completed connection");
        choice.setAttribute("aria-pressed", String(active));
        modes.append(choice);
      }
      body.prepend(modes);
      if (reason) modes.append(el("span", "status-line", reason));
      if (a.enact && info.motions.length) {
        const names = info.motions.filter(Boolean);
        if (names.length) row.append(select("Enactment", [["", "Default enactment"],
          ...names.map((name) => [name, name])], a.motion || "", (value) => {
            a.motion = value;
            this.candidate();
          }));
        a.name ??= "";
        input("name", "Enactment name (optional)");
        row.append(el("span", "status-line", "Name it to continue individually, or leave blank for Continue all."));
      }
      if (!a.asset && this.context.bricks.find((b) => b.id === a.moving)?.group) {
        this.connectionPairs(body);
      }
    }
    if (this.preview) body.append(el("code", "me-result", this.preview.statements.at(-1)?.text));
  }
}

function compileManual(data) {
  const dialog = el("dialog", "manual-export-dialog");
  const selection = {};
  const submit = button("Download ZIP", async () => {
    submit.disabled = true;
    try {
      const job = await startOperation({
        type: "file-export",
        export: {kind:"manual-draft", asset_ref:data.asset_ref, updated_content:data.updated_content,
          manual_style_id:data.manual_style_id, renderer_preset_id:selection.rendererPresetId},
      });
      dialog.close();
      const unsubscribe = subscribeOperation(job.operation_id, next => {
        if (operationIsActive(next)) return;
        unsubscribe();
        if (next.status === "succeeded") downloadOperationArtifact(next.operation_id).catch(showError);
        if (next.status === "failed") showError(new Error(next.message || "Compilation failed"));
      });
      trackOperation(job);
    } catch (error) {
      submit.disabled = false;
      showError(error);
    }
  });
  dialog.append(el("h3", "", "Compile manual"), exportRendererField("manual", selection),
    button("Cancel", () => dialog.close()), submit);
  dialog.onclose = () => dialog.remove();
  document.body.append(dialog);
  dialog.showModal();
}
