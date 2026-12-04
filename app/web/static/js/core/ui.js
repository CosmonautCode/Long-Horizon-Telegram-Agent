// Toasts, confirmation dialogs (with typed confirmation) and modals.

import { h, clear, $ } from "./dom.js";

export function toast(message, kind = "info", ms = 4000) {
  const box = $("#toasts");
  if (!box) return;
  const el = h("div", { class: `toast ${kind}`, text: message });
  box.append(el);
  setTimeout(() => el.remove(), ms);
}

/**
 * Ask before doing something. With `requireText`, the user must type that text.
 * Resolves to true (confirmed) or false.
 */
export function confirmAction({ title, body, confirmLabel = "Confirm", danger = false, requireText = null }) {
  const dialog = $("#dialog");
  const form = clear($("#dialog-form"));
  const input = requireText ? h("input", { placeholder: requireText, autocomplete: "off" }) : null;
  const ok = h("button", { class: danger ? "danger" : "primary", value: "ok", text: confirmLabel });
  form.append(
    h("h2", { text: title }),
    body ? h("p", { text: body }) : null,
    requireText ? h("label", { class: "field" }, `Type "${requireText}" to confirm`, input) : null,
    h("div", { class: "dialog-actions" }, h("button", { value: "cancel", text: "Cancel" }), ok),
  );
  if (input) {
    ok.disabled = true;
    input.addEventListener("input", () => { ok.disabled = input.value.trim() !== requireText; });
  }
  dialog.showModal();
  return new Promise((resolve) => {
    dialog.addEventListener("close", () => resolve(dialog.returnValue === "ok"), { once: true });
  });
}

/** Show arbitrary content in the shared dialog. Returns a close function. */
export function showModal(title, content) {
  const dialog = $("#dialog");
  const form = clear($("#dialog-form"));
  form.append(
    h("div", { class: "row" }, h("h2", { class: "grow", text: title }), h("button", { value: "close", text: "Close" })),
    content,
  );
  dialog.showModal();
  return () => dialog.close();
}

export function tabs(container, names, onSelect, initial = names[0]) {
  const bar = h("div", { class: "tabs" });
  const buttons = names.map((name) => h("button", {
    type: "button", text: name, class: name === initial ? "active" : "",
    onclick: () => {
      buttons.forEach((b) => b.classList.toggle("active", b === buttons[names.indexOf(name)]));
      onSelect(name);
    },
  }));
  bar.append(...buttons);
  container.prepend(bar);
  onSelect(initial);
}
