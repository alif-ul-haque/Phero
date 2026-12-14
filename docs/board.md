# Phero build board: card list

One card per backlog task in the build plan (`docs/buildplan.md` §12), for the **GitHub Projects** board (build plan §2.4). Task PM-01.

64 cards: Tamim 19 · Arif 18 · Alif 15 · Ragib 12. The same cards are in [`board.csv`](board.csv) for a spreadsheet.

## Board setup

| Field | Values |
|---|---|
| Status (columns) | Backlog → Today → In review → Done |
| Owner | Alif, Arif, Ragib, Tamim |
| Day | 0 (Sat 12 Dec) … 5 (Thu 17 Dec); "after M3" |
| Priority | P0, P1, P2 |

- **Card title:** `<ID> <task>`, for example `PM-01 Tag round1-mockup; board; branch protection; README team roles`.
- **Card body:** the *Done when* test, the SRS IDs and the dependencies from the tables below.
- **Start:** Day-0 cards go in **Today**; all others in **Backlog**. A card moves to **Done** only when its *Done when* test passes and the PR is merged (Definition of Done, §1.3).
- The 09:30 stand-up moves cards to **Today**; the 21:00 gate checks that **In review** is empty or has a reviewer.

## Cards by day

| Day | Cards |
|---|---|
| 0 | AG-01 (Tamim), BE-01 (Arif), PM-01 (Alif), DATA-01 (Alif), OPS-01 (Ragib), OPS-02 (Ragib) |
| 1 | ML-01 (Tamim), ML-02 (Tamim), BE-02 (Arif), BE-03 (Arif), BE-04 (Arif), BE-05 (Arif), FE-01 (Alif), FE-02 (Alif), OPS-03 (Ragib) |
| 2 | ML-03 (Tamim), AG-04 (Tamim), AG-02 (Tamim), ML-04 (Tamim), BE-06 (Arif), BE-07 (Arif), BE-08 (Arif), FE-03 (Alif), OPS-04 (Ragib), OPS-05 (Ragib), QA-01 (Ragib) |
| 3 | ML-06 (Tamim), AG-03 (Tamim), ML-05 (Tamim), BE-09 (Arif), BE-10 (Arif), BE-11 (Arif), FE-04 (Alif), FE-05 (Alif), DATA-03 (Alif), DATA-02 (Alif), OPS-06 (Ragib), OPS-07 (Ragib), QA-03 (Ragib) |
| 4 | AG-05 (Tamim), AG-06 (Tamim), AG-07 (Tamim), AG-08 (Tamim), BE-12 (Arif), BE-13 (Arif), BE-14 (Arif), BE-15 (Arif), FE-06 (Alif), FE-07 (Alif), PM-03 (Alif), QA-02 (Ragib), OPS-08 (Ragib) |
| 5 | ML-08 (Tamim), ML-07 (Tamim), AG-09 (Tamim), BE-16 (Arif), BE-17 (Arif), FE-08 (Alif), FE-09 (Alif), PM-02 (Alif), OPS-09 (Ragib) |
| after M3 | ML-09 (Tamim), AG-10 (Tamim), BE-18 (Arif) |

Day = the day a card starts; cards that span days (for example `2–5`) are listed under their first day.

## Alif: team lead, frontend, data and field

