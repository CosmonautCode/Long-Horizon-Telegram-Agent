"""The den site: the Mini App page, one data route and its own static files. Nothing else.

It shares no routes, middleware or tokens with the console. Telegram shows it inside its apps
(and web.telegram.org in a frame), so it may be framed by Telegram only.
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response

from app.api.den import client_log as den_client_log
from app.insight.den_service import get_den_manager
from app.insight.den_service.models import ClientLog, DenRequest
from app.insight.den_service.service import DenClosed, DenManager, NotFromTelegram

__all__ = ["create_den_app"]

logger = logging.getLogger(__name__)

WEB = Path(__file__).resolve().parents[2] / "web"
FILES = {
    "boot.js": WEB / "den" / "boot.js",
    "den.css": WEB / "den" / "den.css",
    "den.js": WEB / "den" / "den.js",
    "den_art.js": WEB / "static" / "js" / "pages" / "den_art.js",
}
_TYPES = {".css": "text/css", ".js": "text/javascript"}
_CSP = (
    "default-src 'self'; script-src 'self' https://telegram.org; style-src 'self' "
    "'unsafe-inline'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; "
    "form-action 'none'"
)  # no frame-ancestors: Telegram shows the den in its own frames and webviews


def _headers(response: Response) -> Response:
    response.headers["Content-Security-Policy"] = _CSP
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


def create_den_app(bot_token: str | None = None) -> FastAPI:
    """``bot_token`` checks Telegram's signature; ``None`` uses the settings' token."""
    app = FastAPI(title="Yeena's den", docs_url=None, redoc_url=None, openapi_url=None)

    def den_manager() -> DenManager:
        return get_den_manager(bot_token)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        return _headers(await call_next(request))

    @app.get("/")
    async def page() -> FileResponse:
        return FileResponse(WEB / "den" / "den.html", media_type="text/html",
                            headers={"Cache-Control": "no-cache"})  # fmt: skip

    @app.get("/static/den/{name}")
    async def static(name: str) -> Response:
        path = FILES.get(name)
        if path is None:
            return JSONResponse({"detail": "not found"}, status_code=404)
        return FileResponse(path, media_type=_TYPES[path.suffix],
                            headers={"Cache-Control": "no-cache"})  # fmt: skip

    @app.post("/api/den")
    async def den(body: DenRequest, manager: DenManager = Depends(den_manager)) -> Response:
        try:
            data = await manager.den(body.init_data, body.tz)
        except NotFromTelegram as err:
            logger.info("Den refused (401): %s", err)
            return JSONResponse({"detail": str(err), "code": "not_from_telegram"}, 401)
        except DenClosed as err:
            logger.info("Den refused (403): %s", err)
            return JSONResponse({"detail": str(err), "code": "den_closed"}, 403)
        logger.info("Den opened by %s", data["you"]["name"])
        return JSONResponse(data)

    @app.post("/api/den/client-log")
    async def client_log(body: ClientLog) -> dict[str, bool]:
        """What the page reports about itself (opened, errors, stuck). Rate-limited."""
        if den_client_log.allow():
            logger.warning("Den page %s: %s | %s | init data: %s | %s", body.kind, body.message,
                           body.platform, body.has_init_data, body.agent)  # fmt: skip
        return {"ok": True}

    @app.get("/health")
    async def health() -> dict[str, bool]:
        return {"ok": True}

    return app
