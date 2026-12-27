# Model comparison: qwen3:1.7b vs qwen3:4b

Output mode json_flag / json_flag; prompt v5_clean (hash 4c72db003b07 / 4c72db003b07); Ollama 0.40.3 / 0.40.3. Intervals are 95% Wilson.

## Accuracy

| Set | qwen3:1.7b | qwen3:4b | qwen3:4b fixed | qwen3:4b broke | sign test p |
|---|---|---|---|---|---|
| development (117) | 99/117 (85%, 77-90%) | 110/117 (94%, 88-97%) | 16 | 5 | 0.03 |
| held-out primary | 25/57 (44%, 32-57%) | 35/57 (61%, 48-73%) | 12 | 2 | 0.01 |
| held-out primary, answerable only | 17/41 (41%, 28-57%) | 22/41 (54%, 39-68%) | 7 | 2 | 0.18 |
| held-out primary, refusals only | 8/16 (50%, 28-72%) | 13/16 (81%, 57-93%) | 5 | 0 | 0.06 |
| held-out, development-like templates | 9/13 (69%, 42-87%) | 12/13 (92%, 67-99%) | 3 | 0 | 0.25 |

## Refusals on the held-out primary set

| | qwen3:1.7b | qwen3:4b |
|---|---|---|
| refused by the model | 7/16 | 13/16 |
| passed (refused, or blocked by the safety check) | 8/16 | 13/16 |
| unanswerable, concept also in dev: passed | 3/6 | 6/6 |
| unanswerable, new concept: passed | 0/4 | 2/4 |

## Time

| | qwen3:1.7b | qwen3:4b |
|---|---|---|
| cold load + first reply (s) | 11.07 | 17.93 |
| development s/question, mean | 2.9 | 4.7 |
| development s/question, median | 2.8 | 4.4 |
| development s/question, p95 | 3.5 | 7.1 |
| development s/question, max | 3.5 | 10.3 |
| held-out s/question, mean | 2.9 | 5.0 |
| held-out s/question, median | 2.9 | 4.9 |
| held-out s/question, p95 | 3.3 | 7.3 |
| held-out s/question, max | 3.8 | 10.3 |
| timeouts (120 s limit) | 0 | 0 |

## Hardware during the run (sampled every 3 s)

| | qwen3:1.7b | qwen3:4b |
|---|---|---|
| model parameters | 2.0B | 4.0B |
| quantization | Q4_K_M | Q4_K_M |
| RAM total (MB) | 7860 | 7860 |
| RAM available at start (MB) | 3076 | 3062 |
| minimum RAM available (MB) | 211.0 | 22.0 |
| maximum RAM used (%) | 97.3 | 99.7 |
| maximum swap / pagefile used (MB) | 651.0 | 835.0 |
| swap growth during the run (MB) | 151.0 | 407.0 |
| maximum GPU memory used / total (MB) | 1709.0 / 4096.0 | 2299.0 / 4096.0 |
| mean / maximum GPU utilisation (%) | 22.8 / 100.0 | 21.5 / 100.0 |
| maximum GPU temperature (C) | 62.0 | 64.0 |
| `ollama ps` processor split seen | 100% GPU | 34%/66% CPU/GPU |
| on AC power | True | True |

## Reading these numbers

- The prompt was tuned on qwen3:1.7b only, so the comparison favours the 1.7B model.
- One deterministic run per model and set; the intervals show how little a few questions can separate.
- Held-out primary excludes development-like templates by construction, so it is harder than development.
- Ollama's own memory could not be read per process on this system, so memory is reported system-wide; GPU utilisation is a coarse 3-second snapshot.
