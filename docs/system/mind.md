# `app/mind/`: what Yeena knows and feels

The three services that make up his memory. The full design, and why it works, is in
[memory_architecture.md](memory_architecture.md). This page is the map of the code.

| Service | One-line job |
|---|---|
| `memory_service` | The long-term memory store: facts with embeddings and provenance |
| `relationship_service` | Trust, levels, feeling and mood per person, kept in code |
| `social_service` | The prompt layers, soul, diary, to-do, roster, links, and the background worker |

## memory_service

`app/data/memory_store.db`, one table `memories`. Each row: the text, a 384-number embedding
(`sentence-transformers/all-MiniLM-L6-v2`, run locally), and provenance: who it is about
(`about_user_id`), the chat, who saved it, the speaker's name, the chat's title and type,
whether it came from a private DM, its kind (`memory` or `summary`), what a summary replaced,
whether it is archived, needs review, or is marked false.

| Module | Job |
|---|---|
| `store.py` | The table, its columns, add, list, delete |
| `embeddings.py` | Load the embedding model, embed text, rank by similarity |
| `tools.py` | The model's tools: `save_memory`, `search_memories`, `list_memories`, `delete_memory` |
| `archive.py` | Live memories, summaries (archive the originals), restore, mark false |
| `tagging.py` | Link old memories to the person they name |
| `browse.py` | The Memory page: list, search, add |

Facade extras used by other services: `embed`, `rank` (the diary search and auto-save's
duplicate check), `summarise` (self-care), `remember` (auto-saved facts).

## relationship_service

| Module | Job |
|---|---|
| `score.py` | The rules: six levels with a 3-point margin, caps per review and per day, decay toward 35, feeling and mood words. Pure functions |
| `sentiment.py` | The local sentiment model (`cardiffnlp/twitter-roberta-base-sentiment-latest`), −1 to +1 |
| `track.py` | Apply a change: store the event, audit it, block on entering dangerous, the creator's floor |
| `review.py` | Ask the model to review the last 30 messages: trust change, feeling change, opinion, reason |
| `worker.py`, `jobs.py` | Background queue: score each message; review every 15 messages (at most 20 reviews an hour); fade silent people weekly |
| `reactions.py` | Reactions on his messages: ±1 feeling, at most 5 a day per person |
| `block.py`, `views.py`, `guidance.py` | The "who" block in the prompt, the console views, and the per-level guidance text |
| `operator.py` | Your edits: set trust or feeling, lock, reset, private DMs, unblock |
| `tools.py` | `relationship(name)`: the model looks up how he feels about someone |

## social_service

| Module | Layer or job |
|---|---|
| `layers.py` | Builds layers 1 and 6–9 for a reply (soul, people, memories, recently, to-do) within budgets |
| `soul.py` | Layer 1 entries: propose (max 3 waiting), approve, remove, the creator entry once |
| `roster.py` | Layer 6, everyone he knows, grouped by level, with aliases and links |
| `links.py` | `note_connection` and your edits: how two people are related |
| `memories.py` | Layer 7, live memories with provenance, oldest cut first |
| `recently.py` | Layer 8: "Today so far" lines and 24 h of diary headlines |
| `todo.py`, `todos.py` | Layer 9 and the to-do lists |
| `diary.py` | Write, add (with embedding), search by meaning |
| `autosave.py` | Lasting facts from quiet conversations |
| `selfcare.py` | Compress old memories into summaries, archiving the originals |
| `privacy.py` | The private-DM rule and the six-word copy check |
| `worker.py` | Every 10 min: nightly diary, self-care, daytime diary, auto-save. Low priority |
| `tools.py`, `time_zones.py` | The social tools for the model |
| `settings.py` | `MemorySettings` load and save (Memory page) |
