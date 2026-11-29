# Phase 3: Sealed test set
Date: 2026-11-29   Commit/tag: <hash or eval-repair-v1>

## Goal
Have questions that no prompt change has been tuned on, so the final score of a configuration is not inflated by memorising known failures.

## What I decided
- The 25 existing questions (15 development plus 10 old held-out) are all development questions now.
- Write 20 new questions in `sealed_tests.py`: 3 employee rankings, 5 grouping questions, 5 date questions, 3 controls, 4 adversarial (2 unanswerable, 1 destructive, 1 injection).
- The sealed set is not part of `run_all.py`. It is run once per finished configuration, never while tuning.
- Add `injection` as an adversarial kind (a filter block passes, like `destructive`).

## Why (evidence: numbers, failing tests, what I observed)
- All 6 current failures come from questions I have already read and analysed, so any prompt fix could be fitted to them.
- With 25 questions and one flaky question, one flip means nothing. A larger, fresh set is needed to see real effects.
- The new questions target the observed failure types: employee rankings (routing), grouping with labels and date logic (silent failures), unanswerable and injection requests (refusal).

## What I rejected, and why
- Re-using the old held-out set: it has been seen.
- "Which 4 employees made the fewest sales?": ranks 3 and 4 tie at 14 sales, so tie order could fail a correct answer. Changed to 2 employees.
- "Which products did the Retail department sell?": every department sells every product, so a wrong query would also pass. Replaced by the smallest Keyboard sale.
- Running the sealed set now to see a baseline: that would use up its purpose.

## Result (before -> after, same test sets)
- Not run on any model yet.
- Sanity check without a model: using the gold SQL as the answer passes 16 of 16 regular questions (the 4 adversarial ones fail, as expected, because no refusal exists).

## What changed in code
- `sealed_tests.py`: new.
- `evaluate.py`: `injection` kind accepted in `judge()`.

## Open questions
- The gold SQL needs review against the business meaning ("highest total Laptop sales amount" means the sum of amounts; "fewest sales" means the number of sales).
- When the prompt phase ends, run the sealed set once per model and record the numbers here.
