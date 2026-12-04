# `app/insight/`: reporting

Read-only views of what happened. Nothing here changes a chat, a person or a memory.

| Service | One-line job |
|---|---|
| `analytics_service` | The Overview den data, the Analytics page views, the knowledge graph |
| `insight_service` | AI summaries of chats and "Ask your data" questions |
| `den_service` | The den Mini App: Telegram sign-in check and the safe public view |

## analytics_service

| View | Module | Shows |
|---|---|---|
| Overview den | `den.py` | Who he is, the pack, today's tallies, hours, talkers, levels, latest diary, fun facts |
| Traffic, Heatmap | `traffic.py`, `buckets.py` | Messages and replies over time, weekday by hour |
| Performance, Tokens, Reliability | `performance.py` | Reply times, first-token times, token use, failures |
| Engagement | `engagement.py` | Active chats and people, ignored messages by reason |
| Feedback | `feedback.py` | 👍/👎 and reactions per prompt version, per chat, recent rated replies |
| Compare | `compare.py` | Persona, sampling, chat-prompt or thinking versions side by side |
| Graph | `graph.py` | Yeena and everyone he knows; lines from him (trust, level), stated links, and "talks in groups" (back-and-forth within 5 minutes, shared groups) |

Results are cached for a few seconds (`cache.py`).

## insight_service

- **Summaries** (`summarize.py`): a model-written summary of one chat, its topics and a sentiment
  score, stored for the console. `analyst.py` runs these calls with a fixed analyst prompt,
  thinking off and no tools.
- **Ask your data** (`ask_data.py`, `sql_guard.py`): the model writes one `SELECT`; the guard
  refuses anything else; it runs on the read-only connection with a time limit; you see the SQL.

## den_service (the Mini App)

The den is shown inside Telegram as a Mini App, from a separate small site on
`127.0.0.1:TLLMX_DEN_PORT` that Cloudflare Tunnel publishes. See `docs/10_mini_app_plan.md`.

- **`functions/init_data.py`**: checks Telegram's signed `initData` (HMAC with a key made from
  the bot token and "WebAppData"; at most 24 hours old).
- **`functions/public.py`**: the safe projection of the Overview data (counts, hours, levels,
  fun facts; no names of other people, no message or diary text), cached for 30 s, and the
  viewer's own card in Yeena's voice, in words, never numbers.
- **`service.py`**: only people he has met may look; blocked or dangerous people are turned
  away; the creator always gets in.
- The site itself is `app/api/den/` (its own FastAPI app: the page, `POST /api/den`, a
  client-error log, three static files) and the page is `app/web/den/`.
