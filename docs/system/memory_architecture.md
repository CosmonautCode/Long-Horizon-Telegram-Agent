# Yeena's memory architecture

This document explains how Yeena remembers people and events across every chat. It is the
core of the system. The design follows the long-horizon agent memory of Emergence World: a
stable identity, a long-term store with provenance, an append-only diary, and a self-care
process that compresses old memories without losing them.

## The problem it solves

A language model remembers nothing between calls. Each reply starts from an empty mind. To act
like one continuous character, Yeena must get, on every reply:

1. who he is, and what he believes;
2. who he is talking to, and how he feels about them;
3. who else he knows, from every chat;
4. what he has learned over weeks and months;
5. what happened recently, today and in other chats;
6. what he should be working on.

The context window is limited, so each of these gets a budget. The memory system decides what
goes in, in which order, and what is left out.

## The shape: nine prompt layers

Every reply's system prompt is built from nine layers, always in this order
(`LAYER_ORDER` in `app/foundation/common_service/models/prompt_layers.py`). One function builds
it (`app/agent/llm_service/functions/instructions.py`). The Prompt composer page calls the same
function, so it always shows exactly what a real reply gets.

```
 ┌─────────────────────────────────────────────────────────────────────────────┐
 │ 1 soul      persona text + approved soul entries          never cut          │  identity
 │ 2 rules     creator rule + this chat's prompt + operator note               │
 │ 3 tools     one line per tool this reply may use                            │  abilities
 ├─────────────────────────────────────────────────────────────────────────────┤
 │ 4 where     this group (name, up to 50 people) or "a private chat with X"   │  situation
 │ 5 who       the sender's profile + how Yeena feels about them               │
 ├─────────────────────────────────────────────────────────────────────────────┤
 │ 6 people    everyone he knows, from every chat          budget 1000 tokens  │  social memory
 │ 7 memories  long-term facts, with who said them         budget 2500 tokens  │  long-term memory
 │ 8 recently  today so far + last 24 h of diary           budget  800 tokens  │  episodic memory
 │ 9 todo      the operator's global and per-chat lists    budget  400 tokens  │  intentions
 └─────────────────────────────────────────────────────────────────────────────┘
   then: the chat's last 6 turns as history, then the new message
```

Budgets are in tokens and are editable on the Memory page (`MemorySettings`,
`app/mind/social_service/models/settings.py`). A layer over budget is cut, never the whole
prompt, and the number of lines left out is recorded so the composer can show it.

## The stores

| Store | Where | What it holds | Who writes it |
|---|---|---|---|
| Soul entries | `hyena.db` `soul_entries` | Core beliefs, e.g. "I was made by CosmonautCode" | Yeena proposes, the operator approves |
| Relationships | `hyena.db` `relationships`, `relationship_events` | Trust, level, feeling, mood, label, opinion per person | Background scoring and reviews |
| People and links | `tg_users`, `person_aliases`, `person_links` | Names, nicknames, how people relate to each other | Telegram, Yeena's tools, the operator |
| Long-term memories | `memory_store.db` `memories` | Facts with an embedding and provenance | Yeena's `save_memory`, auto-save, the operator, self-care |
| Diary | `hyena.db` `diary_entries` (append-only) | Dated notes per chat | Daytime and nightly jobs, Yeena's `write_diary`, the button |
| To-do | `hyena.db` `todo_items` | Global and per-chat intentions | The operator |
| Chat history | `hyena.db` `messages`, `turns` | Every message, kept in full | Telegram and replies |

The long-term memories live in their own SQLite file so the vector store can be rebuilt or
moved without touching chat data.

## Layer by layer

### 1. Soul: who he is

The persona text (versioned on the Prompts page) plus every **active soul entry**, numbered.
Yeena can propose an entry with `propose_soul_entry`, at most three waiting at a time. Nothing
counts until the operator approves it on the Prompts page. Soul entries are never summarised
and never cut; they are the stable core that everything else hangs off.

### 4–5. Where and who: the situation

