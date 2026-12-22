# Phase 8 plan (written before any prompt tuning or held-out writing)

## Fixed decisions
- Output mode: json_flag (docs/structured_output.md). At the freeze, `OUTPUT_MODE` in
  `sql_assistant.py` becomes "json_flag".
- One frozen prompt for both models, tuned only on qwen3:1.7b. The comparison favours 1.7B for
  that reason, and 51 or so held-out questions cannot separate close models. Both are stated in the
  report, with intervals.

## Tuning rules (development set only: 117 questions)
1. One YAML file per version in `prompt_versions/`, with `parent` and `description`, one kind of
   change per version (rule wording OR an example swap, never both).
2. Run with `python phase5_run.py <id> --mode=json_flag`. Copy the run to `results/`, add a row to
   `results/prompt_scores.csv` with `score_row.py`, and record which questions flipped.
3. Budget: at most four new versions (v6 to v9). Stop earlier if nothing helps. Every
   iteration spends dev-set information.
4. A version is kept only if it fixes at least 3 of the failures it targets and breaks at most 2
   others. Totals alone cannot decide: a neutral sentence moves the total by up to 5.
5. No example or rule may copy a development question or its SQL structure for one failure. Few-shot
   examples never contain a date range. `check_tests.py` must pass.
6. The frozen version is committed and tagged `eval-frozen-v2`. Its prompt hash goes in the CSV.

## Held-out set
Written after the freeze, as in docs/test_sets.md. Run once per model on the frozen prompt. Planned
secondary run, declared now: the same frozen prompt in text mode on qwen3:1.7b, to test finding 4
out of sample. It is reported, and changes nothing.

## Model comparison (qwen3:1.7b vs qwen3:4b)
- SQLite, json_flag, the frozen prompt, 117 development and the new held-out questions.
- Before each run: `ollama stop <model>`, `ollama ps` empty, nothing else heavy open. Record cold
  load time (first request) apart from per-question time.
- During the 4B run: record `ollama ps` (CPU/GPU split), `nvidia-smi` (VRAM, utilisation) and RAM
  and swap, including any slowdown or swapping.
- Report accuracy with 95% intervals, time per question (median and mean), and the hardware limits.