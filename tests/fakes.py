"""Fakes for the two I/O boundaries: the hosted model and the Telegram ``Bot``.

Each fake mirrors the validation of the real class, so tests cannot pass on
input the real one would reject.
"""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

from pydantic_ai.messages import ModelRequest, TextPart, ToolReturnPart, UserPromptPart
from pydantic_ai.models.function import (
    AgentInfo,
    DeltaThinkingPart,
    DeltaToolCall,
    FunctionModel,
)
from telegram.error import BadRequest

from app.agent.prompt_service.models import ActivePrompt, Persona, Sampling

__all__ = ["FakeBot", "FakeModel", "make_prompt"]


class FakeModel:
    """Stands in for the NVIDIA endpoint through pydantic-ai's ``FunctionModel``.

    Streams optional reasoning, then the reply text. Like the real endpoint it
    rejects a request with no user message. Each ``(name, args)`` in
    ``tool_calls`` is called once, before the reply, if the run offers that tool.
    """

    def __init__(self):
        self.reply = "hello"
        self.reasoning: str | None = None
        self.delay = 0.0
        self.fail_with: Exception | None = None
        self.fail_times: int | None = None  # fail only this many calls, then answer
        self.fail_on_call: int | None = None  # fail only the call with this number (1-based)
        self.calls: list[tuple[list, AgentInfo]] = []
        self.tool_calls: list[tuple[str, dict]] = []
        self.active = 0
        self.max_active = 0

    async def stream(self, messages, info: AgentInfo):
        if not messages:
            raise ValueError("messages must not be empty")
        self.calls.append((messages, info))
        on_call = self.fail_on_call is None or len(self.calls) == self.fail_on_call
        if self.fail_with is not None and self.fail_times != 0 and on_call:
            if self.fail_times is not None:
                self.fail_times -= 1
            raise self.fail_with
        offered = {tool.name for tool in info.function_tools}
        answered = isinstance(messages[-1], ModelRequest) and any(
            isinstance(part, ToolReturnPart) for part in messages[-1].parts
        )
        if self.tool_calls and not answered and self.tool_calls[0][0] in offered:
            name, args = self.tool_calls.pop(0)
            yield {0: DeltaToolCall(name=name, json_args=json.dumps(args), tool_call_id="c1")}
            return
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        try:
            if self.reasoning:
                yield {0: DeltaThinkingPart(content=self.reasoning)}
            await asyncio.sleep(self.delay)
            yield self.reply
        finally:
            self.active -= 1

    def model(self) -> FunctionModel:
        return FunctionModel(stream_function=self.stream, model_name="fake-nemotron")

    def user_texts(self, call: int = -1) -> list[str]:
        """User and assistant texts the model saw in one call, in order."""
        messages, _info = self.calls[call]
        texts = []
        for message in messages:
            for part in message.parts:
                if isinstance(part, (UserPromptPart, TextPart)):
                    texts.append(part.content)
        return texts