- **Where**: in a group, the group's name and up to 50 people in it; in a DM, one line.
- **Who**: the sender's Telegram profile, then the relationship block: level, trust, his
  feeling in words, their mood toward him, his label and opinion, and the last few reasons
  trust changed. The block ends with "Keep these numbers to yourself". When the sender is the
  creator (matched by Telegram id only), a creator line comes first.

### 6. People: the roster

`app/mind/social_service/functions/roster.py`. Everyone with a relationship, from every chat,
grouped by level (Trusted, Friends, Getting to know, Wary, Dangerous). One line each:

```
- "Alex" @alex (friend; aka Al) feeling +34 "funny, loyal"; 212 msgs; today; Hyena Den, DMs; knows: Sam (sibling)
```

Order: the creator first, then people who post in this chat, then by level, then by last
contact. At most `roster_size` people (25). This is what lets him answer "do you know Sam?"
in a chat Sam has never been in.

### 7. Memories: what he knows

`app/mind/social_service/functions/memories.py`. Every **live** memory (not archived, not
marked false), oldest first, with its provenance:

```
#41 [2026-12-02, Bob, DMs] Bob's cat is called Tom
#57 [summary of 6 memories, 2026-11] Moss moved to Leeds in October and works nights...
```

Over budget, the oldest lines go first. When the layer passes the self-care threshold (90% of
its budget), self-care is requested (see below).

On top of the layer, he can **search** the whole store by meaning with `search_memories`
(embedding similarity, top 5 by default), including archived originals when he asks for them.

### 8. Recently: what has been happening

`app/mind/social_service/functions/recently.py`. Two parts:

1. **Today so far**: built straight from the messages, with no model call. One line per chat
   active today: how many messages, who wrote, how often he replied, how long ago. Who and
   when, never what.
2. **Diary headlines** from the last 24 hours, every chat, newest first: the first sentence of
   each entry.

### 9. To-do: what he is working on

The operator's global list, then this chat's list. Last in the prompt, so it is the most
recent thing he reads before the history.

## How memories get in

```
                       ┌──────────── during a reply ────────────┐
 message ──> reply ──> │ save_memory (he decides)               │ ──┐
                       │ note_alias, note_connection, labels    │   │
                       └────────────────────────────────────────┘   │
                                                                     v
 quiet chat (15 min) ──> auto-save: model picks up to 5 lasting  ──> memories
                         facts; skip if ≥ 0.85 similar to one        (memory_store.db)
                         he already has                               │
                                                                      │ over 90% of budget
 busy chat (40 msgs / 2 h) ──> daytime diary entry                    v
 after the nightly hour ──> nightly entry for the rest of the day   self-care: oldest 40,
                                                                     grouped by person (≥ 3),
 every message ──> sentiment ──> relationship; every 15 ──> review   1 summary each, originals
                                                                     archived (not deleted)
```

### Written by Yeena during a reply

- `save_memory(content, about)`: a fact, with who it is about ("me", "general" or anyone he
  knows by name or nickname), the chat, who said it and whether it came from a DM. Its
  description tells him to save facts as soon as he learns them.
- `note_alias`, `note_connection`, `assign_relationship`, `set_timezone`: structured facts
  about people that feed the roster.
- `write_diary`: his own note for today.

### Written in the background (`app/mind/social_service/functions/worker.py`, every 10 min)

All background model calls are low priority: they wait while replies use every model slot or
after a rate-limit answer from the provider.

- **Auto-saved memories** (`autosave.py`): when people in a chat stop writing for 15 minutes
  and wrote at least 6 messages since the chat was last read, the model reads those messages
  and returns up to five lasting facts as JSON. A fact close in meaning (similarity ≥ 0.85) to
  a live memory is skipped. Each is stored with source `auto`, who it is about, and the chat.
- **Daytime diary**: a chat with 40 new messages since its last entry today, or 2 hours of
  slower activity with at least 5 messages from people, gets an entry. Each entry records up
  to when it covers (`covers_until`).
