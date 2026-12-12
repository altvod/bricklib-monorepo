import { addDetail, assetFromTreeNode, makeElement, saveTreeExpansion } from "../foundation.js";
import { attachPanelScroller, makeMainSectionHeading } from "../operations.js";
import { createTreeIcon, makeActionButton } from "../preview-controls.js";
import { showError } from "../shell.js";
import { elements, state } from "../state.js";
import { isCollapsedTreeNode, registerTreeNode, setupAssetDragSource, treeNodeKey } from "../structure.js";

export function createOperations({collapseAllTreeNodes, expandAllTreeNodes, openStructureContextMenu, openTagCloud, openTreeNode}) {
  function renderOverview() {
    const project = state.project;
    elements.overviewPanel.replaceChildren();

    const actions = makeElement("div", { className: "main-section-actions" });
    const tagCloudButton = makeActionButton("secondary", "Tag cloud", "tag-cloud");
    tagCloudButton.type = "button";
    tagCloudButton.addEventListener("click", openTagCloud);
    actions.appendChild(tagCloudButton);
    elements.overviewPanel.appendChild(makeMainSectionHeading("Overview", actions));
    const grid = makeElement("div", {
      className: "main-section-content overview-grid",
    });
    const details = makeElement("dl", { className: "overview-info" });
    addDetail(details, "Project", project.id);
    addDetail(details, "Description", project.description || "-");
    addDetail(details, "Path", project.project_dir);
    grid.appendChild(details);

    elements.overviewPanel.appendChild(grid);
    attachPanelScroller("overview", grid);
  }

  function renderTree() {
    state.assetTreeKeys = {};
    state.projectFileTreeKeys = {};
    elements.structurePanel.replaceChildren();
    const actions = makeElement("div", {
      className: "main-section-actions structure-actions",
    });
    const expandButton = makeElement("button", {
      className: "action-button secondary",
      text: "Expand all",
    });
    expandButton.type = "button";
    expandButton.addEventListener("click", expandAllTreeNodes);
    const collapseButton = makeElement("button", {
      className: "action-button secondary",
      text: "Collapse all",
    });
    collapseButton.type = "button";
    collapseButton.addEventListener("click", collapseAllTreeNodes);
    actions.appendChild(expandButton);
    actions.appendChild(collapseButton);
    elements.structurePanel.appendChild(makeMainSectionHeading("Structure", actions));

    const content = makeElement("div", {
      className: "main-section-content structure-content",
    });
    const tree = makeElement("ul", { className: "tree-list" });
    tree.appendChild(renderTreeNode(state.tree, "", { libraryId: null }));
    content.appendChild(tree);
    elements.structurePanel.appendChild(content);
    attachPanelScroller("structure", content);
  }

  function renderTreeNode(node, parentKey = "", context = { libraryId: null }) {
    const nodeKey = treeNodeKey(node, parentKey);
    const childContext = {
      ...context,
      libraryId: node.kind === "library" ? node.id : context.libraryId,
    };
    const item = makeElement("li", { className: "tree-node" });
    const row = makeElement("div", { className: "tree-row" });
    row.dataset.treeNodeKey = nodeKey;
    const button = makeElement("button", { className: "tree-button" });
    button.type = "button";
    button.title = node.title || node.id;
    row.classList.toggle("selected", nodeKey === state.selectedTreeNodeKey);

    const marker = makeElement("span", {
      className: "tree-marker",
      text: node.children && node.children.length > 0 ? "-" : "",
    });
    button.appendChild(marker);
    button.appendChild(createTreeIcon(node));
    button.appendChild(makeElement("span", { text: node.title || node.id }));
    row.appendChild(button);
    item.appendChild(row);
    registerTreeNode(node, nodeKey, childContext);
    const asset = assetFromTreeNode(node);
    if (asset) {
      setupAssetDragSource(button, asset);
    }
    row.addEventListener("contextmenu", (event) => {
      event.preventDefault();
      event.stopPropagation();
      openStructureContextMenu(node, childContext, nodeKey, event.clientX, event.clientY);
    });

    if (node.children && node.children.length > 0) {
      const children = makeElement("ul");
      for (const child of node.children) {
        children.appendChild(renderTreeNode(child, nodeKey, childContext));
      }
      const collapsed = isCollapsedTreeNode(node, nodeKey);
      children.hidden = collapsed;
      marker.textContent = collapsed ? "+" : "-";
      item.appendChild(children);
      const toggle = () => {
        const hidden = children.hidden;
        children.hidden = !hidden;
        marker.textContent = hidden ? "-" : "+";
        state.selectedTreeNodeKey = nodeKey;
        state.treeExpansion[nodeKey] = hidden;
        saveTreeExpansion();
        renderTree();
      };
      marker.addEventListener("click", (event) => {
        event.stopPropagation();
        toggle();
      });
      button.addEventListener("click", () => {
        if (node.asset_ref || node.config_ref) {
          openTreeNode(node, childContext).catch(showError);
          renderTree();
          return;
        }
        toggle();
      });
    } else {
      button.addEventListener("click", () => {
        openTreeNode(node, childContext).catch(showError);
        renderTree();
      });
    }

    return item;
  }

  return { renderOverview, renderTree };
}
