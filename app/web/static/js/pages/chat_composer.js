// Composer: send as the bot, reply-to, canned replies ("/"), AI draft, schedule for later.

import { api } from "../core/api.js";
import { $, clear, h } from "../core/dom.js";
import { toast } from "../core/ui.js";

const state = { chat: null, replyTo: null, canned: null };

export function setReplyTo(message) {
  state.replyTo = message;
  const label = $("#reply-to");
  if (label) {
    label.hidden = !message;
    label.firstChild.textContent = message ? `Replying to: ${message.text.slice(0, 80)}` : "";
  }
}

async function canned() {
  if (state.canned === null) state.canned = await api.get("canned");
  return state.canned;
}

async function send(box) {
  const text = box.value.trim();
  if (!text) return;
  const message = await api.post(`chats/${state.chat.id}/messages`, { text, reply_to_message_id: state.replyTo?.id ?? null });
  box.value = "";
  setReplyTo(null);
  toast(message?.status === "sent" ? "Sent as the bot" : "Stored, but Telegram did not accept it", message?.status === "sent" ? "ok" : "bad");
}

async function draft(box) {
  toast("Drafting a reply…");
  const turn = await api.post(`chats/${state.chat.id}/drafts`, {});
  if (turn.status === "succeeded") { box.value = turn.output_text; box.focus(); }
  else toast(`Draft ${turn.status}: ${turn.error_message || ""}`, "bad");
}

async function schedule(box, when) {
  const text = box.value.trim();
  const sendAt = new Date(when.value).getTime();
  if (!text || !sendAt || sendAt < Date.now()) { toast("Write a message and pick a future time", "bad"); return; }
  await api.post(`chats/${state.chat.id}/scheduled`, { text, send_at: sendAt });
  box.value = "";
  toast(`Scheduled for ${new Date(sendAt).toLocaleString()}`, "ok");
}

async function suggest(box, list) {
  clear(list);
  if (!box.value.startsWith("/")) return;
  const needle = box.value.slice(1).toLowerCase();
  for (const item of (await canned()).filter((c) => c.title.toLowerCase().includes(needle)).slice(0, 6)) {
    list.append(h("button", { class: "small", type: "button", text: item.title, onclick: () => { box.value = item.text; clear(list); box.focus(); } }));
  }
}

export function renderComposer(chat) {
  state.chat = chat;
  const root = $("#composer");
  root.hidden = false;
  clear(root);
  if (chat.left_at) { root.append(h("p", { class: "muted", text: "The bot left this chat. Add it to the group again to write here." })); return; }
  const box = h("textarea", { placeholder: "Write as the bot…  (Ctrl+Enter sends, / for canned replies)" });
  const list = h("div", { class: "row" });
  const when = h("input", { type: "datetime-local" });
  box.addEventListener("keydown", (event) => { if (event.key === "Enter" && event.ctrlKey) send(box); });
  box.addEventListener("input", () => suggest(box, list));
  root.append(
    h("div", { class: "row", id: "reply-to", hidden: true }, h("span", { class: "muted grow" }, ""),
      h("button", { class: "small", type: "button", text: "×", onclick: () => setReplyTo(null) })),
    box, list,
    h("div", { class: "row" },
      h("button", { class: "primary", type: "button", text: "Send as bot", onclick: () => send(box) }),
      h("button", { type: "button", text: "Draft with AI", onclick: () => draft(box) }),
      h("span", { class: "grow" }),
      when, h("button", { type: "button", text: "Schedule", onclick: () => schedule(box, when) })),
  );
  setReplyTo(state.replyTo && state.replyTo.chat_id === chat.id ? state.replyTo : null);
}