- **Nightly diary**: after `nightly_hour` (3:00, your time zone), one entry per chat for the
  part of yesterday the daytime entries did not cover.
- **Relationships** (`app/mind/relationship_service`): every message addressed to him is
  scored by a local sentiment model; every 15 messages the model reviews the person. See
  "Relationships" below.

## Self-care: forgetting without losing

`app/mind/social_service/functions/selfcare.py`. Memory grows forever; the layer does not.
When layer 7 is over 90% of its budget (or after the nightly diary), self-care:

1. takes the 40 oldest live memories;
2. groups them by who they are about, keeping groups of 3 or more (at most 3 groups);
3. asks the model for one paragraph per group that keeps every concrete fact;
4. stores it as a `summary` memory and **archives** the originals.

Nothing is deleted. Archived originals stay searchable (`include_archived`) and can be restored
on the Memory page. A summary that copies six words in a row from a private DM is thrown away.
Soul entries and the diary are never compressed.

## Relationships: how he feels

Each person has numbers kept in code, not by the model:

| Number | Range | Changes by |
|---|---|---|
| trust | 0–100 → six levels: dangerous 0–9, wary 10–24, stranger 25–39, acquaintance 40–59, friend 60–79, trusted 80–100 | Model reviews, capped at +5/−10 per review and +8/−20 per day; fades toward 35 after 30 silent days |
| feeling | −100 to +100 (his affection) | Reviews (±10 per review, ±25 per day), reactions on his messages (±1, at most 5 a day), slowly pulled by their mood |
| mood | −1 to +1 (their sentiment toward him) | A moving average of the local sentiment model (`cardiffnlp/twitter-roberta-base-sentiment-latest`) |

Levels change only 3 points past a boundary, so they do not flicker. Moving into
**dangerous** blocks the person. The level decides tools: dangerous people get none, wary
people only the harmless ones. The creator's trust never drops below 80 and the creator is
always trusted.

## Privacy rules (policy P3)

All memory is shared across chats: that is what makes him feel continuous. Two rules keep it
safe:

- **Private DMs**: a person can have "private DMs" switched on. Facts from their DM may still
  be used elsewhere, but with no source shown, a line telling him never to retell what they
  said in private, their DM's diary stays in that DM, and any generated text that copies six
  or more words in a row from their DM messages is dropped (diary, self-care, outreach).
- **Never the numbers**: trust and feeling numbers are never shown to people; the den Mini App
  shows them as words.

The `chat` argument of `search_chat` and `chat_recap` lets him read another chat he is in, but
never a left chat, never for a wary or dangerous person, and never a private DM from outside it.

## Why it works

- **Fixed order, fixed budgets**: the stable parts (identity, rules) come first and are never
  cut; the parts that grow (people, memories, diary) are trimmed from the oldest end.
- **Three timescales**: chat history (minutes), diary and today-so-far (hours to a day),
  memories and relationships (weeks to months).
- **Provenance everywhere**: every memory knows who said it and where, so he can say "Bob told
  me" instead of stating hearsay as fact, and privacy can be enforced per source.
- **Background consolidation**: auto-save and the diary turn conversations into memory even
  when he forgets to save; self-care keeps the layer small without losing anything.
- **Numbers in code, words from the model**: the model proposes; code caps every change, so a
  single bad review cannot swing a relationship.
- **One builder**: real replies and the composer share one function, so what you inspect is
  what he gets.

## Where to look and tune

| Page | What |
|---|---|
| Prompt composer | The full prompt for any chat and person, layer by layer, with sizes |
| Memory | Every memory, provenance, archive and restore, mark false, the settings below |
| Diary | Every entry; "Write diary now" |
| Prompts → Soul | Approve or remove soul entries |
| Users | One person's relationship, private-DM switch, notes |
| Analytics → Graph | Everyone he knows and how they connect |

Memory settings: roster size, the four budgets, self-care threshold, nightly hour, today so far
on/off, daytime diary on/off with its thresholds, auto-save on/off with quiet minutes and
minimum messages.
