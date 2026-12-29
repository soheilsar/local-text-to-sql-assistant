# Phase 9: Engineering maturity and design narrative
Date: 2026-12-29   Commit/tag: phase9-complete (frozen configuration: eval-frozen-v2)

## Goal
Make the project configurable, traceable and tested, and state its scope so it can be defended, without changing the prompt or the frozen results.

## What I decided
- Settings in `settings.py` with `pydantic-settings`; defaults equal the old hard-coded values.
- Evaluation pins the 50-row limit and the reference SQLite database.
- JSON-lines logging with the standard library; no questions, raw replies or rows.
- Core tests for `same_result`, `is_safe`, `extract_sql`, plus `parse_reply` and `judge`.

## Why (evidence: numbers, failing tests, what I observed)
- A row-limit setting would otherwise change what gold and model results are compared on.
- `extract_sql` is not on the `json_flag` path, so testing only the three named functions would miss the live ones.
- `extract_sql` returned part of the language tag for `sqlite` and `postgresql` fences.
- `pydantic-settings` rejects wrong types and ranges at startup.

## What I rejected, and why
- Changing `is_safe` or `same_result`: their known limits are recorded as tests, so frozen results stay comparable.
- Logging the question or raw reply: easier debugging, but it stores what the user typed.
- Running a formatter over the whole project: it would bury the changes since the frozen tag.

## Result (before -> after, same test sets)
- pytest tests: 0 -> 104.
- Development (117), qwen3:1.7b, `json_flag`: 99 -> 99.
- Fence fix: identical output on 1,563 saved replies.
- Model comparison: unchanged, see Phase 8.

## What changed in code
- New: `settings.py`, `assistant_log.py`, `tests/`, `pytest.ini`, `requirements-dev.txt`, `.env.example`.
- Changed: `sql_assistant.py`, `evaluate.py`, `app.py`, `db/` (factory, sqlite, postgres), `requirements.txt`, `.gitignore`, `README.md`.

## Open questions
- `is_safe` rejects `replace()`, `WITH` queries and write words inside strings. Worth changing in a new evaluation version?
- `same_result` can reject equal rows that mix int and float, or differ at a rounding boundary.
- Log redaction keeps numbers and unquoted words.
- A configurable Ollama URL can send data off the machine.