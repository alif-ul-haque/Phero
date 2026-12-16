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
| `agent/memory.py` | Saves a paused run in PostgreSQL, so it survives a restart | Done |
| `agent/executor.py` | Starts, resumes and recovers runs for the API | Done |
| `tools/quality.py` | Rejects dark and blurred photos | Done; finding the mat in ML-06 |
| `tools/weights.py` | Loads the weight of each product from the database | Done |
| `tools/` (fraud checks) | Duplicates, GPS, daily cap | ML-06 |
| `models/not_ready.py` | Stand-ins that raise, so a person decides | Until ML-03, ML-04, ML-06 |
| `models/` | Detector and brand models, LLM and embedding clients | ML-03, ML-04, AG-05 |
| `prompts/` | Prompts for the EPR assistant | AG-06 |
| `utils/telemetry.py` | Measures the time and result of each step | Done |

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

6. **One process per drop-off.** The executor takes a PostgreSQL lock first, so a double click, a
   second server or the sweeper cannot run the same drop-off at the same time.

## What happens after a crash

Every step is saved before the next one starts. Once a minute the API looks for drop-offs that should
be working but are not, and continues them after their last saved step. An admin decision or a new
photo that was stored but never reached the agent is picked up the same way. After 3 failures the
sweeper leaves a drop-off alone until the next restart; look for `agent_run_failed` in the log.

## Until the models are ready

The photo check is real. The detector, brand model and fraud checks raise `NotReadyError`, so every
good photo ends as `held` with `MODEL_ERROR` and `CHECK_ERROR`, and is paid only after an admin
approves it. To add a real model, replace its stand-in in `container.py`.

## Run it

From `backend/`:

```
pytest tests/agents tests/unit
```

The tests in `tests/integration` need a migrated PostgreSQL in `PHERO_TEST_DATABASE_URL`.

On Windows without Docker, the agent's memory needs a different event loop:

```
uvicorn phero.presentation.main:app --loop asyncio:SelectorEventLoop
```
