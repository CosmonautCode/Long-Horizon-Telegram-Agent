// Diary: Yeena's dated, append-only notes per chat (nightly, manual, and his own), plus the
// "Write diary now" button. Entries are never edited.

import { api } from "../core/api.js";
import { autoRefresh, changed } from "../core/autorefresh.js";
import { $, clear, h } from "../core/dom.js";
import { startTopbar } from "../core/topbar.js";
import { confirmAction, toast } from "../core/ui.js";

const root = $("#root");
const chatSelect = h("select", {}, h("option", { value: "", text: "all chats" }));
const q = h("input", { type: "search", class: "grow", placeholder: "Filter by words" });
const list = h("div", { class: "card" });
const AUTHOR = { nightly: "nightly", daytime: "during the day", manual: "written now", yeena: "by Yeena" };
let entries = [];

function render() {
  const words = q.value.trim().toLowerCase();
  const shown = words ? entries.filter((e) => e.text.toLowerCase().includes(words)) : entries;
  clear(list);
  if (!shown.length) { list.append(h("p", { class: "empty", text: "No diary entries yet. The nightly job writes one per active chat." })); return; }
  let day = null;
  for (const e of shown) {
    if (e.day !== day) { day = e.day; list.append(h("h3", { text: day })); }
    const where = e.chat_type === "private" ? `DM with ${e.chat_title || e.chat_id}` : (e.chat_title || e.chat_id);
    const remove = async () => {
      if (!(await confirmAction({ title: "Delete this diary entry?", body: e.text, danger: true, confirmLabel: "Delete" }))) return;
      await api.del(`diary/${e.id}`);
      toast("Diary entry deleted", "ok");
      load();
    };
    list.append(h("div", { class: "card" },
      h("div", { class: "row" }, h("a", { href: `/chats/${e.chat_id}`, text: where }), h("span", { class: "chip", text: AUTHOR[e.author] || e.author }),
        h("span", { class: "grow" }), h("button", { class: "small danger", type: "button", text: "Delete", onclick: remove })),
      h("p", { text: e.text })));
  }
}

async function load({ refresh = false } = {}) {
  const found = await api.get("diary", { chat_id: chatSelect.value, limit: 500 }, refresh ? { quiet: true } : undefined);
  if (!changed("diary", { chat: chatSelect.value, found }) && refresh) return;
  entries = found;
  render();
}

async function writeNow() {
  const target = chatSelect.value ? Number(chatSelect.value) : null;
  toast("Writing… this calls the model once per chat", "info");
  const result = await api.post("diary/write", { chat_id: target });
  toast(result.written ? `Wrote ${result.written} entr${result.written === 1 ? "y" : "ies"}` : "Nothing written (no messages today, or the model is busy)", result.written ? "ok" : "info");
  load();
}

async function init() {
  const chats = await api.get("chats", { archived: "no", limit: 200 });
  const items = Array.isArray(chats) ? chats : chats.items || [];
  chatSelect.append(...items.map((c) => h("option", { value: String(c.id), text: c.title || String(c.id) })));
  await load();
}

chatSelect.addEventListener("change", load);
q.addEventListener("input", render);
root.append(
  h("div", { class: "card row" }, chatSelect, q, h("button", { class: "primary", type: "button", text: "Write diary now", title: "Today's entry so far, for the chosen chat or every chat active today", onclick: writeNow })),
  h("p", { class: "muted", text: "Written during the day for busy chats, and nightly for the rest of each active chat's day. Entries are never edited or summarised, but you can delete one. Yeena searches them with a tool, from any chat." }),
  list);
startTopbar();
init();
autoRefresh(() => load({ refresh: true }), { every: 30000 });
