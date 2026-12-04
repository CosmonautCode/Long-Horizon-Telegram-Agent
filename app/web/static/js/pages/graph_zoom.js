// Zoom and pan for the knowledge graph SVG, by changing its viewBox.
// Wheel zooms around the pointer, dragging the background pans, buttons zoom on the centre.
// The view is kept at module level, so it survives a redraw after a filter change.

import { h } from "../core/dom.js";
import { SIZE } from "./graph_layout.js";

const MIN = 0.4, MAX = 4;
const view = { x: 0, y: 0, w: SIZE.W, h: SIZE.H };

function apply(svg) { svg.setAttribute("viewBox", `${view.x} ${view.y} ${view.w} ${view.h}`); }

/** The SVG point under a pointer event, in graph coordinates. */
export function svgPoint(svg, ev) {
  const point = svg.createSVGPoint();
  point.x = ev.clientX; point.y = ev.clientY;
  return point.matrixTransform(svg.getScreenCTM().inverse());
}

function zoomAt(svg, factor, cx, cy) {
  const scale = SIZE.W / (view.w * factor);
  if (scale < MIN || scale > MAX) return;
  view.x = cx - (cx - view.x) / factor; view.y = cy - (cy - view.y) / factor;
  view.w /= factor; view.h /= factor;
  apply(svg);
}

export function zoomLevel() { return Math.round((SIZE.W / view.w) * 100); }

/** Make `svg` zoomable and pannable. `onChange` runs after each zoom (for the % label). */
export function attachZoom(svg, onChange) {
  apply(svg);
  svg.addEventListener("wheel", (ev) => {
    ev.preventDefault();
    const at = svgPoint(svg, ev);
    zoomAt(svg, ev.deltaY < 0 ? 1.15 : 1 / 1.15, at.x, at.y);
    onChange();
  }, { passive: false });
  svg.addEventListener("pointerdown", (ev) => {
    if (ev.target !== svg) return; // nodes handle their own drag
    const start = svgPoint(svg, ev);
    svg.classList.add("panning");
    const move = (m) => {
      const now = svgPoint(svg, m);
      view.x -= now.x - start.x; view.y -= now.y - start.y;
      apply(svg);
    };
    const up = () => { svg.classList.remove("panning"); window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  });
}

/** Zoom in, zoom out and reset buttons, with the current zoom shown. */
export function zoomButtons(svg) {
  const label = h("span", { class: "graph-zoom-level", "aria-live": "polite", text: `${zoomLevel()}%` });
  const update = () => { label.textContent = `${zoomLevel()}%`; };
  const centre = () => [view.x + view.w / 2, view.y + view.h / 2];
  const zoom = (factor) => { zoomAt(svg, factor, ...centre()); update(); };
  const reset = () => { Object.assign(view, { x: 0, y: 0, w: SIZE.W, h: SIZE.H }); apply(svg); update(); };
  const bar = h("div", { class: "graph-zoom" },
    h("button", { class: "small", type: "button", text: "−", title: "Zoom out", "aria-label": "Zoom out", onclick: () => zoom(1 / 1.25) }),
    label,
    h("button", { class: "small", type: "button", text: "+", title: "Zoom in", "aria-label": "Zoom in", onclick: () => zoom(1.25) }),
    h("button", { class: "small", type: "button", text: "Reset view", onclick: reset }));
  return { bar, update };
}
