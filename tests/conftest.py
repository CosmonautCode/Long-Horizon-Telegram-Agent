"""Shared fixtures. SQLite is real (a temp file); module-level state is reset per test."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from app.agent.llm_service.functions import agent, client, inflight, limiter, toolset
from app.agent.prompt_service import get_prompt_manager
from app.agent.tool_service import get_tool_manager
from app.agent.tool_service.functions import config as tool_config
from app.agent.toolbox_service.functions import actions as toolbox_actions
from app.agent.toolbox_service.functions import fun as toolbox_fun
from app.agent.toolbox_service.functions import outreach_tool as toolbox_outreach
from app.agent.toolbox_service.functions import web as toolbox_web
from app.config import Settings, get_settings
from app.foundation.common_service import creator
from app.foundation.database_service.functions import connection, migrations
from app.foundation.events_service.functions import hub
from app.foundation.system_service.functions import logs as system_logs
from app.insight.analytics_service.functions import cache as analytics_cache
from app.insight.den_service.functions import public as den_public
from app.messaging.chat_service.functions import tools as chat_tools
from app.messaging.conversation_service.functions import group_context
from app.messaging.telegram_service.functions import bot
from app.mind.memory_service.functions import options as memory_options
from app.mind.relationship_service.functions import options as rel_options
from app.mind.relationship_service.functions import sentiment as rel_sentiment
from app.mind.relationship_service.functions import worker as rel_worker
from app.mind.social_service.functions import worker as social_worker
from tests.fakes import FakeBot, FakeModel


@pytest.fixture(autouse=True)
def _no_dotenv(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never read the real .env (bot token, admin ids, den URL)."""
    monkeypatch.setitem(Settings.model_config, "env_file", None)


@pytest.fixture(autouse=True)
def _isolated_state() -> Iterator[None]:
    get_settings.cache_clear()
    hub.reset()
    rel_worker.reset()
    toolset.configure(lambda ctx: get_tool_manager().active_tools(ctx))
    limiter.configure(max_concurrency=2, rpm=30, first_pause=0.01)  # no real 5 s pauses
    yield
    hub.reset()
    connection.reset()
    client.reset()
    agent.reset()
    inflight.reset()
    limiter.reset()
    bot.reset()
    analytics_cache.reset()
    system_logs.reset()
    tool_config.reset()
    toolset.reset()
    group_context.reset()
    social_worker.reset()
    memory_options.reset()
    chat_tools.options.reset()
    rel_options.store.reset()
    rel_worker.reset()
    toolbox_actions.reset()
    toolbox_fun.reset()
    toolbox_web.options.reset()
    toolbox_outreach.options.reset()
    den_public.reset()
    creator.configure(None)
    get_settings.cache_clear()


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        DATA_DIR=tmp_path / "data",
        TELEGRAM_BOT_TOKEN=None,
        NVIDIA_API_KEY=None,
        ALLOWED_HOSTS="testserver",
        CREATOR_TELEGRAM_ID=None,  # tests that need a creator set one
    )


@pytest.fixture
def db(settings: Settings) -> Path:
    """A migrated, empty ``hyena.db`` in a temp directory."""
    connection.configure(settings.DB_PATH)
    migrations.apply_migrations(backup_dir=settings.BACKUP_DIR)
    return settings.DB_PATH


@pytest.fixture
async def seeded(db: Path) -> Path:
    """``db`` with the seed persona and sampling stored."""
    await get_prompt_manager().ensure_seeded()
    return db


@pytest.fixture
def fake_model(monkeypatch: pytest.MonkeyPatch) -> FakeModel:
    fake = FakeModel()
    monkeypatch.setattr(client, "build_model", fake.model)
    return fake


@pytest.fixture
def fake_bot(monkeypatch: pytest.MonkeyPatch) -> FakeBot:
    fake = FakeBot()
    monkeypatch.setattr(bot, "get_bot", lambda: fake)
    return fake


def fake_sentiment(text: str) -> float:
    """Stands in for the local sentiment model: a few words decide the score."""
    lowered = text.casefold()
    if any(word in lowered for word in ("love", "thanks", "great", "nice")):
        return 0.8
    if any(word in lowered for word in ("hate", "stupid", "awful")):
        return -0.8
    return 0.0


@pytest.fixture(autouse=True)
def _no_sentiment_model(monkeypatch: pytest.MonkeyPatch) -> None:
    """Never load the real (500 MB) sentiment model in tests."""
    monkeypatch.setattr(rel_sentiment, "score", fake_sentiment)
