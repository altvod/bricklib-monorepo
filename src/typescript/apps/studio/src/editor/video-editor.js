import { arrangementEditor } from "./arrangements.js";
import { appendList } from "../append-list.js";
import { defaultVideoFrameSizeDraft, videoExportProfileDraft } from "../assets.js";
import { saveEditorWorkspace } from "../browser.js";
import { defaultDocumentSection, defaultDocumentSectionSource, defaultDocumentTileBorder, documentDraft, documentSectionExpanded, documentSections, moveArrayItem, renderManualInlineSection, setDocumentSectionExpanded, setupDocumentSectionDragSource } from "../document-editor.js";
import { makeElement, normalizeVideoFrameSizeDraft, nullableTextValue, renderManualEnumSelect, renderStructuredCheckbox, renderStructuredNumberInput, titleCase } from "../foundation.js";
import { createIcon } from "../icons.ts";
import { manualAnimationStyleDraft, normalizeManualAnimationTagOverrideDraft } from "../models.js";
import { makeCompanionSection, makeIconButton } from "../preview-controls.js";
import { renderManualTextPlacementEditor, renderManualTextStyleEditor, renderStructuredTextInput, renderStructuredTextarea } from "../style-editor.js";
import { captureEditorLeftScroll } from "../tags.js";
import { normalizeVideoLayerDraft, renderManualOptionalRgbaColorEditor, renderManualRgbaColorEditor, renderSceneOpacityEditor } from "../values.js";
import { defaultManualAnimationTagOverrideDraft, defaultVideoBufferPopupDraft, defaultVideoCameraDraft, defaultVideoClipDraft, defaultVideoConnectionStylesDraft, defaultVideoLayerDraft, defaultVideoOverlayTextDraft, defaultVideoSubassemblyRotationDraft, normalizeVideoClipDraft, normalizeVideoStepRangeDraft, splitCommaSeparatedList, videoDraft } from "../video.js";
import { renderVideoBufferPopupStyleEditor, renderVideoCameraAnimationStyleEditor, renderVideoConnectionAnimationStylesEditor, renderVideoImagePlacementEditor, renderVideoOverlayTextStyleEditor, renderVideoSubassemblyRotationStyleEditor, renderVideoTargetSizeEditor } from "../video-editor.js";

