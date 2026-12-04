"""Domain error → HTTP translation. This is the only place that maps errors to status codes."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.agent.llm_service.service import LlmError, LlmNotReady, LlmRateLimitedError
from app.agent.prompt_service.service import PromptNotSeeded
from app.agent.tool_service.service import ToolNotFound
from app.api.schemas.errors import ErrorBody, ErrorEnvelope
from app.foundation.database_service.service import (
    DatabaseError,
    ReadOnlyQueryError,
    RecordNotFound,
)
from app.insight.insight_service.service import InsightBusy, InsightError
from app.messaging.chat_service.service import ChatNotLeft, ConfirmationMismatch, TurnNotFound
from app.messaging.conversation_service.service import (
    ChatNotFound,
    MessageNotEditable,
    OutboxItemNotFound,
    OutboxItemNotPending,
)
from app.messaging.conversation_service.service import (
    ConfirmationMismatch as LeaveConfirmationMismatch,
)
from app.messaging.telegram_service.service import TelegramNotRunning, TelegramSendError
from app.messaging.user_service.service import ConfirmationMismatch as UserConfirmationMismatch
from app.messaging.user_service.service import UserNotFound
from app.mind.relationship_service.service import RelationshipNotFound
from app.mind.social_service.service import DiaryEntryNotFound, SoulEntryNotFound, TodoNotFound

__all__ = ["ERROR_STATUS", "install_error_handlers"]

logger = logging.getLogger(__name__)

# Most specific first: the first matching class wins.
ERROR_STATUS: list[tuple[type[Exception], int, str]] = [
    (ChatNotFound, 404, "chat_not_found"),
    (TurnNotFound, 404, "turn_not_found"),
    (UserNotFound, 404, "user_not_found"),
    (ToolNotFound, 404, "tool_not_found"),
    (RelationshipNotFound, 404, "relationship_not_found"),
    (SoulEntryNotFound, 404, "soul_entry_not_found"),
    (DiaryEntryNotFound, 404, "diary_entry_not_found"),
    (TodoNotFound, 404, "todo_not_found"),
    (OutboxItemNotFound, 404, "outbox_item_not_found"),
    (RecordNotFound, 404, "not_found"),
    (MessageNotEditable, 409, "message_not_editable"),
    (ChatNotLeft, 409, "chat_not_left"),
    (OutboxItemNotPending, 409, "outbox_item_not_pending"),
    (ConfirmationMismatch, 422, "confirmation_mismatch"),
    (UserConfirmationMismatch, 422, "confirmation_mismatch"),
    (LeaveConfirmationMismatch, 422, "confirmation_mismatch"),
    (ReadOnlyQueryError, 422, "query_refused"),
    (InsightBusy, 503, "model_busy"),
    (InsightError, 422, "insight_failed"),
    (ValueError, 422, "invalid_request"),
    (TelegramNotRunning, 503, "telegram_not_running"),
    (TelegramSendError, 502, "telegram_refused"),
    (LlmNotReady, 503, "model_not_ready"),
    (LlmRateLimitedError, 429, "model_rate_limited"),
    (LlmError, 502, "model_failed"),
    (PromptNotSeeded, 503, "prompt_not_seeded"),
    (DatabaseError, 503, "database_unavailable"),
]


def _status_for(exc: Exception) -> tuple[int, str]:
    for error_type, status, code in ERROR_STATUS:
        if isinstance(exc, error_type):
            return status, code
    return 500, "internal_error"


async def _handle(request: Request, exc: Exception) -> JSONResponse:
    status, code = _status_for(exc)
    if status >= 500:
        logger.error("Request %s failed: %s", request.url.path, exc)
    request_id = getattr(request.state, "request_id", None)
    body = ErrorEnvelope(error=ErrorBody(code=code, message=str(exc), request_id=request_id))
    return JSONResponse(status_code=status, content=body.model_dump())


def install_error_handlers(app: FastAPI) -> None:
    for error_type, _status, _code in ERROR_STATUS:
        app.add_exception_handler(error_type, _handle)
