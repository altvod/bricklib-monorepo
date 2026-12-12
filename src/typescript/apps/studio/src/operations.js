import { loadJson } from "./api.ts";
import { loadOperationsStatus, requestOperationCancel } from "./drafts.js";
import { operationProgressFraction } from "./exports.js";
import { makeElement } from "./foundation.js";
import { createIcon } from "./icons.ts";
import { makeIconButton } from "./preview-controls.js";
import { showError } from "./shell.js";
import { elements, operationRegistry, state } from "./state.js";
import { restoreScrollPosition, scrollPosition } from "./tags.js";

function trackOperation(operation) {
  updateOperationSnapshot(operation);
  scheduleOperationPoll();
}

function subscribeOperation(operationId, callback) {
  let subscribers = operationRegistry.subscribers.get(operationId);
  if (!subscribers) {
    subscribers = new Set();
    operationRegistry.subscribers.set(operationId, subscribers);
  }
  subscribers.add(callback);
  const snapshot = operationRegistry.snapshots.get(operationId);
  if (snapshot) {
    callback(snapshot);
  }
  return () => {
    const current = operationRegistry.subscribers.get(operationId);
    if (!current) {
      return;
    }
    current.delete(callback);
    if (current.size === 0) {
      operationRegistry.subscribers.delete(operationId);
    }
  };
}

function subscribeOperations(callback) {
  operationRegistry.globalSubscribers.add(callback);
  callback();
  return () => {
    operationRegistry.globalSubscribers.delete(callback);
  };
}

function updateOperationSnapshot(operation) {
  if (!operation?.operation_id) {
    return;
  }
  operationRegistry.snapshots.set(operation.operation_id, operation);
  if (operationIsActive(operation)) {
    operationRegistry.activeIds.add(operation.operation_id);
  } else {
    operationRegistry.activeIds.delete(operation.operation_id);
  }
  const subscribers = operationRegistry.subscribers.get(operation.operation_id);
  if (subscribers) {
    for (const callback of [...subscribers]) {
      callback(operation);
    }
  }
  notifyOperationRegistrySubscribers();
}

function hydrateOperationRegistry(operations) {
  operationRegistry.snapshots.clear();
  operationRegistry.activeIds.clear();
  for (const operation of operations || []) {
    if (!operation?.operation_id) {
      continue;
    }
    operationRegistry.snapshots.set(operation.operation_id, operation);
    if (operationIsActive(operation)) {
      operationRegistry.activeIds.add(operation.operation_id);
    }
  }
  notifyOperationRegistrySubscribers();
  scheduleOperationPoll();
}

function notifyOperationRegistrySubscribers() {
  for (const callback of [...operationRegistry.globalSubscribers]) {
    callback();
  }
}

function operationIsActive(operation) {
  return ["queued", "running", "cancelling"].includes(operation?.status);
}

function operationRegistrySnapshots() {
  return [...operationRegistry.snapshots.values()].sort(compareOperationSnapshots);
}

function compareOperationSnapshots(left, right) {
  const statusOrder = {
    running: 0,
    queued: 1,
    cancelling: 2,
    failed: 3,
    cancelled: 4,
    succeeded: 5,
  };
  const leftOrder = statusOrder[left.status] ?? 4;
  const rightOrder = statusOrder[right.status] ?? 4;
  if (leftOrder !== rightOrder) {
    return leftOrder - rightOrder;
  }
  return (right.created_at || 0) - (left.created_at || 0);
}

function clearCompletedOperations() {
  for (const [operationId, operation] of operationRegistry.snapshots) {
    if (!operationIsActive(operation)) {
      operationRegistry.snapshots.delete(operationId);
      operationRegistry.activeIds.delete(operationId);
    }
  }
  notifyOperationRegistrySubscribers();
  renderOperationsPanel();
}

function scheduleOperationPoll() {
  if (operationRegistry.pollTimer || operationRegistry.activeIds.size === 0) {
    return;
  }
  operationRegistry.pollTimer = setTimeout(pollOperationsNow, 800);
}

