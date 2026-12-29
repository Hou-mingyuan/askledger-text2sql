# AskLedger — Text2SQL for Finance & Supply Chain

Ask questions about finance and supply-chain data in plain English, and get
back **reviewable, read-only SQL** plus the result table — no hand-written
queries, no blind trust in a chatbot answer.

Built for the GeeksforGeeks × OpenAI Build with Codex workshop.
[Evidence Pack](docs/EVIDENCE.md) · [20-question report](docs/evidence/step-2-evaluation.txt)

## Start from a clean checkout

Use Docker with Linux containers, Docker Compose with `--wait` support
and a free TCP port 8000. The first build needs internet access to pull
the base images and install packages. Docker builds Vue and generates the
synthetic SQLite snapshot. No host Python, Node, database, `.env` file or
API key is required. Compose passes no model settings from the host.

Download and extract the source ZIP or run the following commands.

```sh
git clone https://github.com/Hou-mingyuan/askledger-text2sql.git
cd askledger-text2sql
```

From the directory containing `docker-compose.yml`, start the app.

```sh
docker compose up --build --wait
```

Open [AskLedger](http://127.0.0.1:8000). In **Demo mode**, choose
**What is the total unpaid invoice amount by currency?** and press
**Run query**. Look for CAD 9283.74, EUR 13125.98 and USD 10297.15,
plus the executed SQL ending in `LIMIT 100`. **Test guardrail** should
clear the table and show why the catalog request was blocked. Choose
another example to continue. Only the 20 listed questions have demo answers.

To repeat the check from the terminal, run the bundled smoke test.

```sh
docker compose exec -T askledger python check_demo.py
```

It checks health, schema, demo mode, all three totals, HTTP 422 with
`query_rejected` and a successful retry. Expect `PASS demo, guardrail and
recovery`. If startup fails, check `docker compose ps -a` and
`docker compose logs askledger`. Stop the app and remove its container
and network when done.

```sh
docker compose down
```

## The problem

Finance and supply-chain teams sit on exactly the data everyone asks about —
which suppliers are late, which invoices are overdue, where inventory is
stuck — but every question becomes a ticket for whoever can write SQL.
AskLedger lets a non-technical user ask directly, while keeping the generated
SQL visible, validated, and strictly read-only so the answer can be checked
instead of trusted.

## How it works

1. Choose a question from `GET /examples`, such as “Which suppliers have the
   most overdue invoices?” Send it to `POST /ask` in the JSON field `question`.
2. With no API key, the backend looks up SQL for a bundled question. With a
   configured model, it sends the question and live schema to the provider.
3. Every candidate goes through the same read-only SQLite executor. It allows
   one `SELECT` over five synthetic tables, checks functions, caps results at
   100 rows and enforces a one-second execution deadline.
4. The model can correct a SQL error once. The executor checks the correction
   again. A policy rejection or timeout ends the request immediately.
5. The response includes the executed SQL, columns, rows, a short explanation,
   the mode, the attempt count and the snapshot date.

## Try the Vue workspace

![Ten suppliers ranked by overdue invoices beside the executed SQL](docs/evidence/step-3-desktop.png)

[Mobile results](docs/evidence/step-3-mobile.png) ·
[Guardrail rejection](docs/evidence/step-3-guardrail.png) ·
[Browser test output](docs/evidence/step-3-browser.txt) ·
[Backend test output](docs/evidence/step-3-backend.txt)

For local development without Docker, start the
[seeded API](AGENTS.md#commands-fill-in-as-they-land) on
`http://127.0.0.1:8000` with `LLM_API_KEY` unset. In another terminal
with Node.js 24 and npm, run these commands from the repository root.

```sh
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open [AskLedger](http://127.0.0.1:5173). Choose an example, review the
question and press **Run query** or Enter. **Examples** searches all 20
demo questions. **Copy SQL** copies the statement returned by the API,
including the enforced row limit. **View schema** lists the five tables.

In demo mode, **Test guardrail** submits a question about the internal
database catalog to the same endpoint. The API rejects it and the page
shows the reason. Use **Browse examples** to return to a supported question.
With a configured model, you can also type new questions. The browser sends
only the question and needs no provider credentials.

With Chrome installed and the demo API running, use `npm test` in
`frontend/` to build and test the production UI. Playwright starts a
temporary preview server and checks the results against the reference rows.
Use `npm test -- --capture` to regenerate the screenshots.

## Evaluation on the 2026-12-28 snapshot

| Mode | Result | What it measures |
| --- | --- | --- |
| Offline demo | **20/20 (100%)**, 0 failures | Bundled SQL matched all 174 expected rows across the 20 examples. |
| Model | **Unmeasured** | No application API key was configured. Simulated responses only exercised the integration. |

After [installing the backend and seeding the database](AGENTS.md#commands-fill-in-as-they-land),
run `python -m eval.run --mode demo`. This stays offline even when a key is set.
The [questions and expected rows](eval/questions.json) are checked against
[independent Python calculations](eval/reference.py). The scorer checks full
rows, including duplicates, and the requested ranking. Aliases and a consistent
change in column order are allowed. See the [per-question report](docs/evidence/step-2-evaluation.txt).

To evaluate generation, set `LLM_API_KEY` and `LLM_MODEL` in the process
environment. Set `LLM_BASE_URL` for a compatible Chat Completions service
that supports JSON mode. Running `python -m eval.run --mode model` sends the
20 questions and schema to that service and may incur charges. A completed
run reports accuracy on the first attempt and after at most one repair.
Missing configuration or service interruptions leave the run unscored.

## Stack

- **Backend:** Python + FastAPI, SQLite, OpenAI-compatible LLM endpoint
  (key via environment variable only)
- **Frontend:** Vue 3 single-page app, Vite, locally bundled fonts and icons
- **Evaluation:** 20 questions with expected results, scored through FastAPI
- **Packaging** Docker Compose serves the UI and API together on loopback.

## Roadmap

- [x] Scope, schema design, submission plan
- [x] Seed data generator (suppliers, purchase orders, invoices, payments,
      inventory)
- [x] Text2SQL pipeline with read-only guardrails + unit tests
- [x] Vue 3 workspace with questions, examples, SQL, results and guardrail feedback
- [x] 20-question evaluation set and offline accuracy report
- [ ] Docker Compose and a verified runnable release
- [ ] Codex Evidence Pack (see `docs/EVIDENCE.md`)

## Repository layout

```
backend/    FastAPI app: schema introspection, prompt, guardrails, execution
frontend/   Vue 3 UI
data/       schema.sql and the seed-data generator
eval/       golden questions and the scoring script
scripts/    checks against the running demo
docs/       PLAN.md (schedule + checklist), EVIDENCE.md (Codex evidence log)
AGENTS.md   working conventions for AI coding agents on this repo
```

## Author

Mingyuan Hou — full-stack developer (Java/Spring Boot, Vue 3, Python/FastAPI)
based in Shanghai, working on AI/LLM applications (RAG, agents, Text2SQL),
with a background in finance and supply-chain systems.

## License

MIT — see [LICENSE](LICENSE).
