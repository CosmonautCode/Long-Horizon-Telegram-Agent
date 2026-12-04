# `app/agent/`: how Yeena thinks and acts

The model, what it is told, and what it can do.

| Service | One-line job |
|---|---|
| `llm_service` | Talk to the model: compose the prompt, run it with tools, stream, limit, retry |
| `prompt_service` | The persona and sampling settings, versioned, plus per-chat prompts and nudges |
| `tool_service` | Which tools a reply gets, their settings, and usage records |
| `toolbox_service` | The general tools: time, dice, lookups, Telegram actions, messaging other chats |

## llm_service

The model is NVIDIA Nemotron (`TLLMX_LLM_MODEL`) at an OpenAI-compatible endpoint, run through
pydantic-ai.

```
GenerationRequest ──> instructions.compose_layers ──> agent (pydantic-ai, tools) ──> stream
  (user text, prompt,      (the nine layers, see                │                      │
   history, layers,         memory_architecture.md)             v                      v
   tool run)                                              tool calls            text and reasoning
                                                          recorded               deltas to the console
```

- **`instructions.py`**: the only place the system prompt is built. The composer uses it too.
- **`limiter.py`**: at most `LLM_MAX_CONCURRENCY` (8) calls at once and `LLM_RATE_LIMIT_RPM`
  (20) a minute. After a rate-limit answer (429) it pauses 5 s, doubling to 60 s, and resets on
  success. Background work checks the limiter and waits if replies need the slots.
- **`generate.py`**: a reply is tried again up to 3 times after a 429, but only if nothing was
  streamed yet. Background jobs are not retried.
- **`toolset.py`**: asks `tool_service` (through a provider registered in `main.py`, so there
  is no import cycle) for the tools of this reply.
- **`inflight.py`**: running replies, so the console's "Stop now" can cancel them.

## prompt_service

- **Persona and sampling versions** (`versions.py`): every save is a new version; one is
  active. Seed: `seed/yeena.md`.
- **Per chat** (`chat_prompts.py`): a prompt that adds to or replaces the persona, a one-shot
  nudge for the next reply, and sampling overrides.
- **`active.py`**: `ActivePrompt`, what a reply in a given chat uses right now.

## tool_service

`ToolManager` gathers `ToolSpec`s from five sources (memory, chat, relationships, social,
toolbox) and decides per reply (`functions/active.py`):

- the master switch and each tool's on/off switch (Tools page);
- the sender's level: **dangerous** gets no tools, **wary** only tools marked for wary people;
- the description the model sees (editable), and option values (limits per tool).

Every call is stored per turn (`tool_calls`) and shown in the turn inspector and on the Tools
page.

## toolbox_service

| Group | Tools |
|---|---|
| Simple (no outside calls) | `current_time`, `roll_dice`, `flip_coin`, `pick_one`, `calculate` |
| Lookups (free, no key, fixed hosts) | `weather`, `wikipedia`, `convert_currency`, `define`, `trivia_question` |
| Telegram actions | `send_dice`, `quote`, `send_sticker`, `react`, `remind`, `make_poll`, `ask_with_buttons`, `pin`, `follow_up` |
| Other chats | `message_chat`: send to a person or group, through the Outbox |

A tool never touches Telegram directly. It calls `ToolRun.actions` (`ToolActions`), which the
conversation domain implements for the chat being answered. `message_chat` reads its limits
(Outbox wait, per person per day, per hour, hostility limit) and hands over to
`conversation_service/functions/outreach.py`.

Tools owned by other services: memory (`save_memory`, `search_memories`, `list_memories`,
`delete_memory`), chat (`search_chat`, `chat_recap`, `who_is`), relationships (`relationship`:
how he feels about someone), social (`propose_soul_entry`, `write_diary`, `search_diary`, `assign_relationship`,
`note_alias`, `note_connection`, `set_timezone`, `time_for`).
