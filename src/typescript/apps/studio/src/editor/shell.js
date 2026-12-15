import { loadModels } from "../model-browser.js";
import { loadJson } from "../api.ts";
import { captureMainPanelScroll, rememberMainPanelScroll, restoreMainPanelScroll } from "../operations.js";
import { state } from "../state.js";
import { fillFilters, loadAllBrowserItems } from "../structure.js";

export function createShell({loadBrowserItems, renderOverview, renderTree}) {
  async function reloadProjectData() {
    const scrollSnapshot = captureMainPanelScroll();
    const [project, tree] = await Promise.all([
      loadJson("/api/project"),
      loadJson("/api/project/tree"),
    ]);
    state.project = project;
    state.tree = tree;
    renderOverview();
    renderTree();
    fillFilters();
    await loadAllBrowserItems();
    await loadBrowserItems();
    await loadModels();
    rememberMainPanelScroll(scrollSnapshot);
    restoreMainPanelScroll(scrollSnapshot);
  }

  return { reloadProjectData };
}