| ID | Task | Pri | Day | Est | Depends | Done when | SRS | Start in |
|---|---|---|---|---|---|---|---|---|
| PM-01 | Tag `round1-mockup`; board; branch protection; README team roles | P0 | 0 | 1 h | n/a | Board has every backlog card | C-01 | Today |
| DATA-01 | Phero-Sachet-BD status; top-up sprint if needed; `skus.csv` unit weights; `lexicon.csv` | P0 | 0–1 | 3 h | n/a | Export handed to Tamim (§11.3) | A-01 | Today |
| FE-01 | `git mv mockup frontend`; `PheroApi` port; local adapter; `VITE_DATA_MODE` | P0 | 1 | 3 h | PM-01 | Local mode identical to Round 1 | D-010 | Backlog |
| FE-02 | HTTP adapter, generated types, TanStack Query, MSW, auth flows, role guards | P0 | 1 | 4 h | BE-03 OpenAPI v0 | Login works in API mode | FR-AUTH, UI-01 | Backlog |
| FE-03 | Shop capture (camera, EXIF, compression, GPS, idempotency), SSE processing, results with boxes | P0 | 2 | 6 h | BE-05 | AT-01 by hand on a phone | FR-DROP, UI-05/06 | Backlog |
| FE-04 | Retake flow; collectors; passport; earnings | P0 | 3 | 3 h | BE-08, BE-11 | AT-06 by hand | FR-DROP-07, FR-PASS | Backlog |
| FE-05 | Admin: review queue with evidence, shop approvals, brand accounts, ledger verify | P0 | 3 | 4 h | BE-07, BE-08 | AT-04/05 by hand | FR-DEC-03 | Backlog |
| DATA-03 | Guideline clauses → `data/epr/clauses.jsonl` (refs, bn/en) | P1 | 3 | 2 h | n/a | ≥ 20 key clauses with refs | FR-QA | Backlog |
| FE-06 | Brand dashboard (5 categories), report download, share links, auditor view | P0 | 4 | 5 h | BE-12…14 | AT-09 by hand; UI-07 | FR-EPR, FR-LED-06 | Backlog |
| FE-07 | EPR assistant chat with citations and guard badges | P1 | 4 | 2 h | AG-06 | Golden questions render correctly | UI-08 | Backlog |
| DATA-02 | Hand-count set for E3 (bags with true brand counts) | P1 | 3–5, 18 Dec | 3 h | n/a | ≥ 30 bags counted | AI-04 | Backlog |
| FE-08 | Pickups map with route and complete action | P1 | 5 | 2 h | BE-16 | AT-14 by hand | FR-PICK | Backlog |
| FE-09 | PWA polish, Bangla review, empty/error states, performance | P1 | 5 | 3 h | n/a | Lighthouse mobile first load ≤ 3 s | NFR-PERF-05, UI-03/09 | Backlog |
| PM-02 | Demo script v1, rehearsal #1, README (run, credits, AI disclosure) | P0 | 5 | 3 h | M2 | Rehearsal timed ≤ 8 min | NFR-CMP-01 | Backlog |
| PM-03 | Field test logistics (3 shops, consent, schedule) | P1 | 4–5 | 1 h | n/a | Shops confirmed for 18 Dec | NFR-USE-02 | Backlog |

## Arif: backend and integrations

| ID | Task | Pri | Day | Est | Depends | Done when | SRS | Start in |
|---|---|---|---|---|---|---|---|---|
| BE-01 | Skeleton: layers, app factory, settings, DI container, problem+json, `/healthz` `/readyz`, import-linter | P0 | 0 | 3 h | OPS-01 | `make lint` + tests green | NFR-MNT-01 | Today |
| BE-02 | Schema v1 (migration 0001), ORM, repositories, UoW, seed | P0 | 1 | 5 h | BE-01 | `make seed` loads; repository tests pass | §6 | Backlog |
| BE-03 | Auth: OTP (simulated), email/password, JWT, role and scope deps | P0 | 1 | 3 h | BE-02 | AT-11 skeleton passes; OTP limits tested | FR-AUTH | Backlog |
| BE-04 | Shops, collectors, admin shop decisions, brand accounts | P0 | 1 | 2 h | BE-03 | API tests pass | FR-SHOP-01…04 | Backlog |
| BE-05 | `POST /dropoffs` (validation, idempotency, storage, sha256, start pipeline) + SSE endpoint | P0 | 1–2 | 5 h | BE-02, AG-01 | 202 in < 2 s; resubmit returns same id; SSE streams steps | FR-DROP-03…06 | Backlog |
| BE-06 | Ledger: canonical JSON, hash chain, advisory lock, trigger, verify endpoint | P0 | 2 | 4 h | BE-02 | AT-10 passes | FR-LED-01…05 | Backlog |
| BE-07 | Drop-off read endpoints, admin overview, presigned URLs | P0 | 2 | 3 h | BE-05 | Matches §7.3 example shape | FR-DEC-03 | Backlog |
| BE-08 | Review and retake endpoints → `DropoffPipeline.resume` | P0 | 2–3 | 2 h | AG-03 | AT-04/05 pass via API | FR-DEC-03/04 | Backlog |
| BE-09 | Payout port, bKash sandbox, simulated, voucher, idempotency, retries | P0 | 3 | 4 h | BE-02 | AT-07/08 pass | FR-PAY-01…03, 05, 06 | Backlog |
| BE-10 | SMS port, Twilio, console, Bangla templates, outbox worker | P0 | 3 | 3 h | BE-02 | SMS on a verified phone; no duplicates on retry | FR-PAY-04/05 | Backlog |
| BE-11 | Picker Passport endpoint | P1 | 3 | 1 h | BE-07 | Matches paid drop-offs | FR-PASS-01 | Backlog |
| BE-12 | Progress queries: 5 categories, trend, thanas, SKUs, shop map | P0 | 4 | 3 h | BE-06 | Equals SQL recomputation test | FR-EPR-01…03 | Backlog |
| BE-13 | EPR report PDF (Jinja2 + WeasyPrint, Bengali font) + CSV with ledger refs | P0 | 4 | 4 h | BE-12 | AT-09 passes | FR-EPR-04 | Backlog |
| BE-14 | Share links + public audit endpoints | P0 | 4 | 2 h | BE-07 | Revoked link 404; expiry enforced | FR-LED-06 | Backlog |
| BE-15 | Bin fill + EWMA forecast | P1 | 4 | 2 h | BE-12 | Due shops match seeded expectation | FR-PICK-01, FR-SHOP-05 | Backlog |
| BE-16 | Pickup router: OR-Tools CVRP + nearest neighbour, destinations, custody ledger | P1 | 5 | 5 h | BE-15 | AT-14 passes | FR-PICK-02…04 | Backlog |
| BE-17 | OpenAPI polish (examples, tags) + Schemathesis job | P1 | 5 | 2 h | n/a | Nightly fuzz job green | §7.5 | Backlog |
| BE-18 | Daily ledger anchor | P2 | after M3 | 2 h | BE-06 | Anchor per day published | FR-LED-07 | Backlog |

