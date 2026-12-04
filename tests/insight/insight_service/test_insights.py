"""Insights: the SQL guard, the read-only connection, summaries and ask-your-data."""

import pytest

from app.foundation.database_service import get_chat_repository, get_database_manager
from app.foundation.database_service.errors import ReadOnlyQueryError
from app.insight.insight_service import get_insight_manager
from app.insight.insight_service.errors import UnsafeQuery
from app.insight.insight_service.functions.sql_guard import check_sql, extract_sql


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM chats",
        "SELECT 1; DROP TABLE chats",
        "ATTACH DATABASE 'x.db' AS x",
        "PRAGMA table_info(chats)",
        "UPDATE chats SET title = 'x'",
        "",
    ],
)
def test_guard_rejects_anything_but_one_select(sql):
    with pytest.raises(UnsafeQuery):
        check_sql(sql)


def test_guard_adds_a_limit_and_reads_fenced_sql():
    sql = check_sql(extract_sql("Here:\n```sql\nSELECT id FROM chats\n```"))
    assert sql.endswith("LIMIT 200") and sql.startswith("SELECT id FROM chats")


async def test_readonly_connection_refuses_writes_even_past_the_guard(db):
    database = get_database_manager()
    with pytest.raises(ReadOnlyQueryError):
        await database.run_select("INSERT INTO tags (name) VALUES ('x')")
    with pytest.raises(ReadOnlyQueryError):
        await database.run_select("SELECT * FROM settings")  # hidden table


async def test_ask_data_runs_the_models_select(seeded, fake_model):
    await get_chat_repository().upsert(chat_id=-5, type="group", title="Pack", seen_at=1)
    fake_model.reply = "```sql\nSELECT id, title FROM chats\n```"
    result = await get_insight_manager().ask_data("Which chats exist?")
    assert result["columns"] == ["id", "title"] and result["rows"] == [[-5, "Pack"]]
    assert fake_model.calls[0][1].function_tools == []  # insights never get tools


async def test_ask_data_refuses_model_written_delete(seeded, fake_model):
    fake_model.reply = "DELETE FROM chats"
    with pytest.raises(UnsafeQuery):
        await get_insight_manager().ask_data("Delete everything please")


async def test_summary_is_parsed_and_stored(seeded, fake_model):
    await get_chat_repository().upsert(chat_id=7, type="private", title="Alex", seen_at=1)
    fake_model.reply = (
        'Sure: {"summary": "They planned a trip.", "topics": ["travel", "dates"], '
        '"sentiment": 0.6, "open_questions": ["Which day?"]}'
    )
    stored = await get_insight_manager().summarize_chat(7)
    assert stored["summary"] == "They planned a trip." and stored["sentiment"] == 0.6
    assert (await get_insight_manager().summaries(7))[0]["topics_json"] == '["travel", "dates"]'
