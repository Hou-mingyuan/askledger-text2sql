# Plan — AskLedger

Solo project for GeeksforGeeks × OpenAI "Build with Codex".
Workshop day: 20 Dec 2026. Official window: 1 month from workshop day.
Internal deadline: **19 Jan 2027** (20 Jan kept as buffer only; the official
page states no timezone or exact cutoff time).

## What must be submitted

- [x] Public GitHub repo with real commit history and [agent instructions](../AGENTS.md)
- [x] [Codex Evidence Pack](EVIDENCE.md) with dated entries for four steps
- [x] [Runnable release](../README.md#run-offline) verified with a saved Docker image

The owner selected the release option. The public host is undecided.
The [deployment checklist](../README.md#requirements-for-a-future-public-demo)
lists what a future live instance needs. Contest submission is still pending.

Scoring weights: lifecycle coverage 30, Codex capability use 25,
model/reasoning-effort discipline 20, working result & engineering craft 15,
problem value & originality 10. Every valid entry gets a scorecard and
certificate.

## Minimum shippable scope

- Synthetic SQLite data: suppliers, purchase orders, invoices, payments,
  inventory
- FastAPI: schema introspection → LLM prompt → guardrail validation →
  execution → SQL + results + explanation; one self-repair retry on SQL
  error
- Guardrails: single `SELECT`, table allowlist, no DDL/DML, forced
  `LIMIT`, timeout — each rule unit-tested
- Vue 3 interface with question input, examples, SQL, results and guardrail
  feedback. Chart and history were deferred under the cut list below.
- 20 golden evaluation questions with a scoring script; accuracy reported
  in the README
- Demo mode with no API key; Docker Compose one-command run; English README

## Original weekly schedule

- **21–27 Dec:** problem statement, schema, repo skeleton, `AGENTS.md`;
  first Codex session: seed data + backend skeleton. Light week.
- **28 Dec–3 Jan:** core pipeline — prompt, guardrails, execution, retry,
  unit tests.
- **4–10 Jan:** Vue UI, chart, evaluation set, Docker, live deployment.
- **11–17 Jan:** README polish, screenshots/GIF, Evidence Pack assembly,
  bug fixes.
- **18 Jan:** freeze; blocking fixes only. **19 Jan:** submit, keep the
  confirmation screenshot.

## Cut list (in order, if time runs short)

1. Chart and history
2. Multi-turn follow-up questions
3. PostgreSQL support (SQLite only)
4. Login / bring-your-own-database

Never cut: read-only guardrails, evaluation, demo mode, README, Evidence
Pack, genuine commit history.

## Risks

- Evidence reconstructed after the fact reads as fabricated → log every
  session the same day.
- Live demo depending on a personal API key → demo mode is mandatory.
- Commits bunched at the end look like a dump → small commits weekly.
