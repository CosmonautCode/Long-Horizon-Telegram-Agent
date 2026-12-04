// Users: who talks to the bot, relationships, access control (allow/block), notes, privacy deletion.

import { api } from "../core/api.js";
import { autoRefresh, changed } from "../core/autorefresh.js";
import { $, clear, fmt, h } from "../core/dom.js";
import { startTopbar } from "../core/topbar.js";
import { confirmAction, toast } from "../core/ui.js";
import { feelingText, levelChip, relationshipSection } from "./user_relationship.js";

const root = $("#root");
const q = h("input", { type: "search", placeholder: "Name, @username or id", class: "grow" });
const access = h("select", {}, ...["", "default", "allowed", "blocked"].map((a) => h("option", { value: a, text: a || "any access" })));
const list = h("div", { class: "card" });
const detail = h("div", { class: "card" }, h("p", { class: "empty", text: "Select a user." }));

const name = (u) => [u.first_name, u.last_name].filter(Boolean).join(" ") || (u.username ? `@${u.username}` : String(u.id));

let openId = null;
let edited = false; // something typed in the open person's panel and not saved
detail.addEventListener("input", () => { edited = true; });

async function load({ refresh = false } = {}) {
  const opts = refresh ? { quiet: true } : undefined;
  const [users, relationships] = await Promise.all([api.get("users", { q: q.value, access: access.value }, opts), api.get("relationships", null, opts)]);
  if (!changed("users", { q: q.value, access: access.value, users, relationships }) && refresh) return;
  const rel = Object.fromEntries(relationships.map((r) => [r.user_id, r]));
  clear(list);
  if (!users.length) { list.append(h("p", { class: "empty", text: "No users yet." })); return; }
  const table = h("table", {}, h("tr", {}, ...["Name", "@username", "Level", "Trust", "Feeling", "Messages", "Chats", "Replies", "Feedback", "Last seen", "Access"].map((t) => h("th", { text: t }))));
  for (const u of users) {
    table.append(h("tr", { class: "clickable", onclick: () => open(u.id) },
      h("td", { text: name(u) }), h("td", { text: u.username ? `@${u.username}` : "" }),
      h("td", {}, rel[u.id] ? levelChip(rel[u.id].level) : "—"), h("td", { text: rel[u.id] ? String(rel[u.id].trust) : "—" }),
      h("td", { text: rel[u.id] ? feelingText(rel[u.id].feeling) : "—" }), h("td", { text: fmt.num(u.messages) }),
      h("td", { text: fmt.num(u.chats) }), h("td", { text: fmt.num(u.turns) }), h("td", { text: fmt.num(u.feedback) }),
      h("td", { text: fmt.ago(u.last_seen_at) }), h("td", {}, h("span", { class: `chip ${u.access === "blocked" ? "bad" : u.access === "allowed" ? "ok" : ""}`, text: u.access }))));
  }
  list.append(h("div", { class: "table-wrap" }, table));
}

function timezoneRow(userId, current) {
  const zone = h("input", { placeholder: "Time zone, e.g. Europe/London", value: current || "" });
  return h("div", { class: "row" }, h("span", { class: "muted", text: "Lives in" }), zone,
    h("button", { class: "small", type: "button", text: "Save time zone", onclick: () => api.patch(`users/${userId}`, { timezone: zone.value }).then(() => { edited = false; toast("Time zone saved", "ok"); }) }),
    h("span", { class: "muted", text: "Yeena can also learn this himself." }));
}

async function open(userId) {
  if (openId !== userId) edited = false;
  openId = userId;
  location.hash = String(userId);
  const d = await api.get(`users/${userId}`);
  const u = d.user;
  const notes = h("textarea", { placeholder: "Private notes" });
  notes.value = u.notes || "";
  const setAccess = (value) => api.patch(`users/${userId}`, { access: value }).then(() => { toast(`Access: ${value}`, "ok"); open(userId); load(); });
  const optOut = h("input", { type: "checkbox", id: "no-outreach", checked: Boolean(u.no_outreach), onchange: (ev) =>
    api.patch(`users/${userId}`, { no_outreach: ev.target.checked }).then(() => toast(ev.target.checked ? "Yeena won't message them first" : "Yeena may message them first again", "ok")) });
  clear(detail).append(
    h("h2", {}, name(u), d.creator ? h("span", { class: "chip ok", text: "creator", title: "Made Yeena. Always trusted." }) : null),
    h("dl", { class: "kv" }, ...[["Id", u.id], ["Username", u.username ? `@${u.username}` : "—"], ["Language", u.language_code || "—"],
      ["Bio", u.bio || "—"], ["First seen", fmt.time(u.first_seen_at)], ["Last seen", fmt.time(u.last_seen_at)],
      ["Messages", d.stats.messages], ["Chats", d.stats.chats], ["Replies triggered", d.stats.turns], ["Feedback", d.stats.feedback]]
      .flatMap(([k, v]) => [h("dt", { text: k }), h("dd", { text: String(v) })])),
    h("div", { class: "row" }, h("span", { class: "muted", text: "Access:" }), ...["default", "allowed", "blocked"].map((a) =>
      h("button", { class: `small ${u.access === a ? "primary" : ""}`, type: "button", text: a, onclick: () => setAccess(a) }))),
    h("p", { class: "muted", text: "Blocked users are stored but never answered, in every chat." }),
    h("hr"), await relationshipSection(userId, () => { open(userId); load(); }, u.access), h("hr"),
    notes, h("button", { class: "small", type: "button", text: "Save notes", onclick: () => api.patch(`users/${userId}`, { notes: notes.value }).then(() => { edited = false; toast("Saved", "ok"); }) }),
    timezoneRow(userId, u.timezone),
    h("label", { class: "row", for: "no-outreach" }, optOut, "Don't message first: Yeena never messages this person from another chat"),
    h("hr"),
    h("button", { class: "danger", type: "button", text: "Delete all data for this user…", onclick: async () => {
      const confirm = u.username ? `@${u.username}` : String(u.id);
      if (!(await confirmAction({ title: "Delete this user's data?", body: "Their messages, the replies they triggered and their bio are deleted. This cannot be undone.", danger: true, requireText: confirm }))) return;
      const result = await api.post(`users/${userId}/delete-data`, { confirm });
      toast(`Deleted ${result.messages} messages, ${result.replies} replies`, "bad");
      open(userId); load();
    } }));
}

let timer;
for (const el of [q, access]) el.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(load, 250); });
root.append(h("div", { class: "card row" }, q, access), h("div", { class: "grid grid-2" }, list, detail));
startTopbar();
await load();
// Trust, feeling and message counts move as people talk. The open person's panel is redrawn
// too, unless you have typed something there that is not saved yet.
autoRefresh(async () => {
  await load({ refresh: true });
  if (openId !== null && !edited && changed("user-detail", await api.get(`users/${openId}`, null, { quiet: true }))) await open(openId);
}, { events: ["turn.completed"], every: 30000, delay: 3000 });
if (location.hash.length > 1) open(Number(location.hash.slice(1)));
