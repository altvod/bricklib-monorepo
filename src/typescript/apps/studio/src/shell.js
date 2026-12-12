import { makeElement } from "./foundation.js";
import { elements, themeStorageKey, themes } from "./state.js";

function applyTheme(theme) {
  const selectedTheme = themes.includes(theme) ? theme : "light";
  document.documentElement.dataset.theme = selectedTheme;
  localStorage.setItem(themeStorageKey, selectedTheme);
  elements.themeSelect.value = selectedTheme;
}

function restoreTheme() {
  applyTheme(localStorage.getItem(themeStorageKey) || "light");
}

function showError(error) {
  elements.editorContent.replaceChildren(
    makeElement("p", { className: "error-line", text: error.message }),
  );
}

export { applyTheme, restoreTheme, showError };