export function createVideoEditor({makeCollapsibleCompanionSection, renderDocumentDistanceField, renderDocumentLayerList, renderDocumentNumberField, renderDocumentSectionAddBox, renderDocumentSectionEnumField, renderDocumentSectionInsertZone, renderDocumentSectionPageNumberingEditor, renderDocumentSectionPaginationEditor, renderDocumentTextField, renderEditableAssetReference, renderEditor, setupDocumentSectionDropTarget, updateDocumentDraft, updateDocumentSection, updateDocumentSectionPath, updateDocumentSectionSourceField, updateManualAnimationStyleDraft, updateManualAnimationTagOverride, updateVideoClip, updateVideoDraft, updateVideoExportProfileDraft, updateVideoLayer}) {
  function renderVideoExportProfileEditor(tab) {
    const draft = videoExportProfileDraft(tab);
    const fragment = document.createDocumentFragment();

    const profileSection = makeCompanionSection("Profile");
    const profileEditor = makeElement("div", {
      className: "structured-editor-controls video-export-profile-editor",
    });
    profileEditor.appendChild(
      renderStructuredTextarea("Description", draft.description, (value) => {
        updateVideoExportProfileDraft(
          tab,
          (next) => {
            next.description = value;
          },
          "Description updated.",
          { rerender: false },
        );
      }),
    );
    for (const [label, key, status] of [
      ["Container", "container", "Container updated."],
      ["Codec", "codec", "Codec updated."],
      ["Bitrate", "bitrate", "Bitrate updated."],
      ["Pixel format", "pixelFormat", "Pixel format updated."],
    ]) {
      profileEditor.appendChild(
        renderStructuredTextInput(label, draft[key], (value) => {
          updateVideoExportProfileDraft(
            tab,
            (next) => {
              next[key] = value;
            },
            status,
            { rerender: false },
          );
        }),
      );
    }
    profileSection.appendChild(profileEditor);
    fragment.appendChild(profileSection);

    const frameSection = makeCompanionSection("Frame");
    const frameEditor = makeElement("div", {
      className: "structured-editor-controls video-export-frame-editor",
    });
    const frameSize = normalizeVideoFrameSizeDraft(draft.frameSize);
    frameEditor.appendChild(
      renderManualEnumSelect(
        "Frame size",
        ["height", "width", "fixed"],
        frameSize.type,
        (value) => {
          updateVideoExportProfileDraft(
            tab,
            (next) => {
              next.frameSize = defaultVideoFrameSizeDraft(value, frameSize);
            },
            "Frame size mode updated.",
          );
        },
      ),
    );
    if (frameSize.type === "height" || frameSize.type === "fixed") {
      frameEditor.appendChild(
        renderStructuredNumberInput(
          "Height px",
          frameSize.heightPx,
          { min: "1", step: "1" },
          (value) => {
            updateVideoExportProfileDraft(
              tab,
              (next) => {
                next.frameSize.heightPx = value;
              },
              "Frame height updated.",
              { rerender: false },
            );
          },
        ),
      );
    }
    if (frameSize.type === "width" || frameSize.type === "fixed") {
      frameEditor.appendChild(
        renderStructuredNumberInput(
          "Width px",
          frameSize.widthPx,
          { min: "1", step: "1" },
          (value) => {
            updateVideoExportProfileDraft(
              tab,
              (next) => {
                next.frameSize.widthPx = value;
              },
              "Frame width updated.",
              { rerender: false },
            );
          },
        ),
      );
    }
    frameEditor.appendChild(
      renderStructuredNumberInput(
        "Frame rate",
        draft.frameRate,
        { min: "0.01", step: "0.01" },
        (value) => {
          updateVideoExportProfileDraft(
            tab,
            (next) => {
              next.frameRate = value;
            },
            "Frame rate updated.",
            { rerender: false },
          );
        },
      ),
    );
    frameSection.appendChild(frameEditor);
    fragment.appendChild(frameSection);

    return fragment;
  }

  function renderManualAnimationStyleEditor(tab) {
    const draft = manualAnimationStyleDraft(tab);
    const fragment = document.createDocumentFragment();

    const styleSection = makeCompanionSection("Style");
    const styleEditor = makeElement("div", {
      className: "structured-editor-controls manual-animation-style-editor",
    });
    styleEditor.appendChild(
      renderStructuredTextarea("Description", draft.description, (value) => {
        updateManualAnimationStyleDraft(
          tab,
          (next) => {
            next.description = value;
          },
          "Description updated.",
          { rerender: false },
        );
      }),
    );
    styleEditor.appendChild(
      renderEditableAssetReference(tab, {
        assetType: "manual-style",
        value: draft.manualStyleId,
        placeholder: "Select manual style",
        onChange: (assetId) => {
          updateManualAnimationStyleDraft(
            tab,
            (next) => {
              next.manualStyleId = assetId;
            },
            "Manual style updated.",
          );
        },
        onClear: () => {
          updateManualAnimationStyleDraft(
            tab,
            (next) => {
              next.manualStyleId = "";
            },
            "Manual style cleared.",
          );
        },
      }),
    );
    styleSection.appendChild(styleEditor);
    fragment.appendChild(styleSection);

    fragment.appendChild(
      renderVideoConnectionAnimationStylesEditor(
        tab,
        "Connections",
        draft.connections,
        (connections, status, options) =>
          updateManualAnimationStyleDraft(
            tab,
            (next) => {
              next.connections = connections;
            },
            status,
            options,
          ),
      ),
    );
    fragment.appendChild(
      renderVideoSubassemblyRotationStyleEditor(
        draft.subassemblyRotation,
        (subassemblyRotation, status, options) =>
          updateManualAnimationStyleDraft(
            tab,
            (next) => {
              next.subassemblyRotation = subassemblyRotation;
            },
            status,
            options,
          ),
      ),
    );
    fragment.appendChild(
      renderVideoBufferPopupStyleEditor(tab, draft.bufferPopup, (bufferPopup, status, options) =>
        updateManualAnimationStyleDraft(
          tab,
          (next) => {
            next.bufferPopup = bufferPopup;
          },
          status,
          options,
        ),
      ),
    );
    fragment.appendChild(
      renderVideoOverlayTextStyleEditor(tab, draft.overlayText, (overlayText, status, options) =>
        updateManualAnimationStyleDraft(
          tab,
          (next) => {
            next.overlayText = overlayText;
          },
          status,
          options,
        ),
      ),
    );
    fragment.appendChild(
      renderVideoCameraAnimationStyleEditor(tab, draft.camera, (camera, status, options) =>
        updateManualAnimationStyleDraft(
          tab,
          (next) => {
            next.camera = camera;
          },
          status,
          options,
        ),
      ),
    );
    fragment.appendChild(renderManualAnimationTagOverridesEditor(tab, draft));
    return fragment;
  }

  function renderManualAnimationTagOverridesEditor(tab, draft) {
    const section = makeCompanionSection("Tag overrides");
    const list = makeElement("div", { className: "video-tag-override-list" });
    for (const [index, override] of draft.tagOverrides.entries()) {
      list.appendChild(renderManualAnimationTagOverrideEditor(tab, override, index));
    }
    const add = makeElement("button", {
      className: "transformation-add-button",
      text: "Add tag override",
    });
    add.type = "button";
    add.addEventListener("click", () => {
      updateManualAnimationStyleDraft(
        tab,
        (next) => {
          next.tagOverrides.push(defaultManualAnimationTagOverrideDraft());
        },
        "Tag override added.",
      );
    });
    section.appendChild(list);
    section.appendChild(add);
    return section;
  }

  function renderManualAnimationTagOverrideEditor(tab, override, index) {
    const normalized = normalizeManualAnimationTagOverrideDraft(override);
    const wrapper = makeElement("section", { className: "video-tag-override-editor" });
    const header = makeElement("div", { className: "document-section-header" });
    header.appendChild(createIcon("tag-cloud", "document-section-type-icon"));
    header.appendChild(
      renderStructuredTextInput("Tag", normalized.tag, (value) => {
        updateManualAnimationTagOverride(
          tab,
          index,
          (next) => {
            next.tag = value;
          },
          "Override tag updated.",
          { rerender: false },
        );
      }),
    );
    const remove = makeIconButton("trash", "Remove tag override");
    remove.addEventListener("click", () => {
      updateManualAnimationStyleDraft(
        tab,
        (next) => {
          next.tagOverrides.splice(index, 1);
        },
        "Tag override removed.",
      );
    });
    header.appendChild(remove);
    wrapper.appendChild(header);

    const body = makeElement("div", { className: "video-tag-override-body" });
    for (const [key, label, defaultValue] of [
      ["connections", "Connections", defaultVideoConnectionStylesDraft()],
      ["subassemblyRotation", "Subassembly rotation", defaultVideoSubassemblyRotationDraft()],
      ["bufferPopup", "Buffer popup", defaultVideoBufferPopupDraft()],
      ["overlayText", "Overlay text", defaultVideoOverlayTextDraft()],
      ["camera", "Camera", defaultVideoCameraDraft()],
    ]) {
      body.appendChild(
        renderStructuredCheckbox(label, Boolean(normalized[key]), (checked) => {
          updateManualAnimationTagOverride(
            tab,
            index,
            (next) => {
              next[key] = checked ? defaultValue : null;
            },
            `${label} override ${checked ? "enabled" : "disabled"}.`,
          );
        }),
      );
      if (!normalized[key]) {
        continue;
      }
      if (key === "connections") {
        body.appendChild(
          renderVideoConnectionAnimationStylesEditor(tab, label, normalized[key], (value, status, options) =>
            updateManualAnimationTagOverride(
              tab,
              index,
              (next) => {
                next[key] = value;
              },
              status,
              options,
            ),
          ),
        );
      } else if (key === "subassemblyRotation") {
        body.appendChild(
          renderVideoSubassemblyRotationStyleEditor(normalized[key], (value, status, options) =>
            updateManualAnimationTagOverride(
              tab,
              index,
              (next) => {
                next[key] = value;
              },
              status,
              options,
            ),
          ),
        );
      } else if (key === "bufferPopup") {
        body.appendChild(
          renderVideoBufferPopupStyleEditor(tab, normalized[key], (value, status, options) =>
            updateManualAnimationTagOverride(
              tab,
              index,
              (next) => {
                next[key] = value;
              },
              status,
              options,
            ),
          ),
        );
      } else if (key === "overlayText") {
        body.appendChild(
          renderVideoOverlayTextStyleEditor(tab, normalized[key], (value, status, options) =>
            updateManualAnimationTagOverride(
              tab,
              index,
              (next) => {
                next[key] = value;
              },
              status,
              options,
            ),
          ),
        );
      } else if (key === "camera") {
        body.appendChild(
          renderVideoCameraAnimationStyleEditor(tab, normalized[key], (value, status, options) =>
            updateManualAnimationTagOverride(
              tab,
              index,
              (next) => {
                next[key] = value;
              },
              status,
              options,
            ),
          ),
        );
      }
    }
    wrapper.appendChild(body);
    return wrapper;
  }

  function renderVideoEditor(tab) {
    const draft = videoDraft(tab);
    const fragment = document.createDocumentFragment();
    fragment.appendChild(renderVideoSettingsEditor(tab, draft));
    fragment.appendChild(renderVideoClipsEditor(tab, draft));
    return fragment;
  }

  function renderVideoSettingsEditor(tab, draft) {
    const section = makeCompanionSection("Video");
    const editor = makeElement("div", {
      className: "manual-style-block-editor video-settings-editor",
    });
    editor.appendChild(
      renderStructuredTextarea("Description", draft.description, (value) => {
        updateVideoDraft(
          tab,
          (next) => {
            next.description = value;
          },
          "Description updated.",
          { rerender: false },
        );
      }),
    );
    const canvas = makeElement("div", { className: "manual-style-inline-section" });
    canvas.appendChild(makeElement("h4", { text: "Canvas" }));
    const fields = makeElement("div", { className: "manual-style-grid" });
    fields.appendChild(
      renderStructuredNumberInput(
        "Aspect width",
        draft.canvas.aspectWidth,
        { min: "1", step: "1" },
        (value) => {
          updateVideoDraft(
            tab,
            (next) => {
              next.canvas.aspectWidth = value;
            },
            "Aspect width updated.",
            { rerender: false },
          );
        },
      ),
    );
    fields.appendChild(
      renderStructuredNumberInput(
        "Aspect height",
        draft.canvas.aspectHeight,
        { min: "1", step: "1" },
        (value) => {
          updateVideoDraft(
            tab,
            (next) => {
              next.canvas.aspectHeight = value;
            },
            "Aspect height updated.",
            { rerender: false },
          );
        },
      ),
    );
    canvas.appendChild(fields);
    canvas.appendChild(
      renderManualOptionalRgbaColorEditor(
        tab,
        "Canvas background",
        draft.canvas.background,
        (background, status, options) => {
          updateVideoDraft(
            tab,
            (next) => {
              next.canvas.background = background;
            },
            status,
            options,
          );
        },
      ),
    );
    editor.appendChild(canvas);
    section.appendChild(editor);
    return section;
  }

  function renderVideoClipsEditor(tab, draft) {
    const section = makeCompanionSection("Clips");
    const list = makeElement("div", { className: "video-clip-list" });
    const add = makeElement("div", {
      className: "document-section-editor document-section-add-box",
    });
    const actions = makeElement("div", { className: "transformation-step-add-actions" });
    for (const [label, type] of [
      ["Add manual", "manual"],
      ["Add arrangement", "arrangement"],
      ["Add composition", "composition"],
      ["Add hold", "hold"],
    ]) {
      const button = makeElement("button", {
        className: "transformation-add-button",
        text: label,
      });
      button.type = "button";
      const icon = { arrangement: "video", manual: "manual", composition: "video", hold: "pause" }[type];
      button.prepend(createIcon(icon, "transformation-add-button-icon"));
      button.addEventListener("click", () => {
        updateVideoDraft(
          tab,
          (next) => {
            next.clips.push(defaultVideoClipDraft(type));
          },
          "Video clip added.",
        );
      });
      actions.appendChild(button);
    }
    add.appendChild(actions);
    const append = appendList({
      list, add, noun: "clip",
      update: (apply, status) => updateVideoDraft(tab, (next) => apply(next.clips), status),
    });
    for (const [index, clip] of draft.clips.entries()) {
      const row = renderVideoClipEditor(tab, clip, index, draft.clips.length);
      append(row, row.querySelector(".document-section-header"), index);
    }
    section.appendChild(list);
    section.appendChild(add);
    return section;
  }

  function renderVideoClipEditor(tab, clip, index, totalCount) {
    const normalized = normalizeVideoClipDraft(clip);
    const wrapper = makeElement("section", {
      className: `document-section-editor video-clip-editor video-clip-${normalized.type}`,
    });
    const header = makeElement("div", {
      className: `document-section-header document-section-header-${normalized.type}`,
    });
    header.appendChild(createIcon("video", "document-section-type-icon"));
    const typeField = makeElement("label", { className: "structured-field" });
    typeField.appendChild(makeElement("span", { text: "Type" }));
    const typeSelect = makeElement("select", { className: "structured-select" });
    for (const type of ["manual", "arrangement", "composition", "hold"]) {
      typeSelect.appendChild(new Option(titleCase(type), type));
    }
    typeSelect.value = normalized.type;
    typeSelect.addEventListener("change", () => {
      updateVideoClip(
        tab,
        index,
        (next) => {
          Object.assign(next, defaultVideoClipDraft(typeSelect.value, next));
        },
        "Clip type updated.",
      );
    });
    typeField.appendChild(typeSelect);
    header.appendChild(typeField);
    header.appendChild(
      renderStructuredTextInput("Name", normalized.name || "", (value) => {
        updateVideoClip(
          tab,
          index,
          (next) => {
            next.name = value;
          },
          "Clip name updated.",
          { rerender: false },
        );
      }),
    );
    const up = makeIconButton("view-up", "Move clip up");
    up.disabled = index === 0;
    up.addEventListener("click", () => {
      updateVideoDraft(
        tab,
        (next) => moveArrayItem(next.clips, index, index - 1),
        "Clip moved.",
      );
    });
    header.appendChild(up);
    const down = makeIconButton("view-down", "Move clip down");
    down.disabled = index >= totalCount - 1;
    down.addEventListener("click", () => {
      updateVideoDraft(
        tab,
        (next) => moveArrayItem(next.clips, index, index + 2),
        "Clip moved.",
      );
    });
    header.appendChild(down);
    const remove = makeIconButton("trash", "Remove clip");
    remove.disabled = totalCount <= 1;
    remove.addEventListener("click", () => {
      updateVideoDraft(
        tab,
        (next) => {
          next.clips.splice(index, 1);
        },
        "Clip removed.",
      );
    });
    header.appendChild(remove);
    wrapper.appendChild(header);

    const body = makeElement("div", {
      className: `document-section-details video-clip-details video-clip-details-${normalized.type}`,
    });
    if (normalized.type === "arrangement") {
      body.appendChild(arrangementEditor(tab, normalized, index, updateVideoClip));
    } else if (normalized.type === "manual") {
      body.appendChild(renderVideoManualClipFields(tab, normalized, index));
    } else {
      body.appendChild(
        renderStructuredNumberInput(
          "Duration seconds",
          normalized.durationSeconds,
          { min: "0.01", step: "0.01" },
          (value) => {
            updateVideoClip(
              tab,
              index,
              (next) => {
                next.durationSeconds = value;
              },
              "Clip duration updated.",
              { rerender: false },
            );
          },
        ),
      );
    }
    body.appendChild(
      renderManualOptionalRgbaColorEditor(tab, "Clip background", normalized.background, (background, status, options) =>
        updateVideoClip(
          tab,
          index,
          (next) => {
            next.background = background;
          },
          status,
          options,
        ),
      ),
    );
    body.appendChild(renderVideoLayersEditor(tab, normalized.layers, index));
    wrapper.appendChild(body);
    return wrapper;
  }

  function renderVideoManualClipFields(tab, clip, index) {
    const editor = makeElement("div", {
      className: "manual-style-inline-section video-manual-clip-fields",
    });
    editor.appendChild(makeElement("h4", { text: "Manual clip" }));
    const references = makeElement("div", { className: "video-manual-reference-list" });
    for (const [assetType, key, referenceLabel, placeholder] of [
      ["manual", "manualId", "Manual", "Select manual"],
      ["manual-style", "manualStyleId", "Manual style", "Select manual style"],
      [
        "manual-animation-style",
        "animationStyleId",
        "Animation style",
        "Select animation style",
      ],
    ]) {
      const row = makeElement("div", { className: "video-manual-reference-row" });
      row.appendChild(
        makeElement("span", {
          className: "video-manual-reference-label",
          text: referenceLabel,
        }),
      );
      row.appendChild(
        renderEditableAssetReference(tab, {
          assetType,
          value: clip[key],
          placeholder,
          onChange: (assetId) => {
            updateVideoClip(
              tab,
              index,
              (next) => {
                next[key] = assetId;
              },
              `${titleCase(assetType)} updated.`,
            );
          },
          onClear:
            key === "manualId"
              ? null
              : () => {
                  updateVideoClip(
                    tab,
                    index,
                    (next) => {
                      next[key] = "";
                    },
                    `${titleCase(assetType)} cleared.`,
                  );
                },
        }),
      );
      references.appendChild(row);
    }
    editor.appendChild(references);
    const filters = makeElement("div", { className: "video-manual-step-filter" });
    filters.appendChild(renderVideoManualStepRangeEditor(tab, clip, index));
    filters.appendChild(
      renderStructuredTextInput("Exclude step tags", clip.excludeTags.join(", "), (value) => {
        updateVideoClip(
          tab,
          index,
          (next) => {
            next.excludeTags = splitCommaSeparatedList(value);
          },
          "Exclude tags updated.",
          { rerender: false },
        );
      }),
    );
    editor.appendChild(filters);
    return editor;
  }

  function renderVideoManualStepRangeEditor(tab, clip, index) {
    const range = normalizeVideoStepRangeDraft(clip.stepRange);
    const box = makeElement("div", {
      className: "manual-output-subbox video-manual-step-range-box",
    });
    box.appendChild(
      renderStructuredCheckbox("Step range", range.enabled, (checked) => {
        updateVideoClip(
          tab,
          index,
          (next) => {
            next.stepRange = {
              ...(next.stepRange || {}),
              enabled: checked,
              fromStep: next.stepRange?.fromStep || range.fromStep || "1",
              toStep: next.stepRange?.toStep || range.toStep || "1",
            };
          },
          checked ? "Step range enabled." : "Step range disabled.",
        );
      }),
    );
    const fields = makeElement("div", { className: "manual-style-grid" });
    const fromField = renderStructuredNumberInput(
      "From step",
      range.fromStep,
      { min: "1", step: "1" },
      (value) => {
        updateVideoClip(
          tab,
          index,
          (next) => {
            next.stepRange = {
              ...normalizeVideoStepRangeDraft(next.stepRange),
              enabled: true,
              fromStep: value,
            };
          },
          "Step range updated.",
          { rerender: false },
        );
      },
    );
    const toField = renderStructuredNumberInput(
      "To step",
      range.toStep,
      { min: "1", step: "1" },
      (value) => {
        updateVideoClip(
          tab,
          index,
          (next) => {
            next.stepRange = {
              ...normalizeVideoStepRangeDraft(next.stepRange),
              enabled: true,
              toStep: value,
            };
          },
          "Step range updated.",
          { rerender: false },
        );
      },
    );
    for (const field of [fromField, toField]) {
      const input = field.querySelector("input");
      if (input) {
        input.disabled = !range.enabled;
      }
      fields.appendChild(field);
    }
    box.appendChild(fields);
    return box;
  }

  function renderVideoLayersEditor(tab, layers, clipIndex) {
    const group = makeElement("div", { className: "manual-style-inline-section" });
    group.appendChild(makeElement("h4", { text: "Layers" }));
    const list = makeElement("div", { className: "video-layer-list" });
    for (const [layerIndex, layer] of layers.entries()) {
      list.appendChild(renderVideoLayerEditor(tab, layer, clipIndex, layerIndex, layers.length));
    }
    const actions = makeElement("div", { className: "transformation-step-add-actions" });
    for (const [label, type] of [
      ["Add text", "text"],
      ["Add image", "image"],
    ]) {
      const button = makeElement("button", {
        className: "transformation-add-button",
        text: label,
      });
      button.type = "button";
      button.addEventListener("click", () => {
        updateVideoClip(
          tab,
          clipIndex,
          (next) => {
            next.layers.push(defaultVideoLayerDraft(type));
          },
          "Layer added.",
        );
      });
      actions.appendChild(button);
    }
    group.appendChild(list);
    group.appendChild(actions);
    return group;
  }

  function renderVideoLayerEditor(tab, layer, clipIndex, layerIndex, totalCount) {
    const normalized = normalizeVideoLayerDraft(layer);
    const wrapper = makeElement("section", {
      className: `video-layer-editor video-layer-${normalized.type}`,
    });
    const header = makeElement("div", { className: "video-layer-header" });
    header.appendChild(createIcon(normalized.type === "image" ? "file" : "manual", "document-section-type-icon"));
    const typeField = makeElement("label", { className: "structured-field" });
    typeField.appendChild(makeElement("span", { text: "Type" }));
    const typeSelect = makeElement("select", { className: "structured-select" });
    for (const type of ["text", "image"]) {
      typeSelect.appendChild(new Option(titleCase(type), type));
    }
    typeSelect.value = normalized.type;
    typeSelect.addEventListener("change", () => {
      updateVideoLayer(
        tab,
        clipIndex,
        layerIndex,
        (next) => Object.assign(next, defaultVideoLayerDraft(typeSelect.value, next)),
        "Layer type updated.",
      );
    });
    typeField.appendChild(typeSelect);
    header.appendChild(typeField);
    const up = makeIconButton("view-up", "Move layer up");
    up.disabled = layerIndex === 0;
    up.addEventListener("click", () => {
      updateVideoClip(
        tab,
        clipIndex,
        (next) => moveArrayItem(next.layers, layerIndex, layerIndex - 1),
        "Layer moved.",
      );
    });
    header.appendChild(up);
    const down = makeIconButton("view-down", "Move layer down");
    down.disabled = layerIndex >= totalCount - 1;
    down.addEventListener("click", () => {
      updateVideoClip(
        tab,
        clipIndex,
        (next) => moveArrayItem(next.layers, layerIndex, layerIndex + 2),
        "Layer moved.",
      );
    });
    header.appendChild(down);
    const remove = makeIconButton("trash", "Remove layer");
    remove.addEventListener("click", () => {
      updateVideoClip(
        tab,
        clipIndex,
        (next) => {
          next.layers.splice(layerIndex, 1);
        },
        "Layer removed.",
      );
    });
    header.appendChild(remove);
    wrapper.appendChild(header);

    const body = makeElement("div", { className: "video-layer-body" });
    if (normalized.type === "text") {
      body.appendChild(
        renderStructuredTextarea("Text", normalized.text, (value) => {
          updateVideoLayer(
            tab,
            clipIndex,
            layerIndex,
            (next) => {
              next.text = value;
            },
            "Layer text updated.",
            { rerender: false },
          );
        }),
      );
      body.appendChild(
        renderManualTextPlacementEditor(normalized.placement, (placement, status, options) =>
          updateVideoLayer(
            tab,
            clipIndex,
            layerIndex,
            (next) => {
              next.placement = placement;
            },
            status,
            options,
          ),
        ),
      );
      body.appendChild(
        renderManualTextStyleEditor(tab, normalized.style, (style, status, options) =>
          updateVideoLayer(
            tab,
            clipIndex,
            layerIndex,
            (next) => {
              next.style = style;
            },
            status,
            options,
          ),
        ),
      );
    } else {
      body.appendChild(
        renderStructuredTextInput("Path", normalized.path, (value) => {
          updateVideoLayer(
            tab,
            clipIndex,
            layerIndex,
            (next) => {
              next.path = value;
            },
            "Layer path updated.",
            { rerender: false },
          );
        }),
      );
      body.appendChild(
        renderSceneOpacityEditor(tab, normalized.opacity, (opacity) =>
          updateVideoLayer(
            tab,
            clipIndex,
            layerIndex,
            (next) => {
              next.opacity = opacity;
            },
            "Layer opacity updated.",
            { rerender: false },
          ),
        ),
      );
      body.appendChild(
        renderVideoImagePlacementEditor(normalized.placement, (placement, status, options) =>
          updateVideoLayer(
            tab,
            clipIndex,
            layerIndex,
            (next) => {
              next.placement = placement;
            },
            status,
            options,
          ),
        ),
      );
      body.appendChild(
        renderVideoTargetSizeEditor(normalized.targetSize, (targetSize, status, options) =>
          updateVideoLayer(
            tab,
            clipIndex,
            layerIndex,
            (next) => {
              next.targetSize = targetSize;
            },
            status,
            options,
          ),
        ),
      );
    }
    wrapper.appendChild(body);
    return wrapper;
  }

  function renderDocumentEditor(tab) {
    const draft = documentDraft(tab);
    const fragment = document.createDocumentFragment();
    fragment.appendChild(renderDocumentSettingsEditor(tab, draft));
    fragment.appendChild(renderDocumentSectionsEditor(tab, draft));
    return fragment;
  }

  function renderDocumentSettingsEditor(tab, draft) {
    const { section, body, expanded } = makeCollapsibleCompanionSection(
      tab,
      "document:settings",
      "Document",
      true,
    );
    if (!expanded) {
      return section;
    }
    const editor = makeElement("div", { className: "manual-style-block-editor document-editor" });
    editor.appendChild(
      renderManualInlineSection(
        "Description",
        renderStructuredTextarea("Description", draft.description || "", (value) =>
          updateDocumentDraft(
            tab,
            (next) => {
              next.description = value || null;
            },
            "Document description updated.",
            { rerender: false },
          ),
        ),
      ),
    );

    const pageRow = makeElement("div", { className: "manual-style-compact-grid" });
    pageRow.appendChild(renderDocumentPageFormatEditor(tab, draft));
    pageRow.appendChild(renderDocumentBackgroundEditor(tab, draft));
    editor.appendChild(pageRow);

    const policyRow = makeElement("div", { className: "manual-style-compact-grid" });
    policyRow.appendChild(renderDocumentPageCountPolicyEditor(tab, draft));
    policyRow.appendChild(renderDocumentRasterImagePolicyEditor(tab, draft));
    editor.appendChild(policyRow);
    body.appendChild(editor);
    return section;
  }

  function renderDocumentPageFormatEditor(tab, draft) {
    const group = makeElement("div", { className: "manual-style-inline-section" });
    group.appendChild(makeElement("h4", { text: "Page format" }));
    group.appendChild(
      renderEditableAssetReference(tab, {
        assetType: "page-format",
        value: draft.spec.page_format || "",
        required: true,
        placeholder: "Select page format",
        onChange: (assetId) =>
          updateDocumentDraft(
            tab,
            (next) => {
              next.spec.page_format = assetId;
              delete next.spec.page_setup;
            },
            "Page format updated.",
          ),
      }),
    );
    return group;
  }

  function renderDocumentBackgroundEditor(tab, draft) {
    const background = draft.spec.background || null;
    const color = background?.type === "color" ? background.color : null;
    return renderManualOptionalRgbaColorEditor(
      tab,
      "Background",
      color,
      (nextColor, status, options = {}) =>
        updateDocumentDraft(
          tab,
          (next) => {
            next.spec.background = nextColor
              ? { type: "color", color: nextColor }
              : null;
          },
          status,
          options,
        ),
    );
  }

  function renderDocumentPageCountPolicyEditor(tab, draft) {
    const group = makeElement("div", { className: "manual-style-inline-section" });
    group.appendChild(makeElement("h4", { text: "Page count" }));
    const controls = makeElement("div", { className: "manual-style-grid" });
    controls.appendChild(
      renderStructuredNumberInput(
        "Multiple of",
        draft.spec.page_count_policy?.multiple_of || "",
        { min: "1", step: "1" },
        (value) =>
          updateDocumentDraft(
            tab,
            (next) => {
              const normalized = nullableTextValue(value);
              next.spec.page_count_policy = normalized
                ? { multiple_of: normalized }
                : {};
            },
            "Page count policy updated.",
            { rerender: false },
          ),
      ),
    );
    group.appendChild(controls);
    return group;
  }

  function renderDocumentRasterImagePolicyEditor(tab, draft) {
    const group = makeElement("div", { className: "manual-style-inline-section" });
    group.appendChild(makeElement("h4", { text: "Raster image policy" }));
    const controls = makeElement("div", { className: "manual-style-grid" });
    controls.appendChild(
      renderManualEnumSelect(
        "Missing physical size",
        ["use-document-resolution", "fail"],
        draft.spec.raster_image_policy?.missing_physical_size ||
          "use-document-resolution",
        (value) =>
          updateDocumentDraft(
            tab,
            (next) => {
              next.spec.raster_image_policy = {
                ...(next.spec.raster_image_policy || {}),
                missing_physical_size: value,
              };
            },
            "Raster image policy updated.",
            { rerender: false },
          ),
      ),
    );
    group.appendChild(controls);
    return group;
  }

  function renderDocumentSectionsEditor(tab, draft) {
    const { section, body, expanded } = makeCollapsibleCompanionSection(
      tab,
      "document:sections",
      "Sections",
      true,
    );
    if (!expanded) {
      return section;
    }
    const list = makeElement("div", { className: "document-section-list" });
    const sections = documentSections(draft);
    for (const [index, documentSection] of sections.entries()) {
      list.appendChild(renderDocumentSectionInsertZone(tab, draft, index));
      list.appendChild(renderDocumentSectionEditor(tab, draft, documentSection, index));
    }
    list.appendChild(renderDocumentSectionAddBox(tab, draft));
    body.appendChild(list);
    return section;
  }

  function renderDocumentSectionEditor(tab, draft, section, index) {
    const sectionType = ["gallery", "layered-page", "manual", "set-inventory"].includes(section.type)
      ? section.type
      : "gallery";
    const expanded = documentSectionExpanded(tab, index);
    const item = makeElement("section", {
      className: `document-section-editor document-section-${sectionType} ${
        expanded ? "expanded" : "collapsed"
      }`,
    });
    setupDocumentSectionDropTarget(item, tab, draft, index);
    const header = makeElement("div", {
      className: `document-section-header document-section-header-${sectionType}`,
    });
    const handle = makeIconButton("drag-handle", "Drag section to reorder");
    handle.classList.add("document-section-drag-handle");
    setupDocumentSectionDragSource(handle, tab, index);
    header.appendChild(handle);
    const toggle = makeIconButton(
      expanded ? "minus" : "plus",
      `${expanded ? "Collapse" : "Expand"} document section`,
    );
    toggle.classList.add("document-section-toggle");
    toggle.setAttribute("aria-expanded", String(expanded));
    toggle.addEventListener("click", () => {
      setDocumentSectionExpanded(tab, index, !expanded);
      captureEditorLeftScroll(tab);
      renderEditor();
      saveEditorWorkspace();
    });
    header.appendChild(toggle);
    header.appendChild(
      renderStructuredTextInput("Name", section.name || "", (value) =>
        updateDocumentSection(
          tab,
          index,
          (nextSection) => {
            nextSection.name = value || null;
          },
          "Section name updated.",
          { rerender: false },
        ),
      ),
    );
    header.appendChild(renderDocumentSectionTypeSelector(tab, section, index));
    const deleteButton = makeIconButton("trash", "Delete section");
    deleteButton.addEventListener("click", () => {
      updateDocumentDraft(
        tab,
        (next) => {
          next.spec.sections.splice(index, 1);
        },
        "Document section deleted.",
      );
    });
    header.appendChild(deleteButton);
    item.appendChild(header);

    if (!expanded) {
      return item;
    }

    const details = makeElement("div", {
      className: `document-section-details document-section-details-${sectionType}`,
    });
    if (section.type === "manual") {
      details.appendChild(renderDocumentManualSectionEditor(tab, section, index));
      details.appendChild(renderDocumentGridLayoutEditor(tab, section.layout || {}, index));
      details.appendChild(renderDocumentSectionPaginationEditor(tab, section, index));
    } else if (section.type === "gallery") {
      details.appendChild(renderDocumentGallerySourceEditor(tab, section, index));
      details.appendChild(renderDocumentGridLayoutEditor(tab, section.layout || {}, index));
      details.appendChild(renderDocumentSectionPaginationEditor(tab, section, index));
    } else if (section.type === "set-inventory") {
      details.appendChild(renderDocumentSetInventoryEditor(tab, section, index));
    } else {
      details.appendChild(renderDocumentLayeredPageEditor(tab, section, index));
    }
    details.appendChild(renderDocumentSectionPageNumberingEditor(tab, section, index));
    item.appendChild(details);
    return item;
  }

  function renderDocumentSectionTypeSelector(tab, section, index) {
    return renderManualEnumSelect(
      "Type",
      ["manual", "gallery", "layered-page", "set-inventory"],
      section.type || "gallery",
      (value) =>
        updateDocumentSection(
          tab,
          index,
          (nextSection) => {
            const replacement = defaultDocumentSection(value, nextSection);
            Object.keys(nextSection).forEach((key) => delete nextSection[key]);
            Object.assign(nextSection, replacement);
          },
          "Section type updated.",
        ),
    );
  }

  function renderDocumentSetInventoryEditor(tab, section, sectionIndex) {
    const group = makeElement("div", {
      className: "manual-style-inline-section document-section-inventory-editor",
    });
    group.appendChild(makeElement("h4", { text: "Set inventory" }));
    group.appendChild(
      renderEditableAssetReference(tab, {
        assetType: "set",
        value: section.set_id || "",
        required: false,
        placeholder: "Current set",
        onChange: (assetId) =>
          updateDocumentSection(
            tab,
            sectionIndex,
            (nextSection) => {
              nextSection.set_id = assetId || null;
            },
            "Inventory set updated.",
          ),
      }),
    );
    group.appendChild(
      renderStructuredCheckbox("Include extras", section.include_extras, (checked) =>
        updateDocumentSection(tab, sectionIndex, (next) => {
          next.include_extras = checked;
        }, "Inventory quantities updated.")),
    );
    group.appendChild(
      renderDocumentInventoryLayoutEditor(tab, section.layout || {}, sectionIndex),
    );
    group.appendChild(
      renderDocumentInventoryRenderingEditor(
        tab,
        section.rendering || {},
        sectionIndex,
      ),
    );
    group.appendChild(
      renderDocumentInventoryTileStyleEditor(
        tab,
        section.tile_style || {},
        sectionIndex,
      ),
    );
    group.appendChild(
      renderDocumentInventoryCountLabelEditor(
        tab,
        section.count_label || {},
        sectionIndex,
      ),
    );
    return group;
  }

  function renderDocumentInventoryRenderingEditor(tab, rendering, sectionIndex) {
    const group = makeElement("div", {
      className: "document-inventory-rendering-editor",
    });
    group.appendChild(makeElement("h5", { text: "Rendering" }));
    const controls = makeElement("div", { className: "document-inventory-grid" });
    controls.appendChild(
      renderEditableAssetReference(tab, {
        assetType: "scene-preset",
        value: rendering.scene_preset_id || "",
        required: false,
        placeholder: "Default scene preset",
        onChange: (assetId) =>
          updateDocumentSectionPath(
            tab,
            sectionIndex,
            ["rendering", "scene_preset_id"],
            assetId || null,
            "Inventory scene preset updated.",
          ),
      }),
    );
    controls.appendChild(
      renderDocumentNumberField(
        tab,
        sectionIndex,
        ["rendering", "output", "size", "width_px"],
        "Output width",
        rendering.output?.size?.width_px || 256,
        { min: "1", step: "1" },
      ),
    );
    controls.appendChild(
      renderDocumentNumberField(
        tab,
        sectionIndex,
        ["rendering", "output", "size", "height_px"],
        "Output height",
        rendering.output?.size?.height_px || 256,
        { min: "1", step: "1" },
      ),
    );
    controls.appendChild(
      renderManualRgbaColorEditor(
        tab,
        "Preview background",
        rendering.background || "#FFFFFF00",
        (color, _status, options = {}) =>
          updateDocumentSectionPath(
            tab,
            sectionIndex,
            ["rendering", "background"],
            color,
            "Preview background updated.",
            options,
          ),
      ),
    );
    controls.appendChild(
      renderDocumentNumberField(
        tab,
        sectionIndex,
        ["rendering", "framing", "margin_ratio"],
        "Framing margin",
        rendering.framing?.margin_ratio ?? 0.08,
        { min: "0", step: "0.01" },
      ),
    );
    group.appendChild(controls);
    return group;
  }

  function renderDocumentInventoryLayoutEditor(tab, layout, sectionIndex) {
    const group = makeElement("div", {
      className: "document-inventory-layout-editor",
    });
    group.appendChild(makeElement("h5", { text: "Layout" }));
    const controls = makeElement("div", { className: "document-inventory-grid" });
    controls.appendChild(
      renderDocumentDistanceField(
        tab,
        sectionIndex,
        ["layout", "tile_size"],
        "Tile size",
        layout.tile_size,
      ),
    );
    controls.appendChild(
      renderDocumentDistanceField(
        tab,
        sectionIndex,
        ["layout", "min_column_gap"],
        "Min column gap",
        layout.min_column_gap,
      ),
    );
    controls.appendChild(
      renderDocumentDistanceField(
        tab,
        sectionIndex,
        ["layout", "min_row_gap"],
        "Min row gap",
        layout.min_row_gap,
      ),
    );
    controls.appendChild(
      renderDocumentSectionEnumField(
        tab,
        sectionIndex,
        ["layout", "alignment", "horizontal"],
        "Horizontal",
        ["left", "center", "right"],
        layout.alignment?.horizontal || "center",
      ),
    );
    controls.appendChild(
      renderDocumentSectionEnumField(
        tab,
        sectionIndex,
        ["layout", "alignment", "vertical"],
        "Vertical",
        ["top", "center", "bottom"],
        layout.alignment?.vertical || "top",
      ),
    );
    controls.appendChild(
      renderStructuredCheckbox(
        "Outer gutters",
        layout.outer_gutters !== false,
        (checked) =>
          updateDocumentSection(
            tab,
            sectionIndex,
            (nextSection) => {
              nextSection.layout.outer_gutters = checked;
            },
            "Inventory gutters updated.",
          ),
      ),
    );
    group.appendChild(controls);
    return group;
  }

  function renderDocumentInventoryTileStyleEditor(tab, tileStyle, sectionIndex) {
    const group = makeElement("div", {
      className: "document-inventory-tile-style-editor",
    });
    const frame = tileStyle.frame || {};
    const border = frame.border || null;
    group.appendChild(makeElement("h5", { text: "Tile style" }));
    const controls = makeElement("div", { className: "document-inventory-grid" });
    controls.appendChild(
      renderDocumentDistanceField(
        tab,
        sectionIndex,
        ["tile_style", "spacing", "horizontal"],
        "Spacing horizontal",
        tileStyle.spacing?.horizontal,
      ),
    );
    controls.appendChild(
      renderDocumentDistanceField(
        tab,
        sectionIndex,
        ["tile_style", "spacing", "vertical"],
        "Spacing vertical",
        tileStyle.spacing?.vertical,
      ),
    );
    controls.appendChild(
      renderStructuredCheckbox("Border", Boolean(border), (checked) =>
        updateDocumentSection(
          tab,
          sectionIndex,
          (nextSection) => {
            nextSection.tile_style.frame.border = checked
              ? border || defaultDocumentTileBorder()
              : null;
          },
          "Tile border updated.",
        ),
      ),
    );
    if (border) {
      controls.appendChild(
        renderDocumentDistanceField(
          tab,
          sectionIndex,
          ["tile_style", "frame", "border", "width"],
          "Border width",
          border.width,
        ),
      );
      controls.appendChild(
        renderManualRgbaColorEditor(
          tab,
          "Border",
          border.color || "#808080FF",
          (color, _status, options = {}) =>
            updateDocumentSectionPath(
              tab,
              sectionIndex,
              ["tile_style", "frame", "border", "color"],
              color,
              "Border color updated.",
              options,
            ),
        ),
      );
      controls.appendChild(
        renderDocumentSectionEnumField(
          tab,
          sectionIndex,
          ["tile_style", "frame", "border", "style"],
          "Line style",
          ["solid", "dotted", "dashed", "long-dashed", "dash-dot", "dash-dot-dot"],
          border.style || "solid",
        ),
      );
    }
    controls.appendChild(
      renderDocumentSectionEnumField(
        tab,
        sectionIndex,
        ["tile_style", "frame", "corners", "shape"],
        "Corners",
        ["square", "rounded", "cut"],
        frame.corners?.shape || "square",
      ),
    );
    if ((frame.corners?.shape || "square") !== "square") {
      controls.appendChild(
        renderDocumentDistanceField(
          tab,
          sectionIndex,
          ["tile_style", "frame", "corners", "radius"],
          "Corner radius",
          frame.corners?.radius,
        ),
      );
    }
    group.appendChild(controls);
    return group;
  }

  function renderDocumentInventoryCountLabelEditor(tab, countLabel, sectionIndex) {
    const group = makeElement("div", {
      className: "document-inventory-count-label-editor",
    });
    group.appendChild(makeElement("h5", { text: "Count label" }));
    const controls = makeElement("div", { className: "document-inventory-grid" });
    controls.appendChild(
      renderDocumentSectionEnumField(
        tab,
        sectionIndex,
        ["count_label", "mode"],
        "Mode",
        ["none", "always", "only-multiple"],
        countLabel.mode || "only-multiple",
      ),
    );
    controls.appendChild(
      renderDocumentTextField(
        tab,
        sectionIndex,
        ["count_label", "template"],
        "Template",
        countLabel.template || "x {count}",
      ),
    );
    controls.appendChild(
      renderDocumentSectionEnumField(
        tab,
        sectionIndex,
        ["count_label", "placement", "anchor"],
        "Anchor",
        [
          "top-left",
          "top-center",
          "top-right",
          "center-left",
          "center",
          "center-right",
          "bottom-left",
          "bottom-center",
          "bottom-right",
        ],
        countLabel.placement?.anchor || "bottom-right",
      ),
    );
    controls.appendChild(
      renderDocumentDistanceField(
        tab,
        sectionIndex,
        ["count_label", "placement", "offset_x"],
        "Offset X",
        countLabel.placement?.offset_x,
      ),
    );
    controls.appendChild(
      renderDocumentDistanceField(
        tab,
        sectionIndex,
        ["count_label", "placement", "offset_y"],
        "Offset Y",
        countLabel.placement?.offset_y,
      ),
    );
    controls.appendChild(
      renderManualRgbaColorEditor(
        tab,
        "Label",
        countLabel.style?.color || "#202020FF",
        (color, _status, options = {}) =>
          updateDocumentSectionPath(
            tab,
            sectionIndex,
            ["count_label", "style", "color"],
            color,
            "Label color updated.",
            options,
          ),
      ),
    );
    controls.appendChild(
      renderDocumentNumberField(
        tab,
        sectionIndex,
        ["count_label", "style", "font_size_pt"],
        "Font size",
        countLabel.style?.font_size_pt || "8",
        { min: "1", step: "0.5" },
      ),
    );
    group.appendChild(controls);
    return group;
  }

  function renderDocumentManualSectionEditor(tab, section, index) {
    const group = makeElement("div", {
      className: "manual-style-inline-section document-section-source-editor",
    });
    group.appendChild(makeElement("h4", { text: "Manual" }));
    group.appendChild(
      renderEditableAssetReference(tab, {
        assetType: "manual",
        value: section.manual?.id || "",
        required: true,
        placeholder: "Select manual",
        onChange: (assetId) =>
          updateDocumentSection(
            tab,
            index,
            (nextSection) => {
              nextSection.manual = { id: assetId };
            },
            "Section manual source updated.",
          ),
      }),
    );
    group.appendChild(
      renderEditableAssetReference(tab, {
        assetType: "manual-style",
        value: section.manual_style?.id || "",
        required: false,
        placeholder: "Default manual style",
        onChange: (assetId) =>
          updateDocumentSection(
            tab,
            index,
            (nextSection) => {
              nextSection.manual_style = assetId ? { id: assetId } : null;
            },
            "Section manual style updated.",
          ),
      }),
    );
    return group;
  }

  function renderDocumentImageSourceTypeSelector(tab, section, index) {
    return renderManualEnumSelect(
      "Source",
      ["image-directory", "image-list"],
      section.source?.type || "image-directory",
      (value) =>
        updateDocumentSection(
          tab,
          index,
          (nextSection) => {
            nextSection.source = defaultDocumentSectionSource(value, nextSection.source);
          },
          "Section source type updated.",
        ),
    );
  }

  function renderDocumentGallerySourceEditor(tab, section, index) {
    const source = section.source || { type: "image-directory", path: "" };
    const group = makeElement("div", {
      className: "manual-style-inline-section document-section-source-editor",
    });
    group.appendChild(makeElement("h4", { text: "Gallery source" }));
    group.appendChild(renderDocumentImageSourceTypeSelector(tab, section, index));
    if (source.type === "image-list") {
      group.appendChild(renderDocumentImageListEditor(tab, source.paths || [], index));
    } else {
      group.appendChild(
        renderStructuredTextInput("Path", source.path || "", (value) =>
          updateDocumentSectionSourceField(tab, index, "path", value),
        ),
      );
    }
    return group;
  }

  function renderDocumentImageListEditor(tab, paths, sectionIndex) {
    const list = makeElement("div", { className: "document-image-path-list" });
    for (const [pathIndex, path] of paths.entries()) {
      const row = makeElement("div", { className: "document-image-path-row" });
      row.appendChild(
        renderStructuredTextInput("Path", path, (value) =>
          updateDocumentSection(
            tab,
            sectionIndex,
            (nextSection) => {
              nextSection.source.paths[pathIndex] = value;
            },
            "Image path updated.",
            { rerender: false },
          ),
        ),
      );
      const remove = makeIconButton("trash", "Remove image path");
      remove.addEventListener("click", () =>
        updateDocumentSection(
          tab,
          sectionIndex,
          (nextSection) => {
            nextSection.source.paths.splice(pathIndex, 1);
          },
          "Image path removed.",
        ),
      );
      row.appendChild(remove);
      list.appendChild(row);
    }
    const add = makeElement("button", { className: "transformation-add-button", text: "Add image" });
    add.type = "button";
    add.addEventListener("click", () =>
      updateDocumentSection(
        tab,
        sectionIndex,
        (nextSection) => {
          nextSection.source.paths ||= [];
          nextSection.source.paths.push("");
        },
        "Image path added.",
      ),
    );
    list.appendChild(add);
    return list;
  }

  function renderDocumentGridLayoutEditor(tab, layout, sectionIndex) {
    const group = makeElement("div", {
      className: "manual-style-inline-section document-section-grid-layout-editor",
    });
    group.appendChild(makeElement("h4", { text: "Grid layout" }));
    const controls = makeElement("div", { className: "document-layout-grid" });
    controls.appendChild(renderDocumentNumberField(tab, sectionIndex, ["layout", "columns"], "Columns", layout.columns || 1, { min: "1", step: "1" }));
    controls.appendChild(renderDocumentNumberField(tab, sectionIndex, ["layout", "rows"], "Rows", layout.rows || 1, { min: "1", step: "1" }));
    controls.appendChild(renderDocumentDistanceField(tab, sectionIndex, ["layout", "column_gap"], "Column gap", layout.column_gap));
    controls.appendChild(renderDocumentDistanceField(tab, sectionIndex, ["layout", "row_gap"], "Row gap", layout.row_gap));
    controls.appendChild(
      renderDocumentSectionEnumField(
        tab,
        sectionIndex,
        ["layout", "fill_mode"],
        "Fill mode",
        ["sticky", "spaced"],
        layout.fill_mode || "sticky",
      ),
    );
    controls.appendChild(
      renderDocumentSectionEnumField(
        tab,
        sectionIndex,
        ["layout", "image_scaling", "mode"],
        "Image scaling",
        ["fit", "actual-size"],
        layout.image_scaling?.mode || "fit",
      ),
    );
    controls.appendChild(
      renderDocumentSectionEnumField(
        tab,
        sectionIndex,
        ["layout", "alignment", "horizontal"],
        "Horizontal",
        ["left", "center", "right"],
        layout.alignment?.horizontal || "center",
      ),
    );
    controls.appendChild(
      renderDocumentSectionEnumField(
        tab,
        sectionIndex,
        ["layout", "alignment", "vertical"],
        "Vertical",
        ["top", "center", "bottom"],
        layout.alignment?.vertical || "center",
      ),
    );
    controls.appendChild(
      renderStructuredCheckbox("Require aspect match", Boolean(layout.require_aspect_match), (checked) =>
        updateDocumentSection(
          tab,
          sectionIndex,
          (nextSection) => {
            nextSection.layout.require_aspect_match = checked;
          },
          "Aspect matching updated.",
          { rerender: false },
        ),
      ),
    );
    group.appendChild(controls);
    return group;
  }

  function renderDocumentLayeredPageEditor(tab, section, sectionIndex) {
    const group = makeElement("div", { className: "manual-style-inline-section" });
    group.appendChild(makeElement("h4", { text: "Layers" }));
    group.appendChild(renderDocumentLayerList(tab, section.layers || [], sectionIndex));
    return group;
  }

  return { renderDocumentEditor, renderManualAnimationStyleEditor, renderVideoEditor, renderVideoExportProfileEditor };
}