function pollOperationsNow() {
  clearTimeout(operationRegistry.pollTimer);
  operationRegistry.pollTimer = null;
  const operationIds = [...operationRegistry.activeIds];
  if (operationIds.length === 0) {
    return;
  }
  loadOperationsStatus(operationIds)
    .then((payload) => {
      for (const operation of payload.operations || []) {
        updateOperationSnapshot(operation);
      }
      for (const operationId of payload.missing || []) {
        operationRegistry.activeIds.delete(operationId);
      }
      scheduleOperationPoll();
    })
    .catch(() => {
      scheduleOperationPoll();
    });
}

async function downloadOperationArtifact(operationId) {
  const response = await fetch(
    `/api/operations/${encodeURIComponent(operationId)}/artifact`,
  );
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.error || `Request failed: ${response.status}`);
  }
  const blob = await response.blob();
  const filename = filenameFromContentDisposition(
    response.headers.get("Content-Disposition"),
    "export",
  );
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function filenameFromContentDisposition(header, fallback) {
  const match = /filename="([^"]+)"/.exec(header || "");
  return match ? match[1] : fallback;
}

async function loadPreviewCapabilities() {
  try {
    const payload = await loadJson("/api/previews/capabilities");
    state.previewCapabilities = Object.fromEntries(
      (payload.capabilities || []).map((capability) => [
        capability.editor_mode,
        capability,
      ]),
    );
    state.previewCapabilitiesError = null;
  } catch (error) {
    state.previewCapabilities = {};
    state.previewCapabilitiesError = error.message;
  }
}

function attachPanelScroller(name, element) {
  if (!element) {
    return;
  }
  const restore = () => {
    const saved = state.panelScroll[name];
    if (!saved) {
      return;
    }
    element.scrollTop = saved.top || 0;
    element.scrollLeft = saved.left || 0;
  };
  restore();
  if (typeof requestAnimationFrame === "function") {
    requestAnimationFrame(restore);
  }
  element.addEventListener("scroll", () => {
    state.panelScroll[name] = {
      top: element.scrollTop,
      left: element.scrollLeft,
    };
  });
}

function mainPanelScrollElement(name) {
  const panels = {
    overview: elements.overviewPanel,
    structure: elements.structurePanel,
    assets: elements.assetsPanel,
    settings: elements.settingsPanel,
  };
  return panels[name]?.querySelector(".main-section-content") || null;
}

function captureMainPanelScroll() {
  return {
    overview: scrollPosition(mainPanelScrollElement("overview")),
    structure: scrollPosition(mainPanelScrollElement("structure")),
    assets: scrollPosition(mainPanelScrollElement("assets")),
    settings: scrollPosition(mainPanelScrollElement("settings")),
  };
}

function restoreMainPanelScroll(snapshot) {
  if (!snapshot) {
    return;
  }
  const restore = () => {
    restoreScrollPosition(mainPanelScrollElement("overview"), snapshot.overview);
    restoreScrollPosition(mainPanelScrollElement("structure"), snapshot.structure);
    restoreScrollPosition(mainPanelScrollElement("assets"), snapshot.assets);
    restoreScrollPosition(mainPanelScrollElement("settings"), snapshot.settings);
  };
  restore();
  if (typeof requestAnimationFrame === "function") {
    requestAnimationFrame(() => {
      restore();
      requestAnimationFrame(restore);
    });
  }
}

function rememberMainPanelScroll(snapshot) {
  if (!snapshot) {
    return;
  }
  for (const [name, position] of Object.entries(snapshot)) {
    if (position) {
      state.panelScroll[name] = { ...position };
    }
  }
}

