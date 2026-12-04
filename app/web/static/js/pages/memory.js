// Memory: Yeena's long-term memories (layer 7 of the system prompt), shared by every chat.
// Search, tag who a memory is about, mark false, see self-care summaries and their archived
// originals, and the memory settings (layer budgets, roster size, self-care, nightly hour).

import { api } from "../core/api.js";
import { autoRefresh, changed } from "../core/autorefresh.js";
import { $, clear, fmt, h } from "../core/dom.js";
import { startTopbar } from "../core/topbar.js";
import { confirmAction, toast } from "../core/ui.js";

const root = $("#root");
const q = h("input", { type: "search", placeholder: "Search by meaning (loads the embedding model on first use)", class: "grow" });
const showArchived = h("input", { type: "checkbox" });
const list = h("div", { class: "card" });
const settingsBox = h("div", { class: "card" });
const content = h("textarea", { placeholder: "A fact Yeena should remember (shown in every chat)" });
let people = [];
const personName = (u) => [u.first_name, u.last_name].filter(Boolean).join(" ") || (u.username ? `@${u.username}` : String(u.id));
const SETTINGS = [
  ["roster_size", "People in the roster (layer 6)", 0, 200],
  ["people_budget", "People you know: budget (tokens)", 0, 8000],
  ["memory_budget", "What you remember: budget (tokens)", 0, 20000],
  ["recent_budget", "Recently: budget (tokens)", 0, 4000],
  ["todo_budget", "To-do: budget (tokens)", 0, 4000],
  ["soul_budget", "Soul: budget (tokens, shown only)", 200, 8000],
  ["selfcare_threshold", "Self-care starts at (% of memory budget)", 50, 100],
  ["nightly_hour", "Nightly diary hour (local, 0-23)", 0, 23],
  ["today_note", "Show \"Today so far\" (who he talked to today, every chat; no model call)", null, null, "bool"],
  ["daytime_diary", "Write diary entries during the day", null, null, "bool"],
  ["diary_every_messages", "Daytime entry after this many new messages in a chat", 10, 1000],
  ["diary_every_hours", "…or after this many hours of slower activity", 1, 24],
  ["auto_memory", "Save lasting facts from conversations that went quiet", null, null, "bool"],
  ["memory_quiet_minutes", "A conversation counts as quiet after (minutes)", 5, 720],
  ["memory_min_messages", "Only read conversations with at least this many messages from people", 2, 200],
];

async function settingsCard() {
  const s = await api.get("memory/settings");
  const inputs = SETTINGS.map(([key, label, min, max, kind]) => [key,
    kind === "bool" ? h("input", { type: "checkbox", checked: Boolean(s[key]) }) : h("input", { type: "number", min, max, value: s[key] }), label, kind]);
  const save = async () => {
    const body = Object.fromEntries(inputs.map(([key, input, , kind]) => [key, kind === "bool" ? input.checked : Number(input.value)]));
    await api.put("memory/settings", body);
    toast("Memory settings saved. The next reply uses them.", "ok");
  };
  const selfcare = async () => {
    toast("Running self-care… this calls the model", "info");
    const r = await api.post("memory/selfcare");
    toast(r.summaries ? `Wrote ${r.summaries} summar${r.summaries === 1 ? "y" : "ies"}` : "Nothing to compress (or the model is busy)", "ok");
    load();
  };
  clear(settingsBox).append(h("h2", { text: "Settings" }),
    h("div", { class: "form-grid" }, ...inputs.map(([, input, label, kind]) => kind === "bool"
      ? h("label", { class: "row" }, input, label) : h("label", { class: "field" }, label, input))),
    h("div", { class: "row" }, h("a", { href: "/composer", text: "See sizes in the Prompt composer" }), h("span", { class: "grow" }),
      h("button", { type: "button", text: "Run self-care now", onclick: selfcare }), h("button", { class: "primary", type: "button", text: "Save", onclick: save })));
}

function aboutPicker(m) {
  const select = h("select", {}, h("option", { value: "", text: "general (nobody)" }),
    ...people.map((u) => h("option", { value: String(u.id), text: personName(u) })));
  select.value = m.about_user_id ? String(m.about_user_id) : "";
  select.addEventListener("change", async () => {
    await api.put(`memory/${m.id}/about`, { about_user_id: select.value ? Number(select.value) : null });
    toast("Tagged", "ok"); load();
  });
  return select;
}

