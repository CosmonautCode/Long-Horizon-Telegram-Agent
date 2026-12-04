// DOM helpers. All text goes in through textContent: message text from Telegram is untrusted.

export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") el.className = value;
    else if (key === "text") el.textContent = value;
    else if (key === "dataset") Object.assign(el.dataset, value);
    else if (key.startsWith("on") && typeof value === "function") el.addEventListener(key.slice(2), value);
    else if (value === true) el.setAttribute(key, "");
    else el.setAttribute(key, String(value));
  }
  append(el, children);
  return el;
}

export function append(el, children) {
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}

export function clear(el) {
  while (el.firstChild) el.removeChild(el.firstChild);
  return el;
}

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

export function boot() {
  const node = document.getElementById("boot");
  try { return node ? JSON.parse(node.textContent) : {}; } catch { return {}; }
}

/** Render text where `[[` and `]]` mark search hits, as text nodes only. */
export function highlighted(text) {
  const span = h("span");
  const parts = String(text).split(/(\[\[|\]\])/);
  let marked = false;
  for (const part of parts) {
    if (part === "[[") { marked = true; continue; }
    if (part === "]]") { marked = false; continue; }
    span.append(marked ? h("mark", { text: part }) : document.createTextNode(part));
  }
  return span;
}

export const fmt = {
  time(ms) { return ms ? new Date(ms).toLocaleString() : "—"; },
  clock(ms) { return ms ? new Date(ms).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : ""; },
  day(ms) { return new Date(ms).toLocaleDateString([], { weekday: "short", day: "numeric", month: "short" }); },
  ago(ms) {
    if (!ms) return "never";
    const s = Math.round((Date.now() - ms) / 1000);
    if (s < 60) return `${s}s ago`;
    if (s < 3600) return `${Math.round(s / 60)}m ago`;
    if (s < 86400) return `${Math.round(s / 3600)}h ago`;
    return `${Math.round(s / 86400)}d ago`;
  },
  ms(v) { return v === null || v === undefined ? "—" : v >= 1000 ? `${(v / 1000).toFixed(1)}s` : `${Math.round(v)}ms`; },
  num(v, digits = 0) { return v === null || v === undefined ? "—" : Number(v).toLocaleString(undefined, { maximumFractionDigits: digits }); },
  pct(v) { return v === null || v === undefined ? "—" : `${(v * 100).toFixed(1)}%`; },
  bytes(v) { return v > 1e6 ? `${(v / 1e6).toFixed(1)} MB` : `${Math.round(v / 1e3)} kB`; },
};

export function initials(title) {
  const words = String(title || "?").trim().split(/\s+/);
  return (words[0][0] + (words[1] ? words[1][0] : "")).toUpperCase();
}

export function tzOffsetMinutes() { return -new Date().getTimezoneOffset(); }
