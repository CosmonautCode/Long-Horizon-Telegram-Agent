// Pixel art for the Overview den: a 16x16 spotted-hyena portrait and a savanna strip.
// Both are drawn as SVG rectangles (one per run of same-coloured pixels), crisp at any size.

const SVG = "http://www.w3.org/2000/svg";

const HYENA = [
  "..oo........oo..",
  ".opfo......ofpo.",
  ".opffooooooffpo.",
  ".offffffffffffo.",
  "offsffffffffsffo",
  "offffffffffffffo",
  "offewfffffffewfo",
  "offeefffffffeefo",
  "ofsffflllllffsfo",
  "offllllnnllllffo",
  ".offllmmmmllffo.",
  ".offlmmttmmlffo.",
  "..offlmmmmlffo..",
  "...offllllffo...",
  "....offssffo....",
  "....oooooooo....",
];
const HYENA_COLOURS = {
  o: "#3b2a1d", f: "#c9a06a", l: "#e6cda2", s: "#6b4a2f", p: "#8a5a3c",
  e: "#1a120c", w: "#fffaf0", n: "#1a120c", m: "#4a3526", t: "#d0706a",
};
// The lids cover rows 6-7 of each eye while blinking.
const LIDS = [[3, 6, 2, 2], [12, 6, 2, 2]];

function el(name, attrs) {
  const node = document.createElementNS(SVG, name);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  return node;
}

function drawGrid(svg, rows, colours) {
  rows.forEach((row, y) => {
    let x = 0;
    while (x < row.length) {
      const key = row[x];
      let end = x;
      while (end < row.length && row[end] === key) end += 1;
      if (colours[key]) svg.append(el("rect", { x, y, width: end - x, height: 1, fill: colours[key] }));
      x = end;
    }
  });
}

/** Yeena's portrait. It blinks now and then, unless reduced motion is on. */
export function hyenaPortrait(label) {
  const svg = el("svg", { viewBox: "0 0 16 16", class: "den-portrait", role: "img", "shape-rendering": "crispEdges" });
  svg.append(el("title", {}));
  svg.firstChild.textContent = label;
  drawGrid(svg, HYENA, HYENA_COLOURS);
  const lids = el("g", { class: "den-lids" });
  for (const [x, y, w, h] of LIDS) lids.append(el("rect", { x, y, width: w, height: h, fill: HYENA_COLOURS.f }));
  svg.append(lids);
  return svg;
}

/** A savanna at dusk: sky bands, a stepped sun, grass and one acacia. Decorative. */
export function savannaStrip() {
  const W = 96, H = 24;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "den-strip", "aria-hidden": "true",
    preserveAspectRatio: "xMidYMax slice", "shape-rendering": "crispEdges" });
  const band = (y, h, fill) => svg.append(el("rect", { x: 0, y, width: W, height: h, fill }));
  band(0, 7, "#f4cb7e");
  band(7, 7, "#edb365");
  // Sun: a stepped disc, sinking into the grass line.
  [[3, 7], [2, 9], [1, 11], [1, 11], [2, 9]].forEach(([dx, w], i) => {
    svg.append(el("rect", { x: 70 + dx, y: 8 + i, width: w, height: 1, fill: "#fff1c2" }));
  });
  band(13, 1, "#c9935a");
  band(14, 4, "#d9a441");
  band(18, 6, "#b88a33");
  // Grass tufts along the line, every few pixels.
  for (let x = 2; x < W; x += 7) svg.append(el("rect", { x, y: 13, width: 1, height: 1, fill: "#b88a33" }));
  // Acacia: flat stepped canopy on a thin trunk.
  const tree = "#3f4a2e";
  [[14, 5, 15], [12, 6, 19], [16, 7, 11]].forEach(([x, y, w]) => svg.append(el("rect", { x, y, width: w, height: 1, fill: tree })));
  svg.append(el("rect", { x: 21, y: 8, width: 2, height: 7, fill: tree }));
  svg.append(el("rect", { x: 19, y: 9, width: 2, height: 1, fill: tree }));
  svg.append(el("rect", { x: 23, y: 10, width: 2, height: 1, fill: tree }));
  return svg;
}
