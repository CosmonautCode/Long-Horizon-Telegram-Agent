// Thin wrappers over the vendored Chart.js (global `Chart`), themed from CSS variables.

const registry = new WeakMap();

function css(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }

export const palette = () => [css("--accent"), css("--info"), css("--ok"), css("--warn"), css("--bad"), "#9f7aea", "#38b2ac"];

function base(type, labels, datasets, options = {}) {
  const colors = palette();
  return {
    type,
    data: {
      labels,
      datasets: datasets.map((d, i) => ({
        borderColor: colors[i % colors.length],
        backgroundColor: type === "line" ? "transparent" : colors[i % colors.length],
        borderWidth: 2, pointRadius: 0, tension: 0.25, spanGaps: true, ...d,
      })),
    },
    options: {
      responsive: true, maintainAspectRatio: false, animation: false,
      interaction: { mode: "index", intersect: false },
      plugins: { legend: { labels: { color: css("--muted"), boxWidth: 12 } } },
      scales: {
        x: { ticks: { color: css("--muted"), maxTicksLimit: 10 }, grid: { color: css("--line") } },
        y: { ticks: { color: css("--muted") }, grid: { color: css("--line") }, beginAtZero: true },
      },
      ...options,
    },
  };
}

/** Draw (or redraw) a chart into `canvas`. */
export function chart(canvas, type, labels, datasets, options) {
  if (!window.Chart || !canvas) return null;
  registry.get(canvas)?.destroy();
  const instance = new window.Chart(canvas, base(type, labels, datasets, options));
  registry.set(canvas, instance);
  return instance;
}

export function bucketLabels(starts, bucket) {
  return starts.map((t) => {
    const d = new Date(t);
    return bucket === "hour"
      ? d.toLocaleString([], { day: "numeric", hour: "2-digit" })
      : d.toLocaleDateString([], { month: "short", day: "numeric" });
  });
}

/** Download a series object ({t: [...], name: [...]}) as CSV. */
export function downloadCsv(name, series) {
  const keys = Object.keys(series);
  const rows = series[keys[0]].map((_, i) => keys.map((k) => (k === "t" ? new Date(series.t[i]).toISOString() : series[k][i] ?? "")));
  const text = [keys.join(","), ...rows.map((r) => r.join(","))].join("\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
  link.download = `${name}.csv`;
  link.click();
  URL.revokeObjectURL(link.href);
}
