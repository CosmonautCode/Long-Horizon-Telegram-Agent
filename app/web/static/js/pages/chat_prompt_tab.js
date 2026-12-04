// Prompt tab: per-chat system prompt (append/replace, versions), nudge, sampling override, preview.

import { api } from "../core/api.js";
import { h } from "../core/dom.js";
import { toast } from "../core/ui.js";

async function versionsList(chatId, onUse) {
  const versions = await api.get(`chats/${chatId}/prompt`);
  if (!versions.length) return h("p", { class: "muted", text: "No chat prompt versions yet." });
  return h("div", {}, ...versions.map((v) => h("div", { class: "row" },
    h("span", { class: `chip ${v.active ? "ok" : ""}`, text: `v${v.id} · ${v.mode}${v.active ? " · active" : ""}` }),
    h("span", { class: "muted grow", text: `${v.turns} replies · ${new Date(v.created_at).toLocaleDateString()}` }),
    h("button", { class: "small", type: "button", text: "Load", onclick: () => onUse(v) }))));
}

export async function renderPromptTab(detail, refresh) {
  const chat = detail.chat;
  const current = detail.chat.chat_prompt_id
    ? (await api.get(`chats/${chat.id}/prompt`)).find((v) => v.active) : null;
  const mode = h("select", {}, h("option", { value: "append", text: "append to the persona" }), h("option", { value: "replace", text: "replace the persona" }));
  mode.value = current?.mode || "append";
  const text = h("textarea", { class: "code", placeholder: "Extra instructions for this chat. Variables: {chat_title} {chat_type} {today}" });
  text.value = current?.text || "";
  const save = h("button", { class: "primary", type: "button", text: "Save as new version", onclick: async () => {
    if (!text.value.trim()) { toast("Write a prompt first", "bad"); return; }
    await api.put(`chats/${chat.id}/prompt`, { mode: mode.value, text: text.value });
    toast("Chat prompt saved and active", "ok");
    refresh();
  } });
  const remove = h("button", { type: "button", text: "Use the persona only", onclick: async () => {
    await api.del(`chats/${chat.id}/prompt`);
    refresh();
  } });

  const nudge = h("textarea", { placeholder: "One-time instruction for the next reply only, e.g. 'Ask how the interview went.'" });
  nudge.value = chat.nudge_text || "";
  const saveNudge = h("button", { type: "button", text: chat.nudge_text ? "Update nudge" : "Set nudge", onclick: async () => {
    await api.put(`chats/${chat.id}/nudge`, { text: nudge.value });
    toast(nudge.value.trim() ? "Nudge set for the next reply" : "Nudge cleared", "ok");
    refresh();
  } });

  const sampling = await api.get("prompts/sampling");
  const override = h("select", {}, h("option", { value: "", text: "global (active) sampling" }),
    ...sampling.map((s) => h("option", { value: s.id, text: `v${s.id} ${s.label || ""} · t=${s.sampling.temperature} · thinking ${s.sampling.enable_thinking ? "on" : "off"}` })));
  override.value = chat.sampling_version_id ?? "";
  override.addEventListener("change", async () => {
    await api.put(`chats/${chat.id}/sampling`, { sampling_version_id: override.value ? Number(override.value) : null });
    toast("Sampling override saved", "ok");
  });

  const preview = h("pre", { class: "pre", text: "…" });
  const loadPreview = async () => {
    const p = await api.get(`chats/${chat.id}/preview`);
    preview.textContent = `${p.text}\n\n— ${p.chars} chars ≈ ${p.estimated_tokens} tokens · persona v${p.persona_version_id} · sampling v${p.sampling_version_id}`;
  };
  loadPreview();

  return [
    h("section", {}, h("h2", { text: "Chat system prompt" }), mode, text, h("div", { class: "row" }, save, remove),
      h("details", {}, h("summary", { text: "Versions" }), await versionsList(chat.id, (v) => { mode.value = v.mode; text.value = v.text; }))),
    h("section", {}, h("h2", { text: "Nudge (next reply only)" }), nudge, saveNudge),
    h("section", {}, h("h2", { text: "Sampling for this chat" }), override),
    h("section", {}, h("h2", {}, "What the model is told ", h("button", { class: "small", type: "button", text: "Refresh", onclick: loadPreview }), " ", h("a", { href: `/composer#chat=${chat.id}`, text: "Open in Prompt composer" })), preview),
  ];
}
