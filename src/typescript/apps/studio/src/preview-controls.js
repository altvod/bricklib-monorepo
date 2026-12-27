import { sendJson } from "./api.ts";
import { addDetail, assetDetailData, isTagCloudTab, makeElement, selectedPreviewMode, stableStringHash, titleCase } from "./foundation.js";
import { createIcon } from "./icons.ts";
import { portPreviewVariant } from "./models.js";
import { resetPortPreviewStatesForAsset } from "./preview.js";
import { allAssetTypes, assetTypeIconNames, state } from "./state.js";
import { findKnownAssetByTypeAndId } from "./values.js";

function configFileIconName(kind) {
  return {
    "cli-config": "settings",
    "studio-config": "settings",
  }[kind] || "file";
}

function materialPreviewForId(tab, materialId) {
  const data = assetDetailData(tab);
  const existing = (data?.materials || []).find(
    (assignment) => assignment.material?.asset_id === materialId,
  );
  if (existing) {
    return {
      color: existing.color || "-",
      opacity: existing.opacity,
      metallic: existing.metallic,
      roughness: existing.roughness,
      specks: existing.specks,
    };
  }
  const material = findKnownAssetByTypeAndId(
    "material",
    materialId,
    tab.asset.owner_id || tab.asset.library_id || null,
  );
  return {
    color: material?.preview?.hex || material?.preview?.color || "-",
    opacity: material?.preview?.opacity,
    metallic: material?.preview?.metallic,
    roughness: material?.preview?.roughness,
    specks: material?.preview?.specks,
  };
}

function renderCameraCompanion(tab) {
  const section = makeCompanionSection("Camera");
  const data = assetDetailData(tab);
  if (!data) {
    section.appendChild(makeElement("p", { className: "status-line", text: tab.detailsStatus || "Loading details..." }));
    return section;
  }
  section.appendChild(
    makeElement("p", {
      className: "companion-section-note",
      text: titleCase((data.camera_type || "camera").replaceAll("-", " ")),
    }),
  );
  section.appendChild(renderCompanionFields(flattenDetailFields(data.camera)));
  return section;
}

function renderLightingCompanion(tab) {
  const section = makeCompanionSection("Lights");
  const data = assetDetailData(tab);
  if (!data) {
    section.appendChild(makeElement("p", { className: "status-line", text: tab.detailsStatus || "Loading details..." }));
    return section;
  }
  const lights = data.lights || [];
  if (lights.length === 0) {
    section.appendChild(makeElement("p", { className: "status-line", text: "No lights." }));
    return section;
  }
  const list = makeElement("div", { className: "companion-list" });
  lights.forEach((light, index) => {
    const item = makeElement("details", { className: "companion-disclosure" });
    item.open = true;
    item.appendChild(
      makeElement("summary", {
        text: `${titleCase((light.type || "light").replaceAll("-", " "))} ${index + 1}`,
      }),
    );
    item.appendChild(renderCompanionFields(flattenDetailFields(light.definition)));
    list.appendChild(item);
  });
  section.appendChild(list);
  return section;
}

function bamsPreviewState(tab) {
  tab.companionState ||= {};
  tab.companionState.bamsPreview ||= {};
  return tab.companionState.bamsPreview;
}

function bamsPreviewManualStyleId(tab) {
  const value = bamsPreviewState(tab).manualStyleId;
  return typeof value === "string" ? value : "";
}

function renderBamsStepSummaryContent(tab) {
  const fragment = document.createDocumentFragment();
  const inspection = bamsStepInspection(tab);
  fragment.appendChild(
    makeElement("span", {
      text: `${inspection.steps.length} ${inspection.steps.length === 1 ? "step" : "steps"}`,
    }),
  );
  if (inspection.stale) {
    fragment.appendChild(makeElement("span", { className: "bams-step-status stale", text: "Stale" }));
  }
  if (inspection.status === "loading") {
    fragment.appendChild(makeElement("span", { className: "bams-step-status loading", text: "Loading" }));
  }
  if (inspection.status === "error") {
    fragment.appendChild(makeElement("span", { className: "bams-step-status error", text: "Error" }));
  }
  if ((inspection.diagnostics || []).length > 0) {
    fragment.appendChild(
      makeElement("span", {
        className: "bams-step-status",
        text: `${inspection.diagnostics.length} ${
          inspection.diagnostics.length === 1 ? "issue" : "issues"
        }`,
      }),
    );
  }
  return fragment;
}

