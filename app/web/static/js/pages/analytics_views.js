// One renderer per analytics tab. Each gets the panel, the API data and the query.

import { bucketLabels, chart, downloadCsv } from "../core/charts.js";
import { api } from "../core/api.js";
import { fmt, h } from "../core/dom.js";
import { graph } from "./graph.js";

function card(title, ...children) { return h("div", { class: "card" }, h("h2", { text: title }), ...children); }
function canvas() { const c = h("canvas"); return [h("div", { class: "chart-box" }, c), c]; }
function csv(name, series) { return h("button", { class: "small", type: "button", text: "CSV", onclick: () => downloadCsv(name, series) }); }
function kv(pairs) { return h("dl", { class: "kv" }, ...pairs.flatMap(([k, v]) => [h("dt", { text: k }), h("dd", { text: v })])); }
function summaryText(s, format = fmt.ms) { return s && s.n ? `p50 ${format(s.p50)} · p95 ${format(s.p95)} · max ${format(s.max)} (n=${s.n})` : "no data"; }
function counts(obj) { return h("table", {}, ...Object.entries(obj).map(([k, v]) => h("tr", {}, h("td", { text: k }), h("td", { text: fmt.num(v) })))); }

function lines(panel, title, data, q, keys, type = "line", options) {
  const [box, el] = canvas();
  panel.append(card(title, csv(title, data), box));
  chart(el, type, bucketLabels(data.t, q.bucket), keys.map(([key, label, extra]) => ({ label, data: data[key], ...extra })), options);
}

const traffic = { endpoint: "traffic", render(panel, d, q) {
  panel.append(h("div", { class: "grid grid-tiles" }, ...Object.entries(d.summary).map(([k, v]) => card(k.replace("_", " "), h("div", { class: "tile value", text: fmt.num(v) })))));
  lines(panel, "Messages", d.series, q, [["answered", "answered", { stack: "a" }], ["ignored", "ignored", { stack: "a" }], ["failed", "failed", { stack: "a" }], ["outbound", "replies", { stack: "b" }]], "bar",
    { scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true } } });
  lines(panel, "Active chats and users", d.series, q, [["active_chats", "chats"], ["active_users", "users"], ["new_users", "new users"]]);
  panel.append(h("div", { class: "grid grid-2" }, card("Ignored, by reason", counts(d.ignored_by_reason)),
    card("Top chats", h("table", {}, ...d.top_chats.map((c) => h("tr", {}, h("td", {}, h("a", { href: `/chats/${c.chat_id}`, text: c.chat_id })), h("td", { text: c.messages })))))));
} };

const heatmap = { endpoint: "heatmap", render(panel, d) {
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const grid = h("div", { class: "heatmap" }, h("div"), ...Array.from({ length: 24 }, (_, i) => h("div", { class: "muted", text: i % 3 ? "" : String(i) })));
  d.grid.forEach((row, day) => {
    grid.append(h("div", { class: "muted", text: days[day] }));
    for (const value of row) {
      const alpha = d.max ? value / d.max : 0;
      grid.append(h("div", { title: `${days[day]}: ${value} messages`, style: `background: rgba(196,98,29,${0.08 + alpha * 0.92})` }));
    }
  });
  panel.append(card("Inbound messages by weekday and hour (your time zone)", grid));
} };

const performance = { endpoint: "performance", render(panel, d, q) {
  panel.append(card("Summary", kv([["Total reply time", summaryText(d.summary.total)], ["Queue wait", summaryText(d.summary.queue)],
    ["First token", summaryText(d.summary.first_token)], ["Tokens per second", summaryText(d.summary.tokens_per_s, (v) => fmt.num(v, 1))]])));
  lines(panel, "Reply time", d.series, q, [["total_p50", "total p50"], ["total_p95", "total p95"], ["first_token_p50", "first token p50"], ["first_token_p95", "first token p95"], ["queue_p50", "queue p50"]]);
  lines(panel, "Tokens per second", d.series, q, [["tokens_per_s", "tokens/s"]]);
  const [box, el] = canvas();
  panel.append(card("Reply time against prompt size", box));
  chart(el, "scatter", null, [{ label: "turns", data: d.scatter.map(([x, y]) => ({ x, y })), pointRadius: 3 }], { scales: { x: { type: "linear", title: { display: true, text: "prompt tokens" } } } });
  panel.append(card("Slowest replies", h("table", {}, ...d.slowest.map((s) => h("tr", {}, h("td", {}, h("a", { href: `/turns/${s.turn_id}`, text: `turn ${s.turn_id}` })), h("td", { text: fmt.ms(s.total_ms) }))))));
} };

