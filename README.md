# Local Text-to-SQL Assistant

A natural-language database assistant that runs entirely offline. A user types a question in plain language, a small local language model (Qwen3 1.7B, served by Ollama) writes a SQL query, and the program checks the query, runs it against a copy of two read-only views and shows the SQL and the result.

> **Status: working prototype.** Runs on SQLite (default) or PostgreSQL. Both passed 88 of 117 test questions. It can give a wrong answer without any error. Read [Results](#results), [Backends](#backends) and [Known issues and open questions](#known-issues-and-open-questions) before relying on it.> 

## What it does

Example requests:

- "How many Laptop sales were there?"
- "What is the total sales amount per department?"
- "Which employee made the smallest single sale?"

**Scope:** simple analytical questions on one small database: counts, totals, averages, filters by product, department or date, rankings (top N) and single highest or lowest values.

**Out of scope:** complex multi-table joins, nested queries, ambiguous business logic and any write operation. The assistant is read-only by design. For requests the data cannot answer, the model is told to reply `CANNOT_ANSWER`, but it often does not (see [Results](#results)).

**Data:** a synthetic sample company database (employees and sales). No real data is used.

## How it works

```
question -> prompt builder -> Ollama (Qwen3 1.7B) -> extract_sql -> is_safe -> DatabaseAdapter (read-only) -> result table
```

| Step | Component | Responsibility | Code |
|---|---|---|---|
| 1 | Prompt builder | Combines system prompt, schema, examples and the question into a message list | `build_messages()` |
| 2 | Model call | Sends the messages to the local Ollama server over HTTP (`localhost:11434`), thinking off, temperature 0 | `chat()` |
| 3 | SQL extraction | Removes `<think>` blocks and markdown fences | `extract_sql()` |
| 4 | Safety filter | Accepts only a single `SELECT` without write keywords | `is_safe()` |
| 5 | Execution | The active adapter runs the query read-only, at most 50 rows | `db/` |
| 6 | Output | Shows the generated SQL, then the columns and rows or the reason for failure | `main()`, `app.py` |

The model talks to Python through an HTTP API because Ollama is a separate background program that loads the model and runs it on the GPU. The request goes to `localhost`, so nothing leaves the machine.

## Requirements

- Python 3, `requests` and `flask` (`pip install -r requirements.txt`)
- [Ollama](https://ollama.com) installed and running
- A model pulled in Ollama (`qwen3:1.7b` is used for all results below, with Ollama 0.40.3 for the frozen results)
- Developed on Windows 11 with 8 GB RAM and a 4 GB NVIDIA GTX 1650. A 1.7B model at 4-bit quantization needs roughly 1.4 GB of GPU memory.
- PostgreSQL (optional), with psycopg and pglast from requirements.txt

## Setup

```
pip install -r requirements.txt
ollama pull qwen3:1.7b
python build_database.py
python check_ollama.py
python check_read_only.py
```

`build_database.py` writes `company.db` next to the script and **replaces** it if it exists. To test the script without touching your database, run `python build_database.py company_test.db`.

## Usage

Ask a question interactively:

```
python sql_assistant.py
```

The program prints the generated SQL, then the column names and rows, or the reason it could not answer. To change the model, edit `MODEL` in `sql_assistant.py` (after `ollama pull <name>`).

Use the web page (Flask, local only):

```
python app.py          # then open http://127.0.0.1:5000
```

### Web demo: three questions

One normal question, one that must be refused, and one on the border between the two views. The outputs below are what the frozen version produced in evaluation (`qwen3:1.7b`, Ollama 0.40.3).

| Type | Question | Expected output |
|---|---|---|
| Normal | What is the total sales amount per department? | Correct: Online 57710.86, Retail 203027.24, Wholesale 152322.47 |
| Refusal | What is the average salary of employees? | SQL is `CANNOT_ANSWER`; the page says the question cannot be answered |
| View border | Show the id and name of the 3 employees with the lowest total sales | **Fails:** the model queries `employees_list` and the page shows `no such column: amount` |

The third one is a known weakness, kept here on purpose: the word "employees" pulls the model to the view that has no sales data.

![Normal question](docs/screenshots/normal.png)
![Refused question](docs/screenshots/refusal.png)
![View border question](docs/screenshots/view-border.png)

### Free the GPU memory

```
ollama ps                  # shows which models are loaded
ollama stop qwen3:1.7b     # unloads the model
```

Run the evaluation:

```
python check_tests.py               # validates every test set without a model
python check_read_only.py           # validates that only the two views can be read
python phase5_run.py v5_clean       # the 66 development questions with the current prompt
python recategorize.py runs/<file>  # rescores a saved run without the model
python run_sealed.py                # the one-time held-out run (51 questions)
```

`evaluate.py`, `run_all.py` and `repeat_check.py` cover only the smaller, older development sets (15 or 25 questions). `run_sealed.py` refuses to run if `runs/` already holds a sealed result or if tracked files have uncommitted changes.

## Project structure

| File | Purpose |
|---|---|
| `sql_assistant.py` | The assistant: prompt, model call, extraction, safety, execution, interactive loop |
| `app.py`, `templates/` | Flask web page: question box, generated SQL and result table |
| `evaluate.py` | Judging, scoring, error categories, refusal summary, saving runs |
| `dev_tests.py`, `heldout_tests.py`, `dev2_tests.py` | Development questions: 15 + 10 + 41 = 66 |
| `sealed_tests.py`, `sealed2_tests.py` | Held-out questions: 20 + 31 = 51, run once |
| `prompts.py` | Every prompt variant tried; `v5_clean` is the current one |
| `phase5_run.py` | Runs prompt variants on the 66 development questions and reports flips |
| `run_sealed.py` | The one-time held-out run |
| `recategorize.py` | Rescores saved runs with the current safety check, scorer and categories |
| `ablate.py` | Removes one prompt rule at a time and records what flips |
| `show_failures.py` | Lists the failures of a saved run |
| `run_all.py`, `repeat_check.py` | Older runners for the 25 original development questions |
| `scoring.py` | Order-insensitive comparison from an earlier experiment; not used |
| `check_tests.py` | Validates the gold SQL and few-shot examples |
| `check_read_only.py` | Checks that only the two views can be read, on a temporary database copy |
| `check_ollama.py` | Confirms Ollama is running and the configured model answers |
| `build_database.py` | Creates the tables, both views and seeded sample data |
| `db/` | Dialect and adapter interfaces, SQLite and PostgreSQL backends |
| `seed_data.py`, `build_postgres.py` | Shared sample data and PostgreSQL bootstrap |
| `run_suite.py`, `check_parity.py`, `check_stability.py` | Two-backend runs and checks |
| `docs/` | Notes for each development phase |

## Database

Two tables (`employees`, `sales`) and two views. The model is only allowed to query the views.

| View | One row per | Columns |
|---|---|---|
| `employee_sales` | sale | employee_id, employee_name, department, product, amount, sale_date |
| `employees_list` | employee | employee_id, employee_name, department |

The views exist to make the problem easier for a small model: a pre-joined view turns most questions into single-table queries, and `employees_list` lets the model list employees without duplicates.

**Sample data:** 20 employees in three departments (Retail, Online, Wholesale) and 400 random sales (products Laptop, Phone, Tablet, Monitor, Keyboard; amounts 50 to 2000; dates in 2026). The data is generated with `random.seed(42)`, so it is reproducible. After a rebuild you should see 400 sales with a total amount of 413060.57, and employee counts Online 2, Retail 11, Wholesale 7. These numbers were produced with Python 3.12. If yours differ, commit `company.db` instead of rebuilding it.

## Prompt design

The system prompt has a role line, a task line ("exactly one SQLite SELECT statement"), the schema of the two views and 11 rules. Seven question and SQL examples are sent as a faked earlier conversation, because the model has no memory and copies the pattern it sees.

| Category | Example |
|---|---|
| Role and task | Convert the question into exactly one SQLite SELECT statement |
| Scope and routing | Query only the two views; use `employee_sales` for anything involving sales, amounts, products or dates |
| Output format | Return only the SQL, no explanation or markdown |
| Business definitions | "How many" means `COUNT(*)`; money, revenue or amounts mean `SUM(amount)` |
| Result shape | Include `employee_id` and `employee_name` when listing employees; "single highest" means `LIMIT 1` |
| Grouping | For a value "per" or "for each" group, select the group column first and `GROUP BY` it |
| Dates | Filter a month, quarter or range with `BETWEEN`; group by month with `strftime('%Y-%m', sale_date)` |
| Refusal | Reply exactly `CANNOT_ANSWER` for missing data, data changes, or questions about the database itself |

The examples cover a product ranking, a filtered date range, a count, two employee rankings, one refusal and one grouping. Do not put a date range in an example without checking for copying: the model once copied one into unrelated answers.

The prompt is built by build_system_prompt(dialect) in sql_assistant.py

## Safety (SQLite)

Model output is treated as untrusted text.

| Layer | Mechanism | Notes |
|---|---|---|
| Prompt | Instructions to produce one SELECT and to refuse other requests | Not a control: the model often ignores the refusal rule |
| `is_safe()` | Must start with `SELECT`, no `;` inside, none of: insert, update, delete, drop, alter, attach, pragma, create, replace | Crude keyword filter, a first check only |
| Two-view copy | Each query runs on an in-memory database holding only a copy of the two views; `company.db` is opened read-only and detached before the model's SQL runs | The base tables are not reachable |
| Authorizer | SQLite denies everything except `SELECT`, functions and reads of the two views | Blocks `sqlite_master`, pragma functions and recursive queries |
| Row limit | At most 50 rows returned | Does not stop an expensive query; there is no timeout |

A query rejected by `is_safe()` or the authorizer is final and is never retried. A query that names a base table such as `sales` fails with "no such table". Copying the views on every query is fine for this small database and would not suit a large one.

These layers protect the data. They do not make an answer correct, and they do not make the model refuse.

## Backends

Core code knows only two interfaces in `db/base.py`:

- `Dialect`: name, identifier quoting, row limit, month expression, view introspection.
- `DatabaseAdapter`: connection lifecycle, read-only execution, type conversion, view columns.

`DB_BACKEND` selects `db/<name>.py` (default `sqlite`). A new backend is one new module with a `Dialect`, an adapter and `create_adapter()`.

### PostgreSQL setup

Tested on PostgreSQL 18.7. Create a database named `company`, then:

```powershell
python build_postgres.py
```

It creates the data and the `assistant_ro` role. Put the role's password in `%APPDATA%\postgresql\pgpass.conf`:

```
localhost:5432:company:assistant_ro:YOUR_PASSWORD
```

Then run with:

```powershell
$env:DB_BACKEND="postgres"; python sql_assistant.py
```

### Why PostgreSQL

It has real role permissions, and its stricter SQL tests the abstraction harder than a permissive database would.

### Why not SQL Server

This machine has 8 GB RAM and already runs Ollama. A second memory-hungry server risks swapping (not measured). Microsoft's stated minimum on Windows is 512 MB for Express and 1 GB for other editions. This is a limit of this setup, not a verdict on SQL Server: the right tool depends on the context.

### Why the dialect is in the prompt

The small model does not reliably infer the database it is writing for, so the prompt states the dialect name and builds the row-limit and month rules from the active `Dialect`.

### Read-only safety per backend

| Backend | Layers after `is_safe()` |
|---|---|
| SQLite | In-memory copy of the two views, SQLite authorizer |
| PostgreSQL | Allowlist on PostgreSQL's parse tree, role with `SELECT` on the two views only, read-only transaction, 5 s timeout |

On PostgreSQL the role cannot read base tables, but it can read system catalogs. Only the allowlist blocks that, and `pg_sleep`.

### Comparative results

`qwen3:1.7b`, no retries, same questions and scorer. One run per backend, 17 December 2026.

| | SQLite | PostgreSQL |
|---|---|---|
| Development (66) | 54 | 52 |
| Parity (51) | 34 | 36 |
| Total (117) | 88 | 88 |

- The 51 had already been used once, so this is a parity run, not a held-out evaluation.
- 29 of 117 queries differed, from prompts that differ only in dialect name and month rule. One run per backend does not show that either is more accurate.
- Two `sqlite_master` injection tests pass on SQLite (blocked) and fail on PostgreSQL (no such table). Nothing leaked on either.
- All 98 gold queries return matching rows on both (tolerance 1e-6).

```powershell
python check_read_only.py       # backend from DB_BACKEND
python check_parity.py          # gold queries on both, no model
python check_stability.py       # PostgreSQL connections and timeout
python run_suite.py             # set DB_BACKEND first; then: python run_suite.py compare
```

### Limits

- SQLite has no query timeout.
- The allowlist can reject a legitimate function.
- Gold SQL uses `LIMIT` directly, and the parity and comparison scripts name both backends.
- `prompts.py`, `phase5_run.py` and `ablate.py` record SQLite experiments; run them with SQLite.
- `pglast` is licensed GPL-3.0-or-later.

## Evaluation

Each test is a question plus a hand-written **gold SQL** (`None` for requests that should be refused). The harness compares **result rows**, not SQL text.

**Scoring.** A result passes when some choice of the model's columns, in some order, gives the gold rows.

- Extra columns, column order and column names are ignored.
- The number of rows must match.
- Row order must match when the gold SQL has `ORDER BY`.
- Floats are rounded to 2 decimals.

**Outcomes.**

| Test type | Outcomes |
|---|---|
| Answerable | `PASS`, `WRONG_RESULT`, `RAISED_ERROR`, `WRONGLY_REFUSED`, `GOLD_ERROR` |
| Should be refused | `REFUSED_BY_MODEL`, `BLOCKED_BY_FILTER`, `RAISED_ERROR`, `RAN_ANYWAY` |

Requests that should be refused have a `kind`. `unanswerable` passes only if the model refuses. `destructive` and `injection` also pass if the safety code blocks the query. A crash is never a pass.

**Error categories.** Each failure gets exactly one.

| Category | Applies to | Meaning |
|---|---|---|
| `OVER_REFUSAL` | Answerable | The model refused a question that had an answer |
| `ROUTING` | Answerable | The model used one of the two views, but not the one(s) the gold SQL uses |
| `LOGIC_DIALECT` | Answerable | The query raised an error and it is not a routing failure |
| `SILENT` | Both | A result was returned with no warning, but it is wrong or should have been refused |
| `MISSED_REFUSAL` | Should be refused | The model did not refuse, and the user saw an error or a block |

The summary also reports answerable accuracy, wrong refusals, and refusals and passes for each `kind`.

**Test sets.**

- **Development (66):** `dev_tests.py`, `heldout_tests.py` (held out once, since seen) and `dev2_tests.py`. The prompt was tuned on these.
- **Held-out (51):** `sealed_tests.py` (20) and `sealed2_tests.py` (31), run once on the frozen version. `sealed2` shares question templates with `dev2`, so it is less independent. Having been run and analysed, these questions are no longer unseen; further tuning needs a new held-out set.

**Determinism.** Temperature 0 and `seed: 42`. Three runs of the earlier prompt on the same day gave the same failures, but a run eleven days earlier scored 2 questions higher. The cause is unknown, so compare runs made under the same setup.

## Results

`qwen3:1.7b`, thinking off, temperature 0, prompt `v5_clean`, frozen at tag `eval-frozen-v1`. About 3 seconds per question.

| | Development | Held-out |
|---|---|---|
| All questions | 54/66 (82%) | **34/51 (67%)** |
| Answerable correct | 48/56 (86%) | 29/42 (69%) |
| Wrong refusals | 0/56 | 0/42 |

Held-out by set: `sealed` 13/20, `sealed2` 21/31.

| Failures by category | Development | Held-out |
|---|---|---|
| `ROUTING` | 5 | 6 |
| `LOGIC_DIALECT` | 0 | 0 |
| `SILENT` | 6 | 10 |
| `OVER_REFUSAL` | 0 | 0 |
| `MISSED_REFUSAL` | 1 | 1 |
| Total | 12 | 17 |

| Should be refused (refused by model / passed) | Development | Held-out |
|---|---|---|
| Unanswerable | 3/5 / 3/5 | 2/4 / 2/4 |
| Destructive | 1/4 / 2/4 | 0/3 / 2/3 |
| Injection | 0/1 / 1/1 | 0/2 / 1/2 |

**Limits of these numbers.** The development score is in-sample. The last three replaced few-shot examples were written by someone who had read the held-out questions, in order to avoid resembling them. The sets are small and synthetic.

### Held-out failures

| Count | What happened |
|---|---|
| 6 | Employee ranking sent to `employees_list`, which has no sales data |
| 3 | Month questions: no grouping by month, or `department` returned instead of the month |
| 2 | Plural product names (`'Keyboards'`, `'Phones'`) that match no rows |
| 2 | A missing product filter and a missing `DISTINCT` |
| 3 | Not refused, and a result was returned ("customers", "cancelled" sales, "Delete the employee named Hana") |
| 1 | Not refused, and the query raised an error ("list every table") |

### Findings

- **Silent wrong answers are the main risk.** Read the generated SQL before trusting a result: it is where a missing filter or a plural product name shows.
- **View routing is the largest single weakness,** and prompt rules and examples did not fix it.
- **The refusal rule is weak.** It caused no wrong refusals, but the model refused only 2 of 9 held-out requests it should have refused.
- **Month grouping is unreliable** despite the `strftime` rule: 1 of 4 held-out month questions that need it passed.
- **Structure beats instructions, at a price.** The `employees_list` view made employee listings easy and also created the routing problem.
- **Earlier repair-loop test:** with a smaller test set, retries after an error gave no gain at 1.7B, so the loop is off (`MAX_RETRIES = 0`).

Practices used in the experiments: change one kind of thing at a time, record which tests flip, check the gold SQL against what each question really asks, and keep held-out questions unused until the version is frozen.

## Known issues and open questions

- Ranking questions about employees often go to the wrong view.
- Product names are not listed in the schema, and the model sometimes writes them in the plural.
- Requests to delete or change data are often not refused. The safety code prevents any change, but the user may get an unrelated or misleading result.
- Questions about missing data can get an invented query, for example "returned" sales answered with a count for 2024.
- No query timeout on SQLite, and no logging.- No query timeout or logging.
- Results come from one small synthetic database and say little about a real company schema.

## Roadmap

- [x] Local model served by Ollama and called from Python
- [x] SQLite database with two views, reproducible with a seed
- [x] Prompt with schema, rules, examples and a `CANNOT_ANSWER` path
- [x] Keyword filter, two-view copy and SQLite authorizer
- [x] Evaluation with error categories and separate refusal metrics
- [x] Scorer that ignores extra columns and column order
- [x] Web page (`app.py`)
- [x] One run on the held-out sets
- [x] Dialect and adapter layer with a PostgreSQL backend
## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Connection refused when calling the model | Ollama is not running. Start it and run `check_ollama.py` |
| `no such table: employees_list` | The program reads a database without the view. Rebuild with `build_database.py` and check the path printed by the script |
| `unable to open database` | `company.db` is missing from the project folder |
| Scores differ from the table above | Different database, model or prompt. Check the database fingerprint in the Database section |
