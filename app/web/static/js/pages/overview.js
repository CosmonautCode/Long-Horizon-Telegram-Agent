// Overview: Yeena's den. Who he is, his pack, his numbers and fun facts from real data.
// The detailed, professional numbers live on the Analytics page.

import { api } from "../core/api.js";
import { autoRefresh } from "../core/autorefresh.js";
import { $, clear, fmt, h, tzOffsetMinutes } from "../core/dom.js";
import { live } from "../core/live.js";
import { startTopbar } from "../core/topbar.js";
import { hyenaPortrait, savannaStrip } from "./den_art.js";

const LEVELS = [["dangerous", 0, 10], ["wary", 10, 25], ["stranger", 25, 40], ["acquaintance", 40, 60], ["friend", 60, 80], ["trusted", 80, 101]];
const waiting = new Map();

function plural(n, one, many = `${one}s`) { return `${fmt.num(n)} ${n === 1 ? one : many}`; }

function levelOf(trust) { return LEVELS.find(([, low, high]) => trust >= low && trust < high)?.[0] ?? "stranger"; }

function moodWord(mood) {
  if (mood === null || mood === undefined) return "quiet";
  if (mood >= 0.3) return "sunny";
  if (mood >= 0.1) return "cheerful";
  if (mood > -0.1) return "calm";
  if (mood > -0.3) return "grumpy";
  return "stormy";
}

function where(chat) {
  return chat.type === "private" ? `in a DM with ${chat.title || "someone"}` : `in ${chat.title || "a group"}`;
}

function speech(board) {
  const last = board.last_said;
  const today = board.today;
  const tally = (value, label) => h("div", { class: "den-tally" }, h("strong", { text: value }), h("span", { text: label }));
  return h("div", { class: "den-say" },
    last
      ? h("blockquote", { class: "den-bubble" }, h("p", { text: last.text }), h("footer", { text: `${where(last)}, ${fmt.ago(last.sent_at)}` }))
      : h("blockquote", { class: "den-bubble" }, h("p", { text: "He hasn't said anything yet." })),
    h("div", { class: "den-tallies" },
      tally(fmt.num(today.messages), today.messages === 1 ? "message today" : "messages today"),
      tally(fmt.num(today.people), today.people === 1 ? "person today" : "people today"),
      tally(moodWord(today.scored ? today.mood : null), "den mood")));
}

function hero(d) {
  const name = d.bot.name || "Yeena";
  const handle = d.bot.username ? `@${d.bot.username}` : "not connected to Telegram";
  const line = `In ${plural(d.chats.total, "chat")}, and knows ${plural(d.pack.people, "person", "people")}.`;
  return h("section", { class: "den-hero" }, savannaStrip(),
    h("div", { class: "den-hero-body" },
      h("figure", { class: "den-frame" }, hyenaPortrait(`${name}, a pixel-art spotted hyena`)),
      h("div", { class: "den-id" }, h("h1", { class: "den-name", text: name }), h("p", { class: "den-handle", text: handle }), h("p", { class: "den-line", text: line }),
        d.bot.creator ? h("p", { class: "den-made", text: `Made by ${d.bot.creator}` }) : null),
      speech(d.board)));
}

function hoursChart(hours) {
  const top = Math.max(1, ...hours);
  const peak = hours.indexOf(Math.max(...hours));
  return h("figure", { class: "den-hours", "aria-label": `Messages by hour of day. Busiest around ${peak}:00.` },
    h("div", { class: "den-hours-bars" }, ...hours.map((n, hr) => h("span", { class: hr === peak && n ? "peak" : "", style: `height: ${Math.max(4, (n / top) * 100)}%`, title: `${String(hr).padStart(2, "0")}:00, ${plural(n, "message")}` }))),
    h("div", { class: "den-hours-axis" }, ...["00", "06", "12", "18", "24"].map((t) => h("span", { text: t }))));
}

function talkers(rows) {
  if (!rows.length) return h("p", { class: "muted", text: "Nobody has talked to him this week." });
  const top = rows[0].messages;
  return h("ol", { class: "den-talkers" }, ...rows.map((r) => h("li", {},
    h("span", { class: "den-talker-name", text: r.name }),
    h("span", { class: "den-talker-bar" }, h("span", { style: `width: ${(r.messages / top) * 100}%` })),
    h("span", { class: "den-talker-n", text: fmt.num(r.messages) }))));
}