function refreshBamsStepSummary(tab) {
  const summary = document.querySelector(
    `[data-bams-step-summary-tab-id="${CSS.escape(tab.tabId)}"]`,
  );
  if (!summary) {
    return;
  }
  summary.replaceChildren(renderBamsStepSummaryContent(tab));
}

function renderBamsInspectionDiagnostics(diagnostics) {
  const container = makeElement("div", { className: "bams-step-diagnostics" });
  for (const diagnostic of diagnostics) {
    const line =
      diagnostic.line !== null && diagnostic.line !== undefined
        ? `Line ${diagnostic.line}${diagnostic.column ? `:${diagnostic.column}` : ""}: `
        : "";
    container.appendChild(
      makeElement("p", {
        className: `bams-step-diagnostic ${diagnostic.severity || "info"}`,
        text: `${line}${diagnostic.message || "Diagnostic"}`,
      }),
    );
  }
  return container;
}

function appendOptionalListDetail(fields, label, values) {
  if (!values || values.length === 0) {
    return;
  }
  addDetail(fields, label, values.join(", "));
}

function bamsStepInspection(tab) {
  tab.companionState ||= {};
  tab.companionState.bamsInspection ||= {
    source: "backend",
    status: "initial",
    stale: true,
    content: "",
    steps: [],
    diagnostics: [],
    refreshedAt: null,
  };
  return tab.companionState.bamsInspection;
}

async function inspectBamsStepsBackend(tab, content) {
  const payload = {
    updated_content: content,
  };
  if (tab.scope === "asset" && tab.asset?.asset_ref) {
    payload.asset_ref = tab.asset.asset_ref;
  }
  return sendJson("/api/manuals/inspect", payload);
}

function normalizeBamsInspection(payload, inspectedContent, currentContent) {
  return {
    source: payload.source || "backend",
    status: payload.status || "ready",
    stale: inspectedContent !== currentContent,
    content: inspectedContent,
    steps: payload.steps || [],
    diagnostics: payload.diagnostics || [],
    refreshedAt: Date.now(),
  };
}

async function loadBamsStepPreviews(job) {
  const payload = {
    updated_content: job.content,
    render_role: job.renderRole,
    steps: job.steps.map((step) => ({
      step_index: step.index,
      step_key: step.key,
    })),
  };
  if (job.manualStyleId) {
    payload.manual_style_id = job.manualStyleId;
  }
  if (job.assetRef) {
    payload.asset_ref = job.assetRef;
  }
  return sendJson("/api/previews/manual-steps", payload, job.controller.signal);
}

function bamsStepForPreviewElement(tab, element) {
  const index = Number.parseInt(element.dataset.bamsStepIndex || "", 10);
  if (!Number.isFinite(index)) {
    return null;
  }
  return bamsStepInspection(tab).steps.find((step) => step.index === index) || null;
}

function bamsStepPreviewStateKey(tab, step) {
  const inspection = bamsStepInspection(tab);
  return `${tab.tabId}:${stableStringHash(inspection.content)}:${step.index}:${
    step.key
  }:${state.previewGeneration}:${inspection.renderRole}:style=${JSON.stringify(bamsPreviewManualStyleId(tab) || null)}`;
}

function markBamsStepsStale(tab) {
  const inspection = bamsStepInspection(tab);
  if (inspection.content === tab.content) {
    inspection.stale = false;
    inspection.status = "ready";
    return;
  }
  inspection.stale = true;
  inspection.status = "stale";
}

function makeCompanionSection(title) {
  const section = makeElement("section", { className: "companion-section" });
  section.appendChild(makeElement("h3", { text: title }));
  return section;
}

