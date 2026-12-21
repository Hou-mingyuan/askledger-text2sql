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

1. The user asks a question in English (e.g. "Which suppliers have the most
   overdue invoices this quarter?").
2. The backend reads the database schema and prompts an LLM to produce SQL.
3. The SQL passes a guardrail layer: single `SELECT` only, table allowlist,
   no DDL/DML, forced `LIMIT`, query timeout.
4. The query runs against a seeded SQLite database (synthetic data only).
5. The UI shows the SQL, the result table, a simple chart, and a one-line
   explanation. If the SQL errors, the backend retries once with the error
   fed back to the model.
6. **Demo mode:** with no API key configured, bundled example questions are
   answered from precomputed SQL, so the live demo works for anyone.

## Planned stack

- **Backend:** Python + FastAPI, SQLite, OpenAI-compatible LLM endpoint
  (key via environment variable only)
- **Frontend:** Vue 3 single-page app
- **Evaluation:** 20 golden questions with expected results, scored by a
  script; the accuracy number will be reported here
- **Run:** Docker Compose, one command

## Roadmap

- [x] Scope, schema design, submission plan
- [ ] Seed data generator (suppliers, purchase orders, invoices, payments,
      inventory)
- [ ] Text2SQL pipeline with read-only guardrails + unit tests
- [ ] Vue 3 UI: question box, example chips, SQL view, results, chart
- [ ] 20-question evaluation set and accuracy report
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
