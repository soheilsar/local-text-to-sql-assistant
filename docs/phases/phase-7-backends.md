# Phase 7: Dialect and backend independence
Date: 2026-12-17   Commit/tag: phase7-backends

## Goal
Separate the application logic from the SQL dialect and the database backend,
and add a second backend. Adding a third should not require core changes.
The same tests must run on both backends with the same row-based scoring.

## What I decided
- Two interfaces: Dialect (name, quoting, row limit, month expression, view
  introspection) and DatabaseAdapter (connection, execution, type conversion,
  read-only safety).
- Second backend: PostgreSQL 18.7 with psycopg 3, inspected with DBeaver.
- Backend selected by DB_BACKEND; default sqlite.
- Prompt built from the active Dialect (name, limit rule, month rule).
- PostgreSQL safety: parser allowlist (pglast), a role with SELECT on the two
  views only, read-only transaction, 5 s statement timeout.
- Gold SQL uses {month:column} where the date function differs.
- 50-row cap stays at fetch time. One connection per query.
- The tied "3 Wholesale employees" test ignores row order.

## Why (evidence: numbers, failing tests, what I observed)
- SQLite refactor first: the prompt stayed identical to the saved baseline and
  the score stayed 54/66, so later differences are not from the refactor itself.
- PostgreSQL: real role permissions and stricter SQL.
- Allowlist: the role alone cannot stop catalog reads or pg_sleep.
- NUMERIC and DATE types, converted by the adapter to float and ISO text.
- Tied test: two of the top three have 26 sales, so their order is arbitrary.
- Dialect in the prompt: the small model often ignores rules and is weak at
  recognising dialects.

## What I rejected, and why
- SQLAlchemy: the point was to build the abstraction by hand.
- SQL Server: memory pressure risk on an 8 GB machine already running Ollama
  (not measured). This is a limit of my setup, not a verdict on SQL Server.
- MySQL: one second backend was enough, and PostgreSQL was preferred.
- Rewriting the model's SQL to add a row limit: risky, and fetching 50 rows
  already caps the output.
- Keyword blocklist for PostgreSQL: much weaker than checking the parse tree.
- Revoking access to system catalogs: not a practical fix.

## Result (before -> after, same test sets)
| Set | Before (SQLite) | After, SQLite | After, PostgreSQL |
|---|---|---|---|
| Development (66) | 54 | 54 | 52 |
| Sealed 51 (parity run) | 34 | 34 | 36 |
| Total (117) | 88 | 88 | 88 |

- 98 of 98 gold queries return matching rows on both backends.
  Before the tolerance was added, 97: two averages fell on half a cent.
- Safety checks pass on both backends.
- Stability: 400 queries (300 meant to fail), slow query stopped after 5.2 s,
  0 leftover connections. Stopped server gave an error message, no crash.
- 29 of 117 model queries differed between backends. One run per backend does
  not show that either is more accurate.
- The 51 were already used, so they are not a held-out result for this phase.

## What changed in code
- New: db/ (base, factory, sqlite, postgres, postgres_guard), seed_data.py,
  build_postgres.py, check_parity.py, check_stability.py, run_suite.py.
- Changed: sql_assistant.py (dialect-built prompt, adapter), evaluate.py,
  recategorize.py, check_tests.py, check_read_only.py, build_database.py,
  app.py (error label), 4 test files, requirements.txt, README.md, results/.

## Open questions
- Two sqlite_master injection tests pass on SQLite and fail on PostgreSQL only
  because of how the error is classified. Should scoring treat them alike?
- SQLite has no query timeout.
- How much of the 29-query difference is noise? Needs repeated runs or a
  controlled prompt comparison.
- The allowlist may reject legitimate functions.
- Gold SQL still writes LIMIT directly; a TOP dialect would need a placeholder.
- pglast is GPL-3.0-or-later: does that matter if others reuse the code?
- A new held-out set is needed before any further tuning.