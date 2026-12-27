import { assetKey, makeElement, normalizePageFormatDistance, stableStringHash } from "./foundation.js";
import { createIcon } from "./icons.ts";
import { pageFormatDistanceToMillimeters, pageFormatDistanceUnitLabel, pageFormatDraft } from "./page-format.js";
import { assetIconName } from "./preview-controls.js";
import { setBrickDragMimeType, state } from "./state.js";
import { knownAssetsOfType, normalizePageFormatPadding } from "./values.js";

function renderPageFormatPreviewSvg(tab, options = {}) {
  const draft = pageFormatDraft(tab);
  const marginSet = pageFormatPreviewMargins(tab, draft);
  const metrics = pageFormatPreviewMetrics(draft, marginSet);
  const svg = makeSvgElement("svg", {
    className: `page-format-preview-svg${
      options.large ? " page-format-preview-svg-large" : ""
    }`,
    viewBox: "0 0 760 520",
    role: "img",
    "aria-label": "Page format preview",
  });
  const defs = makeSvgElement("defs");
  const marker = makeSvgElement("marker", {
    id: `page-format-arrow-${tab.tabId}`,
    viewBox: "0 0 8 8",
    refX: "4",
    refY: "4",
    markerWidth: "6",
    markerHeight: "6",
    orient: "auto-start-reverse",
  });
  marker.appendChild(makeSvgElement("path", { d: "M 0 0 L 8 4 L 0 8 z" }));
  defs.appendChild(marker);
  svg.appendChild(defs);

  svg.appendChild(
    pageFormatPreviewRect(metrics.bleedRect, "page-format-preview-bleed"),
  );
  svg.appendChild(
    pageFormatPreviewRect(metrics.pageRect, "page-format-preview-page"),
  );
  svg.appendChild(
    pageFormatPreviewRect(metrics.marginRect, "page-format-preview-margin"),
  );
  svg.appendChild(
    pageFormatPreviewRect(metrics.safeRect, "page-format-preview-safe"),
  );

  const arrowId = `url(#page-format-arrow-${tab.tabId})`;
  appendPageFormatMeasurements(svg, draft, marginSet, metrics, arrowId);
  appendPageFormatPreviewLegend(svg);
  return svg;
}

function renderDocumentExportRunningState(exportState) {
  const status = makeElement("div", { className: "document-export-running" });
  // document-export-spinner is rendered by renderOperationProgress when progress is unknown.
  status.appendChild(
    renderOperationProgress(
      exportState.progress,
      exportState.message || exportState.label || "Exporting document...",
    ),
  );
  return status;
}

function renderOperationProgress(progress, fallbackLabel) {
  const container = makeElement("div", { className: "operation-progress" });
  const label = progress?.stage_label || progress?.message || fallbackLabel;
  container.appendChild(
    makeElement("div", {
      className: "operation-progress-label",
      text: label,
    }),
  );
  const fraction = operationProgressFraction(progress);
  if (fraction == null) {
    container.appendChild(
      makeElement("span", {
        className: "preview-spinner document-export-spinner",
      }),
    );
    return container;
  }
  const bar = makeElement("div", { className: "operation-progress-bar" });
  const fill = makeElement("div", {
    className: "operation-progress-bar-fill",
  });
  fill.style.width = `${Math.max(0, Math.min(100, fraction * 100))}%`;
  bar.appendChild(fill);
  container.appendChild(bar);
  const completed = progress.stage_completed ?? progress.overall_completed;
  const total = progress.stage_total ?? progress.overall_total;
  if (completed != null && total != null) {
    container.appendChild(
      makeElement("div", {
        className: "operation-progress-meta",
        text: `${completed} / ${total}`,
      }),
    );
  }
  return container;
}

function operationProgressFraction(progress) {
  if (!progress) {
    return null;
  }
  const completed = progress.stage_completed ?? progress.overall_completed;
  const total = progress.stage_total ?? progress.overall_total;
  if (typeof completed !== "number" || typeof total !== "number" || total <= 0) {
    return null;
  }
  return completed / total;
}

function documentExportFormats() {
  return [
    ["pdf", "PDF"],
    ["docx", "DOCX"],
  ];
}

function documentExportState(tab) {
  tab.companionState ||= {};
  tab.companionState.documentExport ||= {};
  const exportState = tab.companionState.documentExport;
  exportState.format = documentExportFormat(tab);
  exportState.exportProfileId = documentExportProfileId(tab);
  exportState.status ||= "idle";
  return exportState;
}

function documentExportFormat(tab) {
  const value = tab.companionState?.documentExport?.format;
  return documentExportFormats().some(([format]) => format === value) ? value : "pdf";
}

