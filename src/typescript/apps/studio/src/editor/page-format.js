import { clonePageFormatDraft, pageFormatDetailDataFromDraft, pageFormatDraft } from "../page-format.js";
import { normalizedPageFormatDraft, pageFormatSourceObject } from "../values.js";

export function createPageFormat({applyStructuredAssetDraft, refreshPageFormatPreviews}) {
  function updatePageFormatDraft(tab, updater, status, options = {}) {
    const next = clonePageFormatDraft(pageFormatDraft(tab));
    updater(next);
    applyPageFormatDraft(tab, next, status, options);
  }

  function applyPageFormatDraft(tab, draft, status, options = {}) {
    const normalized = normalizedPageFormatDraft(draft);
    applyStructuredAssetDraft(
      tab,
      pageFormatSourceObject(normalized),
      pageFormatDetailDataFromDraft(normalized),
      status,
      {
        ...options,
        draftKey: "page-format",
        normalizedDraft: normalized,
      },
    );
    refreshPageFormatPreviews(tab);
  }

  return { updatePageFormatDraft };
}
