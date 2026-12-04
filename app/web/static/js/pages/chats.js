// Chats screen entry: chat list with filters and live reordering, selection, keyboard.

import { api } from "../core/api.js";
import { $, boot, clear, fmt, h, initials } from "../core/dom.js";
import { live } from "../core/live.js";
import { startTopbar } from "../core/topbar.js";
import { renderComposer } from "./chat_composer.js";
import { renderDrawer } from "./chat_drawer.js";
import { openInspector } from "./chat_inspector.js";
import { openTranscript } from "./chat_transcript.js";

const state = { chats: [], selected: null, tags: [] };

function filters() {
  return {
    q: $("#chat-q").value.trim(), type: $("#f-type").value, mode: $("#f-mode").value,
    tag_id: $("#f-tag").value, unread: $("#f-unread").checked || "", has_prompt: $("#f-prompt").checked || "",
    archived: $("#f-archived").value, limit: 200,
  };
}

function modeChip(chat) {
  if (chat.left_at) return h("span", { class: "chip bad", text: "left", title: "Yeena left this chat. Open it to remove it." });
  if (chat.mode === "active") return null;
  const kind = { paused: "warn", manual: "info", stopped: "bad" }[chat.mode];
  return h("span", { class: `chip ${kind}`, text: chat.mode });
}

function row(chat) {
  const tagNames = chat.tag_ids.map((id) => state.tags.find((t) => t.id === id)?.name).filter(Boolean);
  return h("div", { class: `chat-row ${chat.id === state.selected ? "selected" : ""}`, dataset: { id: chat.id }, onclick: () => select(chat.id) },
    h("div", { class: "avatar", text: initials(chat.title) }),
    h("div", { class: "grow" },
      h("div", { class: "chat-title", text: chat.title || `Chat ${chat.id}` }),
      h("div", { class: "chat-preview" },
        `${chat.type} · ${fmt.ago(chat.last_message_at)}`,
        chat.chat_prompt_id ? " · custom prompt" : "", tagNames.length ? ` · ${tagNames.join(", ")}` : "")),
    h("div", { class: "row" }, chat.replying ? h("span", { class: "chip accent", text: "…" }) : null, modeChip(chat),
      chat.unread_count ? h("span", { class: "unread", text: chat.unread_count }) : null));
}

function renderList() {
  const box = clear($("#chat-list"));
  if (!state.chats.length) { box.append(h("p", { class: "empty", text: "No chats match." })); return; }
  box.append(...state.chats.map(row));
}

async function loadList() {
  const page = await api.get("chats", filters());
  state.chats = page.items;
  renderList();
}

async function loadTags() {
  state.tags = await api.get("tags");
  const select = $("#f-tag");
  select.append(...state.tags.map((t) => h("option", { value: t.id, text: t.name })));
}

export async function refreshSelected() {
  if (state.selected === null) return;
  const detail = await api.get(`chats/${state.selected}`);
  const chat = detail.chat;
  $("#chat-title").textContent = chat.title || `Chat ${chat.id}`;
  clear($("#chat-badges")).append(h("span", { class: "chip", text: chat.type }), modeChip(chat),
    chat.chat_prompt_id ? h("span", { class: "chip info", text: "custom prompt" }) : null,
    chat.nudge_text ? h("span", { class: "chip warn", text: "nudge waiting" }) : null);
  renderDrawer(detail, state.tags, refreshSelected);
  renderComposer(chat);
}

async function select(chatId) {
  state.selected = chatId;
  history.replaceState(null, "", `/chats/${chatId}`);
  renderList();
  $("#drawer").hidden = false;
  live.focus([`chat:${chatId}`, "system"]);
  await openTranscript(chatId, { onInspect: openInspector });
  await refreshSelected();
  await api.post(`chats/${chatId}/read`, {}, { quiet: true });
}

function move(step) {
  const index = state.chats.findIndex((c) => c.id === state.selected);
  const next = state.chats[Math.max(0, Math.min(state.chats.length - 1, index + step))];
  if (next) select(next.id);
}

function wire() {
  let timer;
  for (const id of ["#chat-q", "#f-type", "#f-mode", "#f-tag", "#f-unread", "#f-prompt", "#f-archived"]) {
    $(id).addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(loadList, 250); });
  }
  live.on("chat.updated", (chat) => {
    const index = state.chats.findIndex((c) => c.id === chat.id);
    if (index >= 0) state.chats[index] = { ...state.chats[index], ...chat };
    else state.chats.unshift({ tag_ids: [], ...chat });
    state.chats.sort((a, b) => (b.last_message_at || 0) - (a.last_message_at || 0));
    renderList();
    // Redraw the open chat's drawer, but not under someone typing in it.
    if (chat.id === state.selected && !$("#drawer").contains(document.activeElement)) refreshSelected();
  });
  window.addEventListener("chat:reload", async (event) => {
    await loadTags();
    await loadList();
    await select(event.detail);
  });
  document.addEventListener("keydown", (event) => {
    if (["INPUT", "TEXTAREA", "SELECT"].includes(event.target.tagName)) return;
    if (event.key === "j") move(1);
    if (event.key === "k") move(-1);
    if (event.key === "/") { event.preventDefault(); $("#chat-q").focus(); }
    if (event.key === "e") { event.preventDefault(); $("#composer textarea")?.focus(); }
    if (event.key === "s") $("#stop-now")?.click();
  });
}

startTopbar();
live.focus(null);
wire();
await loadTags();
await loadList();
const initial = boot();
if (initial.chat_id !== undefined) await select(initial.chat_id);
if (initial.turn_id !== undefined) openInspector(initial.turn_id);
setInterval(loadList, 30000);
