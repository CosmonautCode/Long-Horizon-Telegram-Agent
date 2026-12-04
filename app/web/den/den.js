// Yeena's den, as a Telegram Mini App. Read-only: it shows safe numbers and how Yeena sees
// the person who opened it. Telegram's signed initData goes to the server, which checks it.
// Refreshes every 30 s while open; the new view is built first and swapped in (no flash).

import { hyenaPortrait, savannaStrip } from "/static/den/den_art.js";

const tg = window.Telegram?.WebApp;
const root = document.getElementById("den");
const LEVELS = [["trusted", "Inner pack"], ["friend", "Friends"], ["acquaintance", "Getting to know"],
  ["stranger", "New faces"], ["wary", "Watched"], ["dangerous", "Turned away"]];
let last = "";

function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v; else if (k === "text") el.textContent = v; else el.setAttribute(k, String(v));
  }
  for (const c of children.flat()) if (c !== null && c !== undefined && c !== false) el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return el;
}

const num = (n) => (n === null || n === undefined ? "—" : Number(n).toLocaleString());
const plural = (n, one, many = `${one}s`) => `${num(n)} ${n === 1 ? one : many}`;

function mood(today) {
  if (!today.scored) return "quiet";
  const m = today.mood;
  return m >= 0.3 ? "sunny" : m >= 0.1 ? "cheerful" : m > -0.1 ? "calm" : m > -0.3 ? "grumpy" : "stormy";
}

function hero(d) {
  const name = d.bot.name || "Yeena";
  return h("header", { class: "den-hero" }, savannaStrip(),
    h("div", { class: "den-hero-body" },
      h("figure", { class: "den-frame" }, hyenaPortrait(`${name}, a pixel-art spotted hyena`)),
      h("div", { class: "den-id" }, h("h1", { class: "den-name", text: name }),
        d.bot.username ? h("p", { class: "den-handle", text: `@${d.bot.username}` }) : null,
        d.bot.creator ? h("p", { class: "den-made", text: `Made by ${d.bot.creator}` }) : null)));
}

function you(y) {
  const greet = y.creator ? `Hey ${y.name}. You made me.` : `Hey ${y.name}!`;
  const since = y.known_days ? `We've known each other ${plural(y.known_days, "day")}` : "We've only just met";
  const talk = y.messages ? `, and you've sent me ${plural(y.messages, "message")}.` : ".";
  return h("section", { class: "den-you", "aria-label": "You and Yeena" },
    h("div", { class: "den-bubble" },
      h("p", { class: "den-greet", text: greet }),
      h("p", { text: `${y.feeling} You're ${y.level}.` }),
      h("p", { class: "den-small", text: `${since}${talk}` })));
}

function tallies(d) {
  const tile = (value, label) => h("div", { class: "den-tally" }, h("strong", { text: value }), h("span", { text: label }));
  return h("div", { class: "den-tallies" },
    tile(num(d.today.messages), d.today.messages === 1 ? "message today" : "messages today"),
    tile(num(d.today.people), d.today.people === 1 ? "person today" : "people today"),
    tile(mood(d.today), "den mood"));
}

function section(title, ...body) { return h("section", { class: "den-section" }, h("h2", { text: title }), ...body); }

function hours(list) {
  const top = Math.max(1, ...list);
  const peak = list.indexOf(Math.max(...list));
  return section("When the den is awake",
    h("div", { class: "den-hours-bars", role: "img", "aria-label": `Messages by hour of day, busiest around ${peak}:00` },
      ...list.map((n, hr) => h("span", { class: hr === peak && n ? "peak" : "", style: `height:${Math.max(4, (n / top) * 100)}%`, title: `${hr}:00, ${plural(n, "message")}` }))),
    h("div", { class: "den-hours-axis" }, ...["00", "06", "12", "18", "24"].map((t) => h("span", { text: t }))),
    h("p", { class: "den-note", text: "Your local time." }));
}

function pack(d) {
  const rows = LEVELS.flatMap(([key, label]) => {
    const n = d.pack.levels[key] || 0;
    return [h("dt", { text: label }), h("dd", { "aria-hidden": "true" }, ...Array.from({ length: Math.min(n, 24) }, () => h("span", { class: `pip lvl-${key}` }))),
      h("dd", { class: "den-count", text: num(n) })];
  });
  return section("The pack", h("dl", { class: "den-levels" }, ...rows),
    h("p", { class: "den-note", text: `${plural(d.pack.people, "person", "people")} in all. Names stay in the den.` }));
}

