// Top bar: provider/Telegram state, replies in progress, and the global kill switch.

import { api } from "./api.js";
import { $ } from "./dom.js";
import { live } from "./live.js";
import { confirmAction, toast } from "./ui.js";

const GOOD = { ready: "ok", polling: "ok" };
let paused = false;

function chip(el, label, state) {
  if (!el) return;
  el.textContent = `${label} ${state}`;
  el.className = `chip ${GOOD[state] || (state === "unknown" || state === "starting" ? "warn" : "bad")}`;
}

function render(health) {
  const byName = Object.fromEntries(health.components.map((c) => [c.name, c]));
  chip($("#st-model"), "model", byName.model?.state || "?");
  chip($("#st-telegram"), "telegram", byName.telegram?.state || "?");
  const turns = $("#st-turns");
  if (turns) {
    turns.textContent = `${health.active_turns.length} replying · ${health.limiter.in_use}/${health.limiter.capacity} slots`;
    turns.className = `chip ${health.active_turns.length ? "accent" : ""}`;
  }
  setPaused(health.bot_paused);
}

function setPaused(value) {
  paused = value;
  const button = $("#kill-switch");
  if (button) {
    button.textContent = paused ? "Resume bot" : "Pause bot";
    button.classList.toggle("on", paused);
  }
  const banner = $("#paused-banner");
  if (banner) banner.hidden = !paused;
}

async function refresh() {
  try { render(await api.get("system/health", null, { quiet: true })); } catch { /* shown by the dot */ }
}

async function toggle() {
  const next = !paused;
  if (next) {
    const ok = await confirmAction({
      title: "Pause the bot everywhere?",
      body: "Every running reply is cancelled. Messages are still stored, but none are answered until you resume.",
      confirmLabel: "Pause bot", danger: true,
    });
    if (!ok) return;
  }
  const state = await api.put("system/kill-switch", { paused: next });
  setPaused(state.bot_paused);
  toast(next ? "Bot paused" : "Bot resumed", next ? "bad" : "ok");
}

export function startTopbar() {
  $("#kill-switch")?.addEventListener("click", toggle);
  live.on("system.status", (data) => { if ("bot_paused" in data) setPaused(data.bot_paused); });
  for (const name of ["turn.queued", "turn.completed", "turn.failed", "turn.cancelled"]) live.on(name, refresh);
  refresh();
  setInterval(refresh, 10000);
}
