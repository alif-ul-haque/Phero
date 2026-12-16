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
| `tools/quality.py` | Rejects dark and blurred photos | Done |
| `tools/mat.py` | Finds the mat, straightens it and takes a fingerprint of the pile | Done |
| `tools/integrity.py` | Runs all fraud checks for one drop-off | Done; anomaly score later |
| `tools/weights.py` | Loads the weight of each product from the database | Done |
| `models/not_ready.py` | Stand-ins that raise, so a person decides | Until ML-03, ML-04 |
| `models/` | Detector and brand models, LLM and embedding clients | ML-03, ML-04, AG-05 |
| `prompts/` | Prompts for the EPR assistant | AG-06 |
| `utils/telemetry.py` | Measures the time and result of each step | Done |

Parts that live elsewhere, because the whole backend shares them:

| Part | Where |
|---|---|
| API and `main.py` | `backend/src/phero/presentation/` |
| Business rules: pay/hold/block, weight split, weight check, fraud limits | `backend/src/phero/domain/services/` |
| Database lookups for the fraud checks | `backend/src/phero/infrastructure/db/repositories/integrity.py` |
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

## The fraud checks

| Question | If yes | Code |
|---|---|---|
| Was exactly this mat photo used before? | block | `DUP_EXACT` |
| Was this pile photographed before, from another angle? | block if almost equal, hold if similar | `DUP_NEAR`, `SIMILAR_PHOTO` |
| Is the mat missing, or almost empty? Then the pile cannot be compared. | hold | `QUALITY_NO_MAT`, `QUALITY_TOO_FEW_ITEMS` |
| Was the photo sent from more than 100 m away? | hold | `GPS_FAR` |
| Is the collector over the daily kg limit? | hold | `OVER_DAILY_CAP` |
| Are there too many drop-offs from this collector or shop? | hold | `VELOCITY_COLLECTOR`, `VELOCITY_SHOP` |
| Is the photo more than 15 minutes old? | hold | `EXIF_TIME_SKEW` |
| Is the location or the photo time missing? | warn only | `GPS_MISSING`, `EXIF_MISSING` |

All limits are settings in `config.py`. Every check is stored with its value and limit, passed ones too.

**How a pile is recognised.** Every photo shows the same mat, so whole photos cannot be compared. The
mat is found (four ArUco markers, else its outline), straightened, and its colour is removed. What is
left is turned into a 64-bit fingerprint. The number of different bits says how different two piles
are. All four directions are compared, so turning the phone does not help.

**Two uploads at once.** Of two photos of one pile, the one that arrived first wins. A pile that is
still being checked has no stored fingerprint yet, so the later run computes it itself.

**Known limits**

- The limits were set on generated photos. They must be checked on real ones (experiment E4).
- In 18 million pairs of different generated piles, none was close enough to block. Holds can be wrong,
  and the risk grows with the number of stored photos, because each new one is compared with all of
  them. For a mat with 20 or more items: about 1-2% of honest piles are held with 300 stored photos,
  3-6% with 1,000 and 16-25% with 5,000. Before that size, lower `PHASH_HOLD_MAX` or compare only with
  recent photos. A limit of 10 instead of 12 gave about ten times fewer wrong holds.
- The same items spread out again on the mat look like a new pile.
- Clear plastic on the light mat is hard to see and may count as an almost empty mat.

## Until the models are ready

The photo check and the fraud checks are real. The detector and the brand model raise
`NotReadyError`, so every good photo ends as `held` with `MODEL_ERROR` and is paid only after an admin
approves it. Fraud is still blocked. To add a real model, replace its stand-in in `container.py`.

## Run it

From `backend/`:

```
pytest tests/agents tests/unit
```

The tests in `tests/integration` need a migrated PostgreSQL in `PHERO_TEST_DATABASE_URL`. Use a separate
database, because these tests change its data.

On Windows without Docker, the agent's memory needs a different event loop:

```
uvicorn phero.presentation.main:app --loop asyncio:SelectorEventLoop
```
