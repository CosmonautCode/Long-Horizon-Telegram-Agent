"""The knowledge graph (plan 07): Yeena and the people he knows, and the edges between them.

Three kinds of edge:
- ``yeena``: Yeena to each person, from the relationship (trust, level, feeling, label)
- ``stated``: person to person, from ``person_links`` (set by Yeena's tool or the operator)
- ``observed``: person to person, from back-and-forth and shared groups (computed, not stored)
"""

from __future__ import annotations

from typing import Any

from app.foundation.common_service import creator
from app.foundation.database_service.repositories import (
    GraphQueryRepository,
    PersonLinkRepository,
    RelationshipQueryRepository,
)

__all__ = ["MAX_NODES", "YEENA", "build"]

MAX_NODES = 300
YEENA = 0  # Yeena's node id; Telegram user ids are never 0


def _name(person: dict[str, Any]) -> str:
    full = " ".join(p for p in (person["first_name"], person["last_name"]) if p)
    return full or person["username"] or str(person["user_id"])


def _node(person: dict[str, Any], aliases: list[str]) -> dict[str, Any]:
    return {
        "id": person["user_id"],
        "name": _name(person),
        "username": person["username"],
        "aliases": aliases,
        "level": person["level"],
        "trust": person["trust"],
        "feeling": person["feeling"],
        "label": person["label"],
        "opinion": person["opinion"],
        "messages": person["interactions"],
        "last_message_at": person["last_message_at"],
        "creator": creator.is_creator(person["user_id"]),
        "blocked": person["access"] == "blocked",
        "private_dms": bool(person["private_dms"]),
    }


def _observed(
    exchanges: list[dict[str, Any]], shared: list[dict[str, Any]], shown: set[int]
) -> list[dict[str, Any]]:
    pairs: dict[tuple[int, int], dict[str, int]] = {}
    for row in exchanges:
        pairs.setdefault((row["a"], row["b"]), {"exchanges": 0, "shared_groups": 0})[
            "exchanges"
        ] = row["n"]
    for row in shared:
        pairs.setdefault((row["a"], row["b"]), {"exchanges": 0, "shared_groups": 0})[
            "shared_groups"
        ] = row["n"]
    return [
        {
            "kind": "observed",
            "source": a,
            "target": b,
            "weight": v["exchanges"] + v["shared_groups"],
            **v,
        }  # fmt: skip
        for (a, b), v in pairs.items()
        if a in shown and b in shown
    ]


async def build(
    known: RelationshipQueryRepository,
    links: PersonLinkRepository,
    graph: GraphQueryRepository,
    aliases: dict[int, list[str]],
    *,
    bot_name: str,
    since: int,
    until: int,
) -> dict[str, Any]:
    people = sorted(await known.known(), key=lambda p: -(p["interactions"] or 0))
    shown_people = people[:MAX_NODES]
    shown = {p["user_id"] for p in shown_people}
    nodes = [{"id": YEENA, "name": bot_name, "level": None, "yeena": True}]
    nodes += [_node(p, aliases.get(p["user_id"], [])) for p in shown_people]
    edges: list[dict[str, Any]] = [
        {
            "kind": "yeena",
            "source": YEENA,
            "target": p["user_id"],
            "trust": p["trust"],
            "level": p["level"],
            "feeling": p["feeling"],
            "label": p["label"],
        }  # fmt: skip
        for p in shown_people
    ]
    edges += [
        {
            "kind": "stated",
            "id": link["id"],
            "source": link["user_a"],
            "target": link["user_b"],
            "relation": link["kind"],
            "reason": link["reason"],
            "by": link["source"],
            "updated_at": link["updated_at"],
        }  # fmt: skip
        for link in await links.all()
        if link["user_a"] in shown and link["user_b"] in shown
    ]
    edges += _observed(await graph.exchanges(since, until), await graph.shared_groups(), shown)
    return {"nodes": nodes, "edges": edges, "hidden": len(people) - len(shown_people)}
