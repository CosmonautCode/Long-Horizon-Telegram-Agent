// The sticker shelf (Tools page): every sticker the bot has seen or you added by pack.
// Only enabled stickers can be sent by Yeena's send_sticker tool. Emoji tags often say little
// (a hyena pack may be tagged 🐶), so describe each pack and, if you like, label stickers.
// Yeena sees the description and labels when someone sends a sticker and when he picks one.

import { api } from "../core/api.js";
import { clear, h } from "../core/dom.js";
import { toast } from "../core/ui.js";

function packSection(name, stickers, reload) {
  const description = h("input", { class: "grow", maxlength: 120, value: stickers[0].pack_description || "",
    placeholder: "What these stickers show, e.g. hyena stickers of Yeena", "aria-label": `Description of pack ${name}` });
  const saveDescription = async () => {
    await api.put(`sticker-packs/${encodeURIComponent(name)}`, { description: description.value });
    toast(description.value.trim() ? `Pack ${name} described` : `Description of ${name} removed`, "ok");
    reload();
  };
  const on = stickers.filter((s) => s.enabled).length;
  const rows = stickers.map((s) => {
    const label = h("input", { maxlength: 80, value: s.note || "", placeholder: "Label, e.g. laughing", "aria-label": `Label for sticker ${s.emoji || ""}` });
    const saveLabel = () => api.put(`stickers/${encodeURIComponent(s.file_unique_id)}/note`, { note: label.value }).then(() => toast("Label saved", "ok"));
    label.addEventListener("change", saveLabel);
    const enabled = h("input", { type: "checkbox", checked: Boolean(s.enabled), "aria-label": `Yeena can send ${s.emoji || "this sticker"}`,
      onchange: (ev) => api.put(`stickers/${encodeURIComponent(s.file_unique_id)}`, { enabled: ev.target.checked }).then(reload) });
    return h("tr", {}, h("td", { class: "sticker-emoji", text: s.emoji || "?" }), h("td", {}, label),
      h("td", { class: "tool-tick" }, enabled), h("td", { class: "muted", text: s.seen_count ? `seen ${s.seen_count}×` : "added" }));
  });
  return h("details", { class: "sticker-pack", open: !stickers[0].pack_description },
    h("summary", {}, h("strong", { text: name }), ` ${on} of ${stickers.length} on`,
      stickers[0].pack_description ? h("span", { class: "muted", text: `: ${stickers[0].pack_description}` }) : h("span", { class: "chip warn", text: "no description" })),
    h("div", { class: "row" }, description, h("button", { class: "small primary", type: "button", text: "Save description", onclick: saveDescription })),
    h("div", { class: "table-wrap" }, h("table", { class: "sticker-table" },
      h("colgroup", {}, ...["emoji", "label", "on", "seen"].map((c) => h("col", { class: `col-${c}` }))),
      h("tr", {}, ...["Emoji", "Label (what it shows)", "Can send", ""].map((t) => h("th", { text: t }))), ...rows)));
}

export async function stickerShelf() {
  const box = h("div", { class: "card" });
  const pack = h("input", { class: "grow", placeholder: "Sticker pack name or t.me/addstickers/… link" });

  async function load() {
    const stickers = await api.get("stickers");
    const packs = new Map();
    for (const s of stickers) packs.set(s.set_name || "loose stickers", [...(packs.get(s.set_name || "loose stickers") || []), s]);
    clear(box).append(
      h("h2", { text: "Stickers" }),
      h("p", { class: "muted", text: "Describe each pack so Yeena knows what the stickers show; the emoji tags alone can mislead him. Labels are optional and let him pick a sticker by meaning. Stickers people send are added switched off." }),
      h("div", { class: "row" }, pack, h("button", { class: "primary", type: "button", text: "Add pack", onclick: addPack })),
      stickers.length ? h("div", {}, ...[...packs].map(([name, list]) => packSection(name, list, load)))
        : h("p", { class: "empty", text: "No stickers yet. Add a pack or send the bot a sticker." }));
  }

  async function addPack() {
    if (!pack.value.trim()) return;
    const result = await api.post("stickers/packs", { name: pack.value, enable: true });
    toast(`Added ${result.added} stickers, switched on`, "ok");
    pack.value = "";
    load();
  }

  await load();
  return box;
}