function provenance(m) {
  if (m.kind === "summary") return `summary of ${JSON.parse(m.summary_of || "[]").length} memories`;
  const where = m.source_chat_type === "private" ? "DMs" : m.source_chat_title;
  return [m.speaker_name, where].filter(Boolean).join(", ") || m.source || "";
}

function chips(m) {
  return [m.kind === "summary" ? h("span", { class: "chip", text: "summary" }) : null,
    m.archived ? h("span", { class: "chip", text: "archived", title: "Replaced in the prompt by a summary" }) : null,
    m.marked_false ? h("span", { class: "chip bad", text: "false" }) : null,
    m.from_private_dm ? h("span", { class: "chip", text: "from a DM" }) : null];
}

function actions(m) {
  const toggleFalse = () => api.put(`memory/${m.id}/false`, { marked_false: !m.marked_false }).then(load);
  const restore = () => api.post("memory/unarchive", { ids: m.archived ? [m.id] : JSON.parse(m.summary_of || "[]") }).then(() => { toast("Restored to the prompt", "ok"); load(); });
  return h("div", { class: "row" },
    h("button", { class: "small", type: "button", text: m.marked_false ? "Not false" : "Mark false", title: "False memories leave the prompt and every search", onclick: toggleFalse }),
    m.archived || m.kind === "summary" ? h("button", { class: "small", type: "button", text: m.archived ? "Restore" : "Restore originals", onclick: restore }) : null,
    h("button", { class: "small danger", type: "button", text: "Delete", onclick: async () => {
      if (await confirmAction({ title: "Delete this memory?", body: m.content, danger: true, confirmLabel: "Delete" })) { await api.del(`memory/${m.id}`); load(); }
    } }));
}

async function load({ refresh = false } = {}) {
  const opts = refresh ? { quiet: true } : undefined;
  const [rows, users] = await Promise.all([api.get("memory", { q: q.value.trim() }, opts), people.length ? people : api.get("users", null, opts)]);
  people = users;
  if (!changed("memory", { q: q.value, archived: showArchived.checked, rows }) && refresh) return;
  const shown = showArchived.checked ? rows : rows.filter((m) => !m.archived);
  clear(list);
  if (!shown.length) { list.append(h("p", { class: "empty", text: q.value ? "No similar memories." : "No memories yet." })); return; }
  const table = h("table", {}, h("tr", {}, ...["Id", "Memory", "About", "Who said it, where", "Saved", q.value ? "Score" : "", ""].map((t) => h("th", { text: t }))));
  for (const m of shown) {
    table.append(h("tr", { style: m.archived || m.marked_false ? "opacity:.6" : "" },
      h("td", { text: m.id }), h("td", {}, m.content, " ", ...chips(m)), h("td", {}, aboutPicker(m)),
      h("td", { class: "muted", text: provenance(m) }), h("td", { class: "muted", text: m.created_at }),
      h("td", { text: m.score === null ? "" : fmt.num(m.score, 3) }), h("td", {}, actions(m))));
  }
  list.append(h("p", { class: "muted", text: "Every memory is usable in every chat. Memories from a DM of someone who keeps DMs private are shown without a source elsewhere." }),
    h("div", { class: "table-wrap" }, table));
}

let timer;
q.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(load, 400); });
showArchived.addEventListener("change", load);
root.append(
  h("div", { class: "card row" }, q, h("label", { class: "row" }, showArchived, "show archived originals")),
  h("div", { class: "grid grid-2" },
    h("div", { class: "card" }, h("h2", { text: "Add a memory" }), content,
      h("button", { class: "primary", type: "button", text: "Save", onclick: async () => {
        if (!content.value.trim()) return;
        await api.post("memory", { content: content.value });
        content.value = ""; toast("Saved", "ok"); load();
      } })),
    settingsBox),
  list);
startTopbar();
settingsCard();
load();
autoRefresh(() => load({ refresh: true }), { events: ["turn.completed"], every: 30000, delay: 3000, guard: () => Boolean(q.value.trim()) });
