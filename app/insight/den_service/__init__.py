"""Composition root for the den (the Telegram Mini App)."""

from __future__ import annotations

from app.config import get_settings
from app.foundation.database_service import get_user_repository
from app.insight.analytics_service import get_analytics_manager
from app.insight.den_service.service import DenManager
from app.mind.relationship_service import get_relationship_manager

__all__ = ["get_den_manager"]


def get_den_manager(bot_token: str | None = None) -> DenManager:
    """``bot_token``: the token that signs the Mini App's data. Defaults to the settings'."""
    if bot_token is None:
        token = get_settings().TELEGRAM_BOT_TOKEN
        bot_token = token.get_secret_value() if token else None
    return DenManager(
        analytics=get_analytics_manager(),
        relationships=get_relationship_manager(),
        users=get_user_repository(),
        bot_token=bot_token,
    )
