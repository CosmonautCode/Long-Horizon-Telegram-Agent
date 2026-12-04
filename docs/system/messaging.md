# `app/messaging/`: from Telegram to a stored reply

| Service | One-line job |
|---|---|
| `telegram_service` | The bot's connection: receive updates, normalise them, send things |
| `conversation_service` | The message flow: store, decide, reply, tools' actions, schedules, the Outbox |
| `chat_service` | The console's view of chats: browse, search, annotate, export, inspect; chat tools |
| `user_service` | The console's view of people: access, notes, time zone, privacy deletion |

## The path of one message

```
Telegram update
   │  telegram_service: handlers → normalize.to_inbound (text, sticker, mentions, reply)
   v
conversation_service.handle_inbound
   1 stickers.described     describe a sticker with its pack description and label
   2 ingest                 store the chat, the sender and the message
   3 admin command?         /hyena_* for admin ids only, answered without the model
   4 /den?                  the Mini App button, answered without the model
   5 relationships.observe  queue sentiment scoring (never delays the reply)
   6 decide                 answer or ignore, first rule wins (below)
   7 reply                  turn → prompt context → llm.generate (tools act through ChatActions)
                            → store the reply → send (with quote, if any) → publish events
```

**Decide** (`functions/decide.py`): empty → ignore; from a bot → ignore; in a group and not
@mentioned (or a join, button tap or follow-up) → ignore; blocked user → ignore; bot paused →
ignore; chat stopped, paused or manual → ignore; otherwise answer. Ignored messages are still
stored, with the reason.

**Prompt context** (`functions/prompt_context.py`): builds, once per reply, the "where" and
"who" layers and asks `social_service` for the rest. The Prompt composer uses the same code.

## telegram_service

- `bot.py`: polling, with the update types the bot needs (`message`, `my_chat_member`,
  `message_reaction`, `callback_query`); warns when group privacy mode hides messages.
- `normalize.py`: Telegram objects → `InboundMessage` (text or "[sticker 😂, pack X]", who,
  where, whether the bot was mentioned).
- `events.py`: reactions, button taps, joins and leaves → typed events.
- `send.py`, `media.py`, `manage.py`: text (split, with quote fallback), stickers, dice,
  buttons, pins, polls, reactions, leaving a group.
- `menu.py`: the den Mini App's menu button and the `/den` button.

## conversation_service

| Concern | Modules |
|---|---|
| The flow | `handle.py`, `ingest.py`, `decide.py`, `reply.py`, `turn_outcome.py`, `typing.py` |
| What tools do in Telegram | `actions.py` (`ChatActions`: react, remind, poll, sticker, dice, buttons, pin, follow-up, message another chat) |
| Messaging other chats | `outreach.py` (find the target, checks, attribution), `outbox.py` (queue, approve, reject, expire, deliver) |
| Telegram events | `telegram_events.py` (reactions → feedback and feeling, button taps and follow-ups as messages), `membership.py` (joined, left, welcomes) |
| Operator | `control.py` (modes, pause, stop, leave), `operator.py` (send, edit, delete as the bot), `drafts.py`, `admin_commands.py` |
| Scheduling | `scheduler.py` (reminders and follow-ups, checked every 15 seconds) |
| Recovery | `recovery.py` (marks replies left running by a crash as failed) |

### Messaging other chats (the Outbox)

`message_chat(to, text, why, on_request)`. Checks in order: the target is reachable (a DM on
record or a group he is still in), not the current chat, not left, not manual, not blocked or
dangerous, has not opted out ("Don't message first"), within the daily and hourly caps, not
hostile (local sentiment), and (for his own ideas) not quoting a private DM. A request counts
only if the asker named the target in their last few messages; then the code prefixes
`<name> asked me to pass this on: "…"`. Every message waits in the Outbox (Tools → Inbox)
unless the global wait is off or the target chat is set to "straight away".

## chat_service

The Chats page and its drawer: the list with filters and tags, the transcript, the turn
inspector (prompt layers, tool calls, timings), exports (JSON, Markdown, CSV), deleting
history, removing left chats. Also three model tools:

- `search_chat(query, chat?)` and `chat_recap(hours, chat?)`: this chat by default; with
  `chat` (a person's or group's name), another chat he is in. Never a left chat, never for a
  wary or dangerous asker, never a private DM from outside it (`functions/other_chat.py`).
- `who_is(name)`: anyone he has met, with their connections.

## user_service

The Users page: the list with counts, one person's detail, access (default, allowed, blocked),
notes, time zone, "Don't message first", and deleting a person's data on request (messages,
the turns they started, relationship, aliases, links).
