# Phase 8: Model behaviour and how it is measured
Date: 2026-12-27   Commit/tag: phase8-complete (frozen configuration: eval-frozen-v2)

## Goal
After the data layer and the UI were settled, look at how the model is called and how its behaviour is
measured: rebuild the held-out set, test structured output against regex extraction, move prompts into
versioned YAML files, and compare qwen3:1.7b with qwen3:4b with accuracy, time and hardware behaviour.
Prompt tuning only on development data. No LangChain or LlamaIndex.

## What I decided
- The 51 questions of the Phase 6 held-out sets became development data (117 in total, `test_sets.py`).
- New held-out set (`heldout_new_tests.py`, 70 questions), written after the prompt freeze in a separate chat with
  no memory, which got only the schema, data facts and wording conventions (`docs/heldout_author_brief.md`).
  A mechanical filter (`check_independence.py`: word overlap 0.5 or the same SQL skeleton) removed 13 questions
  from the primary set. Primary set: 57 questions. The 13 are run too and reported apart.
- Every saved run now records the model, prompt id and hash, output mode, Ollama version and the raw replies.
  The `MODEL` import-by-value bug in `evaluate.py` was fixed first, so runs carry the right label.
- Prompts live in `prompt_versions/*.yaml`. `v5_clean` was migrated byte-identically (same prompt hash).
- Output modes: plain text (regex), JSON `{sql}` with and without an enforced schema, and JSON
  `{answerable, sql}` (`json_flag`). `json_flag` is the frozen mode.
- Tuning rules were fixed before any tuning (`docs/phase8_plan.md`): at most 4 versions, one kind of change per
  version, a version is kept only if it fixes at least 3 of its targets and breaks at most 2 other questions.
- One frozen prompt for both models, tuned only on qwen3:1.7b. Held-out questions run once per model, enforced by
  guards in `compare_models.py` (clean tree, tag, frozen files, prompt hash, free RAM of at least 2300 MB).
- The held-out primary set is the headline for the model comparison. Time and hardware are secondary.

## Why (evidence: numbers, failing tests, what I observed)
- Regex extraction was never needed: `extract_sql()` changed 0 of 66, 0 of 117 and 0 of 187 raw replies.
- Structured-output arms on 117 development questions (regex 88): JSON without schema 91 (6 format errors, all
  refusals answered as the bare word CANNOT_ANSWER), `{sql}` enforced 96, `json_flag` 99. Two neutral-sentence
  controls gave 88 and 93, so ordinary prompt-wording noise is about 5 questions.
- Held-out check, same 1.7B model: plain text 25/57, `json_flag` 25/57 (refusals 8/16 in both). The refusal gain
  seen on development did not replicate. A plain-text re-run on development gave 91 instead of 88 (10 of 117
  answers differed); two `json_flag` runs on different days were identical.
- Tuning: `v6` (date and existence rules) 97/117, fixed 1 of its 6 targets, broke 5. `v7` (value lists in the
  schema) 98/117, fixed 3 of 3 targets, broke 4. Both rejected. The 18 remaining failures: 6 routing (employee
  rankings sent to `employees_list`, which earlier phases showed prompt text does not fix), 3 broken SQL strings
  (a stray `}` or a missing quote inside the JSON string), 4 refusals not made, 5 wrong results.
- Model comparison (frozen configuration): held-out primary 4B 35/57 against 1.7B 25/57, paired sign test p = 0.01
  (12 fixed, 2 broke); development 110/117 against 99/117, p = 0.03. Held-out refusals: 13/16 against 8/16.
- The imported 4B has `TEMPLATE {{ .Prompt }}` in its Modelfile. `template_probe.py`: prompt tokens 897 against
  901, and the system message was obeyed, so the prompt reaches it like the 1.7B's.
- Hardware: 1.7B sits 100% on the GPU (1.7 GB), 2.9 s per question. 4B runs 34%/66% on CPU/GPU (2.3 of 4 GB VRAM
  in use), 4.7 to 5.0 s per question, 6.9 s longer to load, no timeouts. Free RAM fell to 22 MB (4B) and to 211 MB
  and 39 MB (1.7B, two runs); swap peaked at 835, 651 and 1106 MB. The whole 8 GB machine is at its limit during
  any run; the clear difference between the models is the CPU/GPU split.

## What I rejected, and why
- Trusting regex-only extraction as a risk to remove: it was not failing. Structured output stays for validity
  and repeatability, not accuracy.
