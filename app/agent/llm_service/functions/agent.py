"""Pydantic AI agents. Instructions come per run, so a persona change needs no rebuild.

Module-level state: one agent per tool set. A tool set is keyed by each tool's
name and description, so a description edited in the console builds a new agent.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic_ai import Agent, Tool

from app.agent.llm_service.functions import client as llm_client

__all__ = ["get_agent", "reset"]

_agents: dict[tuple[tuple[str, str], ...], Agent] = {}


def reset() -> None:
    _agents.clear()


def get_agent(tools: Sequence[Tool]) -> Agent:
    key = tuple((tool.name, tool.description or "") for tool in tools)
    agent = _agents.get(key)
    if agent is None:
        agent = Agent(model=llm_client.build_model(), tools=list(tools), deps_type=object)
        _agents[key] = agent
    return agent
