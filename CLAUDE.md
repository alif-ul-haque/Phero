# CLAUDE.md: how Claude works in the Phero repo

Phero is an AI agent network that turns neighbourhood shops into plastic-collection points that brands pay for under Bangladesh's 2026 EPR guideline. A shop photographs a collector's plastic on the Phero mat; agents detect items, recognise brands, split the weight, check for fraud, pay the collector, write a hash-chained ledger and produce EPR evidence for brands.

## Read first

| File | Use |
|---|---|
| `docs/srs.md` | Requirements with IDs (`FR-…`, `NFR-…`, `AI-…`, `BR-…`) and acceptance tests (`AT-…`) |
| `docs/buildplan.md` | Architecture, agent and database design, API, backlog (task IDs), schedule |
| `journal.md` | What happened so far, decisions, experiments. Also the source for our IEEE paper. |

Before starting a task, find its backlog row (for example `BE-06`) in `docs/buildplan.md` §12 and the SRS IDs it links to.

## Architecture rules (do not break)

1. **Clean architecture.** Layers under `backend/src/phero/`: `domain` ← `application` ← `infrastructure` / `presentation`. The domain imports nothing from other layers or frameworks. The application layer imports only the domain and defines ports (Protocols). Infrastructure implements ports. Only `container.py` wires concrete classes. `make lint` runs import-linter and fails on violations.
2. **Where code goes:** business rules (attribution, plausibility, decision policy, ledger hashing, payout maths) → `domain/services`; use cases → `application/use_cases`; models, LangGraph graphs, LLM clients, DB, storage, payout, SMS → `infrastructure/…`; HTTP → `presentation/api/v1`.
3. **Every external service sits behind a port** and has a fake in `backend/tests/fakes/`.
4. **Money and weight use `Decimal`** (strings in JSON), never float.
5. **The LLM never decides money, kilograms, counts or pay/hold/block.** Models and rules decide; the LLM only writes guarded text (EPR Q&A, report prose).
6. **When unsure, hold.** Unknown brand → unattributed. Failed guard → deterministic template.
7. **Thresholds come from settings** (SRS §7 keys), never hard-coded.
8. **Agent graph nodes:** nothing with side effects before `interrupt()` (the node re-runs from the top on resume). Side effects (ledger, payout) are idempotent.
9. **Ledger is append-only.** No personal data in ledger payloads (codes and masked phone numbers only).
10. **No personal data in prompts or logs.** Mask phones (`01712-••4521`). No NID, no faces.
11. **Frontend:** pages use the `PheroApi` port (`frontend/src/api/port.ts`); keep the local adapter working (`VITE_DATA_MODE=local`).

## How we work

- **Small increments:** one step at a time (≤ 2 hours of work). After each step, **run the tests and show the result**, then commit when green.
- **Commits:** Conventional Commits with the task ID, e.g. `feat(ledger): append-only trigger [BE-06]`. Scopes: `ml`, `agents`, `api`, `db`, `ledger`, `pay`, `fe`, `ops`, `docs`, `journal`.
- **Never** change the git author, squash commits, force-push `main`, or bundle a day's work into one commit. The competition counts each member's daily commits from their own account.
- New library, dataset, external API or AI tool → add it to the README credits / AI-use table in the same PR.
- Ask before deleting files, editing a merged Alembic migration, or changing anything under `docs/` other than the file you were asked to edit.
- No backend, database or AI code existed before 11 Dec 2026 12:00; do not import code from outside the repo and present it as new work.

## Commands

| Command | What |
|---|---|
| `make up` / `make down` / `make logs` | Dev stack in Docker Compose |
| `make migrate` / `make seed` | DB migrations / demo seed |
| `make lint` | ruff, import-linter, mypy, `tsc --noEmit` |
| `make test-backend` | pytest (unit, integration, API, agents) |
| `make test-frontend` | typecheck + frontend tests |
| `make e2e` | Playwright against the Compose stack |
| `make models` | Fetch ONNX models (sha256 checked) |
| `make demo-reset` | Restore the seeded demo snapshot |

## Testing expectations

| Change | Test it with |
|---|---|
| Domain service | Unit tests (pytest; hypothesis for attribution and plausibility) |
| Use case | Unit tests with fake ports |
| Repository / migration / trigger | Integration test against Postgres |
| Endpoint | API test (status codes, problem+json, scope: another tenant's id → 404) |
| Agent graph | Branch tests with `InMemorySaver` + fakes: PAY, HOLD→approve, HOLD→reject, BLOCK, RETAKE×2→HOLD |
| ML code | Box maths, split leakage, ONNX parity, golden images |
| LLM guard | Number guard (including Bangla digits ০–৯), citation guard, fallback |
| UI flow | Playwright spec with `data-testid` selectors |

## Style

- **Python 3.12:** type hints everywhere; `dataclass(frozen=True)` for domain values; Pydantic only at the edges (schemas, settings); `async` for I/O; ruff format.
- **Errors:** RFC 9457 problem+json with a stable `code`.
- **Logging:** structlog JSON with `request_id`, `run_id`, `dropoff_id`.
- **TypeScript:** strict mode; generated API types (`npm run gen:api`); TanStack Query hooks per feature; Bangla strings in `i18n/bn.json` for every new message.

## Journal protocol

`journal.md` feeds our 6-page IEEE paper, so keep it accurate.

- When a member asks you to "update the journal" (normally at the 21:00 gate), follow the rules at the top of `journal.md`: append only, one block per member per day, facts only from their notes, `git log` and result files.
- **Never invent or estimate numbers.** No source → `TBD (source?)`.
- Record decisions (`D-0xx`), experiment runs (`E<n>-r<k>`), problems and fixes (`I-0xx`), and AI-tool use. Tag paper-relevant lines `[paper]`.
- After finishing a task in a session, offer a short journal note for the member to approve.

## Don'ts

- No floats for money or kg. No LLM in decision paths. No PII in ledger, prompts or logs.
- No hard-coded thresholds, secrets or URLs.
- No framework imports in `domain` or `application`.
- No squash merges, force pushes or rewritten history.
- No large files in git (images, model weights): use the model manifest and storage.
