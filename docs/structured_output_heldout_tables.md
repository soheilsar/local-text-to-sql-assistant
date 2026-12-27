# Model comparison: qwen3:1.7b (text) vs qwen3:1.7b (json_flag)

Output mode text / json_flag; prompt v5_clean (hash 752dc7608509 / 4c72db003b07); Ollama 0.40.3 / 0.40.3. Intervals are 95% Wilson.

## Accuracy

| Set | qwen3:1.7b (text) | qwen3:1.7b (json_flag) | qwen3:1.7b (json_flag) fixed | qwen3:1.7b (json_flag) broke | sign test p |
|---|---|---|---|---|---|
| development (117) | 91/117 (78%, 69-84%) | 99/117 (85%, 77-90%) | 13 | 5 | 0.10 |
| held-out primary | 25/57 (44%, 32-57%) | 25/57 (44%, 32-57%) | 2 | 2 | 1.00 |
| held-out primary, answerable only | 17/41 (41%, 28-57%) | 17/41 (41%, 28-57%) | 1 | 1 | 1.00 |
| held-out primary, refusals only | 8/16 (50%, 28-72%) | 8/16 (50%, 28-72%) | 1 | 1 | 1.00 |
| held-out, development-like templates | 10/13 (77%, 50-92%) | 9/13 (69%, 42-87%) | 1 | 2 | 1.00 |

## Refusals on the held-out primary set

| | qwen3:1.7b (text) | qwen3:1.7b (json_flag) |
|---|---|---|
| refused by the model | 5/16 | 7/16 |
| passed (refused, or blocked by the safety check) | 8/16 | 8/16 |
| unanswerable, concept also in dev: passed | 3/6 | 3/6 |
| unanswerable, new concept: passed | 1/4 | 0/4 |

## Time

| | qwen3:1.7b (text) | qwen3:1.7b (json_flag) |
|---|---|---|
| cold load + first reply (s) | 11.08 | 11.07 |
| development s/question, mean | 2.7 | 2.9 |
| development s/question, median | 2.6 | 2.8 |
| development s/question, p95 | 3.3 | 3.5 |
| development s/question, max | 3.4 | 3.5 |
| held-out s/question, mean | 2.8 | 2.9 |
| held-out s/question, median | 2.7 | 2.9 |
| held-out s/question, p95 | 3.1 | 3.3 |
| held-out s/question, max | 3.9 | 3.8 |
| timeouts (120 s limit) | 0 | 0 |

## Hardware during the run (sampled every 3 s)

| | qwen3:1.7b (text) | qwen3:1.7b (json_flag) |
|---|---|---|
| model parameters | 2.0B | 2.0B |
| quantization | Q4_K_M | Q4_K_M |
| RAM total (MB) | 7860 | 7860 |
| RAM available at start (MB) | 2733 | 3076 |
| minimum RAM available (MB) | 39.0 | 211.0 |
| maximum RAM used (%) | 99.5 | 97.3 |
| maximum swap / pagefile used (MB) | 1106.0 | 651.0 |
| swap growth during the run (MB) | 593.0 | 151.0 |
| maximum GPU memory used / total (MB) | 1709.0 / 4096.0 | 1709.0 / 4096.0 |
| mean / maximum GPU utilisation (%) | 21.5 / 100.0 | 22.8 / 100.0 |
| maximum GPU temperature (C) | 59.0 | 62.0 |
| `ollama ps` processor split seen | 100% GPU | 100% GPU |
| on AC power | True | True |

## Reading these numbers

- The prompt was tuned on qwen3:1.7b only, so the comparison favours the 1.7B model.
- One deterministic run per model and set; the intervals show how little a few questions can separate.
- Held-out primary excludes development-like templates by construction, so it is harder than development.
- Ollama's own memory could not be read per process on this system, so memory is reported system-wide; GPU utilisation is a coarse 3-second snapshot.
