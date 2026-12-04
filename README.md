# Long Horizon Telegram Agent

[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Status](https://img.shields.io/badge/status-active-brightgreen.svg)](https://github.com/CosmonautCode/LongHorizonTelegramBot)
[![Made with UV](https://img.shields.io/badge/made%20with-uv-ff69b4.svg)](https://github.com/astral-sh/uv)
[![Built on Pydantic AI](https://img.shields.io/badge/built%20on-pydantic--ai-orange.svg)](https://ai.pydantic.dev/)

A **self-contained, long-horizon memory agent** for Telegram. The agent, **Yeena**, is a spotted hyena who lives in Telegram chats, answers with NVIDIA's hosted **[Nemotron](https://build.nvidia.com/)** model through **[Pydantic AI](https://ai.pydantic.dev/)**, and remembers people across every chat and over weeks: who they are, how he feels about them, what they told him, and what happened today. He keeps a diary, saves memories by himself, compresses old ones without losing them, and builds relationships that change with every conversation.

It ships with **Savana Control Desk**, a web control panel for watching conversations live, steering the agent, approving what he wants to do, and seeing it all as analytics and a knowledge graph.

Every part of his mind (identity, people, long-term memory, diary, relationships, to-do) is a first-class layer of his prompt, built the same way for every reply and visible in the console.

<!-- SCREENSHOT: the Overview page (Yeena's den) -->
![Overview](docs/media/overview.png)

---

## Features

- **Long-horizon memory**: Nine prompt layers per reply (soul, rules, tools, where, who, people, memories, recently, to-do), each with its own budget. Based on the Emergence World memory architecture.
- **Remembers people across chats**: A roster of everyone he has met, with trust level, feeling, nicknames and how people relate to each other, in every chat.
- **Long-term memories with provenance**: Every fact keeps who said it, where, and who it is about. Semantic search with local embeddings.
- **Saves memories by himself**: When a conversation goes quiet, lasting facts are picked out and saved, skipping anything he already knows.
- **A diary of his days**: Daytime entries for busy chats, a nightly entry for the rest, plus "Today so far" so he always knows what he has been up to.
- **Self-care**: Old memories are compressed into summaries; the originals are archived, never deleted.
- **Relationships in code**: Trust (six levels from dangerous to trusted), feeling and mood per person, scored by a local sentiment model and capped per review and per day. Dangerous people are blocked.
- **Privacy rules**: Memory is shared across chats, but private DMs are never retold, and the numbers are never shown to people.
- **36 tools**: Memory, chat history (this chat or another he is in), weather, Wikipedia, currency, dictionary, trivia, dice, stickers, polls, buttons, pins, reminders, follow-ups and more, offered by trust level.
- **Messaging other chats**: He can pass a message on or reach out himself; every message waits in an approval Outbox unless you let it through.
- **Telegram features**: Stickers with pack descriptions, animated dice, reactions as feedback, quoting, quiz polls, tappable buttons, welcomes, group context.
- **Knows his creator**: Matched by Telegram id only; nobody else can claim it.
- **Control panel (Savana Control Desk)**: Live chats and transcripts, a turn inspector, the exact prompt of any reply, prompts and versions, tools, users, memory, diary, analytics, a zoomable knowledge graph and system health. Every page updates live.
- **Yeena's den Mini App**: A phone-sized, read-only den inside Telegram, on its own port, published through Cloudflare Tunnel.
- **House-style architecture**: Facade service layer, 18 services in 5 groups, every file under 250 lines, enforced by an architecture test.

---

## Quick Start

```bash
# Clone and enter the project
git clone https://github.com/CosmonautCode/LongHorizonTelegramBot.git
cd LongHorizonTelegramBot

# Install dependencies (creates a .venv from pyproject.toml + uv.lock)
uv sync

# Add your settings: copy the example, then fill in the token, key and your Telegram id
cp .env.example .env

# Run the agent, the control panel and (if enabled) the den
uv run python -m app.main

# Or use the batch file
run_app.bat
```

Then open the control panel, Savana Control Desk, at **http://127.0.0.1:8080**.

**Requirements:**
- Python 3.11+
- [UV](https://github.com/astral-sh/uv) package manager
- A Telegram bot token from [@BotFather](https://t.me/BotFather)
- An NVIDIA API key from [build.nvidia.com](https://build.nvidia.com/)

The local models (MiniLM embeddings and the RoBERTa sentiment model, about 600 MB) download once on first use and then load from the local cache.

> **Privacy:** chat text and the sender's name, @username and bio go to NVIDIA's API to produce each reply. Memories, embeddings, sentiment and all data stay on this machine.

New here? The step-by-step **Setup Guide** below takes you from nothing to a bot answering in Telegram.

---

## Setup Guide

### 1. Install the tools
- **Python 3.11+**: [python.org](https://www.python.org/downloads/). `uv` can also fetch it for you.
- **uv**: on Windows `powershell -c "irm https://astral.sh/uv/install.ps1 | iex"`, on macOS or Linux `curl -LsSf https://astral.sh/uv/install.sh | sh`.
- **Git**: [git-scm.com](https://git-scm.com/downloads).

### 2. Get the code
```bash
git clone https://github.com/CosmonautCode/LongHorizonTelegramBot.git
cd LongHorizonTelegramBot
uv sync
```

### 3. Create your Telegram bot
1. In Telegram, open [@BotFather](https://t.me/BotFather) and send `/newbot`. Pick a name and a username ending in `bot`.
2. Copy the **token** it gives you (it looks like `123456789:AA...`). Keep it secret.
3. For groups: send `/setprivacy`, pick your bot, choose **Disable**. Then add the bot to the group again (Telegram only applies the change to new members). In groups the bot answers when someone @mentions it.

### 4. Get an NVIDIA API key
Sign in at [build.nvidia.com](https://build.nvidia.com/), open any model page and choose **Get API Key**. The key starts with `nvapi-`.

### 5. Find your Telegram user id
Message [@userinfobot](https://t.me/userinfobot); it replies with your numeric id. You use it to become the bot's admin and creator.

### 6. Fill in `.env`
Copy the example and edit it:

```bash
cp .env.example .env        # Windows: copy .env.example .env
```

```env
TLLMX_TELEGRAM_BOT_TOKEN=123456789:AA...
TLLMX_NVIDIA_API_KEY=nvapi-...
TLLMX_ADMIN_TELEGRAM_IDS=111111111      # your id from step 5
TLLMX_CREATOR_TELEGRAM_ID=111111111     # your id again
TLLMX_CREATOR_NAME=YourName             # used in "I was made by YourName"
```

### 7. Start it
```bash
uv run python -m app.main       # or run_app.bat on Windows
```

On the first start it creates `app/data/hyena.db`, seeds the persona, and downloads the two local models (about 600 MB, once). Check that:

- the log says `Telegram is polling`;
- **http://127.0.0.1:8080** opens the control panel, and its top bar shows **model ready** and **telegram polling**.

### 8. Say hello
Send your bot a DM. The reply streams into the **Chats** page as it is written. From there:

- **Prompts**: change the persona (name, voice, personality), the sampling settings and the soul.
- **Tools**: switch tools on or off and set their limits.
- **Memory**: set the memory budgets, the diary and auto-save.

### 9. Optional: the den Mini App
Set `TLLMX_DEN_PORT`, publish that port with Cloudflare Tunnel, set `TLLMX_DEN_URL`, and restart.

### Troubleshooting

| You see | Do this |
|---------|---------|
| Top bar: **model unconfigured** or **auth_failed** | Check `TLLMX_NVIDIA_API_KEY`; test it with `uv run python -m scripts.nvidia_probe` |
| Top bar: **telegram failed** | Check `TLLMX_TELEGRAM_BOT_TOKEN`; only one copy of the bot may run at a time |
| The bot ignores a group | @mention it; if it still sees nothing, disable privacy mode (step 3) and add it again |
| Replies say the bot is busy | The free NVIDIA tier is rate-limited; lower `TLLMX_LLM_RATE_LIMIT_RPM` or wait a minute |
| A message shows as *ignored* in Chats | The reason is shown on the message (not mentioned, paused, manual, blocked) |

---

## How His Memory Works

Every reply's system prompt is built from nine layers, always in the same order. The stable parts come first and are never cut; the parts that grow are trimmed from the oldest end.

```
 1 soul      persona + approved soul entries              never cut       identity
 2 rules     creator rule + this chat's prompt + note
 3 tools     the tools this reply may use                                 abilities
 4 where     this group (up to 50 people) or a DM                         situation
 5 who       the sender's profile + how he feels about them
 6 people    everyone he knows, from every chat          1000 tokens      social memory
 7 memories  long-term facts with who said them          2500 tokens      long-term memory
 8 recently  today so far + last 24 h of diary            800 tokens      episodic memory
 9 todo      your global and per-chat lists               400 tokens      intentions
   then the chat's recent turns (6 by default), then the new message
```

How memories get in:

1. **During a reply**: he saves facts, nicknames, how people are connected, and diary notes with his tools.
2. **When a chat goes quiet**: the background worker picks out up to five lasting facts and saves the new ones.
3. **Through the day**: busy chats get diary entries; a nightly entry covers the rest.
4. **Every message**: a local sentiment model scores it; every 15 messages the model reviews the person's trust and feeling.
5. **When memory fills up**: self-care compresses the oldest memories per person into summaries and archives the originals.

The full design is in [`docs/system/memory_architecture.md`](docs/system/memory_architecture.md).

---

## Relationships

Each person has numbers kept in code; the model only proposes changes.

| Number | Range | Changes by |
|--------|-------|------------|
| **Trust** | 0-100 in six levels: dangerous, wary, stranger, acquaintance, friend, trusted | Reviews (+5/-10 each, +8/-20 a day), fading toward 35 after 30 silent days |
| **Feeling** | -100 to +100, his affection | Reviews, reactions on his messages, their mood over time |
| **Mood** | -1 to +1, their sentiment toward him | A moving average of the local sentiment model |

The level decides what he may do for someone: dangerous people are blocked and get no tools, wary people only the harmless ones.

---

## The Control Panel: Savana Control Desk

The agent runs on its own; the panel is where you watch and steer it. It listens on `127.0.0.1` only and is never published.

<!-- SCREENSHOT: the Chats page with a transcript and the drawer open -->
<!-- ![Chats](docs/media/chats.png) -->

| Page | Shows |
|------|-------|
| **Overview** | Yeena's den: his pixel portrait, what he said last, today's tallies, his pack, fun facts |
| **Chats** | Every chat, the live transcript with streaming replies, the turn inspector, and the drawer (control, prompt, info, to-do, Outbox, data) |
| **Search** | Every message, by words, with filters |
| **Analytics** | Traffic, heatmap, performance, tokens, reliability, engagement, feedback, relationships, compare, and the **Graph** |
| **Prompts** | Persona and sampling versions, soul entries to approve, the global to-do list, relationship guidance |
| **Prompt composer** | The exact prompt any reply would get, layer by layer, with sizes |
| **Tools** | Every tool in tables by area, with tick boxes and settings; the **Inbox** tab for messages to other chats |
| **Users** | People, their relationship, access, notes, time zone, opt-outs |
| **Memory** | Long-term memories with provenance, archive and restore, and the memory settings |
| **Diary** | Every diary entry, and "Write diary now" |
| **System** | Health, live logs, backups, retention, the audit log, and "Ask your data" |

<!-- SCREENSHOT: Analytics > Graph (the knowledge graph) -->
<!-- ![Knowledge Graph](docs/media/graph.png) -->

<!-- SCREENSHOT: the Prompt composer -->
![Prompt Composer](docs/media/composer.png)

---

## Yeena's Den (Telegram Mini App)

A read-only, phone-first den people open from the bot's menu button, `/den`, or a link in a group. It shows safe numbers only (no other people's names, no message text) and a card where Yeena tells the viewer how he sees them, in words. It runs as a separate small site on `127.0.0.1:8100`, checks Telegram's signed sign-in data on every request, and is published with Cloudflare Tunnel. The console itself is never exposed.

<!-- SCREENSHOT: the den inside Telegram -->
<!-- ![Den Mini App](docs/media/den.png) -->

---

## Directory Structure

```
LongHorizonTelegramBot/
├── app/
│   ├── main.py                        # Entry point: starts the agent, the control panel and the den
│   ├── config.py                      # Every setting (pydantic-settings, TLLMX_ prefix, .env)
│   ├── agent/                         # How Yeena thinks and acts
│   │   ├── llm_service/               # The model: prompt layers, tools, streaming, rate limits
│   │   ├── prompt_service/            # Persona and sampling versions, per-chat prompts (seed/)
│   │   ├── tool_service/              # Which tools a reply gets, settings, usage records
│   │   └── toolbox_service/           # Lookups, Telegram actions, messaging other chats
│   ├── api/                           # HTTP layer
│   │   ├── routes/                    # Console routers: chats, control, prompts, social, tools, ...
│   │   ├── schemas/                   # Request and response bodies
│   │   ├── den/                       # The Mini App site: app, server, client log
│   │   ├── dependencies.py            # Hands each router its service
│   │   ├── errors.py                  # Domain errors -> HTTP status codes
│   │   ├── middleware.py              # Request ids
│   │   └── security.py                # Host allowlist, same-origin writes, admin token
│   ├── data/                          # hyena.db, memory_store.db, backups/ (git-ignored)
│   ├── foundation/                    # What every service stands on
│   │   ├── common_service/            # Shared kernel: clock, creator, budgets, contracts (models/)
│   │   ├── database_service/          # hyena.db: connection, migrations/, repositories/, backups
│   │   ├── events_service/            # Live events for the console (SSE)
│   │   └── system_service/            # Health, logs, retention, audit, log redaction
│   ├── insight/                       # Reporting
│   │   ├── analytics_service/         # Overview den, analytics views, knowledge graph
│   │   ├── den_service/               # The Mini App's sign-in check and safe view
│   │   └── insight_service/           # AI chat summaries and "Ask your data"
│   ├── messaging/                     # From Telegram to a stored reply
│   │   ├── chat_service/              # Chats for the console, chat history tools
│   │   ├── conversation_service/      # Store, decide, reply, tool actions, schedules, the Outbox
│   │   ├── telegram_service/          # Polling, normalising updates, sending, menu button
│   │   └── user_service/              # People, access, opt-outs, privacy requests
│   ├── mind/                          # What Yeena knows and feels
│   │   ├── memory_service/            # Long-term memories with embeddings (memory_store.db)
│   │   ├── relationship_service/      # Trust, levels, feeling, mood, reviews, sentiment
│   │   └── social_service/            # Prompt layers, soul, diary, roster, auto-save, self-care
│   └── web/                           # Front ends (no build step)
│       ├── templates/                 # One HTML page per console page
│       ├── static/                    # css/, js/core/, js/pages/, vendor/ (Chart.js)
│       └── den/                       # The Mini App page: den.html, den.css, den.js, boot.js
├── docs/
│   ├── system/                        # How the system works: one doc per folder + memory architecture
│   ├── plans/                         # The numbered build plans (01-10)
│   ├── media/                         # Screenshots for this README
│   ├── 11_multi_bot_plan.md           # Next: many bots, one control desk
│   ├── overview.md                    # The original review and rebuild overview
│   └── tracking.md                    # Task tables and the verification log
├── scripts/
│   ├── nvidia_probe.py                # Check the NVIDIA key and model
│   ├── den_try.py                     # Ask the local den for real data as a given person
│   └── import_admin_db.py             # One-off import from the first attempt's database
├── tests/                             # pytest suite: agent/, api/, foundation/, insight/,
│   ├── conftest.py                    #   messaging/, mind/ mirror app/; fixtures and fakes
│   ├── fakes.py                       # Fake model and fake Telegram bot
│   └── test_architecture.py           # The house-style rules, checked on every module
├── Agents.md                          # Code style and workflow rules for AI assistants
├── .env.example                       # Settings template: copy to .env
├── pyproject.toml                     # Project metadata and dependencies
├── uv.lock                            # Locked dependency versions
├── .python-version                    # Python 3.11
├── run_app.bat                        # uv sync + run
└── README.md                          # This file
```

---

## Configuration

Settings live in [`app/config.py`](app/config.py) and are read from `.env` in the project root, with the prefix `TLLMX_`. [`.env.example`](.env.example) lists them all.

### Required
```env
TLLMX_TELEGRAM_BOT_TOKEN=123456:ABC...   # from @BotFather; without it Telegram stays off
TLLMX_NVIDIA_API_KEY=nvapi-...            # from build.nvidia.com
```

### Bot and console
```env
TLLMX_ADMIN_TELEGRAM_IDS=111111111        # may use /hyena_stop, /hyena_pause 2h, /hyena_resume, /hyena_manual
TLLMX_CREATOR_TELEGRAM_ID=111111111       # the person who made him (by id only)
TLLMX_CREATOR_NAME=YourName               # for the soul entry "I was made by YourName"
TLLMX_WEB_PORT=8080                       # the console, on 127.0.0.1
TLLMX_TIMEZONE=Europe/London              # "today" for the diary and current_time
```

### Model and limits
```env
TLLMX_LLM_MODEL=nvidia/nemotron-3-ultra-550b-a55b
TLLMX_LLM_MAX_CONCURRENCY=8
TLLMX_LLM_RATE_LIMIT_RPM=20
TLLMX_LLM_BACKOFF_SECONDS=5.0             # first pause after a 429, doubles up to 60 s
```

### Yeena's den (optional)
```env
TLLMX_DEN_PORT=8100                       # the Mini App site, on 127.0.0.1
TLLMX_DEN_URL=https://den.example.com/    # its public HTTPS address; sets the menu button
TLLMX_DEN_LINK=https://t.me/<bot>/<app>   # from BotFather /newapp, for groups
```

Memory budgets, the roster size, diary and auto-save timing are set on the console's **Memory** page; tools and their limits on the **Tools** page; the persona on the **Prompts** page.

---

## Development

- Start from [`app/main.py`](app/main.py); the code follows the facade service layer in [`Agents.md`](Agents.md): API routers, one stateless facade per service, function modules, data.
- [`docs/system/`](docs/system/) explains every folder; [`docs/tracking.md`](docs/tracking.md) the progress and verification log.
- Run the checks:

```bash
uv run pytest                 # 347 tests, including the architecture rules
uv run ruff check app tests
uv run python -m scripts.nvidia_probe     # check the NVIDIA key and model
uv run python -m scripts.den_try          # ask the local den for real data as yourself
```

---

## Built With

- **[Pydantic AI](https://ai.pydantic.dev/)** - the agent: tools, streaming, structured runs
- **[NVIDIA Nemotron](https://build.nvidia.com/)** - the hosted language model
- **[python-telegram-bot](https://python-telegram-bot.org/)** - the Telegram Bot API
- **[FastAPI](https://fastapi.tiangolo.com/)** - the console API, the live event stream and the den site
- **SQLite** - chats, people, relationships, diary (WAL mode, versioned migrations)
- **[Transformers](https://github.com/huggingface/transformers) + [PyTorch](https://pytorch.org/)** - local MiniLM embeddings for memory search and the RoBERTa sentiment model (CPU)
- **[Chart.js](https://www.chartjs.org/)** - console charts
- **[Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/)** - publishing the den
- **[UV](https://github.com/astral-sh/uv)** - dependency management and running

---

## License

Released under the MIT License.
