# Phero AI agents

This folder holds the drop-off agent: it takes one drop-off (two photos and a typed weight), checks
it step by step, and ends in **pay**, **hold for a person**, **block** or **ask for a new photo**.

## Folder map

| Folder or file | What it holds | Status |
|---|---|---|
| `agent/dropoff/state.py` | What the agent remembers about one drop-off | Done |
| `agent/dropoff/nodes.py` | One method per step | Done |
| `agent/dropoff/routing.py` | Which step comes next | Done |
| `agent/dropoff/agent.py` | Connects the steps into a LangGraph graph | Done |
| `agent/memory.py` | Saves a paused run so it can continue later | In memory; PostgreSQL in AG-03 |
| `agent/executor.py` | Starts and resumes the agent for the API | AG-03 |
| `tools/` | Photo quality, weights and fraud checks | AG-02, ML-06 |
| `models/` | Detector and brand models, LLM and embedding clients | ML-03, ML-04, AG-05 |
| `prompts/` | Prompts for the EPR assistant | AG-06 |
| `utils/telemetry.py` | Records the name, time and result of each step | Done; database rows in AG-02 |

Parts that live elsewhere, because the whole backend shares them:

| Part | Where |
|---|---|
| API and `main.py` | `backend/src/phero/presentation/` |
| Business rules: pay/hold/block, weight split, weight check | `backend/src/phero/domain/services/` |
| What the agent expects from models (ports) | `backend/src/phero/application/ports/ml.py` |
| Tests and fake models | `backend/tests/agents/`, `backend/tests/fakes/ml.py` |
| Training code and class list | `ml/` |
| Libraries | `backend/pyproject.toml` |

## The steps

```mermaid
flowchart TD
    Q[quality_gate] -->|good photo| D[detect]
    Q -->|bad photo| MR[mark_retake] --> R[request_retake: waits] --> Q
    Q -->|bad photo, no retakes left| DE
    D --> B[attribute_brands] --> W[check_weight] --> I[check_integrity] --> DE[decide]
    DE -->|PAY| A[accept] --> P[payout] --> N[notify]
    DE -->|HOLD| MH[mark_held] --> H[human_review: waits]
    DE -->|BLOCK| CB[close_blocked] --> N
    H -->|approve| A
    H -->|reject| CR[close_rejected] --> N
```

The step names are sent to the shop app as live progress, so renaming one breaks its labels.

## Rules to keep

1. **When unsure, hold.** A crashed or slow model holds the drop-off; it never pays.
2. **No LLM in this graph.** Models count items; plain rules in `domain/services` decide.
3. **Nothing is saved inside a waiting step.** LangGraph re-runs that step from the top on resume, so
   `mark_retake` and `mark_held` save to the database just before it.
4. **Every step can run twice safely.** It checks the ledger first, so there is one entry and one SMS.
5. **A new class in the state must be added to `CHECKPOINT_TYPES`** in `agent/memory.py`, or a paused
   run cannot be restored. A test fails if you forget.

## Run the tests

From `backend/`:

```
pytest tests/agents tests/unit
```