function setDocumentExportFormat(tab, format) {
  tab.companionState ||= {};
  tab.companionState.documentExport ||= {};
  tab.companionState.documentExport.format = documentExportFormats().some(
    ([value]) => value === format,
  )
    ? format
    : "pdf";
}

function documentExportProfileId(tab) {
  const value = tab.companionState?.documentExport?.exportProfileId;
  return typeof value === "string" ? value : "";
}

function setDocumentExportProfileId(tab, profileId) {
  tab.companionState ||= {};
  tab.companionState.documentExport ||= {};
  tab.companionState.documentExport.exportProfileId = profileId || "";
}

function clearDocumentExportPoll(tab) {
  tab.companionState?.documentExport?.unsubscribeOperation?.();
  if (tab.companionState?.documentExport) {
    delete tab.companionState.documentExport.unsubscribeOperation;
  }
}

function renderVideoExportRunningState(exportState) {
  const status = makeElement("div", { className: "document-export-running" });
  // document-export-spinner is rendered by renderOperationProgress when progress is unknown.
  status.appendChild(
    renderOperationProgress(
      exportState.progress,
      exportState.message || exportState.label || "Exporting video...",
    ),
  );
  return status;
}

function videoExportState(tab) {
  tab.companionState ||= {};
  tab.companionState.videoExport ||= {};
  const exportState = tab.companionState.videoExport;
  exportState.exportProfileId = videoExportProfileId(tab);
  exportState.status ||= "idle";
  return exportState;
}

function videoExportProfileId(tab) {
  const value = tab.companionState?.videoExport?.exportProfileId;
  if (typeof value === "string" && value) {
    return value;
  }
  const assets = knownAssetsOfType("video-export-profile", tab.asset.owner_id);
  return assets[0]?.asset_id || "";
}

function setVideoExportProfileId(tab, profileId) {
  tab.companionState ||= {};
  tab.companionState.videoExport ||= {};
  tab.companionState.videoExport.exportProfileId = profileId || "";
}

function clearVideoExportPoll(tab) {
  tab.companionState?.videoExport?.unsubscribeOperation?.();
  if (tab.companionState?.videoExport) {
    delete tab.companionState.videoExport.unsubscribeOperation;
  }
}

function documentPreviewStateKey(tab, snapshot) {
  return `${assetKey(tab.asset)}:document-pages:${state.previewGeneration}:${Boolean(tab.companionState?.explicitPreview)}:${stableStringHash(
    snapshot.content,
  )}`;
}

function pageFormatPreviewMetrics(draft, margins) {
  const viewWidth = 760;
  const viewHeight = 520;
  const pageWidth = Math.max(1, pageFormatDistanceToMillimeters(draft.pageSize.width));
  const pageHeight = Math.max(1, pageFormatDistanceToMillimeters(draft.pageSize.height));
  const bleed = pageFormatPaddingMillimeters(draft.bleed);
  const margin = pageFormatPaddingMillimeters(margins);
  const safe = pageFormatPaddingMillimeters(draft.safeArea);
  const outerWidth = Math.max(1, pageWidth + bleed.left + bleed.right);
  const outerHeight = Math.max(1, pageHeight + bleed.top + bleed.bottom);
  const lane = { left: 132, right: 132, top: 74, bottom: 96 };
  const scale = Math.min(
    (viewWidth - lane.left - lane.right) / outerWidth,
    (viewHeight - lane.top - lane.bottom) / outerHeight,
  );
  const outer = {
    x: (viewWidth - outerWidth * scale) / 2,
    y: (viewHeight - outerHeight * scale) / 2,
    width: outerWidth * scale,
    height: outerHeight * scale,
  };
  const page = {
    x: outer.x + bleed.left * scale,
    y: outer.y + bleed.top * scale,
    width: pageWidth * scale,
    height: pageHeight * scale,
  };
  return {
    viewWidth,
    viewHeight,
    scale,
    pageSize: { width: pageWidth, height: pageHeight },
    bleed,
    margin,
    safe,
    bleedRect: outer,
    pageRect: page,
    marginRect: insetRect(page, margin, scale),
    safeRect: insetRect(page, safe, scale),
  };
}

function insetRect(rect, padding, scale) {
  return {
    x: rect.x + padding.left * scale,
    y: rect.y + padding.top * scale,
    width: Math.max(0, rect.width - (padding.left + padding.right) * scale),
    height: Math.max(0, rect.height - (padding.top + padding.bottom) * scale),
  };
}