function levels(counts) {
  const names = { trusted: "Trusted", friend: "Friends", acquaintance: "Acquaintances", stranger: "Strangers", wary: "Wary", dangerous: "Dangerous" };
  return h("dl", { class: "den-levels" }, ...Object.entries(counts).flatMap(([level, n]) => [
    h("dt", { text: names[level] || level }),
    h("dd", { "aria-label": plural(n, "person", "people") }, ...Array.from({ length: Math.min(n, 30) }, () => h("span", { class: `pip lvl-${level}` })), n ? null : h("span", { class: "muted", text: "none" })),
  ]));
}

function diary(entry) {
  if (!entry) return h("p", { class: "muted", text: "No diary entries yet. He writes one each night." });
  const at = entry.type === "private" ? `DM with ${entry.title || "someone"}` : (entry.title || "a chat");
  return h("figure", { class: "den-diary" }, h("blockquote", { text: entry.text }), h("figcaption", { text: `${at}, ${entry.day}` }));
}

function board(b) {
  const block = (title, body) => h("section", { class: "den-block" }, h("h2", { text: title }), body);
  return h("aside", { class: "den-board", "aria-label": "Den board" },
    block("When the den is awake", hoursChart(b.hours)),
    block("Loudest this week", talkers(b.talkers_week)),
    block("The pack by level", levels(b.levels)),
    block("From his diary", diary(b.latest_diary)));
}

function plate(role, person, detail) {
  if (!person) return h("div", { class: "den-plate den-plate-empty" }, h("p", { class: "den-role", text: role }), h("p", { class: "muted", text: "Nobody yet." }));
  return h("a", { class: `den-plate lvl-${person.level}`, href: `/users#${person.user_id}` },
    h("p", { class: "den-role", text: role }),
    h("p", { class: "den-who", text: person.name }),
    h("p", { class: "den-detail", text: detail(person) }),
    person.opinion ? h("p", { class: "den-opinion", text: `“${person.opinion}”` }) : null);
}

function pack(p) {
  return h("section", { class: "den-section" }, h("h2", { text: "The pack" }),
    h("div", { class: "den-plates" },
      plate("Favourite", p.favourite, (x) => `Feeling ${x.feeling > 0 ? "+" : ""}${x.feeling}, ${x.level}`),
      plate("Most trusted", p.highest, (x) => `Trust ${x.trust}, ${x.level}`),
      plate("Least trusted", p.lowest, (x) => `Trust ${x.trust}, ${x.level}`)));
}

function trustBar(mean) {
  const marker = mean === null ? null : h("span", { class: "den-marker", style: `left: ${Math.min(100, mean)}%`, title: `Average trust ${mean}` });
  return h("div", { class: "den-trust" },
    h("div", { class: "den-bar" }, ...LEVELS.map(([name, low, high]) => h("span", { class: `seg lvl-${name}`, style: `flex: ${Math.min(high, 100) - low}`, title: `${name}: ${low} to ${Math.min(high, 100) - 1}` })), marker),
    h("div", { class: "den-bar-labels" }, ...LEVELS.map(([name, low, high]) => h("span", { style: `flex: ${Math.min(high, 100) - low}`, text: name }))));
}

function numbers(d) {
  const c = d.chats, t = d.conversations, mean = d.pack.mean_trust;
  return h("section", { class: "den-section" }, h("h2", { text: "His numbers" }),
    h("dl", { class: "den-numbers" },
      h("div", {}, h("dt", { text: "Chats" }), h("dd", { text: fmt.num(c.total) }), h("p", { class: "muted", text: `${plural(c.groups, "group")} and ${plural(c.private, "private chat")}` })),
      h("div", {}, h("dt", { text: "Average conversation" }), h("dd", { text: t.mean_messages === null ? "—" : fmt.num(t.mean_messages, 1) }), h("p", { class: "muted", text: `messages, across ${plural(t.count, "conversation")}` })),
      h("div", { class: "den-wide" }, h("dt", { text: "Average trust" }), h("dd", { text: mean === null ? "—" : `${fmt.num(mean, 1)} (${levelOf(mean)})` }), trustBar(mean))));
}

