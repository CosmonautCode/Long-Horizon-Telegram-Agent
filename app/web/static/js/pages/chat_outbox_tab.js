// Chat drawer "Outbox" tab: whether Yeena's messages to this chat skip the Outbox, and the
// messages to this chat that are waiting for approval.

import { api } from "../core/api.js";
import { h } from "../core/dom.js";
import { toast } from "../core/ui.js";
import { renderOutbox } from "./outbox_card.js";

export function renderOutboxTab(detail, refresh) {
  const chat = detail.chat;
  const direct = h("input", { type: "checkbox", id: "outreach-direct", checked: Boolean(chat.outreach_direct), onchange: async (ev) => {
    await api.patch(`chats/${chat.id}`, { outreach_direct: ev.target.checked });
    toast(ev.target.checked ? "His messages to this chat now go straight out" : "His messages to this chat wait in the Outbox again", "ok");
    refresh();
  } });
  const box = h("div", { class: "outbox" });
  renderOutbox(box, { chatId: chat.id });
  const optOut = chat.type === "private"
    ? h("p", { class: "muted" }, "To stop him messaging this person first at all, use ", h("a", { href: `/users#${chat.id}`, text: "Don't message first" }), " on the Users page.")
    : null;
  return [
    h("section", {}, h("h2", { text: "Messages from other chats" }),
      h("label", { class: "row", for: "outreach-direct" }, direct, "Send his messages straight away (skip the Outbox for this chat)"),
      h("p", { class: "muted", text: "Off: anything Yeena wants to send here from another chat waits for your approval. The Tools page has a switch that turns the wait off everywhere." }),
      optOut),
    h("section", {}, box),
  ];
}
