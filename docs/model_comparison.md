# Model comparison: qwen3:1.7b vs qwen3:4b (Phase 8, workstream 3)

Generated tables: `docs/model_comparison_tables.md` (from `results/compare_qwen3-1.7b_json_flag.json` and
`results/compare_qwen3-4b_json_flag.json` with `report_models.py`).

## Setup
- Frozen configuration (tag `eval-frozen-v2`): prompt v5_clean, output mode json_flag (hash 4c72db003b07),
  temperature 0, seed 42, think false, SQLite, Ollama 0.40.3. The prompt was tuned on qwen3:1.7b only.
- Questions: the 117 development questions, and the new held-out set (70 questions written after the freeze;
  57 form the primary set, 13 development-like templates are reported apart; docs/test_sets.md).
- qwen3:1.7b from the Ollama library, qwen3:4b imported from Qwen3-4B-Q4_K_M.gguf, both Q4_K_M
  (docs/model_provenance.md). `template_probe.py` showed the prompt reaches both the same way (897 vs 901 tokens,
  system message obeyed); a consistent 4-token difference is probably the empty thinking block, not verified.
- One run per model, from a restarted machine with at least 2300 MB free RAM (3076 and 3062 MB at start), on AC
  power, with the models unloaded first. Hardware sampled every 3 seconds.

## Accuracy
| Set | qwen3:1.7b | qwen3:4b | 4B fixed | 4B broke | sign test p |
|---|---|---|---|---|---|
| development (117) | 99 (85%, 77-90%) | 110 (94%, 88-97%) | 16 | 5 | 0.03 |
| held-out primary (57) | 25 (44%, 32-57%) | 35 (61%, 48-73%) | 12 | 2 | 0.01 |
| held-out answerable (41) | 17 (41%) | 22 (54%) | 7 | 2 | 0.18 |
| held-out refusals (16) | 8 (50%) | 13 (81%) | 5 | 0 | 0.06 |
| held-out development-like templates (13) | 9 | 12 | 3 | 0 | 0.25 |

The held-out primary row is the headline because it is unseen data; the others are descriptive. Intervals are 95%
Wilson. Unpaired intervals overlap while the paired test, which uses that both models answered the same
questions, does not.

## Findings
1. qwen3:4b is more accurate on both sets, by 11 questions on development and 10 on held-out data, although the
   prompt favours the 1.7B model.
2. Neither model comes close to its development score on held-out data (85% to 44%, 94% to 61%). This mixes
   overfitting with a harder set (the simple templates were removed by construction); the 13 development-like
   templates scored 69% and 92%, which points to difficulty, but 13 questions only suggest it.
3. Refusals: on unanswerable questions with a concept never seen in development the 1.7B passed 0 of 4 and the 4B 2
   of 4; on concepts also in development, 3 of 6 and 6 of 6. The 4B refuses more reliably; small numbers.
4. Cost of the 4B: about 1.6 to 1.7 times slower (mean 4.7 and 5.0 s per question against 2.9 s; slowest question
   10.3 s) and 6.9 s longer to load. No timeouts, no format errors, no crashes.

## Hardware behaviour (a boundary finding)
- The machine (7.86 GB RAM, GTX 1650 with 4 GB) has no memory headroom for either model. System RAM was
  97.3% used at the peak during the 1.7B run and 99.7% during the 4B run (22 MB free at the minimum); swap peaked at
  651 MB and 835 MB. The plain-text 1.7B run, which was a different run, fell to 39 MB free with 1106 MB of swap, so
  run-to-run variation is larger than the difference between the models. It follows that the 4B model does
  not by itself cause the memory pressure here; the whole system is at its limit with Ollama and Windows running.
  Nothing else can run next to either model.
- The clear difference is placement: the 1.7B model sits 100% on the GPU (1709 MB of 4096 MB). The 4B model is split
  34%/66% CPU/GPU with 2299 MB of VRAM in use, about 1.8 GB of VRAM unused. Ollama chose that split by default;
  changing it would be a different configuration and was not tried.
- Per-process memory could not be read (Ollama's resident memory stayed near 100 MB while 3.5 GB were loaded), and
  GPU utilisation is a coarse snapshot, so neither is used.

## Limits
- One run per model and set; the prompt favours the 1.7B model; held-out primary has 57 questions (interval about
  +-12 points).
- Plain-text runs of the 1.7B model were not reproducible between days (10 of 117 answers differed), so a difference
  of 3 questions or less on 117 is noise. The json_flag runs were identical across two runs.
- qwen3:4b is a local import, not the library build.

## Conclusion
For accuracy qwen3:4b is clearly the better model on this task and setup. It costs about 1.7 times the time and a
machine with nothing else running. Neither reaches an accuracy a user could rely on without checking the SQL
(61% and 44% on unseen questions).