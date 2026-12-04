// Turn inspector: timing, exact instructions, reasoning, model messages and tool calls.

import { api } from "../core/api.js";
import { fmt, h } from "../core/dom.js";
import { showModal } from "../core/ui.js";

function section(title, ...children) { return h("section", {}, h("h2", { text: title }), ...children); }

const OUTCOME = { success: "ok", retried: "warn", no_result: "bad" };

function prettyArgs(raw) {
  try { return JSON.stringify(JSON.parse(raw), null, 1); } catch { return raw || ""; }
}

function toolCalls(calls) {
  if (!calls.length) return h("p", { class: "muted", text: "The model did not call any tools for this reply." });
  return h("div", { class: "table-wrap" }, h("table", {}, h("tr", {}, ...["#", "Tool", "Arguments", "Outcome", "Result"].map((t) => h("th", { text: t }))),
    ...calls.map((c, i) => h("tr", {}, h("td", { text: String(i + 1) }), h("td", {}, h("a", { href: "/tools", text: c.tool_name })),
      h("td", {}, h("div", { class: "pre", text: prettyArgs(c.args_json) })),
      h("td", {}, h("span", { class: `chip ${OUTCOME[c.outcome] || ""}`, text: c.outcome.replace("_", " ") })),
      h("td", {}, h("div", { class: "pre", text: c.result_text || "(none)" }))))));
}

function toolSummary(calls) {
  if (!calls.length) return "none";
  const counts = {};
  for (const c of calls) counts[c.tool_name] = (counts[c.tool_name] || 0) + 1;
  return Object.entries(counts).map(([name, n]) => (n > 1 ? `${name} ×${n}` : name)).join(", ");
}

export async function openInspector(turnId) {
  const d = await api.get(`turns/${turnId}`);
  const t = d.turn;
  const settings = d.settings || {};
  const timing = h("dl", { class: "kv" },
    h("dt", { text: "Status" }), h("dd", {}, h("span", { class: `chip ${t.status === "succeeded" ? "ok" : t.status === "failed" ? "bad" : "warn"}`, text: t.status })),
    h("dt", { text: "Source" }), h("dd", { text: t.source }),
    h("dt", { text: "Queued" }), h("dd", { text: fmt.time(t.queued_at) }),
    h("dt", { text: "Waited / first token / total" }), h("dd", { text: `${fmt.ms(d.timing.queue_ms)} / ${fmt.ms(d.timing.first_token_ms)} / ${fmt.ms(d.timing.total_ms)}` }),
    h("dt", { text: "Tokens in / out" }), h("dd", { text: `${fmt.num(t.prompt_tokens)} / ${fmt.num(t.completion_tokens)}` }),
    h("dt", { text: "Model" }), h("dd", { text: `${t.model || "—"} (${t.provider || "—"})` }),
    h("dt", { text: "Versions" }), h("dd", { text: `persona v${t.persona_version_id ?? "—"} · sampling v${t.sampling_version_id ?? "—"} · chat prompt ${t.chat_prompt_id ? "v" + t.chat_prompt_id : "none"}` }),
    h("dt", { text: "Tools used" }), h("dd", {}, d.tool_calls.length ? h("span", { class: "chip ok", text: `${d.tool_calls.length} call${d.tool_calls.length > 1 ? "s" : ""}` }) : null, ` ${toolSummary(d.tool_calls)}`),
    h("dt", { text: "Sampling" }), h("dd", { class: "mono", text: JSON.stringify(settings.sampling || {}) }),
    t.error_type ? h("dt", { text: "Error" }) : null, t.error_type ? h("dd", { class: "mono", text: `${t.error_type}: ${t.error_message}` }) : null,
    t.request_id ? h("dt", { text: "Provider id" }) : null, t.request_id ? h("dd", { class: "mono", text: t.request_id }) : null);
  const messages = d.new_messages.length
    ? h("div", {}, ...d.new_messages.map((m) => h("div", { class: `msg ${m.role === "user" ? "in" : "out"}`, style: "max-width:100%" },
      h("div", { class: "sender", text: `${m.role} · ${m.kind}` }), h("div", { class: "text", text: m.text }))))
    : h("p", { class: "muted", text: "No stored model messages (drafts and failed turns keep none)." });
  const content = h("div", { class: "grid" },
    section("Timing and settings", timing),
    d.trigger ? section("Message that triggered it", h("div", { class: "pre", text: d.trigger.text })) : null,
    section("Instructions sent to the model", h("div", { class: "pre", text: t.instructions_text || "(not stored)" })),
    t.nudge_text ? section("Nudge used", h("div", { class: "pre", text: t.nudge_text })) : null,
    section("Reasoning", h("div", { class: "pre", text: t.reasoning_text || "(none)" })),
    section("Tool calls", toolCalls(d.tool_calls)),
    section("Messages this turn added to the history", messages),
    section("Reply", h("div", { class: "pre", text: t.output_text || "(none)" })),
    h("p", {}, h("a", { href: `/chats/${t.chat_id}`, text: "Open chat" }), " · ", h("a", { href: `/composer#chat=${t.chat_id}`, text: "Open in Prompt composer" })),
  );
  showModal(`Turn #${t.id}`, content);
}
