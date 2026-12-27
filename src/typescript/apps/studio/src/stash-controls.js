import { makeElement } from "./foundation.js";
export const node = (tag, text = "", className = "") => makeElement(tag, { text, className });
export function button(text, run, hint = text) {
  const b = node("button", text, "action-button");
  b.type = "button";
  b.title = hint;
  b.setAttribute("aria-label", hint);
  b.onclick = run;
  return b;
}

export function select(options, value) {
  const el = node("select", "", "structured-select");
  for (const [id, name] of options) el.add(new Option(name, id));
  el.value = value;
  return el;
}

export function input(value, type = "text", min = 0) {
  const el = node("input", "", "structured-input");
  el.type = type;
  el.value = value;
  if (type === "number") el.min = min;
  el.required = true;
  return el;
}

export function field(title, control) {
  const el = node("label", title, "structured-field");
  el.append(control);
  return el;
}

export function dialog(title, fields, submit, verb = "Create", nonmodal = false) {
  const box = node("dialog", "", "composition-dialog");
  const form = node("form", "", "stash-form");
  const error = node("div", "", "status-line");
  error.setAttribute("role", "alert");
  box.setAttribute("aria-label", title);
  const ok = button(verb);
  box.addEventListener("keydown", (event) => {
    event.stopPropagation();
    if (event.key === "Escape" && nonmodal && !dismiss.disabled) box.close();
  });
  ok.type = "submit";
  const dismiss = button("Cancel", () => box.close());
  form.append(node("h2", title), ...fields, error, ok, dismiss);
  box.oncancel = (event) => {
    if (ok.disabled) event.preventDefault();
  };
  form.onsubmit = async (event) => {
    event.preventDefault();
    ok.disabled = dismiss.disabled = true;
    try {
      await submit();
      box.close();
    } catch (e) {
      error.textContent = e.message;
      ok.disabled = dismiss.disabled = false;
    }
  };
  box.append(form);
  document.body.append(box);
  box.onclose = () => box.remove();
  if (nonmodal) {
    box.classList.add("stash-conversion");
    box.show();
  } else box.showModal();
  return { box, ok, error };
}

export function placementSelect(value) {
  return select(
    [
      ["linear", "Linear"],
      ["square", "Square"],
    ],
    value,
  );
}
