import { assetCardPreviewSupported, browserItemIconName, browserItemTitle, defaultAssetPreviewDimensions, previewDimensionsForPreview, previewImageUrl, previewStateKey, renderMaterialPreview, renderTransformTemplatePreview, renderVariablePreview } from "../browser.js";
import { previewAvailableForAsset } from "../editing.js";
import { addDetail, assetKey, isBrowserAsset, makeElement, text } from "../foundation.js";
import { createIcon } from "../icons.ts";
import { rendererStatus } from "./renderer-preview.js";
import { rendererPolicy } from "../preview.js";
import { loadAssetPreview } from "../models.js";
import { hideAssetDetails, previewAssetGeneration, previewOptionsForElement, scheduleHideAssetDetails, showAssetDetails } from "../preview.js";
import { assetIconName } from "../preview-controls.js";
import { assetOwnerLabel } from "../references.js";
import { showError } from "../shell.js";
import { connectionPreviewAssetTypes, elements, generatedPreviewAssetTypes, maxConcurrentPreviewRequests, state } from "../state.js";
import { setupAssetDragSource } from "../structure.js";
import { browserItemKey } from "../values.js";

export function createBrowser({appendPreviewOverlayControls, observePreviewElement, openAsset, openProjectFile, refreshAssetPreviewDisplays}) {
  function renderAssets() {
    elements.assetList.replaceChildren();
    if (state.assetsLoading && state.assets.length === 0) {
      elements.assetList.appendChild(
        makeElement("p", { className: "status-line", text: "Loading assets..." }),
      );
      return;
    }
    if (state.assetsError) {
      elements.assetList.appendChild(
        makeElement("p", { className: "error-line", text: state.assetsError }),
      );
      return;
    }
    if (state.assets.length === 0) {
      elements.assetList.appendChild(
        makeElement("p", { className: "status-line", text: "No matching items." }),
      );
      return;
    }

    for (const item of state.assets) {
      const card = makeElement("button", { className: "asset-card" });
      card.type = "button";
      card.dataset.browserItemKey = browserItemKey(item);
      card.classList.toggle(
        "selected",
        browserItemKey(item) === state.selectedBrowserItemKey,
      );
      if (isBrowserAsset(item)) {
        card.dataset.assetKey = assetKey(item);
        setupAssetDragSource(card, item);
        card.setAttribute(
          "aria-label",
          `${item.asset_id}, ${assetOwnerLabel(item)} ${item.asset_type}`,
        );
      } else {
        card.setAttribute("aria-label", `${item.title || item.id}, ${item.kind}`);
      }
      const previewSupported = isBrowserAsset(item) && assetCardPreviewSupported(item);
      card.classList.toggle("no-preview", !previewSupported);
      let preview = null;
      if (previewSupported) {
        preview = makeElement("div", { className: "asset-card-preview" });
        preview.dataset.previewAssetKey = assetKey(item);
        card.appendChild(preview);
      }

      const title = makeElement("strong", { className: "asset-card-title" });
      title.appendChild(createIcon(browserItemIconName(item), "asset-card-icon"));
      title.appendChild(makeElement("span", { text: browserItemTitle(item) }));
      card.appendChild(title);

      const details = makeElement("dl", { className: "asset-card-details" });
      if (isBrowserAsset(item)) {
        addDetail(details, "Owner", assetOwnerLabel(item));
        addDetail(details, "Asset type", item.asset_type);
        addDetail(details, "Source file", item.source_filename || "-");
        addDetail(details, "Tags", item.tags.join(", ") || "-");
      } else {
        addDetail(details, "Owner", item.project_id || state.project?.id || "project");
        addDetail(details, "Config type", item.kind);
        addDetail(details, "Source file", item.source_filename || "-");
      }
      card.appendChild(details);

      card.addEventListener("mouseenter", (event) => showAssetDetails(details, event));
      card.addEventListener("mousemove", (event) => showAssetDetails(details, event));
      card.addEventListener("focus", () => showAssetDetails(details, null, card));
      card.addEventListener("mouseleave", () => scheduleHideAssetDetails(details));
      card.addEventListener("blur", () => hideAssetDetails(details));
      card.addEventListener("click", () => {
        if (isBrowserAsset(item)) {
          openAsset(item).catch(showError);
        } else {
          openProjectFile(item.config_ref, item.title || item.id).catch(showError);
        }
      });
      elements.assetList.appendChild(card);
      if (preview && isBrowserAsset(item)) {
        initializeAssetPreview(item, preview);
      }
    }
  }

  function initializeAssetPreview(asset, container) {
    if (!container.classList.contains("asset-card-preview")) {
      observePreviewElement(container);
    }
    const options = previewOptionsForElement(container);
    renderAssetPreview(asset, container, options);
    enqueueAssetPreview(asset, container, options);
  }

  function renderAssetPreview(asset, container, options = previewOptionsForElement(container)) {
    const isAssetCard = container.classList.contains("asset-card-preview");
    if (isAssetCard && asset.asset_type === "material") {
      renderMaterialPreview(asset, container);
      return;
    }
    if (asset.asset_type === "variable") {
      renderVariablePreview(asset, container);
      return;
    }
    if (isAssetCard && asset.asset_type === "transform-template") {
      renderTransformTemplatePreview(asset, container);
      return;
    }
    const dimensions = previewDimensionsForPreview(asset, container);
    const key = previewStateKey(asset, dimensions, options);
    container.dataset.previewStateKey = key;
    const previewState = state.previewStates[key];
    if (asset.asset_type === "renderer-preset" && options.tab) {
      rendererStatus(container, previewState, options);
    }
    container.replaceChildren();
    container.dataset.previewStatus = previewState?.status || "placeholder";
    if (container.classList.contains("set-brick-thumbnail")) {
      container.title = "";
      if (previewState?.status === "error") {
        container.title = previewState.message || "Preview error";
        container.appendChild(createIcon("file", "asset-card-preview-icon"));
        return;
      }
      if (["queued", "rendering"].includes(previewState?.status)) {
        container.appendChild(makeElement("span", { className: "preview-spinner" }));
        return;
      }
    }
    if (previewState?.status === "ready" && previewState.previewUrl) {
      if (
        connectionPreviewAssetTypes.has(asset.asset_type) &&
        !container.classList.contains("materialization-preview") &&
        container.classList.contains("asset-card-preview")
      ) {
        renderConnectionAssetCardPreview(asset, previewState, container, options);
        return;
      }
      const image = makeElement("img", { className: "asset-preview-image" });
      image.src = previewImageUrl(previewState.previewUrl);
      image.alt = "";
      container.appendChild(image);
      appendPreviewOverlayControls(asset, container, options);
      return;
    }
    if (previewState?.status === "queued" || previewState?.status === "rendering") {
      const status = makeElement("div", { className: "asset-preview-status" });
      status.appendChild(makeElement("span", { className: "preview-spinner" }));
      status.appendChild(
        makeElement("span", {
          text: previewState.status === "queued" ? "Queued" : "Rendering...",
        }),
      );
      container.appendChild(status);
      appendPreviewOverlayControls(asset, container, options);
      return;
    }
    if (previewState?.status === "error") {
      const status = makeElement("div", { className: "asset-preview-status error" });
      status.appendChild(createIcon("file", "asset-card-preview-icon"));
      status.appendChild(
        makeElement("span", {
          text: previewState.message || "Preview error",
        }),
      );
      container.appendChild(status);
      appendPreviewOverlayControls(asset, container, options);
      return;
    }
    container.appendChild(
      createIcon(assetIconName(asset.asset_type), "asset-card-preview-icon"),
    );
    appendPreviewOverlayControls(asset, container, options);
  }

  function renderConnectionAssetCardPreview(asset, previewState, container, options) {
    const content = makeElement("div", { className: "connection-asset-preview-card" });
    const imageFrame = makeElement("div", {
      className: "connection-asset-preview-image-frame",
    });
    const image = makeElement("img", {
      className: "connection-asset-preview-image",
    });
    image.src = previewImageUrl(previewState.previewUrl);
    image.alt = "";
    imageFrame.appendChild(image);
    content.appendChild(imageFrame);

    const connectionList = makeElement("div", {
      className: "connection-asset-preview-list",
    });
    const connections = asset.preview?.connections || [];
    if (connections.length === 0) {
      connectionList.appendChild(
        makeElement("span", {
          className: "connection-asset-preview-empty",
          text: "No connections",
        }),
      );
    } else {
      for (const connection of connections) {
        const name = text(connection.name);
        const portId = text(connection.connection_port_id);
        const item = makeElement("div", {
          className: "connection-asset-preview-item",
        });
        item.title = portId === "-" ? name : `${name} (${portId})`;
        if (portId !== "-") {
          item.dataset.connectionPortId = portId;
        }
        item.appendChild(createIcon("connection-port", "connection-asset-preview-icon"));
        item.appendChild(makeElement("span", { text: name }));
        connectionList.appendChild(item);
      }
    }
    content.appendChild(connectionList);
    container.appendChild(content);
    appendPreviewOverlayControls(asset, container, options);
  }

  function enqueueAssetPreview(
    asset,
    container = null,
    options = container ? previewOptionsForElement(container) : {},
  ) {
    const isAssetCard = container?.classList.contains("asset-card-preview");
    if (asset.asset_type === "variable") {
      return;
    }
    if (asset.asset_type === "renderer-preset" && !options.draftContent) return;
    if (isAssetCard && generatedPreviewAssetTypes.has(asset.asset_type)) {
      return;
    }
    if (!previewAvailableForAsset(asset)) {
      return;
    }
    const dimensions = container
      ? previewDimensionsForPreview(asset, container)
      : defaultAssetPreviewDimensions(asset);
    const key = previewStateKey(asset, dimensions, options);
    const previewState = state.previewStates[key];
    if (asset.asset_type === "renderer-preset") {
      const ui = options.tab.companionState;
      if (ui.rendererKey !== key) {
        ui.rendererRequest?.abort();
        ui.rendererKey = key;
      }
    }
    if (
      previewState?.status === "ready" ||
      previewState?.status === "rendering" ||
      state.previewQueuedKeys.has(key)
    ) {
      return;
    }
    if (asset.asset_type === "renderer-preset") {
      const { engine } = rendererPolicy(options.tab, options.draftContent);
      if (engine && !engine.available && options.rendererSelection.render_role !== "navigation") {
        state.previewStates[key] = {status:"error", message:engine.reason || "Renderer unavailable"};
        refreshAssetPreviewDisplays(key);
        return;
      }
      const controller = new AbortController();
      options.tab.companionState.rendererRequest = controller;
      options.signal = controller.signal;
      controller.signal.onabort = () => {
        if (state.previewStates[key]?.signal !== controller.signal) return;
        state.previewQueuedKeys.delete(key);
        state.previewStates[key] = {status: "error", message: "Preview cancelled. Refresh to retry."};
        refreshAssetPreviewDisplays(key);
      };
    }
    state.previewStates[key] = { status: "queued", signal: options.signal };
    state.previewQueuedKeys.add(key);
    state.previewQueue.push({
      asset,
      assetGeneration: previewAssetGeneration(asset),
      dimensions,
      key,
      options,
    });
    refreshAssetPreviewDisplays(key);
    runPreviewQueue();
  }

  function runPreviewQueue() {
    while (
      state.previewActiveCount < maxConcurrentPreviewRequests &&
      state.previewQueue.length > 0
    ) {
      const job = state.previewQueue.shift();
      const { asset, dimensions, key } = job;
      if (job.options.signal?.aborted) continue;
      state.previewQueuedKeys.delete(key);
      state.previewActiveCount += 1;
      const generation = state.previewGeneration;
      const assetGeneration = job.assetGeneration ?? previewAssetGeneration(asset);
      state.previewStates[key] = { status: "rendering", signal: job.options.signal };
      refreshAssetPreviewDisplays(key);
      loadAssetPreview(asset, dimensions, job.options)
        .then((payload) => {
          if (
            job.options.signal?.aborted || generation !== state.previewGeneration ||
            assetGeneration !== previewAssetGeneration(asset)
          ) {
            return;
          }
          state.previewStates[key] =
            payload.status === "ready" && payload.preview_url
              ? {
                  status: "ready", previewUrl: payload.preview_url,
                  engine: payload.renderer?.engine, seconds: payload.render_seconds,
                  size: payload.render_width + " × " + payload.render_height, cached: payload.cache_hit,
                }
              : { status: "error", message: payload.message || "Preview unavailable" };
        })
        .catch((error) => {
          if (
            job.options.signal?.aborted || generation !== state.previewGeneration ||
            assetGeneration !== previewAssetGeneration(asset)
          ) {
            return;
          }
          state.previewStates[key] = { status: "error", message: error.message };
        })
        .finally(() => {
          if (generation !== state.previewGeneration) {
            return;
          }
          state.previewActiveCount -= 1;
          if (assetGeneration === previewAssetGeneration(asset)) {
            refreshAssetPreviewDisplays(key);
          }
          runPreviewQueue();
        });
    }
  }

  return { enqueueAssetPreview, initializeAssetPreview, renderAssetPreview, renderAssets };
}
