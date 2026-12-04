// Analytics: range, bucket and scope controls; one tab per view.

import { api } from "../core/api.js";
import { autoRefresh, changed } from "../core/autorefresh.js";
import { $, clear, h, tzOffsetMinutes } from "../core/dom.js";
import { startTopbar } from "../core/topbar.js";
import { tabs } from "../core/ui.js";
import { RENDERERS } from "./analytics_views.js";

const DAY = 86400000;
const root = $("#root");
const range = h("select", {}, ...[["1", "Last 24 hours"], ["7", "Last 7 days"], ["30", "Last 30 days"], ["90", "Last 90 days"]].map(([v, t]) => h("option", { value: v, text: t })));
range.value = "7";
const bucket = h("select", {}, h("option", { value: "hour", text: "by hour" }), h("option", { value: "day", text: "by day" }));
bucket.value = "day";
const chatType = h("select", {}, ...["", "private", "group", "supergroup"].map((t) => h("option", { value: t, text: t || "all chats" })));
const dimension = h("select", {}, ...[["sampling", "sampling versions"], ["persona", "persona versions"], ["chat_prompt", "chat prompts"], ["thinking", "thinking on/off"]].map(([v, t]) => h("option", { value: v, text: t })));
let panel = h("div", { class: "grid" });
let current = "Traffic";

function query() {
  const until = Date.now();
  return { since: until - Number(range.value) * DAY, until, bucket: bucket.value, tz: tzOffsetMinutes(), chat_type: chatType.value, dimension: dimension.value };
}

// A refresh builds the new view off the page and swaps it in, so nothing flashes, and it
// skips the redraw when the numbers did not change.
async function show(name, { refresh = false } = {}) {
  current = name;
  if (!refresh) clear(panel).append(h("p", { class: "empty", text: "Loading…" }));
  const view = RENDERERS[name];
  const q = query();
  const opts = refresh ? { quiet: true } : undefined;
  const data = view.load ? await view.load(q, opts) : await api.get(`analytics/${view.endpoint}`, q, opts);
  const key = `analytics:${name}:${range.value}:${bucket.value}:${chatType.value}:${dimension.value}`;
  if (current !== name || (!changed(key, data) && refresh)) return;
  const next = h("div", { class: "grid" });
  view.render(next, data, q);
  panel.replaceWith(next);
  panel = next;
  if (window.Chart) window.Chart.defaults.animation = false; // later redraws do not replay
}

for (const el of [range, bucket, chatType, dimension]) el.addEventListener("change", () => show(current));
autoRefresh(() => show(current, { refresh: true }), { events: ["turn.completed", "turn.failed", "message.feedback"], every: 60000, delay: 5000,
  guard: () => Boolean(document.querySelector(".graph-side .graph-edit:focus-within")) });
const controls = h("div", { class: "card row" }, range, bucket, chatType, h("span", { class: "muted", text: "compare:" }), dimension,
  h("button", { type: "button", text: "Refresh", onclick: () => show(current) }));
const body = h("div", {}, panel);
root.append(controls, body);
tabs(body, Object.keys(RENDERERS), show);
startTopbar();