function collapsibleCompanionSectionExpanded(tab, key, defaultExpanded = false) {
  tab.companionState ||= {};
  tab.companionState.collapsibleSections ||= {};
  if (Object.hasOwn(tab.companionState.collapsibleSections, key)) {
    return Boolean(tab.companionState.collapsibleSections[key]);
  }
  return defaultExpanded;
}

function setCollapsibleCompanionSectionExpanded(tab, key, expanded) {
  tab.companionState ||= {};
  tab.companionState.collapsibleSections ||= {};
  tab.companionState.collapsibleSections[key] = Boolean(expanded);
}

function brickTransparency(tab) {
  return Number.isFinite(tab.companionState?.brickTransparency)
    ? tab.companionState.brickTransparency
    : 45;
}

function mainBrickOpacity(tab) {
  return Math.max(0.1, 1 - brickTransparency(tab) / 100);
}

function maybeRefreshInitialPortPreviewDraft(tab) {
  if (selectedPreviewMode(tab) !== "ports") {
    return;
  }
  tab.companionState ||= {};
  const draft = tab.companionState.editorPreviewDraft || null;
  const nextVariant = portPreviewVariant(tab);
  if (nextVariant.matches.length === 0) {
    return;
  }
  const draftMatches = Array.isArray(draft?.portPreviewVariant?.matches)
    ? draft.portPreviewVariant.matches
    : [];
  if (draft && draft.content !== tab.content) {
    return;
  }
  if (draft && draft.portPreviewVariant && draftMatches.length > 0) {
    return;
  }
  resetPortPreviewStatesForAsset(tab.asset);
  tab.companionState.editorPreviewDraft = {
    content: tab.content,
    refreshedAt: Date.now(),
    portPreviewVariant: nextVariant,
  };
}

function portPreviewGeometryOptionAsset(geometry) {
  return {
    scope: "library",
    asset_ref: geometry.asset_ref,
    library_id: geometry.library_id,
    owner_id: geometry.library_id,
    owner_type: "library",
    asset_type: "brick-geometry",
    asset_id: geometry.asset_id,
    title: geometry.title || geometry.asset_id,
  };
}

function bamsStepOpenState(tab) {
  tab.companionState ||= {};
  tab.companionState.bamsStepsOpen ||= {};
  return tab.companionState.bamsStepsOpen;
}

function setAllBamsStepsOpen(tab, steps, open) {
  const openState = bamsStepOpenState(tab);
  for (const step of steps) {
    openState[step.key] = open;
  }
}

function renderCompanionFields(fields) {
  if (!fields || fields.length === 0) {
    return makeElement("p", { className: "status-line", text: "No fields." });
  }
  const list = makeElement("dl", { className: "companion-info" });
  for (const field of fields) {
    addDetail(list, field.label, field.value);
  }
  return list;
}

function flattenDetailFields(value, prefix = "") {
  if (value === null || value === undefined) {
    return [];
  }
  if (Array.isArray(value)) {
    return value.flatMap((item, index) =>
      flattenDetailFields(item, `${prefix}${prefix ? " " : ""}${index + 1}`),
    );
  }
  if (typeof value !== "object") {
    return [{ label: prefix || "Value", value: formatDetailValue(value) }];
  }
  return Object.entries(value)
    .filter(([key]) => key !== "type")
    .flatMap(([key, child]) => {
      const label = prefix ? `${prefix} ${humanizeIdentifier(key)}` : humanizeIdentifier(key);
      if (child && typeof child === "object") {
        return flattenDetailFields(child, label);
      }
      return [{ label, value: formatDetailValue(child) }];
    });
}

function formatDetailValue(value) {
  if (value === null || value === undefined || value === "") {
    return "-";
  }
  if (typeof value === "boolean") {
    return value ? "true" : "false";
  }
  return String(value);
}

function humanizeIdentifier(value) {
  return titleCase(String(value).replaceAll("_", " ").replaceAll("-", " "));
}

function editorTabIconName(tab) {
  if (tab.scope === "stash") return "stash";
  if (isTagCloudTab(tab)) {
    return "tag-cloud";
  }
  if (tab.scope === "asset") {
    return assetIconName(tab.asset.asset_type);
  }
  return configFileIconName(tab.fileRef?.kind);
}

