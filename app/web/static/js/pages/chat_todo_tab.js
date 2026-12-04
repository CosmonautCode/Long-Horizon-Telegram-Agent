// To-do tab of the chat drawer: this chat's list (layer 9 of the system prompt).

import { h } from "../core/dom.js";
import { todoList } from "./todo_list.js";

export async function renderTodoTab(detail) {
  return [h("section", {}, h("h2", { text: "To-do for this chat" }), await todoList("chat", detail.chat.id))];
}
