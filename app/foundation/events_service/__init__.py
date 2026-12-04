"""Composition root for live events."""

from __future__ import annotations

from app.foundation.events_service.service import EventsManager

__all__ = ["get_events_manager"]


def get_events_manager() -> EventsManager:
    return EventsManager()
