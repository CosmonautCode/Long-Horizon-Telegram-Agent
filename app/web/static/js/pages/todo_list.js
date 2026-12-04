// A to-do list editor: add, edit, tick, reorder (up/down), delete. Used for the global list
// (Prompts page) and each chat's list (chat drawer). Open items go into the system prompt.

import { api } from "../core/api.js";
import { clear, fmt, h } from "../core/dom.js";
import { toast } from "../core/ui.js";

export async function todoList(scope, chatId) {
  const box = h("div", { class: "grid" });
  const input = h("input", { class: "grow", maxlength: 300, placeholder: scope === "global" ? "Something to do in every chat" : "Something to do in this chat" });

  async function load() {
    const items = await api.get("todos", { scope, chat_id: chatId ?? "" });
    const open = items.filter((i) => i.status === "open");
    const move = async (index, delta) => {
      const ids = open.map((i) => i.id);
      const [moved] = ids.splice(index, 1);
      ids.splice(Math.max(0, Math.min(ids.length, index + delta)), 0, moved);
      await api.put("todos/order", { ids });
      load();
    };
    const row = (item, index) => {
      const done = item.status === "done";
      const text = h("input", { class: "grow", value: item.text, maxlength: 300 });
      text.addEventListener("change", () => api.patch(`todos/${item.id}`, { text: text.value }).then(() => toast("Saved", "ok")));
      return h("div", { class: "row" },
        h("input", { type: "checkbox", checked: done, title: done ? "Reopen" : "Done",
          onchange: () => api.patch(`todos/${item.id}`, { status: done ? "open" : "done" }).then(load) }),
        done ? h("span", { class: "muted grow", text: `${item.text} (done ${fmt.ago(item.done_at)})` }) : text,
        done ? null : h("button", { class: "small", type: "button", text: "↑", title: "Move up", onclick: () => move(index, -1) }),
        done ? null : h("button", { class: "small", type: "button", text: "↓", title: "Move down", onclick: () => move(index, 1) }),
        h("button", { class: "small danger", type: "button", text: "Delete", onclick: () => api.del(`todos/${item.id}`).then(load) }));
    };
    clear(box).append(
      open.length ? h("div", { class: "grid" }, ...open.map(row)) : h("p", { class: "muted", text: "Nothing to do." }),
      ...items.filter((i) => i.status === "done").slice(0, 10).map((i) => row(i, -1)));
  }

  const add = async () => {
    if (!input.value.trim()) return;
    await api.post("todos", { scope, chat_id: chatId ?? null, text: input.value });
    input.value = ""; load();
  };
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") add(); });
  await load();
  return h("div", { class: "grid" },
    h("p", { class: "muted", text: "Open items go at the end of Yeena's system prompt. He works them in when it fits and doesn't read the list out." }),
    h("div", { class: "row" }, input, h("button", { class: "primary", type: "button", text: "Add", onclick: add })), box);
}
