"""The sticker shelf: every sticker the bot has seen, plus packs added by name. Only stickers
the operator enables can be sent by ``send_sticker``.

Emoji tags often say little about a sticker (a hyena pack may be tagged 🐶), so the operator
can describe a pack ("hyena stickers") and label single stickers ("hyena laughing"). Yeena
sees both when someone sends a sticker and when he picks one.
"""

from __future__ import annotations

from typing import Any

from app.messaging.conversation_service.models.deps import ReplyDeps
from app.messaging.telegram_service.models.inbound import InboundMessage

__all__ = [
    "add_pack",
    "describe",
    "described",
    "menu",
    "set_enabled",
    "set_note",
    "set_pack_description",
    "shelf",
]

_MENU_LIMIT = 60


async def shelf(deps: ReplyDeps) -> list[dict[str, Any]]:
    return await deps.stickers.all()


async def add_pack(deps: ReplyDeps, name: str, enable: bool) -> int:
    """Add every sticker of a public pack. Returns how many. Raises ``TelegramSendError``."""
    name = name.strip().split("/")[-1]
    stickers = await deps.telegram.sticker_pack(name)
    for s in stickers:
        await deps.stickers.remember(
            s.file_unique_id, s.file_id, s.emoji, s.set_name, seen=0, enabled=enable
        )
    await deps.audit.add("stickers.pack_added", target_type="stickers", target_id=name,
                         detail={"count": len(stickers)})  # fmt: skip
    return len(stickers)


async def set_enabled(deps: ReplyDeps, file_unique_id: str, enabled: bool) -> bool:
    return await deps.stickers.set_enabled(file_unique_id, enabled)


def _clean(text: str | None, limit: int) -> str | None:
    return " ".join((text or "").split())[:limit] or None


async def set_note(deps: ReplyDeps, file_unique_id: str, note: str | None) -> bool:
    return await deps.stickers.set_note(file_unique_id, _clean(note, 80))


async def set_pack_description(deps: ReplyDeps, set_name: str, description: str | None) -> None:
    await deps.stickers.set_pack_description(set_name, _clean(description, 120))


def describe(sticker: dict[str, Any]) -> str:
    """``🐶 "hyena grinning", pack ArkaSet (hyena stickers)``."""
    parts = [sticker.get("emoji") or "sticker"]
    if sticker.get("note"):
        parts.append(f'"{sticker["note"]}"')
    text = " ".join(parts)
    if sticker.get("set_name"):
        about = f" ({sticker['pack_description']})" if sticker.get("pack_description") else ""
        text += f", pack {sticker['set_name']}{about}"
    return text


def menu(stickers: list[dict[str, Any]]) -> list[str]:
    """One line per pack: its description, then each sticker's emoji and label."""
    packs: dict[str, list[dict[str, Any]]] = {}
    for s in stickers[:_MENU_LIMIT]:
        packs.setdefault(s.get("set_name") or "loose stickers", []).append(s)
    lines = []
    for name, items in packs.items():
        about = f" ({items[0]['pack_description']})" if items[0].get("pack_description") else ""
        picks = ", ".join(
            f"{s.get('emoji') or '?'} {s['note']}" if s.get("note") else (s.get("emoji") or "?")
            for s in items
        )
        lines.append(f"{name}{about}: {picks}")
    return lines


async def described(deps: ReplyDeps, inbound: InboundMessage) -> InboundMessage:
    """Remember a sticker someone sent, and tell the model what it shows when we know."""
    sticker = inbound.sticker
    if sticker is None:
        return inbound
    await deps.stickers.remember(
        sticker.file_unique_id, sticker.file_id, sticker.emoji, sticker.set_name
    )
    stored = await deps.stickers.get(sticker.file_unique_id)
    if stored is None or not (stored.get("note") or stored.get("pack_description")):
        return inbound
    if inbound.kind != "sticker":
        return inbound  # a caption or text came with it; that is what the model reads
    told = f"[sticker {describe(stored)}]"
    model_text = (inbound.model_text or inbound.text).replace(inbound.text, told)
    return inbound.model_copy(update={"model_text": model_text})
