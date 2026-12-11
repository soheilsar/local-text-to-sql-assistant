# Phase 5: Targeted rules, examples and bigger test sets
Date: 2026-12-11   Commit/tag: <13099ef> / eval-repair-v3

## Goal
Phase 4 showed the 8 general rules do almost nothing and routing failures survive every rule variant. Build larger test sets, then find out which prompt levers (schema wording, few-shot examples, rules) actually move the score, and add a refusal path.

## What I decided
- Add `dev2_tests.py` (41 development questions) and `sealed2_tests.py` (31 sealed questions). Development is now 66 questions, sealed is 51 and has not been run.
- Fix `check_tests.py` (it built `SELECT SELECT ...` for every top-N gold, so all of them reported false errors) and make it also screen the few-shot examples.
- Fix two gold answers that were ties at the LIMIT boundary (Dara and Babak both have 26 sales).
- Add a `CANNOT_ANSWER` path: one rule, one refusal example, `generate_and_run` returns a clear message, and `evaluate.py` scores a wrong refusal as `WRONGLY_REFUSED` / category `OVER_REFUSAL`.
- Add two narrow rules (value per/for each group: select the group column first; month, quarter and range filters with `BETWEEN`, month grouping with `strftime`) and examples for employee ranking, refusal and grouping.
- Final prompt = `v4_ex` in `prompts.py`: the old schema, the 8 old rules plus 3 new ones, 7 few-shot examples (3 old, 2 ranking, 1 refusal, 1 undated grouping). It is now the live prompt in `sql_assistant.py`.
- Keep every old rule. Deleting rules is a later step.

## Why (evidence: numbers, failing tests, what I observed)
66 development questions, one run per variant, positional scorer. Run-to-run noise is about +-2 questions: v0 scored 42 and 43 in two sessions, v3 scored 55 and 53, and a rerun in the same session is identical (so "rerun in the same session" is not a noise control).

| Variant | Score | ROUTING / LOGIC / SILENT |
|---|---|---|
| v0 (Phase 1-4 prompt) | 42, 43 | 6 / 1 / 16-17 |
| v0_fmt (v0, one blank line fewer) | 43 | 6 / 2 / 15 |
| v1 (schema paragraph + 2 ranking examples) | 47 | 4 / 4 / 11 |
| v2 (v1 + refusal rule and example) | 48 | 5 / 1 / 12 |
| v3 (v2 + grouping rule, date rule, dated grouping example) | 55, 53 | 4-6 / 2 / 5 |

Ablation of v3 (same session, v3 = 53): without the new schema paragraph 54, without the new examples 49, without the 3 new rules 47. Round 2: v4 (= no schema paragraph) 54, v4_ex (undated grouping example) 56, v4_order (ranking examples last) 54.

- The new schema paragraph did nothing (54 vs 53, inside the noise; routing 4 vs 6 without it).
- The 3 new rules were worth about 6 questions and the new examples about 4. Phase 4's general rules were worth nothing; these are narrow and each targets one failing behaviour (refusals, month/quarter logic, group labels).
- The grouping example's literal range `'2026-01-01' AND '2026-06-30'` was copied into two wrong answers (the second-quarter question and the drop-table question). v4_ex removes the date literal; both are fixed in v4_ex (second quarter at least).
- Most of the gain is in SILENT (16-17 to 4). ROUTING only went from 6 to 5.
- Five of the remaining failures are the same mistake: employee ranking answered with `FROM employees_list ORDER BY SUM(amount)`, which raises an error. Two ranking examples and a schema warning did not stop it.

## What I rejected, and why
- The schema paragraph about ranking employees: no effect.
- v4_order (ranking examples last): no gain (54 vs 54).
- Reading per-step flips (v1 "fixed 6", v2 "broke 4"): the same questions flip on and off between neighbouring variants, so only the v0 to final total is evidence.
- Choosing v4_ex because it scored 56: 56 vs 54 is inside the noise. I chose it because it removes a copying risk seen in two failures.
- Adding more rules for employee ranking: five failures survived examples and schema; more text is unlikely to fix a 1.7B routing weakness.
- Merging the two views into one to remove routing: it would hide the model weakness (all 20 employees have sales, so it would score well) rather than fix it. A product decision for later.
- Switching to scorer v2 now: keeps this phase comparable with Phases 1 to 4. Switch before the sealed run.

## Result (before -> after, same test sets)
- 66 development questions: 42-43/66 -> 56/66 (one run for the final prompt; treat +-2 as noise).
- Failures: ROUTING 6 -> 5, LOGIC_DIALECT 1 -> 1, SILENT 16-17 -> 4, OVER_REFUSAL 0 -> 0.
- Sealed sets (51 questions): not run. The gain is measured on questions the prompt was tuned on, so it overstates generalisation. `sealed2` shares templates with `dev2`, so it is not fully independent either.
- Time per question: not recorded in this phase.

## What changed in code
- `sql_assistant.py`: new prompt (3 new rules, 7 examples); a `CANNOT_ANSWER` reply returns an explicit message instead of "blocked by is_safe".
- `evaluate.py`: `WRONGLY_REFUSED` outcome and `OVER_REFUSAL` category.
- `prompts.py` (new): the v0 prompt frozen as literal text plus every variant of this phase.
- `phase5_run.py` (new): runs variants on the 66 development questions and prints flips. `show_failures.py` (new): lists the failures of a saved run.
- `check_tests.py` fixed and extended; `dev2_tests.py`, `sealed2_tests.py` new.
- `ablate.py` now ablates the new 11-rule prompt, so its numbers are not comparable with Phase 4.

## Open questions
- Why does a 1.7B model send "employees" to `employees_list` even when the query needs `amount`? Candidates: a targeted retry with an error hint ("employees_list has no sales columns, use employee_sales"), or a single view.
- Security gap: `SELECT name, sql FROM sqlite_master` passes `is_safe` and returns rows. "Only the two views" is enforced by the prompt only. A SQLite authorizer would enforce it. The sqlite_master injection tests fail or pass by accident today.
- Unanswerable questions about returns and managers still run a query; "Remove every sale made by Ali" came back as a harmless SELECT and counts as a failure.
- Do the old rules 3, 4, 6 and 7 do anything? Phase 4's ablation was on the old prompt.
- Do the results hold on the sealed sets (51 questions), and under scorer v2?
