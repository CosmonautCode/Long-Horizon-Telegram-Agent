// Tools: what the model can call, the exact definition it receives, settings, and use.

import { api } from "../core/api.js";
import { autoRefresh } from "../core/autorefresh.js";
import { bucketLabels, chart } from "../core/charts.js";
import { $, clear, fmt, h, tzOffsetMinutes } from "../core/dom.js";
import { startTopbar } from "../core/topbar.js";
import { confirmAction, tabs, toast } from "../core/ui.js";
import { stickerShelf } from "./sticker_shelf.js";
import { renderInbox } from "./tools_inbox.js";
import { toolTable } from "./tools_table.js";

const root = $("#root");
const range = h("select", {}, ...[["7", "Last 7 days"], ["30", "Last 30 days"], ["90", "Last 90 days"]].map(([v, t]) => h("option", { value: v, text: t })));
const master = h("input", { type: "checkbox" });
const head = h("div", { class: "card row" });
const usage = h("div", { class: "grid" });
const list = h("div", { class: "grid" });
const recentFilter = h("select", {}, h("option", { value: "", text: "all tools" }));
const recent = h("div", { class: "card" });
const shelf = h("div");
const OUTCOME = { success: "ok", retried: "warn", no_result: "bad" };
const GROUPS = {
  memory: "Memory: facts he saves and recalls. He only recalls what belongs to the person he is talking to, or was said in this chat.",
  chat: "Chat history: search and catch up on this chat, or another chat he is in (not left chats, never for wary people; private DMs stay private).",
  relationships: "Relationships: how he sees people. Settings here also control tracking.",
  social: "Social memory: soul proposals (you approve), the diary, labels, nicknames and time zones.",
  fun: "Simple: time, dice, picking, sums. No outside calls.",
  web: "Outside lookups: weather, Wikipedia, currency, dictionary, trivia. Free, no key, fixed hosts only.",
  actions: "Telegram actions: stickers, dice, quotes, reactions, polls, buttons, pins, follow-ups and messages to other chats. Ones that post or schedule start switched off, except messages to other chats, which wait in the Inbox for your approval.",
};

function card(title, ...children) { return h("div", { class: "card" }, h("h2", { text: title }), ...children); }
function tile(label, value) { return card(label, h("div", { class: "tile value", text: value })); }

function popularity(d) {
  const total = d.tools.reduce((n, t) => n + t.calls, 0);
  const rows = [...d.tools].sort((a, b) => b.calls - a.calls).map((t) => h("tr", {},
    h("td", {}, t.name, t.enabled ? null : h("span", { class: "chip warn", text: "off" })),
    ...[fmt.num(t.calls), fmt.pct(total ? t.calls / total : null), fmt.num(t.chats), fmt.num(t.retries), fmt.num(t.no_result), fmt.ago(t.last_called_at)]
      .map((v) => h("td", { text: v }))));
  return card("Most used", h("div", { class: "table-wrap" }, h("table", {},
    h("tr", {}, ...["Tool", "Calls", "Share", "Chats", "Retries", "No result", "Last called"].map((t) => h("th", { text: t }))), ...rows)));
}

function renderUsage(d) {
  const total = d.tools.reduce((n, t) => n + t.calls, 0);
  clear(usage).append(h("div", { class: "grid grid-tiles" },
    tile("Tool calls", fmt.num(total)), tile("Replies", fmt.num(d.replies)),
    tile("Replies that used a tool", fmt.num(d.replies_with_tools)),
    tile("Share of replies", fmt.pct(d.replies ? d.replies_with_tools / d.replies : null))));
  const canvas = h("canvas");
  usage.append(card("Calls per day", h("div", { class: "chart-box" }, canvas)), popularity(d));
  const names = Object.keys(d.series).filter((k) => k !== "t");
  chart(canvas, "bar", bucketLabels(d.series.t, "day"), names.map((n) => ({ label: n, data: d.series[n], stack: "a" })),
    { scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true } } });
}

function showRecent(name) {
  recentFilter.value = name;
  loadRecent();
  recent.scrollIntoView({ behavior: "smooth" });
}

