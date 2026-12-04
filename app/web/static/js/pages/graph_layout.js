// Force layout for the knowledge graph. Pure: positions in, positions out.
// Yeena (id 0) is pinned to the centre. Higher trust pulls a person closer to him.
// Nodes that already have a position (from an earlier draw) are only settled gently, so
// changing a filter does not throw people around. Each step moves a node at most MAX_STEP.

const W = 1000, H = 640;
const MAX_STEP = 12;
const MARGIN = 40;
export const SIZE = { W, H };

function edgeLength(edge) {
  if (edge.kind === "yeena") return 90 + (100 - (edge.trust ?? 30)) * 2.4;
  if (edge.kind === "stated") return 80;
  return 140;
}

function edgeStrength(edge) {
  if (edge.kind === "yeena") return 0.02;
  if (edge.kind === "stated") return 0.05;
  return 0.01 * Math.min(5, edge.weight || 1);
}

function start(n, i, count, old) {
  if (old) return { x: old.x, y: old.y };
  const angle = (i / Math.max(1, count)) * Math.PI * 2;
  return { x: W / 2 + Math.cos(angle) * 220, y: H / 2 + Math.sin(angle) * 180 };
}

function repel(nodes) {
  for (let i = 0; i < nodes.length; i += 1) {
    for (let j = i + 1; j < nodes.length; j += 1) {
      const a = nodes[i], b = nodes[j];
      let dx = b.x - a.x, dy = b.y - a.y;
      if (dx === 0 && dy === 0) { dx = Math.random() - 0.5; dy = Math.random() - 0.5; }
      const d = Math.max(20, Math.hypot(dx, dy));
      const push = 900 / (d * d);
      a.vx -= (dx / d) * push * 20; a.vy -= (dy / d) * push * 20;
      b.vx += (dx / d) * push * 20; b.vy += (dy / d) * push * 20;
    }
  }
}

function pull(links) {
  for (const { e, a, b } of links) {
    const dx = b.x - a.x, dy = b.y - a.y;
    const d = Math.max(1, Math.hypot(dx, dy));
    const force = (d - edgeLength(e)) * edgeStrength(e);
    a.vx += (dx / d) * force; a.vy += (dy / d) * force;
    b.vx -= (dx / d) * force; b.vy -= (dy / d) * force;
  }
}

function move(nodes, heat) {
  for (const n of nodes) {
    if (n.id === 0) { n.x = W / 2; n.y = H / 2; n.vx = 0; n.vy = 0; continue; }
    n.vx += (W / 2 - n.x) * 0.003; n.vy += (H / 2 - n.y) * 0.003;
    const speed = Math.hypot(n.vx, n.vy);
    const limit = MAX_STEP * heat;
    const scale = speed > limit ? limit / speed : 1;
    n.x = Math.min(W - MARGIN, Math.max(MARGIN, n.x + n.vx * scale));
    n.y = Math.min(H - MARGIN, Math.max(MARGIN, n.y + n.vy * scale));
    n.vx *= 0.5; n.vy *= 0.5;
  }
}

/** Give every node x, y. Reuses positions in `previous` (a Map id -> {x, y}). */
export function layout(nodes, edges, previous = new Map()) {
  const placed = nodes.every((n) => previous.has(n.id));
  const byId = new Map(nodes.map((n, i) => [n.id, Object.assign(n, start(n, i, nodes.length, previous.get(n.id)), { vx: 0, vy: 0 })]));
  const links = edges.map((e) => ({ e, a: byId.get(e.source), b: byId.get(e.target) })).filter((l) => l.a && l.b);
  const steps = placed ? 40 : 300;
  const firstHeat = placed ? 0.25 : 1;
  for (let step = 0; step < steps; step += 1) {
    repel(nodes);
    pull(links);
    move(nodes, firstHeat * (1 - step / steps) + 0.02);
  }
  return byId;
}