function renderOperationsPanel() {
  const content = elements.operationsPanel.querySelector(".operations-content");
  if (!content) {
    return;
  }
  const operations = operationRegistrySnapshots();
  const viewState = captureOperationPanelViewState(content);
  pruneOperationPanelViewState(operations);
  elements.clearCompletedOperations.disabled = !operations.some(
    (operation) => !operationIsActive(operation),
  );
  content.replaceChildren();
  if (operations.length === 0) {
    content.appendChild(
      makeElement("p", {
        className: "operations-empty",
        text: "No operations yet. Exports and background jobs will appear here.",
      }),
    );
    restoreOperationPanelViewState(content, viewState);
    return;
  }
  const list = makeElement("div", { className: "operations-list" });
  for (const operation of operations) {
    list.appendChild(renderOperationCard(operation));
  }
  content.appendChild(list);
  restoreOperationPanelViewState(content, viewState);
}

function captureOperationPanelViewState(content) {
  for (const list of content.querySelectorAll("[data-operation-task-list]")) {
    operationRegistry.taskScrollPositions.set(
      list.dataset.operationTaskList,
      list.scrollTop,
    );
  }
  const active = document.activeElement;
  if (!active?.dataset?.operationId || !active.dataset.operationAction) {
    return null;
  }
  return {
    operationId: active.dataset.operationId,
    action: active.dataset.operationAction,
  };
}

function restoreOperationPanelViewState(content, viewState) {
  const restore = () => {
    for (const list of content.querySelectorAll("[data-operation-task-list]")) {
      const scrollTop = operationRegistry.taskScrollPositions.get(
        list.dataset.operationTaskList,
      );
      if (typeof scrollTop === "number") {
        list.scrollTop = scrollTop;
      }
    }
    if (viewState) {
      const selector =
        `[data-operation-id="${CSS.escape(viewState.operationId)}"]` +
        `[data-operation-action="${CSS.escape(viewState.action)}"]`;
      content.querySelector(selector)?.focus({ preventScroll: true });
    }
  };
  restore();
  if (typeof requestAnimationFrame === "function") {
    requestAnimationFrame(restore);
  }
}

function pruneOperationPanelViewState(operations) {
  const operationIds = new Set(operations.map((operation) => operation.operation_id));
  for (const operationId of operationRegistry.expandedIds) {
    if (!operationIds.has(operationId)) {
      operationRegistry.expandedIds.delete(operationId);
    }
  }
  for (const operationId of operationRegistry.taskScrollPositions.keys()) {
    if (!operationIds.has(operationId)) {
      operationRegistry.taskScrollPositions.delete(operationId);
    }
  }
}

function renderOperationCard(operation) {
  const card = makeElement("article", {
    className: `operation-card operation-card-${operation.status || "unknown"}`,
  });
  card.dataset.operationId = operation.operation_id;
  const header = makeElement("div", { className: "operation-card-header" });
  header.appendChild(
    makeElement("div", {
      className: "operation-card-title",
      text: operation.label || operation.type || "Operation",
    }),
  );
  const actions = makeElement("div", { className: "operation-card-actions" });
  const tasks = Array.isArray(operation.tasks) ? operation.tasks : [];
  const expanded = operationRegistry.expandedIds.has(operation.operation_id);
  if (tasks.length > 0) {
    const detailsId = operationTaskDetailsId(operation.operation_id);
    const toggleLabel = expanded ? "Hide task details" : "Show task details";
    const toggle = makeIconButton(
      expanded ? "chevron-down" : "chevron-right",
      toggleLabel,
    );
    toggle.classList.add("operation-card-expand");
    toggle.dataset.operationId = operation.operation_id;
    toggle.dataset.operationAction = "expand";
    toggle.setAttribute("aria-expanded", String(expanded));
    toggle.setAttribute("aria-controls", detailsId);
    toggle.addEventListener("click", () => toggleOperationTaskDetails(operation.operation_id));
    actions.appendChild(toggle);
  }
  const cancel = makeIconButton("close-tab", "Cancel operation");
  cancel.classList.add("operation-card-cancel");
  cancel.dataset.operationId = operation.operation_id;
  cancel.dataset.operationAction = "cancel";
  cancel.disabled = !operationCanCancel(operation);
  cancel.title =
    operation.status === "cancelling" ? "Cancelling operation..." : "Cancel operation";
  cancel.addEventListener("click", () => cancelOperation(operation.operation_id));
  actions.appendChild(cancel);
  header.appendChild(actions);
  card.appendChild(header);

  card.appendChild(
    makeElement("div", {
      className: "operation-card-meta",
      text: `${operationStatusLabel(operation)} · ${operationDurationLabel(operation)}`,
    }),
  );

  if (operation.status === "failed") {
    card.appendChild(
      makeElement("div", {
        className: "operation-card-error",
        text: operation.error || "Operation failed.",
      }),
    );
  } else {
    card.appendChild(renderOperationCardStageRow(operation));
    card.appendChild(renderCompactOperationProgressBar(operation));
  }

  if (expanded && tasks.length > 0) {
    card.classList.add("operation-card-expanded");
    card.appendChild(renderOperationTaskDetails(operation, tasks));
  }
  if (operation.artifact?.filename) {
    card.appendChild(
      makeElement("div", {
        className: "operation-card-artifact",
        text: operation.artifact.filename,
      }),
    );
  }
  return card;
}

