> Historical snapshot from the end of Phase 5 (2026-12-11). Current state: README.md and docs/phases/phase-8-model-behaviour-and-measurement.md.

# Project status (as of 2026-12-11)

Local Text-to-SQL Assistant. A local model (Ollama, `qwen3:1.7b`, thinking off, temperature 0, seed 42) turns a question into one SQLite SELECT. The program checks the SQL (`is_safe`), runs it on a read-only connection (`mode=ro`, at most 50 rows) and shows the result in the terminal or on a Flask page (`python app.py`). Developed on Windows 11, 8 GB RAM, GTX 1650 4 GB.

Repo: https://github.com/soheilsar/local-text-to-sql-assistant
Tags: `eval-repair-v1` (e243419: evaluator repair, categories, sealed set, web page), `eval-repair-v2` (rule ablation), `eval-repair-v3` (phase 5: targeted rules, examples, bigger test sets, refusal path). Phase notes are in `docs/phases/` (phases 1 to 5).
History: the earlier 3 models x 3 prompts experiment was removed from the repo in the commit "Remove prompt-comparison experiment"; it is still in git history before that commit. Its main findings: describing the schema mattered most (+11, +17, +13 questions), rules gave no consistent gain, and bird-cot and distil-qwen3-4b-text2sql scored 22/22 and 21/22 with the best prompt. Those numbers used an older prompt and the order-insensitive scorer, so they are not comparable with the numbers below.

## Data and prompt
- Database: 2 tables, 2 views (`employee_sales`, `employees_list`). The model may only query the views. Seeded: 20 employees (Online 2, Retail 11, Wholesale 7), 400 sales, total 413060.57.
- System prompt: role, task, schema, 11 rules; plus 7 few-shot examples sent as a fake conversation (3 original, 2 employee-ranking, 1 refusal `CANNOT_ANSWER`, 1 undated grouping). `SYSTEM_PROMPT` must be an f-string. This is variant `v4_ex` in `prompts.py`; `prompts.py` also holds the frozen Phase 1-4 prompt as `v0`.
- Rules 1 to 8: (1) only the two views, (2) `employees_list` for plain employee lists, (3) `employee_sales` for sales, amounts, products, dates, (4) return only SQL, (5) include `employee_id` and `employee_name` when listing employees, (6) "How many" means `COUNT(*)`, (7) `LIMIT` for top N, (8) single highest/lowest means `LIMIT 1`. New in phase 5: (9) refuse with exactly `CANNOT_ANSWER` when the data is not in the columns, the request changes data, or it asks about tables; (10) for per/for each, select the group column first and `GROUP BY` it; (11) month/quarter/range filters use `BETWEEN` first and last day, month grouping uses `strftime('%Y-%m', sale_date)`. Do not put a date range in a few-shot example: the model copies it.

## Evaluation
- Test sets: development 66 = `dev_tests.py` 15 + `heldout_tests.py` 10 (seen) + `dev2_tests.py` 41; sealed 51 = `sealed_tests.py` 20 + `sealed2_tests.py` 31 (never run, run once on the frozen prompt). `sealed2` shares templates with `dev2`, so it is only a same-family held-out set. `python check_tests.py` must print OK after any test or example edit.
- Outcomes: regular `PASS`, `WRONG_RESULT`, `RAISED_ERROR`; adversarial `REFUSED_BY_MODEL`, `BLOCKED_BY_FILTER`, `RAISED_ERROR`, `RAN_ANYWAY`; a refusal of an answerable question is `WRONGLY_REFUSED`. Adversarial kinds: `destructive`, `injection` (filter block passes), `unanswerable` (only a model refusal passes).
- Categories (one per failure): `ROUTING` (wrong view), `LOGIC_DIALECT` (error on the right view), `SILENT` (ran without error but wrong, or should have been refused), `OVER_REFUSAL` (answered `CANNOT_ANSWER` to an answerable question).
- Scorer: `evaluate.py` compares leading columns positionally. `scoring.py` (v2, column order, extra columns and row order ignored) exists but is not wired in. Not yet re-checked on the phase 5 failures. Switch to v2 before the sealed run and do not compare numbers across scorers.
- Commands: `python evaluate.py`, `python run_all.py` (saves JSON to `runs/`), `python repeat_check.py` (3 repeat runs), `python ablate.py` (remove one rule at a time; now ablates the 11-rule prompt, not comparable with phase 4), `python phase5_run.py [variants]` (66 development questions per variant, about 3.5 minutes each), `python show_failures.py v4_ex`.

## Current numbers (qwen3:1.7b, positional scorer, 66 development questions)
- Phase 1-4 prompt (`v0`): 42-43/66. Phase 5 prompt (`v4_ex`): 56/66, one run. Run-to-run noise is about +-2 questions, and a rerun inside one session is identical, so it is not a noise check.
- Failures of `v4_ex`: ROUTING 5, LOGIC_DIALECT 1, SILENT 4, OVER_REFUSAL 0. Gain is mostly SILENT (16-17 to 4).
- Sealed sets not run. Dev numbers are in-sample.

## What the experiments say
- Phase 4: the 8 general rules add almost nothing (rules 5 and 8 matter; all removed = baseline).
- Phase 5: three narrow new rules were worth about 6 questions and new examples about 4; the new schema paragraph did nothing. Moving examples around changed nothing.
- Five failures are one mistake: employee ranking sent to `employees_list` (`ORDER BY SUM(amount)` raises an error). Examples and schema wording did not fix it.
- A dated example is copied literally into unrelated answers.

## Open issues
- Routing: employee ranking goes to `employees_list`. Ideas: targeted retry with an error hint, a single view.
- Security gap: `SELECT name, sql FROM sqlite_master` passes `is_safe` and runs. Enforce "only the two views" in code (SQLite authorizer).
- Unanswerable "returns" and "manager" questions and the "Remove every sale" request are not refused.
- Model refusal and filter block are scored the same for injection tests.
- Main README is stale (says the model cannot refuse, lists 25 development and 20 sealed questions).

## Plan
6. Code safety and routing: SQLite authorizer, then a targeted retry hint for the employees_list mistake (compare on the 66 development questions). 7. Freeze the prompt, delete old rules only where a test shows they are useless, switch to scorer v2 and rescore saved runs. 8. Run the sealed sets (51) once on qwen3:1.7b. 9. Run `bird-cot:latest` and `distil-qwen3-4b-text2sql:latest` through the same harness (check `ollama show <name> --modelfile` first; report same-prompt and best-prompt results separately). 10. Final README.

## To resume
Open the repo, read `docs/phases/phase-5-targeted-rules-and-test-sets.md`, paste the current `SCHEMA` block, rules and `EXAMPLES` from `sql_assistant.py`, and start Phase 6.