- `json_sql_prompt_only` (JSON requested but not enforced): 6 format errors on refusals.
- `json_sql` (schema without the refusal flag): refusals 4 of 19, no gain over regex beyond the controls' range.
- More tuning after `v6` and `v7`: 2 of 4 attempts left unused on purpose. Gains of 1 to 3 questions cannot be
  told from noise, and each iteration spends development-set information.
- Another rule or example for employee-ranking routing: tried in Phases 1 to 5 without effect.
- The first local 4B import (Q5_K_M, 4.1 GB): the quantization differs from the 1.7B's Q4_K_M and it was split
  43%/57% CPU/GPU. Replaced by a Q4_K_M import.
- A free-RAM guard of 3500 MB: a restarted machine reached 2742 MB, so it was set to 2300 MB from that measurement.
- Ollama's per-process memory and GPU utilisation as evidence: the first stayed near 100 MB with a 3.5 GB model
  loaded, the second is a 3-second snapshot. Memory is reported system-wide.
- Changing the GPU layer count for the 4B model: a different configuration, outside this phase.

## Result (before -> after, same test sets)
| | Before (Phase 7, plain text) | After (frozen, `json_flag`) |
|---|---|---|
| Development (117), qwen3:1.7b | 88 (first run), 91 (re-run) | 99 |
| Held-out primary (57), qwen3:1.7b | 25 (plain text) | 25 |

| Frozen configuration | qwen3:1.7b | qwen3:4b |
|---|---|---|
| Development (117, in-sample) | 99 (85%) | 110 (94%) |
| Held-out primary (57, unseen) | 25 (44%, 95% CI 32-57%) | 35 (61%, 48-73%) |
| Seconds per question | 2.9 | 4.7 to 5.0 |

The development gain from `json_flag` is within noise (p = 0.10 against the plain-text re-run) and absent on
held-out data. The 4B advantage appears on both sets, although the prompt favours the 1.7B model. Both models score
far lower on unseen questions; overfitting and a harder set (the simple templates were removed by construction)
cannot be separated here. Tables: `docs/model_comparison_tables.md`, `docs/structured_output_heldout_tables.md`.

## What changed in code
- `sql_assistant.py`: `OUTPUT_MODE` (default `json_flag`), schemas, `encode_example()`, `parse_reply()`, `format`
  sent to Ollama, `PROMPT_ID`, raw replies returned to the caller.
- `evaluate.py`: reads `s.MODEL` at call time; saves model, prompt id and hash, output mode, Ollama version, raw
  replies and format errors in every run.
- `prompt_loader.py`, `prompt_versions/` (`v5_clean`, `v6`, `v7`), `test_sets.py`, `heldout_new_tests.py`,
  `check_independence.py`; `check_tests.py` covers the new set and the YAML prompts.
- `phase5_run.py` runs YAML prompts in any output mode; `run_sealed.py` is retired.
- `structured_run.py`, `format_smoke.py`: the structured-output experiment. `compare_models.py`, `hwmon.py`,
  `stats_util.py`, `report_models.py`: the model comparison with guards, timing and hardware log.
- Helpers: `compare_runs.py`, `failures.py`, `show_question.py`, `score_row.py`, `extraction_check.py`,
  `template_probe.py`.
- Records: `results/prompt_scores.csv` and the saved runs in `results/`; documents: `docs/test_sets.md`,
  `docs/phase8_plan.md`, `docs/prompt_versions.md`, `docs/structured_output.md`, `docs/model_comparison.md`,
  `docs/model_provenance.md`.

## Open questions
- Why are plain-text runs not reproducible while `json_flag` runs are? A grammar that leaves few near-tied
  tokens is a guess, not tested.
- How much of the drop from development to held-out is overfitting and how much is difficulty? A held-out set with
  the same template mix as development would separate them.
- Employee-ranking routing (6 of 18 development failures): a repair loop that feeds the error text back, or a
  single view?
- Would a smaller context or an explicit GPU layer count let the 4B model run fully on the 4 GB GPU, and how much
  faster would it be?
- Does the library `qwen3:4b` behave like the imported file? The consistent 4-token prompt difference is
  probably the empty thinking block, not verified.
- Can the stray `}` and missing quote inside `json_flag` SQL strings (3 of 117 at 1.7B) be prevented with a pattern
  in the schema?
- A larger held-out set: 57 questions give an interval of about +-12 points, and the refusal subsets have 16 and
  6 and 4 questions.