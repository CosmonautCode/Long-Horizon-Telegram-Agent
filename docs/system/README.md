# How the system works

The **Long Horizon Telegram Agent**: Yeena is a spotted hyena who lives in Telegram chats, with
Savana Control Desk as his control panel. This folder explains how he works: one
document per folder of `app/`, and one for the memory architecture, which is the heart of it.

**Start with [memory_architecture.md](memory_architecture.md).**

| Document | Covers |
|---|---|
| [memory_architecture.md](memory_architecture.md) | The nine prompt layers, the stores, how memories get in, self-care, relationships, privacy, and why it works |
| [foundation.md](foundation.md) | `app/foundation/`: the shared kernel, the database, live events, system health |
| [agent.md](agent.md) | `app/agent/`: the model, prompts, which tools a reply gets, the toolbox |
| [messaging.md](messaging.md) | `app/messaging/`: Telegram, the path of one message, the Outbox, chats, users |
| [mind.md](mind.md) | `app/mind/`: memory store, relationships, social memory (the code map) |
| [insight.md](insight.md) | `app/insight/`: analytics, the knowledge graph, AI insights, the den Mini App |
| [api_and_web.md](api_and_web.md) | `app/api/` and `app/web/`: the console and the den site |

## The whole system on one page

```
 Telegram ──updates──> messaging/telegram_service ──> messaging/conversation_service
                                                        │ store, decide, reply
                                                        v
            ┌──────────────── agent/llm_service ◄────── prompt context
            │  model + tools          ▲                 (where, who)
            │                         │ the nine layers
            v                         │
 agent/tool_service ──> tools   mind/social_service ──> mind/memory_service   (memory_store.db)
   (per level)                   (soul, roster,     ──> mind/relationship_service
                                  memories, diary,
                                  to-do, worker)
                                         │
                                         v
                              foundation/database_service  (hyena.db)
                              foundation/events_service ──> console pages, live

 console  127.0.0.1:8080  app/api/routes + app/web          (you)
 den      127.0.0.1:8100  app/api/den + app/web/den  ──> Cloudflare Tunnel ──> Telegram Mini App
```

## House rules for the code

The code follows the facade service-layer style in `AGENTS.md`:

- **Four layers**, talking downward only: API routers → one facade per service (no state) →
  function modules (the logic, one concern each) → data (schemas and repositories).
- **Groups**: every service sits in one of five folders (`foundation`, `agent`, `messaging`,
  `mind`, `insight`). Only `main.py` and `config.py` sit at the root of `app/`.
- **Checked by a test**: `tests/test_architecture.py` fails on upward imports, imports inside
  functions, a service importing another's functions, missing `__all__`, files over 250 lines,
  loose files at the root of `app/`, and services outside a group folder.

## Running it

```
uv run python -m app.main          # or run_app.bat
```

Settings come from `.env` (prefix `TLLMX_`): the bot token, the NVIDIA key, admin ids, and
optionally `DEN_PORT`, `DEN_URL`, `DEN_LINK` for the Mini App. Data lives in `app/data/`
(`hyena.db`, `memory_store.db`, `backups/`).
