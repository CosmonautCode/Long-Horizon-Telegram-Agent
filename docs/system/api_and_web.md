# `app/api/` and `app/web/`: the two websites

The bot serves two separate websites from one process.

| Site | Address | For | Code |
|---|---|---|---|
| Savana Control Desk (the console) | `127.0.0.1:8080` (`TLLMX_WEB_PORT`) | You only. Never tunnelled | `app/api/routes/`, `app/web/templates/`, `app/web/static/` |
| Yeena's den (the Mini App) | `127.0.0.1:8100` (`TLLMX_DEN_PORT`) | Telegram users, through Cloudflare Tunnel | `app/api/den/`, `app/web/den/` |

## The console API (`app/api/`)

Thin routers: they read the request, call one facade method, and turn domain errors into HTTP
codes (`errors.py`). Request bodies are in `schemas/`. `dependencies.py` hands each router its
service from the composition roots.

`security.py` guards the console: only the allowed host names, same-origin writes, and an admin
token (`TLLMX_ADMIN_TOKEN`) whenever the console listens on anything but a loopback address.

Route groups: chats and messages, control (modes, pause, stop), operator messages, annotations
and tags, prompts, relationships, social (soul, diary, to-do, aliases, stickers, memory
settings, composer), graph links and the Outbox, analytics and insights, system, tools, the
live event stream, and the pages.

## The console pages (`app/web/`)

Plain HTML templates and ES modules, no build step. One module per page in
`static/js/pages/`; shared helpers in `static/js/core/` (`api.js`, `dom.js`, `live.js` for the
event stream, `autorefresh.js` so every page updates in place without reloading, `charts.js`).

| Page | What it is for |
|---|---|
| Overview | The den: who Yeena is, his pack, today, fun facts |
| Chats | Every chat, the transcript, the drawer (control, prompt, info, to-do, Outbox, data) and the turn inspector |
| Search | Every message, by words |
| Analytics | The professional numbers, including the knowledge Graph |
| Prompts | Persona and sampling versions, soul, global to-do, relationship guidance |
| Prompt composer | The exact prompt a reply would get, layer by layer |
| Tools | Every tool in tables by area; the Inbox tab for messages to other chats |
| Users | People, their relationship, access, notes, opt-outs |
| Memory | Long-term memories with provenance, and the memory settings |
| Diary | Every diary entry, "Write diary now" |
| System | Health, logs, data and backups, audit, "Ask your data" |

## The den site (`app/api/den/`, `app/web/den/`)

A separate FastAPI app with five routes and nothing from the console: the page `/`,
`POST /api/den` (the data, only with valid Telegram sign-in data), `POST /api/den/client-log`
(the page's own error reports, rate-limited), three static files, and `/health`. It runs inside
the bot's process (`server.py`) on 127.0.0.1 only. See [insight.md](insight.md) and
`docs/10_mini_app_plan.md`.