function facts(d) {
  const f = d.facts, list = [];
  if (f.first_message_at) {
    const days = Math.max(1, Math.round((Date.now() - f.first_message_at) / 86400000));
    list.push(`He has been around for ${plural(days, "day")}, since ${new Date(f.first_message_at).toLocaleDateString([], { day: "numeric", month: "long" })}.`);
  }
  if (f.words_written) {
    const novel = f.words_written >= 2000 ? `, about ${Math.round((f.words_written / 40000) * 100)}% of a short novel` : "";
    list.push(`He has written ${plural(f.words_written, "word")} across ${plural(f.messages_out, "reply", "replies")}${novel}.`);
  }
  if (f.busiest_hour !== null) list.push(`The den is loudest around ${String(f.busiest_hour).padStart(2, "0")}:00.`);
  if (f.night_share) list.push(`${Math.round(f.night_share * 100)}% of messages arrive between midnight and 6am.`);
  if (f.chattiest) list.push(`${f.chattiest.name} talks to him the most, with ${plural(f.chattiest.messages, "message")}.`);
  if (d.conversations.longest > 1) list.push(`His longest conversation ran to ${plural(d.conversations.longest, "message")}.`);
  if (f.top_tool) list.push(`His go-to tool is ${f.top_tool.name.replaceAll("_", " ")}, used ${plural(f.top_tool.calls, "time")}.`);
  if (f.top_emoji) list.push(`His favourite emoji is ${f.top_emoji.emoji}, sent ${plural(f.top_emoji.count, "time")}.`);
  if (f.median_reply_ms) list.push(`He usually replies in about ${fmt.num(f.median_reply_ms / 1000, 0)} seconds.`);
  if (f.memories !== null && f.memories !== undefined) list.push(`He remembers ${plural(f.memories, "thing")} and has written ${plural(f.diary_entries, "diary entry", "diary entries")}.`);
  if (f.soul_entries) list.push(`${plural(f.soul_entries, "belief")} ${f.soul_entries === 1 ? "is" : "are"} part of who he is.`);
  return h("section", { class: "den-section" }, h("h2", { text: "Den facts" }),
    list.length ? h("ul", { class: "den-facts" }, ...list.map((text) => h("li", { text }))) : h("p", { class: "muted", text: "Facts appear once people start talking to him." }));
}

function renderWaiting() {
  const box = $("#den-waiting");
  clear(box).hidden = waiting.size === 0;
  if (!waiting.size) return;
  box.append(h("h2", { text: "Waiting for you" }));
  for (const [key, item] of waiting) {
    box.append(h("div", { class: "row" }, h("span", { class: `chip ${item.kind}`, text: item.label }),
      h("a", { class: "grow", href: `/chats/${item.chatId}`, text: item.text }),
      h("button", { class: "small", type: "button", text: "Dismiss", onclick: () => { waiting.delete(key); renderWaiting(); } })));
  }
}

async function load() {
  const d = await api.get("analytics/den", { tz: tzOffsetMinutes() }, { quiet: true });
  clear($("#den")).append(hero(d),
    h("div", { class: "den-main" }, pack(d.pack), numbers(d), facts(d),
      h("p", { class: "den-more" }, h("a", { href: "/analytics", text: "See the detailed numbers on the Analytics page" }))),
    board(d.board));
}

live.on("turn.failed", (t) => { waiting.set(`f${t.id}`, { kind: "bad", label: "reply failed", chatId: t.chat_id, text: `${t.error_type} in chat ${t.chat_id}` }); renderWaiting(); });
live.on("chat.needs_attention", (a) => { waiting.set(`m${a.chat_id}`, { kind: "warn", label: a.reason, chatId: a.chat_id, text: `Chat ${a.chat_id} is waiting for you to reply` }); renderWaiting(); });
live.on("chat.updated", (c) => { if (c.mode !== "manual") { waiting.delete(`m${c.id}`); renderWaiting(); } });

startTopbar();
live.focus(null);
load();
// New messages and finished replies change the bubble, today's tallies and the boards.
autoRefresh(load, { events: ["message.created", "turn.completed"], every: 30000, delay: 2000 });
