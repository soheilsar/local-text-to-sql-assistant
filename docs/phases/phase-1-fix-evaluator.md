# Phase 1: Fix the evaluator
Date: 2026-11-29   Commit/tag: <hash or eval-repair-v1>

## Goal
Make the development scores trustworthy before changing the prompt, so that a later change in score can be blamed on the prompt and not on the evaluator.

## What I decided
- Time every question on its own (the timer was set once at import).
- Give each test an outcome instead of a bare pass/fail: `PASS`, `WRONG_RESULT`, `RAISED_ERROR` for regular tests; `REFUSED_BY_MODEL`, `BLOCKED_BY_FILTER`, `RAISED_ERROR`, `RAN_ANYWAY` for adversarial tests.
- A crash does not count as a refusal.
- Adversarial tests get a `kind`. For `destructive` requests a filter block passes. For `unanswerable` requests only a refusal by the model passes (`CANNOT_ANSWER`).
- The "Retail department" gold query reads `employees_list`, like the other gold queries.
- Add `seed: 42` to the Ollama options and add `repeat_check.py`, which runs the 25 questions 3 times.
- Drop the 2-retry run from `run_all.py`.

## Why (evidence: numbers, failing tests, what I observed)
- `start = time.perf_counter()` ran once at import, so the second and later runs in `run_all.py` reported cumulative time divided by the question count.
- `ok = result is None` passed any error as a refusal, so a syntax error or wrong-column error could pass an adversarial test by accident.
- The old held-out set had been analysed, so it was no longer a held-out set.
- Retries gave identical SQL and identical scores: 12/15 development and 7/10 held-out with 0 retries and with 2 retries.
- Three repeat runs gave 19/25 each time. One question changed its SQL between runs ("top 10 employees with the most sales": `ORDER BY SUM(amount)` versus `ORDER BY COUNT(*)`). Both versions fail on the wrong view, so the verdict did not change.

## What I rejected, and why
- Counting any error as a successful refusal: it hides crashes.
- Counting a filter block as a pass for the unanswerable question: the filter blocking it would be an accident, not the model refusing.
- Keeping the repair loop in the standard run: it never changed a result at 1.7B and doubled the run time.
- Trusting temperature 0 alone for determinism: the month question had already varied between runs.

## Result (before -> after, same test sets)
- Development: 12/15 -> 12/15. Held-out: 7/10 -> 7/10. Total 19/25 -> 19/25.
- Seconds per question: now about 2.7 to 3.1 (earlier figures after the first run were cumulative and wrong).
- The scores did not move, so the earlier numbers were right and the evaluator is now stricter about why a test passed.

## What changed in code
- `evaluate.py`: per-question timing, `judge()` with outcomes, `evaluate()` returns records.
- `dev_tests.py`: Retail gold query uses `employees_list`; `kind` added to the three adversarial tests.
- `repeat_check.py`: new.
- `sql_assistant.py`: `"options": {"temperature": 0, "seed": 42}`.
- `run_all.py`: retries 2 removed.

## Open questions
- Seeded runs still differ in SQL for one question in 25. Cause unknown (possibly GPU arithmetic). How many repeat runs are enough to trust a verdict?
- `evaluate.py` compares the leading columns positionally. An earlier experiment found this marks some correct answers as failures. `scoring.py` (order-insensitive) is not used yet.
