// The relationship part of the Users page: level, trust, feeling, mood, opinion, label,
// nicknames, private DMs, history charts and operator controls (incl. unblock).

import { api, ApiError } from "../core/api.js";
import { chart } from "../core/charts.js";
import { clear, fmt, h } from "../core/dom.js";
import { confirmAction, toast } from "../core/ui.js";

const LEVEL_CHIP = { dangerous: "bad", wary: "warn", stranger: "", acquaintance: "", friend: "ok", trusted: "ok", pack: "ok" };

export function levelChip(level) {
  return h("span", { class: `chip ${LEVEL_CHIP[level] ?? ""}`, text: level === "pack" ? "trusted" : level });
}

export function sentimentText(value) {
  if (value === null || value === undefined) return "—";
  const word = value >= 0.25 ? "positive" : value <= -0.25 ? "negative" : "neutral";
  return `${value >= 0 ? "+" : ""}${value.toFixed(2)} (${word})`;
}

export function feelingText(value) {
  if (value === null || value === undefined) return "—";
  const word = value >= 60 ? "really likes them" : value >= 20 ? "likes them" : value > -20 ? "neutral" : value > -60 ? "doesn't like them much" : "can't stand them";
  return `${value >= 0 ? "+" : ""}${value} (${word})`;
}

function historyChart(events) {
  const canvas = h("canvas");
  const rows = [...events].reverse();
  setTimeout(() => chart(canvas, "line", rows.map((e) => fmt.day(e.created_at)), [
    { label: "trust (0-100)", data: rows.map((e) => e.trust_after), stepped: true },
    { label: "feeling (-100-100)", data: rows.map((e) => e.feeling_after ?? null), stepped: true },
  ], { scales: { y: { min: -100, max: 100 } } }), 0);
  return h("div", { class: "chart-box" }, canvas);
}

function moodChart(rows) {
  const canvas = h("canvas");
  setTimeout(() => chart(canvas, "line", rows.map((r) => fmt.day(r.created_at)), [{ label: "their mood per message", data: rows.map((r) => r.score), pointRadius: 2 }],
    { scales: { y: { min: -1, max: 1 } } }), 0);
  return h("div", { class: "chart-box" }, canvas);
}

function history(events) {
  if (!events.length) return h("p", { class: "muted", text: "No changes yet. Trust and feeling are reviewed every few messages." });
  return h("div", { class: "table-wrap" }, h("table", {}, h("tr", {}, ...["When", "Kind", "Trust", "Feeling", "Level", "Why"].map((t) => h("th", { text: t }))),
    ...events.slice(0, 50).map((e) => h("tr", {}, h("td", { text: fmt.ago(e.created_at), title: fmt.time(e.created_at) }), h("td", { text: e.kind }),
      h("td", { text: `${e.trust_before} → ${e.trust_after}` }),
      h("td", { text: e.feeling_after === null || e.feeling_after === undefined ? "—" : `${e.feeling_before ?? 0} → ${e.feeling_after}` }),
      h("td", { text: e.level_before === e.level_after ? e.level_after : `${e.level_before} → ${e.level_after}` }),
      h("td", { text: [e.reason, e.opinion ? `opinion: "${e.opinion}"` : null, ...(JSON.parse(e.signals_json || "[]"))].filter(Boolean).join(" · ") })))));
}

async function aliasEditor(userId) {
  const box = h("div", { class: "row" });
  const input = h("input", { placeholder: "add a nickname", maxlength: 40 });
  const draw = (aliases) => {
    clear(box).append(h("span", { class: "muted", text: "Nicknames:" }),
      ...aliases.map((a) => h("span", { class: "chip" }, a, " ", h("button", { class: "small", type: "button", text: "×", title: "Remove",
        onclick: () => api.del(`people/${userId}/aliases/${encodeURIComponent(a)}`).then(draw) }))),
      input, h("button", { class: "small", type: "button", text: "Add", onclick: () => input.value.trim() && api.post(`people/${userId}/aliases`, { alias: input.value }).then((r) => { input.value = ""; draw(r); }) }));
  };
  draw(await api.get(`people/${userId}/aliases`));
  return box;
}