async function loadRecent() {
  const rows = await api.get("tools/calls", { tool: recentFilter.value, limit: 100 });
  clear(recent).append(h("div", { class: "row" }, h("h2", { class: "grow", text: "Recent calls" }), recentFilter));
  if (!rows.length) { recent.append(h("p", { class: "empty", text: "No tool calls yet." })); return; }
  recent.append(h("div", { class: "table-wrap" }, h("table", {},
    h("tr", {}, ...["When", "Chat", "Tool", "Arguments", "Outcome", "Result", ""].map((t) => h("th", { text: t }))),
    ...rows.map((c) => h("tr", {}, h("td", { text: fmt.ago(c.called_at), title: fmt.time(c.called_at) }),
      h("td", {}, h("a", { href: `/chats/${c.chat_id}`, text: c.chat_title || c.chat_id })),
      h("td", { class: "mono", text: c.tool_name }), h("td", { class: "mono", text: c.args_json || "" }),
      h("td", {}, h("span", { class: `chip ${OUTCOME[c.outcome] || ""}`, text: c.outcome.replace("_", " ") })),
      h("td", { text: c.result_text || "" }), h("td", {}, h("a", { href: `/turns/${c.turn_id}`, text: "inspect" })))))));
}

async function load({ quiet = false } = {}) {
  const d = await api.get("tools", { days: range.value, tz: tzOffsetMinutes() }, { quiet });
  master.checked = d.enabled;
  const names = d.tools.map((t) => t.name);
  const picked = recentFilter.value;
  clear(recentFilter).append(h("option", { value: "", text: "all tools" }), ...names.map((n) => h("option", { value: n, text: n })));
  recentFilter.value = names.includes(picked) ? picked : "";
  renderUsage(d);
  clear(list);
  for (const [group, blurb] of Object.entries(GROUPS)) {
    const tools = d.tools.filter((t) => t.group === group);
    if (tools.length) list.append(toolTable(group, blurb, tools, { onChanged: load, showRecent }));
  }
  if (!d.enabled) list.prepend(h("p", { class: "banner", text: "Tools are switched off. The model gets no tools at all." }));
  loadRecent();
}

master.addEventListener("change", async () => {
  const on = master.checked;
  if (!on && !(await confirmAction({ title: "Switch off all tools?", body: "The model will get no tools until you switch them back on.", confirmLabel: "Switch off", danger: true }))) {
    master.checked = true;
    return;
  }
  await api.put("tools/switch", { enabled: on });
  toast(on ? "Tools on" : "Tools off", "ok");
  load();
});
range.addEventListener("change", load);
recentFilter.addEventListener("change", loadRecent);
head.append(h("label", { class: "row" }, master, h("strong", { text: "Let the model use tools" })), h("span", { class: "grow" }), range,
  h("button", { type: "button", text: "Refresh", onclick: load }));
const toolsPanel = h("div", { class: "grid" }, head,
  h("p", { class: "muted", text: "Who gets which tools: stranger, acquaintance, friend and trusted people get every exposed tool. Wary people get only the tools ticked for them. Dangerous people get none (and are blocked). Tick boxes save at once; Edit opens the description and settings." }),
  list, shelf, h("h2", { text: "Use" }), usage, recent);
const inboxPanel = h("div", { class: "grid", hidden: true });
let inboxBuilt = false;
const body = h("div", {}, toolsPanel, inboxPanel);
root.append(body);
tabs(body, ["Tools", "Inbox"], (name) => {
  toolsPanel.hidden = name !== "Tools";
  inboxPanel.hidden = name !== "Inbox";
  if (name === "Inbox" && !inboxBuilt) { inboxBuilt = true; renderInbox(inboxPanel); }
  history.replaceState(null, "", name === "Inbox" ? "#inbox" : location.pathname);
}, location.hash === "#inbox" ? "Inbox" : "Tools");
stickerShelf().then((card) => shelf.append(card));
load();
// Calls, counts and recent calls change with every reply that uses a tool. Never while an
// Edit row is open or the Inbox tab is showing (it refreshes itself).
autoRefresh(() => { if (window.Chart) window.Chart.defaults.animation = false; return load({ quiet: true }); }, { events: ["turn.completed"], every: 60000, delay: 3000,
  guard: () => toolsPanel.hidden || Boolean(document.querySelector(".tool-edit-row:not([hidden])")) });
startTopbar();