function closeTabsMessage(dirtyTabs, options = {}) {
  if (options.singleTab) {
    return "Close this tab and discard unsaved changes?";
  }
  const count = dirtyTabs.length;
  return `Close ${count} tab${count === 1 ? "" : "s"} with unsaved changes?`;
}

function editorTabContextMenuActions(anchorTab) {
  const anchorIndex = state.openTabs.indexOf(anchorTab);
  return [
    {
      label: "Close all tabs",
      tabs: state.openTabs,
    },
    {
      label: "Close other tabs",
      tabs: state.openTabs.filter((tab) => tab !== anchorTab),
    },
    {
      label: "Close tabs to the right",
      tabs: anchorIndex >= 0 ? state.openTabs.slice(anchorIndex + 1) : [],
    },
    {
      label: "Close tabs without unsaved changes",
      tabs: state.openTabs.filter((tab) => !tab.dirty),
      skipDirtyPrompt: true,
    },
  ];
}

function closableEditorTabs(tabs) {
  const tabSet = new Set(tabs);
  return state.openTabs.filter((tab) => tabSet.has(tab) && !tab.busy);
}

function closeEditorTabContextMenu() {
  state.editorTabContextMenu = null;
  if (state.editorTabContextMenuElement) {
    state.editorTabContextMenuElement.remove();
    state.editorTabContextMenuElement = null;
  }
}

function closeEditorTabContextMenuElement() {
  if (state.editorTabContextMenuElement) {
    state.editorTabContextMenuElement.remove();
    state.editorTabContextMenuElement = null;
  }
}

function hasDirtyTabs() {
  return state.openTabs.some((tab) => tab.dirty);
}

function renderResultSummary(tab) {
  const summary = makeElement("div", { className: "diagnostic-summary" });
  const counts = diagnosticCounts(tab.diagnostics || []);
  summary.appendChild(
    makeElement("span", {
      className: counts.error > 0 ? "summary-pill error" : "summary-pill ok",
      text: diagnosticSummaryText(counts),
    }),
  );
  if (tab.lastResult && typeof tab.lastResult.canSave === "boolean") {
    summary.appendChild(
      makeElement("span", {
        className: tab.lastResult.canSave
          ? "summary-pill saveable"
          : "summary-pill blocked",
        text: tab.lastResult.canSave ? "Saveable" : "Blocked",
      }),
    );
  }
  if (tab.lastResult?.idChanged) {
    summary.appendChild(
      makeElement("span", {
        className: "summary-pill warning",
        text: `ID changed to ${tab.lastResult.updatedId}`,
      }),
    );
  }
  if (tab.lastResult?.sourcePathName && tab.lastResult?.targetPathName) {
    summary.appendChild(
      makeElement("span", {
        className: "summary-pill warning",
        text: `Source path rename to ${tab.lastResult.targetPathName}`,
      }),
    );
  }
  return summary;
}

function hasResultDetails(result) {
  return Boolean(
    result &&
      (result.idChanged ||
        (result.sourceFilename && result.targetFilename) ||
        (result.sourcePathName && result.targetPathName) ||
        (result.updatedFiles || []).length > 0 ||
        (result.updatedReferences || []).length > 0 ||
        (result.affectedAssets || []).length > 0),
  );
}

function diagnosticCounts(diagnostics) {
  const counts = { error: 0, warning: 0, info: 0 };
  for (const diagnostic of diagnostics) {
    if (Object.hasOwn(counts, diagnostic.severity)) {
      counts[diagnostic.severity] += 1;
    } else {
      counts.info += 1;
    }
  }
  return counts;
}

function diagnosticSummaryText(counts) {
  const parts = [];
  if (counts.error > 0) {
    parts.push(`${counts.error} ${counts.error === 1 ? "error" : "errors"}`);
  }
  if (counts.warning > 0) {
    parts.push(`${counts.warning} ${counts.warning === 1 ? "warning" : "warnings"}`);
  }
  if (counts.info > 0) {
    parts.push(`${counts.info} info`);
  }
  return parts.length === 0 ? "No diagnostics" : parts.join(", ");
}

