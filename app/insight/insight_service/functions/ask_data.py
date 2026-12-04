"""Answer a question about the bot's data with one model-written, guarded SELECT."""

from __future__ import annotations

from typing import Any

from app.insight.insight_service.functions import analyst as insight_analyst
from app.insight.insight_service.functions import sql_guard as insight_guard
from app.insight.insight_service.models.deps import InsightDeps

__all__ = ["INSTRUCTIONS", "ask_data"]

INSTRUCTIONS = (
    "You write ONE SQLite SELECT statement that answers the operator's question. "
    "Times are INTEGER epoch milliseconds (UTC). Chat ids may be negative. "
    "Reply with only the SQL in a ```sql block. Schema:\n{schema}"
)


async def ask_data(deps: InsightDeps, question: str) -> dict[str, Any]:
    schema = await deps.database.describe_schema()
    output = await insight_analyst.ask_model(deps.llm, INSTRUCTIONS.format(schema=schema), question)
    sql = insight_guard.check_sql(insight_guard.extract_sql(output))
    result = await deps.database.run_select(sql, limit=insight_guard.MAX_ROWS)
    await deps.audit.add("insight.ask", detail={"question": question, "sql": sql})
    return {"question": question, "sql": sql, **result}
