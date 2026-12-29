# Codex Evidence Pack — AskLedger

## Review the four steps

[Run the demo](../README.md#start-from-a-clean-checkout) ·
[Download v0.1.0](https://github.com/Hou-mingyuan/askledger-text2sql/releases/tag/v0.1.0) ·
[Read the development history](https://github.com/Hou-mingyuan/askledger-text2sql/commits/main/)

AskLedger turns questions about a synthetic finance and supply-chain snapshot
into reviewable, bounded SQL and result tables. Start with the unpaid totals
example, then try **Test guardrail**. The same endpoint handles both requests.

| Step | What to check | Evidence |
| --- | --- | --- |
| 1. Data, API and SQL policy | Five synthetic tables, live schema and health. A four-way join hit the one-second timeout. The next query counted 183 invoices. | [HTTP](evidence/step-1-http.txt) · [Query limits](evidence/step-1-query.txt) · [SQLite fidelity](evidence/step-1-fidelity.txt) |
| 2. Question answering and evaluation | `POST /ask` returned all 174 expected rows across 20 offline questions. No failures. A simulated provider tested one guarded repair and error paths. | [Expected rows](../eval/questions.json) · [Per-question scores](evidence/step-2-evaluation.txt) · [Simulated provider](evidence/step-2-mock.txt) |
| 3. Vue workspace | Inspect the SQL next to the table and see the policy rejection replace an earlier result. Chrome also checked retry and interrupted requests. | [Desktop](evidence/step-3-desktop.png) · [Mobile](evidence/step-3-mobile.png) · [Real 422](evidence/step-3-guardrail.png) · [Browser output](evidence/step-3-browser.txt) |
| 4. Packaging and automation | A clean checkout served the UI and API with one Compose command. The image answered queries with external networking disabled. A fresh runner started the public downloads without a checkout. | [Build and reload](evidence/step-4-compose.txt) · [59 tests, demo evaluation and Chrome](evidence/step-4-tests.txt) · [Release verification](evidence/step-4-release.txt) |

**Scope of the result** The offline score is **20/20 (100%)** for bundled
SQL on the 2026-12-28 snapshot. Live model accuracy is unmeasured. Mobile
checks used Chrome touch emulation. Charts and history were deferred.
The deliverable is a runnable release. Public hosting remains undecided.

**Codex usage** The dated entries below record the owner's instructions,
the model and reasoning settings, implementation choices, observed failures,
corrections and commits. The coding sessions used `gpt-6.3-astra` at `max`
throughout. Planning predates those sessions. No token or cost totals are
claimed. Later requests for separate reviewers were declined by the service,
so those checks used isolated copies and real browser runs in the main session.

### Trace the SQL policy to tests

The [executor](../backend/guardrails.py) checks each proposal. See the
[test code](../tests/test_guardrails.py) and the [full Linux test output](evidence/step-4-tests.txt).

| Rule | Passing regression tests |
| --- | --- |
| One SELECT, no extra statements or comments | `test_only_select_statements`, `test_reject_multiple_statements`, `test_reject_sql_comments` |
| Five-table allowlist | `test_table_allowlist_including_joins_and_subqueries`, `test_sqlite_rechecks_table_policy_at_execution` |
| No DDL or DML | `test_reject_ddl`, `test_reject_dml`, `test_sqlite_connection_is_read_only` |
| Bounded results | `test_force_limit_on_unbounded_and_nested_queries`, `test_clamp_limit_and_preserve_smaller_requests` |
| Deadline and recovery | `test_timeout_interrupts_real_query_and_next_query_works` |

---

## 2026-12-21 — Understand / planning

- **Stage:** Understand (problem definition and scoping)
- **Model / effort:** Planning done with the project owner before any Codex
  session; no Codex usage claimed for this entry.
- **Prompt:** Define the smallest shippable Text2SQL project that fits a
  finance/supply-chain background, with a submission checklist and a weekly
  schedule to a 19 Jan 2027 internal deadline (workshop day 20 Dec 2026 +
  1 month).
- **Output:** Scope frozen (FastAPI + Vue 3 + SQLite, read-only guardrails,
  20-question evaluation, demo mode), cut-list agreed, schema designed in
  `data/schema.sql`, this repo created with `README.md`, `AGENTS.md`, and
  `docs/PLAN.md`.
- **Next Codex session:** seed-data generator + backend skeleton.

## 2026-12-28 — Build and test the SQLite foundation (step 1)

- **Goal** Make the five-table synthetic dataset reproducible, expose health
  and schema in FastAPI, and enforce read-only SQL in code before wiring up
  question answering.
- **Model / effort** Codex thread settings `gpt-6.3-astra` / `max`. The
  existing setting was retained for the query policy and its independent
  verification. No token or cost estimate is used.
- **Prompt** Read the six project files, restate scope, await approval,
  then implement only the first milestone. Run each change, preserve test
  output and stop for review before starting the question pipeline.
- **Starting point** Read the scope, working rules, plan, evidence log,
  schema and five initial questions at `2f0b427`. The owner approved step 1.
- **Seed output** `python -m data.seed` generated 12 suppliers, 216 purchase
  orders, 183 invoices, 185 payments and 60 inventory items. The snapshot
  date is 2026-12-28. Two independent builds produced identical SQL dumps.
  `PRAGMA integrity_check` returned `ok` and `foreign_key_check` returned no rows.
- **Iteration** The first seed test run failed on the missing data module.
  Added the generator and checked status, payment totals in cents and dates.
  A read-only Codex review confirmed 67 orders over seven days late, six at
  exactly seven days and 18 products below reorder level. For evaluation,
  distinguish unpaid status from open balances and use Q3 2026 as the
  previous quarter. These checks do not score model accuracy.
- **Verification** `python -m unittest tests.test_seed -v` passed six tests,
  including refusal to overwrite an existing file and cleanup after an
  interrupted build.
- **Seed commit** [8dbed8c](https://github.com/Hou-mingyuan/askledger-text2sql/commit/8dbed8ce0af36a93756bdcbf625339cfe318b998).
- **FastAPI output** `backend/main.py` exposes health and live schema
  introspection through read-only database connections. Uvicorn on loopback
  without an API key returned HTTP 200 on both routes with five tables and
  35 columns. A missing database returned HTTP 503 on both routes. A POST
  to the schema route returned HTTP 405. See the [HTTP transcript](evidence/step-1-http.txt).
- **Iteration** The initial API check failed before the entry point existed.
  An adapter deprecation warning during that run led to testing directly
  through HTTPX's ASGI transport. The live check uses a separate HTTP client.
- **API commit** [b27508d](https://github.com/Hou-mingyuan/askledger-text2sql/commit/b27508dda6d80514b7cfdf7dbd14e44bf0b7bf12).
  The combined seed and API suite passed 11 tests including recovery after
  a SQLite lock was released.
- **Query policy** `backend/guardrails.py` parses a single SQLite SELECT,
  checks table references and limits the outer query to 100 rows. The cap
  leaves room for all 67 late orders in the initial example. A read-only
  URI, query-only mode, SQLite authorization and a one-second execution
  deadline also apply on every query connection.
- **Iteration** The first guardrail run passed 14 of 15 tests. A legal
  `COUNT(*)` read retained the input table's capitalization in SQLite's
  callback. Both layers now use one table-name policy. A second read-only
  Codex review reproduced an SKU grouping failure after SQLGlot rendered
  `substr` as `SUBSTRING`. Added a grouping regression test and authorized
  both SQLite spellings. Additional failing tests showed that non-finite
  numbers and binary values needed rejection before JSON serialization.
- **Guardrail commit** [8a9a42c](https://github.com/Hou-mingyuan/askledger-text2sql/commit/8a9a42cd3f2b9734b9300f1cef402e31f40ae556).

### Verification of step 1

I exported the committed tree with `git archive` and used a fresh Python
3.13.14 environment on Windows. I installed the development requirements
with `uv pip install --offline -r backend/requirements-dev.txt` using cached
packages. I also verified the documented pip command in the working environment.
The exported tree had no local database, virtual environment or API key.

| Check | Observed result |
| --- | --- |
| `python -m data.seed` | The fresh database matched the working database byte for byte. |
| `python -m unittest discover -v` | [29 passed](evidence/step-1-tests.txt) across six seed, five API and 18 guardrail tests. |
| [Uvicorn HTTP requests](evidence/step-1-http.txt) | A delayed request allowed a concurrent health check. Both GET routes still returned 200 after a client disconnected mid-request. |
| [Direct execution checks](evidence/step-1-query.txt) | The default deadline interrupted a four-way join in 1.002 s. The next query counted 183 invoices. Database bytes were unchanged. |

The unit test uses a shorter 20 ms deadline to keep the suite fast. The
direct check used the full one-second default. Question answering, the
offline example provider and the scored evaluation belong to step 2.

## 2026-12-28 — Verify SQLite result fidelity (step 1 follow-up)

- **Goal** Keep the read-only row cap from changing business calculations.
- **Model / effort** The Codex thread used `gpt-6.3-astra` at `max` for
  the comparison of query semantics and enforcement of the row cap.
- **Prompt** Recheck the current implementation against the accepted first
  milestone. Reproduce errors on the synthetic database and fix the root
  cause with regression tests before starting the question pipeline.
- **Observation** Two of twelve ordinary SELECTs differed from native
  SQLite. Regenerating the entire statement changed a NUMERIC cast to REAL
  in a stock ratio and a DATE cast to a date function in invoice grouping.
  The latter split a single group of 183 invoices into daily groups.
- **Change** After reproducing both differences in failing tests, I kept
  the single-statement and table checks and used the parser's source
  positions to edit only the outer LIMIT count. The code verifies the
  original literal before changing it. Queries without a limit receive
  the same 100-row cap. SQLite authorization and timeouts remain in place.
- **Checks** [Follow-up output](evidence/step-1-fidelity.txt) records all
  31 passing tests, including 20 guardrail tests. All 12 comparisons now
  agree with native SQLite. Both LIMIT syntaxes preserved the offset and
  inner query. A four-way join was interrupted after 1.001 s, the next
  query counted 183 invoices, and both live GET routes returned 200.
- **Commit** [5c96a03](https://github.com/Hou-mingyuan/askledger-text2sql/commit/5c96a038c4cd90e029cfd0386d6ecffd25c16480)
  passed all 31 tests again in a clean export with a fresh database. Its
  bytes matched the original snapshot. The working virtual environment
  supplied the dependencies for this second run.

## 2026-12-28 — Build and evaluate question answering (step 2)

- **Goal** Answer natural-language questions on the fixed snapshot and
  score the results of 20 questions against independent expectations.
- **Model / effort** The Codex thread used `gpt-6.3-astra` at `max`.
  I kept this setting to check the execution boundary and the independent
  scoring logic. This records the coding session, separate from any model
  the application might call.
- **Prompt** The owner approved step 2 only. Route every SQL candidate,
  including offline examples and repairs, through the same guardrails.
  Give each question an expected result. Report offline and model scores
  separately and stop for review after this milestone.
- **Baseline** At `a2947a7` all 31 tests passed. The five existing questions
  lacked expected rows. No application key was configured. Reading the
  snapshot as records and grouping with Python gave ten suppliers with
  overdue invoices, five invoices marked unpaid, 67 orders more than seven
  days late, 18 items below reorder level and 12 suppliers paid in Q3 2026.

### Offline question answering

The first six request tests exposed the missing routes (HTTP 404). I added
`GET /examples` and `POST /ask`, rejected extra input fields and routed the
bundled SQL through `guardrails.execute_query`. The tests block outbound
socket connections and observe one real guardrail call for every example.
The separate catalog example reached the table policy and returned HTTP
422. Unknown questions never supplied a SQL candidate. Uvicorn returned
10, 3, 67, 18 and 12 rows for the five original questions. The snapshot
bytes stayed unchanged and all 37 tests passed.

**Offline API commit** [7d92406](https://github.com/Hou-mingyuan/askledger-text2sql/commit/7d92406e7efb2646cdd901c8be792940d7798d86).

### Establish the reference answers

The parallel review request was refused by the agent service before it
produced any results. I used the main session for a second implementation
based on Python records and decimal arithmetic. The 20 questions and 174
expected rows were in place before I wrote the 15 additional example
queries. The application has no dependency on evaluation fixtures.

The reference test passed against a fresh seed. The API test then failed
on the missing examples. After adding them, all 38 tests passed. A live
Uvicorn run matched every column and row, including the top five shortages
with a smaller LIMIT. Concurrent requests worked during a partial upload,
and the database file stayed byte-identical. These checks cover offline
examples only.

**Examples and reference commit** [b152903](https://github.com/Hou-mingyuan/askledger-text2sql/commit/b152903412a6e13a9954b03acf24f7f2726bc423).

### Model adapter and bounded repair

The next checks use a simulated Chat Completions endpoint. The question
and live schema go to the model. No expected rows or stored demo SQL are
part of this request. Only an invalid SQL candidate may receive one repair.
Rejections, timeouts and transport failures must stop the request.

The first adapter test returned demo mode despite a simulated key. After
connecting the environment-selected model, the 9 model tests and the
47-test suite passed. The loopback mock returned an unknown column and
then a correction. The service guarded both candidates and returned the
count of 183 invoices. A rejected repair also passed through the executor
and stopped. The mock's 429, disconnect and malformed JSON returned 502,
while a delayed reply hit the test timeout and returned 504. All four
failures had zero SQL candidates. The next request succeeded. This tested
transport and error handling only. No external model was scored.

**Model and repair commit** [a257255](https://github.com/Hou-mingyuan/askledger-text2sql/commit/a257255ffda7b9cdc86bdb7f935902dbc592a95c).

### Score through the API

The scoring contract compares complete result rows, including duplicates,
with explicit ranking checks. It tolerates alias and column-order changes.
The CLI selects demo or model before sending questions and checks the
reported mode. Missing model configuration must produce no score.

The new test module first failed to import the scoring script. After
implementing it, all seven scoring tests passed. The CLI matched 20 of
20 offline questions and exited with code 2 and no model score without
an API key. A deliberate test changed three answers in memory. It flagged
q02 (missing rows), q10 (wrong count) and q16 (restricted table) and
continued through q20. These faults were only in the test process.

Reviewing the code showed that a provider outage could still be reported
as wrong model answers. I will test how the scorer handles unavailable
services, invalid generated output and correct results after a repair.

The outage test reproduced a misleading score and the repair test exposed
that only the final result was reported. The runner now withholds all
percentages if any question encounters a service interruption. An invalid
completion, a guardrail rejection or an over-budget query counts as a
failed answer. A complete model run reports first-attempt and final
accuracy separately. These branches were tested with simulated responses.
The model prompt now also lists the executor's allowed functions.

All 57 tests passed in the working environment. Ruff flagged implicit
string concatenation in two existing cast tests. Parentheses made the
boundaries explicit without changing the SQL. Lint and format checks
passed across the backend, data, evaluation and test code.

**Scorer commit** [c6502a6](https://github.com/Hou-mingyuan/askledger-text2sql/commit/c6502a6fc55895de2db4e433fc7becf6fd54d040).

### Verify the staged code in isolation

I used `git archive` on the staged tree and checked that its tree ID
matched the scorer commit above. The export contained no database or
virtual environment. A new Python 3.13.14 environment installed the 18
packages resolved from the development requirements. Dependency checks
passed. A fresh seed matched the original SHA-256 digest of
`499c5804bedb873e58fe72be80b556847a8f977c2805ca01d6a4997783b01012`.

| Evidence | Observed result |
| --- | --- |
| [Unit tests](evidence/step-2-tests.txt) | All 57 passed, including 20 guardrail tests. |
| [Scoring output](evidence/step-2-evaluation.txt) | Offline examples matched 20/20 expected results. No failed questions. The model run stopped without a key and reported no score. |
| [Live HTTP checks](evidence/step-2-http.txt) | All 174 rows matched the reference calculations. The catalog example returned HTTP 422. The file was unchanged. |
| [Simulated provider](evidence/step-2-mock.txt) | Eleven loopback scenarios exercised candidate validation, one repair, service failures and recovery. No live model was called. |
| [Control experiments](evidence/step-2-controls.txt) | Increasing one invoice by USD 1.00 in an isolated copy increased only the USD total by 1.00. Three deliberately wrong proposals in a separate run produced three distinct failures. |

The offline score measures the bundled examples on the fixed snapshot.
It gives no estimate of performance on arbitrary questions. The model
configuration was absent throughout the scored run. The controls are
excluded from the reported result.

## 2026-12-28 — Step 3, Vue query interface

- **Stage** — Frontend implementation and browser acceptance, starting
  from `34f9e6b`.
- **Model and effort** — Codex `gpt-6.3-astra` with `max` reasoning, as shown
  by the session settings. This session covers the API contract, accessible
  interaction states and independent checks against the running service.
- **Prompt** — Prioritize asking a question, browsing examples, reviewing
  the SQL and result table, and explaining a real guardrail rejection.
  Capture desktop and phone widths. Keep charts and history optional.
- **Baseline** — All 57 Python tests passed before the frontend changes.
  The API supplies examples and a separate demo guardrail question. I will
  use the same question submission path for both and check the HTTP response
  behind each screenshot. All development files stay on drive D.

### Connect the workspace to FastAPI

The first npm resolution could not find the matching Vue 3.5.48 DOM
compiler in the available metadata. I pinned Vue 3.5.46 and generated a
lockfile. The Vite production build succeeded. Fonts and icons ship with
the UI, so the demo needs no third-party browser requests.

The first Chrome pass used the Vite dev server and the running local
FastAPI process. I selected the overdue invoice question, ran it, tried
the catalog question with Test guardrail, and ran the unpaid totals at
390 CSS pixels. I observed HTTP 200, 422 and 200 in that order. The
screens showed 10 suppliers, the five-table restriction, then 3 currencies.
I am checking all 20 responses against their rendered SQL and cells and
asking a separate read-only reviewer to check the interface contract.

The separate review could not start. The session provider rejected the
parallel agent request with HTTP 403. No agent review is claimed. I will
repeat the checks from an isolated build and inspect the staged changes
myself. A direct comparison through FastAPI found exact column and row
matches for all 20 examples on the local snapshot.

### Compare the browser with the reference data

The production preview connected to the running FastAPI demo. Chrome
rendered the exact SQL, explanation, columns and values from all 20
responses. The returned columns and all 174 rows also matched the fixed
evaluation file. Clicking Test guardrail produced HTTP 422 with
`query_rejected` and removed the old table and SQL. Search and Enter
then ran another example successfully.

At 320 pixels the first question needed horizontal scrolling to see its
counts. At 390 pixels the long average question overflowed its input by
4 pixels. A new 320-pixel check failed on q01. I allowed names to wrap
inside mobile table cells and sized the question field by line height
including padding. The rerun passed for q01 and q15 at 320 pixels, the
390-pixel touch case and the full desktop run.

**Vue workspace and browser checks** [013e76d](https://github.com/Hou-mingyuan/askledger-text2sql/commit/013e76d6e9a806f27a11bfb7a3d07cec11867df4).

### Test recovery and invalid input

In the dev server pass I held an actual request in Chrome, pressed Enter
again and released it. Only one request was sent. Disconnecting the test
browser cleared the old answer and retrying after reconnecting restored it.
Blank and 501-character questions stayed local. A real unknown demo question
returned 422 and displayed its own guidance. I opened all five schema panels.
I will keep these checks alongside the production preview test and separate
simulated response cases from live HTTP observations.

The new production test caught a mislabeled error. Receiving HTML for
an API response displayed the same connection warning as a disconnected
browser. The client now distinguishes JSON syntax failures from network
errors. After rebuilding, both cases and a retry against the live API
passed. The tests use a clipboard stub to check the copied text without
changing the computer's clipboard. Simulated examples failures, malformed
rows, database unavailability, empty model results and model timeouts are
reported separately from the real demo and guardrail checks.

**Error handling and recovery tests** [2e6def5](https://github.com/Hou-mingyuan/askledger-text2sql/commit/2e6def5e5e7a192c9dfff33738ffea002d296797).

### Repeat from a clean export

I stopped both development servers. I will export the tracked files from
`2e6def5` to a separate directory on drive D, recreate the database and
dependencies from the manifests, and use that build for the screenshots.

The fresh Python environment needed a download from PyPI because the
local cache lacked a pinned package. All 18 installed packages passed
`uv pip check`. The frontend installed 40 packages from the lockfile with
`npm ci --offline`. The new seed matched the working database byte for
byte. Its SHA-256 stayed the same after testing.

I ran `npm test -- --capture` against the production build with Chrome and
FastAPI on loopback. I inspected all three full-page captures. The mobile
image is 390 × 945 pixels because it includes the content below the fold
of the 390 × 844 emulated touch viewport.

| Evidence | What the check showed |
| --- | --- |
| [Desktop, 1440 × 1000](evidence/step-3-desktop.png) | q01 shows all 10 suppliers alongside the SQL with `LIMIT 100`. |
| [Mobile, 390 pixels wide](evidence/step-3-mobile.png) | q02 separates CAD, EUR and USD totals and shows the SQL underneath. |
| [Guardrail, 1440 × 1000](evidence/step-3-guardrail.png) | The live API rejected the catalog request with HTTP 422 and `query_rejected`. The page shows the reason and a way back to the examples. |
| [Production build and browser output](evidence/step-3-browser.txt) | All 20 demo answers matched the 174 reference rows. The browser displayed the SQL and explanation returned by the API. Simulated states are labeled separately. |
| [Python tests and demo evaluation](evidence/step-3-backend.txt) | All 57 tests passed. The offline scorer reported 20/20 with zero failures. Model accuracy remains unmeasured. |

In a separate touch check at 320 and 390 pixels, I submitted an unknown
question, ran q01, triggered the guardrail and used the search dialog to
run q02. Both widths returned 422, 200, 422 and 200 in that order. Each
alert fit on screen and cleared the previous result. The first check found
two buttons with the same example text, so I scoped the test to the open
dialog and repeated it at both widths.

The [frontend instructions](../README.md#try-the-vue-workspace) cover local
use and screenshot regeneration. Charts and history remain optional and
were left out of this step.

**Screenshots and test transcripts** [4d42096](https://github.com/Hou-mingyuan/askledger-text2sql/commit/4d420967bea22670d825eb3588eaab9ab3cd31b7).

## 2026-12-29 — Step 4, package and verify the release

- **Goal** Deliver a runnable release, verify the README on a clean system
  and give reviewers one index for all four steps.
- **Model and effort** The current Codex thread reports `gpt-6.3-astra` and
  `max`. I retained that setting to check the packaged service, its data
  boundary and the release against the source. No model usage is estimated.
- **Prompt** The owner approved step 4. Start the entire app with Docker
  Compose, query the demo without a key, list deployment requirements and
  leave the choice of a public host to the owner.
- **Baseline** The local and public main branches both point to `045c0ab`.
  There are no earlier releases. This Windows machine has no Docker engine
  or installed WSL distribution. I will test the combined app locally on
  drive D and use a fresh Linux runner in the public repository for Docker
  verification. The runner will have no model credentials.

### Serve the production UI alongside FastAPI

The unchanged suite passed 57 tests. Two new web tests initially failed
because the API factory could not serve a bundle. I added an explicit
packaged entry point. It requires the built index and serves the bundle
after registering API routes. The development API still runs on its own.
The browser suite now accepts `--packaged` to skip the Vite preview proxy.

On a newly generated local snapshot, all 59 Python tests passed and the
scorer returned 20/20 for the offline demo. Chrome reached Uvicorn directly,
matched all 174 rows and observed the real HTTP 422 rejection. The mobile,
interrupted network, invalid input and retry checks passed. Simulated model
responses were checked separately. The file digest stayed unchanged.

**Packaged app and browser checks** [03f15f3](https://github.com/Hou-mingyuan/askledger-text2sql/commit/03f15f3b5fca232b4f0edafd2fb52819e53f78c7).

### Build and exercise the container

The Docker build uses a separate UI build stage, a restricted set of
input files and a freshly seeded snapshot. Compose exposes only loopback
and runs the service as a non-root user on a read-only filesystem. No
host credentials, database or frontend build are mounted. The smoke test
against the local server observed the three currency totals, a policy
rejection and a successful retry. I will run the documented commands in
GitHub Actions, including a reload of the saved image and a separate
network-disabled check before publishing any release.

**Build, Compose and smoke test** [4cdb55b](https://github.com/Hou-mingyuan/askledger-text2sql/commit/4cdb55b1e8e6a619fb08957c493b90524e405ddd).

### Verify the README on a clean Linux runner

[The first build](https://github.com/Hou-mingyuan/askledger-text2sql/actions/runs/52430394997)
used Ubuntu 24.04, Docker 28.0.4 and Compose v2.38.2. There was no key,
`.env` file, database or frontend build. `docker compose up --build --wait`
reported a healthy service on `127.0.0.1:8000`. I ran the same check inside
the container and through the published loopback port.

| Check | Observed result |
| --- | --- |
| [Start, query and recovery](evidence/step-4-compose.txt) | All three GETs returned 200. The unpaid totals were CAD 9283.74, EUR 13125.98 and USD 10297.15. The catalog question returned 422 with `query_rejected`. Repeating the original question returned the identical answer. |
| [Python and Chrome logs](evidence/step-4-tests.txt) | All 59 tests passed. The offline scorer passed all 20 questions. Chrome checked the packaged UI against all 174 rows, including recovery after a browser disconnect. |
| [Saved image](evidence/step-4-compose.txt) | The job removed the image, loaded the archive and started with `--no-build --pull never`. The same checks passed again. A separate read-only container ran them with `--network none`. |

The first local artifact download ended early with an unexpected EOF. A
fresh download matched the runner's SHA-256 values for the compressed
image and Compose file. I inspected the saved layers without installing
Docker on the Windows host. The runtime used UID and GID 10001. The app
files included the compiled assets, license notices and read-only seed,
with no local environment file or evaluation fixtures. The packaged
Python sources matched the repository. SQLite reported `ok` and no foreign
key errors. The release workflow will download the public assets on a new
runner without a source checkout.

**Verification logs and public download check** [cf5e542](https://github.com/Hou-mingyuan/askledger-text2sql/commit/cf5e5425d8251780f0b8e060027bed2767f6afd9).

### Prepare the release

I chose `v0.1.0` to match the UI package version and Linux x86-64 to match
the tested image. The [README](../README.md#run-offline) covers both the
source build and the prebuilt image. It includes a future hosting checklist.
The review index links the original step records and test output, including
the distinction between the offline score and unmeasured model accuracy.

### Publish and verify v0.1.0

GitHub published [v0.1.0](https://github.com/Hou-mingyuan/askledger-text2sql/releases/tag/v0.1.0)
on 2026-12-29 at 02:15:40 UTC. The tag points to [4d3188a](https://github.com/Hou-mingyuan/askledger-text2sql/commit/4d3188a5287721a496bfef4e01be2dd0ddb23598),
which added the four-step index and offline instructions. Its
[clean rebuild](https://github.com/Hou-mingyuan/askledger-text2sql/actions/runs/52431333987)
passed the same Compose, test, browser, reload and offline checks. The
attached archive came from [the first run](https://github.com/Hou-mingyuan/askledger-text2sql/actions/runs/52430394997).
Only documentation and workflows changed between those commits. The two
builds produced different archive hashes. Use the hashes below to verify
the published downloads.

| Release file | Bytes | SHA-256 |
| --- | ---: | --- |
| `askledger-0.1.0-linux-amd64.tar.gz` | 53,311,761 | `8bff479cdcff2954b38407036736715241689686d2de590afa5a0c9535e543d2` |
| `docker-compose.yml` | 193 | `4af1574f23b8f47e90f2ccf7c3096ab36951073d472218ac940370e08735993f` |
| `SHA256SUMS` | 186 | `e0542240f83cff7ad61a676210ae5f26d3a6a9a08d33863c548613464e50e064` |

The [release workflow](../.github/workflows/release.yml) started a
[fresh Ubuntu runner](https://github.com/Hou-mingyuan/askledger-text2sql/actions/runs/52431651342)
without checking out the repository. It downloaded all three public files,
checked both entries in `SHA256SUMS` and loaded the image. With no model
key, Dockerfile, build or image pull, the page title and all three GETs
were correct. The unpaid totals query succeeded, the catalog request was
rejected with HTTP 422, and the retry returned the same answer. Compose
then removed the container and its network.

The separate reviewer request returned HTTP 403 before a review could
start. I checked a second anonymous download on Windows in the main
session. All three files matched the tested artifact. I compared the
packaged application sources and Compose file byte for byte with the tag,
then extracted the application into a temporary directory. Using local
Python dependencies, an ASGI client retrieved all 19 static files and
matched all 174 rows against both the tagged answers and independent Python
calculations on the shipped database. Its bytes were unchanged after the
queries, guardrail rejection and recovery. Docker execution was verified
on Linux. The [release transcript](evidence/step-4-release.txt) preserves
both checks, with its [commit history](https://github.com/Hou-mingyuan/askledger-text2sql/commits/main/docs/evidence/step-4-release.txt).

Step 4 ends with the runnable release and [hosting requirements](../README.md#requirements-for-a-future-public-demo).
The owner will decide on a public host. I did not deploy the app or submit
a contest entry.