## Ragib: hosting, docker, ci/cd, qa

| ID | Task | Pri | Day | Est | Depends | Done when | SRS | Start in |
|---|---|---|---|---|---|---|---|---|
| OPS-01 | Monorepo folders, Compose (db, minio, migrate, api, worker), `.env.example`, Makefile | P0 | 0 | 3 h | n/a | `make up` on 2 laptops | NFR-DEP-01 | Today |
| OPS-02 | CI: ruff, mypy, import-linter, pytest with Postgres, tsc + build, gitleaks; required checks | P0 | 0–1 | 2 h | OPS-01 | PRs blocked on red | NFR-MNT-03, NFR-SEC-02 | Today |
| OPS-03 | VPS, DNS, Caddy HTTPS, firewall, deploy user; CD: GHCR + SSH deploy + migrate; Vercel env | P0 | 1 | 5 h | OPS-01 | Push to `main` deploys in ≤ 15 min | NFR-DEP-02, NFR-SEC-01 | Backlog |
| OPS-04 | Model artifacts: manifest, fetch + sha256, volume, warm-up, `/readyz` gating, threads, `/meta/models` | P0 | 2 | 3 h | ML-03 | VPS serves the ONNX model | FR-OPS-01/05, AI-09 | Backlog |
| OPS-05 | Backups (pg_dump + MinIO mirror), restore, demo snapshot reset ≤ 30 s | P0 | 2–3 | 2 h | BE-02 | Timed restore drill | FR-OPS-03, NFR-REL-03 | Backlog |
| QA-01 | Playwright E2E: happy path (Day 2), duplicate + held (Day 3), report + audit link (Day 4), Q&A (Day 5) | P0 | 2–5 | 6 h | FE tasks | Suite green in CI on `main` | §10 | Backlog |
| OPS-06 | Observability: structlog fields, uptime monitor, Sentry, latency endpoint (P1) | P1 | 3 | 2 h | BE-01 | Logs show run_id per step | NFR-OBS-01 | Backlog |
| OPS-07 | Security checklist §9.9 | P0 | 3–4 | 3 h | OPS-03 | All boxes ticked | NFR-SEC | Backlog |
| QA-03 | Planted-fraud photo set (40 cases) + 100 normal photos | P1 | 3 | 2 h | n/a | Set handed to Tamim | AI-05 | Backlog |
| QA-02 | Load + latency test: 20 sequential + 5 concurrent drop-offs; dashboard p95 | P0 | 4 | 3 h | M1 | E5 table in journal | NFR-PERF-01…03, NFR-SCAL-01 | Backlog |
| OPS-08 | Offline profile: Ollama, LLM cache, simulated providers, local TLS, snapshot; Wi-Fi-off drill | P0 | 4–5 | 4 h | M2 | AT-13 passes | FR-OPS-04 | Backlog |
| OPS-09 | Release `v1.0-rc`: changelog, pinned image digests | P1 | 5 | 1 h | M3 | Tag pushed | n/a | Backlog |

## Tamim: ai/ml and agents

