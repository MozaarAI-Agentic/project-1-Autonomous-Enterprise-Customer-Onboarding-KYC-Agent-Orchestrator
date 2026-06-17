# Changelog

All notable changes to this project will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [1.0.0] — 2026-06-17

### Added
- `state.py` — `KYCState` Pydantic v2 model with full type annotations
- `risk_calculator.py` — 7-signal weighted risk scoring engine with 3-zone decision logic
- `agents.py` — 3 specialized agents: document parser (Claude), history checker, risk calculator
- `graph.py` — LangGraph state machine with conditional routing and Human-in-the-Loop support
- `api.py` — FastAPI with 3 routes: `/kyc/start`, `/slack/webhook`, `/kyc/{thread_id}`
- Full test suite: `test_state.py`, `test_risk_calculator.py`, `test_graph.py`, `test_api.py`
- MemorySaver checkpointing for local development
- PostgreSQL-ready architecture (swap `MemorySaver` → `PostgresSaver`)
- Crash recovery via LangGraph checkpointing
- Mock banking history database for local testing

### Architecture decisions
- Chose LangGraph over raw LangChain for deterministic graph control and native interrupt support
- Used Pydantic v2 for strict state validation across all agent boundaries
- Separated risk scoring into a pure function module for testability and replaceability
- Implemented `interrupt_before` on the `notify_human` node for clean HITL pause/resume

---

## [Unreleased]

### Planned
- Real Slack Block Kit outbound notifications
- PostgreSQL persistence with connection pooling
- Document OCR preprocessing pipeline
- JWT authentication on API routes
- ML-based risk scoring model
- Async background task processing
- Audit trail endpoint for regulatory compliance
