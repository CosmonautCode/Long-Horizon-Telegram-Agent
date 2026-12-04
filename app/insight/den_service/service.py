"""DenManager facade: the read-only den behind the Telegram Mini App."""

from __future__ import annotations

from typing import Any

from app.foundation.common_service import creator
from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.repositories import UserRepository
from app.insight.analytics_service.service import AnalyticsManager
from app.insight.den_service.errors import DenClosed, DenError, NotFromTelegram
from app.insight.den_service.functions import init_data as den_init_data
from app.insight.den_service.functions import public as den_public
from app.mind.relationship_service.service import RelationshipManager

__all__ = ["DenClosed", "DenError", "DenManager", "NotFromTelegram"]

MAX_AGE_S = 24 * 3600


class DenManager:
    """Checks who is looking, then answers with the safe view; stateless."""

    def __init__(
        self,
        *,
        analytics: AnalyticsManager,
        relationships: RelationshipManager,
        users: UserRepository,
        bot_token: str | None,
    ):
        self._analytics = analytics
        self._relationships = relationships
        self._users = users
        self._token = bot_token or ""

    async def den(self, raw_init_data: str, tz_offset_min: int = 0) -> dict[str, Any]:
        """The den for the person who opened it. Only people Yeena has met; never blocked or
        dangerous people. Raises ``NotFromTelegram`` or ``DenClosed``."""
        viewer = den_init_data.verify(
            raw_init_data, self._token, max_age_s=MAX_AGE_S, now_s=now_ms() // 1000
        )
        user = await self._users.get(viewer["id"])
        rel = await self._relationships.get(viewer["id"])
        made_him = creator.is_creator(viewer["id"])
        if not made_him:
            if user is None:
                raise DenClosed("Say hi to Yeena first. The den is for people he knows.")
            if user.access == "blocked" or (rel is not None and rel.level == "dangerous"):
                raise DenClosed("The den is closed to you.")
        view = den_public.cached(tz_offset_min) or den_public.public_view(
            await self._analytics.den(tz_offset_min=tz_offset_min), tz_offset_min
        )
        name = viewer.get("first_name") or viewer.get("username") or "you"
        card = den_public.viewer_card(name, user.first_seen_at if user else None, rel, made_him)
        return {**view, "you": card}
