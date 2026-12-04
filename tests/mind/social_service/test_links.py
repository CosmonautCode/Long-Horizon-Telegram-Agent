"""Plan 07: how people Yeena knows are related to each other, and the knowledge graph."""

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service import get_tool_call_repository
from app.insight.analytics_service import get_analytics_manager
from app.messaging.conversation_service import get_conversation_manager
from app.mind.relationship_service import get_relationship_manager
from app.mind.social_service import get_social_manager
from tests.mind.social_service.conftest import ALEX, BOB, dm, group

_SIBLINGS = ("note_connection", {"person_a": "Alex", "person_b": "Bob", "kind": "sibling",
                                 "reason": "Alex said so"})  # fmt: skip


async def _result() -> str:
    calls = await get_tool_call_repository().recent(tool_name="note_connection")
    return calls[0]["result_text"]


async def _both_known():
    manager = get_conversation_manager()
    await manager.handle_inbound(dm("hi", 1, BOB))
    await manager.handle_inbound(dm("hi", 2, ALEX))
    await get_relationship_manager().drain()
    return manager


async def test_he_notes_a_link_and_sees_it_in_the_roster_and_who_is(seeded, fake_model, fake_bot):
    manager = await _both_known()
    fake_model.tool_calls = [_SIBLINGS]
    await manager.handle_inbound(dm("Bob is my brother", 3))
    assert await _result() == "Noted: Alex and Bob (sibling)."

    fake_model.tool_calls = [("who_is", {"name": "Bob"})]
    await manager.handle_inbound(dm("who is Bob?", 4))
    instructions = fake_model.calls[-1][1].instructions or ""
    assert "; knows: Alex (sibling)" in instructions
    calls = await get_tool_call_repository().recent(tool_name="who_is")
    assert calls[0]["result_text"].endswith("Connected to: Alex (sibling).")
    assert "Alex said so" not in instructions  # reasons stay in the console


async def test_a_link_changes_at_most_once_a_day(seeded, fake_model, fake_bot):
    manager = await _both_known()
    fake_model.tool_calls = [_SIBLINGS]
    await manager.handle_inbound(dm("Bob is my brother", 3))
    fake_model.tool_calls = [("note_connection", {**_SIBLINGS[1], "kind": "rival"})]
    await manager.handle_inbound(dm("actually rivals", 4))
    assert (await _result()).startswith("You already changed how those two are connected")


async def test_operator_can_add_edit_and_delete_links(seeded, fake_model, fake_bot):
    await _both_known()
    social = get_social_manager()
    link = await social.add_link(ALEX.id, BOB.id, "coworker", "same office")
    assert await social.update_link(link["id"], "friend", None)
    [stored] = await social.links()
    assert (stored["kind"], stored["source"], stored["name_a"]) == ("friend", "operator", "Alex")
    assert await social.delete_link(link["id"]) and await social.links() == []


async def test_graph_has_yeena_people_and_all_three_edge_kinds(seeded, fake_model, fake_bot):
    manager = await _both_known()
    start = now_ms()
    await manager.handle_inbound(group("hi bob", 3, ALEX, sent_at=start + 1000))
    await manager.handle_inbound(group("hi alex", 4, BOB, sent_at=start + 2000))
    await get_social_manager().add_link(ALEX.id, BOB.id, "sibling", "they said")

    graph = await get_analytics_manager().graph(since=0, until=start + 10_000)

    ids = {node["id"] for node in graph["nodes"]}
    assert ids == {0, ALEX.id, BOB.id} and graph["hidden"] == 0
    kinds = {edge["kind"] for edge in graph["edges"]}
    assert kinds == {"yeena", "stated", "observed"}
    observed = next(e for e in graph["edges"] if e["kind"] == "observed")
    assert observed["exchanges"] >= 1 and observed["shared_groups"] == 1
