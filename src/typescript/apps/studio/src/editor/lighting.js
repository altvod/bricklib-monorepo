import { normalizedMaterializedBrickDraft } from "../foundation.js";
import { lightingPresetDraft, cameraPresetSourceObject, lightingPresetSourceObject, materializedBrickSourceObject, normalizedCameraPresetDraft, normalizedLightingPresetDraft, orderedMaterializedBrickAssignments, scenePresetSourceObject } from "../lighting.js";
import { refreshSceneEdgeSwatches, scenePresetDraft } from "../models.js";
import { cloneScenePresetDraft, normalizedScenePresetDraft } from "../values.js";

export function createLighting({applyStructuredAssetDraft}) {
  function applyMaterializedBrickDraft(tab, draft, status) {
    const normalized = normalizedMaterializedBrickDraft(draft);
    normalized.materials = orderedMaterializedBrickAssignments(tab, normalized);
    applyStructuredAssetDraft(
      tab,
      materializedBrickSourceObject(normalized),
      status,
      {
        draftKey: "materialized-brick",
        normalizedDraft: normalized,
      },
    );
  }

  function applyCameraPresetDraft(tab, draft, status, options = {}) {
    const normalized = normalizedCameraPresetDraft(draft);
    applyStructuredAssetDraft(
      tab,
      cameraPresetSourceObject(normalized),
      status,
      {
        ...options,
        draftKey: "camera-preset",
        normalizedDraft: normalized,
      },
    );
  }

  function applyLightingPresetDraft(tab, draft, status, options = {}) {
    const normalized = normalizedLightingPresetDraft({ ...lightingPresetDraft(tab), ...draft });
    applyStructuredAssetDraft(
      tab,
      lightingPresetSourceObject(normalized),
      status,
      {
        ...options,
        draftKey: "lighting-preset",
        normalizedDraft: normalized,
      },
    );
  }

  function applyScenePresetDraft(tab, draft, status, options = {}) {
    const normalized = normalizedScenePresetDraft(draft);
    applyStructuredAssetDraft(
      tab,
      scenePresetSourceObject(normalized),
      status,
      {
        ...options,
        draftKey: "scene-preset",
        normalizedDraft: normalized,
      },
    );
    refreshSceneEdgeSwatches(tab);
  }

  function updateScenePresetDraft(tab, updater, status, options = {}) {
    const next = cloneScenePresetDraft(scenePresetDraft(tab));
    updater(next);
    applyScenePresetDraft(tab, next, status, options);
  }

  return { applyCameraPresetDraft, applyLightingPresetDraft, applyMaterializedBrickDraft, updateScenePresetDraft };
}
