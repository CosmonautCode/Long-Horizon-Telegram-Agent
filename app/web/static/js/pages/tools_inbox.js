// Tools page, "Inbox" tab: everything about Yeena messaging other chats in one place.
// Messages waiting for approval, the global controls, per-chat switches, and recent history.

import { api } from "../core/api.js";
import { autoRefresh } from "../core/autorefresh.js";
import { clear, fmt, h } from "../core/dom.js";
import { live } from "../core/live.js";
import { toast } from "../core/ui.js";
import { renderOutbox } from "./outbox_card.js";

const TOOL = "message_chat";
const STATUS = { sent: "ok", rejected: "", failed: "bad", expired: "warn", pending: "accent" };

function card(title, ...children) { return h("div", { class: "card" }, h("h2", { text: title }), ...children); }

async function controls(box) {
  const tools = await api.get("tools", { days: 7 });
  const tool = tools.tools.find((t) => t.name === TOOL);
  clear(box);
  if (!tool) { box.append(card("Controls", h("p", { class: "muted", text: "The message tool is not available." }))); return; }
  const value = (key) => tool.options.find((o) => o.key === key)?.value;
  const save = async (change, message) => { await api.patch(`tools/${TOOL}`, change); toast(message, "ok"); controls(box); };
  const enabled = h("input", { type: "checkbox", id: "inbox-enabled", checked: tool.enabled,
    onchange: (ev) => save({ enabled: ev.target.checked }, ev.target.checked ? "Yeena can message other chats" : "Yeena can no longer message other chats") });
  const wait = h("input", { type: "checkbox", id: "inbox-wait", checked: Boolean(value("outbox_wait")),
    onchange: (ev) => save({ options: { outbox_wait: ev.target.checked ? 1 : 0 } }, ev.target.checked ? "Every message waits for your approval" : "Messages now go straight out, unless a chat says otherwise") });
  const limits = tool.options.filter((o) => o.key !== "outbox_wait").map((o) => {
    const input = h("input", { type: "number", min: o.minimum, max: o.maximum, value: o.value, "aria-label": o.label, dataset: { key: o.key } });
    return h("label", { class: "inbox-limit" }, h("span", { text: o.label }), input);
  });
  const saveLimits = () => {
    const options = Object.fromEntries(limits.map((l) => { const input = l.querySelector("input"); return [input.dataset.key, Number(input.value)]; }));
    save({ options }, "Limits saved");
  };
  box.append(card("Controls",
    h("label", { class: "row", for: "inbox-enabled" }, enabled, h("strong", { text: "Let Yeena message other people and groups" })),
    h("label", { class: "row", for: "inbox-wait" }, wait, h("strong", { text: "Every message waits for my approval" })),
    h("p", { class: "muted", text: "When this is on, a chat set to \"straight away\" below still skips the wait. Wary and dangerous people never get this tool." }),
    h("div", { class: "inbox-limits" }, ...limits),
    h("button", { class: "small", type: "button", text: "Save limits", onclick: saveLimits })));
}

async function perChat(box) {
  const [chats, users] = await Promise.all([api.get("chats", { archived: "no", limit: 200 }), api.get("users", { limit: 500 })]);
  const items = (Array.isArray(chats) ? chats : chats.items || []).filter((c) => !c.left_at);
  const people = Object.fromEntries(users.map((u) => [u.id, u]));
  clear(box);
  const toggle = (checked, label, onChange) => h("input", { type: "checkbox", checked, "aria-label": label, onchange: (ev) => onChange(ev.target.checked) });
  const rows = items.map((c) => {
    const who = c.type === "private" ? people[c.id] : null;
    return h("tr", {},
      h("td", {}, h("a", { href: `/chats/${c.id}`, text: c.title || String(c.id) })),
      h("td", { text: c.type === "private" ? "DM" : "group" }),
      h("td", {}, toggle(Boolean(c.outreach_direct), `Send straight away to ${c.title}`, async (on) => {
        await api.patch(`chats/${c.id}`, { outreach_direct: on });
        toast(on ? `Messages to ${c.title} skip the wait` : `Messages to ${c.title} wait for approval`, "ok");
      })),
      h("td", {}, who ? toggle(Boolean(who.no_outreach), `Don't message ${c.title} first`, async (on) => {
        await api.patch(`users/${c.id}`, { no_outreach: on });
        toast(on ? `Yeena won't message ${c.title} first` : `Yeena may message ${c.title} again`, "ok");
      }) : h("span", { class: "muted", text: "—" })));
  });
  box.append(card("Per chat",
    h("p", { class: "muted", text: "Straight away: his messages to this chat skip the approval wait. Don't message first: he never messages this person from another chat." }),
    rows.length ? h("div", { class: "table-wrap" }, h("table", {}, h("tr", {}, ...["Chat", "Type", "Straight away", "Don't message first"].map((t) => h("th", { text: t }))), ...rows))
      : h("p", { class: "empty", text: "No chats yet." })));
}

async function history(box) {
  const items = (await api.get("outbox", { limit: 50 })).filter((i) => i.status !== "pending");
  clear(box);
  const rows = items.map((i) => h("tr", {},
    h("td", { text: fmt.ago(i.decided_at || i.created_at) }),
    h("td", {}, h("a", { href: `/chats/${i.target_chat_id}`, text: i.target_title || String(i.target_chat_id) })),
    h("td", {}, h("span", { class: `chip ${STATUS[i.status] || ""}`, text: i.status })),
    h("td", { text: i.on_request ? `asked by ${i.source_user_name || "someone"}` : "his own idea" }),
    h("td", { text: i.error ? `${i.text} (${i.error})` : i.text })));
  box.append(card("Recent", rows.length
    ? h("div", { class: "table-wrap" }, h("table", {}, h("tr", {}, ...["When", "To", "Status", "Why", "Message"].map((t) => h("th", { text: t }))), ...rows))
    : h("p", { class: "empty", text: "Nothing sent, rejected or expired yet." })));
}

/** Build the Inbox tab into `panel`. Refreshes when the Outbox changes. */
export function renderInbox(panel) {
  const waiting = h("div", { class: "card outbox" });
  const control = h("div"), chats = h("div"), recent = h("div");
  panel.append(waiting, control, chats, recent);
  const refresh = () => { renderOutbox(waiting); history(recent); };
  refresh();
  controls(control);
  perChat(chats);
  live.on("outbox.changed", refresh);
  // New chats and switch changes made elsewhere; history ages; never while typing.
  autoRefresh(() => Promise.all([perChat(chats), history(recent)]), { events: ["chat.updated", "chat.removed"], every: 60000, delay: 2000,
    guard: () => panel.hidden });
}
