// Tools page: one compact table per area. The two tick boxes save at once. "Edit" opens a row
// below the tool with its description, option values and the schema the model receives.

import { api } from "../core/api.js";
import { fmt, h } from "../core/dom.js";
import { toast } from "../core/ui.js";

const open = new Set(); // tools whose edit row is open; kept across reloads

function optionField(o) {
  const input = h("input", { type: "number", min: o.minimum, max: o.maximum, value: o.value });
  const field = h("label", { class: "field", title: o.help }, `${o.label} (${o.minimum} to ${o.maximum})`, input,
    o.help ? h("span", { class: "muted", text: o.help }) : null);
  return [o.key, input, field];
}

function editor(t, { onChanged, showRecent }) {
  const description = h("textarea", { style: "min-height: 90px", "aria-label": `Description of ${t.name}` });
  description.value = t.description;
  const options = t.options.map(optionField);
  const save = async () => {
    const values = Object.fromEntries(options.map(([key, input]) => [key, Number(input.value)]));
    const text = description.value.trim();
    await api.patch(`tools/${t.name}`, { description: text === t.default_description ? "" : text, options: values });
    toast(`${t.name} saved. The next reply uses it.`, "ok");
    onChanged();
  };
  return h("div", { class: "tool-editor" },
    h("label", { class: "field" }, "Description the model sees (tells it when to use the tool)", description),
    options.length ? h("div", { class: "form-grid" }, ...options.map(([, , node]) => node)) : h("p", { class: "muted", text: "This tool has no settings." }),
    h("details", {}, h("summary", { text: "Parameters schema sent to the model" }), h("div", { class: "pre", text: JSON.stringify(t.parameters, null, 2) })),
    h("div", { class: "row" }, h("span", { class: "grow" }),
      h("button", { type: "button", text: "Default description", onclick: () => { description.value = t.default_description; } }),
      h("button", { class: "small", type: "button", text: "Recent calls", onclick: () => showRecent(t.name) }),
      h("button", { class: "primary", type: "button", text: "Save", onclick: save })));
}

function tick(checked, label, onChange) {
  return h("input", { type: "checkbox", checked, "aria-label": label, onchange: (ev) => onChange(ev.target.checked) });
}

function rows(t, handlers) {
  const patch = async (change, message) => { await api.patch(`tools/${t.name}`, change); toast(message, "ok"); handlers.onChanged(); };
  const detail = h("tr", { class: "tool-edit-row", hidden: !open.has(t.name) }, h("td", { colspan: 7 }, editor(t, handlers)));
  const button = h("button", { class: "small", type: "button", text: open.has(t.name) ? "Close" : "Edit", "aria-expanded": String(open.has(t.name)),
    onclick: () => {
      const show = detail.hidden;
      detail.hidden = !show;
      if (show) open.add(t.name); else open.delete(t.name);
      button.textContent = show ? "Close" : "Edit";
      button.setAttribute("aria-expanded", String(show));
    } });
  const main = h("tr", { class: t.enabled ? "" : "tool-off" },
    h("td", {}, h("span", { class: "mono", text: t.name }), t.custom_description ? h("span", { class: "chip", text: "custom", title: "Uses your own description" }) : null),
    h("td", { class: "tool-tick" }, tick(t.enabled, `Expose ${t.name} to the model`, (on) => patch({ enabled: on }, on ? `${t.name} exposed to the model` : `${t.name} hidden from the model`))),
    h("td", { class: "tool-tick" }, tick(t.wary_allowed, `Offer ${t.name} to wary people`, (on) => patch({ wary: on }, on ? `${t.name} offered to wary people` : `${t.name} not offered to wary people`))),
    h("td", { text: fmt.num(t.calls) }), h("td", { text: fmt.num(t.chats) }), h("td", { text: t.last_called_at ? fmt.ago(t.last_called_at) : "never" }),
    h("td", {}, button));
  return [main, detail];
}

/** One area's table: name, the two tick boxes, use in the chosen range, and Edit. */
export function toolTable(group, blurb, tools, handlers) {
  return h("section", { class: "card tool-area" },
    h("h2", { text: group[0].toUpperCase() + group.slice(1) }), h("p", { class: "muted", text: blurb }),
    h("div", { class: "table-wrap" }, h("table", { class: "tool-table" },
      h("colgroup", {}, ...["name", "tick", "tick", "num", "num", "when", "edit"].map((c) => h("col", { class: `col-${c}` }))),
      h("tr", {}, ...[["Tool"], ["Exposed to the model", "tool-tick"], ["Offered to wary people", "tool-tick"], ["Calls"], ["Chats"], ["Last called"], [""]]
        .map(([text, cls]) => h("th", { text, class: cls }))),
      ...tools.flatMap((t) => rows(t, handlers)))));
}