function appendPageFormatMeasurements(svg, draft, margins, metrics, arrowId) {
  const page = metrics.pageRect;
  const bleed = metrics.bleedRect;
  const safe = metrics.safeRect;
  const margin = metrics.marginRect;
  const xMid = page.x + page.width / 2;
  const yMid = page.y + page.height / 2;

  appendMeasurementLine(svg, {
    x1: page.x,
    y1: page.y + page.height + 34,
    x2: page.x + page.width,
    y2: page.y + page.height + 34,
    label: pageFormatMeasurementLabel("Width", draft.pageSize.width),
    labelX: xMid,
    labelY: page.y + page.height + 52,
    arrowId,
  });
  appendMeasurementLine(svg, {
    x1: page.x + page.width + 34,
    y1: page.y,
    x2: page.x + page.width + 34,
    y2: page.y + page.height,
    label: pageFormatMeasurementLabel("Height", draft.pageSize.height),
    labelX: page.x + page.width + 74,
    labelY: yMid,
    arrowId,
    vertical: true,
  });

  appendVerticalSideMeasurement(svg, page.x - 24, bleed.y, page.y, draft.bleed.top, "Bleed top", arrowId);
  appendVerticalSideMeasurement(svg, page.x - 24, page.y + page.height, bleed.y + bleed.height, draft.bleed.bottom, "Bleed bottom", arrowId);
  appendHorizontalSideMeasurement(svg, bleed.x, page.x, page.y - 24, draft.bleed.left, "Bleed left", arrowId);
  appendHorizontalSideMeasurement(svg, page.x + page.width, bleed.x + bleed.width, page.y - 24, draft.bleed.right, "Bleed right", arrowId);

  appendVerticalSideMeasurement(svg, page.x + page.width * 0.18, page.y, margin.y, margins.top, "Margin top", arrowId);
  appendVerticalSideMeasurement(svg, page.x + page.width * 0.18, margin.y + margin.height, page.y + page.height, margins.bottom, "Margin bottom", arrowId);
  appendHorizontalSideMeasurement(svg, page.x, margin.x, yMid - 12, margins.left, "Margin left", arrowId);
  appendHorizontalSideMeasurement(svg, margin.x + margin.width, page.x + page.width, yMid - 12, margins.right, "Margin right", arrowId);

  appendVerticalSideMeasurement(svg, page.x + page.width * 0.82, page.y, safe.y, draft.safeArea.top, "Safe top", arrowId);
  appendVerticalSideMeasurement(svg, page.x + page.width * 0.82, safe.y + safe.height, page.y + page.height, draft.safeArea.bottom, "Safe bottom", arrowId);
  appendHorizontalSideMeasurement(svg, page.x, safe.x, yMid + 18, draft.safeArea.left, "Safe left", arrowId);
  appendHorizontalSideMeasurement(svg, safe.x + safe.width, page.x + page.width, yMid + 18, draft.safeArea.right, "Safe right", arrowId);
}

function appendVerticalSideMeasurement(svg, x, y1, y2, distance, label, arrowId) {
  appendMeasurementLine(svg, {
    x1: x,
    y1,
    x2: x,
    y2,
    label: pageFormatMeasurementLabel(label, distance),
    labelX: x - 12,
    labelY: (y1 + y2) / 2,
    arrowId,
    vertical: true,
    anchor: "end",
  });
}

function appendHorizontalSideMeasurement(svg, x1, x2, y, distance, label, arrowId) {
  appendMeasurementLine(svg, {
    x1,
    y1: y,
    x2,
    y2: y,
    label: pageFormatMeasurementLabel(label, distance),
    labelX: (x1 + x2) / 2,
    labelY: y - 8,
    arrowId,
  });
}

function appendMeasurementLine(svg, options) {
  const group = makeSvgElement("g", { className: "page-format-measurement" });
  group.appendChild(
    makeSvgElement("line", {
      x1: options.x1,
      y1: options.y1,
      x2: options.x2,
      y2: options.y2,
      "marker-start": options.arrowId,
      "marker-end": options.arrowId,
    }),
  );
  const textEl = makeSvgElement("text", {
    x: options.labelX,
    y: options.labelY,
    "text-anchor": options.anchor || "middle",
  });
  if (options.vertical) {
    textEl.setAttribute(
      "transform",
      `rotate(-90 ${options.labelX} ${options.labelY})`,
    );
  }
  textEl.textContent = options.label;
  group.appendChild(textEl);
  svg.appendChild(group);
}

