# Prompt versions (development set only)

Scores: results/prompt_scores.csv. Mode for all rows below: json_flag, qwen3:1.7b, 117 questions.
A version is accepted if it fixes at least 3 of its targets and breaks at most 2 other questions
(docs/phase8_plan.md). Gains are in-sample.

## v5_clean (baseline, 99/117 in json_flag mode)
18 failures: 6 routing (employee rankings sent to employees_list), 3 broken SQL strings, 4 invented
answers for unanswerable questions, 5 wrong results. Routing is not targeted: Phases 1 to 5 tried
schema text and examples on it without effect.

## v6 (parent v5_clean): rule wording
Adds two rules. Quarter definitions and "on or after / after / before" comparisons; and "the only
facts that exist are the listed columns" with three abstract examples.
Targets (6): second quarter of 2026; on or after 2026-09-01; customers who bought a Laptop;
sales cancelled in July; sales returned in June; manager of the Retail department.
Risk: the second rule's examples are close to development refusal questions, so a dev gain here
overstates what held-out data will show.
Outcome: 97/117 (v5_clean 99/117). Fixed 1 of 6 targets (on or after); the second quarter,
customers, cancelled, returned and manager questions still fail. Broke 5 questions, fixed 2
untargeted ones (the broken-SQL-string failures, which look like noise). REJECTED (needed 3 fixes
and at most 2 breaks). The existence rule moved none of the 4 refusal targets.

## v7 (parent v5_clean, because v6 was rejected): schema
Lists the values of product and department in the schema.
Targets (3): Phone sales per department; Wholesale top 3 with total; the plural 'Keyboards'.
Outcome: (to be filled)