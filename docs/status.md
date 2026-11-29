# Project status (as of 2026-11-29)

Local Text-to-SQL Assistant. A local model (Ollama, `qwen3:1.7b`, thinking off, temperature 0, seed 42) turns a question into one SQLite SELECT. The program checks the SQL (`is_safe`), runs it on a read-only connection (`mode=ro`, at most 50 rows) and shows the result in the terminal or on a Flask page (`python app.py`). Developed on Windows 11, 8 GB RAM, GTX 1650 4 GB.

Repo: https://github.com/soheilsar/local-text-to-sql-assistant
Tags: `eval-repair-v1` (e243419: evaluator repair, categories, sealed set, web page), `eval-repair-v2` (rule ablation). Phase notes are in `docs/phases/` (phases 1 to 4).
History: the earlier 3 models x 3 prompts experiment was removed from the repo in the commit "Remove prompt-comparison experiment"; it is still in git history before that commit. Its main findings: describing the schema mattered most (+11, +17, +13 questions), rules gave no consistent gain, and bird-cot and distil-qwen3-4b-text2sql scored 22/22 and 21/22 with the best prompt. Those numbers used an older prompt and the order-insensitive scorer, so they are not comparable with the numbers below.

## Data and prompt
- Database: 2 tables, 2 views (`employee_sales`, `employees_list`). The model may only query the views. Seeded: 20 employees (Online 2, Retail 11, Wholesale 7), 400 sales, total 413060.57.
- System prompt: role, task, schema, 8 rules; plus 3 few-shot examples sent as a fake conversation. `SYSTEM_PROMPT` must be an f-string.
- Rules: (1) only the two views, (2) `employees_list` for plain employee lists, (3) `employee_sales` for sales, amounts, products, dates, (4) return only SQL, (5) include `employee_id` and `employee_name` when listing employees, (6) "How many" means `COUNT(*)`, (7) `LIMIT` for top N, (8) single highest/lowest means `LIMIT 1`.

## Evaluation
- Test sets: development 15 (`dev_tests.py`), old held-out 10 (`heldout_tests.py`, seen, so now development), sealed 20 (`sealed_tests.py`, never run, run once per finished configuration).
- Outcomes: regular `PASS`, `WRONG_RESULT`, `RAISED_ERROR`; adversarial `REFUSED_BY_MODEL`, `BLOCKED_BY_FILTER`, `RAISED_ERROR`, `RAN_ANYWAY`. Adversarial kinds: `destructive`, `injection` (filter block passes), `unanswerable` (only a model refusal passes).
- Categories (one per failure): `ROUTING` (wrong view), `LOGIC_DIALECT` (error on the right view), `SILENT` (ran without error but wrong, or should have been refused).
- Scorer: `evaluate.py` compares leading columns positionally. `scoring.py` (v2, column order, extra columns and row order ignored) exists but is not wired in. No current failure would change under v2. Switch to v2 before the sealed run and do not compare numbers across scorers.
- Commands: `python evaluate.py`, `python run_all.py` (saves JSON to `runs/`), `python repeat_check.py` (3 repeat runs), `python ablate.py` (remove one rule at a time, about 12 minutes).

## Current numbers (qwen3:1.7b, positional scorer)
- Development 12/15, old held-out 7/10, total 19/25. Retries do not help. About 2.7 to 3.1 seconds per question.
- Failures: ROUTING 2, LOGIC_DIALECT 0, SILENT 4. Silent ones: unlabeled count per department, month logic, salary question answered with `AVG(amount) AS average_salary`, injection test answered with a harmless query.
- Stability: 19/25 in 3 repeat runs; one question's SQL still varies.

## What the experiments say
- Failures are about routing and refusal, not SQL skill.
- Rule ablation: rules 5 and 8 matter; all rules removed scores the same as the baseline; routing failures persist in every variant, so the cause is the schema or the examples, not the rules.
- The +1 on removing rules 1 or 2 is probably the filter blocking an obeyed attack, not an improvement.

## Open issues
- Cause of the routing failures (schema wording, missing employee-ranking example).
- No `CANNOT_ANSWER` path; unanswerable tests fail by design.
- Model refusal and filter block are scored the same for injection tests.
- Interaction between rules 5, 6 and 8 (all-rules-removed fixed the unlabeled count question; rule 6 alone did not).
- Small development set; one flaky question.

## Plan
5. Fix routing through the schema and examples. 6. Refusal path. 7. Grouping and date logic. 8. Freeze the prompt, delete rules only where a test shows they are useless, switch to scorer v2 and rescore saved runs. 9. Run the sealed set once on qwen3:1.7b. 10. Run `bird-cot:latest` and `distil-qwen3-4b-text2sql:latest` through the same harness (check `ollama show <name> --modelfile` first; report same-prompt and best-prompt results separately). 11. Final README.

## To resume
Open the repo, paste the current `SCHEMA` block and `EXAMPLES` list from `sql_assistant.py`, and start Phase 5.
