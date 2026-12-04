// System: health, provider check, live logs, backups, retention, audit log, ask-your-data.

import { api } from "../core/api.js";
import { autoRefresh } from "../core/autorefresh.js";
import { $, clear, fmt, h } from "../core/dom.js";
import { startTopbar } from "../core/topbar.js";
import { confirmAction, tabs, toast } from "../core/ui.js";

const root = $("#root");
const panel = h("div", { class: "grid" });

async function healthTab() {
  const [health, stats] = await Promise.all([api.get("system/health"), api.get("system/stats")]);
  const rows = health.components.map((c) => h("tr", {}, h("td", { text: c.name }),
    h("td", {}, h("span", { class: `chip ${c.ok ? "ok" : "bad"}`, text: c.state })), h("td", { class: "muted", text: c.detail || c.model || c.bot_username || "" })));
  return [
    h("div", { class: "card" }, h("h2", {}, "Components ", h("button", { class: "small", type: "button", text: "Check provider now", onclick: () => api.post("system/provider/check").then((s) => { toast(`Provider: ${s.state}`); show("Health"); }) })),
      h("table", {}, ...rows), h("p", { class: "muted", text: health.data_notice })),
    h("div", { class: "card" }, h("h2", { text: "Model limiter" }), h("pre", { class: "pre", text: JSON.stringify(health.limiter, null, 2) })),
    h("div", { class: "card" }, h("h2", { text: "Database" }), h("dl", { class: "kv" },
      h("dt", { text: "Size" }), h("dd", { text: `${fmt.bytes(stats.db_bytes)} (+ ${fmt.bytes(stats.wal_bytes)} WAL)` }),
      ...Object.entries(stats.rows).flatMap(([k, v]) => [h("dt", { text: k }), h("dd", { text: fmt.num(v) })]))),
  ];
}

async function logsTab() {
  const level = h("select", {}, ...["DEBUG", "INFO", "WARNING", "ERROR"].map((l) => h("option", { text: l })));
  level.value = "INFO";
  const filter = h("input", { placeholder: "filter" });
  const out = h("div", { class: "pre", style: "max-height: 60vh" });
  let after = 0;
  const poll = async () => {
    const lines = await api.get("system/logs", { level: level.value, q: filter.value, after }, { quiet: true });
    for (const l of lines) { out.append(h("div", { text: `${new Date(l.at).toLocaleTimeString()} ${l.level.padEnd(7)} ${l.logger}: ${l.message}` })); after = l.seq; }
    out.scrollTop = out.scrollHeight;
  };
  const reset = () => { clear(out); after = 0; poll(); };
  level.addEventListener("change", reset); filter.addEventListener("input", reset);
  const timer = setInterval(() => { if (document.body.contains(out)) poll(); else clearInterval(timer); }, 3000);
  poll();
  return [h("div", { class: "card" }, h("div", { class: "row" }, level, filter), out)];
}

async function dataTab() {
  const backups = await api.get("system/backups");
  const days = (placeholder, value) => h("input", { type: "number", min: 1, placeholder, value: value ?? "" });
  const traces = days("days", 30), ignored = days("days", 30), messages = days("never");
  const result = h("pre", { class: "pre", text: "" });
  const run = async (dryRun) => {
    const body = { trace_days: traces.value ? Number(traces.value) : null, ignored_days: ignored.value ? Number(ignored.value) : null,
      message_days: messages.value ? Number(messages.value) : null, dry_run: dryRun };
    if (!dryRun && !(await confirmAction({ title: "Delete data now?", body: "Take a backup first if unsure.", danger: true, confirmLabel: "Run clean-up" }))) return;
    result.textContent = JSON.stringify(await api.post("system/retention", body), null, 2);
  };
  return [
    h("div", { class: "card" }, h("h2", {}, "Backups ", h("button", { class: "small primary", type: "button", text: "Back up now", onclick: () => api.post("system/backups").then(() => show("Data")) })),
      backups.length ? h("table", {}, ...backups.map((b) => h("tr", {}, h("td", {}, h("a", { href: `/api/v1/system/backups/${encodeURIComponent(b.name)}`, text: b.name })),
        h("td", { text: fmt.bytes(b.bytes) }), h("td", { class: "muted", text: fmt.time(b.mtime * 1000) })))) : h("p", { class: "muted", text: "No backups yet." })),
    h("div", { class: "card" }, h("h2", { text: "Retention" }), h("div", { class: "form-grid" },
      h("label", { class: "field" }, "Drop reasoning and instructions older than", traces),
      h("label", { class: "field" }, "Delete ignored group messages older than", ignored),
      h("label", { class: "field" }, "Delete all messages older than", messages)),
      h("div", { class: "row" }, h("button", { type: "button", text: "Dry run (count only)", onclick: () => run(true) }), h("button", { class: "danger", type: "button", text: "Run clean-up", onclick: () => run(false) })), result),
  ];
}

async function auditTab() {
  const rows = await api.get("system/audit", { limit: 200 });
  return [h("div", { class: "card table-wrap" }, h("table", {}, h("tr", {}, ...["When", "Action", "Target", "Detail"].map((t) => h("th", { text: t }))),
    ...rows.map((r) => h("tr", {}, h("td", { class: "muted", text: fmt.time(r.at) }), h("td", { text: r.action }),
      h("td", { text: r.target_type ? `${r.target_type} ${r.target_id}` : "" }), h("td", { class: "mono", text: r.detail ? JSON.stringify(r.detail) : "" })))))];
}

async function askTab() {
  const question = h("input", { class: "grow", placeholder: "e.g. Which 5 chats had the most failed replies this week?" });
  const out = h("div");
  const ask = async () => {
    clear(out).append(h("p", { class: "muted", text: "Asking the model for a query…" }));
    const r = await api.post("insights/ask", { question: question.value });
    const table = h("table", {}, h("tr", {}, ...r.columns.map((c) => h("th", { text: c }))), ...r.rows.map((row) => h("tr", {}, ...row.map((v) => h("td", { text: v ?? "" })))));
    clear(out).append(h("div", { class: "pre", text: r.sql }), h("div", { class: "table-wrap" }, table), r.truncated ? h("p", { class: "muted", text: "First 200 rows only." }) : null);
  };
  return [h("div", { class: "card" }, h("h2", { text: "Ask your data" }), h("div", { class: "row" }, question, h("button", { class: "primary", type: "button", text: "Ask", onclick: ask })),
    h("p", { class: "muted", text: "The model writes one SELECT. It runs read-only, with a time limit, and you see the SQL." }), out)];
}

const TABS = { Health: healthTab, Logs: logsTab, Data: dataTab, Audit: auditTab, "Ask your data": askTab };
let current = "Health";
async function show(name) {
  current = name;
  const nodes = await TABS[name]();
  if (current === name) clear(panel).append(...nodes);
}
// Health and the audit log change on their own; logs already stream; the other tabs are forms.
autoRefresh(() => (["Health", "Audit"].includes(current) ? show(current) : null),
  { events: ["turn.completed", "system.status"], every: 15000, delay: 2000 });
const body = h("div", {}, panel);
root.append(body);
tabs(body, Object.keys(TABS), show);
startTopbar();
