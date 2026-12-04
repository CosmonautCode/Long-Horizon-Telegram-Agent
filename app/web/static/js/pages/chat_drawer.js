// Chat drawer: Control (modes, pause, stop now, leave, clear context) and Data tabs.

import { api } from "../core/api.js";
import { $, clear, fmt, h } from "../core/dom.js";
import { confirmAction, tabs, toast } from "../core/ui.js";
import { renderInfoTab, renderInsightsTab } from "./chat_info_tab.js";
import { renderOutboxTab } from "./chat_outbox_tab.js";
import { renderPromptTab } from "./chat_prompt_tab.js";
import { renderTodoTab } from "./chat_todo_tab.js";

const PAUSES = [["1 hour", 3600e3], ["8 hours", 8 * 3600e3], ["24 hours", 24 * 3600e3], ["until resumed", null]];

function controlTab(detail, refresh) {
  const chat = detail.chat;
  const setMode = async (mode, pausedUntil = null) => {
    await api.post(`chats/${chat.id}/mode`, { mode, paused_until: pausedUntil });
    refresh();
  };
  const modes = h("div", { class: "mode-buttons" }, ...["active", "manual", "paused"].map((mode) =>
    h("button", { class: chat.mode === mode ? "active" : "", type: "button", text: mode, onclick: () => setMode(mode) })));
  const pauses = h("div", { class: "row" }, h("span", { class: "muted", text: "Pause for" }), ...PAUSES.map(([label, ms]) =>
    h("button", { class: "small", type: "button", text: label, onclick: () => setMode("paused", ms ? Date.now() + ms : null) })));
  const stop = h("button", { class: "danger", id: "stop-now", type: "button", text: "Stop now", onclick: async () => {
    const result = await api.post(`chats/${chat.id}/stop`);
    toast(`Stopped. ${result.cancelled_turns.length} running reply cancelled. Chat paused.`, "bad");
    refresh();
  } });
  const clearContext = h("button", { type: "button", text: "Clear model context", onclick: async () => {
    if (await confirmAction({ title: "Clear the model's memory of this chat?", body: "History stays visible. The next reply starts fresh." })) {
      await api.post(`chats/${chat.id}/context/clear`);
      toast("Context cleared", "ok");
    }
  } });
  const leave = chat.type !== "private" ? h("button", { class: "danger", type: "button", text: "Stop and leave group", onclick: async () => {
    const confirm = chat.title || String(chat.id);
    if (!(await confirmAction({ title: "Leave this group?", body: "The bot leaves the group. It must be added again to return.", danger: true, requireText: confirm }))) return;
    const goodbye = prompt("Optional goodbye message (leave empty for none):", "") || null;
    await api.post(`chats/${chat.id}/leave`, { confirm, goodbye });
    refresh();
  } }) : null;
  const active = detail.active_turns.length
    ? h("p", { class: "chip accent", text: `${detail.active_turns.length} reply being written` }) : null;
  const until = chat.mode === "paused" && chat.paused_until ? h("p", { class: "muted", text: `Paused until ${new Date(chat.paused_until).toLocaleString()}` }) : null;
  return [
    h("section", {}, h("h2", { text: "Bot mode" }), modes, until,
      h("p", { class: "muted", text: "manual: messages are stored and wait for you; the bot never answers by itself." })),
    h("section", {}, pauses),
    h("section", { class: "row" }, stop, clearContext, leave, active),
    scheduledSection(detail),
  ];
}

function scheduledSection(detail) {
  const pending = detail.scheduled.filter((s) => s.status === "pending");
  if (!pending.length) return null;
  return h("section", {}, h("h2", { text: "Scheduled" }), ...pending.map((s) => h("div", { class: "row" },
    h("span", { class: "grow", text: `${new Date(s.send_at).toLocaleString()}: ${s.text.slice(0, 60)}` }),
    h("button", { class: "small danger", type: "button", text: "Cancel", onclick: () => api.del(`scheduled/${s.id}`).then(() => toast("Cancelled")) }))));
}

function dataTab(detail, refresh) {
  const chat = detail.chat;
  const exportLink = (format) => h("a", { class: "btn", href: api.url(`chats/${chat.id}/export`, { format }).toString(), text: format.toUpperCase() });
  const archive = h("button", { type: "button", text: chat.archived_at ? "Unarchive" : "Archive", onclick: async () => {
    await api.patch(`chats/${chat.id}`, { archived: !chat.archived_at });
    refresh();
  } });
  const remove = h("button", { class: "danger", type: "button", text: "Delete history…", onclick: async () => {
    const confirm = chat.title || String(chat.id);
    if (!(await confirmAction({ title: "Delete every message and reply of this chat?", body: "This cannot be undone.", danger: true, requireText: confirm }))) return;
    const result = await api.post(`chats/${chat.id}/delete-history`, { confirm });
    toast(`Deleted ${result.deleted_messages} messages`, "bad");
    window.dispatchEvent(new CustomEvent("chat:reload", { detail: chat.id })); // no page reload
  } });
  const removeChat = chat.left_at ? h("section", {},
    h("h2", { text: "Remove this chat" }),
    h("p", { class: "muted", text: `Yeena left this chat ${fmt.ago(chat.left_at)}. Removing it deletes the chat and everything in it: messages, replies, diary entries and to-do items. This cannot be undone.` }),
    h("button", { class: "danger", type: "button", text: "Remove chat…", onclick: async () => {
      const confirm = chat.title || String(chat.id);
      if (!(await confirmAction({ title: "Remove this chat for good?", body: "The chat and all its data are deleted. This cannot be undone.", danger: true, requireText: confirm }))) return;
      const result = await api.post(`chats/${chat.id}/remove`, { confirm });
      toast(`Removed the chat and ${result.deleted_messages} messages`, "bad");
      location.href = "/chats";
    } })) : null;
  return [
    h("section", {}, h("h2", { text: "Export" }), h("div", { class: "row" }, exportLink("json"), exportLink("md"), exportLink("csv"))),
    h("section", { class: "row" }, archive, remove),
    removeChat,
  ];
}

export function renderDrawer(detail, tags, refresh) {
  const body = clear($("#drawer-body"));
  const panel = h("div");
  body.append(panel);
  const render = { Control: () => controlTab(detail, refresh), Prompt: () => renderPromptTab(detail, refresh),
    Info: () => renderInfoTab(detail, tags, refresh), "To-do": () => renderTodoTab(detail), Outbox: () => renderOutboxTab(detail, refresh), Insights: () => renderInsightsTab(detail), Data: () => dataTab(detail, refresh) };
  const current = body.dataset.tab || "Control";
  tabs(body, Object.keys(render), (name) => {
    body.dataset.tab = name;
    clear(panel);
    const content = render[name]();
    if (content instanceof Promise) content.then((nodes) => panel.append(...[nodes].flat().filter(Boolean)));
    else panel.append(...[content].flat().filter(Boolean));
  }, current);
}
