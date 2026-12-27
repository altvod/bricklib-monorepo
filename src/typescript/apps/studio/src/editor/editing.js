import { appendExternalApps } from "../external-apps.js";
import { renderStash, cancelStashPreview } from "../stashes.js";
import { submitGeometry, revertGeometry, renderModels } from "../model-browser.js";
import { waitForPendingStructuredSource } from "../drafts.js";
import { sendJson } from "../api.ts";
import { saveEditorWorkspace } from "../browser.js";
import { applyEditResult, applyRequestError, editorModeClass, normalizedPrimaryView, previewPaneAvailableForTab, refreshAffectedOpenTabs, showDiagnosticsIfMeaningful, stagedUpdatePayload } from "../editing.js";
import { activeTab, clearStructuredDraftCaches, clearTagCloudLayoutObserver, editorMode, isTagCloudTab, makeElement, nextSourceDraftSequence, resetMetadataDrafts } from "../foundation.js";
import { restoreStudioDraft, reloadTabSource, updateTabAfterAssetMutation } from "../models.js";
import { resetPreviewQueue, resetPreviewStatesForAsset } from "../preview.js";
import { makeActionButton } from "../preview-controls.js";
import { assetOwnerLabel } from "../references.js";
import { showError } from "../shell.js";
import { elements, state } from "../state.js";
import { captureActiveEditorScroll, restoreActiveEditorScroll, restoreScrollPosition, scheduleTagCloudLayout, tagCloudEntries, taggableAssetCount } from "../tags.js";
import { applyAssetTagState, loadAssetAnnotations, previewCapabilityForTab, resetBamsStepInspection, syncTabDirty } from "../values.js";