function numbers(d) {
  const item = (label, value) => h("div", {}, h("dt", { text: label }), h("dd", { text: value }));
  return section("His numbers", h("dl", { class: "den-numbers" },
    item("Chats", num(d.chats.total)), item("Groups", num(d.chats.groups)),
    item("Conversations", num(d.conversations.count)),
    item("Average chat", d.conversations.mean_messages === null ? "—" : `${num(d.conversations.mean_messages)} msgs`)));
}

function facts(d) {
  const f = d.facts, list = [];
  if (f.first_message_at) list.push(`He's been around for ${plural(Math.max(1, Math.round((Date.now() - f.first_message_at) / 86400000)), "day")}.`);
  if (f.words_written) list.push(`He has written ${plural(f.words_written, "word")} across ${plural(f.messages_out, "reply", "replies")}.`);
  if (f.median_reply_ms) list.push(`He usually answers in about ${num(Math.round(f.median_reply_ms / 1000))} seconds.`);
  if (f.night_share) list.push(`${Math.round(f.night_share * 100)}% of messages arrive between midnight and 6am.`);
  if (f.top_emoji) list.push(`His favourite emoji is ${f.top_emoji.emoji}.`);
  if (f.top_tool) list.push(`His go-to trick is ${f.top_tool.name.replaceAll("_", " ")}.`);
  if (f.memories) list.push(`He remembers ${plural(f.memories, "thing")} and keeps a diary of ${plural(f.diary_entries, "entry", "entries")}.`);
  return list.length ? section("Den facts", h("ul", { class: "den-facts" }, ...list.map((t) => h("li", { text: t })))) : null;
}

function stop(title, text) {
  const art = hyenaPortrait("Yeena");
  root.replaceChildren(h("div", { class: "den-stop" }, art, h("h1", { text: title }), h("p", { text })));
  tg?.ready();
}

// ?demo shows made-up numbers, so the layout can be reviewed in a normal browser. It never
// asks the server for anything.
const DEMO = {
  bot: { name: "Yeena", username: "yeena_bot", creator: "your_name" },
  chats: { total: 7, groups: 2, private: 5 }, conversations: { count: 31, mean_messages: 18.4, longest: 96 },
  pack: { people: 7, mean_trust: 52.3, levels: { trusted: 1, friend: 2, acquaintance: 2, stranger: 1, wary: 0, dangerous: 1 } },
  today: { messages: 214, people: 5, mood: 0.18, scored: 40 },
  hours: [3, 1, 0, 0, 0, 0, 1, 4, 9, 12, 15, 18, 22, 19, 17, 21, 26, 31, 38, 44, 40, 29, 14, 7],
  facts: { first_message_at: Date.now() - 9 * 86400000, words_written: 48210, messages_out: 1630, median_reply_ms: 6200,
    night_share: 0.04, top_emoji: { emoji: "😂", count: 88 }, top_tool: { name: "search_memories", calls: 41 }, memories: 63, diary_entries: 12 },
  you: { name: "Alex", creator: false, known_days: 9, messages: 212, level: "a friend of mine", feeling: "I'm fond of you." },
};

async function load() {
  if (!tg?.initData && new URLSearchParams(location.search).has("demo")) { show(DEMO); return; }
  if (!tg?.initData) { stop("Open me in Telegram", "The den opens from Yeena's chat in Telegram: tap the menu button or send /den."); return; }
  let response;
  try {
    response = await fetch("/api/den", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ init_data: tg.initData, tz: -new Date().getTimezoneOffset() }) });
  } catch {
    if (!last) stop("The den is quiet", "Couldn't reach the den. Try again in a moment.");
    return;
  }
  const d = await response.json().catch(() => ({}));
  if (!response.ok) { stop(response.status === 403 ? "Not today" : "Open me again", d.detail || "Something went wrong."); return; }
  show(d);
}

function show(d) {
  const text = JSON.stringify(d);
  if (text === last) return;
  last = text;
  const next = [hero(d), you(d.you), tallies(d), hours(d.hours), pack(d), numbers(d), facts(d),
    h("p", { class: "den-foot", text: "Updates by itself while open." })].filter(Boolean);
  root.replaceChildren(...next);
  tg?.ready();
}

if (tg) {
  document.documentElement.classList.add("tg");
  tg.expand();
  if (tg.isVersionAtLeast?.("6.1")) { tg.setHeaderColor("#f4cb7e"); tg.setBackgroundColor("bg_color"); }
  tg.onEvent?.("activated", safeLoad);
}

function safeLoad() {
  return load().catch((err) => {
    window.denBoot?.report("error", `load: ${err?.message || err}`);
    if (!last) stop("The den hit a snag", "It has been reported. Close it and open it again.");
  });
}

safeLoad();
setInterval(() => { if (!document.hidden) safeLoad(); }, 30000);