function appendPageFormatPreviewLegend(svg) {
  const items = [
    ["Trim", "page-format-preview-page"],
    ["Bleed", "page-format-preview-bleed"],
    ["Margins", "page-format-preview-margin"],
    ["Safe", "page-format-preview-safe"],
  ];
  const group = makeSvgElement("g", { className: "page-format-preview-legend" });
  items.forEach(([label, className], index) => {
    const y = 24 + index * 18;
    group.appendChild(
      makeSvgElement("line", {
        class: className,
        x1: 608,
        y1: y - 4,
        x2: 638,
        y2: y - 4,
      }),
    );
    const textEl = makeSvgElement("text", { x: 646, y });
    textEl.textContent = label;
    group.appendChild(textEl);
  });
  svg.appendChild(group);
}

function pageFormatPreviewRect(rect, className) {
  return makeSvgElement("rect", {
    class: className,
    x: rect.x,
    y: rect.y,
    width: rect.width,
    height: rect.height,
  });
}

function pageFormatPaddingMillimeters(padding) {
  const normalized = normalizePageFormatPadding(padding);
  return {
    top: pageFormatDistanceToMillimeters(normalized.top),
    right: pageFormatDistanceToMillimeters(normalized.right),
    bottom: pageFormatDistanceToMillimeters(normalized.bottom),
    left: pageFormatDistanceToMillimeters(normalized.left),
  };
}

function pageFormatMeasurementLabel(label, distance) {
  const normalized = normalizePageFormatDistance(distance);
  return `${label}: ${normalized.value} ${pageFormatDistanceUnitLabel(normalized.unit)}`;
}

function pageFormatPreviewPageOptions(draft) {
  const options = ["default"];
  if (draft.margins.odd) {
    options.push("odd");
  }
  if (draft.margins.even) {
    options.push("even");
  }
  return options;
}

function pageFormatPreviewPageLabel(value) {
  return {
    default: "Default",
    odd: "Odd pages",
    even: "Even pages",
  }[value] || "Default";
}

function pageFormatPreviewPage(tab, draft = pageFormatDraft(tab)) {
  tab.companionState ||= {};
  const available = pageFormatPreviewPageOptions(draft);
  if (available.includes(tab.companionState.pageFormatPreviewPage)) {
    return tab.companionState.pageFormatPreviewPage;
  }
  tab.companionState.pageFormatPreviewPage = available[0];
  return tab.companionState.pageFormatPreviewPage;
}

function setPageFormatPreviewPage(tab, value) {
  tab.companionState ||= {};
  tab.companionState.pageFormatPreviewPage = value;
}

function pageFormatPreviewMargins(tab, draft = pageFormatDraft(tab)) {
  const selected = pageFormatPreviewPage(tab, draft);
  return draft.margins[selected] || draft.margins.default;
}

function makeSvgElement(tagName, attributes = {}) {
  const element = document.createElementNS("http://www.w3.org/2000/svg", tagName);
  for (const [name, value] of Object.entries(attributes)) {
    element.setAttribute(name === "className" ? "class" : name, String(value));
  }
  return element;
}

function renderPresetPreviewPlaceholder(tab) {
  const preview = makeElement("div", {
    className: "editor-preview preset-preview-placeholder",
  });
  const iconName = tab.scope === "asset" ? assetIconName(tab.asset.asset_type) : "scene-preset";
  preview.appendChild(createIcon(iconName, "asset-card-preview-icon"));
  preview.appendChild(
    makeElement("p", {
      className: "status-line",
      text: "Simulated preset preview pending.",
    }),
  );
  return preview;
}

function setupSetBrickDragSource(element, tab, index) {
  element.draggable = true;
  element.addEventListener("dragstart", (event) => {
    const row = element.closest(".set-brick-editor");
    if (row) {
      const rect = row.getBoundingClientRect();
      event.dataTransfer.setDragImage(
        row,
        event.clientX - rect.left,
        event.clientY - rect.top,
      );
    }
    const payload = { tabId: tab.tabId, index };
    state.activeSetBrickDrag = payload;
    event.dataTransfer.effectAllowed = "copyMove";
    event.dataTransfer.setData(setBrickDragMimeType, JSON.stringify(payload));
    row?.classList.add("dragging");
  });
  element.addEventListener("dragend", () => {
    element.closest(".set-brick-editor")?.classList.remove("dragging");
    state.activeSetBrickDrag = null;
  });
}

export { clearDocumentExportPoll, clearVideoExportPoll, documentExportFormats, documentExportState, documentPreviewStateKey, operationProgressFraction, pageFormatPreviewPage, pageFormatPreviewPageLabel, pageFormatPreviewPageOptions, renderDocumentExportRunningState, renderPageFormatPreviewSvg, renderVideoExportRunningState, setDocumentExportFormat, setDocumentExportProfileId, setPageFormatPreviewPage, setVideoExportProfileId, setupSetBrickDragSource, videoExportState };
