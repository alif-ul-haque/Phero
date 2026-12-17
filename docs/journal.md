# Phero: Team Journal

The running record of how we build Phero: what each person did, what we decided and why, what we measured, what broke and how we fixed it. It is the raw material for our **6-page IEEE conference paper**, so it must be accurate, dated and traceable to commits and result files.

Requirements: [`docs/srs.md`](docs/srs.md) · Plan: [`docs/buildplan.md`](docs/buildplan.md) · Rules for Claude in this repo: [`CLAUDE.md`](CLAUDE.md)

## Contents

- [How this journal is updated](#how-this-journal-is-updated)
- [0. Project card](#0-project-card)
- [1. Status board](#1-status-board)
- [2. Metrics tracker](#2-metrics-tracker)
- [3. Paper map](#3-paper-map)
- [4. Decision log](#4-decision-log)
- [5. Experiment log](#5-experiment-log)
- [6. Daily log](#6-daily-log)
- [7. Problems and fixes](#7-problems-and-fixes)
- [8. Field notes](#8-field-notes)
- [9. Artefact index](#9-artefact-index)
- [10. References to cite](#10-references-to-cite)
- [11. AI-use log](#11-ai-use-log)

---

## How this journal is updated

**Who writes:** every member sends raw notes at the 21:00 gate (or any time) to Claude, in chat or Claude Code. Claude turns them into entries. Members may also edit directly; Claude keeps the format.

**Rules Claude follows every time it updates this file**

1. **Append, never rewrite history.** Past entries are not edited or deleted. A correction is a new dated line: `Correction (2026-12-15): E1 mAP was 0.71, not 0.74. Source: …`.
2. **Facts only from sources:** the member's own notes; `git log` (short SHA, author, date, message); result files (`ml/reports/**/metrics.json`, load-test output, CI logs); screenshots. **Never invent or estimate a number.** If a number has no source, write `TBD (source?)` and ask.
3. **One block per member per day** under §6, in this order: *Did · Commits · Numbers · Problems → fixes · Decisions · Paper notes · Next*. Keep each line short; link files and commits.
4. **Update the boards:** gate status (§1.1), commit-day check (§1.2), metrics tracker (§2), and the paper map status (§3) when evidence arrives.
5. **New decision** → §4 with the next `D-0xx` id (context, decision, why, consequences, status).
6. **New experiment or run** → §5: a row in the run log (`E<n>-r<k>`) with config, data version, commit, metrics file, GPU time.
7. **Problem worth remembering** → §7 with the next `I-0xx` id (symptom, root cause, fix, commit, lesson).
8. **Tag paper-relevant lines with `[paper]`** so they are easy to find later.
9. **Privacy:** no phone numbers, NID, faces, full names of pickers or shopkeepers (use codes such as `P-0217`, `S-014`), no secrets, no API keys. Field quotes are anonymous and translated.
10. **Formats:** dates `YYYY-MM-DD` in Asia/Dhaka; kg, Tk, ms; percentages with one decimal; model versions as written in `ml/models/manifest.json`.
11. **New AI tool use** → §11 (and remind the member to update the README's AI-use table, rule §7.1).

**Prompt to use (copy, fill, paste):**

```text
Update journal.md for Day <n> (<date>) following its rules.
My notes (<name>): <what I did, numbers, problems, decisions, next>
Commits: run git log --since="<date> 00:00" --until="<date> 23:59" --format="%h %an %ad %s" --date=iso
Results: read <path to metrics.json or other file> (only if mentioned)
```

**Entry template (per member, per day):**

```markdown
#### <Name>, <role>

- **Did:** …
- **Commits:** `abc1234` feat(…): … · `def5678` test(…): …
- **Numbers:** … (source: path/to/file)
- **Problems → fixes:** … → … (I-0xx)
- **Decisions:** D-0xx …
- **Paper notes:** [paper] …
- **Next:** …
```

---

## 0. Project card

| | |
|---|---|
| Product | Phero (ফেরো, "return it"): AI agent network that turns neighbourhood shops into plastic-collection points that brands pay for under the 2026 EPR guideline |
| Team | MIST_Dreamers: Alif Ul Haque (team lead, frontend, data & field) · Md. Ariful Islam (backend & integrations) · Md. Ragib Hossain Rifat (hosting, Docker, CI/CD, QA) · Md. Tamim Hossain (AI/ML & agentic AI, paper lead) |
| Event | Aethermind 2026 National Innovation Challenge (BUCC), Daily Goods (FMCG) & Retail; SDG 12.5 (also 11.6, 8.5) |
| Repo | `github.com/alif-ul-haque/Phero` · live frontend: phero-rho.vercel.app |
| Schedule | Day 0 Sat 12 Dec · Days 1–5 Sun 13 – Thu 17 Dec · field test Fri 18 · evaluation Sat 19 · freeze Sun 20 18:00 · Demo Day Mon 21 Dec |
| Stack | React 19 + Vite + TS · FastAPI (Python 3.12) · LangGraph · YOLO26 + EfficientNet-B0 (ONNX, CPU) · PostgreSQL 16 + pgvector · MinIO · Docker Compose · VPS + Vercel |
| Paper | 6-page IEEE conference paper (working title in §3) |

---

## 1. Status board

### 1.1 Gates

Status: ⬜ planned · 🟨 in progress · ✅ passed · ❌ missed

| Gate | Planned | Pass condition (short) | Status | Passed on | Evidence |
|---|---|---|---|---|---|
| G0 | 2026-12-12 | CI green, `/healthz` in Compose, all four committed | ⬜ | | |
| G1 | 2026-12-13 | Walking skeleton deployed | ⬜ | | |
| M1 | 2026-12-14 | Real photo → boxes → shares → decision → verified ledger entry | ⬜ | | |
| G3 | 2026-12-15 | Duplicate blocked; hold → approve → paid + SMS | ⬜ | | |
| M2 | 2026-12-16 | Full P0 loop + dashboard + PDF + cited Q&A | ⬜ | | |
| M3 | 2026-12-17 | `v1.0-rc`, E2E green, evaluation filled, Wi-Fi-off drill | ⬜ | | |

### 1.2 Commit-day check (rulebook: commits on ≥ 8 of the 10 build days, each coder from their own account)

✅ committed · ❌ no commit · blank = not yet

| Date | Alif | Arif | Ragib | Tamim | Note |
|---|---|---|---|---|---|
| 2026-12-11 (Fri) | ❌ | ❌ | ❌ | ❌ | No commit on `main` since `c6c0bbe` (2026-12-05); checked 2026-12-12 16:40 |
| 2026-12-12 (Sat) | | | | | Day 0: everyone must commit tonight |
| 2026-12-13 (Sun) | | | | | |
| 2026-12-14 (Mon) | | | | | |
| 2026-12-15 (Tue) | | | | | |
| 2026-12-16 (Wed) | | | | | |
| 2026-12-17 (Thu) | | | | | |
| 2026-12-18 (Fri) | | | | | |
| 2026-12-19 (Sat) | | | | | |
| 2026-12-20 (Sun) | | | | | |

---

## 2. Metrics tracker

Latest measured value only; history lives in §5. Source = the file the number came from.

| Metric | Target | Latest | Date | Source | Exp |
|---|---|---|---|---|---|
| Detector mAP@0.5 (held-out shops, mat scenes) | ≥ 0.75 | TBD | | | E1 |
| Baseline detector mAP@0.5 (PlasticVision-BD only) | below ours | TBD | | | E1 |
| Brand top-1 (held-out shops) | ≥ 90% | TBD | | | E2 |
| Brand ECE before → after temperature scaling | lower after | TBD | | | E2 |
| Coverage at 95% precision (classifier / + OCR) | report | TBD | | | E2 |
| Brand-share error vs hand count | ≤ 10 pp | TBD | | | E3 |
| Planted fraud caught | ≥ 90% | TBD | | | E4 |
| False holds on normal drop-offs | ≤ 5% | TBD | | | E4 |
| Photo → decision median / p95 (2 vCPU) | ≤ 10 s / ≤ 20 s | TBD | | | E5 |
| Photo → payout confirmation | ≤ 60 s | TBD | | | E5 |
| LLM numbers matching tools (with guards) | 100% | TBD | | | E6 |
| Citation precision (golden set) | ≥ 90% | TBD | | | E6 |
| Ledger tamper detection | 100% | TBD | | | E7 |
| Unaided drop-off success (5 + 5 users) | ≥ 80% | TBD | | | E8 |
| GPU hours used (total) | ≈ 10–13 | TBD | | | n/a |

---

## 3. Paper map

**Working title:** *Phero: A Verification-First Multi-Agent System for Brand-Attributed, Tamper-Evident Plastic Collection under Extended Producer Responsibility*

**Claims we want to make, and the evidence each needs**

| # | Claim | Evidence needed | Status |
|---|---|---|---|
| C1 | Models and rules make every money- and compliance-relevant decision; the LLM only writes guarded text; holds pause for humans | Architecture (Fig. 1, Fig. 2), node table, guard ablation (E6), HITL rate | ⬜ |
| C2 | Brand attribution from a mat sample is accurate enough for EPR evidence | E2, E3, qualitative figure | ⬜ |
| C3 | Merging Bangladeshi datasets + mat fine-tuning beats a single dataset | E1 | ⬜ |
| C4 | Integrity checks catch planted fraud at a low false-hold cost | E4 (+ pHash masking lesson, I-log) | ⬜ |
| C5 | The full pipeline runs on a 2 vCPU server within the latency target | E5 per-node breakdown | ⬜ |
| C6 | The ledger detects any tampering | E7 | ⬜ |
| C7 | Real shopkeepers and pickers can use it unaided | E8 field notes | ⬜ |
| C8 | Phero-Sachet-BD is a new, released dataset | Dataset card, counts, licence | ⬜ |

**Figures and tables (budget for 6 pages: 4 figures, 4 tables)**

| Slot | Content | Source | Owner | Status |
|---|---|---|---|---|
| Fig. 1 | System architecture | `docs/architecture.svg` updated to the built system | Arif | ⬜ |
| Fig. 2 | Drop-off agent graph with human-review interrupt | Build plan §4.3 diagram | Tamim | ⬜ |
| Fig. 3 | Qualitative: mat photo with boxes and brand chips (good + failure case) | Screenshots from the shop app | Alif | ⬜ |
| Fig. 4 | Latency breakdown per node, or reliability diagram for calibration | E5 / E2 | Ragib / Tamim | ⬜ |
| Table I | Datasets, label map, splits | ML-01 data card | Tamim | ⬜ |
| Table II | Detector ablation (baseline vs merged vs + mat fine-tune) | E1 | Tamim | ⬜ |
| Table III | Brand recognition, calibration, OCR gain, share error | E2, E3 | Tamim | ⬜ |
| Table IV | Integrity (catch / false hold), guard ablation, latency | E4, E5, E6 | Tamim, Ragib | ⬜ |

**Sections → where the material comes from**

| Section | Pull from |
|---|---|
| I. Introduction | Problem numbers (proposal), EPR rules (SRS §1.4 R1), interview numbers (§8), contributions (above) |
| II. Related work | §10 references |
| III. System design | §4 decisions, build plan §3–§4, Fig. 1–2 |
| IV. Methods | Build plan §5, decisions on thresholds (§4), problems that changed the method (§7) |
| V. Setup | Data card, splits, hardware (VPS spec, Kaggle GPU), GPU hours |
| VI. Results | §5 run log + §2 metrics, field notes (§8) |
| VII. Limitations and ethics | §7 lessons, privacy design (SRS NFR-PRIV), unknown brands |

---

## 4. Decision log

Proposed in the build plan on 2026-12-12; confirm or change at the Day-0 kickoff and update the status here.

| ID | Decision | Why | Status | Date |
|---|---|---|---|---|
| D-001 | Modular monolith (FastAPI + worker) with clean architecture | 4 people, 5 days, one deploy | Proposed | 2026-12-12 |
| D-002 | LangGraph orchestrates agents; nodes call our models and rules through ports | Explicit state, interrupts for review, auditable | Proposed | 2026-12-12 |
| D-003 | ONNX Runtime on CPU; no torch in the API image | Small image, cheap VPS | Proposed | 2026-12-12 |
| D-004 | PostgreSQL for data, ledger, vectors and checkpoints | One database online and offline | Proposed | 2026-12-12 |
| D-005 | Hash-chained, append-only ledger in Postgres | Tamper evidence without blockchain | Proposed | 2026-12-12 |
| D-006 | Asynchronous processing with SSE progress | Fast upload response; live agent steps | Proposed | 2026-12-12 |
| D-007 | One VPS + Docker Compose; frontend on Vercel | No sleeping free tiers; same stack offline | Proposed | 2026-12-12 |
| D-008 | LLM only for language, behind number and citation guards | Rulebook "not a wrapper"; exact legal numbers | Proposed | 2026-12-12 |
| D-009 | Tesseract (eng + ben) for OCR fallback | No torch; swap via port if weak | Proposed | 2026-12-12 |
| D-010 | Keep the Round-1 local store as a frontend adapter | Offline fallback for the demo | Proposed | 2026-12-12 |
| D-011 | Demo account is a fictional PRO; real brand names only as detected labels, with a no-affiliation note | Honest, no implied partnership | Proposed | 2026-12-12 |
| D-012 | Typed weight is the payment basis; scale photo is a cross-check | OCR must never block payment | Proposed | 2026-12-12 |

**Template for a new decision:**

```markdown
| D-0xx | <decision> | <why, one line> | Accepted | <date> |
```

Longer context, if needed, goes under the day's entry with a link to this row.

---

## 5. Experiment log

### 5.1 Planned experiments

| ID | Question | Owner | Data | Metric | Target | Status | Paper slot |
|---|---|---|---|---|---|---|---|
| E1 | Does merging BD datasets + mat fine-tuning beat a single dataset? | Tamim | Mat scenes, 2 held-out shops | mAP@0.5, mAP@0.5:0.95, per-class AP | ≥ 0.75, above baseline | ⬜ | Table II |
| E2 | How accurate and calibrated is brand recognition; does OCR help? | Tamim | Held-out-shop crops | Top-1, macro-F1, ECE, coverage@95% precision | ≥ 90% top-1 | ⬜ | Table III, Fig. 4 |
| E3 | How close are brand shares to hand counts? | Tamim, Alif | ≥ 30 hand-counted bags | MAE in pp; weight- vs count-based | ≤ 10 pp | ⬜ | Table III |
| E4 | How much fraud is caught at what false-hold cost? | Tamim, Ragib | 40 planted + 100 normal | Catch rate, false holds, pHash sweep | ≥ 90% / ≤ 5% | ⬜ | Table IV |
| E5 | How fast is the pipeline on CPU? | Ragib | 20 sequential + 5 concurrent | Median, p95 per node and total | ≤ 10 s median | ⬜ | Table IV, Fig. 4 |
| E6 | Do guards make LLM text faithful? | Tamim | Golden set (15–20) | Number match, citation precision/recall, with vs without guards | 100% / ≥ 90% | ⬜ | Table IV |
| E7 | Is ledger tampering always detected? | Arif | 100 random single-row edits | Detection rate, verify time | 100% | ⬜ | Text |
| E8 | Can real users do it unaided? | Alif | 5 shopkeepers + 5 pickers | Success rate, time per drop-off | ≥ 80% | ⬜ | Text |

### 5.2 Run log

| Run | Date | Exp | Config / commit | Data version | Result (source file) | GPU time | Notes |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

---

## 6. Daily log

### Day 0: Sat 2026-12-12 · Kickoff

**Starting point (facts checked in the repo, 2026-12-12 16:40):**

- `main` holds the Round-1 deliverables only: React 19 + Vite + TypeScript mockup in `mockup/` (localStorage store, English/Bangla), docs (`Phero_Project_Proposal.pdf`, `Phero_Build_Plan.pdf`, `architecture.svg`), MIT licence; deployed at phero-rho.vercel.app.
- Last commit: `c6c0bbe`, 2026-12-05, Alif Ul Haque, "docs: add the 3-minute pitch video and disclose Gemini AI use". No backend, database or AI code yet.
- The Dec 3 build plan assumed 3 builders and 10 days; the team is now 4 people (README lists Alif as team leader) and the plan is 5 build days.

**Planning (Tamim with Claude):**

- Wrote `docs/srs.md` (requirements with IDs, acceptance tests AT-01…AT-14, traceability), `docs/buildplan.md` (system, agent, ML, database, API and DevOps design; Day 0–5 schedule; backlog; risks; demo; paper plan), this journal and `CLAUDE.md`.
- Roles as requested by Tamim: Tamim → AI/ML and agentic AI; Ragib → hosting and Docker. In the plan: Alif → team lead, frontend, data and field; Arif → backend and integrations.
- [paper] Design choices made at planning time that the paper will discuss: deterministic core with LLM only for guarded language (D-008); mat-masked perceptual hash because every photo shares the same mat; human review through graph interrupts; no personal data in the ledger so erasure never breaks the chain.

**Open at kickoff** (SRS Appendix D): OI-01 sachet dataset size · OI-02 bKash sandbox · OI-03 SMS route · OI-04 mat markers ArUco? · OI-05 clause references · OI-06 VPS and domain.

#### Alif, team lead · frontend · data & field

- **Did:**
- **Commits:**
- **Numbers:** Phero-Sachet-BD: crops per brand = TBD, mat scenes = TBD, unit weights done = TBD
- **Problems → fixes:**
- **Decisions:**
- **Paper notes:**
- **Next:**

#### Arif, backend & integrations

- **Did:**
- **Commits:**
- **Numbers:**
- **Problems → fixes:**
- **Decisions:**
- **Paper notes:**
- **Next:**

#### Ragib, hosting · Docker · CI/CD · QA

- **Did:**
- **Commits:**
- **Numbers:**
- **Problems → fixes:**
- **Decisions:**
- **Paper notes:**
- **Next:**

#### Tamim, AI/ML & agentic AI

- **Did:** planning documents (above)
- **Commits:**
- **Numbers:** Kaggle GPU quota remaining = TBD
- **Problems → fixes:**
- **Decisions:**
- **Paper notes:**
- **Next:**

**Gate G0:** ⬜ · **Commit check:** ⬜

---

### Day 1: Sun 2026-12-13 · Walking skeleton

*(Claude fills one block per member from the 21:00 notes, using the entry template above.)*

**Gate G1:** ⬜ · **Commit check:** ⬜

---

### Day 2: Mon 2026-12-14 · Real models + ledger (M1)

**Gate M1:** ⬜ · **Commit check:** ⬜

---

### Day 3: Tue 2026-12-15 · Integrity, money, human review

**Gate G3:** ⬜ · **Commit check:** ⬜

---

### Day 4: Wed 2026-12-16 · Brand side + EPR assistant (M2)

**Gate M2:** ⬜ · **Commit check:** ⬜

---

### Day 5: Thu 2026-12-17 · Router, evaluation, hardening (M3)

**Gate M3:** ⬜ · **Commit check:** ⬜

---

### Fri 2026-12-18 · Field test

### Sat 2026-12-19 · Final evaluation, backup video

### Sun 2026-12-20 · Freeze (18:00), rehearsals

### Mon 2026-12-21 · Demo Day

---

## 7. Problems and fixes

Good material for "lessons learned" and for explaining method choices in the paper.

| ID | Date | Area | Symptom | Root cause | Fix | Commit | Lesson |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

---

## 8. Field notes

Interviews (Round 1 and later), the 18 Dec field test, user tests. Codes only, no names or phone numbers; quotes translated; consent recorded.

| Date | Place (thana · shop code) | Participant (role · code) | Observation | Numbers | Quote (translated) | Consent |
|---|---|---|---|---|---|---|
| | | | | | | |

---

## 9. Artefact index

Where every figure, metrics file and screenshot lives, and what it is for.

| Path | What | Made by | Used in |
|---|---|---|---|
| `docs/architecture.svg` | Round-1 architecture diagram | Team (with Claude Code) | Fig. 1 (to update) |
| | | | |

---

## 10. References to cite

Verify every entry before citing; prefer the original source.

| Key | Reference | Use |
|---|---|---|
| epr2026 | Ministry of Environment, Forest and Climate Change, *Extended Producer Responsibility Guidelines for Plastic Waste Management, 2026*, S.R.O. No. 293-Act/2026, Bangladesh Gazette, 13 Aug 2026 | Problem, targets, categories |
| wb2024 | World Bank, *Extended Producer Responsibility: For Advancing Circular Economies for Plastics in Bangladesh*, 2024 | Context |
| esdo2022 | ESDO brand audit 2022 (via The Financial Express) | Sachet problem, brand attribution motivation |
| taco | P. F. Proença and P. Simões, "TACO: Trash Annotations in Context for Litter Detection," arXiv:2003.06975, 2020 | Dataset |
| bd-datasets | PlasticVision-BD; CoxPWD 2025; UGV-NBWASTE (Data in Brief, 2025); BWISD; BDWaste (Data in Brief, 2024) | Datasets |
| yolo26 | Ultralytics YOLO26 documentation; R. Sapkota et al., "YOLO26: Key Architectural Enhancements and Performance Benchmarking for Real-Time Object Detection," arXiv:2509.25164 | Detector |
| efficientnet | M. Tan and Q. V. Le, "EfficientNet: Rethinking Model Scaling for Convolutional Neural Networks," ICML 2019 | Brand classifier |
| calibration | C. Guo, G. Pleiss, Y. Sun and K. Q. Weinberger, "On Calibration of Modern Neural Networks," ICML 2017 | Temperature scaling, ECE |
| iforest | F. T. Liu, K. M. Ting and Z.-H. Zhou, "Isolation Forest," IEEE ICDM 2008 | Anomaly model |
| phash | C. Zauner, *Implementation and Benchmarking of Perceptual Image Hash Functions*, Master's thesis, 2010 | Duplicate detection |
| aruco | S. Garrido-Jurado et al., "Automatic generation and detection of highly reliable fiducial markers under occlusion," *Pattern Recognition*, 2014 | Mat rectification |
| hashchain | S. Haber and W. S. Stornetta, "How to Time-Stamp a Digital Document," *J. Cryptology*, 1991 | Ledger |
| tamperlog | S. A. Crosby and D. S. Wallach, "Efficient Data Structures for Tamper-Evident Logging," USENIX Security 2009 | Ledger |
| rag | P. Lewis et al., "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks," NeurIPS 2020 | EPR assistant |
| react | S. Yao et al., "ReAct: Synergizing Reasoning and Acting in Language Models," ICLR 2023 | Agent design |
| me5 | L. Wang et al., "Multilingual E5 Text Embeddings: A Technical Report," arXiv:2402.05672, 2024 | Embeddings |
| langgraph | LangGraph documentation (interrupts, persistence) | Orchestration |
| ortools | Google OR-Tools, vehicle routing documentation | Router |
| verra | Verra, Plastic Waste Reduction Program | Future work |

---

## 11. AI-use log

Rule §7.1 requires every AI tool to be disclosed in the README. Log each use here; copy new tools to the README table.

| Date | Member | Tool | Used for | In README? |
|---|---|---|---|---|
| ≤ 2026-12-05 | Team | Claude Code (Anthropic) | React mockup, README, architecture diagram | ✅ |
| ≤ 2026-12-05 | Team | Google Gemini | 3-minute pitch video (watermarked as AI-made) | ✅ |
| 2026-12-12 | Tamim | Claude (Anthropic) | Drafted `docs/srs.md`, `docs/buildplan.md`, `journal.md`, `CLAUDE.md` | ⬜ add |