function toggleOperationTaskDetails(operationId) {
  if (operationRegistry.expandedIds.has(operationId)) {
    operationRegistry.expandedIds.delete(operationId);
  } else {
    operationRegistry.expandedIds.add(operationId);
  }
  renderOperationsPanel();
}

function operationTaskDetailsId(operationId) {
  return `operation-task-details-${operationId}`;
}

function renderOperationTaskDetails(operation, tasks) {
  const details = makeElement("section", { className: "operation-card-task-details" });
  details.id = operationTaskDetailsId(operation.operation_id);
  details.setAttribute("aria-label", "Operation tasks");
  const list = makeElement("div", { className: "operation-card-task-list" });
  list.dataset.operationTaskList = operation.operation_id;
  list.setAttribute("role", "list");
  for (const { task, depth } of operationTaskRows(tasks)) {
    list.appendChild(renderOperationTaskRow(task, depth));
  }
  list.addEventListener("scroll", () => {
    operationRegistry.taskScrollPositions.set(operation.operation_id, list.scrollTop);
  });
  details.appendChild(list);
  return details;
}

function operationTaskRows(tasks) {
  const normalized = tasks.filter((task) => task?.task_id);
  const byId = new Map(normalized.map((task) => [task.task_id, task]));
  const children = new Map();
  const roots = [];
  for (const task of normalized) {
    if (!task.parent_task_id || !byId.has(task.parent_task_id)) {
      roots.push(task);
      continue;
    }
    const siblings = children.get(task.parent_task_id) || [];
    siblings.push(task);
    children.set(task.parent_task_id, siblings);
  }
  roots.sort(compareOperationTasks);
  for (const siblings of children.values()) {
    siblings.sort(compareOperationTasks);
  }

  const rows = [];
  const visited = new Set();
  const appendTask = (task, depth) => {
    if (visited.has(task.task_id)) {
      return;
    }
    visited.add(task.task_id);
    rows.push({ task, depth });
    for (const child of children.get(task.task_id) || []) {
      appendTask(child, depth + 1);
    }
  };
  for (const root of roots) {
    appendTask(root, 0);
  }
  for (const task of [...normalized].sort(compareOperationTasks)) {
    appendTask(task, 0);
  }
  return rows;
}

function compareOperationTasks(left, right) {
  const createdDifference = (left.created_at || 0) - (right.created_at || 0);
  if (createdDifference !== 0) {
    return createdDifference;
  }
  return String(left.task_id).localeCompare(String(right.task_id));
}

