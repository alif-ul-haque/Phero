# Changelog

All notable changes to Phero are documented in this file.

## [v1.0-rc] - 2026-12-20

### Added
- **Backend & Ledger (`BE-01`..`BE-17`)**: Clean-architecture FastAPI backend, PostgreSQL 16 + pgvector schema, append-only hash-chained ledger, OTP/password JWT auth, Picker Passport, brand EPR progress/trend/shop/SKU queries, PDF/CSV EPR reports, auditor share links, bin EWMA fill forecast, pickup route optimizer, and transactional outbox worker.
- **ML & Agentic AI (`ML-01`..`ML-08`, `AG-01`..`AG-06`)**: ONNX detector, brand classifier + OCR fallback, scale display reader, mat rectification, perceptual-hash duplicate detection, plausibility/anomaly checks, LangGraph drop-off workflow with PostgreSQL checkpointer and human-in-the-loop review, and guarded EPR Q&A assistant.
- **Frontend (`FE-01`..`FE-09`)**: React 19 + Vite + TypeScript app with `PheroApi` port (API + browser-only modes), Bangla-default shopkeeper UX with 44px tap targets, collector history in admin review, five EPR category views, van pickup route page, and offline service worker shell.
- **DevOps, Hosting & QA (`OPS-01`..`OPS-09`, `QA-01`..`QA-02`)**:
  - Docker Compose stack (`db`, `minio`, `migrate`, `models-init`, `api`, `worker`, `frontend`, `ollama`) with `dev`, `prod`, and `offline` profiles.
  - Non-root multi-stage Dockerfiles for backend (CPU-only ONNX, no `torch`) and frontend (Nginx SPA).
  - Path-filtered GitHub Actions CI (`ruff`, `mypy`, `import-linter`, `pytest`, `tsc`, `vite build`, Playwright E2E, `gitleaks`) and CD gated on green CI to GHCR + Azure VM.
  - Model manifest fetcher (`infra/scripts/fetch_models.py`) with SHA-256 verification, `/readyz` model gating, `/api/v1/meta/models`, and `/api/v1/meta/latency`.
  - Nightly backup (`infra/scripts/backup.sh`), ≤ 30 s demo snapshot restore (`infra/scripts/demo_reset.sh`), rate limiting, and load/tamper scripts (`infra/load/latency.py`, `infra/load/tamper.py`).

### Fixed
- **Phone photo orientation & timestamps (`BE-05`)**: Re-encoded uploaded phone photos upright (EXIF orientation applied before stripping metadata) and normalized photo timestamps to Asia/Dhaka time.
- **EPR assistant fallback (`AG-06`)**: Fixed EPR Q&A responses when no LLM is available so fallback answers start with the expected grounded sentence.

### Pinned Infrastructure Image Digests (`v1.0-rc`)
- `pgvector/pgvector:pg16@sha256:e6d8e5e37ceb25639628e11ca011b90ff6f2b7beb9c2698b2575f3b0038a4c30`
- `dappros/minio:RELEASE.2025-09-07T16-13-09Z@sha256:624bad2fe79a8613aa3c5c9b765ebcab365080b8445cf1b05c357cc7753725f0`
- Application images (`phero-backend`, `phero-frontend`) are tagged per commit SHA in GHCR (`sha-<commit>`).
