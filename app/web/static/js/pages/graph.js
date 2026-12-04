// Analytics tab "Graph": Yeena in the centre, the people he knows around him, and the links.
// Lines from Yeena: colour is the level, width is trust. Solid lines between people are stated
// links, dashed ones are worked out from group chats. Click anything for details.

import { api } from "../core/api.js";
import { clear, h } from "../core/dom.js";
import { hyenaPortrait } from "./den_art.js";
import { SIZE, layout } from "./graph_layout.js";
import { edgePanel, edgeTable, nodePanel } from "./graph_panel.js";
import { attachZoom, svgPoint, zoomButtons } from "./graph_zoom.js";

const SVG = "http://www.w3.org/2000/svg";
const LEVELS = ["trusted", "friend", "acquaintance", "stranger", "wary", "dangerous"];
const positions = new Map();
const state = { kinds: new Set(["yeena", "stated", "observed"]), levels: new Set(LEVELS), minWeight: 1, hideBlocked: false, table: false };

function el(name, attrs = {}) {
  const node = document.createElementNS(SVG, name);
  for (const [k, v] of Object.entries(attrs)) if (v !== null && v !== undefined) node.setAttribute(k, String(v));
  return node;
}

function radius(node) { return node.id === 0 ? 30 : Math.min(22, 7 + Math.sqrt(node.messages || 0) * 1.1); }

function visible(data) {
  const nodes = data.nodes.filter((n) => n.id === 0 || (state.levels.has(n.level) && !(state.hideBlocked && n.blocked)));
  const ids = new Set(nodes.map((n) => n.id));
  const edges = data.edges.filter((e) => state.kinds.has(e.kind) && ids.has(e.source) && ids.has(e.target)
    && (e.kind !== "observed" || e.weight >= state.minWeight));
  return { nodes, edges };
}

function drawEdge(e, byId, select) {
  const a = byId.get(e.source), b = byId.get(e.target);
  const cls = e.kind === "yeena" ? `edge edge-yeena lvl-${e.level}` : `edge edge-${e.kind}`;
  const width = e.kind === "yeena" ? 1 + (e.trust / 100) * 5 : e.kind === "stated" ? 2.5 : Math.min(4, 1 + (e.weight || 1) / 3);
  const line = el("line", { x1: a.x, y1: a.y, x2: b.x, y2: b.y, class: cls, "stroke-width": width, tabindex: 0 });
  const title = el("title");
  title.textContent = e.kind === "stated" ? `${a.name} and ${b.name}: ${e.relation.replaceAll("_", " ")}` : e.kind === "yeena" ? `${b.name}: trust ${e.trust}` : `${a.name} and ${b.name}: ${e.weight}`;
  line.append(title);
  line.addEventListener("click", () => select({ edge: e }));
  return line;
}

function drawNode(n, select, onDrag) {
  const g = el("g", { class: `node ${n.id === 0 ? "node-yeena" : `lvl-${n.level}`}${n.creator ? " node-creator" : ""}${n.blocked ? " node-blocked" : ""}`, transform: `translate(${n.x} ${n.y})`, tabindex: 0, role: "button", "aria-label": n.name });
  const r = radius(n);
  g.append(el("circle", { r }));
  if (n.id === 0) {
    const art = hyenaPortrait(n.name);
    for (const [k, v] of Object.entries({ x: -22, y: -22, width: 44, height: 44 })) art.setAttribute(k, v);
    g.append(art);
  }
  const label = el("text", { y: r + 14, "text-anchor": "middle" });
  label.textContent = n.creator ? `${n.name} ★` : n.name;
  g.append(label);
  g.addEventListener("click", () => select({ node: n }));
  g.addEventListener("keydown", (ev) => { if (ev.key === "Enter") select({ node: n }); });
  g.addEventListener("pointerdown", (ev) => onDrag(ev, n, g));
  return g;
}

function legend() {
  return h("div", { class: "graph-legend", role: "group", "aria-label": "Key" },
    h("strong", { text: "Key" }),
    ...LEVELS.map((l) => h("span", { class: `graph-key lvl-${l}`, text: l })),
    h("span", { class: "graph-key key-yeena", text: "Yeena's line: colour is level, thicker is more trust" }),
    h("span", { class: "graph-key key-stated", text: "stated relationship" }),
    h("span", { class: "graph-key key-observed", text: "talks in groups" }),
    h("span", { class: "graph-key key-creator", text: "creator" }));
}

