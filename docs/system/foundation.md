# `app/foundation/`: what every other service stands on

Four services with no knowledge of Telegram, the model or Yeena's mind. Any service may import
them. Nothing here imports a service from another group.

| Service | One-line job |
|---|---|
| `common_service` | The shared kernel: small leaf modules and the contracts between services |
| `database_service` | `hyena.db`: connection, migrations, repositories, backups |
| `events_service` | Live events for the console (server-sent events) |
| `system_service` | Health, logs, backups, retention, the audit log, provider checks |

## common_service

No facade and no state worth naming; it exists so cross-cutting pieces have one home.

| Module | What it is |
|---|---|
| `clock.py` | `now_ms()`: every timestamp in the system is milliseconds since 1970 |
| `creator.py` | The creator's Telegram id (from `TLLMX_CREATOR_TELEGRAM_ID`), the trust floor (80), and the fixed "only the marked creator made you" rule |
| `text_budget.py` | Token estimates and `fit_lines`, used to cut prompt layers to their budgets |
| `mathstats.py` | Percentiles and small statistics for analytics |
| `hf_models.py` | Loads Hugging Face models from the local cache first (embeddings, sentiment) |
| `tool_options.py` | `OptionStore`: the per-tool settings each service reads at call time |
| `models/tools.py` | `ToolSpec`, `ToolContext` (who and where a reply is for), `ToolActions` (what a tool may do in Telegram) |
| `models/prompt_layers.py` | The nine prompt layers (`LAYER_ORDER`), `PromptLayers`, `ComposedPrompt` |
| `models/outreach.py` | `OutreachPolicy` and `OutreachResult` for messaging other chats |

## database_service

`app/data/hyena.db`, SQLite in WAL mode. All blocking work runs in a thread; every repository is
async and stateless.

- **Migrations** (`migrations/sql/0001`–`0010`): applied in order at start-up, each with a
  checksum, inside one transaction. A backup is taken before new migrations run.

  | # | Adds |
  |---|---|
  | 0001–0003 | chats, users, messages, turns, prompts, settings, audit, tags, scheduling, the console tables |
  | 0004 | tool calls per turn |
  | 0005 | relationships and their history, message sentiment |
  | 0006 | soul entries, the append-only diary, aliases, to-do lists |
  | 0007 | stickers, button prompts, time zones, follow-ups |
  | 0008 | the Outbox, person-to-person links, outreach switches |
  | 0009 | sticker pack descriptions and labels |
  | 0010 | daytime diary entries and how far each entry covers |

- **Repositories** (`repositories/`): one per table or query family (`chats`, `messages`,
  `turns`, `users`, `relationships`, `diary`, `soul`, `todos`, `outbox`, `person_links`,
  `graph_queries`, `den`, …). Composition root: `get_<name>_repository()` in `__init__.py`.
- **Read-only access** (`functions/readonly.py`): the connection the "Ask your data" feature
  uses; it cannot write.
- **Backups** (`functions/backup.py`): online SQLite backups into `app/data/backups/`.

The long-term memory store is a separate file, `memory_store.db`, owned by
`app/mind/memory_service`.

## events_service

An in-process hub (`functions/hub.py`) that keeps the last events in a ring buffer and fans them
out to subscribers by topic (`chat:<id>`, `chats`, `outbox`, `system`). `functions/sse.py`
streams them to the browser; on reconnect the browser sends `Last-Event-ID` and missed events
are replayed (or a `resync` is sent).

Events the console listens to: `message.created/updated/feedback`, `turn.queued/started/
completed/failed/cancelled`, `turn.text.delta`, `turn.reasoning.delta`, `chat.updated/
removed/needs_attention`, `outbox.changed`, `system.status`. Every console page refreshes on
these (`app/web/static/js/core/autorefresh.js`).

## system_service

The System page's back end: component health (database, model provider, Telegram), the log
buffer (`functions/logs.py`, also used by the live Logs tab), backups, retention clean-up
(dry run first), the audit log, and an on-demand provider check. `log_redaction.py` masks the
bot token and API keys in every log line before it is stored or shown.
