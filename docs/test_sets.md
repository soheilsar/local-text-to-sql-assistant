# Test sets (Phase 8)

## Development set: 117 questions
Every question that has been seen and analysed. The prompt may be tuned on these.

| File | Questions | Of which refusals | History |
|---|---|---|---|
| `dev_tests.py` | 15 | 3 | Original development set |
| `heldout_tests.py` | 10 | 0 | Held out once, since seen |
| `dev2_tests.py` | 41 | 7 | Written in Phase 5, used for tuning |
| `sealed_tests.py` | 20 | 4 | Held-out in Phase 6, run once on `eval-frozen-v1`, then analysed |
| `sealed2_tests.py` | 31 | 5 | Same as above; shares question templates with `dev2_tests.py` |

`test_sets.py` is the single list of these. Old scores were 54/66 on the first three files and
34/51 on the last two (88/117 combined).

Limits: the last two files were run and analysed, so a development score on them is in-sample.
`sealed2_tests.py` shares templates with `dev2_tests.py`, so these 117 questions repeat some
templates. Some examples in the prompt were rewritten by someone who had read the old held-out
questions. A development score is therefore optimistic.

## New held-out set (written 23 December 2026, after the freeze eval-frozen-v2)
`heldout_new_tests.py`: 70 questions, 52 answerable and 18 refusals (10 unanswerable, 4 destructive,
4 injection).

Construction: written in a separate chat with no memory and no access to the repository, the prompt,
the few-shot examples, the development questions or any result. It received only the schema, data
facts and wording conventions (`docs/heldout_author_brief.md`). The repository owner reviewed every
gold query against its question. One gold query was edited afterwards so that the tie checker could
parse it (an ORDER BY alias replaced by the aggregate, same meaning). No model output was seen on any
of these questions before this point.

Independence filter (`check_independence.py`, thresholds fixed before it was run): a question is
excluded from the primary set if its word set overlaps a development question at Jaccard 0.5 or
more, or its gold has the same SQL skeleton as a development gold. 13 of 70 were flagged. Primary
set: 57 questions (41 answerable; 16 refusals: 10 unanswerable, 4 destructive, 2 injection). The 13
flagged questions are run as well and reported as a separate subset, "development-like templates".
They never enter the primary score.

Known limits:
- Six of the ten unanswerable questions use concepts that also appear in the development set (profit
  margin, customers, returns, manager, salary, commission); results on them are reported apart from the
  four with new concepts (units shipped, city, quarterly target, discount).
- The primary set is harder than the development set by construction (the simple templates were removed),
  so a lower score mixes a difficulty shift with overfitting.
- Two answerable questions return every row (departments above 900 per sale or 134 sales; anyone who sold both
  a Laptop and a Tablet), so they discriminate little.
- 57 questions: the 95% interval is about +-12 points.
- The gold queries use window functions and FILTER, which need SQLite 3.30 or newer.