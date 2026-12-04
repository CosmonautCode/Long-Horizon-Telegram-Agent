// One EventSource per tab. Pages subscribe to named events; topics narrow the stream.
// The browser resends Last-Event-ID on reconnect, so the server replays missed events.

const EVENTS = [
  "message.created", "message.updated", "message.feedback", "chat.removed", "turn.queued", "turn.started", "turn.completed",
  "turn.failed", "turn.cancelled", "turn.reasoning.delta", "turn.text.delta", "chat.updated",
  "chat.needs_attention", "prompt.changed", "system.status", "outbox.changed", "resync",
];

const listeners = new Map();
let source = null;
let topics = new Set(["system"]);
let wantsAll = true;

function dot(state) {
  const el = document.getElementById("live-dot");
  if (el) el.className = `live-dot ${state}`;
}

function connect() {
  if (source) source.close();
  const url = new URL("/api/v1/events", window.location.origin);
  if (!wantsAll) url.searchParams.set("topics", [...topics].join(","));
  source = new EventSource(url);
  source.onopen = () => dot("on");
  source.onerror = () => dot("off");
  for (const name of EVENTS) {
    source.addEventListener(name, (event) => {
      let data = {};
      try { data = JSON.parse(event.data); } catch { /* keep {} */ }
      for (const fn of listeners.get(name) || []) fn(data);
      for (const fn of listeners.get("*") || []) fn(name, data);
    });
  }
}

export const live = {
  /** Subscribe to one event name, or "*" for all. Returns an unsubscribe function. */
  on(name, fn) {
    if (!listeners.has(name)) listeners.set(name, new Set());
    listeners.get(name).add(fn);
    return () => listeners.get(name).delete(fn);
  },
  /** Receive only these topics (plus "system"). `null` means every event. */
  focus(list) {
    wantsAll = list === null;
    topics = new Set(["system", "chats", ...(list || [])]);
    connect();
  },
  start() { if (!source) connect(); },
};
