import { updatePreviewToolbarStatus } from "../preview.js";
import { clearBamsStepAutoRefresh, selectedPreviewMode } from "../foundation.js";
import { visitManualStep } from "./manual-editor.js";
import { previewBatches } from "./preview-batches.js";
import { sendJson } from "../api.ts";
import { previewImageUrl, saveEditorWorkspace } from "../browser.js";
import { tabRequestPayload, tabSourceReady, tabTitle } from "../editing.js";
import { addDetail, editorMode, initializePortPreviewSelections, makeElement, portPreviewState, positionEditorTabContextMenu, resetBamsStepPreviewQueue, stableStringHash, titleCase } from "../foundation.js";
import { createIcon } from "../icons.ts";
import { appendOptionalListDetail, assetIconName, bamsPreviewManualStyleId, bamsPreviewState, bamsStepForPreviewElement, bamsStepInspection, bamsStepOpenState, bamsStepPreviewStateKey, closableEditorTabs, closeEditorTabContextMenu, closeEditorTabContextMenuElement, closeTabsMessage, collapsibleCompanionSectionExpanded, editorTabContextMenuActions, editorTabIconName, hasResultDetails, inspectBamsStepsBackend, loadBamsStepPreviews, markBamsStepsStale, maybeRefreshInitialPortPreviewDraft, normalizeBamsInspection, refreshBamsStepSummary, renderBamsInspectionDiagnostics, renderBamsStepSummaryContent, renderResultSummary, setAllBamsStepsOpen, setCollapsibleCompanionSectionExpanded } from "../preview-controls.js";
import { showError } from "../shell.js";
import { bamsStepRefreshDelayMs, elements, maxConcurrentBamsStepPreviewRequests, state } from "../state.js";
import { bamsAutoRefreshEnabled, setBamsAutoRefreshEnabled } from "../structure.js";
import { captureEditorLeftScroll } from "../tags.js";
import { cleanupClosedTab, previewAvailableForTab, previewCapabilityForTab } from "../values.js";

