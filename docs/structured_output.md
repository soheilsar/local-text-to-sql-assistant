# Structured output vs regex extraction (Phase 8, workstream 1)

Model qwen3:1.7b, Ollama 0.40.3, temperature 0, seed 42, prompt v5_clean, SQLite, the 117
development questions (docs/test_sets.md). One deterministic run per arm, 22 December 2026.
No held-out question was used.

## Arms
| Arm | Answer format | Schema sent as `format` |
|---|---|---|
| regex | plain text, cleaned by `extract_sql()` | no |
| json_sql_prompt_only | `{"sql": ...}` requested in the prompt, JSON examples | no |
| json_sql | same | `{sql}` |
| json_flag | `{"answerable": bool, "sql": ...}` requested, JSON examples | `{answerable, sql}` |
| control_a, control_b | plain text plus one meaningless extra sentence | no |

The control arms measure how far any small prompt change moves the score.

## Results
| Arm | Total | Answerable (98) | Refusal questions passed (19) | Refused by model | Format errors | s/question |
|---|---|---|---|---|---|---|
| regex | 88 | 77 | 11 | 6 | 0 | 2.8 |
| control_a | 88 | 77 | 11 | 6 | 0 | 2.8 |
| control_b | 93 | 81 | 12 | 7 | 0 | 2.7 |
| json_sql_prompt_only | 91 | 84 | 7 | 0 | 6 | 2.8 |
| json_sql | 96 | 84 | 12 | 4 | 0 | 2.8 |
| json_flag | 99 | 84 | 15 | 11 | 0 | 2.9 |

Exact sign test against regex (questions that changed result): json_sql_prompt_only p = 0.66,
json_sql p = 0.08, json_flag p = 0.03, control_a p = 1.00, control_b p = 0.18. Wrong refusals
were 0 of 98 in every arm.

## Findings
1. **Regex extraction was never needed.** `extract_sql()` changed 0 of 117 raw replies. Structured
   output cannot improve on a step that was not failing.
2. **What enforcement does:** it guarantees a valid reply. Without the schema the model answered
   refusals as the bare word CANNOT_ANSWER, outside the JSON (6 format errors, all counted as
   failures). With it: 0 errors. No measurable time cost.
3. **The accuracy gain on answerable questions is not attributable to structured output.** It is
   identical (84) in the arm without an enforced schema, and a meaningless sentence moved the
   total by 0 and +5. Ordinary prompt-wording sensitivity here is of the order of 5 questions.
4. **Explicit refusal field:** json_flag refused 11 of 19 refusal questions against 4 to 7 in every
   other arm, with no wrong refusals. This is the one effect outside the control range, but it is
   one run per arm on the set the prompt was tuned on (p = 0.03 uncorrected, about 0.09 after
   correcting for three arms). It is a hypothesis, tested on held-out data in docs/phase8_plan.md.
5. **One regression is not a format effect:** "sales on or after 2026-09-01" passed in regex mode
   only because the model wrote an end date of 2026-12-31; every changed prompt exposed that the
   prompt has no rule for open-ended date ranges.
6. **Valid JSON is not valid SQL.** In json_flag mode 3 of 117 replies were valid JSON holding broken
   SQL: a stray `}` after a closing quote twice, and a missing closing quote once. Two of those
   questions passed in regex mode. The schema constrains the JSON, not the string inside it. No other
   structured arm and neither text control had such a failure. A changed prompt (v6) moved two of
   the three, so they behave like model noise.
## Decision
json_flag is the output mode for tuning and for the model comparison. The reasons are the format
guarantee (important for a larger model that talks more) and finding 4, which is untested out of
sample. If held-out data does not confirm finding 4, this report says so.
The cost of json_flag at 1.7B includes these 3 questions.

## Limits
117 questions, one run per arm, in-sample, a prompt tuned for plain text, and note, examples and
schema changed together. The unenforced arm separates the schema from the note and examples, but
nothing separates the note from the examples.