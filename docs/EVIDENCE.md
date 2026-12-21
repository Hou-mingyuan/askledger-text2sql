# Codex Evidence Pack — AskLedger

Log of how this project was built across the workshop lifecycle stages
(Understand → Automate), which models were used, and at what reasoning
effort. Entries are written when the work happens, not reconstructed later.
Each entry links to the commit(s) it produced.

## How to read this log

- **Stage** — lifecycle stage of the session (exact stage names per the
  workshop materials; to be aligned once confirmed).
- **Model / effort** — model used and reasoning effort chosen, with the
  reason. Cheap tasks get cheap settings on purpose.
- **Prompt** — the key instruction, summarized.
- **Output** — what actually landed, and where.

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

<!-- Template for future entries:
## YYYY-MM-DD — <stage>: <short title>
- **Stage:**
- **Model / effort:** (and why)
- **Prompt:**
- **Output:** (files/commits)
- **What went wrong / iteration:**
-->
