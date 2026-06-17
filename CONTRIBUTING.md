# Contributing to KYC Orchestrator

First off — thank you for taking the time to contribute. This project is built with care, and any improvement that makes it more robust, more useful, or easier to understand is genuinely welcome.

---

## Before You Start

Read through the [README](README.md) to understand the architecture. This isn't a simple CRUD app — it's a stateful multi-agent system, and context matters before touching any file.

---

## How to Contribute

### Reporting a Bug

If something doesn't work as expected:

1. Check the [Issues](../../issues) tab to see if it's already been reported.
2. If not, open a new issue with:
   - A clear title
   - Steps to reproduce
   - What you expected to happen
   - What actually happened
   - Your Python version and OS

### Suggesting an Enhancement

Open an issue with the `enhancement` label. Describe:
- The problem you're trying to solve
- Your proposed solution
- Any trade-offs you see

### Submitting a Pull Request

1. **Fork** the repository
2. **Create a branch** from `main`:
   ```bash
   git checkout -b feature/your-feature-name
   ```
3. **Make your changes** — keep commits small and focused
4. **Add or update tests** — every change to `agents.py`, `risk_calculator.py`, or `graph.py` must have a corresponding test
5. **Run the full test suite** and make sure everything passes:
   ```bash
   python test_state.py
   python test_risk_calculator.py
   python test_graph.py
   python test_api.py
   ```
6. **Open a Pull Request** with a clear description of what changed and why

---

## Code Standards

**Python version:** 3.11+

**Style:**
- Follow PEP 8
- Use type hints everywhere — this project uses Pydantic v2 and typed state objects
- Docstrings on every function and class
- No magic numbers — if you're adding a weight to the risk calculator, name it as a constant

**Naming conventions:**
- Functions: `snake_case`
- Classes: `PascalCase`
- Constants: `UPPER_SNAKE_CASE`
- Files: `snake_case.py`

**Commits:**
Use the conventional commit format:
```
feat: add OCR preprocessing for document images
fix: handle null id_number in risk calculator
test: add edge case for expired documents from blacklisted countries
docs: update README with PostgreSQL setup instructions
refactor: extract _get_status helper from api routes
```

---

## Project Structure Rules

| File | Rule |
|------|------|
| `state.py` | Only data model changes — no logic |
| `risk_calculator.py` | Pure functions only — no side effects, no API calls |
| `agents.py` | Each agent function must receive and return a `KYCState` |
| `graph.py` | Orchestration only — no business logic |
| `api.py` | HTTP layer only — no business logic, delegate to graph |

**The golden rule:** if you're adding business logic to `api.py` or `graph.py`, it belongs in `agents.py` or `risk_calculator.py` instead.

---

## Adding a New Risk Signal

If you want to add a new signal to the risk calculator:

1. Add the field to `ParsedData` or `RiskHistory` in `state.py`
2. Add the scoring logic in `risk_calculator.py` with a named weight constant
3. Document the signal in the README table
4. Add test cases in `test_risk_calculator.py` that cover the new signal
5. Recalibrate the existing scenario scores if needed — all 3 scenarios must still pass

---

## Adding a New Agent

1. Define the agent function in `agents.py` following the existing pattern:
   ```python
   def agent_your_name(state: KYCState) -> KYCState:
       # read from state
       # do work
       # write back to state
       return state
   ```
2. Register the node in `graph.py`
3. Add edges and routing logic
4. Add mock and tests in `test_graph.py`

---

## Areas Where Contributions Are Most Needed

These are the open items from the [Limitations & Future Improvements](README.md#limitations) section:

- **Real Slack Block Kit integration** — the webhook receiver exists, the outbound notification just needs to be wired
- **PostgreSQL persistence** — swap `MemorySaver` for `PostgresSaver` with proper connection pooling
- **Document OCR pipeline** — accept raw PDF/image uploads, run OCR before Agent 1
- **ML risk scoring** — replace the weighted rule engine with a trained classifier
- **API authentication** — add JWT or API key middleware to all routes

Pick one, open an issue, and let's talk.

---

## Questions?

Open a discussion or reach out directly: **smozaar@gmail.com**
