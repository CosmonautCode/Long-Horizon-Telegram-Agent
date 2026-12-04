// Prompts: persona versions (edit, diff, activate, export) and sampling versions (presets).

import { api } from "../core/api.js";
import { autoRefresh, changed } from "../core/autorefresh.js";
import { $, clear, fmt, h } from "../core/dom.js";
import { startTopbar } from "../core/topbar.js";
import { showModal, tabs, toast } from "../core/ui.js";
import { todoList } from "./todo_list.js";

const root = $("#root");
const panel = h("div", { class: "grid" });
const PRESETS = {
  Precise: { temperature: 0.3, top_p: 0.8, max_tokens: 2048, history_turns: 6, enable_thinking: true },
  Balanced: { temperature: 0.7, top_p: 0.9, max_tokens: 4096, history_turns: 6, enable_thinking: true },
  Creative: { temperature: 1.1, top_p: 0.95, max_tokens: 4096, history_turns: 8, enable_thinking: false },
};

function diff(a, b) {
  const left = a.split("\n"), right = new Set(b.split("\n"));
  const kept = new Set(left);
  return h("div", { class: "pre" },
    ...left.filter((line) => !right.has(line)).map((line) => h("div", { style: "color: var(--bad)", text: `- ${line}` })),
    ...b.split("\n").filter((line) => !kept.has(line)).map((line) => h("div", { style: "color: var(--ok)", text: `+ ${line}` })));
}

async function personaTab() {
  const versions = await api.get("prompts/personas");
  const active = versions.find((v) => v.active) || versions[0];
  const name = h("input", { value: active?.name || "Yeena" });
  const label = h("input", { placeholder: "label (optional)" });
  const text = h("textarea", { class: "code", style: "min-height: 320px" });
  text.value = active?.text || "";
  const meter = h("span", { class: "muted" });
  const count = () => { meter.textContent = `${text.value.length} chars ≈ ${Math.round(text.value.length / 4)} tokens`; };
  text.addEventListener("input", count); count();
  const save = (activate) => api.post("prompts/personas", { persona: { name: name.value, text: text.value }, label: label.value || null, activate })
    .then(() => { toast(activate ? "Saved and active" : "Saved as a draft version", "ok"); show("Persona"); });
  const editor = h("div", { class: "card" }, h("h2", { text: "Persona" }), h("div", { class: "row" }, h("label", { class: "field" }, "Name", name), h("label", { class: "field" }, "Label", label)),
    text, h("div", { class: "row" }, meter, h("span", { class: "grow" }),
      h("button", { type: "button", text: "Save version", onclick: () => save(false) }),
      h("button", { class: "primary", type: "button", text: "Save and activate", onclick: () => save(true) }),
      h("button", { type: "button", text: "Export to yeena.md", onclick: () => api.post("prompts/persona/export").then((r) => toast(`Wrote ${r.file}`, "ok")) })));
  const table = h("table", {}, h("tr", {}, ...["Version", "Label", "Created", "Replies", ""].map((t) => h("th", { text: t }))),
    ...versions.map((v) => h("tr", {},
      h("td", {}, `v${v.id} `, v.active ? h("span", { class: "chip ok", text: "active" }) : null),
      h("td", { text: v.label || "" }), h("td", { text: fmt.time(v.created_at) }), h("td", { text: fmt.num(v.turns) }),
      h("td", { class: "row" },
        h("button", { class: "small", type: "button", text: "Load", onclick: () => { text.value = v.text; name.value = v.name; count(); } }),
        h("button", { class: "small", type: "button", text: "Diff vs active", onclick: () => showModal(`v${active.id} → v${v.id}`, diff(active.text, v.text)) }),
        v.active ? null : h("button", { class: "small", type: "button", text: "Activate", onclick: () => api.post(`prompts/persona/${v.id}/activate`).then(() => show("Persona")) })))));
  return [editor, h("div", { class: "card" }, h("h2", { text: "Versions" }), h("div", { class: "table-wrap" }, table))];
}

function samplingForm(values) {
  const field = (key, attrs) => { const input = h("input", { ...attrs, value: values[key] ?? "" }); return [key, input]; };
  const fields = [field("temperature", { type: "number", step: "0.05", min: 0, max: 2 }), field("top_p", { type: "number", step: "0.05", min: 0, max: 1 }),
    field("max_tokens", { type: "number", min: 16 }), field("history_turns", { type: "number", min: 0, max: 50 }),
    field("frequency_penalty", { type: "number", step: "0.1", min: -2, max: 2 }), field("presence_penalty", { type: "number", step: "0.1", min: -2, max: 2 })];
  const thinking = h("input", { type: "checkbox", checked: values.enable_thinking !== false });
  const read = () => {
    const out = { enable_thinking: thinking.checked };
    for (const [key, input] of fields) if (input.value !== "") out[key] = Number(input.value);
    return out;
  };
  const set = (v) => { for (const [key, input] of fields) input.value = v[key] ?? ""; thinking.checked = v.enable_thinking !== false; };
  const node = h("div", { class: "form-grid" }, ...fields.map(([key, input]) => h("label", { class: "field" }, key.replace("_", " "), input)),
    h("label", { class: "field" }, "thinking", thinking));
  return { node, read, set };
}