export function createPreviewControls({redrawPreviewContent, openManualStepPreviewModal, openReferenceItem, renderEditableAssetReference, renderEditor, renderReferenceItem, scheduleEditorPreviewAutoRefresh, syncAndRenderSelection}) {
  function renderBamsCompanion(tab) {
    if (tabSourceReady(tab)) {
      ensureBamsStepInspection(tab);
    }
    const section = makeElement("section", {
      className: "companion-section bams-companion-section",
    });
    const header = makeElement("div", { className: "bams-step-header" });
    header.appendChild(makeElement("h3", { text: "Steps" }));
    const actions = makeElement("div", { className: "companion-action-row" });
    const refresh = makeElement("button", {
      className: "action-button companion-action-button",
      text: "Refresh",
    });
    refresh.type = "button";
    refresh.disabled = !tabSourceReady(tab);
    refresh.dataset.hint = "Update Steps from the current manual without saving.";
    refresh.addEventListener("click", () => {
      refreshBamsStepInspection(tab, "preview").catch(showError);
    });
    const expandAll = makeElement("button", {
      className: "action-button companion-action-button",
      text: "Expand all",
    });
    expandAll.type = "button";
    expandAll.addEventListener("click", () => {
      setAllBamsStepsOpen(tab, bamsStepInspection(tab).steps, true);
      refreshBamsStepPanel(tab);
    });
    const collapseAll = makeElement("button", {
      className: "action-button companion-action-button",
      text: "Collapse all",
    });
    collapseAll.type = "button";
    collapseAll.addEventListener("click", () => {
      setAllBamsStepsOpen(tab, bamsStepInspection(tab).steps, false);
      refreshBamsStepPanel(tab);
    });
    const autoRefresh = makeElement("label", { className: "bams-auto-refresh" });
    const autoRefreshCheckbox = makeElement("input");
    autoRefreshCheckbox.type = "checkbox";
    autoRefreshCheckbox.disabled = !tabSourceReady(tab);
    autoRefresh.dataset.hint = "Refresh Steps after edits in any manual. Turn off to refresh by hand.";
    autoRefreshCheckbox.checked = bamsAutoRefreshEnabled();
    autoRefreshCheckbox.addEventListener("change", () => {
      setBamsAutoRefreshEnabled(autoRefreshCheckbox.checked);
      if (!autoRefreshCheckbox.checked) {
        for (const open of state.openTabs) clearBamsStepAutoRefresh(open);
      }
      if (autoRefreshCheckbox.checked && bamsStepInspection(tab).stale) {
        refreshBamsStepInspection(tab).catch(showError);
      }
    });
    autoRefresh.appendChild(autoRefreshCheckbox);
    autoRefresh.appendChild(makeElement("span", { text: "Auto-refresh" }));
    actions.appendChild(refresh);
    actions.appendChild(expandAll);
    actions.appendChild(collapseAll);
    actions.appendChild(autoRefresh);
    header.appendChild(actions);
    const summary = makeElement("div", { className: "bams-step-summary" });
    summary.dataset.bamsStepSummaryTabId = tab.tabId;
    summary.setAttribute("role", "status");
    summary.appendChild(renderBamsStepSummaryContent(tab));
    header.appendChild(summary);
    section.appendChild(header);
    section.appendChild(renderBamsPreviewControls(tab));
    const frame = makeElement("div", { className: "bams-step-frame" });
    const panel = makeElement("div", { className: "bams-step-panel" });
    panel.dataset.bamsStepPanelTabId = tab.tabId;
    panel.appendChild(renderBamsStepPanelContent(tab));
    frame.appendChild(panel);
    section.appendChild(frame);
    return section;
  }

  function renderBamsPreviewControls(tab) {
    const controls = makeElement("div", { className: "bams-preview-controls" });
    controls.appendChild(
      renderEditableAssetReference(tab, {
        assetType: "manual-style",
        value: bamsPreviewManualStyleId(tab),
        placeholder: "Default manual style",
        onChange: (assetId) => {
          setBamsPreviewManualStyleId(tab, assetId);
        },
        onClear: () => {
          setBamsPreviewManualStyleId(tab, "");
        },
      }),
    );
    return controls;
  }

  function setBamsPreviewManualStyleId(tab, manualStyleId) {
    bamsPreviewState(tab).manualStyleId = manualStyleId || "";
    resetBamsStepPreviewQueue();
    renderEditor();
    queueBamsStepPreviews(tab);
    saveEditorWorkspace();
  }

  function renderBamsStepPanelContent(tab) {
    const fragment = document.createDocumentFragment();
    if (!tabSourceReady(tab)) {
      fragment.appendChild(makeElement("p", { className: "status-line", text: "Loading source..." }));
      return fragment;
    }
    const inspection = bamsStepInspection(tab);
    if (inspection.stale) {
      fragment.appendChild(makeElement("p", {
        className: "status-line",
        text: "Refresh Steps to inspect the edited manual.",
      }));
      return fragment;
    }
    if (inspection.status === "loading") {
      fragment.appendChild(makeElement("p", { className: "status-line", text: "Inspecting steps..." }));
      return fragment;
    }
    if ((inspection.diagnostics || []).length > 0) {
      fragment.appendChild(renderBamsInspectionDiagnostics(inspection.diagnostics));
    }
    const steps = inspection.steps;
    if (steps.length === 0) {
      fragment.appendChild(makeElement("p", { className: "status-line", text: "No steps." }));
      return fragment;
    }
    const list = makeElement("div", { className: "bams-step-list" });
    for (const step of steps) {
      list.appendChild(renderBamsStep(tab, step));
    }
    fragment.appendChild(list);
    return fragment;
  }

  function refreshBamsStepPanel(tab) {
    refreshBamsStepSummary(tab);
    const panel = document.querySelector(
      `[data-bams-step-panel-tab-id="${CSS.escape(tab.tabId)}"]`,
    );
    if (!panel) {
      return;
    }
    panel.replaceChildren(renderBamsStepPanelContent(tab));
    queueBamsStepPreviews(tab);
  }

  function renderBamsStep(tab, step) {
    const openState = bamsStepOpenState(tab);
    const item = makeElement("details", { className: "bams-step" });
    item.open = Boolean(openState[step.key]);
    item.addEventListener("toggle", () => {
      openState[step.key] = item.open;
      queueBamsStepPreviews(tab);
    });
    item.appendChild(
      makeElement("summary", {
        text: `${step.label} · line ${step.line}`,
      }),
    );
    const body = makeElement("div", { className: "bams-step-body" });
    if (tab.primaryView === "editor") {
      const edit = makeElement("button", {className:"action-button", text:"Edit step"});
      edit.onclick = () => visitManualStep(tab, step.index);
      body.appendChild(edit);
    }
    body.appendChild(renderBamsStepPreview(tab, step));
    const metadata = makeElement("details", { className: "companion-disclosure" });
    metadata.open = true;
    metadata.appendChild(makeElement("summary", { text: "Derived metadata" }));
    metadata.appendChild(renderBamsStepMetadata(step));
    body.appendChild(metadata);
    item.appendChild(body);
    return item;
  }

  function renderBamsStepPreview(tab, step) {
    const preview = makeElement("div", { className: "bams-step-preview" });
    preview.dataset.bamsStepPreviewTabId = tab.tabId;
    preview.dataset.bamsStepIndex = String(step.index);
    preview.dataset.bamsStepKey = step.key;
    renderBamsStepPreviewElement(tab, step, preview);
    return preview;
  }

  function renderBamsStepPreviewElement(tab, step, preview) {
    const capability = previewCapabilityForTab(tab);
    if (!previewAvailableForTab(tab)) {
      preview.replaceChildren();
      preview.dataset.previewStatus = capability?.status || "unavailable";
      preview.appendChild(createIcon("scene-preset", "bams-step-preview-icon"));
      preview.appendChild(
        makeElement("span", {
          text:
            capability?.status === "cache-unconfigured"
              ? "Preview cache unavailable"
              : "Preview unavailable",
        }),
      );
      return;
    }
    const key = bamsStepPreviewStateKey(tab, step);
    preview.dataset.bamsStepPreviewStateKey = key;
    const previewState = state.bamsStepPreviewStates[key] || step.preview || {};
    preview.replaceChildren();
    preview.dataset.previewStatus = previewState.status || "pending";
    if (previewState.status === "ready" && previewState.previewUrl) {
      const image = makeElement("img", { className: "bams-step-preview-image" });
      image.src = previewImageUrl(previewState.previewUrl);
      image.alt = `${step.label} preview`;
      if (previewState.renderWidth && previewState.renderHeight) {
        image.style.aspectRatio = `${previewState.renderWidth} / ${previewState.renderHeight}`;
      }
      preview.appendChild(image);
      const zoom = makeElement("button", {
        className: "preview-zoom-button bams-step-preview-zoom-button",
      });
      zoom.type = "button";
      zoom.title = "Open large preview";
      zoom.setAttribute("aria-label", `Open large preview for ${step.label}`);
      zoom.appendChild(createIcon("magnify", "preview-zoom-icon"));
      zoom.addEventListener("click", (event) => {
        event.preventDefault();
        event.stopPropagation();
        openManualStepPreviewModal(tab, step, previewState);
      });
      preview.appendChild(zoom);
      return preview;
    }
    if (previewState.status === "queued" || previewState.status === "rendering") {
      const status = makeElement("div", { className: "asset-preview-status" });
      status.appendChild(makeElement("span", { className: "preview-spinner" }));
      status.appendChild(
        makeElement("span", {
          text: previewState.status === "queued" ? "Queued" : "Rendering...",
        }),
      );
      preview.appendChild(status);
      return;
    }
    preview.appendChild(createIcon("scene-preset", "bams-step-preview-icon"));
    preview.appendChild(
      makeElement("span", {
        text:
          previewState.status === "error"
            ? previewState.message || "Preview error"
            : "Preview pending",
      }),
    );
    if (previewState.status === "error") {
      const retry = makeElement("button", { text: "Retry step" });
      retry.type = "button";
      retry.addEventListener("click", () => {
        delete state.bamsStepPreviewStates[key];
        queueBamsStepPreviews(tab, step.index);
      });
      preview.appendChild(retry);
    }
  }

  function renderBamsStepMetadata(step) {
    const metadata = step.metadata;
    if (!metadata) {
      return makeElement("p", {
        className: "status-line",
        text: "Metadata is unavailable until the source parses.",
      });
    }
    const container = makeElement("div", { className: "bams-step-metadata" });
    const fields = makeElement("dl", { className: "companion-info" });
    addDetail(fields, "Statements", metadata.statement_count ?? 0);
    appendOptionalListDetail(fields, "Assignments", metadata.assignments);
    appendOptionalListDetail(fields, "Functions", metadata.functions);
    appendOptionalListDetail(fields, "Variables", metadata.variables);
    appendOptionalListDetail(fields, "Special refs", metadata.special_references);
    container.appendChild(fields);
    const references = metadata.brick_references || [];
    if (references.length > 0) {
      const referenceList = makeElement("div", { className: "bams-reference-list" });
      referenceList.appendChild(makeElement("h4", { text: "Brick references" }));
      for (const reference of references) {
        referenceList.appendChild(renderBamsBrickReference(reference));
      }
      container.appendChild(referenceList);
    }
    return container;
  }

  function renderBamsBrickReference(reference) {
    const row = makeElement("div", { className: "bams-reference-row" });
    if (reference.resolved) {
      row.appendChild(renderCompanionReferenceButton(reference, "materialized-brick"));
    } else {
      row.appendChild(createIcon("materialized-brick", "companion-reference-icon"));
      row.appendChild(
        makeElement("span", {
          className: "companion-row-title",
          text: reference.raw_value || reference.alias || reference.asset_id || "-",
        }),
      );
    }
    row.appendChild(
      makeElement("span", {
        className: `bams-reference-state${reference.resolved ? " resolved" : " unresolved"}`,
        text: reference.resolved ? "Resolved" : reference.message || "Unresolved",
      }),
    );
    return row;
  }

  function handleSourceEditorInput(tab) {
    tab.companionState?.composition?.changed?.();
    updatePreviewToolbarStatus(tab);
    scheduleEditorPreviewAutoRefresh(tab);
    if (editorMode(tab) === "bams-script") {
      resetBamsStepPreviewQueue();
      markBamsStepsStale(tab);
      refreshBamsStepPanel(tab);
      if (bamsAutoRefreshEnabled()) {
        scheduleBamsStepAutoRefresh(tab);
      }
    }
  }

  function ensureBamsStepInspection(tab) {
    if (!tabSourceReady(tab)) {
      return;
    }
    const inspection = bamsStepInspection(tab);
    if (inspection.status === "initial") {
      refreshBamsStepInspection(tab).catch(showError);
    } else if (inspection.stale && bamsAutoRefreshEnabled()) {
      scheduleBamsStepAutoRefresh(tab);
    }
  }

  async function refreshBamsStepInspection(tab, renderRole = "automatic") {
    if (!tabSourceReady(tab)) {
      return;
    }
    tab.companionState ||= {};
    clearBamsStepAutoRefresh(tab);
    const content = tab.content;
    const requestId = `${Date.now()}:${Math.random()}`;
    tab.companionState.bamsInspectionRequestId = requestId;
    const currentInspection = bamsStepInspection(tab);
    currentInspection.source = "backend";
    currentInspection.status = "loading";
    currentInspection.content = content;
    currentInspection.stale = false;
    refreshBamsStepPanel(tab);

    let inspection;
    try {
      const payload = await inspectBamsStepsBackend(tab, content);
      if (
        tab.companionState.bamsInspectionRequestId !== requestId ||
        content !== tab.content
      ) {
        return;
      }
      inspection = normalizeBamsInspection(payload, content, tab.content);
    } catch (error) {
      if (
        tab.companionState.bamsInspectionRequestId !== requestId ||
        content !== tab.content
      ) {
        return;
      }
      inspection = {
        source: "backend",
        status: "error",
        stale: content !== tab.content,
        content,
        steps: currentInspection.steps || [],
        diagnostics: [
          {
            severity: "error",
            message: error.message || "Could not inspect manual steps.",
            line: null,
            column: null,
          },
        ],
        refreshedAt: Date.now(),
      };
    }
    const openState = bamsStepOpenState(tab);
    const nextOpenState = {};
    for (const step of inspection.steps) {
      nextOpenState[step.key] = Boolean(openState[step.key]);
    }
    tab.companionState.bamsStepsOpen = nextOpenState;
    inspection.renderRole = renderRole;
    tab.companionState.bamsInspection = inspection;
    refreshBamsStepPanel(tab);
  }

  function queueBamsStepPreviews(tab, retryIndex = null) {
    if (!tabSourceReady(tab)) {
      return;
    }
    const inspection = bamsStepInspection(tab);
    if (inspection.status !== "ready" || inspection.stale || !previewAvailableForTab(tab)) {
      return;
    }
    const elements = [
      ...document.querySelectorAll(
        `[data-bams-step-preview-tab-id="${CSS.escape(tab.tabId)}"]`,
      ),
    ];
    if (elements.length === 0) {
      return;
    }
    const openState = bamsStepOpenState(tab);
    const manualStyleId = bamsPreviewManualStyleId(tab);
    const steps = [];
    const keys = [];
    for (const element of elements) {
      const step = bamsStepForPreviewElement(tab, element);
      if (!step || (retryIndex !== null && step.index !== retryIndex)) {
        continue;
      }
      renderBamsStepPreviewElement(tab, step, element);
      const key = bamsStepPreviewStateKey(tab, step);
      const previewState = state.bamsStepPreviewStates[key];
      if (
        previewState?.status === "error" ||
        previewState?.status === "ready" ||
        previewState?.status === "rendering" ||
        state.bamsStepPreviewQueuedKeys.has(key)
      ) {
        continue;
      }
      steps.push(step);
      keys.push(key);
    }
    for (const key of keys) {
      state.bamsStepPreviewStates[key] = { status: "queued" };
      state.bamsStepPreviewQueuedKeys.add(key);
      refreshBamsStepPreviewDisplays(key);
    }
    const jobs = previewBatches(steps, keys).map((batch) => ({
      ...batch,
      tabId: tab.tabId,
      assetRef: tab.asset?.asset_ref || null,
      content: inspection.content,
      renderRole: inspection.renderRole,
      manualStyleId,
    }));
    if (retryIndex !== null) {
      state.bamsStepPreviewQueue.unshift(...jobs);
    } else {
      state.bamsStepPreviewQueue.push(...jobs);
      const priority = (job) => Number(job.tabId === tab.tabId &&
        job.steps.some((step) => openState[step.key]));
      state.bamsStepPreviewQueue.sort((a, b) => priority(b) - priority(a));
    }
    runBamsStepPreviewQueue();
  }

  function runBamsStepPreviewQueue() {
    while (
      state.bamsStepPreviewJobs.size < maxConcurrentBamsStepPreviewRequests &&
      state.bamsStepPreviewQueue.length > 0
    ) {
      const job = state.bamsStepPreviewQueue.shift();
      for (const key of job.keys) {
        state.bamsStepPreviewQueuedKeys.delete(key);
        state.bamsStepPreviewStates[key] = { status: "rendering" };
        refreshBamsStepPreviewDisplays(key);
      }
      const generation = state.bamsStepPreviewGeneration;
      job.controller = new AbortController();
      state.bamsStepPreviewJobs.add(job);
      loadBamsStepPreviews(job)
        .then((payload) => {
          if (generation !== state.bamsStepPreviewGeneration || job.controller.signal.aborted) {
            return;
          }
          const previewsByIndex = new Map(
            (payload.previews || []).map((preview) => [preview.step_index, preview]),
          );
          job.steps.forEach((step, index) => {
            const key = job.keys[index];
            const preview = previewsByIndex.get(step.index);
            state.bamsStepPreviewStates[key] =
              preview?.status === "ready" && preview.preview_url
                ? {
                    status: "ready",
                    previewUrl: preview.preview_url,
                    previewWidth: preview.preview_width,
                    previewHeight: preview.preview_height,
                    renderWidth: preview.render_width,
                    renderHeight: preview.render_height,
                  }
                : {
                    status: "error",
                    message:
                      preview?.message || payload.message || "Preview unavailable",
                  };
          });
        })
        .catch((error) => {
          if (generation !== state.bamsStepPreviewGeneration || job.controller.signal.aborted) {
            return;
          }
          for (const key of job.keys) {
            state.bamsStepPreviewStates[key] = {
              status: "error",
              message: error.message || "Preview error",
            };
          }
        })
        .finally(() => {
          state.bamsStepPreviewJobs.delete(job);
          if (generation !== state.bamsStepPreviewGeneration) {
            return;
          }
          for (const key of job.keys) {
            refreshBamsStepPreviewDisplays(key);
          }
          runBamsStepPreviewQueue();
        });
    }
  }

  function refreshBamsStepPreviewDisplays(key) {
    document
      .querySelectorAll(`[data-bams-step-preview-state-key="${CSS.escape(key)}"]`)
      .forEach((element) => {
        const tab = state.openTabs.find(
          (candidate) => candidate.tabId === element.dataset.bamsStepPreviewTabId,
        );
        if (!tab) {
          return;
        }
        const step = bamsStepForPreviewElement(tab, element);
        if (step) {
          renderBamsStepPreviewElement(tab, step, element);
        }
      });
  }

  function scheduleBamsStepAutoRefresh(tab) {
    tab.companionState ||= {};
    clearTimeout(tab.companionState.bamsAutoRefreshTimer);
    tab.companionState.bamsAutoRefreshTimer = setTimeout(() => {
      if (bamsAutoRefreshEnabled()) refreshBamsStepInspection(tab).catch(showError);
    }, bamsStepRefreshDelayMs);
  }

  function makeCollapsibleCompanionSection(tab, key, title, defaultExpanded = false) {
    const expanded = collapsibleCompanionSectionExpanded(tab, key, defaultExpanded);
    const section = makeElement("section", {
      className: `companion-section collapsible-companion-section${
        expanded ? " expanded" : " collapsed"
      }`,
    });
    const toggle = makeElement("button", {
      className: "collapsible-companion-section-toggle",
    });
    toggle.type = "button";
    toggle.setAttribute("aria-expanded", String(expanded));
    toggle.setAttribute(
      "aria-label",
      `${expanded ? "Collapse" : "Expand"} ${title}`,
    );
    toggle.appendChild(createIcon(expanded ? "minus" : "plus", "collapsible-companion-section-icon"));
    toggle.appendChild(makeElement("span", { text: title }));
    toggle.addEventListener("click", () => {
      setCollapsibleCompanionSectionExpanded(tab, key, !expanded);
      captureEditorLeftScroll(tab);
      renderEditor();
      saveEditorWorkspace();
    });
    section.appendChild(toggle);
    const body = makeElement("div", { className: "collapsible-companion-section-content" });
    if (expanded) {
      section.appendChild(body);
    }
    return { section, body, expanded };
  }

  function ensurePortMatchOptions(tab) {
    const preview = portPreviewState(tab);
    const contentHash = stableStringHash(tab.content);
    if (
      preview.optionsStatus === "loading" &&
      preview.optionsLoadingContentHash === contentHash
    ) {
      return;
    }
    if ((preview.options || preview.optionsStatus === "error") && preview.optionsContentHash === contentHash) {
      return;
    }
    preview.optionsStatus = "loading";
    preview.optionsLoadingContentHash = contentHash;
    preview.optionsError = null;
    sendJson("/api/previews/brick-geometry/ports/options", tabRequestPayload(tab))
      .then((payload) => {
        if (
          stableStringHash(tab.content) !== contentHash ||
          preview.optionsLoadingContentHash !== contentHash
        ) {
          return;
        }
        preview.options = payload;
        preview.optionsStatus = payload.status || "ready";
        preview.optionsContentHash = contentHash;
        preview.optionsLoadingContentHash = null;
        initializePortPreviewSelections(tab, payload.groups || []);
        maybeRefreshInitialPortPreviewDraft(tab);
        if (selectedPreviewMode(tab) === "ports") {
          updatePreviewToolbarStatus(tab);
          redrawPreviewContent(tab);
        }
        saveEditorWorkspace();
      })
      .catch((error) => {
        if (
          stableStringHash(tab.content) !== contentHash ||
          preview.optionsLoadingContentHash !== contentHash
        ) {
          return;
        }
        preview.options = null;
        preview.optionsStatus = "error";
        preview.optionsContentHash = contentHash;
        preview.optionsLoadingContentHash = null;
        preview.optionsError = error.message || "Could not load port matches.";
        if (selectedPreviewMode(tab) === "ports") redrawPreviewContent(tab);
      });
  }

  function renderCompanionReferenceButton(reference, fallbackType) {
    if (!reference) {
      return makeElement("span", { className: "companion-muted", text: "-" });
    }
    const button = makeElement("button", {
      className: `companion-reference${reference.resolved === false ? " unresolved" : ""}`,
    });
    button.type = "button";
    button.disabled = reference.resolved === false;
    button.appendChild(
      createIcon(
        assetIconName(reference.asset_type || fallbackType),
        "companion-reference-icon",
      ),
    );
    button.appendChild(makeElement("span", { text: reference.asset_id || reference.title || "-" }));
    if (reference.resolved !== false) {
      button.addEventListener("click", () => openReferenceItem(reference).catch(showError));
    }
    return button;
  }

  function renderEditorTab(tab) {
    const tabButton = makeElement("button", {
      className: `editor-tab${tab.tabId === state.activeTabId ? " active" : ""}${
        tab.dirty ? " dirty" : ""
      }`,
    });
    tabButton.type = "button";
    tabButton.appendChild(createIcon(editorTabIconName(tab), "editor-tab-icon"));
    tabButton.appendChild(
      makeElement("span", {
        className: "editor-tab-title",
        text: tabTitle(tab),
      }),
    );
    if (tab.dirty) {
      tabButton.appendChild(makeElement("span", { className: "editor-tab-dirty-marker", text: "*" }));
    }
    const closeButton = makeElement("span", {
      className: "editor-tab-close",
    });
    closeButton.dataset.hint = "Close this tab.";
    closeButton.appendChild(createIcon("close-tab", "editor-tab-close-icon"));
    closeButton.addEventListener("click", (event) => {
      event.stopPropagation();
      closeTab(tab.tabId);
    });
    tabButton.appendChild(closeButton);
    tabButton.addEventListener("click", () => {
      state.activeTabId = tab.tabId;
      syncAndRenderSelection();
      renderEditor();
      saveEditorWorkspace();
    });
    tabButton.addEventListener("contextmenu", (event) => {
      event.preventDefault();
      event.stopPropagation();
      openEditorTabContextMenu(tab, event.clientX, event.clientY);
    });
    return tabButton;
  }

  function closeTab(tabId) {
    const tab = state.openTabs.find((candidate) => candidate.tabId === tabId);
    if (!tab) {
      return;
    }
    closeEditorTabs([tab], { singleTab: true });
  }

  function closeEditorTabs(tabs, options = {}) {
    closeEditorTabContextMenu();
    const tabSet = new Set(tabs);
    const closableTabs = state.openTabs.filter(
      (tab) => tabSet.has(tab) && !tab.busy,
    );
    if (closableTabs.length === 0) {
      return false;
    }
    const dirtyTabs = closableTabs.filter((tab) => tab.dirty);
    if (
      dirtyTabs.length > 0 &&
      !options.skipDirtyPrompt &&
      !window.confirm(closeTabsMessage(dirtyTabs, options))
    ) {
      return false;
    }
    const closedIds = new Set(closableTabs.map((tab) => tab.tabId));
    const closedIndexes = closableTabs
      .map((tab) => state.openTabs.indexOf(tab))
      .filter((index) => index >= 0);
    const fallbackIndex = Math.min(...closedIndexes);
    for (const tab of closableTabs) {
      cleanupClosedTab(tab);
    }
    state.openTabs = state.openTabs.filter((tab) => !closedIds.has(tab.tabId));
    if (!state.openTabs.some((tab) => tab.tabId === state.activeTabId)) {
      const nextTab =
        state.openTabs[fallbackIndex] ||
        state.openTabs[fallbackIndex - 1] ||
        state.openTabs[state.openTabs.length - 1] ||
        null;
      state.activeTabId = nextTab ? nextTab.tabId : null;
    }
    syncAndRenderSelection();
    renderEditor();
    saveEditorWorkspace();
    return true;
  }

  function openEditorTabContextMenu(tab, x, y) {
    state.editorTabContextMenu = { tabId: tab.tabId, x, y };
    renderEditorTabContextMenu();
  }

  function renderEditorTabContextMenu() {
    closeEditorTabContextMenuElement();
    const menuState = state.editorTabContextMenu;
    const anchorTab = state.openTabs.find((tab) => tab.tabId === menuState?.tabId);
    if (!anchorTab) {
      state.editorTabContextMenu = null;
      return;
    }
    const menu = makeElement("div", { className: "editor-tab-context-menu" });
    menu.setAttribute("role", "menu");
    menu.addEventListener("click", (event) => event.stopPropagation());
    menu.addEventListener("contextmenu", (event) => event.preventDefault());
    for (const action of editorTabContextMenuActions(anchorTab)) {
      const targets = closableEditorTabs(action.tabs);
      const button = makeElement("button", {
        className: "editor-tab-context-menu-item",
        text: action.label,
      });
      button.type = "button";
      button.setAttribute("role", "menuitem");
      button.disabled = targets.length === 0;
      button.addEventListener("click", (event) => {
        event.stopPropagation();
        closeEditorTabContextMenu();
        closeEditorTabs(targets, { skipDirtyPrompt: action.skipDirtyPrompt });
      });
      menu.appendChild(button);
    }
    document.body.appendChild(menu);
    state.editorTabContextMenuElement = menu;
    positionEditorTabContextMenu(menu, menuState.x, menuState.y);
  }

  function renderEditorTabsOnly() {
    const currentScroll = elements.editorTabs.scrollLeft;
    elements.editorTabs.replaceChildren();
    for (const tab of state.openTabs) {
      elements.editorTabs.appendChild(renderEditorTab(tab));
    }
    elements.editorTabs.scrollLeft = currentScroll;
  }

  function renderDiagnostics(tab) {
    const panel = makeElement("section", { className: "diagnostics-panel" });
    panel.appendChild(
      makeElement("h3", {
        text: tab.status || "Diagnostics",
      }),
    );
    panel.appendChild(renderResultSummary(tab));
    const resultDetails = renderResultDetails(tab);
    if (resultDetails) {
      panel.appendChild(resultDetails);
    }
    if (!tab.diagnostics || tab.diagnostics.length === 0) {
      panel.appendChild(makeElement("p", { className: "status-line", text: "No diagnostics." }));
      return panel;
    }
    for (const severity of ["error", "warning", "info"]) {
      const diagnostics = tab.diagnostics.filter(
        (diagnostic) => diagnostic.severity === severity,
      );
      if (diagnostics.length === 0) {
        continue;
      }
      const group = makeElement("div", {
        className: `diagnostic-group ${severity}`,
      });
      group.appendChild(
        makeElement("h4", {
          text: `${titleCase(severity)}s (${diagnostics.length})`,
        }),
      );
      const list = makeElement("ul");
      for (const diagnostic of diagnostics) {
        const item = makeElement("li", {
          className: `diagnostic ${diagnostic.severity}`,
          text: diagnostic.message,
        });
        if (diagnostic.field_path) {
          item.appendChild(makeElement("small", { text: ` (${diagnostic.field_path})` }));
        }
        if (diagnostic.line || diagnostic.column) {
          const location = [
            diagnostic.line ? `line ${diagnostic.line}` : null,
            diagnostic.column ? `column ${diagnostic.column}` : null,
          ]
            .filter(Boolean)
            .join(", ");
          item.appendChild(makeElement("small", { text: ` (${location})` }));
        }
        list.appendChild(item);
      }
      group.appendChild(list);
      panel.appendChild(group);
    }
    return panel;
  }

  function renderResultDetails(tab) {
    const result = tab.lastResult;
    if (!hasResultDetails(result)) {
      return null;
    }
    const section = makeElement("div", { className: "result-details" });
    if (result.idChanged) {
      const group = makeElement("div", { className: "result-detail-group" });
      group.appendChild(makeElement("h4", { text: "ID Change" }));
      const details = makeElement("dl", { className: "result-info" });
      addDetail(details, "Original", result.originalId || "-");
      addDetail(details, "Updated", result.updatedId || "-");
      group.appendChild(details);
      section.appendChild(group);
    }
    if (result.sourcePathName && result.targetPathName) {
      const group = makeElement("div", { className: "result-detail-group" });
      group.appendChild(
        makeElement("h4", {
          text:
            result.sourcePathKind === "directory"
              ? "Source Directory Rename"
              : "Source Filename Rename",
        }),
      );
      const details = makeElement("dl", { className: "result-info" });
      addDetail(details, "From", result.sourcePathName);
      addDetail(details, "To", result.targetPathName);
      group.appendChild(details);
      section.appendChild(group);
    }
    if ((result.updatedFiles || []).length > 0) {
      const group = makeElement("div", { className: "result-detail-group" });
      group.appendChild(makeElement("h4", { text: `Updated Files (${result.updatedFiles.length})` }));
      const list = makeElement("div", { className: "result-list" });
      for (const file of result.updatedFiles) {
        list.appendChild(renderUpdatedFileItem(file));
      }
      group.appendChild(list);
      section.appendChild(group);
    }
    if ((result.updatedReferences || []).length > 0) {
      const group = makeElement("div", { className: "result-detail-group" });
      group.appendChild(
        makeElement("h4", {
          text: `Updated References (${result.updatedReferences.length})`,
        }),
      );
      const list = makeElement("div", { className: "reference-list" });
      for (const item of result.updatedReferences) {
        list.appendChild(renderReferenceItem(item));
      }
      group.appendChild(list);
      section.appendChild(group);
    }
    if ((result.affectedAssets || []).length > 0) {
      const group = makeElement("div", { className: "result-detail-group" });
      group.appendChild(
        makeElement("h4", {
          text: `Affected Assets (${result.affectedAssets.length})`,
        }),
      );
      const list = makeElement("div", { className: "reference-list" });
      for (const item of result.affectedAssets) {
        list.appendChild(renderReferenceItem(item));
      }
      group.appendChild(list);
      section.appendChild(group);
    }
    return section;
  }

  function renderUpdatedFileItem(file) {
    const item = makeElement("div", { className: "updated-file-item" });
    item.appendChild(createIcon("file", "reference-item-icon"));
    item.appendChild(
      makeElement("span", {
        className: "updated-file-name",
        text: file.source_filename || file.source_file || "-",
      }),
    );
    if (file.reason) {
      item.appendChild(makeElement("span", { className: "updated-file-reason", text: file.reason }));
    }
    if (file.node) {
      item.appendChild(renderReferenceItem(file.node));
    }
    return item;
  }

  return { closeTab, ensurePortMatchOptions, handleSourceEditorInput, makeCollapsibleCompanionSection, queueBamsStepPreviews, renderBamsCompanion, renderBamsStepPreviewElement, renderCompanionReferenceButton, renderDiagnostics, renderEditorTab, renderEditorTabsOnly };
}
