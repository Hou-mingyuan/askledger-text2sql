# AskLedger — Text2SQL for Finance & Supply Chain

Ask questions about finance and supply-chain data in plain English, and get
back **reviewable, read-only SQL** plus the result table — no hand-written
queries, no blind trust in a chatbot answer.

Built for the GeeksforGeeks × OpenAI Build with Codex workshop.
[Release v0.1.0](https://github.com/Hou-mingyuan/askledger-text2sql/releases/tag/v0.1.0) ·
[Evidence Pack](docs/EVIDENCE.md) · [20-question report](docs/evidence/step-2-evaluation.txt)

## Start from a clean checkout

Use Docker with Linux containers, Docker Compose with `--wait` support
and a free TCP port 8000. The first build needs internet access to pull
the base images and install packages. Docker builds Vue and generates the
synthetic SQLite snapshot. No host Python, Node, database, `.env` file or
API key is required. Compose passes no model settings from the host.

For a prebuilt Linux x86-64 image, skip to [Run offline](#run-offline).
To build locally, extract the source ZIP or clone the repository.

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

## Run offline

On a machine with Docker for Linux x86-64 and Compose, use the three
attachments from [v0.1.0](https://github.com/Hou-mingyuan/askledger-text2sql/releases/tag/v0.1.0).
Put `askledger-0.1.0-linux-amd64.tar.gz`, `docker-compose.yml` and
`SHA256SUMS` in the same empty directory. Transfer all three files before
disconnecting. You can check both downloads with `sha256sum -c SHA256SUMS`
on Linux or compare `Get-FileHash *.gz, docker-compose.yml` with `SHA256SUMS`
in PowerShell. Keep the image archive compressed.

```sh
docker image load -i askledger-0.1.0-linux-amd64.tar.gz
docker compose up --no-build --pull never --wait
docker compose exec -T askledger python check_demo.py
```

Open [AskLedger](http://127.0.0.1:8000) and try the same example above.
Use `docker compose down` to stop. The saved image stays available for
the next offline start. See the [clean build and offline test](docs/evidence/step-4-compose.txt)
and the [public download test](docs/evidence/step-4-release.txt) for the
expected output on Linux x86-64.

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

## Requirements for a future public demo

This release runs locally. No public service has been deployed.

- Choose a host that can build the Dockerfile or run the Linux x86-64 image.
  The single non-root process serves Vue and FastAPI together. Route HTTPS
  traffic to container port 8000 and probe `GET /health` for HTTP 200.
- Provide a public hostname, TLS, request and concurrency limits, health
  monitoring and a rollback image. Keep request bodies and credentials out
  of logs. Test the interface and query recovery through the public origin.
- Use the read-only filesystem and synthetic SQLite snapshot shipped with
  the image. Leave `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL` and
  `DATABASE_PATH` unset for the demo. It needs no external database,
  persistent volume or provider connection. All fonts and scripts are local.
- Allow storage for the image and a rollback copy. The v0.1.0 download is
  53.3 MB and the uncompressed Docker archive is 153.3 MB. Measure CPU and
  memory at the intended concurrency before setting host limits. No load
  test or minimum memory requirement has been established.
- If model access is enabled later, add server-side secret injection,
  provider egress, access controls, a spending cap and a separate model
  evaluation. Never embed credentials in Vue or a build argument.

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
