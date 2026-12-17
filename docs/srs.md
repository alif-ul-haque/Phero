# Phero: Software Requirements Specification (SRS)

| | |
|---|---|
| Product | **Phero (ফেরো)**: an AI agent network that turns neighbourhood shops into plastic-collection points that brands pay for |
| Team | MIST_Dreamers: Alif Ul Haque (team lead), Md. Ariful Islam, Md. Ragib Hossain Rifat, Md. Tamim Hossain |
| Event | Aethermind 2026 National Innovation Challenge, build phase |
| Version | 1.0, 12 Dec 2026 (baseline for the 5-day build, 13–17 Dec 2026) |
| Structure | Follows ISO/IEC/IEEE 29148:2018 (successor to IEEE 830) |
| Companion files | [`buildplan.md`](buildplan.md) (how we build it), [`../journal.md`](../journal.md) (what happened), [`../CLAUDE.md`](../CLAUDE.md) (rules for AI coding help) |

> **How to read this:** every requirement has an ID (`FR-…`, `NFR-…`, `AI-…`, `BR-…`), a priority (P0 must, P1 should, P2 could) and a test you can run. The build plan, tests, commits and the journal refer to these IDs. If a requirement changes, edit it here, add a line to the change log (§12) and a decision to the journal.

## Contents

