// Knowledge graph side panel and table: details of a person or a link, and link editing.

import { api } from "../core/api.js";
import { fmt, h } from "../core/dom.js";
import { confirmAction, toast } from "../core/ui.js";

export const KINDS = ["friend", "close_friend", "partner", "family", "sibling", "parent_child", "coworker", "classmate", "roommate", "rival", "ex", "knows"];
const words = (s) => String(s ?? "").replaceAll("_", " ");

function kindSelect(value) {
  const select = h("select", { "aria-label": "Kind of link" }, ...KINDS.map((k) => h("option", { value: k, text: words(k) })));
  select.value = value || "friend";
  return select;
}

function facts(rows) {
  return h("dl", { class: "graph-facts" }, ...rows.filter(([, v]) => v !== null && v !== undefined && v !== "").flatMap(([k, v]) => [h("dt", { text: k }), h("dd", { text: String(v) })]));
}

function linkEditor(edge, onChanged) {
  const kind = kindSelect(edge.relation);
  const reason = h("input", { type: "text", maxlength: 200, value: edge.reason || "", placeholder: "Reason (console only)", "aria-label": "Reason" });
  const save = async () => {
    await api.patch(`graph/links/${edge.id}`, { kind: kind.value, reason: reason.value || null });
    toast("Link saved", "ok");
    onChanged();
  };
  const remove = async () => {
    if (!(await confirmAction({ title: "Delete this link?", body: "Yeena will no longer know these two are connected.", danger: true, confirmLabel: "Delete" }))) return;
    await api.del(`graph/links/${edge.id}`);
    toast("Link deleted", "ok");
    onChanged();
  };
  return h("div", { class: "graph-edit" }, kind, reason,
    h("div", { class: "row" }, h("button", { class: "small primary", type: "button", text: "Save", onclick: save }),
      h("button", { class: "small danger", type: "button", text: "Delete", onclick: remove })));
}

function addLink(node, people, onChanged) {
  const others = people.filter((p) => p.id !== node.id && p.id !== 0);
  if (!others.length) return null;
  const other = h("select", { "aria-label": "Other person" }, ...others.map((p) => h("option", { value: String(p.id), text: p.name })));
  const kind = kindSelect("friend");
  const reason = h("input", { type: "text", maxlength: 200, placeholder: "Reason (console only)", "aria-label": "Reason" });
  const add = async () => {
    await api.post("graph/links", { user_a: node.id, user_b: Number(other.value), kind: kind.value, reason: reason.value || null });
    toast("Link added", "ok");
    onChanged();
  };
  return h("details", { class: "graph-add" }, h("summary", { text: "Add a link" }),
    h("div", { class: "graph-edit" }, other, kind, reason, h("button", { class: "small primary", type: "button", text: "Add link", onclick: add })));
}

export function nodePanel(node, edges, byId, onChanged) {
  if (node.id === 0) {
    return h("div", {}, h("h3", { text: node.name }), h("p", { class: "muted", text: `Knows ${byId.size - 1} people. Lines from him show trust: thicker is higher.` }));
  }
  const chips = [node.creator ? h("span", { class: "chip ok", text: "creator" }) : null, node.blocked ? h("span", { class: "chip bad", text: "blocked" }) : null,
    h("span", { class: `chip lvl-${node.level}`, text: node.level })];
  const links = edges.filter((e) => e.kind === "stated" && (e.source === node.id || e.target === node.id));
  return h("div", {},
    h("h3", {}, h("a", { href: `/users#${node.id}`, text: node.name })), h("div", { class: "row" }, ...chips),
    facts([["Username", node.username ? `@${node.username}` : null], ["Also called", node.aliases?.join(", ")], ["Trust", node.trust],
      ["His feeling", node.feeling > 0 ? `+${node.feeling}` : node.feeling], ["His label", words(node.label)], ["Messages", fmt.num(node.messages)],
      ["Last message", node.last_message_at ? fmt.ago(node.last_message_at) : null], ["Private DMs", node.private_dms ? "on" : null]]),
    node.opinion ? h("p", { class: "graph-opinion", text: `“${node.opinion}”` }) : null,
    h("h4", { text: links.length ? "Links" : "No links yet" }),
    ...links.map((e) => h("div", { class: "graph-link" }, h("strong", { text: byId.get(e.source === node.id ? e.target : e.source)?.name || "?" }),
      h("span", { text: ` ${words(e.relation)}` }), linkEditor(e, onChanged))),
    addLink(node, [...byId.values()], onChanged));
}

export function edgePanel(edge, byId, onChanged) {
  const a = byId.get(edge.source)?.name || "?", b = byId.get(edge.target)?.name || "?";
  if (edge.kind === "yeena") {
    return h("div", {}, h("h3", { text: `${a} and ${b}` }),
      facts([["Trust", edge.trust], ["Level", edge.level], ["His feeling", edge.feeling], ["His label", words(edge.label)]]));
  }
  if (edge.kind === "observed") {
    return h("div", {}, h("h3", { text: `${a} and ${b}` }), facts([["Back-and-forth", edge.exchanges], ["Shared groups", edge.shared_groups]]),
      h("p", { class: "muted", text: "Worked out from group messages; not stored." }));
  }
  return h("div", {}, h("h3", { text: `${a} and ${b}: ${words(edge.relation)}` }),
    facts([["Reason", edge.reason], ["Set by", edge.by === "operator" ? "you" : "Yeena"], ["Changed", edge.updated_at ? fmt.ago(edge.updated_at) : null]]),
    linkEditor(edge, onChanged));
}

export function edgeTable(edges, byId) {
  const detail = (e) => e.kind === "yeena" ? `trust ${e.trust}, ${e.level}, feeling ${e.feeling}` : e.kind === "stated" ? words(e.relation) : `${e.exchanges} back-and-forth, ${e.shared_groups} shared groups`;
  return h("div", { class: "table-wrap" }, h("table", {},
    h("tr", {}, ...["From", "To", "Kind", "Detail"].map((t) => h("th", { text: t }))),
    ...edges.map((e) => h("tr", {}, h("td", { text: byId.get(e.source)?.name || "?" }), h("td", { text: byId.get(e.target)?.name || "?" }),
      h("td", { text: e.kind }), h("td", { text: detail(e) })))));
}