function renderOperationTaskRow(task, depth) {
  const row = makeElement("div", {
    className: `operation-task-row operation-task-${task.status || "unknown"}`,
  });
  row.setAttribute("role", "listitem");
  row.style.setProperty("--operation-task-depth", String(depth));
  const statusIcon = makeElement("span", {
    className: `operation-task-status-icon operation-task-status-${task.status || "unknown"}`,
    title: operationTaskStatusLabel(task),
  });
  statusIcon.appendChild(
    createIcon(operationTaskStatusIconName(task.status), "operation-task-status-svg"),
  );
  row.appendChild(statusIcon);

  const body = makeElement("div", { className: "operation-task-body" });
  const heading = makeElement("div", { className: "operation-task-heading" });
  heading.appendChild(
    makeElement("div", {
      className: "operation-task-label",
      text: task.label || task.type || "Task",
      title: task.label || task.type || "Task",
    }),
  );
  heading.appendChild(
    makeElement("div", {
      className: "operation-task-duration",
      text: operationDurationLabel(task),
    }),
  );
  body.appendChild(heading);
  body.appendChild(renderOperationTaskMeta(task));
  if (task.progress) {
    body.appendChild(renderOperationTaskStage(task.progress));
    body.appendChild(renderOperationTaskProgressBar(task.progress));
  }
  if (task.error) {
    body.appendChild(
      makeElement("div", { className: "operation-task-error", text: task.error }),
    );
  }
  row.appendChild(body);
  return row;
}

function renderOperationTaskMeta(task) {
  const meta = makeElement("div", { className: "operation-task-meta" });
  const parts = [operationTaskStatusLabel(task)];
  if (task.worker?.worker_id) {
    parts.push(task.worker.worker_id);
  }
  if ((task.max_attempts || 1) > 1) {
    parts.push(`attempt ${task.attempt || 0} / ${task.max_attempts}`);
  }
  meta.appendChild(makeElement("span", { text: parts.join(" · ") }));
  if (task.worker?.pid != null) {
    meta.appendChild(
      makeElement("span", {
        className: "operation-task-pid",
        text: `PID ${task.worker.pid}`,
      }),
    );
  }
  return meta;
}

function renderOperationTaskStage(progress) {
  const row = makeElement("div", { className: "operation-task-stage-row" });
  row.appendChild(
    makeElement("div", {
      className: "operation-task-stage",
      text: progress.stage_label || progress.message || "Working",
      title: progress.message || progress.stage_label || "Working",
    }),
  );
  const count = operationProgressCountText(progress);
  if (count) {
    row.appendChild(
      makeElement("div", { className: "operation-task-progress-count", text: count }),
    );
  }
  return row;
}

function renderOperationTaskProgressBar(progress) {
  const wrapper = makeElement("div", { className: "operation-task-progress" });
  const fraction = operationProgressFraction(progress);
  const bar = makeElement("div", {
    className: `operation-task-progress-bar${fraction == null ? " indeterminate" : ""}`,
  });
  configureProgressBarAccessibility(bar, progress, progress.stage_label || "Task progress");
  if (fraction != null) {
    const fill = makeElement("div", { className: "operation-task-progress-fill" });
    fill.style.width = `${Math.max(0, Math.min(100, fraction * 100))}%`;
    bar.appendChild(fill);
  }
  wrapper.appendChild(bar);
  return wrapper;
}

function operationTaskStatusLabel(task) {
  switch (task?.status) {
    case "queued":
      return "Queued";
    case "running":
      return "Running";
    case "waiting":
      return "Waiting";
    case "retrying":
      return "Retrying";
    case "succeeded":
      return "Complete";
    case "failed":
      return "Failed";
    case "cancelled":
      return "Cancelled";
    default:
      return "Unknown";
  }
}

function operationTaskStatusIconName(status) {
  const icons = {
    queued: "clock",
    running: "activity",
    waiting: "pause",
    retrying: "refresh",
    succeeded: "check",
    failed: "circle-x",
    cancelled: "ban",
  };
  return icons[status] || "operations";
}