const tokens = { endpoint: "tokens", render(panel, d, q) {
  lines(panel, "Tokens", d.series, q, [["prompt", "prompt"], ["completion", "completion"]], "bar");
  panel.append(h("div", { class: "grid grid-2" },
    card("Context window use", kv([["Use of context", summaryText(d.context_use, fmt.pct)], ["Turns above 85%", fmt.num(d.context_over_85)]])),
    card("Thinking on vs off", kv(["on", "off"].map((k) => [k, `${d.thinking[k].turns} turns · p50 ${fmt.ms(d.thinking[k].latency.p50)} · reasoning share ${fmt.pct(d.thinking[k].reasoning_share)}`])))));
  const hist = d.reply_length_histogram;
  const [box, el] = canvas();
  panel.append(card("Reply length (characters)", box));
  chart(el, "bar", Object.keys(hist).map((k) => `${k}+`), [{ label: "replies", data: Object.values(hist) }]);
} };

const reliability = { endpoint: "reliability", render(panel, d, q) {
  panel.append(card("Failure rate", h("div", { class: "tile value", text: fmt.pct(d.failure_rate) })));
  lines(panel, "Failures", d.series, q, [["failed", "failed"], ["rate_limited", "rate limited"], ["cancelled", "cancelled"], ["all", "all turns"]]);
  panel.append(h("div", { class: "grid grid-2" }, card("Errors by type", counts(d.errors_by_type)), card("Telegram send status", counts(d.send_status))));
} };

const engagement = { endpoint: "engagement", render(panel, d, q) {
  const s = d.sessions;
  panel.append(card("Engagement", kv([["Sessions", fmt.num(s.count)], ["Session length", summaryText(s.minutes, (v) => `${fmt.num(v, 1)} min`)],
    ["Messages per session", summaryText(s.messages, (v) => fmt.num(v, 1))], ["Sessions that end after a bot reply", fmt.pct(s.ends_with_bot)],
    ["Users back within 7 days", fmt.pct(d.return_rate_7d)], ["Bot replies answered by the user within 10 min", fmt.pct(d.follow_up_rate)],
    ["Feedback", `${d.feedback.count} ratings · mean ${fmt.num(d.feedback.mean, 2)} · ${d.feedback.negative} negative`]])));
  lines(panel, "Sessions", d.series, q, [["sessions", "sessions"]], "bar");
} };

function ratingRow(label, g) {
  return h("tr", {}, h("td", {}, label, g.small_sample ? h("span", { class: "chip warn", text: "few ratings" }) : null),
    ...[fmt.num(g.count), fmt.num(g.up), fmt.num(g.down), fmt.pct(g.approval), fmt.num(g.mean, 2)].map((v) => h("td", { text: v })));
}
function ratingTable(first, rows) {
  if (!rows.length) return h("p", { class: "empty", text: "No ratings in this range." });
  return h("div", { class: "table-wrap" }, h("table", {}, h("tr", {}, ...[first, "Ratings", "👍", "👎", "Approval", "Mean"].map((t) => h("th", { text: t }))), ...rows));
}
function ratedList(items) {
  if (!items.length) return h("p", { class: "empty", text: "None in this range." });
  return h("div", { class: "table-wrap" }, h("table", {}, h("tr", {}, ...["When", "Chat", "Reply", "Persona", ""].map((t) => h("th", { text: t }))),
    ...items.map((r) => h("tr", {}, h("td", { text: fmt.ago(r.created_at) }),
      h("td", {}, h("a", { href: `/chats/${r.chat_id}`, text: r.chat_title || r.chat_id })),
      h("td", { text: r.text }), h("td", { text: r.persona_version_id ? `v${r.persona_version_id}` : "—" }),
      h("td", {}, r.turn_id ? h("a", { href: `/turns/${r.turn_id}`, text: "inspect" }) : null)))));
}

