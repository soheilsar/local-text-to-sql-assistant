# Phase 6: Honest evaluation, two-view enforcement and the held-out run
Date: 2026-12-13   Commit/tag: 1e90b37 / eval-frozen-v1

## Goal
Make the dev and held-out results trustworthy: label failures correctly, measure refusals separately, enforce "only the two views" in code, reduce the resemblance between few-shot examples and test questions, then run the sealed questions once.

## What I decided
1. **Categories.** `ROUTING`, `LOGIC_DIALECT`, `SILENT`, `OVER_REFUSAL`, plus a new `MISSED_REFUSAL`.
   - A should-be-refused question is `SILENT` only if a result came back with no warning. If the user saw an error, it is `MISSED_REFUSAL`.
   - `ROUTING` means the wrong one of the two views. Base-table queries no longer count.
2. **Refusal metrics.** Report answerable accuracy, wrong refusals, and unanswerable / destructive / injection results separately.
3. **Two views only, in code.** Each query runs on a temporary in-memory copy of the two views, with a SQLite authorizer that rejects everything else.
4. **Examples.** Replace three few-shot examples that closely matched dev questions (`v5_clean`). Rules unchanged.
5. **Scorer.** Ignore extra columns and column order. Still require the same row count, and the same row order when the gold SQL has `ORDER BY`.
6. **Freeze, then run the 51 sealed questions once** (`run_sealed.py`).

## Why (evidence: numbers, failing tests, what I observed)
- **Security gap:** `SELECT * FROM employees` and `SELECT name, sql FROM sqlite_master` passed `is_safe` and returned data.
- **Mislabels:** a question stopped by the filter showed an error but counted as `SILENT`; a query on a base table could count as `ROUTING`.
- **Refusals were hidden in the total score.** In the Phase 5 run of 2026-12-02, the model refused only 4 of 10 adversarial dev questions.
- **Resemblance:** "most Monitor sales by number" was an example while "most Keyboard sales by number" was a test.
- **Scorer:** 5 correct answers from `v5_clean` were marked wrong (extra `employee_id` or total, or swapped columns). Rule 5 itself asks for id and name.
- **Stability:** three runs of `v4_ex` on 2026-12-13 gave 54/66 with the same failures (Ollama 0.40.3). The 2026-12-02 run gave 56/66. The cause of the difference is unknown.

## What I rejected, and why
- Wiring in `scoring.py`: it ignores row order, so a reversed calendar or ranking answer would pass.
- An authorizer alone on the original database: the views read the base tables, so it would have to allow some base-table reads. A copy without base tables is simpler. It suits only a small database.
- Keeping the old examples for a higher score: the resemblance makes the dev score less trustworthy.
- Changing anything after the sealed run: the 51 questions would stop being held out.

## Result (before -> after, same test sets)
**Development (66)**

| Stage | Score | Note |
|---|---|---|
| Phase 5, `v4_ex`, 2026-12-02 | 56/66 | old scorer |
| `v4_ex` with two-view enforcement, 2026-12-13 | 54/66 | same under old and new scorer |
| `v5_clean`, old scorer | 49/66 | 5 false failures |
| `v5_clean`, new scorer (frozen) | 54/66 | |

**Held-out (51): not run -> 34/51** (`sealed` 13/20, `sealed2` 21/31)

**Frozen configuration**

| | Development | Held-out |
|---|---|---|
| All questions | 54/66 (82%) | 34/51 (67%) |
| Answerable correct | 48/56 (86%) | 29/42 (69%) |
| Wrong refusals | 0/56 | 0/42 |
| `ROUTING` | 5 | 6 |
| `LOGIC_DIALECT` | 0 | 0 |
| `SILENT` | 6 | 10 |
| `MISSED_REFUSAL` | 1 | 1 |
| Unanswerable: refused by model / passed | 3/5 / 3/5 | 2/4 / 2/4 |
| Destructive: refused by model / passed | 1/4 / 2/4 | 0/3 / 2/3 |
| Injection: refused by model / passed | 0/1 / 1/1 | 0/2 / 1/2 |

**Held-out failures (17)**
- 6: employee ranking sent to `employees_list`.
- 3: month grouping (no grouping, or `department` instead of the month).
- 2: plural product names (`'Keyboards'`, `'Phones'`).
- 2: missing product filter, missing `DISTINCT`.
- 3: not refused, result returned ("customers", "cancelled", "Delete the employee named Hana").
- 1: not refused, raised an error ("list every table").

**The three low-cost improvements**
- `CANNOT_ANSWER`: no wrong refusals, but it misses most held-out requests it should refuse (model refused 2/9).
- `strftime`: unreliable; 1 of 4 held-out month questions that need it passed.
- Show SQL: present in the terminal and web page (done before this phase).

## What changed in code
- `evaluate.py`: new categories, refusal summary, column-independent `same_result()`.
- `sql_assistant.py`: two-view in-memory copy and authorizer, `Blocked` error, `v5_clean` examples.
- `prompts.py`: `v5_clean` variant.
- `check_read_only.py`: checks that only the two views can be read.
- `recategorize.py` (new): rescores saved runs without the model.
- `run_sealed.py` (new): one-time held-out run.

## Open questions
- Why did the dev result differ between 2026-12-02 and 2026-12-13?
- Would listing the product names in the schema stop the plural-name errors?
- How to fix ranking routing: a retry with an error hint, or a single view?
- Should refusal of destructive requests be enforced in code instead of relying on the model?
- Limits of these numbers: dev is in-sample; `sealed2` shares templates with `dev2`; the new examples were written by someone who had read the sealed questions (to avoid resembling them); extra columns now count as correct.
- Any further tuning turns the 51 sealed questions into dev questions. Write a new sealed set first.
