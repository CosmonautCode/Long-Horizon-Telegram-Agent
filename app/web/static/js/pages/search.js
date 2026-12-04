// Full-text search over every message, with filters and highlighted hits.

import { api } from "../core/api.js";
import { autoRefresh, changed } from "../core/autorefresh.js";
import { $, clear, fmt, h, highlighted } from "../core/dom.js";
import { startTopbar } from "../core/topbar.js";

const root = $("#root");
const q = h("input", { type: "search", placeholder: "Words to find (all must match)", class: "grow", autofocus: true });
const origin = h("select", {}, ...["", "user", "bot", "operator", "system"].map((o) => h("option", { value: o, text: o || "any sender" })));
const since = h("input", { type: "date" });
const until = h("input", { type: "date" });
const results = h("div", { class: "card" }, h("p", { class: "empty", text: "Type to search." }));

function ms(input, endOfDay = false) {
  if (!input.value) return null;
  const d = new Date(input.value + (endOfDay ? "T23:59:59" : "T00:00:00"));
  return d.getTime();
}

async function run({ refresh = false } = {}) {
  if (!q.value.trim()) return;
  const params = { q: q.value, origin: origin.value, since: ms(since), until: ms(until, true), limit: 100 };
  const rows = await api.get("search", params, refresh ? { quiet: true } : undefined);
  if (!changed("search", { params, rows }) && refresh) return;
  clear(results);
  if (!rows.length) { results.append(h("p", { class: "empty", text: "No messages found." })); return; }
  const table = h("table", {}, h("tr", {}, ...["When", "Chat", "From", "Message"].map((t) => h("th", { text: t }))));
  for (const r of rows) {
    table.append(h("tr", { class: "clickable", onclick: () => { location.href = `/chats/${r.chat_id}`; } },
      h("td", { class: "muted", text: fmt.time(r.sent_at) }),
      h("td", { text: r.chat_title || r.chat_id }),
      h("td", {}, h("span", { class: "chip", text: r.origin })),
      h("td", {}, highlighted(r.snippet))));
  }
  results.append(h("p", { class: "muted", text: `${rows.length} results` }), h("div", { class: "table-wrap" }, table));
}

let timer;
for (const el of [q, origin, since, until]) el.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(run, 300); });
root.append(h("div", { class: "card row" }, q, origin, h("label", { class: "muted" }, "from ", since), h("label", { class: "muted" }, "to ", until)), results);
startTopbar();
// New messages that match show up by themselves once you stop typing.
autoRefresh(() => run({ refresh: true }), { events: ["message.created"], every: 0, delay: 3000 });
