// Transcript: paged history, day/context dividers, live updates, streaming reply bubble.

import { api } from "../core/api.js";
import { $, clear, fmt, h } from "../core/dom.js";
import { live } from "../core/live.js";
import { confirmAction, toast } from "../core/ui.js";
import { setReplyTo } from "./chat_composer.js";

const view = { chatId: null, oldest: null, onInspect: null, ghosts: new Map(), unsubscribe: [] };
const ORIGIN_LABEL = { bot: "Bot", operator: "Operator", system: "System", user: "" };

function scroller() { return $("#transcript-wrap"); }
function nearBottom() { const s = scroller(); return s.scrollHeight - s.scrollTop - s.clientHeight < 120; }

function actions(m) {
  const buttons = [];
  if (m.turn_id) buttons.push(h("button", { class: "small", text: "Inspect", onclick: () => view.onInspect(m.turn_id) }));
  if (m.direction === "in") {
    buttons.push(h("button", { class: "small", text: "Reply", onclick: () => setReplyTo(m) }));
    buttons.push(h("button", { class: "small", text: "Draft with AI", onclick: () => draftFor(m) }));
  }
  if (m.direction === "out" && m.tg_message_id && !m.deleted_at) {
    buttons.push(h("button", { class: "small", text: "👍", onclick: () => rate(m, 1) }));
    buttons.push(h("button", { class: "small", text: "👎", onclick: () => rate(m, -1) }));
    buttons.push(h("button", { class: "small", text: "Edit", onclick: () => edit(m) }));
    buttons.push(h("button", { class: "small danger", text: "Delete", onclick: () => remove(m) }));
  }
  return h("div", { class: "actions" }, buttons);
}

function bubble(m) {
  const classes = ["msg", m.direction, m.origin === "operator" ? "operator" : "", m.origin === "system" ? "system" : "",
    m.status === "ignored" ? "ignored" : "", m.deleted_at ? "deleted" : ""];
  return h("div", { class: classes.join(" "), dataset: { id: m.id } },
    ORIGIN_LABEL[m.origin] ? h("div", { class: "sender", text: ORIGIN_LABEL[m.origin] }) : null,
    h("div", { class: "text", text: m.text }),
    h("div", { class: "meta" },
      h("span", { text: fmt.clock(m.sent_at) }),
      m.status === "ignored" ? h("span", { class: "chip warn", text: `ignored: ${m.ignore_reason}` }) : null,
      ["failed", "send_failed"].includes(m.status) ? h("span", { class: "chip bad", text: m.status }) : null,
      m.edited_at ? h("span", { class: "badge", text: "edited" }) : null,
      m.deleted_at ? h("span", { class: "badge", text: "deleted in Telegram" }) : null,
      m.feedback ? h("span", { class: "badge", text: m.feedback > 0 ? "👍" : "👎" }) : null),
    actions(m));
}

function withDividers(messages) {
  const nodes = [];
  let lastDay = null, lastEpoch = null;
  for (const m of messages) {
    const day = new Date(m.sent_at).toDateString();
    if (day !== lastDay) nodes.push(h("div", { class: "divider", text: fmt.day(m.sent_at) }));
    if (lastEpoch !== null && m.context_epoch !== lastEpoch) nodes.push(h("div", { class: "divider", text: "context cleared by operator" }));
    lastDay = day; lastEpoch = m.context_epoch;
    nodes.push(bubble(m));
  }
  return nodes;
}

async function loadOlder() {
  if (view.oldest === null) return;
  const page = await api.get(`chats/${view.chatId}/messages`, { before_id: view.oldest, limit: 50 });
  const list = $("#transcript");
  const before = scroller().scrollHeight;
  list.prepend(...withDividers([...page.items].reverse()));
  view.oldest = page.next_before_id;
  if (view.oldest === null) list.prepend(h("div", { class: "divider", text: "start of history" }));
  scroller().scrollTop += scroller().scrollHeight - before;
}

function upsert(m) {
  if (m.chat_id !== view.chatId) return;
  const existing = $(`#transcript .msg[data-id="${m.id}"]`);
  if (existing) { existing.replaceWith(bubble(m)); return; }
  const stick = nearBottom();
  $("#transcript").append(bubble(m));
  if (stick) scroller().scrollTop = scroller().scrollHeight;
}

function ghost(turnId) {
  if (!view.ghosts.has(turnId)) {
    const reasoning = h("div", { class: "reasoning" });
    const text = h("div", { class: "text" });
    const stop = h("button", { class: "small danger", text: "Stop", onclick: () => api.post(`turns/${turnId}/cancel`) });
    const el = h("div", { class: "ghost" }, h("div", { class: "sender", text: "Bot is writing…" }), reasoning, text, h("div", { class: "meta" }, stop));
    view.ghosts.set(turnId, { el, reasoning, text });
    $("#transcript").append(el);
  }
  return view.ghosts.get(turnId);
}

function dropGhost(turnId) { view.ghosts.get(turnId)?.el.remove(); view.ghosts.delete(turnId); }

function wireLive() {
  view.unsubscribe.forEach((off) => off());
  view.unsubscribe = [
    live.on("message.created", upsert),
    live.on("message.updated", upsert),
    live.on("turn.started", (t) => { if (t.chat_id === view.chatId) ghost(t.id); }),
    live.on("turn.reasoning.delta", (d) => { if (d.chat_id === view.chatId) ghost(d.turn_id).reasoning.append(d.delta); }),
    live.on("turn.text.delta", (d) => { if (d.chat_id === view.chatId) ghost(d.turn_id).text.append(d.delta); }),
    ...["turn.completed", "turn.failed", "turn.cancelled"].map((name) => live.on(name, (t) => dropGhost(t.id))),
  ];
}

async function draftFor(m) {
  toast("Drafting a reply…");
  const turn = await api.post(`chats/${view.chatId}/drafts`, { trigger_message_id: m.id });
  if (turn.status !== "succeeded") { toast(`Draft ${turn.status}: ${turn.error_message || ""}`, "bad"); return; }
  const box = $("#composer textarea");
  if (box) { box.value = turn.output_text; box.focus(); setReplyTo(m); }
}

async function rate(m, score) { await api.post(`messages/${m.id}/feedback`, { score }); toast("Rated", "ok"); }

async function edit(m) {
  const text = prompt("Edit the bot message in Telegram:", m.text);
  if (text && text.trim() && text !== m.text) upsert(await api.patch(`messages/${m.id}`, { text }));
}

async function remove(m) {
  const ok = await confirmAction({ title: "Delete this message in Telegram?", body: m.text.slice(0, 200), confirmLabel: "Delete", danger: true });
  if (ok) upsert(await api.del(`messages/${m.id}`));
}

export async function openTranscript(chatId, { onInspect }) {
  Object.assign(view, { chatId, onInspect, oldest: null });
  view.ghosts.clear();
  const page = await api.get(`chats/${chatId}/messages`, { limit: 60 });
  if (view.chatId !== chatId) return; // another chat was opened meanwhile
  const list = clear($("#transcript")); // swap only once the messages are here: no blank flash
  list.append(...withDividers([...page.items].reverse()));
  if (!page.items.length) list.append(h("p", { class: "empty", text: "No messages yet." }));
  view.oldest = page.next_before_id;
  scroller().scrollTop = scroller().scrollHeight;
  scroller().onscroll = () => { if (scroller().scrollTop < 40) loadOlder(); };
  wireLive();
}