function operationStatusLabel(operation) {
  switch (operation.status) {
    case "queued":
      return "Queued";
    case "running":
      return "Running";
    case "cancelling":
      return "Cancelling";
    case "cancelled":
      return "Cancelled";
    case "succeeded":
      return "Complete";
    case "failed":
      return "Failed";
    default:
      return "Unknown";
  }
}

function operationDurationLabel(operation) {
  const start = operation.started_at || operation.created_at;
  if (!start) {
    return "Queued";
  }
  const end = operation.finished_at || Date.now() / 1000;
  return formatOperationDuration(Math.max(0, end - start));
}

function formatOperationDuration(seconds) {
  const totalSeconds = Math.floor(seconds);
  const minutes = Math.floor(totalSeconds / 60);
  const remainingSeconds = totalSeconds % 60;
  return `${String(minutes).padStart(2, "0")}:${String(remainingSeconds).padStart(
    2,
    "0",
  )}`;
}

function renderOperationCardStageRow(operation) {
  const row = makeElement("div", { className: "operation-card-stage-row" });
  row.appendChild(
    makeElement("div", {
      className: "operation-card-stage",
      text: operation.progress?.stage_label || operation.progress?.message || "Waiting",
    }),
  );
  const count = operationProgressCountText(operation.progress);
  if (count) {
    row.appendChild(
      makeElement("div", {
        className: "operation-card-progress-count",
        text: count,
      }),
    );
  }
  return row;
}

function renderCompactOperationProgressBar(operation) {
  const progress = operation.progress;
  const wrapper = makeElement("div", { className: "operation-card-progress" });
  const fraction = operationProgressFraction(progress);
  const bar = makeElement("div", {
    className: `operation-card-progress-bar${fraction == null ? " indeterminate" : ""}`,
  });
  configureProgressBarAccessibility(
    bar,
    progress,
    progress?.stage_label || "Operation progress",
  );
  if (fraction != null) {
    const fill = makeElement("div", {
      className: "operation-card-progress-fill",
    });
    fill.style.width = `${Math.max(0, Math.min(100, fraction * 100))}%`;
    bar.appendChild(fill);
  }
  wrapper.appendChild(bar);
  return wrapper;
}

function configureProgressBarAccessibility(bar, progress, label) {
  bar.setAttribute("role", "progressbar");
  bar.setAttribute("aria-label", label);
  if (!progress) {
    return;
  }
  const completed = progress.stage_completed ?? progress.overall_completed;
  const total = progress.stage_total ?? progress.overall_total;
  if (typeof completed !== "number" || typeof total !== "number" || total <= 0) {
    return;
  }
  bar.setAttribute("aria-valuemin", "0");
  bar.setAttribute("aria-valuenow", String(completed));
  bar.setAttribute("aria-valuemax", String(total));
}

function operationProgressCountText(progress) {
  if (!progress) {
    return "";
  }
  const completed = progress.stage_completed ?? progress.overall_completed;
  const total = progress.stage_total ?? progress.overall_total;
  if (typeof completed !== "number" || typeof total !== "number") {
    return "";
  }
  return `${completed} / ${total}`;
}

function cancelOperation(operationId) {
  requestOperationCancel(operationId)
    .then((operation) => updateOperationSnapshot(operation))
    .catch(showError);
}

function operationCanCancel(operation) {
  return ["queued", "running"].includes(operation?.status);
}

function makeMainSectionHeading(title, actions = null) {
  const heading = makeElement("header", { className: "main-section-heading" });
  heading.appendChild(
    makeElement("h2", {
      className: "main-section-title",
      text: title,
    }),
  );
  if (actions) {
    heading.classList.add("with-actions");
    heading.appendChild(actions);
  }
  return heading;
}

export { attachPanelScroller, captureMainPanelScroll, clearCompletedOperations, downloadOperationArtifact, hydrateOperationRegistry, loadPreviewCapabilities, makeMainSectionHeading, operationIsActive, rememberMainPanelScroll, renderOperationsPanel, restoreMainPanelScroll, subscribeOperation, subscribeOperations, trackOperation };
