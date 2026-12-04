"""Composition root and entry point: ``uv run python -m app.main``.

``create_app`` attaches routers, static files, middleware and error handlers.
The lifespan starts components in stages, so HTTP is served while the provider
is checked and when Telegram is disabled or fails:

1. database (fatal on failure) → 2. memory, prompt seed and unfinished-turn sweep →
3. provider check in the background → 4. scheduler → 5. Telegram, only with a token.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.agent import llm_service, prompt_service, tool_service, toolbox_service
from app.api.den import server as den_server
from app.api.errors import install_error_handlers
from app.api.middleware import RequestIdMiddleware
from app.api.routes import ROUTERS
from app.api.security import LOOPBACK, SecurityMiddleware, hostname
from app.config import Settings, get_settings
from app.foundation import database_service, system_service
from app.foundation.common_service import creator
from app.foundation.system_service import log_redaction
from app.messaging import conversation_service, telegram_service
from app.messaging.telegram_service.models.callbacks import TelegramCallbacks
from app.mind import memory_service, relationship_service, social_service

__all__ = ["create_app", "lifespan", "main"]

logger = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).resolve().parent / "web" / "static"
CREATOR_SOUL = "I was made by {name}, who built me and this whole system."  # plan 07, D6


async def _check_provider() -> None:
    state = await llm_service.get_llm_manager().check()
    log = logger.info if state.state == "ready" else logger.warning
    detail = f": {state.detail}" if state.detail else ""
    log("LLM provider for %s is %s%s", state.model, state.state, detail)


def _configure(settings: Settings) -> None:
    database_service.configure(settings.DB_PATH)
    creator.configure(settings.CREATOR_TELEGRAM_ID)
    memory_service.configure(
        db_path=settings.MEMORY_DB_PATH,
        embedding_model=settings.EMBEDDING_MODEL,
        top_k=settings.MEMORY_TOP_K,
    )
    llm_service.configure(settings)
    llm_service.configure_tools(lambda ctx: tool_service.get_tool_manager().active_tools(ctx))
    toolbox_service.configure(timezone=settings.TIMEZONE)
    relationship_service.configure(sentiment_model=settings.SENTIMENT_MODEL)
    social_service.configure(timezone=settings.TIMEZONE)
    token = settings.TELEGRAM_BOT_TOKEN
    telegram_service.configure(token.get_secret_value() if token else None)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    _configure(settings)
    system_service.install_log_buffer()
    database = database_service.get_database_manager()
    applied = await database.start()
    if applied:
        logger.info("Applied migrations: %s", ", ".join(applied))
    await prompt_service.get_prompt_manager().ensure_seeded()
    await tool_service.get_tool_manager().load()
    tagged = await memory_service.get_memory_manager().tag_legacy()
    if any(tagged.values()):
        logger.info("Tagged old memories: %s", tagged)
    relationships = relationship_service.get_relationship_manager()
    await relationships.ensure_creator()
    relationships.start(llm_service.get_llm_manager())
    social = social_service.get_social_manager()
    if settings.CREATOR_TELEGRAM_ID is not None and settings.CREATOR_NAME:
        await social.seed_creator_soul(CREATOR_SOUL.format(name=settings.CREATOR_NAME))
    social.start(llm_service.get_llm_manager())
    conversation = conversation_service.get_conversation_manager()
    swept = await conversation.recover()
    if swept:
        logger.warning("Marked %s unfinished turns from the last run as failed", swept)
    check_task = asyncio.create_task(_check_provider()) if app.state.check_provider else None
    conversation.start_scheduler()
    telegram = telegram_service.get_telegram_manager()
    bot_state = await telegram.start(
        TelegramCallbacks(
            on_message=conversation.handle_inbound,
            on_membership=conversation.handle_membership,
            on_reaction=conversation.handle_reaction,
            on_button=conversation.handle_button,
        )
    )
    logger.info("Telegram is %s", bot_state.state)
    if settings.DEN_PORT:
        token = settings.TELEGRAM_BOT_TOKEN
        den_server.start(settings.DEN_PORT, token.get_secret_value() if token else None)
    if settings.DEN_URL and bot_state.state == "polling":
        await telegram.set_den_button(settings.DEN_URL)
    try:
        yield
    finally:
        await den_server.stop()
        await telegram.stop()
        await conversation.stop_scheduler()
        if check_task is not None:
            check_task.cancel()
            with suppress(asyncio.CancelledError):
                await check_task
        await social.stop()
        await relationships.stop()
        await toolbox_service.get_toolbox_manager().close()
        await llm_service.get_llm_manager().close()
        await database.stop()


def _allowed_hosts(settings: Settings) -> set[str]:
    extra = {hostname(h) for h in settings.ALLOWED_HOSTS.split(",") if h.strip()}
    return {*LOOPBACK, hostname(settings.WEB_HOST), *extra}


def create_app(settings: Settings | None = None, *, check_provider: bool = True) -> FastAPI:
    settings = settings or get_settings()
    token = settings.ADMIN_TOKEN.get_secret_value() if settings.ADMIN_TOKEN else None
    if hostname(settings.WEB_HOST) not in LOOPBACK and not token:
        raise RuntimeError("Set TLLMX_ADMIN_TOKEN before binding the console to a network address.")
    app = FastAPI(title="Savana Control Desk", lifespan=lifespan)
    app.state.settings = settings
    app.state.check_provider = check_provider
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(
        SecurityMiddleware, allowed_hosts=_allowed_hosts(settings), admin_token=token
    )
    install_error_handlers(app)
    for router in ROUTERS:
        app.include_router(router)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app


def _options(settings: Settings, argv: list[str] | None) -> Settings:
    """``--host`` and ``--port`` override ``TLLMX_WEB_HOST`` and ``TLLMX_WEB_PORT``."""
    parser = argparse.ArgumentParser(
        prog="python -m app.main",
        description="Run the Long Horizon Telegram Agent and its control panel.",
    )
    parser.add_argument("--host", help=f"console address (default {settings.WEB_HOST})")
    parser.add_argument("--port", type=int, help=f"console port (default {settings.WEB_PORT})")
    args = parser.parse_args(argv)
    changes = {"WEB_HOST": args.host, "WEB_PORT": args.port}
    return settings.model_copy(update={k: v for k, v in changes.items() if v is not None})


def main(argv: list[str] | None = None) -> None:
    settings = _options(get_settings(), argv)
    os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")  # an advert printed on the first run
    logging.basicConfig(level=settings.LOG_LEVEL.upper())
    log_redaction.install()
    uvicorn.run(
        create_app(settings),
        host=settings.WEB_HOST,
        port=settings.WEB_PORT,
        log_level=settings.LOG_LEVEL.lower(),
    )


if __name__ == "__main__":
    main()
