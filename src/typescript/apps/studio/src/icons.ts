
function createIcon(name: string, className = "") {
  const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  icon.classList.add("ui-icon");
  for (const item of className.split(" ").filter(Boolean)) {
    icon.classList.add(item);
  }
  icon.setAttribute("aria-hidden", "true");
  icon.setAttribute("focusable", "false");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#icon-${name}`);
  icon.appendChild(use);
  return icon;
}

export { createIcon };
