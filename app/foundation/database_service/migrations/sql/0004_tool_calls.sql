CREATE TABLE tool_calls (
  id INTEGER PRIMARY KEY,
  turn_id INTEGER NOT NULL REFERENCES turns(id) ON DELETE CASCADE,
  chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
  tool_call_id TEXT, tool_name TEXT NOT NULL, args_json TEXT, result_text TEXT,
  outcome TEXT NOT NULL CHECK (outcome IN ('success', 'retried', 'no_result')),
  called_at INTEGER NOT NULL
);
CREATE INDEX ix_tool_calls_turn ON tool_calls(turn_id);
CREATE INDEX ix_tool_calls_name_at ON tool_calls(tool_name, called_at);
CREATE INDEX ix_tool_calls_at ON tool_calls(called_at);

INSERT INTO tool_calls (
  turn_id, chat_id, tool_call_id, tool_name, args_json, result_text, outcome, called_at
)
SELECT
  t.id, t.chat_id, json_extract(p.value, '$.tool_call_id'), json_extract(p.value, '$.tool_name'),
  json_extract(p.value, '$.args'),
  (SELECT SUBSTR(json_extract(r.value, '$.content'), 1, 2000)
   FROM json_each(t.history_json) m2, json_each(m2.value, '$.parts') r
   WHERE json_extract(r.value, '$.part_kind') IN ('tool-return', 'retry-prompt')
     AND json_extract(r.value, '$.tool_call_id') = json_extract(p.value, '$.tool_call_id')
   LIMIT 1),
  COALESCE(
    (SELECT CASE
       WHEN json_extract(r.value, '$.part_kind') = 'retry-prompt' THEN 'retried'
       WHEN json_extract(r.value, '$.outcome') = 'retried' THEN 'retried'
       ELSE 'success' END
     FROM json_each(t.history_json) m2, json_each(m2.value, '$.parts') r
     WHERE json_extract(r.value, '$.part_kind') IN ('tool-return', 'retry-prompt')
       AND json_extract(r.value, '$.tool_call_id') = json_extract(p.value, '$.tool_call_id')
     LIMIT 1),
    'no_result'),
  COALESCE(t.finished_at, t.queued_at)
FROM turns t, json_each(t.history_json) m, json_each(m.value, '$.parts') p
WHERE t.history_json IS NOT NULL AND json_valid(t.history_json)
  AND json_extract(p.value, '$.part_kind') = 'tool-call'
  AND json_extract(p.value, '$.tool_name') IS NOT NULL;
