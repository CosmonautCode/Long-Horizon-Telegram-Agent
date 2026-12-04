// Prompt composer: the exact system prompt a reply would get, for any chat and person,
// built by the same code as a real reply. Nothing is sent to the model or stored.

import { api } from "../core/api.js";
import { autoRefresh, changed } from "../core/autorefresh.js";
import { $, clear, fmt, h } from "../core/dom.js";
import { startTopbar } from "../core/topbar.js";
import { toast } from "../core/ui.js";

const root = $("#root");
const chatSelect = h("select", {});
const personSelect = h("select", {});
const message = h("input", { class: "grow", placeholder: "Message (optional)", maxlength: 4000 });
const layersBox = h("div", { class: "card" });
const textBox = h("div", { class: "card" });
const extrasBox = h("div", { class: "card" });
const COLOURS = ["#c4621d", "#2f7d6d", "#5b6abf", "#a0446a", "#7a6a2f", "#3d7ea6", "#8a4fbf", "#4f8a3d", "#b0532f"];
let chats = [];

function name(u) {
  return [u.first_name, u.last_name].filter(Boolean).join(" ") || (u.username ? `@${u.username}` : String(u.id));
}

function layerTable(d) {
  const rows = d.layers.map((layer, i) => h("tr", {},
    h("td", {}, h("span", { style: `display:inline-block;width:10px;height:10px;border-radius:2px;background:${COLOURS[i % COLOURS.length]};margin-right:6px` }), `${i + 1} ${layer.title}`),
    h("td", { text: fmt.num(layer.tokens) }),
    h("td", { text: layer.budget ? fmt.num(layer.budget) : "—" }),
    h("td", {}, layer.budget && layer.tokens > layer.budget ? h("span", { class: "chip warn", text: "over" }) : null,
      layer.dropped ? h("span", { class: "chip warn", text: `${layer.dropped} left out` }) : null)));
  return h("div", { class: "table-wrap" }, h("table", {},
    h("tr", {}, ...["Layer", "Tokens", "Budget", ""].map((t) => h("th", { text: t }))), ...rows,
    h("tr", {}, h("td", {}, h("strong", { text: "Total" })), h("td", {}, h("strong", { text: fmt.num(d.estimated_tokens) })), h("td"), h("td"))));
}

function fullText(d) {
  return d.layers.map((layer, i) => {
    const body = h("div", { class: "pre", style: `border-left: 4px solid ${COLOURS[i % COLOURS.length]}`, text: layer.text });
    return h("details", { open: true }, h("summary", { text: `${i + 1} ${layer.title} · ${fmt.num(layer.tokens)} tokens` }), body);
  });
}

function extras(d) {
  const recent = d.recent_messages.map((m) => h("div", { class: `msg ${m.direction === "in" ? "in" : "out"}`, style: "max-width:100%" }, h("div", { class: "text", text: m.text })));
  return [
    h("h2", { text: "Messages the model would get" }),
    h("p", { class: "muted", text: `This chat's last ${d.history_turns} turns as history, then the new message.` }),
    h("div", { class: "grid" }, ...recent),
    d.new_message ? h("div", { class: "msg in", style: "max-width:100%" }, h("div", { class: "sender", text: "new message" }), h("div", { class: "text", text: d.new_message })) : null,
    h("h2", { text: "Tools offered" }), h("p", { class: "mono", text: d.tools.join(", ") || "none" }),
    h("h2", { text: "Model settings" }), h("p", { class: "mono", text: JSON.stringify(d.sampling) }),
  ];
}

async function compose({ refresh = false } = {}) {
  if (!chatSelect.value) return;
  const user = personSelect.value === "new" ? null : Number(personSelect.value) || null;
  if (!refresh) clear(layersBox).append(h("p", { class: "empty", text: "Composing…" }));
  const body = { chat_id: Number(chatSelect.value), user_id: user, text: message.value };
  const d = await api.post("composer", body, refresh ? { quiet: true } : undefined);
  if (!changed("composer", { body, text: d.text, layers: d.layers }) && refresh) return;
  clear(layersBox).append(h("h2", { text: `Layers · ${d.chat.title || d.chat.id}` }), layerTable(d));
  const copy = h("button", { class: "small", type: "button", text: "Copy", onclick: () => navigator.clipboard.writeText(d.text).then(() => toast("Copied", "ok")) });
  clear(textBox).append(h("div", { class: "row" }, h("h2", { class: "grow", text: "Full system prompt" }), copy), ...fullText(d));
  clear(extrasBox).append(...extras(d));
}

async function loadPeople() {
  const users = await api.get("users");
  clear(personSelect).append(h("option", { value: "new", text: "a new person (never met)" }),
    ...users.map((u) => h("option", { value: String(u.id), text: name(u) })));
}

async function init() {
  const page = await api.get("chats", { archived: "no", limit: 200 });
  chats = Array.isArray(page) ? page : page.items || [];
  chatSelect.append(...chats.map((c) => h("option", { value: String(c.id), text: `${c.title || c.id} (${c.type})` })));
  await loadPeople();
  const wanted = new URLSearchParams(location.hash.slice(1));
  if (wanted.get("chat")) chatSelect.value = wanted.get("chat");
  if (wanted.get("user")) personSelect.value = wanted.get("user");
  if (chatSelect.value) compose();
}

root.append(
  h("div", { class: "card row" }, h("span", { class: "muted", text: "Chat" }), chatSelect, h("span", { class: "muted", text: "As if from" }), personSelect, message,
    h("button", { class: "primary", type: "button", text: "Compose", onclick: compose })),
  h("p", { class: "muted", text: "Built by the same code as a real reply. Nothing is sent to the model and nothing is stored." }),
  h("div", { class: "grid grid-2" }, layersBox, extrasBox), textBox);
startTopbar();
init();
// What a reply would get changes as people talk (today so far, memories, the roster).
autoRefresh(() => compose({ refresh: true }), { events: ["message.created", "turn.completed"], every: 60000, delay: 3000 });
