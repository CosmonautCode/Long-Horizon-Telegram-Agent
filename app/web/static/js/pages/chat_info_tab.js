// Info tab (stats, participants, tags, notes, profile sharing) and Insights tab (AI summary).

import { api } from "../core/api.js";
import { fmt, h } from "../core/dom.js";
import { toast } from "../core/ui.js";

function stat(label, value) { return [h("dt", { text: label }), h("dd", { text: value })]; }

export function renderInfoTab(detail, tags, refresh) {
  const { chat, stats, participants } = detail;
  const kv = h("dl", { class: "kv" },
    stat("Chat id", String(chat.id)), stat("Type", chat.type), stat("First seen", fmt.time(chat.first_seen_at)),
    stat("Messages in / out", `${stats.inbound} / ${stats.outbound}`), stat("Answered", fmt.pct(stats.answered_ratio)),
    stat("Ignored", fmt.num(stats.ignored)), stat("Failed replies", fmt.num(stats.failed_turns)),
    stat("Reply time p50 / p95", `${fmt.ms(stats.latency_p50_ms)} / ${fmt.ms(stats.latency_p95_ms)}`),
    stat("Tokens in / out", `${fmt.num(stats.prompt_tokens)} / ${fmt.num(stats.completion_tokens)}`),
    stat("Context window", `#${chat.context_epoch}`));

  const tagBoxes = tags.map((t) => {
    const box = h("input", { type: "checkbox", checked: detail.tag_ids.includes(t.id) });
    box.addEventListener("change", async () => {
      const ids = tags.filter((_, i) => tagInputs[i].checked).map((tg) => tg.id);
      await api.put(`chats/${chat.id}/tags`, { tag_ids: ids });
    });
    return box;
  });
  const tagInputs = tagBoxes;
  const newTag = h("input", { placeholder: "new tag" });
  const addTag = h("button", { class: "small", type: "button", text: "Add", onclick: async () => {
    if (!newTag.value.trim()) return;
    await api.post("tags", { name: newTag.value.trim() });
    window.dispatchEvent(new CustomEvent("chat:reload", { detail: chat.id })); // no page reload
  } });

  const notes = h("textarea", { placeholder: "Private operator notes" });
  notes.value = chat.notes || "";
  const share = h("input", { type: "checkbox", checked: chat.share_profile });
  share.addEventListener("change", async () => { await api.patch(`chats/${chat.id}`, { share_profile: share.checked }); refresh(); });

  return [
    h("section", {}, h("h2", { text: "Statistics" }), kv),
    participants.length ? h("section", {}, h("h2", { text: "Participants" }), ...participants.map((p) => h("div", { class: "row" },
      h("a", { class: "grow", href: `/users#${p.id}`, text: [p.first_name, p.last_name].filter(Boolean).join(" ") || `@${p.username}` || p.id }),
      p.access === "blocked" ? h("span", { class: "chip bad", text: "blocked" }) : null,
      h("span", { class: "muted", text: `${p.messages} msgs` })))) : null,
    h("section", {}, h("h2", { text: "Tags" }), h("div", { class: "row" }, ...tags.map((t, i) => h("label", {}, tagBoxes[i], ` ${t.name}`))),
      h("div", { class: "row" }, newTag, addTag)),
    h("section", {}, h("h2", { text: "Notes" }), notes,
      h("button", { class: "small", type: "button", text: "Save notes", onclick: () => api.patch(`chats/${chat.id}`, { notes: notes.value }).then(() => toast("Saved", "ok")) })),
    h("section", {}, h("label", {}, share, " Share the sender's name, @username and bio with the model")),
  ];
}

function summaryCard(s) {
  const topics = JSON.parse(s.topics_json || "[]");
  return h("div", { class: "card" },
    h("div", { class: "muted", text: `${fmt.time(s.created_at)} · ${s.message_count} messages · sentiment ${s.sentiment ?? "—"}` }),
    h("p", { text: s.summary }),
    h("div", { class: "row" }, ...topics.map((t) => h("span", { class: "chip", text: t }))));
}

export async function renderInsightsTab(detail) {
  const box = h("div", { class: "grid" });
  const summarize = h("button", { class: "primary", type: "button", text: "Summarize with AI", onclick: async () => {
    summarize.disabled = true;
    try { box.prepend(summaryCard(await api.post(`chats/${detail.chat.id}/summary`))); }
    finally { summarize.disabled = false; }
  } });
  box.append(...detail.summaries.map(summaryCard));
  return [h("section", {}, summarize, h("p", { class: "muted", text: "Summaries use the model only when no reply is waiting for it." })), box];
}