class FakeBot:
    """Records sends. Rejects empty or over-long text like the Bot API does."""

    id = 999
    username = "yeena_bot"

    def __init__(self):
        self.sent: list[dict] = []
        self.actions: list[tuple[int, str]] = []
        self.bio = "hiker"
        self.description = "A pack of friends"
        self.member_count = 12
        self.edited: list[tuple] = []
        self.deleted: list[tuple] = []
        self.left: list[int] = []
        self.reactions: list[tuple[int, int, str]] = []
        self.polls: list[dict] = []
        self.stickers_sent: list[tuple] = []
        self.dice: list[tuple] = []
        self.pinned: list[tuple] = []
        self.answered: list[str] = []
        self.packs: dict[str, list[str]] = {"HyenaPack": ["😂", "😴", "😂"]}
        self.not_admin_in: set[int] = set()
        self.texts_by_id: dict[int, str] = {}  # tg message id -> text, for quote checks
        self.fail_send: Exception | None = None
        self._next_id = 1000

    async def send_message(self, *, chat_id, text, reply_parameters=None, reply_markup=None):
        if self.fail_send is not None:
            raise self.fail_send
        if not text or len(text) > 4096:
            raise BadRequest("Message text is empty or too long")
        quote = reply_parameters.quote if reply_parameters else None
        if quote and quote not in self.texts_by_id.get(reply_parameters.message_id, quote):
            raise BadRequest("Quote not found in the message")  # like Telegram
        self._next_id += 1
        reply_to = reply_parameters.message_id if reply_parameters else None
        buttons = None
        if reply_markup is not None:
            buttons = [b.callback_data for row in reply_markup.inline_keyboard for b in row]
        self.sent.append({"chat_id": chat_id, "text": text, "reply_to": reply_to,
                          "quote": quote, "buttons": buttons, "markup": reply_markup})  # fmt: skip
        return SimpleNamespace(message_id=self._next_id)

    async def set_chat_menu_button(self, *, chat_id=None, menu_button=None):
        self.menu_button = menu_button
        return True

    async def send_sticker(self, *, chat_id, sticker):
        self._next_id += 1
        self.stickers_sent.append((chat_id, sticker))
        return SimpleNamespace(message_id=self._next_id)

    async def send_dice(self, *, chat_id, emoji):
        if emoji not in {"🎲", "🎯", "🏀", "⚽", "🎳", "🎰"}:
            raise BadRequest("Invalid dice emoji")
        self._next_id += 1
        self.dice.append((chat_id, emoji))
        return SimpleNamespace(message_id=self._next_id, dice=SimpleNamespace(value=4))

    async def pin_chat_message(self, *, chat_id, message_id, disable_notification=False):
        if chat_id in self.not_admin_in:
            raise BadRequest("Not enough rights to pin a message")
        self.pinned.append((chat_id, message_id))

    async def get_sticker_set(self, name):
        if name not in self.packs:
            raise BadRequest("Stickerset_invalid")
        stickers = [
            SimpleNamespace(file_id=f"{name}-{i}", file_unique_id=f"u-{name}-{i}", emoji=emoji)
            for i, emoji in enumerate(self.packs[name])
        ]
        return SimpleNamespace(name=name, stickers=stickers)

    async def answer_callback_query(self, callback_query_id):
        self.answered.append(callback_query_id)

    async def send_chat_action(self, *, chat_id, action):
        self.actions.append((chat_id, action))

    async def get_chat(self, chat_id):
        return SimpleNamespace(id=chat_id, bio=self.bio, description=self.description)

    async def get_chat_member_count(self, chat_id):
        if chat_id > 0:
            raise BadRequest("Member count is for groups")
        return self.member_count

    async def edit_message_text(self, *, chat_id, message_id, text):
        if not text or len(text) > 4096:
            raise BadRequest("Message text is empty or too long")
        self.edited.append((chat_id, message_id, text))

    async def delete_message(self, *, chat_id, message_id):
        self.deleted.append((chat_id, message_id))

    async def set_message_reaction(self, *, chat_id, message_id, reaction):
        if len(reaction) != 1:
            raise BadRequest("Bots can set one reaction")
        self.reactions.append((chat_id, message_id, reaction[0].emoji))

    async def send_poll(
        self, *, chat_id, question, options, is_anonymous=True, type=None, correct_option_id=None
    ):
        if not question or not 2 <= len(options) <= 10:
            raise BadRequest("Poll needs a question and 2-10 options")
        if type == "quiz" and correct_option_id is None:
            raise BadRequest("Quiz needs a correct option")
        self._next_id += 1
        poll = {"chat_id": chat_id, "question": question, "options": list(options)}
        if type == "quiz":
            poll["correct"] = correct_option_id
        self.polls.append(poll)
        return SimpleNamespace(message_id=self._next_id)

    async def leave_chat(self, *, chat_id):
        if chat_id > 0:
            raise BadRequest("Bots cannot leave private chats")
        self.left.append(chat_id)


def make_prompt(persona: str = "Be kind.", history_turns: int = 3) -> ActivePrompt:
    return ActivePrompt(
        persona=Persona(name="Test", text=persona),
        sampling=Sampling(
            temperature=0.3,
            top_p=0.8,
            max_tokens=32,
            history_turns=history_turns,
            enable_thinking=False,
        ),
    )
