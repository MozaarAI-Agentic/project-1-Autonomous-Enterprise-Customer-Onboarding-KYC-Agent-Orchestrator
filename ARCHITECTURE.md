# Architecture Deep Dive

This document explains the technical decisions behind KYC Orchestrator for engineers who want to understand the system at a deeper level.

---

## Why LangGraph?

Most AI pipelines use simple chains: input → LLM → output. That works for single-turn interactions, but KYC processing is fundamentally different:

- It has **multiple discrete steps** that must execute in order
- It can **pause mid-execution** and wait hours or days for a human decision
- It must **survive server crashes** without losing state
- It needs **conditional routing** based on computed values

LangGraph treats the pipeline as a directed graph with typed state. Each node is a function. Edges define transitions. The compiled graph can be interrupted, checkpointed, and resumed — exactly what a real KYC system needs.

```
StateGraph(KYCState)
    │
    ├── Node: parse_docs       → agent_document_parser()
    ├── Node: check_history    → agent_history_checker()
    ├── Node: calc_risk        → agent_risk_calculator()
    └── Node: notify_human     → notify_human()
         ↑
    interrupt_before=["notify_human"]
```

The `interrupt_before` flag is the key mechanism. When LangGraph reaches the `notify_human` node, it saves the complete state to the checkpointer and returns control to the caller — without executing the node. The graph stays suspended until `graph.stream(None, config)` is called again, at which point it resumes from exactly that point.

---

## The KYCState Design

The state object is the single source of truth. Every agent reads from it and writes to it. No agent communicates with another directly.

```
KYCState
├── thread_id          (str)          — immutable identifier
├── raw_documents      (list[str])    — set at creation, read by Agent 1
├── parsed_data        (ParsedData)   — written by Agent 1, read by Agents 2+3
├── risk_history       (RiskHistory)  — written by Agent 2, read by Agent 3
├── risk_score         (float)        — written by Agent 3
├── status             (Literal)      — updated by each agent
├── human_decision     (Literal)      — written by the webhook after human input
├── created_at         (str)          — set at creation
└── updated_at         (str)          — updated after each agent runs
```

Using Pydantic v2 for this has three benefits:
1. **Validation at boundaries** — you can't accidentally set `risk_score = "high"` instead of `0.75`
2. **JSON serialization** — `.model_dump_json()` / `.model_validate_json()` work out of the box for PostgreSQL storage
3. **IDE support** — type hints make agent code self-documenting

---

## The Risk Calculator

The scoring engine is deliberately a pure function with no side effects:

```python
def compute_risk(parsed_data: ParsedData, risk_history: RiskHistory) -> float:
    # weighted sum of 7 signals
    # returns float in [0.0, 1.0]
```

Pure functions are:
- **Trivially testable** — same inputs always produce same outputs
- **Replaceable** — swap the rule engine for an ML model without touching anything else
- **Auditable** — every score can be reconstructed from the input data

The three decision zones were calibrated empirically against the test scenarios:

| Zone | Range | Rationale |
|------|-------|-----------|
| Green | < 0.4 | Profile is clean enough that no human would add value |
| Amber | 0.4–0.7 | Genuine ambiguity — human judgment is worth the cost |
| Red | > 0.7 | Risk is too high for any reasonable approval |

---

## The FastAPI Layer

The API is intentionally thin. It does three things and nothing else:

1. **Receive** incoming requests and validate them with Pydantic
2. **Delegate** to the LangGraph graph
3. **Return** the graph's output as JSON

No business logic lives in `api.py`. The routes are stateless — all state lives in the graph's checkpointer.

```
POST /kyc/start
    │
    ├── Validate request (Pydantic)
    ├── Create KYCState with thread_id
    ├── graph.stream(initial_state, config)
    │       ├── parse_docs node
    │       ├── check_history node
    │       ├── calc_risk node
    │       └── [interrupt if waiting_human]
    └── Return final state as JSON

POST /slack/webhook
    │
    ├── Validate decision ("approve" | "reject")
    ├── Verify dossier exists and is waiting_human
    ├── graph.update_state(config, {human_decision, status})
    ├── graph.stream(None, config)  ← resumes from interrupt point
    └── Return final state as JSON
```

---

## Checkpointing & Crash Recovery

Every time a node completes, LangGraph calls `checkpointer.put(config, checkpoint)`. With `MemorySaver`, this lives in RAM. With `PostgresSaver`, it persists to a `checkpoints` table.

The checkpoint contains the full serialized `KYCState` at that moment. If the server crashes after `check_history` completes but before `calc_risk` runs, the next call with the same `thread_id` will:

1. Load the latest checkpoint from PostgreSQL
2. Reconstruct the state (with `parsed_data` and `risk_history` already filled)
3. Resume execution from `calc_risk`

This is why `thread_id` is critical — it's the key used to look up checkpoints.

---

## Testing Strategy

The test suite follows a layered approach:

```
test_state.py           ← unit: data model validation
test_risk_calculator.py ← unit: pure function, 3 scenarios
test_graph.py           ← integration: full pipeline, Agent 1 mocked
test_api.py             ← end-to-end: HTTP layer, Agent 1 mocked
```

Agent 1 is mocked in integration and API tests because:
- It makes API calls (costs money, adds latency)
- It introduces non-determinism (LLM outputs vary)
- The behavior under test is the pipeline logic, not the LLM

The mock patches `agents.agent_document_parser` at the module level before importing `api` or `graph` — this is critical because LangGraph compiles the graph at import time, wiring in the actual function references.

---

## Known Design Trade-offs

**Synchronous graph execution in API routes**
`graph.stream()` is called synchronously inside async FastAPI routes. For low concurrency this is fine. At scale, this should move to background tasks (FastAPI `BackgroundTasks` or Celery) with the route returning a `thread_id` immediately and clients polling `/kyc/{thread_id}` for status.

**Module-level graph singleton**
`graph = build_graph()` at module level means all requests share one graph instance. LangGraph handles concurrency via `thread_id` isolation in the checkpointer, so this is safe — but it's worth noting for production deployments.

**MemorySaver vs PostgresSaver**
`MemorySaver` loses all state on server restart. The switch to `PostgresSaver` is one import change and one connection string — the rest of the code is identical.
