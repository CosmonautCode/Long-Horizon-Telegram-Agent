"""The den site (plan 10): a separate, read-only FastAPI app for the Telegram Mini App."""

from app.api.den.app import create_den_app

__all__ = ["create_den_app"]