| ID | Task | Pri | Day | Est | Depends | Done when | SRS | Start in |
|---|---|---|---|---|---|---|---|---|
| AG-01 | Ports + DTOs; `DropoffState`; routing functions; stub nodes; graph with `InMemorySaver` | P0 | 0–1 | 5 h | BE-01 | Tests pass for PAY, HOLD→approve, HOLD→reject, BLOCK, RETAKE×2→HOLD | FR-DEC-01 | Today |
| ML-01 | Label map; converters (COCO, OBB→AABB, polygon→box); merge; dedupe; session split; data card | P0 | 1 | 5 h | datasets downloaded | Converter tests pass; leakage test passes; stats in journal | AI-06 | Backlog |
| ML-02 | Detector stage 1 (YOLO26s, merged) + baseline (PlasticVision-BD only) on Kaggle | P0 | 1–2 | 2 h + GPU | ML-01 | Weights + metrics JSON for both | AI-01 | Backlog |
| ML-03 | Stage 2 on mat scenes; ONNX export; `OnnxDetector` adapter | P0 | 2 | 4 h | ML-02, mat labels | Golden-image test passes in the API container | FR-VER-02 | Backlog |
| AG-04 | Attribution + plausibility domain services | P0 | 2 | 2 h | skus.csv | Property tests pass (shares sum to W) | FR-BRD-03, FR-INT-05 | Backlog |
| AG-02 | Wire real quality, detect, attribute nodes; telemetry decorator → `agent_steps` | P0 | 2 | 3 h | ML-03, AG-01 | SSE shows real steps with ms | FR-OPS-02 | Backlog |
| ML-04 | Brand classifier: train, calibrate, ONNX, `OnnxBrandClassifier` | P0 | 2–3 | 4 h + GPU | sachet labels | Top-1 and ECE logged; parity test passes | FR-BRD-01, AI-02/03 | Backlog |
| ML-06 | Integrity chain: rectification, masked pHash, GPS, cap, plausibility; reason codes; Isolation Forest (P1) | P0 | 3 | 6 h | AG-04 | Rule tests pass; AT-02 and AT-04 pass | FR-INT-01…05, 08, 09 | Backlog |
| AG-03 | Human-review and retake interrupts; Postgres checkpointer; resume via `DropoffPipeline` | P0 | 3 | 4 h | AG-02, BE-08 | Resume test: no second `detect`; AT-04/05/06 pass | FR-DEC-02…04, FR-DROP-07 | Backlog |
| ML-05 | OCR fallback (Tesseract eng+ben + rapidfuzz lexicon) | P1 | 3 | 2 h | lexicon.csv | Coverage gain on unknown crops logged | FR-BRD-02 | Backlog |
| AG-05 | Clause ingestion: chunks, e5 ONNX embeddings, pgvector, hybrid search | P1 | 4 | 2 h | DATA-03 | Retrieval test: top-3 contains the expected clause for 10 queries | FR-QA-01 | Backlog |
| AG-06 | EPR assistant graph: classify, tools (scoped), draft, guards, fallback | P1 | 4 | 5 h | AG-05, BE-12 | Guard tests pass; AT-12 passes | FR-QA-01…05 | Backlog |
| AG-07 | Guarded report narrative for the PDF | P1 | 4 | 1 h | AG-06, BE-13 | Narrative numbers match SQL or template used | FR-EPR-05 | Backlog |
| AG-08 | Golden set (15–20) + `eval_qa.py` | P1 | 4–5 | 2 h | AG-06 | E6 numbers in journal | AI-08 | Backlog |
| ML-08 | Evaluation E1–E4, E6; figures; freeze models; model cards | P0 | 5 | 5 h | all models | Metrics JSON + figures committed; journal updated | AI-01…05, 07 | Backlog |
| ML-07 | Scale-display reader | P1 | 5 | 3 h | n/a | Mismatch held; unreadable warns | FR-VER-05 | Backlog |
| AG-09 | Parallel integrity branch (only if E5 is over budget) | P1 | 5 | 2 h | QA-02 | Median latency reduced and measured | NFR-PERF-01 | Backlog |
| ML-09 | Few-shot new-brand path (DINOv2/CLIP + kNN) | P2 | after M3 | 4 h | n/a | 5-shot accuracy on 3 unseen brands | n/a | Backlog |
| AG-10 | Insights agent | P2 | after M3 | 3 h | AG-06 | Guarded summary on dashboard | n/a | Backlog |
