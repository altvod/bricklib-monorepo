import { cloneDocumentExportProfileDraft, cloneVideoExportProfileDraft, documentExportProfileDraft, documentExportProfileSourceObject, materialSourceObject, normalizedVariableDraft, refreshMaterialPreviewSummaries, variableSourceObject, videoExportProfileDraft } from "../assets.js";
import { normalizeVideoExportProfileDraft, normalizedDocumentExportProfileDraft, normalizedMaterialDraft } from "../foundation.js";
import { captureEditorLeftScroll } from "../tags.js";
import { cloneMaterialDraft, materialDraft, videoExportProfileSourceObject } from "../values.js";

export function createAssets({applyStructuredAssetDraft}) {
  function updateMaterialDraft(tab, updater, status, options = {}) {
    const next = cloneMaterialDraft(materialDraft(tab));
    updater(next);
    applyMaterialDraft(tab, next, status, options);
  }

  function applyMaterialDraft(tab, draft, status, options = {}) {
    const normalized = normalizedMaterialDraft(draft);
    applyStructuredAssetDraft(
      tab,
      materialSourceObject(normalized),
      status,
      { ...options, draftKey: "material", normalizedDraft: normalized },
    );
    refreshMaterialPreviewSummaries(tab);
  }

  function applyVariableDraft(tab, draft, status, options = {}) {
    const normalized = normalizedVariableDraft(draft);
    applyStructuredAssetDraft(
      tab,
      variableSourceObject(normalized),
      status,
      { ...options, draftKey: "variable-definition", normalizedDraft: normalized },
    );
    if (options.rerender !== false) {
      captureEditorLeftScroll(tab);
    }
  }

  function updateDocumentExportProfileDraft(tab, updater, status, options = {}) {
    const next = cloneDocumentExportProfileDraft(documentExportProfileDraft(tab));
    updater(next);
    applyDocumentExportProfileDraft(tab, next, status, options);
  }

  function applyDocumentExportProfileDraft(tab, draft, status, options = {}) {
    const normalized = normalizedDocumentExportProfileDraft(draft);
    applyStructuredAssetDraft(
      tab,
      documentExportProfileSourceObject(normalized),
      status,
      {
        ...options,
        draftKey: "document-export-profile",
        normalizedDraft: normalized,
      },
    );
  }

  function updateVideoExportProfileDraft(tab, updater, status, options = {}) {
    const next = cloneVideoExportProfileDraft(videoExportProfileDraft(tab));
    updater(next);
    applyVideoExportProfileDraft(tab, next, status, options);
  }

  function applyVideoExportProfileDraft(tab, draft, status, options = {}) {
    const normalized = normalizeVideoExportProfileDraft(draft);
    applyStructuredAssetDraft(
      tab,
      videoExportProfileSourceObject(normalized),
      status,
      { ...options, draftKey: "video-export-profile", normalizedDraft: normalized },
    );
  }

  return { applyVariableDraft, updateDocumentExportProfileDraft, updateMaterialDraft, updateVideoExportProfileDraft };
}
