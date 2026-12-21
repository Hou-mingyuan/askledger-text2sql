# AGENTS.md — AskLedger

Conventions for any AI coding agent (Codex included) working in this repo.

## Project in one line

Text2SQL over synthetic finance & supply-chain data: FastAPI backend,
Vue 3 frontend, SQLite, read-only SQL guardrails, demo mode without an
API key. See `README.md` for scope and `docs/PLAN.md` for the schedule.

## Hard rules

- **Synthetic data only.** Never add real company, customer, or personal
  data, and never name a real employer or client anywhere in this repo.
- **No secrets in the repo.** API keys come from environment variables.
  `.env.example` holds placeholders only. If a key ever lands in a commit,
  stop and flag it — do not just delete it in a later commit.
- **Generated SQL is untrusted input.** Anything the LLM produces must pass
  the guardrail layer before execution: single `SELECT` statement, table
  allowlist, no DDL/DML/comments smuggling extra statements, forced
  `LIMIT`, execution timeout. Never add a code path that executes raw
  model output.
- **Demo mode must always work** with no API key and no network, using the
  bundled example questions. A change that breaks demo mode is a regression.
- **Evidence is logged contemporaneously.** Every Codex/agent session that
  changes this repo gets an entry in `docs/EVIDENCE.md` in the same commit
  or the next one: date, lifecycle stage, model, reasoning effort, the key
  prompt (summarized), what was produced, and the commit it landed in.
  Never reconstruct evidence after the fact, and never claim a tool was
  used when it was not.

## Working style

- Small, single-purpose commits with imperative messages
  (`Add SQL guardrail for multi-statement input`). No end-of-project dump
  commits; the commit history is part of the deliverable.
- Backend code in `backend/`, frontend in `frontend/`, schema and seed in
  `data/`, evaluation in `eval/`. Do not mix layers.
- Every guardrail rule ships with a unit test that tries to break it.
- English for code, comments, commits, and docs.
- Prefer boring, readable code over clever abstractions. This repo doubles
  as a portfolio piece.

## Commands (fill in as they land)

- Seed the database: _TBD_
- Run backend: _TBD_
- Run frontend: _TBD_
- Run tests: _TBD_
- Run evaluation: _TBD_
- Run everything: `docker compose up` _(planned)_
