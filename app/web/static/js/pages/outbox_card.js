// The Outbox: messages Yeena wants to send to another chat, waiting for your approval.
// Used on the Overview (every chat) and in a chat's drawer (messages to that chat).

import { api } from "../core/api.js";
import { clear, fmt, h } from "../core/dom.js";
import { toast } from "../core/ui.js";

function source(item) {
  const where = item.source_type === "private" ? `a DM with ${item.source_title || "someone"}` : (item.source_title || "another chat");
  return item.on_request ? `${item.source_user_name || "Someone"} asked, in ${where}` : `His own idea, in ${where}`;
}

function row(item, done) {
  const text = h("textarea", { rows: 3, maxlength: 4000, "aria-label": `Message to ${item.target_title || item.target_chat_id}` });
  text.value = item.text;
  const approve = async () => {
    const edited = text.value.trim() !== item.text ? text.value.trim() : null;
    const result = await api.post(`outbox/${item.id}/approve`, edited ? { text: edited } : {});
    toast(result.status === "sent" ? "Sent" : `Not sent: ${result.error || "Telegram refused it"}`, result.status === "sent" ? "ok" : "bad");
    done();
  };
  const reject = async () => { await api.post(`outbox/${item.id}/reject`); toast("Rejected", "info"); done(); };
  return h("div", { class: "outbox-item" },
    h("div", { class: "row" }, h("strong", {}, "To ", h("a", { href: `/chats/${item.target_chat_id}`, text: item.target_title || String(item.target_chat_id) })),
      h("span", { class: "muted", text: `${source(item)}, ${fmt.ago(item.created_at)}` })),
    item.why ? h("p", { class: "muted", text: `Why: ${item.why}` }) : null,
    text,
    h("div", { class: "row" }, h("button", { class: "small primary", type: "button", text: "Approve and send", onclick: approve }),
      h("button", { class: "small", type: "button", text: "Reject", onclick: reject })));
}

/** Fill `box` with the pending items. Hides `box` when `hideEmpty` and nothing waits. */
export async function renderOutbox(box, { chatId = null, hideEmpty = false } = {}) {
  const items = await api.get("outbox", { status: "pending", chat_id: chatId ?? "" });
  clear(box);
  box.hidden = hideEmpty && !items.length;
  const again = () => renderOutbox(box, { chatId, hideEmpty });
  box.append(h("h2", { text: items.length ? `Outbox (${items.length} waiting)` : "Outbox" }));
  if (!items.length) { box.append(h("p", { class: "muted", text: "Nothing waiting. Messages Yeena wants to send to other chats appear here for you to approve." })); return; }
  box.append(h("p", { class: "muted", text: "Edit the text if you like, then approve. Unanswered items expire after a day." }), ...items.map((item) => row(item, again)));
}
