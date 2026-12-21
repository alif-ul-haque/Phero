# Phero AI agents

This folder holds two agents:

- The **drop-off agent** takes one drop-off (two photos and a typed weight), checks it step by step,
  and ends in **pay**, **hold for a person**, **block** or **ask for a new photo**.
- The **EPR assistant** answers questions of brands about the EPR guideline and their own progress,
  and writes the summary in the EPR report. [Jump to it](#the-epr-assistant).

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
| `models/brand.py` | Names the brand of a sachet by its look (EfficientNetV2-S, ONNX) | Done; knows 8 brands, not trained on mat photos yet ([model card](../../../../../ml/models/brand.md)) |
| `models/not_ready.py` | Stand-ins that raise when a model file is missing | Done |
| `models/ocr.py` | Reads printed text at any angle (PaddleOCR, ONNX) | Done; Latin letters only |
| `tools/brand_names.py` | Finds a known brand in that text; in doubt "unknown" | Done; needs rows in `lexicon.csv` |
| `tools/brands.py` | Asks the brand model first, then the text reader for what is left | Done |
| `tools/scale.py` | Reads the numbers on the scale display | Done; not tried on real scales |
| `models/detector.py` | Finds the plastic items in a photo (YOLO26, ONNX) | Done; not trained on mat photos yet ([model card](../../../../../ml/models/detector.md)) |
| `agent/epr/` | The EPR assistant (`nodes.py`, `plan.py`, `agent.py`) and the report text (`narrative.py`) | Done |
| `tools/clauses.py` | Finds guideline clauses by meaning and by words | Done |
| `tools/epr_facts.py` | Looks up the company's own figures | Done |
| `models/embedder.py` | Runs multilingual-e5-small on the CPU (ONNX) | Done |
| `models/llm.py` | Gemini and Ollama clients, with retries and stored answers | Done |
| `models/llm_live.py` | Gemini Live models as a text model: the answer comes as a function call, not as speech | Done |
| `load_clauses.py` | Loads `data/epr/clauses.jsonl` into the database | Done |
| `prompts/` | Prompts, one file per version | Done |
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

## The steps of the drop-off agent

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

## The scale photo

The typed weight is the basis of the payment. The scale photo can only confirm it or contradict it:

| The photo shows | Example for a typed weight of 2.45 kg | Result |
|---|---|---|
| The same weight, at most 5% different | `2.450` | Confirmed |
| One clear number that does not fit | `1.380`, or `1380` without its point | Held, `SCALE_MISMATCH` |
| The right digits, but no visible point | `2450`: it may be 2.45 or 24.5 | Warning only, `SCALE_UNREADABLE` |
| Nothing clear, or several numbers that do not fit | a price next to the weight | Warning only, `SCALE_UNREADABLE` |

- The models were made for printed text, not for block digits. Only readings with a confidence of at
  least 0.95 (`SCALE_CONF_MIN`) count, and only the largest text in the photo.
- It was tested on **400 drawn displays, not on real scales**
  ([scale.json](../../../../../ml/reports/ML-07/scale.json)): 258 right weights were confirmed, 141
  were unreadable and 1 was held by mistake. Of 400 weights that were typed 20 to 200% too high, 312
  were held and 88 were unreadable.
- The photo must be upright. A display that is turned by 90 degrees is unreadable, and one that is
  upside down can be read wrongly.

## Until the models are ready

The photo check and the fraud checks are real. The detector is used as soon as its file is there:
`<MODELS_DIR>/detector/model.onnx` ([how to get it](../../../../../ml/README.md#model-files-for-the-app)).
Without it, or with a file for other classes, every good photo ends as `held` with `MODEL_ERROR` and
is paid only after an admin approves it. Fraud is still blocked.

**With the detector file, a good photo is paid without a person** when all checks pass. The brand
does not matter for that: when no brand can be read, or the brand reader is missing, the collector is
paid and the weight is shown as "unattributed".

The brand model starts when `<MODELS_DIR>/brand/model.onnx` is there. It knows `bombay_sweets`,
`detos`, `kurkure`, `kurmure`, `lays`, `olympic`, `pran` and `ruchi`. **A brand only gets its kilograms
when the `brands` table has a row with exactly this `key`.** An answer with a confidence below
`BRAND_CONF_MIN` (0.70) is not used. The text reader then tries the packs that are still unknown.
Example: the model knows a torn Ruchi pack by its colours, and the reader finds "Olympic" printed on
a pack that the model did not recognise. A photo with 40 packs takes about 1.4 seconds (2 threads on a PC).
[How good it is](../../../../../ml/README.md#recognise-brands-by-their-look-ml-04).

The brand reader starts when `<MODELS_DIR>/brand-ocr/` holds its two files. It knows the names in the
`brands` table and the extra spellings in `data/brands/lexicon.csv` (`BRAND_LEXICON_FILE`). A name
with fewer than five letters, such as Lux, needs a second word there, for example "Lux Soap".
[How well it reads](../../../../../ml/README.md#read-brand-names-from-packs-ml-05).

`DET_CONF_MIN` (0.25) is the confidence an item needs. It is a common starting value and must be set
again on photos of our mat.

## The EPR assistant

```mermaid
flowchart TD
    P[plan] -->|not about EPR| RF[refuse]
    P --> T[run_tools: clauses and figures] --> DR[draft]
    DR --> C[check: numbers, citations, language]
    C -->|about a rule| CO[compare with the clauses] --> F[finish]
    C -->|only figures| F
    C -->|wrong| DR
    CO -->|says something else| DR
    DR -->|no model, or 3 bad drafts| FB[fallback: clauses and figures as they are]
```

Example: a brand asks "Does plastic collected by the city count for us?" The search finds clause 10(1).
The model writes "No, it does not count [EPR-10(1)]." Every number must be in the clause or in the
company's figures, the citation must exist, and a second look compares the answer with the clause.

**Rules to keep**

1. **The model never gets a company id or name.** The company comes from the login, so a question
   cannot open the figures of another company. Phone numbers, e-mails and NIDs are masked first.
2. **What fails a check is not shown.** The person then gets the clause word for word.
3. **The clauses are copied from the gazette**, never from memory or news. `EPR-10(1)` means article
   10, sub-article 1; `EPR-চ` is annex চ. English texts are our own unofficial translation.
4. **The local model writes only English** (`OLLAMA_WRITES`). See the scores below.

**Set it up**

```
python -m phero_ml.fetch_models                      # from ml/, search model, 135 MB
python -m phero.infrastructure.ai.load_clauses       # from backend/, after alembic upgrade head
```

Run the second one again after every change of `clauses.jsonl`.

| `LLM_PROVIDER` | What happens |
|---|---|
| `cache` (default) | No model. Answers that were stored before are used again, all others show the clauses |
| `gemini` | Needs `GEMINI_API_KEY`. `LLM_MODEL` must be a model that Google still offers (`gemini-3.8-live`; a name with `-live` uses the Live API. On 21 Dec 2026 `gemini-3.8-flash` was often overloaded on the free tier). A question that was asked before gets the stored answer at once. When the model does not answer in time, the models in `LLM_MODEL_BACKUP` are asked, then Ollama, then the stored answers of the others, and at last the clauses are shown |
| `ollama` | Local model, `OLLAMA_MODEL`. Needs a graphics card with about 6 GB |

**How good it is** (experiment E6, [answers](../../../../../ml/reports/E6/), 20 questions it had not seen)

| | Correct | Numbers right | Typical time |
|---|---|---|---|
| Qwen2.5 7B, English only | 80% | 100% | 1.2 s |
| No model, clauses as they are | 95% | 100% | under 0.1 s |

**Known limits**

- Without a model the answer is right but long: the whole clause in legal language. "Correct" only
  means that the right clause is shown.
- Qwen2.5 7B sometimes turns a rule around, although the second look catches most of it. In the practice
  questions it still says that the guideline applies to export firms. Always show the cited clause next
  to the answer, and prefer `cache` over `ollama` for real brands.
- In Bangla it wrote that city collections count, and used wrong words. So it writes no Bangla.
- For the report summary it was never good enough: the checks rejected all its drafts and the fixed
  sentences were used.
- We wrote the questions and their answers ourselves. 20 questions are few.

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
