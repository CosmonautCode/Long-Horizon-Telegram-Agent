"""One tool call the model made during a reply, as stored in ``tool_calls``."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

__all__ = ["ToolCallRecord"]


class ToolCallRecord(BaseModel):
    """``outcome``: ``success``, ``retried`` (the tool asked the model to try again) or
    ``no_result`` (the run ended before the tool answered)."""

    model_config = ConfigDict(frozen=True)

    tool_name: str
    tool_call_id: str | None = None
    args_json: str | None = None
    result_text: str | None = None
    outcome: Literal["success", "retried", "no_result"] = "success"
