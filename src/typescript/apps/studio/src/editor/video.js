import { manualStyleDetailDataFromDraft, manualStyleSourceObject } from "../manuals.js";
import { cloneManualAnimationStyleDraft, manualAnimationStyleDraft, normalizeManualAnimationStyleDraft, normalizedManualStyleDraft } from "../models.js";
import { captureEditorLeftScroll } from "../tags.js";
import { cloneManualStyleDraft, cloneVideoDraft, manualAnimationStyleDetailDataFromDraft, manualAnimationStyleSourceObject, manualStyleDraft, normalizeVideoDraft, videoDetailDataFromDraft, videoDraft, videoSourceObject } from "../video.js";

export function createVideo({applyStructuredAssetDraft}) {
  function updateManualAnimationStyleDraft(tab, updater, status, options = {}) {
    const next = cloneManualAnimationStyleDraft(manualAnimationStyleDraft(tab));
    updater(next);
    applyManualAnimationStyleDraft(tab, next, status, options);
  }

  function applyManualAnimationStyleDraft(tab, draft, status, options = {}) {
    const normalized = normalizeManualAnimationStyleDraft(draft);
    applyStructuredAssetDraft(
      tab,
      manualAnimationStyleSourceObject(normalized),
      manualAnimationStyleDetailDataFromDraft(tab, normalized),
      status,
      {
        ...options,
        draftKey: "manual-animation-style",
        normalizedDraft: normalized,
      },
    );
  }

  function updateManualAnimationTagOverride(
    tab,
    index,
    updater,
    status,
    options = {},
  ) {
    updateManualAnimationStyleDraft(
      tab,
      (next) => {
        updater(next.tagOverrides[index]);
      },
      status,
      options,
    );
  }

  function updateVideoDraft(tab, updater, status, options = {}) {
    const next = cloneVideoDraft(videoDraft(tab));
    updater(next);
    applyVideoDraft(tab, next, status, options);
  }

  function applyVideoDraft(tab, draft, status, options = {}) {
    const normalized = normalizeVideoDraft(draft);
    applyStructuredAssetDraft(
      tab,
      videoSourceObject(normalized),
      videoDetailDataFromDraft(tab, normalized),
      status,
      { ...options, draftKey: "video", normalizedDraft: normalized },
    );
  }

  function updateVideoClip(tab, clipIndex, updater, status, options = {}) {
    updateVideoDraft(
      tab,
      (next) => {
        updater(next.clips[clipIndex]);
      },
      status,
      options,
    );
  }

  function updateVideoLayer(
    tab,
    clipIndex,
    layerIndex,
    updater,
    status,
    options = {},
  ) {
    updateVideoClip(
      tab,
      clipIndex,
      (next) => {
        updater(next.layers[layerIndex]);
      },
      status,
      options,
    );
  }

  function updateManualStyleDraft(tab, updater, status, options = {}) {
    const next = cloneManualStyleDraft(manualStyleDraft(tab));
    updater(next);
    applyManualStyleDraft(tab, next, status, options);
  }

  function applyManualStyleDraft(tab, draft, status, options = {}) {
    const shouldRerender = options.rerender !== false;
    if (shouldRerender) {
      captureEditorLeftScroll(tab);
    }
    const normalized = normalizedManualStyleDraft(draft);
    applyStructuredAssetDraft(
      tab,
      manualStyleSourceObject(normalized),
      manualStyleDetailDataFromDraft(tab, normalized),
      status,
      {
        ...options,
        rerender: shouldRerender,
        draftKey: "manual-style",
        normalizedDraft: normalized,
      },
    );
  }

  return { updateManualAnimationStyleDraft, updateManualAnimationTagOverride, updateManualStyleDraft, updateVideoClip, updateVideoDraft, updateVideoLayer };
}
