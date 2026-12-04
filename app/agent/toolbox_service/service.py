"""ToolboxManager facade: simple tools, free outside lookups and Telegram action tools."""

from __future__ import annotations

from app.agent.toolbox_service.functions import actions as toolbox_actions
from app.agent.toolbox_service.functions import catalog as toolbox_catalog
from app.agent.toolbox_service.functions import outreach_tool as toolbox_outreach
from app.agent.toolbox_service.functions import web as toolbox_web
from app.foundation.common_service.models.tools import ToolSpec

__all__ = ["ToolboxManager"]


class ToolboxManager:
    """Offers the toolbox tools to the tool service; stateless."""

    def tool_specs(self) -> list[ToolSpec]:
        return toolbox_catalog.tool_specs()

    def set_tool_options(self, values: dict[str, dict[str, int]]) -> None:
        toolbox_web.options.set(values)
        toolbox_actions.options.set(values)
        toolbox_outreach.options.set(values)

    async def close(self) -> None:
        await toolbox_web.close()