function makeActionButton(variant, label, iconName) {
  const button = makeElement("button", {
    className: `action-button ${variant}`,
  });
  button.appendChild(createIcon(iconName, "action-button-icon"));
  button.appendChild(makeElement("span", { text: label }));
  return button;
}

export function makePreviewToolbar({ automatic, disabled = false, onRefresh, onAutomatic }) {
  const toolbar = makeElement("div", { className: "preview-toolbar" });
  const refresh = makeActionButton("reload compact", "Refresh", "refresh");
  refresh.type = "button";
  refresh.disabled = disabled;
  refresh.dataset.hint = "Preview the current draft once without saving or changing refresh mode.";
  refresh.addEventListener("click", () => {
    onRefresh();
  });
  const autoRefresh = makeElement("label", { className: "preview-auto-refresh" });
  const checkbox = makeElement("input");
  checkbox.type = "checkbox";
  autoRefresh.dataset.hint = "Refresh this preview after edits. Turn off to refresh by hand.";
  checkbox.checked = automatic;
  checkbox.disabled = disabled;
  checkbox.addEventListener("change", () => {
    onAutomatic(checkbox.checked);
  });
  autoRefresh.appendChild(checkbox);
  autoRefresh.appendChild(makeElement("span", { text: "Auto-refresh" }));
  toolbar.appendChild(refresh);
  toolbar.appendChild(autoRefresh);
  return toolbar;
}

function makeIconButton(iconName, label) {
  const button = makeElement("button", { className: "icon-button" });
  button.type = "button";
  button.dataset.hint = iconName === "drag-handle"
    ? "Drag between rows to move. Drop on Add to duplicate."
    : label;
  button.setAttribute("aria-label", label);
  button.appendChild(createIcon(iconName, "icon-button-icon"));
  return button;
}

function treeNodeIconName(node) {
  if (allAssetTypes.includes(node.kind)) {
    return assetIconName(node.kind);
  }
  if (node.kind === "asset-type") {
    return assetIconName(node.id);
  }
  if (node.kind === "project") {
    return "project";
  }
  if (node.kind === "library") {
    return "library";
  }
  if (node.kind === "group" && node.id === "linked-libraries") {
    return "library";
  }
  if (node.kind === "group") {
    return "folder";
  }
  if (node.kind === "project-definition-type") {
    return "folder";
  }
  return "file";
}

function createTreeIcon(node) {
  const frame = makeElement("span", {
    className:
      node.kind === "asset-type" ||
      (node.kind === "group" && node.id === "linked-libraries")
        ? "tree-icon-frame category-icon-frame"
        : "tree-icon-frame",
  });
  frame.appendChild(createIcon(treeNodeIconName(node), "tree-icon"));
  return frame;
}

function assetIconName(assetType) {
  return assetTypeIconNames[assetType] || "file";
}

export { appendOptionalListDetail, assetIconName, bamsPreviewManualStyleId, bamsPreviewState, bamsStepForPreviewElement, bamsStepInspection, bamsStepOpenState, bamsStepPreviewStateKey, closableEditorTabs, closeEditorTabContextMenu, closeEditorTabContextMenuElement, closeTabsMessage, collapsibleCompanionSectionExpanded, configFileIconName, createTreeIcon, editorTabContextMenuActions, editorTabIconName, flattenDetailFields, hasDirtyTabs, hasResultDetails, inspectBamsStepsBackend, loadBamsStepPreviews, makeActionButton, makeCompanionSection, makeIconButton, markBamsStepsStale, materialPreviewForId, maybeRefreshInitialPortPreviewDraft, normalizeBamsInspection, portPreviewGeometryOptionAsset, refreshBamsStepSummary, renderBamsInspectionDiagnostics, renderBamsStepSummaryContent, renderCompanionFields, renderResultSummary, setAllBamsStepsOpen, setCollapsibleCompanionSectionExpanded };