function controls(data, redraw) {
  const box = (label, checked, onChange) => h("label", { class: "graph-check" }, h("input", { type: "checkbox", checked, onchange: (ev) => { onChange(ev.target.checked); redraw(); } }), label);
  const toggle = (set, key) => (on) => (on ? set.add(key) : set.delete(key));
  const weight = h("input", { type: "range", min: 1, max: 20, value: state.minWeight, "aria-label": "Least group activity shown", oninput: (ev) => { state.minWeight = Number(ev.target.value); redraw(); } });
  return h("div", { class: "card graph-controls" },
    h("div", { class: "row" }, box("Yeena's lines", state.kinds.has("yeena"), toggle(state.kinds, "yeena")),
      box("Stated links", state.kinds.has("stated"), toggle(state.kinds, "stated")),
      box("Talks in groups", state.kinds.has("observed"), toggle(state.kinds, "observed")),
      h("label", { class: "graph-check" }, "least activity", weight),
      box("Hide blocked", state.hideBlocked, (on) => { state.hideBlocked = on; }),
      box("Show as table", state.table, (on) => { state.table = on; })),
    h("div", { class: "row" }, ...LEVELS.map((l) => box(l, state.levels.has(l), toggle(state.levels, l)))),
    data.hidden ? h("p", { class: "muted", text: `${data.hidden} less active people are not shown.` }) : null);
}

function render(panel, data, reload) {
  const side = h("aside", { class: "card graph-side" }, h("p", { class: "muted", text: "Click a person or a line for details." }));
  const stage = h("div", { class: "card graph-stage" });
  let byId = new Map();
  const select = ({ node, edge }) => clear(side).append(node ? nodePanel(node, data.edges, byId, reload) : edgePanel(edge, byId, reload));

  function redraw() {
    const { nodes, edges } = visible(data);
    byId = layout(nodes, edges, positions);
    for (const n of nodes) positions.set(n.id, { x: n.x, y: n.y });
    clear(stage);
    if (state.table) { stage.append(edgeTable(edges, byId)); return; }
    const svg = el("svg", { viewBox: `0 0 ${SIZE.W} ${SIZE.H}`, class: "graph-svg", role: "img", "aria-label": `Knowledge graph with ${nodes.length - 1} people. Scroll to zoom, drag the background to move.` });
    const lines = el("g"), dots = el("g");
    const lineOf = new Map();
    for (const e of edges) { const line = drawEdge(e, byId, select); lineOf.set(e, line); lines.append(line); }
    const onDrag = (ev, n, g) => {
      if (n.id === 0) return;
      ev.stopPropagation();
      const move = (m) => {
        const at = svgPoint(svg, m);
        n.x = at.x; n.y = at.y;
        positions.set(n.id, { x: n.x, y: n.y });
        g.setAttribute("transform", `translate(${n.x} ${n.y})`);
        for (const [e, line] of lineOf) {
          if (e.source === n.id) { line.setAttribute("x1", n.x); line.setAttribute("y1", n.y); }
          if (e.target === n.id) { line.setAttribute("x2", n.x); line.setAttribute("y2", n.y); }
        }
      };
      const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
      window.addEventListener("pointermove", move);
      window.addEventListener("pointerup", up);
    };
    for (const n of nodes) dots.append(drawNode(n, select, onDrag));
    svg.append(lines, dots);
    const zoom = zoomButtons(svg);
    attachZoom(svg, zoom.update);
    stage.append(h("div", { class: "graph-top" }, legend(), zoom.bar), svg,
      h("p", { class: "muted graph-hint", text: "Scroll to zoom. Drag the background to move around. Drag a person to move them." }));
  }

  panel.append(controls(data, redraw), h("div", { class: "graph-layout" }, stage, side));
  redraw();
}

export const graph = {
  load: (q) => api.get("analytics/graph", { since: q.since, until: q.until }),
  render(panel, data, q) {
    const reload = async () => { clear(panel); render(panel, await graph.load(q), reload); };
    if (data.nodes.length <= 1) { panel.append(h("p", { class: "empty", text: "Yeena doesn't know anyone yet. People appear once they talk to him." })); return; }
    render(panel, data, reload);
  },
};
