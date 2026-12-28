# AskLedger — Text2SQL for Finance & Supply Chain

Ask questions about finance and supply-chain data in plain English, and get
back **reviewable, read-only SQL** plus the result table — no hand-written
queries, no blind trust in a chatbot answer.

> Status: work in progress. Built as a solo project for the GeeksforGeeks ×
> OpenAI "Build with Codex" workshop (December 2026). Target submission:
> 19 January 2027.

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

## Planned stack

- **Backend:** Python + FastAPI, SQLite, OpenAI-compatible LLM endpoint
  (key via environment variable only)
- **Frontend:** Vue 3 single-page app
- **Evaluation:** 20 questions with expected results, scored through FastAPI
- **Run:** Docker Compose, one command

## Roadmap

- [x] Scope, schema design, submission plan
- [x] Seed data generator (suppliers, purchase orders, invoices, payments,
      inventory)
- [x] Text2SQL pipeline with read-only guardrails + unit tests
- [ ] Vue 3 UI: question box, example chips, SQL view, results, chart
- [x] 20-question evaluation set and offline accuracy report
- [ ] Docker Compose + live demo deployment
- [ ] Codex Evidence Pack (see `docs/EVIDENCE.md`)

## Repository layout

```
backend/    FastAPI app: schema introspection, prompt, guardrails, execution
frontend/   Vue 3 UI
data/       schema.sql and the seed-data generator
eval/       golden questions and the scoring script
docs/       PLAN.md (schedule + checklist), EVIDENCE.md (Codex evidence log)
AGENTS.md   working conventions for AI coding agents on this repo
```

## Author

Mingyuan Hou — full-stack developer (Java/Spring Boot, Vue 3, Python/FastAPI)
based in Shanghai, working on AI/LLM applications (RAG, agents, Text2SQL),
with a background in finance and supply-chain systems.

## License

MIT — see [LICENSE](LICENSE).