export function createEditing({handleSourceEditorInput, initializeAssetPreviewsIn, initializeBamsStepPreviewsIn, openStagedActionModal, reloadProjectData, renderActiveModal, renderEditorTab, renderEditorTabsOnly, renderEditorTitle, renderEditorWorkspace, renderPrimaryEditorView, renderTagCloudPanel, syncAndRenderSelection}) {
  async function reloadActiveTab() {
    const tab = activeTab();
    if (!tab || tab.busy) {
      return;
    }
    if (tab.dirty) {
      openStagedActionModal(tab, "reload");
      return;
    }
    await performReloadActiveTab(tab);
  }

  async function performReloadActiveTab(tab) {
    tab.busy = true;
    tab.status = "Reloading...";
    nextSourceDraftSequence(tab);
    renderEditor();
    try {
      await reloadTabSource(tab);
      handleSourceEditorInput(tab);
    } finally {
      tab.busy = false;
      resetMetadataDrafts(tab);
      syncTabDirty(tab);
      renderEditor();
      saveEditorWorkspace();
    }
  }

  function revertActiveTab() {
    const tab = activeTab();
    if (!tab || tab.busy || !tab.dirty) {
      return;
    }
    if (tab.creation) return revertGeometry(tab);
    openStagedActionModal(tab, "revert");
  }

  async function performRevertActiveTab(tab) {
    nextSourceDraftSequence(tab);
    tab.content = tab.originalContent;
    tab.sourceNeedsParsing = false;
    delete tab.sourceParseError;
    clearStructuredDraftCaches(tab);
    if (tab.originalDetails) tab.details = tab.originalDetails;
    if (tab.originalTags) applyAssetTagState(tab, tab.originalTags);
    resetMetadataDrafts(tab);
    resetBamsStepInspection(tab);
    syncTabDirty(tab);
    if (["studio-config", "cli-config"].includes(tab.fileRef?.kind)) await restoreStudioDraft(tab);
    tab.status = "Reverted.";
    handleSourceEditorInput(tab);
    renderEditor();
    renderEditorTabsOnly();
    saveEditorWorkspace();
  }

  async function runAssetAction(action) {
    const tab = activeTab();
    if (!tab || tab.busy) {
      return;
    }
    if (tab.creation) return submitGeometry(tab, action === "save");
    if (tab.pendingStructuredSourcePromise) {
      try {
        await waitForPendingStructuredSource(tab);
      } catch {
        return;
      }
      if (tab.busy || activeTab() !== tab) return;
    }
    if (tab.dirty) {
      openStagedActionModal(tab, action);
      return;
    }
    if (action === "save") await performSaveActiveTab(tab);
    else await performCheckActiveTab(tab);
  }

  function checkActiveTab() {
    return runAssetAction("check");
  }

  function saveActiveTab() {
    return runAssetAction("save");
  }

  async function performCheckActiveTab(tab) {
    tab.busy = true;
    tab.status = "Checking...";
    renderEditor();
    try {
      await waitForPendingStructuredSource(tab);
      const endpoint =
        tab.scope === "config-file"
          ? "/api/config-files/check-update"
          : "/api/assets/check-updates";
      const result = await sendJson(endpoint, stagedUpdatePayload(tab));
      applyEditResult(tab, result, "Check complete.", "check");
      showDiagnosticsIfMeaningful(tab);
    } catch (error) {
      applyRequestError(tab, error, "Check failed.");
      tab.primaryView = "diagnostics";
    } finally {
      tab.busy = false;
      renderEditor();
      saveEditorWorkspace();
    }
  }

  async function performSaveActiveTab(tab) {
    tab.busy = true;
    tab.status = "Saving...";
    renderEditor();
    try {
      await waitForPendingStructuredSource(tab);
      const savedTagDraft =
        tab.scope === "asset" && Array.isArray(tab.tagDraft) ? [...tab.tagDraft] : null;
      const endpoint =
        tab.scope === "config-file"
          ? "/api/config-files/save-update"
          : "/api/assets/save-updates";
      const result = await sendJson(endpoint, stagedUpdatePayload(tab));
      applyEditResult(tab, result, result.can_save ? "Saved." : "Save blocked.", "save");
      showDiagnosticsIfMeaningful(tab);
      if (result.can_save) {
        if (tab.scope === "config-file") {
          if (["studio-config", "cli-config"].includes(tab.fileRef.kind)) {
            if (tab.fileRef.kind === "studio-config") resetPreviewQueue();
            tab.studioDraft = result.detail;
            tab.sourceNeedsParsing = false;
          }
          tab.content = result.updated_content;
          tab.originalContent = result.updated_content;
          nextSourceDraftSequence(tab);
          syncTabDirty(tab);
        } else {
          updateTabAfterAssetMutation(tab, result);
        }
        if (tab.scope === "asset") {
          await refreshAffectedOpenTabs(result, tab);
          await loadAssetAnnotations(tab);
          // Referencing bricks can inherit a new finish without changing source.
          if (["material", "brick-geometry", "renderer-preset", "scene-preset", "camera-preset", "lighting-preset"].includes(tab.asset.asset_type)) {
            resetPreviewQueue();
          } else {
            resetPreviewStatesForAsset(tab.asset);
          }
        }
        await reloadProjectData();
        if (tab.scope === "asset" && savedTagDraft) {
          applyAssetTagState(tab, savedTagDraft);
        }
        syncAndRenderSelection({ renderTree: false });
        saveEditorWorkspace();
      }
    } catch (error) {
      applyRequestError(tab, error, "Save failed.");
      tab.primaryView = "diagnostics";
    } finally {
      tab.busy = false;
      renderEditor();
      saveEditorWorkspace();
    }
  }

  function renderEditor() {
    cancelStashPreview();
    if (document.querySelector("#models-panel.active")) renderModels();
    const scrollSnapshot = captureActiveEditorScroll();
    elements.editorTabs.replaceChildren();
    for (const tab of state.openTabs) {
      elements.editorTabs.appendChild(renderEditorTab(tab));
    }

    const active = state.openTabs.find((tab) => tab.tabId === state.activeTabId);
    if (!active) {
      elements.editorContent.innerHTML = "";
      const empty = makeElement("div", { className: "empty-editor" });
      empty.appendChild(makeElement("h2", { text: "No asset selected" }));
      elements.editorContent.appendChild(empty);
      renderActiveModal();
      return;
    }
    if (isTagCloudTab(active)) {
      renderTagCloudEditor(active, scrollSnapshot);
      return;
    }
    clearTagCloudLayoutObserver();

    if (active.scope === "stash") return renderStash(active);
    const activePrimaryView = normalizedPrimaryView(active);
    active.primaryView = activePrimaryView;
    const hasPreviewPane = previewPaneAvailableForTab(active);
    const view = makeElement("div", {
      className: `asset-editor-view ${editorModeClass(active)} editor-primary-${activePrimaryView}${
        hasPreviewPane ? " has-preview-pane" : ""
      }`,
    });
    const activeEditorMode = editorMode(active);
    const previewCapability = previewCapabilityForTab(active);
    view.dataset.editorMode = activeEditorMode;
    view.dataset.previewStatus =
      previewCapability?.status ||
      (state.previewCapabilitiesError ? "capability-error" : "unavailable");
    const header = makeElement("div", { className: "editor-header" });
    const title = makeElement("div");
    title.appendChild(renderEditorTitle(active));
    title.appendChild(
      makeElement("p", {
        text:
          active.scope === "config-file"
            ? `config / ${active.fileRef.kind}`
            : `${assetOwnerLabel(active.asset)} / ${active.asset.asset_type}`,
      }),
    );
    const actions = makeElement("div", { className: "editor-actions" });
    const reloadButton = makeActionButton("reload", "Reload", "refresh");
    reloadButton.type = "button";
    const pendingConfig = ["studio-config", "cli-config"].includes(active.fileRef?.kind) && Boolean(active.pendingStructuredSourcePromise);
    reloadButton.disabled = active.busy || pendingConfig;
    reloadButton.addEventListener("click", () => reloadActiveTab().catch(showError));
    const revertButton = makeActionButton("danger", "Revert", "revert");
    revertButton.type = "button";
    revertButton.disabled = active.busy || !active.dirty || pendingConfig;
    revertButton.addEventListener("click", revertActiveTab);
    const checkButton = makeActionButton(
      "check",
      active.busy && active.status === "Checking..." ? "Checking..." : "Check",
      "check",
    );
    checkButton.type = "button";
    checkButton.disabled = active.busy;
    checkButton.addEventListener("click", () => checkActiveTab().catch(showError));
    const saveButton = makeActionButton(
      "save",
      active.busy && active.status === "Saving..." ? "Saving..." : "Save",
      "save",
    );
    saveButton.type = "button";
    saveButton.disabled = active.busy;
    saveButton.addEventListener("click", () => saveActiveTab().catch(showError));
    appendExternalApps(actions, active);
    if (!active.creation) actions.appendChild(reloadButton);
    actions.appendChild(revertButton);
    actions.appendChild(checkButton);
    actions.appendChild(saveButton);
    if (active.creation) {
      const advance = makeActionButton("save","Save & Next","view-right");
      advance.disabled = active.busy;
      advance.dataset.hint = "Save and reuse this tab for the next missing model under the current filters.";
      advance.onclick = () => submitGeometry(active,true,true);
      actions.append(advance);
      title.querySelector("p").append(" / new");
    }
    header.appendChild(title);
    header.appendChild(actions);
    view.appendChild(header);
    const primaryPanel = renderPrimaryEditorView(active, activePrimaryView);
    view.appendChild(renderEditorWorkspace(active, primaryPanel, hasPreviewPane));
    elements.editorContent.replaceChildren(view);
    restoreActiveEditorScroll(scrollSnapshot);
    initializeAssetPreviewsIn(view);
    initializeBamsStepPreviewsIn(view);
    renderActiveModal();
  }

  function renderTagCloudEditor(tab, scrollSnapshot) {
    const view = makeElement("div", {
      className: "asset-editor-view tag-cloud-view editor-mode-tag-cloud",
    });
    view.dataset.editorMode = "tag-cloud";
    const header = makeElement("div", { className: "editor-header tag-cloud-header" });
    const title = makeElement("div");
    title.appendChild(renderEditorTitle(tab));
    const entries = tagCloudEntries();
    const assetCount = taggableAssetCount();
    title.appendChild(
      makeElement("p", {
        text: `${entries.length} ${entries.length === 1 ? "tag" : "tags"} across ${
          assetCount
        } ${assetCount === 1 ? "asset" : "assets"}`,
      }),
    );
    header.appendChild(title);
    view.appendChild(header);
    view.appendChild(renderTagCloudPanel(entries));
    elements.editorContent.replaceChildren(view);
    restoreScrollPosition(elements.editorContent, scrollSnapshot?.editorContent);
    scheduleTagCloudLayout(view);
    renderActiveModal();
  }

  return { checkActiveTab, performCheckActiveTab, performReloadActiveTab, performRevertActiveTab, performSaveActiveTab, renderEditor, saveActiveTab };
}
