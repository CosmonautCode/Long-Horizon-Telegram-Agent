"""Error envelope returned by every failing API call."""

from __future__ import annotations

from pydantic import BaseModel

__all__ = ["ErrorBody", "ErrorEnvelope"]


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str | None = None


class ErrorEnvelope(BaseModel):
    error: ErrorBody
