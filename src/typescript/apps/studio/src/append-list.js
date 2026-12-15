import { uniqueCopiedName } from "./assets.js";
import { moveArrayItem } from "./document-editor.js";
import { makeIconButton } from "./preview-controls.js";

// Keep internal drags local to this list, including when a row hosts another list.
export function appendList({ list, add, noun, update }) {
  let source = null;
  function change(index, before) {
    const copy = before === null;
    if (!copy && (before === index || before === index + 1)) return;
    update((items) => {
      if (!items[index]) return;
      if (!copy) return moveArrayItem(items, index, before);
      const item = structuredClone(items[index]);
      item.name = uniqueCopiedName(item.name, items.map((row) => row.name), noun);
      items.push(item);
    }, copy ? "Item copied." : "Item moved.");
  }

  function target(element, before) {
    element.ondragover = (event) => {
      if (source === null) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = before === null ? "copy" : "move";
      element.classList.add("list-drop-active");
    };
    element.ondragleave = (event) => {
      if (!element.contains(event.relatedTarget)) element.classList.remove("list-drop-active");
    };
    element.ondrop = (event) => {
      if (source === null) return;
      event.preventDefault();
      event.stopPropagation();
      element.classList.remove("list-drop-active");
      change(source, before);
    };
  }

  target(add, null);
  return (row, header, index) => {
    const zone = document.createElement("div");
    zone.className = "list-insert-zone";
    target(zone, index);
    const handle = makeIconButton("drag-handle", "Reorder or copy " + noun);
    handle.draggable = true;
    handle.dataset.hint = "Drag between rows to move or onto Add to copy. Use arrow keys to move or Enter to copy.";
    handle.onclick = () => change(index, null);
    handle.onkeydown = (event) => {
      if (!["ArrowUp", "ArrowDown"].includes(event.key)) return;
      event.preventDefault();
      const last = list.querySelectorAll(":scope > .list-insert-zone").length - 1;
      if (event.key === "ArrowUp" && index > 0) change(index, index - 1);
      if (event.key === "ArrowDown" && index < last) change(index, index + 2);
    };
    handle.ondragstart = (event) => {
      source = index;
      event.dataTransfer.effectAllowed = "copyMove";
      event.dataTransfer.setData("application/x-bricklib-list-row", String(index));
    };
    handle.ondragend = () => {
      source = null;
      add.classList.remove("list-drop-active");
      list.querySelectorAll(".list-drop-active").forEach((item) => item.classList.remove("list-drop-active"));
    };
    header.prepend(handle);
    list.append(zone, row);
  };
}
