"""Routers. ``main.create_app`` includes every router listed here."""

from app.api.routes import (
    annotations,
    chats,
    control,
    events,
    graph,
    health,
    insights,
    operator,
    pages,
    prompts,
    relationships,
    social,
    system,
    tools,
)

__all__ = ["ROUTERS"]

ROUTERS = [
    health.router,
    events.router,
    chats.router,
    control.router,
    operator.router,
    annotations.router,
    prompts.router,
    relationships.router,
    social.router,
    graph.router,
    insights.router,
    system.router,
    tools.router,
    pages.router,
]
