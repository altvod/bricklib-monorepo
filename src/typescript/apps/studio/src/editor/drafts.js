import { sendJson } from "../api.ts";
import { saveEditorWorkspace } from "../browser.js";
import { setPendingStructuredDraft, sourceDataWithEffectiveTags, sourceDraftSequence } from "../drafts.js";
import { applyRequestError } from "../editing.js";
import { clearPendingStructuredDraft, clearStructuredDraftCaches, nextSourceDraftSequence } from "../foundation.js";
import { syncTabDirty } from "../values.js";

export function createDrafts({handleSourceEditorInput, renderEditor, renderEditorTabsOnly}) {
  function applyStructuredAssetDraft(
    tab,
    sourceData,
    status,
    options = {},
  ) {
    tab.structuredRenderSequence = (tab.structuredRenderSequence || 0) + 1;
    const sequence = tab.structuredRenderSequence;
    const sourceSequence = nextSourceDraftSequence(tab);
    const draftKey = options.draftKey || null;
    if (draftKey) {
      setPendingStructuredDraft(tab, draftKey, options.normalizedDraft || sourceData);
    }
    tab.status = status;
    tab.lastResult = null;
    const renderPromise = sendJson("/api/assets/render-structured-source", {
      asset_ref: tab.asset.asset_ref,
      detail_data: sourceDataWithEffectiveTags(tab, sourceData),
    });
    const pending = renderPromise
      .then((result) => {
        if (
          tab.structuredRenderSequence !== sequence ||
          sourceDraftSequence(tab) !== sourceSequence
        ) {
          return;
        }
        if (!result.data || !Object.keys(result.data).length) {
          throw new Error("Missing structured editor data.");
        }
        tab.content = result.content;
        tab.details = {
          ...(tab.details || {}),
          data: result.data,
        };
        clearPendingStructuredDraft(tab, draftKey);
        syncTabDirty(tab);
        handleSourceEditorInput(tab);
        if (typeof options.onApplied === "function") {
          options.onApplied(result);
        }
        if (options.rerender !== false) {
          renderEditor();
        }
        renderEditorTabsOnly();
        saveEditorWorkspace();
      })
      .finally(() => {
        if (tab.pendingStructuredSourcePromise === pending) {
          tab.pendingStructuredSourcePromise = null;
        }
      });
    tab.pendingStructuredSourcePromise = pending;
    pending.catch((error) => {
      if (
        tab.structuredRenderSequence !== sequence ||
        sourceDraftSequence(tab) !== sourceSequence
      ) {
        return;
      }
      clearPendingStructuredDraft(tab, draftKey);
      clearStructuredDraftCaches(tab);
      applyRequestError(tab, error, "Structured source update failed.");
      tab.primaryView = "diagnostics";
      renderEditor();
    });
    if (options.rerender !== false) {
      renderEditor();
    }
    renderEditorTabsOnly();
    saveEditorWorkspace();
  }

  return { applyStructuredAssetDraft };
}