async function samplingTab() {
  const versions = await api.get("prompts/sampling");
  const active = versions.find((v) => v.active)?.sampling || PRESETS.Balanced;
  const form = samplingForm(active);
  const label = h("input", { placeholder: "label (optional)" });
  const save = (activate) => api.post("prompts/sampling", { sampling: form.read(), label: label.value || null, activate })
    .then(() => { toast("Sampling saved", "ok"); show("Sampling"); });
  const editor = h("div", { class: "card" }, h("h2", { text: "Sampling" }),
    h("div", { class: "row" }, h("span", { class: "muted", text: "Presets:" }), ...Object.entries(PRESETS).map(([n, v]) => h("button", { class: "small", type: "button", text: n, onclick: () => form.set(v) }))),
    form.node, h("p", { class: "muted", text: "Penalties are sent to the endpoint, which may ignore them. Thinking makes replies slower but more careful." }),
    h("div", { class: "row" }, label, h("span", { class: "grow" }), h("button", { type: "button", text: "Save version", onclick: () => save(false) }),
      h("button", { class: "primary", type: "button", text: "Save and activate", onclick: () => save(true) })));
  const table = h("table", {}, h("tr", {}, ...["Version", "Values", "Replies", ""].map((t) => h("th", { text: t }))),
    ...versions.map((v) => h("tr", {}, h("td", {}, `v${v.id} ${v.label || ""} `, v.active ? h("span", { class: "chip ok", text: "active" }) : null),
      h("td", { class: "mono", text: JSON.stringify(v.sampling) }), h("td", { text: fmt.num(v.turns) }),
      h("td", { class: "row" }, h("button", { class: "small", type: "button", text: "Load", onclick: () => form.set(v.sampling) }),
        v.active ? null : h("button", { class: "small", type: "button", text: "Activate", onclick: () => api.post(`prompts/sampling/${v.id}/activate`).then(() => show("Sampling")) })))));
  return [editor, h("div", { class: "card" }, h("h2", { text: "Versions" }), h("div", { class: "table-wrap" }, table))];
}

async function relationshipsTab() {
  const guidance = await api.get("relationships/guidance");
  const fields = Object.entries(guidance).map(([level, text]) => {
    const input = h("textarea", { style: "min-height: 60px" });
    input.value = text;
    return [level, input];
  });
  const save = () => api.put("relationships/guidance", { guidance: Object.fromEntries(fields.map(([l, i]) => [l, i.value])) })
    .then(() => { toast("Guidance saved. The next reply uses it.", "ok"); show("Relationships"); });
  return [h("div", { class: "card" }, h("h2", { text: "Tone per relationship level" }),
    h("p", { class: "muted", text: "Yeena gets the line for the sender's level with every reply. Six levels, from dangerous (blocked) to trusted. Empty a box to restore the default." }),
    ...fields.map(([level, input]) => h("label", { class: "field" }, level, input)),
    h("div", { class: "row" }, h("span", { class: "grow" }), h("button", { class: "primary", type: "button", text: "Save", onclick: save })))];
}

async function soulTab() {
  const d = await api.get("soul");
  const decide = (id, status) => api.put(`soul/${id}`, { status }).then(() => { toast(`Soul entry ${status}`, "ok"); show("Soul"); });
  const add = h("input", { class: "grow", maxlength: 200, placeholder: "Add a soul entry directly (active at once)" });
  const pending = d.pending.length
    ? d.pending.map((e) => h("div", { class: "row" }, h("span", { class: "grow", text: e.text }), h("span", { class: "muted", text: fmt.time(e.created_at) }),
      h("button", { class: "small primary", type: "button", text: "Approve", onclick: () => decide(e.id, "active") }),
      h("button", { class: "small", type: "button", text: "Reject", onclick: () => decide(e.id, "rejected") })))
    : [h("p", { class: "muted", text: "No proposals waiting." })];
  const active = d.active.length
    ? d.active.map((e, i) => h("div", { class: "row" }, h("span", { class: "grow", text: `#${i + 1} ${e.text}` }),
      h("button", { class: "small danger", type: "button", text: "Remove", onclick: () => decide(e.id, "removed") })))
    : [h("p", { class: "muted", text: "No soul entries yet." })];
  return [
    h("div", { class: "card" }, h("h2", { text: `Waiting for approval (${d.pending.length})` }),
      h("p", { class: "muted", text: "Yeena proposes these himself, rarely. Nothing counts until you approve it." }), ...pending),
    h("div", { class: "card" }, h("h2", { text: "Part of who he is" }),
      h("p", { class: "muted", text: "Shown after the persona in every reply. Never summarised or cut." }), ...active,
      h("div", { class: "row" }, add, h("button", { type: "button", text: "Add", onclick: () => add.value.trim() && api.post("soul", { text: add.value }).then(() => show("Soul")) }))),
  ];
}

async function todoTab() {
  return [h("div", { class: "card" }, h("h2", { text: "Global to-do list (every chat)" }), await todoList("global", null),
    h("p", { class: "muted", text: "Each chat has its own list in its drawer, under To-do." }))];
}

const TABS = { Persona: personaTab, Sampling: samplingTab, Soul: soulTab, "To-do": todoTab, Relationships: relationshipsTab };

let current = "Persona";

async function show(name) {
  current = name;
  clear(panel).append(...(await TABS[name]()));
}

// Yeena's soul proposals arrive by themselves; the other tabs only change when you edit them.
autoRefresh(async () => {
  if (current !== "Soul" || !changed("soul", await api.get("soul", null, { quiet: true }))) return;
  const nodes = await soulTab();
  if (current === "Soul") clear(panel).append(...nodes);
}, { events: ["turn.completed"], every: 60000, delay: 2000 });

const body = h("div", {}, panel);
root.append(body, h("p", { class: "muted", text: "Per-chat prompts, nudges and sampling overrides are in each chat's Prompt tab." }));
tabs(body, Object.keys(TABS), show);
startTopbar();
