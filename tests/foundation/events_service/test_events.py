import asyncio

from app.foundation.events_service import get_events_manager
from app.foundation.events_service.functions import hub, sse
from app.foundation.events_service.models.event import RESYNC


async def test_two_subscribers_both_receive_event():
    first, second = hub.subscribe(), hub.subscribe()
    hub.publish("message.created", {"id": 1})

    got = [await hub.next_event(s, timeout=1) for s in (first, second)]

    assert [e.event for e in got] == ["message.created", "message.created"]


async def test_topic_subscriber_skips_other_topics():
    chat_only = hub.subscribe(frozenset({"chat:-5"}))
    hub.publish("turn.text.delta", {"d": "x"}, topics=("chat:7",))
    hub.publish("turn.text.delta", {"d": "y"}, topics=("chat:-5",))

    event = await hub.next_event(chat_only, timeout=1)

    assert event.data == {"d": "y"}


def test_replay_returns_events_after_id():
    for n in range(3):
        hub.publish("e", {"n": n})
    assert [e.data["n"] for e in hub.replay(after_id=1)] == [1, 2]


async def test_full_queue_receives_resync():
    slow = hub.subscribe()
    for n in range(hub.QUEUE_SIZE + 5):
        hub.publish("e", {"n": n})

    events = [slow.queue.get_nowait() for _ in range(slow.queue.qsize())]

    assert events[-1].event == RESYNC


def test_sse_frame_has_id_event_and_json_data():
    event = hub.publish("chat.updated", {"chat_id": -100})
    expected = f'id: {event.id}\nevent: chat.updated\ndata: {{"chat_id":-100}}\n\n'
    assert sse.format_event(event) == expected


async def test_stream_replays_then_sends_live_events_once():
    hub.publish("old", {"n": 1})
    stream = get_events_manager().stream(last_event_id=0)
    assert (await anext(stream)).startswith("retry:")
    assert "event: old" in await anext(stream)

    hub.publish("new", {"n": 2})
    frame = await asyncio.wait_for(anext(stream), timeout=1)

    assert "event: new" in frame
    await stream.aclose()
    assert hub.subscriber_count() == 0


def test_replay_after_ring_overflow_starts_with_resync():
    for n in range(hub.RING_SIZE + 3):
        hub.publish("e", {"n": n})
    events = hub.replay(after_id=1)
    assert events[0].event == RESYNC and len(events) == hub.RING_SIZE + 1