const feedback = { endpoint: "feedback", render(panel, d, q) {
  const s = d.summary;
  panel.append(h("div", { class: "grid grid-tiles" }, ...[["Ratings", fmt.num(s.count)], ["👍", fmt.num(s.up)], ["👎", fmt.num(s.down)], ["Approval", fmt.pct(s.approval)]]
    .map(([k, v]) => card(k, h("div", { class: "tile value", text: v })))));
  lines(panel, "Ratings over time", d.series, q, [["up", "👍", { stack: "a" }], ["down", "👎", { stack: "a" }]], "bar",
    { scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true } } });
  const note = h("p", { class: "muted", text: `Each rating counts toward the versions that wrote the rated reply. Groups with fewer than ${d.min_ratings} ratings are marked.` });
  const versions = [["persona", "Persona"], ["sampling", "Sampling"], ["chat_prompt", "Chat prompt"]];
  panel.append(card("By prompt version", note, h("div", { class: "grid grid-2" },
    ...versions.map(([key, label]) => h("div", {}, h("h3", { text: label }), ratingTable("Version", d.by_version[key].map((g) => ratingRow(`v${g.key}`, g))))))));
  panel.append(card("By chat", ratingTable("Chat", d.by_chat.map((g) => ratingRow(h("a", { href: `/chats/${g.chat_id}`, text: g.title || g.chat_id }), g)))));
  panel.append(card("Recent 👎 replies", ratedList(d.recent_negative)), card("Recent 👍 replies", ratedList(d.recent_positive)));
} };

const LEVELS = ["dangerous", "wary", "stranger", "acquaintance", "friend", "trusted"];

function movers(rows) {
  if (!rows.length) return h("p", { class: "empty", text: "No one in this range." });
  return h("table", {}, ...rows.map((r) => h("tr", {}, h("td", {}, h("a", { href: `/users#${r.user_id}`, text: r.name })),
    h("td", { text: `${r.change > 0 ? "+" : ""}${r.change}` }))));
}

const relationships = {
  load: (q) => api.get("relationships/stats", { days: Math.max(1, Math.round((q.until - q.since) / 86400000)) }),
  render(panel, d) {
    panel.append(h("div", { class: "grid grid-tiles" }, card("People", h("div", { class: "tile value", text: fmt.num(d.people) })),
      card("Mean trust", h("div", { class: "tile value", text: fmt.num(d.mean_trust, 1) })),
      card("Mean feeling", h("div", { class: "tile value", text: fmt.num(d.mean_feeling, 1) })),
      ...LEVELS.map((l) => card(l, h("div", { class: "tile value", text: fmt.num(d.levels[l] || 0) })))));
    const [box, el] = canvas();
    panel.append(card("Trust changes per day", box));
    chart(el, "bar", d.changes_per_day.map((r) => fmt.day(r.day)), [{ label: "changes", data: d.changes_per_day.map((r) => r.changes) }]);
    panel.append(h("div", { class: "grid grid-2" }, card("Most improved", movers(d.most_improved)), card("Most declined", movers(d.most_declined))));
    panel.append(card("How Yeena feels about people", h("table", {}, ...Object.entries(d.feelings || {}).map(([k, v]) => h("tr", {}, h("td", { text: k }), h("td", { text: fmt.num(v) }))))));
  },
};

const compare = { endpoint: "compare", render(panel, d) {
  const header = ["Version", "Turns", "Reply p50", "Reply p95", "First token p50", "Failures", "Prompt tok", "Reply tok", "Reasoning", "Reply chars", "Operator help"];
  const table = h("table", {}, h("tr", {}, ...header.map((t) => h("th", { text: t }))), ...d.groups.map((g) => h("tr", {},
    h("td", {}, String(g.key), g.small_sample ? h("span", { class: "chip warn", text: "small sample" }) : null),
    ...[fmt.num(g.turns), fmt.ms(g.latency.p50), fmt.ms(g.latency.p95), fmt.ms(g.first_token.p50), fmt.pct(g.failure_rate),
      fmt.num(g.prompt_tokens), fmt.num(g.completion_tokens), fmt.pct(g.reasoning_share), fmt.num(g.reply_chars), fmt.num(g.interventions)].map((v) => h("td", { text: v })))));
  panel.append(card(`Compare ${d.dimension.replace("_", " ")}`, d.groups.length ? h("div", { class: "table-wrap" }, table) : h("p", { class: "empty", text: "No turns in this range." })));
} };

export const RENDERERS = { Traffic: traffic, Heatmap: heatmap, Performance: performance, Tokens: tokens, Reliability: reliability, Engagement: engagement, Feedback: feedback, Relationships: relationships, Graph: graph, Compare: compare };
