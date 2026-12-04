"""One relationship row: how Yeena sees one person."""

from __future__ import annotations

import json

from pydantic import BaseModel, ConfigDict

__all__ = ["RelationshipRecord"]


class RelationshipRecord(BaseModel):
    """``trust`` 0-100, ``sentiment`` -1..1, ``level`` from trust. Notes: recent reasons."""

    model_config = ConfigDict(frozen=True)

    user_id: int
    trust: int
    sentiment: float
    level: str
    messages_since_review: int
    scored_messages: int
    locked: bool
    enabled: bool
    notes_json: str | None = None
    last_message_at: int | None = None
    last_review_at: int | None = None
    last_decay_at: int | None = None
    created_at: int
    updated_at: int
    label: str | None = None
    label_reason: str | None = None
    label_changed_at: int | None = None
    interactions: int = 0
    feeling: int = 0
    opinion: str | None = None
    private_dms: bool = False

    @property
    def notes(self) -> list[str]:
        return json.loads(self.notes_json) if self.notes_json else []