1. [Introduction](#1-introduction)
2. [Overall description](#2-overall-description)
3. [External interface requirements](#3-external-interface-requirements)
4. [Functional requirements](#4-functional-requirements)
5. [Non-functional requirements](#5-non-functional-requirements)
6. [AI/ML requirements](#6-aiml-requirements)
7. [Business rules](#7-business-rules)
8. [Use cases](#8-use-cases)
9. [Verification and acceptance tests](#9-verification-and-acceptance-tests)
10. [Traceability matrix](#10-traceability-matrix)
11. [Appendices](#11-appendices)
12. [Change log](#12-change-log)

---

## 1. Introduction

### 1.1 Purpose

This SRS states **what** Phero must do and **how well**, for the build window (13–17 Dec 2026, hardening 18–20 Dec) and Demo Day (21 Dec 2026). It is the single reference for:

- the design in [`buildplan.md`](buildplan.md),
- the acceptance tests in §9,
- the experiments and claims in our 6-page IEEE conference paper.

Readers: the four team members, mentors and judges who open the repository, and paper reviewers.

### 1.2 Product scope

A waste picker or a household brings plastic to a partner *mudi* shop. The shopkeeper spreads a sample on the **Phero mat**, takes one mat photo and one scale photo, and types the weight. A network of agents then:

1. checks photo quality and detects and counts plastic items by type,
2. recognises the brand on each packet and splits the batch weight across brands,
3. runs integrity checks (duplicate photos, location, daily caps, weight plausibility, anomalies),
4. decides **pay / hold / block / retake** with a deterministic policy (a person reviews every hold),
5. pays the collector (bKash sandbox or a clearly labelled simulated payout) and sends a Bangla SMS,
6. writes every kilogram into a **hash-chained, append-only ledger**,
7. turns the ledger into per-brand EPR progress, an audit-ready report, shareable audit links and a cited Q&A assistant,
8. plans pickup routes and sends each material stream to a recycler or an energy-recovery partner.

**Goals** (proposal objectives):

| ID | Goal |
|---|---|
| G1 | Recognise plastic type, count items and identify the brand on returned packaging from a phone photo. |
| G2 | Pay collectors instantly by mobile money and give each picker a verified income record (Picker Passport). |
| G3 | Build a fraud-resistant chain of custody from drop-off to recycler, with no double counting. |
| G4 | Generate EPR compliance evidence and reports automatically and give brands live, brand-level data. |

**In scope for this build:** flexible plastic (sachets, packets, polythene) and PET/rigid items on the mat; one city area with seeded shops in two Dhaka thanas; up to 30 brands; shop drop-off; payout and SMS; ledger and audit; brand dashboard, report and Q&A; pickup routing (P1); Picker Passport (P1).

**Out of scope:** real money movement at scale; hard-plastic sorting lines; plastic-credit registration (the EPR guideline's credit mechanism or Verra); nationwide logistics; IVR or voice for button phones (P2); recycler portal (P2); mobile-data rewards (needs a telco deal); NID or KYC.

### 1.3 Definitions and acronyms

| Term | Meaning |
|---|---|
| EPR | Extended Producer Responsibility. Under the 2026 guideline, producers, brand owners and importers must collect and recycle a share of the plastic they place on the market. |
| PRO | Producer Responsibility Organisation: manages EPR compliance for several brands. |
| DoE | Department of Environment, Bangladesh. |
| EPR category | One of the guideline's five categories: rigid, flexible, EPS (styrofoam), non-banned single-use, other (for example diapers, sanitary products, cigarette filters). Targets apply to each category separately. |
| Mudi dokan / shop | Neighbourhood grocery shop: the drop-off point. |
| Collector | A waste picker (*tokai*) or a household returning plastic. Collectors do not log in. |
| Phero mat | A2 printed mat with 4 corner markers and a 10 cm scale bar, used for the sample photo. |
| Drop-off | One collector's batch at one shop: photos, typed weight, decision, payout. |
| Full-batch mode | Every item of the drop-off lies on the mat (small batches). Otherwise the mat shows a sample. |
| Brand share | The part of a drop-off's weight assigned to a brand (§7, BR-13). |
| Unattributed | Weight whose brand is unknown. It is reported as such and never assigned to a brand. |
| Ledger | Append-only table where each entry stores the hash of the previous entry (hash chain). |
| pHash | Perceptual hash: similar images have hashes that differ in few bits (Hamming distance). |
| HITL | Human in the loop: the agent graph pauses until an admin decides. |
| RAG | Retrieval-augmented generation: the LLM answers from retrieved guideline clauses. |
| Agent | An autonomous component with a goal, tools and a decision policy. Most Phero agents are models plus rules; only the EPR assistant uses an LLM. |
| Graph / thread | A LangGraph state machine; one thread per drop-off (`thread_id = dropoff_id`). |
| SSE | Server-Sent Events: the server streams agent progress to the shop app. |
| P0 / P1 / P2 | Must / should / could for this build. |
| pp | Percentage points. |
| EoL | End of life: recycling, energy recovery or other legal destination. |

### 1.4 References

| ID | Reference |
|---|---|
| R1 | *Extended Producer Responsibility Guidelines for Plastic Waste Management, 2026*, S.R.O. No. 293-Act/2026, Bangladesh Gazette, 13 Aug 2026 (Bangla). English summaries: UL Solutions, Food Packaging Forum, Enviliance, The Financial Express. |
| R2 | Phero Project Proposal, 3 Dec 2026: [`Phero_Project_Proposal.pdf`](Phero_Project_Proposal.pdf) |
| R3 | Phero Decision and Full Build Plan, 3 Dec 2026: [`Phero_Build_Plan.pdf`](Phero_Build_Plan.pdf). Its 10-day schedule is replaced by [`buildplan.md`](buildplan.md); its dataset protocol and interview guide still apply. |
| R4 | Aethermind 2026 Official Rulebook (BUCC). |
| R5 | Round-1 mockup: `mockup/` and <https://phero-rho.vercel.app> |
| R6 | ISO/IEC/IEEE 29148:2018, *Requirements engineering*. |
| R7 | RFC 9457, *Problem Details for HTTP APIs*. |
| R8 | Datasets: PlasticVision-BD, CoxPWD 2025, UGV-NBWASTE, BWISD, BDWaste, TACO, Phero-Sachet-BD (ours). |

### 1.5 Overview

§2 describes the product and its environment. §3–§7 hold the requirements. §8 gives use cases. §9 says how each requirement is verified, and §10 traces goals to requirements, components, owners and tests.

---

## 2. Overall description

### 2.1 Product perspective

Phero is a new system. It keeps the Round-1 React frontend and replaces its in-browser data store with a real backend, agents, models and a ledger.

```mermaid
flowchart LR
    collector(["Collector<br/>picker or household"])
    shop(["Shopkeeper<br/>shop app on Android"])
    brand(["Brand / PRO user"])
    admin(["Phero admin"])
    auditor(["Auditor or DoE<br/>via share link"])
    recycler(["Recycler or<br/>energy recovery"])
    phero[["Phero<br/>agents + models + ledger"]]
    bkash[("bKash<br/>sandbox")]
    sms[("SMS gateway<br/>Twilio or local")]
    llm[("LLM API<br/>Gemini Flash")]
    osm[("OpenStreetMap<br/>tiles")]

    collector -->|"brings plastic"| shop
    shop -->|"photos, weight, phone, GPS"| phero
    phero -->|"payout request"| bkash
    bkash -->|"money"| collector
    phero -->|"Bangla SMS"| sms
    sms --> collector
    brand -->|"dashboard, report, questions"| phero
    admin -->|"approvals, reviews, pickups"| phero
    auditor -->|"read-only audit"| phero
    phero -->|"report prose and Q&A only"| llm
    phero -->|"map tiles"| osm
    phero -->|"route, custody record"| recycler
```

### 2.2 Product functions

| ID | Function | Main requirements |
|---|---|---|
| F1 | Identity and access | FR-AUTH |
| F2 | Shop network: register and approve shops, register collectors | FR-SHOP |
| F3 | Drop-off capture | FR-DROP |
| F4 | Verification: photo quality, detection, counting | FR-VER |
| F5 | Brand attribution | FR-BRD |
| F6 | Integrity and fraud checks | FR-INT |
| F7 | Decision and human review | FR-DEC |
| F8 | Payout and notification | FR-PAY |
| F9 | Ledger and audit | FR-LED |
| F10 | EPR progress and reports | FR-EPR |
| F11 | EPR assistant (Q&A) | FR-QA |
| F12 | Pickup and end-of-life routing | FR-PICK |
| F13 | Picker Passport | FR-PASS |
| F14 | Operations: health, telemetry, demo reset, offline mode | FR-OPS |

### 2.3 User classes

| User class | Who | Device and language | Access | Frequency |
|---|---|---|---|---|
| Collector | Waste pickers and households | Any phone (button phones included) for SMS; Bangla; low literacy | No login. Registered by the shop with a phone number. | Daily (pickers), occasional (households) |
| Shopkeeper | Mudi shop owner or helper | Low- to mid-range Android, Chrome; Bangla first | Phone + OTP; own shop only | Many drop-offs a day |
| Brand / PRO user | Sustainability or compliance staff | Desktop browser; English | Email + password; own company only | Weekly; monthly report |
| Admin | Phero operations team | Desktop or laptop | Email + password; everything | Daily |
| Auditor / DoE | External verifier | Any browser | Time-limited share link, read-only | On demand |
| Recycler / energy recovery | Destination partner | n/a in this build | None; appears in routing and custody records | Per pickup |

### 2.4 Operating environment

| Part | Environment |
|---|---|
| Shop app | Installable PWA in Chrome on Android 9 or newer, 2 GB RAM class phones, 3G/4G. Rear camera with autofocus, GPS. |
| Brand, admin and auditor consoles | Current Chrome, Edge or Firefox on desktop. |
| Server | Linux VPS, 2 vCPU, 4 GB RAM, Docker. No GPU at runtime. |
| Offline demo | One laptop running the full stack with Docker Compose and no internet. |
| Shop hardware | Digital scale with a visible display, A2 Phero mat, 50 L bin. |
| Training | Kaggle or Colab free GPUs (training only, never at runtime). |

### 2.5 Design and implementation constraints

| ID | Constraint |
|---|---|
| C-01 | **Rulebook.** No backend, database or AI code before 11 Dec 2026 12:00 PM. Commits on at least 8 of the 10 build days (11–20 Dec), each coder pushing from their own GitHub account; no bulk upload. MIT licence. Every AI tool, external API, dataset and library listed in the README. Fully AI-generated images or video labelled. The core must not be a basic AI wrapper. |
| C-02 | Team of 4; 5 build days (13–17 Dec) plus 3 hardening days; free or low-cost infrastructure. |
| C-03 | CPU-only inference at runtime (ONNX Runtime). |
| C-04 | Bangla first for the shop app and SMS; brand and admin consoles may be English only. |
| C-05 | The LLM is used only for language tasks (EPR Q&A, report prose). Money, counts, weights and decisions come from our own models and deterministic rules. |
| C-06 | No NID and no faces stored. Phone numbers only. No personal data in prompts to external LLMs. |
| C-07 | Clean architecture with the dependency rule enforced in CI (build plan §3). |
| C-08 | Stack: React + TypeScript (the existing mockup), FastAPI on Python 3.12, LangGraph, PostgreSQL 16 with pgvector, MinIO, Docker Compose. |

### 2.6 Assumptions and dependencies

| ID | Assumption or dependency | If it fails |
|---|---|---|
| A-01 | Phero-Sachet-BD has at least 40 labelled crops per brand for at least 15 brands by the end of Day 2 (target: 60 crops × 30 brands, 300 mat scenes). | Reduce to the top brands with enough data; rely more on OCR fallback and the "unknown" bucket (risk R1 in the build plan). |
| A-02 | Public datasets are downloadable and their licences allow research use (most Mendeley sets are CC BY 4.0). Each licence is checked and credited. | Drop that dataset from the merge. |
| A-03 | bKash sandbox credentials may not arrive in time. | Simulated payout, labelled on screen (FR-PAY-06). |
| A-04 | A Twilio trial sends only to verified numbers. Demo phones are verified in advance. | On-screen SMS log, or a local gateway. |
| A-05 | Kaggle or Colab free GPU time is available for training. | Smaller model (YOLO26n), fewer epochs. |
| A-06 | The Gemini API free tier is available. | Local model (Ollama) or cached answers; deterministic fallback. |
| A-07 | The guideline text can be transcribed clause by clause (Bangla gazette plus English summaries). | Hand-type the key clauses. |
| A-08 | Shop scales are readable. The typed weight is the payment basis; the scale photo is a cross-check. | Scale check shows "not verified". |

### 2.7 Prioritisation

- **P0 (must):** needed for the Demo Day loop: drop-off → verify → attribute → integrity → decision (with review) → payout + SMS → ledger → brand dashboard → EPR report and audit link. Includes deployment, the offline demo and tests for these flows.
- **P1 (should):** started only after milestone M2 (end of Day 4) is green, except where the build plan schedules it earlier as low-risk.
- **P2 (could):** only after M3 (end of Day 5).

---

## 3. External interface requirements

### 3.1 User interfaces

The screens already exist in the mockup (`mockup/src/pages/`); this build connects them to the API.

| ID | Requirement | Pri |
|---|---|---|
| UI-01 | Shop app routes `/shop`, `/shop/new`, `/shop/dropoffs/:id`, `/shop/collectors`, `/shop/earnings` work against the API with the same layout as the mockup. | P0 |
| UI-02 | Brand routes `/brand`, `/brand/report`, `/brand/share`; admin routes `/admin`, `/admin/shops`, `/admin/review`, `/admin/pickups`, `/admin/brands`, `/admin/ledger`; public `/verify/:token`. | P0 |
| UI-03 | The shop app and SMS default to Bangla with Bangla digits; a বাংলা / English switch is always visible. | P0 |
| UI-04 | Every outcome (paid, held, blocked, retake) shows its reason in plain words in the user's language, plus an icon. Colour is never the only signal. | P0 |
| UI-05 | The processing screen shows each agent step live as it finishes. | P0 |
| UI-06 | The results screen draws the detected boxes on the mat photo and shows brand chips with shares and kg. | P0 |
| UI-07 | Brand dashboard shows all five EPR categories (the mockup shows three). | P0 |
| UI-08 | EPR assistant chat shows clause citations as links and marks answers that came from the deterministic fallback. | P1 |
| UI-09 | Tap targets at least 44 × 44 px; text contrast WCAG 2.1 AA. | P1 |
| UI-10 | A visible "Simulated" badge appears wherever a payout or SMS was simulated. | P0 |

### 3.2 Hardware interfaces

| ID | Requirement |
|---|---|
| HW-01 | Phone camera: the app uses the rear camera through `<input type="file" accept="image/*" capture="environment">`. |
| HW-02 | GPS: the app reads the location once per drop-off. If permission is denied, it records "missing". |
| HW-03 | Scale: any digital scale whose display is readable in a photo. |
| HW-04 | Mat: A2 print with 4 corner markers (ArUco recommended) and a 10 cm scale bar, used to rectify the photo and mask the mat background. |

### 3.3 Software interfaces

| System | Purpose | Interface | Fallback |
|---|---|---|---|
| bKash (sandbox) | Collector payout | HTTPS REST, token auth | `SimulatedPayout` adapter |
| Twilio, or a Bangladeshi SMS gateway | Bangla SMS and OTP | HTTPS REST | `ConsoleSms` adapter (on-screen log) |
| Google Gemini API (a Flash model) | EPR Q&A and report prose | HTTPS, JSON-schema output | Ollama local model, then cached answers, then a deterministic template |
| PostgreSQL 16 + pgvector | Data, ledger, vectors, LangGraph checkpoints | SQL | n/a |
| MinIO (S3 API) | Photos | S3 API, presigned URLs | Local disk adapter |
| OpenStreetMap tiles | Maps in the consoles | HTTPS | Map hidden; tables still work |
| Kaggle / Colab | Model training only | Notebooks | Teammate laptop |

### 3.4 Communication interfaces

- HTTPS only (TLS 1.2+); REST + JSON under `/api/v1`; errors as `application/problem+json` (RFC 9457).
- Server-Sent Events for drop-off progress. The browser client sends the bearer token (fetch-based SSE, because the native `EventSource` cannot send headers).
- Presigned photo URLs that expire in at most 15 minutes.
- SMS for collectors and OTP.

---

## 4. Functional requirements

Each requirement reads "The system shall …".

### 4.1 FR-AUTH: identity and access (F1)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-AUTH-01 | Let a shopkeeper sign in with a phone number and a 6-digit OTP, valid for 5 minutes, at most 5 attempts. | P0 | Correct code issues a token; the 6th attempt is rejected; an expired code is rejected. |
| FR-AUTH-02 | Let brand/PRO and admin users sign in with email and password (argon2 hash). | P0 | Wrong password returns 401; passwords never appear in logs or the DB in clear text. |
| FR-AUTH-03 | Issue JWT access tokens (60 min) carrying role and scope (`shop_id` or `company_id`). | P0 | Decoded token shows role and scope; an expired token returns 401. |
| FR-AUTH-04 | Enforce role and scope on every endpoint. A brand user sees only their own company's data. | P0 | Automated test: brand A asking for brand B's data gets 404. |
| FR-AUTH-05 | In demo mode, show OTP codes on screen as a simulated SMS and say so. | P0 | The mockup's on-screen SMS behaviour is kept when `SMS_PROVIDER=console`. |

### 4.2 FR-SHOP: shop network (F2)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-SHOP-01 | Let anyone apply to register a shop (name, owner, phone, thana, address, GPS). New shops start as `pending`. | P0 | Application appears in the admin queue. |
| FR-SHOP-02 | Let an admin approve or reject a shop. Only approved shops can record drop-offs. | P0 | A pending shop's drop-off request returns 403. |
| FR-SHOP-03 | Let a shopkeeper register a collector at the first drop-off: phone, name, bKash number, reward type, consent. | P0 | New collector is selectable immediately; consent time is stored. |
| FR-SHOP-04 | Let a shopkeeper find a collector by phone number, ignoring dashes and spaces. | P0 | "01712-344521" and "01712344521" find the same collector. |
| FR-SHOP-05 | Track each shop's bin fill in kg and % of capacity. | P1 | Bin kg rises with accepted drop-offs and resets after pickup. |

### 4.3 FR-DROP: drop-off capture (F3)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-DROP-01 | Capture collector phone, one mat photo, one scale photo, typed weight (kg, two decimals), reward type, GPS and capture time. | P0 | All fields reach the API and are stored. |
| FR-DROP-02 | Read the photo's EXIF capture time on the phone **before** compressing it (re-encoding strips EXIF), then compress to a long side of at most 1600 px (JPEG). | P0 | Uploaded files are 1600 px or smaller; `exif_taken_at` is sent when present. |
| FR-DROP-03 | Send a client-generated idempotency key with each submission. A repeated key returns the original drop-off. | P0 | Submitting twice creates one drop-off and at most one payout (AT-07). |
| FR-DROP-04 | Validate file type (JPEG, PNG, WebP), size (at most 8 MB each) and typed weight (0.05–50 kg). | P0 | Invalid input returns 422 with a problem+json body. |
| FR-DROP-05 | Store the photos in object storage with their SHA-256 and return `202 Accepted` with the drop-off id within 2 s. | P0 | p95 of the 202 response is 2 s or less on the VPS. |
| FR-DROP-06 | Stream agent progress to the shop app over SSE, falling back to polling. | P0 | Steps appear one by one; the final decision arrives without a page reload. |
| FR-DROP-07 | When a retake is requested, let the shop submit a new mat photo for the same drop-off, at most twice. | P0 | AT-06. |

### 4.4 FR-VER: verification (F4)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-VER-01 | Run a quality gate (blur, darkness, mat not found, too few items) and request a retake when it fails. | P0 | A blurred photo triggers a retake with a reason (AT-06). |
| FR-VER-02 | Detect and count items on the mat in 6 classes: `sachet_packet`, `polythene_film`, `pet_bottle`, `cup_container`, `straw_cutlery`, `other_hard`, each with a box and confidence. | P0 | Boxes are returned and drawn; counts per class are stored. |
| FR-VER-03 | Map each class to an EPR category (Appendix B). | P0 | Category totals add up to the drop-off's weight. |
| FR-VER-04 | Store raw detections with the model version that produced them. | P0 | Every detection row has a model version. |
| FR-VER-05 | Read the scale display from the scale photo and compare it with the typed weight (±5%). A mismatch holds the drop-off; an unreadable display shows "not verified" and never blocks payment. | P1 | Planted mismatches are held; unreadable photos are not. |

### 4.5 FR-BRD: brand attribution (F5)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-BRD-01 | Classify each packet or bottle crop into one of the supported brands or "other". | P0 | Brand chips appear with confidences. |
| FR-BRD-02 | When calibrated confidence is below 0.70, try OCR plus a fuzzy match against the brand lexicon. If still unsure, mark the item "unknown". | P0 (threshold and unknown), P1 (OCR) | Low-confidence crops never get a brand without a second source. |
| FR-BRD-03 | Split the batch weight across brands with BR-13 (unit-weight-corrected shares). Unknown items go to an "unattributed" bucket that is never assigned to a brand. | P0 | Shares add up to 100%; the unattributed kg is shown separately. |
| FR-BRD-04 | Store items, share % and kg per brand and per EPR category for each drop-off. | P0 | Brand progress sums equal the sum of stored shares. |

### 4.6 FR-INT: integrity and fraud (F6)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-INT-01 | Block exact duplicate photos (same SHA-256). | P0 | AT-02. |
| FR-INT-02 | Detect near-duplicates with a perceptual hash computed on the mat-masked image. Distance ≤ `PHASH_BLOCK_MAX` blocks; ≤ `PHASH_HOLD_MAX` holds. | P0 | AT-03; thresholds tuned on the planted set (experiment E4). |
| FR-INT-03 | Hold when GPS is more than 100 m from the shop. Missing GPS is a warning, not a hold. | P0 | Planted far-GPS cases are held. |
| FR-INT-04 | Hold when the collector's verified kg today plus this drop-off exceeds the daily cap (15 kg). | P0 | AT-04. |
| FR-INT-05 | In full-batch mode, hold when typed kg divided by expected kg (Σ items × unit weight) is outside 0.6–1.8. | P0 | AT-04. |
| FR-INT-06 | Hold on velocity limits: more than 5 drop-offs per collector per day, or more than 20 per shop per hour. | P1 | Burst test is held. |
| FR-INT-07 | Hold when the EXIF capture time differs from the receive time by more than 15 minutes. Missing EXIF is a warning only. | P1 | An old photo is held. |
| FR-INT-08 | Compute an anomaly score with an Isolation Forest on drop-off features. Above 0.70, hold. | P1 | Score is stored for every drop-off. |
| FR-INT-09 | Give every check a reason code, its value and its threshold, visible to admins and auditors. | P0 | Checks list on the drop-off and audit pages matches the stored rows. |

### 4.7 FR-DEC: decision and human review (F7)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-DEC-01 | Decide PAY, HOLD, BLOCK or RETAKE with a deterministic policy over the check results (Appendix A). No LLM takes part. | P0 | Unit tests cover every branch of the policy. |
| FR-DEC-02 | Pause a held drop-off before any payout and wait for an admin decision. | P0 | No payout row exists for a held drop-off. |
| FR-DEC-03 | Show the admin the evidence (photos, boxes, brand shares, checks, GPS, collector history) and let them approve (pay at the typed weight) or reject with a note. | P0 | AT-04, AT-05. |
| FR-DEC-04 | After approval, continue from the paused point without re-running detection. | P0 | Agent steps show no second `detect` step. |
| FR-DEC-05 | Give no payout and no EPR credit for blocked or rejected drop-offs. | P0 | Brand totals exclude them. |

### 4.8 FR-PAY: payout and notification (F8)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-PAY-01 | Pay typed kg × Tk 12 (configurable) to the collector through the payout provider; record a voucher when the collector chose a shop discount. | P0 | Amount matches BR-01. |
| FR-PAY-02 | Make payouts idempotent: at most one payout per drop-off, even with retries. | P0 | AT-07, AT-08. |
| FR-PAY-03 | Accrue shop commission of typed kg × Tk 3 (configurable). | P0 | Earnings page matches the sum of commissions. |
| FR-PAY-04 | Send a Bangla SMS to the collector with kg, amount and income this month. | P0 | SMS text matches the template; arrives on a verified phone. |
| FR-PAY-05 | Retry failed payouts (at most 3 times, with backoff) and show failures to the admin. Never send a duplicate SMS. | P0 | AT-08. |
| FR-PAY-06 | Label simulated payouts and SMS as simulated in the UI and the logs. | P0 | Badge visible (UI-10). |

### 4.9 FR-LED: ledger and audit (F9)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-LED-01 | Append a ledger entry for each accepted, held and blocked drop-off, review decision, payout and pickup custody step. | P0 | Every terminal drop-off has at least one entry. |
| FR-LED-02 | Compute `hash = SHA-256(prev_hash ‖ event_type ‖ canonical JSON payload ‖ sorted photo hashes)`; the first entry uses 64 zeros as `prev_hash`. | P0 | Independent re-computation in a test matches. |
| FR-LED-03 | Make the ledger append-only at database level (trigger plus privileges). | P0 | UPDATE or DELETE by the app role fails. |
| FR-LED-04 | Let anyone verify a range of the chain and get "ok" or the first broken sequence number. | P0 | AT-10. |
| FR-LED-05 | Keep personal data out of ledger payloads: codes and masked phone numbers only. | P0 | Inspection of payloads; erasing a collector does not break the chain. |
| FR-LED-06 | Let a brand create and revoke read-only share links (expiry at most 30 days) that open an audit view of its batches without login: photos, weights, GPS, checks, hashes and custody. | P0 | Revoked link returns 404. |
| FR-LED-07 | Publish the last hash of each day (daily anchor) to a public place. | P2 | Anchor file exists per day. |

### 4.10 FR-EPR: progress and reports (F10)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-EPR-01 | Show the brand's collected kg against target for each of the 5 EPR categories for the EPR year, plus a monthly trend, thana breakdown, SKU table and partner-shop map. | P0 | Numbers equal SQL recomputation from accepted shares. |
| FR-EPR-02 | Apply the guideline targets per category: years 1–2 collect 15% of what was placed on the market and recycle 7.5% of what was collected; years 3–5, 30% and 15%. Targets are configurable. | P0 | Target column matches BR-14. |
| FR-EPR-03 | Count only kg from approved or paid drop-offs. | P0 | Held kg do not move the bar. |
| FR-EPR-04 | Produce an EPR report (PDF and CSV). Every figure comes from SQL over accepted records and carries ledger references. Bangla text renders correctly. | P0 | AT-09. |
| FR-EPR-05 | The report's narrative may be written by the LLM, but only if it passes the number guard and citation guard; otherwise use a deterministic template. | P1 | Guard tests pass; fallback text is marked. |

### 4.11 FR-QA: EPR assistant (F11)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-QA-01 | Answer brand users' questions in Bangla or English about the guideline and their own progress. | P1 | Golden set answered (AT-12). |
| FR-QA-02 | Cite guideline clauses and use only numbers returned by tools. When a guard fails, regenerate (at most twice), then fall back to a deterministic answer. | P1 | 100% of numbers match tool output; citations exist in the retrieved set. |
| FR-QA-03 | Take the tenant scope (`company_id`) from the auth token, never from the model. | P1 | Prompt-injection test cannot read another company's data. |
| FR-QA-04 | Politely refuse out-of-scope questions. | P1 | Off-topic golden questions are refused. |
| FR-QA-05 | Log the question, tools used, citations, guard results and latency. | P1 | `qa_logs` rows exist. |

### 4.12 FR-PICK: pickup and end-of-life routing (F12)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-PICK-01 | Forecast each shop's bin fill (EWMA of daily kg) and mark shops due when they will reach 80% within 24 h. | P1 | Seeded data shows the expected due shops. |
| FR-PICK-02 | Plan a van route for the due shops (capacitated vehicle routing) in 2 s or less for up to 50 shops, with a nearest-neighbour fallback. | P1 | AT-14. |
| FR-PICK-03 | Send each material stream to a destination by acceptance, price and distance (PET and mono film to recyclers, multilayer to energy recovery). | P1 | Route shows a destination per stream. |
| FR-PICK-04 | When a pickup is marked done, add custody entries to the ledger and reset the bin. | P1 | Ledger shows `PICKUP_COLLECTED` and `BATCH_DELIVERED`. |

### 4.13 FR-PASS: Picker Passport (F13)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-PASS-01 | Show a collector's verified kg and income per day for the last 30 or 90 days, the shops used and the first-seen date. | P1 | Matches paid drop-offs. |
| FR-PASS-02 | Share the passport outside the shop only with the collector's recorded consent. | P1 | Without consent, the share action is unavailable. |

### 4.14 FR-OPS: operations (F14)

| ID | Requirement | Pri | Acceptance criterion |
|---|---|---|---|
| FR-OPS-01 | Expose `/healthz` (process alive) and `/readyz` (database, storage and models ready). | P0 | `/readyz` fails until models are loaded. |
| FR-OPS-02 | Store every agent run and step with timings and outcome. | P0 | `agent_runs` and `agent_steps` filled for each drop-off. |
| FR-OPS-03 | Restore the seeded demo snapshot in 30 s or less. | P0 | Timed restore. |
| FR-OPS-04 | Run the whole system on one laptop without internet (simulated payout and SMS, local or cached LLM). | P0 | AT-13. |
| FR-OPS-05 | Show active model versions to admins. | P1 | `/api/v1/meta/models` lists name, version, sha256. |

---

## 5. Non-functional requirements

| ID | Category | Requirement | Pri | How measured |
|---|---|---|---|---|
| NFR-PERF-01 | Performance | Photo upload to decision: median ≤ 10 s, p95 ≤ 20 s on the 2 vCPU server. | P0 | 20 timed runs (E5) |
| NFR-PERF-02 | Performance | Photo to payout confirmation ≤ 60 s. | P0 | Same runs |
| NFR-PERF-03 | Performance | Dashboard API p95 ≤ 500 ms with at least 5,000 seeded drop-offs. | P1 | Load test |
| NFR-PERF-04 | Performance | EPR Q&A p95 ≤ 10 s online. | P1 | Golden-set run |
| NFR-PERF-05 | Performance | Shop app first load ≤ 3 s on a mid-range phone over 4G. | P1 | Lighthouse mobile |
| NFR-SCAL-01 | Scalability | 5 concurrent drop-offs without errors; stateless API so it can scale out for a 300-shop pilot. | P0 | Load test |
| NFR-REL-01 | Reliability | No double payout and no double EPR credit under retries, refreshes or network loss. | P0 | AT-07, AT-08 |
| NFR-REL-02 | Reliability | A failure of the LLM, SMS or payout provider never loses a drop-off; it degrades to retry or fallback. | P0 | Fault-injection tests |
| NFR-REL-03 | Reliability | Daily database backup with a tested restore. | P0 | Restore drill |
| NFR-REL-04 | Availability | For Demo Day: online stack, offline stack and a recorded backup video. | P0 | Checklist |
| NFR-SEC-01 | Security | HTTPS only, HSTS on the API. | P0 | Inspection |
| NFR-SEC-02 | Security | Secrets only in environment variables or CI secrets; secret scanning in CI. | P0 | gitleaks job |
| NFR-SEC-03 | Security | Rate limits: OTP 3/min per phone, login 10/min per IP, uploads 30/min per shop. | P0 | API tests |
| NFR-SEC-04 | Security | Every input validated; uploaded images re-encoded server-side (strips metadata, defeats decompression bombs). | P0 | Tests |
| NFR-SEC-05 | Security | Least-privilege database roles; the app role cannot UPDATE or DELETE ledger rows. | P0 | Test |
| NFR-SEC-06 | Security | Presigned photo URLs expire in ≤ 15 min; share-link tokens stored hashed. | P0 | Inspection |
| NFR-SEC-07 | Security | OWASP ASVS level 1 basics for sessions, access control and input handling. | P1 | Checklist |
| NFR-PRIV-01 | Privacy | Store a phone number and payout record only, never NID. Photos frame the mat, never faces. | P0 | Inspection |
| NFR-PRIV-02 | Privacy | On request, erase or anonymise a collector's personal fields within 7 days; the ledger is unaffected because it holds no personal data. | P1 | Test |
| NFR-PRIV-03 | Privacy | No personal data in prompts to external LLMs; phone numbers masked in logs. | P0 | Log and prompt inspection |
| NFR-PRIV-04 | Privacy | Brand data visible only to that brand; public figures aggregated. | P0 | AT-11 |
| NFR-AUD-01 | Auditability | Every decision is explainable by reason codes, values, thresholds and model versions. | P0 | Audit page |
| NFR-AUD-02 | Integrity | Any edit to a ledger row is detected at the right sequence number (100%). | P0 | AT-10 |
| NFR-USE-01 | Usability | A drop-off takes at most 6 taps after choosing the collector. | P1 | Count in E2E test |
| NFR-USE-02 | Usability | At least 80% of 5 shopkeepers and 5 pickers complete a drop-off unaided. | P1 | Field test (E8) |
| NFR-USE-03 | Usability | Bangla is the default in the shop app and SMS; Bangla digits; icon plus text for every status. | P0 | Inspection |
| NFR-MNT-01 | Maintainability | Clean-architecture dependency rule enforced in CI (import-linter). | P0 | CI job |
| NFR-MNT-02 | Maintainability | Test coverage ≥ 80% for domain and application code, ≥ 60% for the whole backend. | P1 | Coverage report |
| NFR-MNT-03 | Maintainability | Zero lint and type errors on `main` (ruff; TypeScript strict). | P0 | CI |
| NFR-MNT-04 | Maintainability | Every external service sits behind a port with at least one fake or simulated adapter. | P0 | Code review |
| NFR-DEP-01 | Portability | `docker compose up` starts the full stack on Linux, macOS and Windows (WSL2). | P0 | Each member runs it |
| NFR-DEP-02 | Deployability | A push to `main` with green checks deploys to the VPS within 15 minutes. | P0 | CD logs |
| NFR-OBS-01 | Observability | Structured JSON logs with `request_id` and `run_id`; per-node timings stored. | P0 | Inspection |
| NFR-CMP-01 | Compliance | Rulebook constraints (C-01) verifiable from git history and the README. | P0 | Daily check at the 21:00 gate |
| NFR-CMP-02 | Compliance | Dataset licences and attributions listed; Phero-Sachet-BD published under CC BY 4.0 after the event. | P0 | README |

---

## 6. AI/ML requirements

| ID | Requirement | Target | Pri | Evidence |
|---|---|---|---|---|
| AI-01 | Plastic detector accuracy on mat scenes from 2 held-out shops; must beat a detector trained on one dataset only. | mAP@0.5 ≥ 0.75 | P0 | Experiment E1 |
| AI-02 | Brand recognition on crops from held-out shops (supported brands); also report coverage at 95% precision. | Top-1 ≥ 90% | P0 | E2 |
| AI-03 | Calibrated brand confidence. | Expected calibration error reported before and after temperature scaling | P1 | E2 |
| AI-04 | Brand-share error against hand counts (at least 30 bags, target 50). | ≤ 10 pp | P1 | E3 |
| AI-05 | Fraud detection on 40 planted cases, with false holds on 100 normal drop-offs. | ≥ 90% caught, ≤ 5% false holds | P0 | E4 |
| AI-06 | Data splits by session (shop + day), never by image; held-out shops never seen in training. | Leakage test passes | P0 | Unit test on split manifests |
| AI-07 | Every model has a model card (data, metrics, limits); every prediction stores the model version. | 100% | P0 | Inspection |
| AI-08 | LLM faithfulness: every number in reports and answers matches tool or SQL output; citation precision on the golden set. | 100% numbers; ≥ 90% citation precision | P1 | E6 |
| AI-09 | All runtime models run on CPU through ONNX Runtime within NFR-PERF-01. | Yes | P0 | E5 |
| AI-10 | Never guess a brand: unknown and unattributed weight is visible to brands and PROs. | Yes | P0 | Dashboard |
| AI-11 | Admin review decisions are logged so they can be used for retraining. | Yes | P1 | `reviews` table |

---

## 7. Business rules

Values live in configuration (environment variables) so they can change without code changes.

| ID | Rule | Default | Config key |
|---|---|---|---|
| BR-01 | Collector payout per kg (typed weight), rounded half-up to the nearest whole taka (2.8 kg → Tk 34, as in the mockup). | Tk 12 | `PAYOUT_TK_PER_KG` |
| BR-02 | Shop commission per kg. | Tk 3 | `COMMISSION_TK_PER_KG` |
| BR-03 | Daily cap per collector (verified kg). | 15 kg | `DAILY_CAP_KG` |
| BR-04 | Maximum GPS distance from the shop. | 100 m | `GPS_RADIUS_M` |
| BR-05 | Scale photo against typed weight tolerance. | ±5% | `SCALE_TOLERANCE` |
| BR-06 | Weight plausibility ratio in full-batch mode (typed ≤ 1.5 kg, or "all items on mat" ticked). | 0.6–1.8 | `PLAUSIBILITY_MIN`, `PLAUSIBILITY_MAX` |
| BR-07 | Perceptual-hash thresholds (Hamming distance of 64 bits): block at or below, hold at or below. Tuned on Day 3. | 6 / 12 | `PHASH_BLOCK_MAX`, `PHASH_HOLD_MAX` |
| BR-08 | Anomaly score that triggers a hold. | 0.70 | `ANOMALY_HOLD` |
| BR-09 | Maximum retakes; after that the drop-off is held for a person. | 2 | `MAX_RETAKES` |
| BR-10 | Calibrated brand confidence needed to accept the classifier's brand. | 0.70 | `BRAND_CONF_MIN` |
| BR-11 | Held, blocked or rejected drop-offs: no payout, no EPR credit. | n/a | n/a |
| BR-12 | The typed weight is the basis for payment and credit; the scale photo is a cross-check only. | n/a | n/a |
| BR-13 | Brand weight split: $kg_b = W \cdot \dfrac{n_b\, g_b}{\sum_k n_k\, g_k}$, where $W$ is the typed weight, $n_b$ the items of brand $b$ on the mat and $g_b$ its SKU unit weight. Unknown items form the unattributed share. | n/a | n/a |
| BR-14 | EPR targets per category: years 1–2 collect 15% of placed-on-market and recycle 7.5% of collected; years 3–5, 30% and 15%. | 15 / 7.5 | `epr_obligations` table |
| BR-15 | The recycling share is measured against collected kg, not placed-on-market. | n/a | n/a |
| BR-16 | Waste collected by city authorities never counts towards a brand's targets; Phero only ingests shop drop-offs. | n/a | n/a |
| BR-17 | The EPR year starts on the brand's listing date; demo default 13 Aug 2026. | 2026-08-13 | `EPR_YEAR_START` |
| BR-18 | One payout per drop-off. | n/a | unique key |
| BR-19 | Share links expire in at most 30 days and can be revoked. | 30 days | `SHARE_LINK_MAX_DAYS` |
| BR-20 | Velocity limits. | 5 per collector per day; 20 per shop per hour | `VELOCITY_COLLECTOR_DAY`, `VELOCITY_SHOP_HOUR` |
| BR-21 | Missing GPS or missing EXIF time is a warning, never a hold on its own. | n/a | n/a |

---

## 8. Use cases

```mermaid
flowchart LR
    shop(["Shopkeeper"])
    collector(["Collector"])
    admin(["Admin"])
    brand(["Brand / PRO"])
    auditor(["Auditor"])
    subgraph phero["Phero"]
        uc1(["UC-01 Record a drop-off"])
        uc2(["UC-02 Review a held drop-off"])
        uc3(["UC-03 Track EPR progress and download the report"])
        uc4(["UC-04 Ask the EPR assistant"])
        uc5(["UC-05 Share an audit link and verify"])
        uc6(["UC-06 Plan and complete pickups"])
        uc7(["UC-07 Register and approve a shop"])
        uc8(["UC-08 View the Picker Passport"])
    end
    shop --> uc1
    collector -.->|"paid by bKash, gets SMS"| uc1
    admin --> uc2
    brand --> uc3
    brand --> uc4
    brand --> uc5
    auditor --> uc5
    admin --> uc6
    shop --> uc7
    admin --> uc7
    shop --> uc8
    collector -.-> uc8
```

### UC-01 Record a drop-off (P0)

| | |
|---|---|
| Actors | Shopkeeper (primary), collector (receives payout and SMS) |
| Preconditions | Shop approved; shopkeeper signed in; models loaded. |
| Trigger | A collector brings plastic to the shop. |
| Main flow | 1. Shopkeeper enters the collector's phone; the app finds the collector (or registers them, A5). 2. Shopkeeper spreads the items (or a sample) on the mat and takes the mat photo. 3. Takes the scale photo and types the weight. 4. Chooses the reward and taps **Check and pay**. 5. The app uploads; the API answers 202 and the processing screen streams agent steps. 6. Agents pass all checks and decide PAY. 7. The collector receives the payout and a Bangla SMS; the shop sees boxes, brand chips, kg, Tk and the ledger entry. |
| Postconditions | Drop-off `paid`; brand shares stored; ledger entries `DROPOFF_ACCEPTED` and `PAYOUT_SENT`; bin kg increased; brand progress updated. |
| A1 Retake | Quality gate fails: the app asks for a new mat photo (at most 2), then continues at step 5. After 2 failed retakes the drop-off is held. |
| A2 Duplicate | Exact or near-duplicate photo: `blocked`, reason shown, no payout, `DROPOFF_BLOCKED` in the ledger. |
| A3 Hold | Any soft flag: `held`, the shop sees "waiting for review", UC-02 starts. |
| A4 Payout failure | Provider error: `payout_failed`, automatic retries; the admin sees it; no duplicate SMS. |
| A5 New collector | Phone not found: the shop registers the collector (name, bKash number, reward, consent) without leaving the flow. |
| A6 Lost network | The app resubmits with the same idempotency key; the API returns the existing drop-off. |

### UC-02 Review a held drop-off (P0)

Main flow: the admin opens the review queue, sees photos with boxes, brand shares, every check with value and threshold, GPS and the collector's recent history, then approves or rejects with a note. Approve resumes the paused agent graph: accept, pay, ledger, SMS. Reject closes it with `REVIEW_DECIDED` in the ledger and no payout.

### UC-03 Track EPR progress and download the report (P0)

Main flow: the brand user signs in, sees kg against target for the five categories, the monthly trend, thanas, SKUs and the shop map, then downloads the PDF or CSV report. Every figure links to ledger references. Alternate: no data yet, so the dashboard shows an empty state that explains how kg will appear.

### UC-04 Ask the EPR assistant (P1)

Main flow: the brand user asks, for example, "Do city-corporation collections count?" or "Are we on track for flexible plastic?". The assistant fetches the company's progress and the relevant clauses, drafts an answer, checks every number and citation, and replies with clause links. Alternates: a guard fails twice, so a deterministic answer is returned and marked; an off-topic question gets a polite refusal.

### UC-05 Share an audit link and verify (P0)

Main flow: the brand creates a link with an expiry, the auditor opens it without login, browses batches (photos, weights, GPS, checks, hashes, custody) and runs ledger verification on a range. Alternate: the link is revoked or expired, so the page says so.

### UC-06 Plan and complete pickups (P1)

Main flow: the admin sees bin fill and forecasts, plans a route for the due shops, sees destinations per material stream and marks stops done. The ledger records custody and delivery; bins reset.

### UC-07 Register and approve a shop (P0)

Main flow: a shopkeeper applies with shop details and verifies their phone by OTP; the admin approves; the shop can now record drop-offs. Alternate: rejected, with a reason shown.

### UC-08 View the Picker Passport (P1)

Main flow: the shopkeeper opens a collector's passport: verified kg and income for each of the last 30 or 90 days, shops used, first-seen date. Sharing outside the shop requires the collector's recorded consent.

---

## 9. Verification and acceptance tests

### 9.1 Verification method per group

| Requirement group | Method | Artefact | Owner |
|---|---|---|---|
| FR-AUTH, FR-SHOP | Automated API tests | `backend/tests/api/` | Arif |
| FR-DROP, UI | E2E (Playwright) plus API tests | `frontend/e2e/`, `backend/tests/api/` | Ragib, Alif |
| FR-VER, FR-BRD, AI-01…04 | ML evaluation scripts on held-out data | `ml/eval/`, `ml/reports/` | Tamim |
| FR-INT, FR-DEC, AI-05 | Unit tests per rule and policy branch; planted-case evaluation | `backend/tests/unit/`, `ml/eval/eval_fraud.py` | Tamim |
| FR-PAY | Adapter tests with fakes; fault injection | `backend/tests/integration/` | Arif |
| FR-LED, NFR-AUD | Unit tests (hash recomputation); tamper test | `backend/tests/` | Arif |
| FR-EPR | SQL recomputation test; PDF inspection | `backend/tests/` | Arif |
| FR-QA, AI-08 | Golden question set with expected citations | `ml/eval/epr_golden.jsonl` | Tamim |
| FR-PICK | Solver tests on seeded shops; timing | `backend/tests/` | Arif |
| FR-OPS, NFR-DEP | Demo drills (restore, Wi-Fi off) | Checklist in build plan §16 | Ragib |
| NFR-PERF, NFR-SCAL | Load and latency test | `infra/load/` | Ragib |
| NFR-SEC, NFR-PRIV | CI scanners, tests, inspection | CI jobs, checklist | Ragib |
| NFR-USE | Field test with 5 shopkeepers and 5 pickers | Journal field notes | Alif |

### 9.2 Acceptance tests (Given / When / Then)

| ID | Scenario | Expected result | Covers |
|---|---|---|---|
| AT-01 | Given an approved shop and a registered collector, when the shop submits a clean mat photo, a scale photo and a plausible weight, | then the drop-off is `paid` within the latency target, the SMS arrives, ledger verification is ok and the brand dashboard rises by the attributed kg. | UC-01, FR-DROP, FR-VER, FR-BRD, FR-PAY, FR-LED, FR-EPR |
| AT-02 | Given a paid drop-off, when the same photo file is submitted again, | then the new drop-off is `blocked` with `DUP_EXACT`, with no payout and no credit. | FR-INT-01, FR-DEC-05 |
| AT-03 | Given a paid drop-off, when the same pile is photographed again from a slightly different angle, | then the drop-off is blocked (`DUP_NEAR`) or held (`SIMILAR_PHOTO`) according to the tuned thresholds. | FR-INT-02 |
| AT-04 | When the shop types 25 kg for a small bag, | then the drop-off is `held` (`WEIGHT_IMPLAUSIBLE` and/or `OVER_DAILY_CAP`); after admin approval it is paid exactly once. | FR-INT-04/05, FR-DEC-02/03/04 |
| AT-05 | Given a held drop-off, when the admin rejects it with a note, | then it is `rejected`, nothing is paid and the ledger holds `REVIEW_DECIDED`. | FR-DEC-03/05 |
| AT-06 | When the mat photo is blurred three times in a row, | then two retakes are requested and the third failure holds the drop-off (`RETAKES_EXHAUSTED`). | FR-VER-01, FR-DROP-07, BR-09 |
| AT-07 | When the network drops after upload and the app resubmits with the same idempotency key, | then one drop-off and at most one payout exist. | FR-DROP-03, FR-PAY-02, NFR-REL-01 |
| AT-08 | Given the payout provider fails twice and then succeeds, | then the drop-off ends `paid` with one payout row and one SMS. | FR-PAY-02/05 |
| AT-09 | When the brand downloads the EPR report, | then every figure equals an independent SQL recomputation, ledger references resolve and Bangla text renders. | FR-EPR-04 |
| AT-10 | When a superuser edits one ledger row and verification runs, | then verification reports the first broken sequence number at that row. | FR-LED-03/04, NFR-AUD-02 |
| AT-11 | When brand A requests brand B's progress, drop-offs or report, | then the API returns 404. | FR-AUTH-04, NFR-PRIV-04 |
| AT-12 | When the golden questions are asked, | then every number matches tool output, every citation is a retrieved clause and off-topic questions are refused. | FR-QA, AI-08 |
| AT-13 | With Wi-Fi off on the demo laptop, | then AT-01 passes using simulated payout and SMS and a local or cached LLM. | FR-OPS-04 |
| AT-14 | Given 10 shops of which 2 are due, when the admin plans pickups, | then a route returns in ≤ 2 s and completing it adds custody entries and resets the bins. | FR-PICK |

---

## 10. Traceability matrix

| Goal | Use case | Requirements | Component (build plan) | Owner | Tests and experiments | Day |
|---|---|---|---|---|---|---|
| G1 | UC-01 | FR-VER-01…04, AI-01 | Verifier agent, YOLO26 detector (§4, §5.3) | Tamim | AT-01, E1 | 1–2 |
| G1 | UC-01 | FR-BRD-01…04, AI-02…04 | Brand-attribution agent, classifier, OCR fallback (§5.4) | Tamim | AT-01, E2, E3 | 2–3 |
| G1 | UC-01 | FR-DROP-01…07, UI-01, UI-05, UI-06 | Shop app capture, SSE (§8) | Alif | AT-01, AT-06, AT-07 | 1–3 |
| G2 | UC-01 | FR-PAY-01…06 | Payout and notifier adapters, outbox (§3.7) | Arif | AT-01, AT-07, AT-08 | 3 |
| G2 | UC-08 | FR-PASS-01…02 | Passport endpoint and page | Arif, Alif | Manual + API test | 3 |
| G3 | UC-01, UC-02 | FR-INT-01…09, FR-DEC-01…05, AI-05 | Integrity agent, decision policy, HITL (§4.3) | Tamim | AT-02…06, E4 | 3 |
| G3 | UC-05 | FR-LED-01…07, NFR-AUD-01/02 | Ledger service, audit view (§6.5) | Arif | AT-10 | 2, 4 |
| G3 | UC-06 | FR-PICK-01…04 | Pickup and EoL router (§4.5) | Arif | AT-14 | 4–5 |
| G4 | UC-03 | FR-EPR-01…05 | Progress queries, report builder (§6.6) | Arif | AT-09 | 4 |
| G4 | UC-04 | FR-QA-01…05, AI-08 | EPR assistant graph (§4.4) | Tamim | AT-12, E6 | 4 |
| All | All | FR-OPS, NFR-DEP, NFR-SEC, NFR-PERF | Docker, CI/CD, VPS, offline kit (§9) | Ragib | AT-13, E5 | 0–5 |
| All | UC-01 | NFR-USE-01/02 | Field test | Alif | E8 | 18 Dec |

---

## 11. Appendices

### Appendix A: drop-off lifecycle (normative)

```mermaid
stateDiagram-v2
    [*] --> received: shop submits
    received --> processing: agent graph starts
    processing --> retake_requested: photo fails quality gate, retakes left
    retake_requested --> processing: new mat photo
    processing --> blocked: duplicate photo
    processing --> held: any hold-level flag
    processing --> approved: all checks pass
    held --> approved: admin approves
    held --> rejected: admin rejects
    approved --> paid: payout sent
    approved --> payout_failed: provider error
    payout_failed --> paid: retry succeeds
    blocked --> [*]
    rejected --> [*]
    paid --> [*]
```

**Decision policy** (evaluated in this order, by code, never by an LLM):

1. If any check returns `DUP_EXACT` or `DUP_NEAR` → **BLOCK**.
2. Else if the quality gate failed and retakes used < `MAX_RETAKES` → **RETAKE**.
3. Else if any hold-level code is present (`SIMILAR_PHOTO`, `GPS_FAR`, `OVER_DAILY_CAP`, `WEIGHT_IMPLAUSIBLE`, `SCALE_MISMATCH`, `VELOCITY_COLLECTOR`, `VELOCITY_SHOP`, `EXIF_TIME_SKEW`, `ANOMALY_HIGH`, `RETAKES_EXHAUSTED`, `MODEL_ERROR`, `CHECK_ERROR`) → **HOLD**.
4. Else → **PAY**.

Warning-level codes (`GPS_MISSING`, `EXIF_MISSING`, `SCALE_UNREADABLE`, `UNKNOWN_SHARE_HIGH`) are shown but never change the decision.

**Reason codes** (the frontend maps each to a Bangla and an English message):

| Code | Severity | Raised when |
|---|---|---|
| `QUALITY_BLUR`, `QUALITY_DARK`, `QUALITY_NO_MAT`, `QUALITY_TOO_FEW_ITEMS` | quality (retake) | Quality gate fails (FR-VER-01) |
| `RETAKES_EXHAUSTED` | hold | Quality still failing after `MAX_RETAKES` |
| `DUP_EXACT` | block | Same SHA-256 as an earlier photo |
| `DUP_NEAR` | block | Masked pHash distance ≤ `PHASH_BLOCK_MAX` |
| `SIMILAR_PHOTO` | hold | Masked pHash distance ≤ `PHASH_HOLD_MAX` |
| `GPS_FAR` / `GPS_MISSING` | hold / warn | More than `GPS_RADIUS_M` from the shop / no location |
| `OVER_DAILY_CAP` | hold | Collector's kg today + this drop-off > `DAILY_CAP_KG` |
| `WEIGHT_IMPLAUSIBLE` | hold | Full-batch ratio outside `PLAUSIBILITY_MIN`–`PLAUSIBILITY_MAX` |
| `SCALE_MISMATCH` / `SCALE_UNREADABLE` | hold / warn | Scale photo differs by more than `SCALE_TOLERANCE` / cannot be read |
| `VELOCITY_COLLECTOR`, `VELOCITY_SHOP` | hold | Over the velocity limits (BR-20) |
| `EXIF_TIME_SKEW` / `EXIF_MISSING` | hold / warn | Capture time more than 15 min from receive time / no EXIF time |
| `ANOMALY_HIGH` | hold | Isolation Forest score > `ANOMALY_HOLD` |
| `UNKNOWN_SHARE_HIGH` | warn | More than 60% of items unattributed |
| `MODEL_ERROR`, `CHECK_ERROR` | hold | A model or a check failed to run; a person decides |

**Mapping to the mockup's statuses** (`mockup/src/state/types.ts`): `paid` → paid; `held` → held; `blocked` → rejected with reason `duplicate`; `rejected` → rejected with reason `admin`. `received`, `processing`, `retake_requested`, `approved` and `payout_failed` are new and shown on the processing and admin screens.

### Appendix B: EPR categories and detector label map

| Detector class | Typical items | EPR category |
|---|---|---|
| `sachet_packet` | Shampoo, detergent, snack, noodle, tea and spice packs (mono film or multilayer) | flexible |
| `polythene_film` | Polythene bags and film, non-woven bags | flexible |
| `pet_bottle` | PET bottles | rigid |
| `cup_container` | Cups, tubs, food containers | rigid |
| `straw_cutlery` | Straws, spoons, stirrers | single_use |
| `other_hard` | Caps and other hard plastic | rigid |
| *(not detected in this build)* | Styrofoam / EPS | eps |
| *(out of scope)* | Diapers, sanitary products, cigarette filters | other |

Medicine blister packs and non-plastic items are treated as "reject" and earn no credit. A brand's SKU carries its `pack_type` (mono film, multilayer, PET, other) so the router can send multilayer packs to energy recovery.

### Appendix C: key entities (summary)

Full schema with columns, keys and indexes: build plan §6.

| Entity | Purpose |
|---|---|
| users, otp_challenges | Accounts and sign-in |
| shops, collectors | The collection network |
| companies, brands, skus, epr_obligations | Who is obliged, what they sell, unit weights, targets |
| dropoffs, dropoff_images, detections, dropoff_shares, integrity_checks, reviews | One drop-off and its evidence |
| payouts, outbox | Money and notifications |
| ledger_entries, ledger_anchors | Tamper-evident record |
| destinations, vehicles, pickup_routes, pickups | Logistics and custody |
| share_links | Read-only audit access |
| epr_documents, epr_chunks, qa_logs | Guideline knowledge base and assistant logs |
| agent_runs, agent_steps, model_versions | Telemetry and reproducibility |

### Appendix D: open issues

| ID | Issue | Owner | Decide by |
|---|---|---|---|
| OI-01 | Is Phero-Sachet-BD labelled enough for 30 brands, or do we cut to the top 15–20? | Alif, Tamim | Day 0 kickoff |
| OI-02 | Do we get bKash sandbox credentials? If not, simulated payout with a badge. | Arif | Day 2 |
| OI-03 | SMS route: Twilio trial (verified numbers only) or a local gateway? | Arif | Day 2 |
| OI-04 | Are the printed mat's corner markers ArUco? If not, use contour detection for rectification. | Tamim | Day 1 |
| OI-05 | Exact clause references for the RAG corpus (Bangla gazette numbering). | Alif | Day 3 |
| OI-06 | VPS provider and domain. | Ragib | Day 1 noon |

---

## 12. Change log

| Version | Date | Change | By |
|---|---|---|---|
| 1.0 | 2026-12-12 | Baseline for the 5-day build: 4-person team, five EPR categories, mat-masked pHash, HITL, RAG guards, offline mode. | Tamim (with Claude) |