function controls(userId, rel, reopen) {
  const trust = h("input", { type: "number", min: 0, max: 100, value: rel.trust, style: "width: 80px" });
  const feeling = h("input", { type: "number", min: -100, max: 100, value: rel.feeling, style: "width: 80px" });
  const reason = h("input", { placeholder: "why (optional)", class: "grow" });
  const put = (path, body, message) => api.put(`relationships/${userId}/${path}`, body).then(() => { toast(message, "ok"); reopen(); });
  return h("div", { class: "grid" },
    h("div", { class: "row" }, h("span", { class: "muted", text: "Trust" }), trust, h("span", { class: "muted", text: "Feeling" }), feeling, reason,
      h("button", { class: "small", type: "button", text: "Set", onclick: () => put("trust", { trust: Number(trust.value), feeling: Number(feeling.value), reason: reason.value || null }, "Saved") })),
    h("div", { class: "row" },
      h("label", { class: "row", title: "He still uses what he knows about them, but never repeats what they said in private" },
        h("input", { type: "checkbox", checked: rel.private_dms, onchange: (e) => put("private-dms", { enabled: e.target.checked }, "Saved") }), "Keep their DMs private"),
      h("span", { class: "grow" }),
      h("button", { class: "small", type: "button", text: rel.locked ? "Unlock" : "Lock", title: "A locked relationship stops changing", onclick: () => put("lock", { locked: !rel.locked }, rel.locked ? "Unlocked" : "Locked") }),
      h("button", { class: "small", type: "button", text: rel.enabled ? "Stop tracking" : "Track again", onclick: () => put("tracking", { enabled: !rel.enabled }, "Saved") }),
      h("button", { class: "small danger", type: "button", text: "Reset…", onclick: async () => {
        if (!(await confirmAction({ title: "Reset this relationship?", body: "Back to stranger, neutral feeling, no opinion or label. The history is kept.", danger: true, confirmLabel: "Reset" }))) return;
        await api.post(`relationships/${userId}/reset`); toast("Reset", "ok"); reopen();
      } })));
}

/** The relationship section for one user, or a note when there is none yet. */
export async function relationshipSection(userId, reopen, access = "default") {
  let d;
  try {
    d = await api.get(`relationships/${userId}`, {}, { quiet: true });
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) {
      return h("div", {}, h("h2", { text: "Relationship" }), h("p", { class: "muted", text: "No relationship yet. It starts with their first message to Yeena." }));
    }
    throw err;
  }
  const r = d.relationship;
  const blocked = r.level === "dangerous" && access === "blocked"
    ? h("div", { class: "banner" }, "Dangerous: blocked automatically. Messages are stored but never answered. ",
      h("button", { class: "small", type: "button", text: "Unblock", onclick: () => api.post(`relationships/${userId}/unblock`).then(() => { toast("Unblocked", "ok"); reopen(); }) }))
    : null;
  return h("div", { class: "grid" },
    h("div", { class: "row" }, h("h2", { class: "grow", text: "Relationship" }), levelChip(r.level), r.label ? h("span", { class: "chip", text: r.label.replace("_", " ") }) : null,
      r.locked ? h("span", { class: "chip warn", text: "locked" }) : null, r.enabled ? null : h("span", { class: "chip warn", text: "not tracked" })),
    blocked,
    h("dl", { class: "kv" }, ...[["Trust", `${r.trust} / 100 (${d.trend})`], ["Yeena's feeling", feelingText(r.feeling)], ["Their mood toward him", sentimentText(r.sentiment)],
      ["Opinion", r.opinion ? `"${r.opinion}"` : "—"], ["Label", r.label ? `${r.label.replace("_", " ")}${r.label_reason ? ` (${r.label_reason})` : ""}` : "—"],
      ["Messages to him", fmt.num(r.interactions)], ["Since last review", fmt.num(r.messages_since_review)], ["Last review", fmt.ago(r.last_review_at)],
      ["Recent notes", r.notes.join(" · ") || "—"]].flatMap(([k, v]) => [h("dt", { text: k }), h("dd", { text: String(v) })])),
    await aliasEditor(userId),
    d.events.length > 1 ? historyChart(d.events) : null,
    d.sentiment.length > 1 ? moodChart(d.sentiment) : null,
    controls(userId, r, reopen),
    h("h3", { text: "History" }), history(d.events));
}
