"""Check the ``initData`` Telegram gives a Mini App (https://core.telegram.org/bots/webapps).

secret = HMAC_SHA256(key="WebAppData", message=bot_token)
hash   = hex(HMAC_SHA256(key=secret, message=data_check_string))
where data_check_string is every field except ``hash``, sorted by key, as ``key=value`` lines.
``auth_date`` must not be older than ``max_age_s``.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from urllib.parse import parse_qsl

from app.insight.den_service.errors import NotFromTelegram

__all__ = ["data_check_string", "sign", "verify"]


def data_check_string(fields: dict[str, str]) -> str:
    return "\n".join(f"{key}={fields[key]}" for key in sorted(fields) if key != "hash")


def sign(fields: dict[str, str], bot_token: str) -> str:
    """The ``hash`` Telegram would send for these fields (also used by tests)."""
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    return hmac.new(secret, data_check_string(fields).encode(), hashlib.sha256).hexdigest()


def verify(raw: str, bot_token: str, *, max_age_s: int, now_s: int) -> dict:
    """The Telegram user who opened the den. Raises ``NotFromTelegram`` when the data is
    missing, does not match the bot token, is too old, or has no user."""
    if not raw or not bot_token:
        raise NotFromTelegram("no Telegram sign-in data")
    fields = dict(parse_qsl(raw, keep_blank_values=True, strict_parsing=False))
    given = fields.get("hash", "")
    if not given or not hmac.compare_digest(sign(fields, bot_token), given):
        raise NotFromTelegram("the Telegram sign-in data does not match")
    try:
        age = now_s - int(fields.get("auth_date", "0"))
        user = json.loads(fields.get("user", "null"))
    except (ValueError, json.JSONDecodeError) as err:
        raise NotFromTelegram("the Telegram sign-in data is malformed") from err
    if age > max_age_s:
        raise NotFromTelegram("the Telegram sign-in data is too old; reopen the den")
    if not isinstance(user, dict) or not isinstance(user.get("id"), int):
        raise NotFromTelegram("the Telegram sign-in data has no user")
    return user
