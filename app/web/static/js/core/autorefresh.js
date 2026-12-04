// Keep a page up to date without reloading it.
//
// autoRefresh(load, { events, every, guard }) runs `load` again:
// - shortly after any of the named live events (several in a row cause one refresh),
// - every `every` ms while the tab is visible,
// - when the tab becomes visible again.
// It never refreshes while you are typing in a field (or while `guard()` returns true), and
// tries again once you leave the field. `load` should build the new content first and then
// swap it in, so nothing flashes; `changed(key, data)` lets it skip a redraw when the data is
// the same as last time.

import { live } from "./live.js";

const last = new Map();

/** True when `data` differs from what was last seen under `key` (and remembers it). */
export function changed(key, data) {
  const text = JSON.stringify(data);
  if (last.get(key) === text) return false;
  last.set(key, text);
  return true;
}

/** Forget the stored copy, so the next `changed(key, …)` is true (after a filter change). */
export function forget(key) { last.delete(key); }

function typing() {
  const el = document.activeElement;
  if (!el || el === document.body) return false;
  if (el.isContentEditable) return true;
  if (el.tagName === "TEXTAREA" || el.tagName === "SELECT") return true;
  return el.tagName === "INPUT" && !["checkbox", "radio", "button", "submit", "range"].includes(el.type);
}

export function autoRefresh(load, { events = [], every = 30000, delay = 800, guard = () => false } = {}) {
  let timer = null;
  let running = false;
  let again = false;

  async function run() {
    timer = null;
    if (document.hidden) { again = true; return; }
    if (typing() || guard()) { soon(4000); return; }
    if (running) { again = true; return; }
    running = true;
    try { await load(); } catch { /* the API helper already showed the error */ } finally {
      running = false;
      if (again) { again = false; soon(); }
    }
  }

  function soon(wait = delay) {
    if (timer === null) timer = setTimeout(run, wait);
  }

  for (const name of events) live.on(name, () => soon());
  const interval = every ? setInterval(() => soon(0), every) : null;
  document.addEventListener("visibilitychange", () => { if (!document.hidden && again) { again = false; soon(0); } });
  document.addEventListener("focusout", () => { if (timer === null && again) soon(); });
  live.start();
  return { now: () => soon(0), stop: () => { if (interval) clearInterval(interval); } };
}
