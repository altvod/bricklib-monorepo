import { brickGeometryConnectionDropMode, brickGeometryConnectionDropPayload, brickGeometryConnectionRowDropIndex, brickGeometryConnectionRowDropMode, brickGeometryDraft, brickGeometrySourceObject, cacheBrickGeometryDraft, connectionPortDetailDataFromDraft, connectionPortSourceObject, connectionPrimitiveDetailDataFromDraft, connectionPrimitiveSourceObject, copyBrickGeometryConnection, insertBrickGeometryConnection, moveBrickGeometryConnection, normalizedConnectionPortDraft, normalizedConnectionPrimitiveDraft, normalizedTransformTemplateDraft, transformTemplateDetailDataFromDraft, transformTemplateSourceObject } from "../geometry.js";
import { brickGeometryDetailDataFromDraft } from "../models.js";
import { assetDropPayload } from "../structure.js";
import { normalizedBrickGeometryDraft } from "../values.js";

export function createGeometry({applyStructuredAssetDraft}) {
  function applyTransformTemplateDraft(tab, draft, status, options = {}) {
    const normalized = normalizedTransformTemplateDraft(draft);
    applyStructuredAssetDraft(
      tab,
      transformTemplateSourceObject(normalized),
      transformTemplateDetailDataFromDraft(normalized),
      status,
      {
        ...options,
        draftKey: "transform-template",
        normalizedDraft: normalized,
      },
    );
  }

  function applyBrickGeometryDraft(tab, draft, status, options = {}) {
    const normalized = normalizedBrickGeometryDraft(draft);
    applyStructuredAssetDraft(
      tab,
      brickGeometrySourceObject(normalized),
      brickGeometryDetailDataFromDraft(tab, normalized),
      status,
      {
        ...options,
        draftKey: "brick-geometry",
        normalizedDraft: normalized,
        onApplied: (result) => {
          cacheBrickGeometryDraft(tab, normalized);
          if (typeof options.onApplied === "function") {
            options.onApplied(result);
          }
        },
      },
    );
    cacheBrickGeometryDraft(tab, normalized);
  }

  function setupBrickGeometryConnectionDropTarget(zone, tab, draft, index, options = {}) {
    const leaveTarget = () => {
      zone.classList.remove("drag-over", "drag-rejected");
    };
    const dropMode = (event) => brickGeometryConnectionDropMode(event, tab);
    const internalDropBehavior = options.internalDropBehavior || "move";
    zone.addEventListener("dragenter", (event) => {
      const mode = dropMode(event);
      if (!mode) {
        return;
      }
      zone.classList.toggle("drag-over", mode !== "rejected");
      zone.classList.toggle("drag-rejected", mode === "rejected");
    });
    zone.addEventListener("dragover", (event) => {
      const mode = dropMode(event);
      if (!mode) {
        return;
      }
      if (mode !== "rejected") {
        event.preventDefault();
        event.dataTransfer.dropEffect =
          mode === "move" && internalDropBehavior === "copy" ? "copy" : mode;
      } else {
        event.dataTransfer.dropEffect = "none";
      }
      zone.classList.toggle("drag-over", mode !== "rejected");
      zone.classList.toggle("drag-rejected", mode === "rejected");
    });
    zone.addEventListener("dragleave", (event) => {
      if (!zone.contains(event.relatedTarget)) {
        leaveTarget();
      }
    });
    zone.addEventListener("drop", (event) => {
      const mode = dropMode(event);
      leaveTarget();
      if (!mode || mode === "rejected") {
        return;
      }
      event.preventDefault();
      event.stopPropagation();
      if (mode === "move") {
        const payload = brickGeometryConnectionDropPayload(event);
        if (!payload || payload.tabId !== tab.tabId) {
          return;
        }
        const currentDraft = brickGeometryDraft(tab);
        const targetIndex =
          internalDropBehavior === "copy" ? currentDraft.connections.length : index;
        applyBrickGeometryDraft(
          tab,
          internalDropBehavior === "copy"
            ? copyBrickGeometryConnection(currentDraft, payload.index, targetIndex)
            : moveBrickGeometryConnection(currentDraft, payload.index, targetIndex),
          internalDropBehavior === "copy"
            ? "Connection port copied."
            : "Connection port moved.",
        );
        return;
      }
      const payload = assetDropPayload(event);
      if (!payload || payload.asset_type !== "connection-port") {
        return;
      }
      const currentDraft = brickGeometryDraft(tab);
      applyBrickGeometryDraft(
        tab,
        insertBrickGeometryConnection(currentDraft, index, payload.asset_id),
        "Connection port added.",
      );
    });
  }

  function setupBrickGeometryConnectionRowDropTarget(row, tab, draft, index) {
    const leaveTarget = () => {
      row.classList.remove("drag-over", "drag-rejected");
    };
    const dropMode = (event) => brickGeometryConnectionRowDropMode(event, tab);
    row.addEventListener("dragenter", (event) => {
      const mode = dropMode(event);
      if (!mode) {
        return;
      }
      row.classList.toggle("drag-over", mode !== "rejected");
      row.classList.toggle("drag-rejected", mode === "rejected");
    });
    row.addEventListener("dragover", (event) => {
      const mode = dropMode(event);
      if (!mode) {
        return;
      }
      if (mode !== "rejected") {
        event.preventDefault();
        event.dataTransfer.dropEffect = mode;
      } else {
        event.dataTransfer.dropEffect = "none";
      }
      row.classList.toggle("drag-over", mode !== "rejected");
      row.classList.toggle("drag-rejected", mode === "rejected");
    });
    row.addEventListener("dragleave", (event) => {
      if (!row.contains(event.relatedTarget)) {
        leaveTarget();
      }
    });
    row.addEventListener("drop", (event) => {
      const mode = dropMode(event);
      leaveTarget();
      if (!mode || mode === "rejected") {
        return;
      }
      event.preventDefault();
      event.stopPropagation();
      const targetIndex = brickGeometryConnectionRowDropIndex(row, event, index);
      if (mode === "move") {
        const payload = brickGeometryConnectionDropPayload(event);
        if (!payload || payload.tabId !== tab.tabId) {
          return;
        }
        applyBrickGeometryDraft(
          tab,
          moveBrickGeometryConnection(
            brickGeometryDraft(tab),
            payload.index,
            targetIndex,
          ),
          "Connection port moved.",
        );
        return;
      }
      const payload = assetDropPayload(event);
      if (!payload || payload.asset_type !== "connection-port") {
        return;
      }
      applyBrickGeometryDraft(
        tab,
        insertBrickGeometryConnection(
          brickGeometryDraft(tab),
          targetIndex,
          payload.asset_id,
        ),
        "Connection port added.",
      );
    });
  }

  function applyConnectionPrimitiveDraft(tab, draft, status) {
    const normalized = normalizedConnectionPrimitiveDraft(draft);
    applyStructuredAssetDraft(
      tab,
      connectionPrimitiveSourceObject(normalized),
      { rotation_symmetry: connectionPrimitiveDetailDataFromDraft(normalized) },
      status,
      {
        draftKey: "connection-primitive",
        normalizedDraft: normalized,
      },
    );
  }

  function applyConnectionPortDraft(tab, draft, status, options = {}) {
    const normalized = normalizedConnectionPortDraft(draft);
    applyStructuredAssetDraft(
      tab,
      connectionPortSourceObject(normalized),
      connectionPortDetailDataFromDraft(tab, normalized),
      status,
      {
        ...options,
        draftKey: "connection-port",
        normalizedDraft: normalized,
      },
    );
  }

  return { applyBrickGeometryDraft, applyConnectionPortDraft, applyConnectionPrimitiveDraft, applyTransformTemplateDraft, setupBrickGeometryConnectionDropTarget, setupBrickGeometryConnectionRowDropTarget };
}
