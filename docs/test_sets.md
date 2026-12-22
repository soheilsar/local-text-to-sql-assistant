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

## Held-out set: none yet
It is written after the prompt is frozen. Commitments, fixed before it exists:

1. The author gets only the schema and the wording and gold-SQL conventions. Not the prompt, the
   few-shot examples, any development question, or any failure analysis.
2. The questions use templates and logic combinations absent from the development set.
3. The author does not see model output on them. The repository owner checks every gold query
   against its question, then commits the file.
4. After that, the prompt does not change. The set is run once per model on the frozen prompt.