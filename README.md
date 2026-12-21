# Phero (ফেরো)

**An AI agent network that turns neighbourhood shops into plastic-collection points that brands pay for.**

*Phero* (ফেরো) means "return it" in Bangla.

> ### 🌐 Live demo: **[phero-rho.vercel.app](https://phero-rho.vercel.app/)**
> The app is deployed and works in any browser, on a computer or a phone. No installation needed. Test accounts and a 5-minute tour are in [Live demo](#live-demo) below.
>
> ### 🎬 Pitch video (3 minutes): **[youtu.be/wUxP7ISJFaw](https://youtu.be/wUxP7ISJFaw)**
> Made with Google Gemini AI and watermarked as AI-made. See [Pitch video](#pitch-video).

| | |
|---|---|
| Team | MIST_Dreamers |
| Team leader | Alif Ul Haque (also frontend, data and field) |
| Event | Aethermind 2026 National Innovation Challenge |
| Category | Daily Goods (FMCG) & Retail |
| SDG targets | 12.5 (also 11.6 and 8.5) |
| **Live demo** | **[phero-rho.vercel.app](https://phero-rho.vercel.app/)** |
| **Pitch video (3 min)** | **[youtu.be/wUxP7ISJFaw](https://youtu.be/wUxP7ISJFaw)** |
| **Backend API** | **[api.phero.cse-app.me/docs](https://api.phero.cse-app.me/docs)** (Swagger UI) |
| **Code** | [github.com/alif-ul-haque/Phero](https://github.com/alif-ul-haque/Phero) |


---

## Live demo

[![Live demo: phero-rho.vercel.app](https://img.shields.io/badge/Live%20demo-phero--rho.vercel.app-0f7b5f?style=for-the-badge&logo=vercel)](https://phero-rho.vercel.app/)

### 👉 **[https://phero-rho.vercel.app](https://phero-rho.vercel.app/)**

Phero is deployed and ready to use. Open the link in any browser, on a computer or a phone. There is nothing to install and no account to create: the sample data and test accounts are built in.

**Open it as any role with one click:**

| Role | Open directly | Log in with |
|---|---|---|
| Shopkeeper (Jamal Store) | [phero-rho.vercel.app/login?as=shopkeeper](https://phero-rho.vercel.app/login?as=shopkeeper) | Phone `01711-000014`. The one-time code arrives as an on-screen SMS; tap it to fill in the code. |
| Brand / PRO (Shonali Consumer Products Ltd.) | [phero-rho.vercel.app/login?as=brand](https://phero-rho.vercel.app/login?as=brand) | `brand@shonali.example` / `shonali2026` |
| Admin (Phero operations) | [phero-rho.vercel.app/login?as=admin](https://phero-rho.vercel.app/login?as=admin) | `admin@phero.example` / `phero-admin` |
| Collector | No login | Collectors are registered by the shop and paid by bKash with an SMS. |

On the login page, click an account under **Pilot test accounts**. The form is filled in for you; then press **Send code** or **Log in**.

**A 5-minute tour**

The app starts in Bangla. Click **English** at the top right first, because the steps below use the English names.

1. **Shopkeeper.** Log in, tap **New drop-off**, click the phone field and choose collector **Rokeya** (`01712-344521`). Under **Demo pictures** tap **Pile 1**: it fills in both photos and the weight. Tap **Check and pay**: the collector is paid.
2. Do the same with **Same pile again**: it is **blocked**. Then with **Wrong weight**: it is **held** for a person to check. **Blurred photo** asks for a new photo.
3. **Admin.** Open **Review queue**, read why the drop-off was held, write a note and approve or reject it. Approve a new shop under **Shops**, create a brand account, and check the hash chain under **Ledger**.
4. **Brand.** See the dashboard, open the EPR report, and create an audit link under **Audit links**. The link opens without a login.
5. Optional: log out, choose **Register your shop** and fill in the form. The new shop waits until the admin approves it.

The **বাংলা / English** button switches the language.

**About the live demo**

- The app has two modes. **With the Phero server**, the AI models look at the photos, and the data is in our database. **Without it**, the app runs alone in your browser with sample data: the demo pictures show results that the real models gave before, and your own photos get no AI result. The live demo uses the server.
- **All visitors of the live demo share the same data.** Each demo pile is paid only once. If **Pile 1** is blocked, somebody used it before you: take another pile. One collector can bring at most 5 drop-offs a day, so also try another collector.
- Payouts are simulated, and one-time codes and SMS are shown on screen.
- The demo pictures are put together by us from pictures of single items. They are not photos from a shop.
- It works on a phone (the shop app is built for one) and on a desktop (the shop app switches to a sidebar layout).
- The full user guide, with every screen of every role, is in [**mockup/README.md**](mockup/README.md).

---

## Pitch video

[![Phero pitch video on YouTube (3 minutes)](https://img.youtube.com/vi/wUxP7ISJFaw/hqdefault.jpg)](https://youtu.be/wUxP7ISJFaw)

### ▶️ **[Watch the 3-minute pitch on YouTube](https://youtu.be/wUxP7ISJFaw)**

Team MIST_Dreamers' 3-minute pitch for Phero.

- **Made with AI:** we created the pitch video with **Google Gemini AI**.
- **Watermark:** we added a watermark to the video to show that it was made with AI.
- Gemini is also listed in the [AI-use disclosure](#ai-use-disclosure).

---

## The problem

- Bangladesh produces about **800,000 t of plastic waste a year** and recycles roughly 40% of it. Dhaka alone produces about **646 t a day**, and only **37.2%** of it is recycled.
- Sachets, chip packets and polythene have **no buyer**. Waste pickers leave them behind, so they end up in drains and rivers.
- Under the **EPR Guidelines for Plastic Waste Management, 2026** (13 Aug 2026), producers, brand owners and importers must **collect 15%** of the plastic they put on the market and **recycle 7.5%**. Waste collected by city authorities **does not count**.
- FMCG brands now have a legal target but **no collection channel** and **no trusted record** to prove what they collected.

## How Phero works

1. **Drop-off.** A picker or a household brings plastic to a partner *mudi* shop. The shopkeeper takes one photo of the items spread on the Phero mat and one photo of the scale, then types the weight.
2. **Verify and attribute.** Our agents detect the plastic type, count items in the mat sample and recognise the brand on each sachet. The batch's weight is then split across brands.
3. **Pay.** The collector is paid instantly through mobile money and gets a Bangla SMS. The shop earns a commission per kg.
4. **Move.** When bins are full, the router plans a pickup van. Each batch goes to a recycler or to energy recovery.
5. **Prove.** Every kilogram goes into a tamper-evident, hash-chained ledger. The EPR agent builds the audit-ready report that a brand or PRO files.

## Architecture

### The whole system

![Phero system architecture](docs/architecture.svg)

### The AI agents

![Phero agentic AI architecture](docs/agent-architecture.svg)

Phero has two agents, both built with **LangGraph**:

- **The drop-off agent** looks at the photos, checks the weight and searches for fraud. Then fixed rules choose one of four results: **pay**, **hold**, **block** or **retake**. When it holds a drop-off, it waits until an admin approves or rejects it, and then continues from the same place.
- **The EPR agent** answers questions about the EPR guideline and the company's own figures. It searches the 40 stored clauses of the guideline (RAG), writes an answer, and checks every number and clause before anyone sees it. If a check fails, it writes again or shows the clause itself.

**Example.** A shopkeeper types 5.2 kg, but the scale photo shows another weight. The agent does not guess: it holds the drop-off, and a person decides. No money moves before that.

How the agents work in detail: [backend/src/phero/infrastructure/ai/README.md](backend/src/phero/infrastructure/ai/README.md).

## Backend API

The server is online. You can read and try every endpoint in the browser.

| What | Link |
|---|---|
| **Swagger UI** (try the endpoints) | **[api.phero.cse-app.me/docs](https://api.phero.cse-app.me/docs)** |
| ReDoc (easier to read) | [api.phero.cse-app.me/redoc](https://api.phero.cse-app.me/redoc) |
| OpenAPI file | [api.phero.cse-app.me/openapi.json](https://api.phero.cse-app.me/openapi.json) |
| Base address | `https://api.phero.cse-app.me/api/v1` |
| Is it running? | [/healthz](https://api.phero.cse-app.me/healthz) and [/readyz](https://api.phero.cse-app.me/readyz) |

**To try an endpoint that needs a login:** in Swagger UI, open `POST /api/v1/auth/login`, click **Try it out** and send a brand or admin account from [Live demo](#live-demo). Copy the `access_token` from the answer, click **Authorize** at the top and paste it. The data is shared with the live demo, so please only read.

| Group | What it does |
|---|---|
| `auth` | One-time codes for shops, passwords for brands and admins |
| `shops`, `collectors` | Register a shop or a collector; the collector's income record |
| `dropoffs` | Send photos and weight, follow the agent's steps live, send a new photo |
| `brand` | Progress against the target, monthly trend, EPR report (PDF, CSV), questions to the EPR agent, audit links |
| `admin` | Approve shops, decide held drop-offs, bins, van routes, brand accounts |
| `ledger` | Read the ledger and check its hash chain |
| `audit` | Read-only view for an auditor, without login |
| `health`, `meta` | Server status, model versions and speed |

## Results so far

All numbers come from result files in this repository.

| What we measured | Result | Source |
|---|---|---|
| Plastic items found with the right type, 1,454 real test photos | 85.4% (mAP@0.5: 0.885) | [detector.md](ml/models/detector.md) |
| The same on 400 mats that we put together | 87.4% | [detector.md](ml/models/detector.md) |
| Right brand on 752 sachets in street photos | 84.8% | [brand.md](ml/models/brand.md) |
| From photo to decision on our server (median) | 3.4 s | [E5](ml/reports/E5/2026-12-20/metrics.json) |
| Changed ledger entries that the hash chain found | 100 of 100 | [E7](ml/reports/E7/2026-12-18/metrics.json) |
| EPR questions with the right clause, without a language model | 95% (20 questions) | [E6](ml/reports/E6/) |

**What does not work well yet.** We have not tested on photos from real shops, and on photos from other countries (TACO) the detector finds only 15.9% of the items. If the same pile is spread out again in a new way, only 3.4% are found; the weight check and the daily limits are the protection there. Real shop photos are our next step.

## The app

The frontend is a **React + TypeScript** web app. It opens on a welcome page that explains Phero, and each kind of user logs in to their own area. It talks to the Phero API, or runs alone in the browser with sample data ([two modes](#live-demo)). The companies, shops and people in the sample data are made up. The welcome page, login and shop app switch between English and Bangla; the brand and admin consoles are in English.

**Tech stack:**

| Layer | Choice |
|---|---|
| Framework | React 19 + TypeScript, built with Vite |
| Styling | Tailwind CSS v4, with shadcn/ui-style components (Button, Card, Badge, Progress, …) |
| Routing | React Router, with a guard per role |
| Data | TanStack Query; types made from the API's OpenAPI file |
| Languages | i18next + react-i18next (English and Bangla, Bangla digits) |
| Charts | Recharts |
| Map | Leaflet + react-leaflet on OpenStreetMap tiles |
| Icons and fonts | lucide-react; Inter and Hind Siliguri bundled through Fontsource |

### Users and what they can do

| Role | Who it covers | Login | What they can do |
|---|---|---|---|
| Collector | Waste pickers and households | No login. The shopkeeper registers them by phone number at the first drop-off. | Get paid by bKash and receive SMS updates with their earnings |
| Shopkeeper | Mudi shop owners | Phone number + OTP in the shop app | Register collectors, record drop-offs (photo + weight), see their commission |
| Brand / PRO | FMCG brands and PROs | Email + password (accounts created by admin) | See their kg collected vs the 15% target, download the EPR report, share a read-only audit link |
| Admin | The Phero team | Email + password | Approve new shops, review held drop-offs, mark pickups done, create brand accounts |

### Pages

| Area | Route | What it shows |
|---|---|---|
| Public | `/` | Welcome page: what Phero is, how it works, the four user types |
| | `/login` | Log in by role: shopkeeper (phone + one-time code), brand/PRO or admin (email + password) |
| | `/signup` | Shop registration: shop, owner, phone, thana, address, location. Then a one-time code, and the shop waits for admin approval |
| | `/verify/:token` | Read-only audit view opened from a brand's share link (no login) |
| Shopkeeper | `/shop` | Home: today's drop-offs, kg and commission, bin fill, items in review. A new shop sees its approval status here. |
| | `/shop/new` | New drop-off: collector's phone (a new collector is registered on the spot), mat photo, scale photo, typed weight, reward. Then the agent's steps, live, and the outcome: **paid**, **held** for review (for example a wrong weight or over the 15 kg daily cap), **blocked** (the same pile used before) or **a new photo needed** |
| | `/shop/dropoffs/:id` | One drop-off: the items found on the photo, brand shares, checks, money, the SMS and its ledger entry |
| | `/shop/collectors` | Collectors: list, search, register, and each collector's Picker Passport (30-day income record) |
| | `/shop/earnings` | Commission this month, today and past payouts |
| Brand / PRO | `/brand` | kg per EPR category against the 15% target, monthly trend, partner-shop map, SKU and end-of-life tables, EPR Q&A, CSV export |
| | `/brand/report` | The EPR report, printable as PDF |
| | `/brand/share` | Create and revoke read-only audit links |
| Admin | `/admin` | Overview: what needs a decision and the latest ledger entries |
| | `/admin/shops` | Approve or reject new shops |
| | `/admin/review` | Held drop-offs with their evidence: approve (pays the typed weight) or reject, always with a note |
| | `/admin/pickups` | Bin fill per shop, which bins will be full within a day, and the van route: plan it, pick up, deliver |
| | `/admin/brands` | Create brand / PRO accounts |
| | `/admin/ledger` | Every ledger entry with its checks and hashes; verify the hash chain |

## Running the project locally (optional)

You do not need this to try Phero: use the **[live demo](https://phero-rho.vercel.app/)**. The steps below are for running the app on your own computer, for development or without internet.

### The website alone (sample data, no server)

**Prerequisites:** Git and **Node.js 20.19 or newer** (with npm).

**1. Clone and install**

```bash
git clone https://github.com/alif-ul-haque/Phero.git
cd Phero
npm install        # installs the app in mockup/
```

Run the commands below from the repository root. They forward to `mockup/`. Running them inside `mockup/` works too.

**2. Start it**

| What | Command | Then open |
|---|---|---|
| Development server (hot reload) | `npm run dev` | http://localhost:5173 |
| Production build | `npm run build` | output in `mockup/dist/` |
| Preview the production build | `npm run preview` | http://localhost:4173 |
| Type-check only | `npm run typecheck` | |

**3. Try it**

Open http://localhost:5173 and use the same test accounts and tour as in [Live demo](#live-demo). The full user guide is in [**mockup/README.md**](mockup/README.md).

**Notes**

- Fonts and all libraries are bundled, so after `npm install` the app works offline. Only the map tiles need the internet. The built app keeps itself on the phone after the first visit, so it also opens without a signal.
- Chart- and map-heavy screens load on demand, so the shop app stays small on low-end phones.

### Everything on one computer, without Docker

This runs the database, the API with the AI models, and the website. It is also our fallback for Demo Day: after the first run it needs no internet, except for the map. Install [uv](https://docs.astral.sh/uv/) and Node.js first. On Windows, use Git Bash.

```bash
bash infra/scripts/demo_local.sh          # start, then open http://localhost:5173
bash infra/scripts/demo_local.sh reset    # start again from the sample data
```

The first run also installs what is missing and downloads the AI models. Keep the window open; **Ctrl+C** stops everything. Run it with `reset` before every show, because a collector can bring at most 15 kg a day.

### Tests

| What | Command |
|---|---|
| Server: rules, agent, API and database | `make test-backend` (the database tests need `PHERO_TEST_DATABASE_URL`) |
| Website in a real browser, without a server | `npm run e2e --prefix mockup` |
| The whole demo in a real browser | start `demo_local.sh reset`, then `BASE_URL=http://localhost:5173 npm run e2e --prefix mockup` |
| Speed from photo to decision (E5) | start `demo_local.sh reset`, then `python infra/load/latency.py` |
| Is every changed ledger entry found? (E7) | `python infra/load/tamper.py --database-url …` with a throw-away database |

The last two need the Python of `backend/.venv`. The browser tests use Chrome. Never run them, or the speed test, on a server with real data: they create shops and drop-offs.

### Everything with Docker Compose

```bash
cp .env.example .env      # set your own passwords; add keys for Gemini, or leave them empty
make up                   # database, photo storage and API at http://localhost:8000/docs
make seed                 # the sample data
VITE_API_URL=http://localhost:8000 npm run dev    # the website at http://localhost:5173
```

How we host it: [infra/deploy.md](infra/deploy.md).

### Deploy

The app is deployed on Vercel at **[phero-rho.vercel.app](https://phero-rho.vercel.app/)**. Every push to `main` deploys it again. The address of our server is in `mockup/.env.production`, and the server allows the website in `CORS_ORIGINS`. For a site that runs alone in the browser, build it with `VITE_DATA_MODE=local`.

To deploy your own copy on Vercel, import the repository with no extra settings: the root `vercel.json` installs and builds `mockup/`, serves `mockup/dist` and sends every route to `index.html`. On Netlify, set the base directory to `mockup`, the build command to `npm run build`, the publish directory to `dist`, and add a `/* /index.html 200` rewrite.

## Repository layout

| Path | What it holds |
|---|---|
| `backend/src/phero/` | The API in four layers: `domain`, `application`, `infrastructure` (AI models, agent, database) and `presentation` |
| `backend/tests/` | Unit, API, agent and database tests |
| `ml/` | Dataset and training scripts, model cards and results ([guide](ml/README.md)) |
| `data/` | EPR guideline clauses and the brand list |
| `mockup/` | The web app ([guide](mockup/README.md)). The name is from Round 1. |
| `mockup/src/api/` | The `PheroApi` port with its two adapters: `http/` (server) and `local/` (browser only) |
| `mockup/src/pages/` | One React component per screen: `auth/`, `shop/`, `brand/`, `admin/` |
| `mockup/public/demo/` | The demo pictures |
| `mockup/e2e/` | Browser tests of the whole app |
| `infra/` | Docker, hosting and demo scripts, speed and tamper tests |
| `docs/` | Requirements, build plan, journal, [demo script](docs/demo-script.md), project proposal, architecture diagrams |
| `vercel.json` | Build and hosting config for the web app |
| `LICENSE` | MIT |

## Team

| Member | Role |
|---|---|
| **Alif Ul Haque** | **Team leader** · frontend, data and field work |
| Md. Ariful Islam | Backend and integrations |
| Md. Tamim Hossain | AI/ML and agentic AI · paper lead |
| Md. Ragib Hossain Rifat | Hosting, Docker, CI/CD and QA |

## Credits

### Datasets

We changed the labels of these datasets to our six classes, removed repeated photos and made our own split. How and why: [ml/README.md](ml/README.md).

| Dataset | Use | Licence |
|---|---|---|
| [PlasticVision-BD](https://doi.org/10.17632/wsxmhf8sgv.3) (Rahman et al.) | Plastic detector training, and the single-dataset baseline; sachets for the brand model | CC BY 4.0 |
| [CoxPWD 2025](https://doi.org/10.17632/bdzg4tjy63.3) (T. H. S. Tamim et al.) | Plastic detector training; sachets for the brand model | CC BY 4.0 |
| [UGV-NBWASTE](https://doi.org/10.17632/fv28xxn4f3.3) (Islam et al.) | Plastic detector training, medicine strips and styrofoam as items to ignore; sachets for the brand model | CC BY 4.0 |
| [BWISD](https://doi.org/10.17632/9s7tbyg9h2.1) (Chowdhury et al.) | Shopping bags; glass and paper as items to ignore | CC BY 4.0 |
| [TACO](http://tacodataset.org) ([Proença and Simões](https://arxiv.org/abs/2003.06975)) | Only to test the detector, never for training | Labels CC BY 4.0; photos CC BY 4.0 or the licence in the label file, some from [OpenLitterMap](https://openlittermap.com) under the ODbL |
| [Open Food Facts](https://world.openfoodfacts.org) | 136 clean product photos for the brand model ([list](ml/configs/brand_photos.csv)) | Photos CC BY-SA 3.0, database ODbL |
| Phero-Sachet-BD (ours) | Planned: brand classifier. We will publish it under CC BY 4.0 after the event. | |

Planned but not used so far: [BDWaste](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10879810/) (no boxes, 7 GB).

### Libraries and services used by the web app

| Name | Use | Licence |
|---|---|---|
| [React](https://react.dev), [React DOM](https://react.dev) | UI framework | MIT |
| [Vite](https://vite.dev), [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react) | Dev server and build | MIT |
| [TypeScript](https://www.typescriptlang.org) | Types | Apache-2.0 |
| [Tailwind CSS](https://tailwindcss.com) | Styling | MIT |
| [shadcn/ui](https://ui.shadcn.com) patterns, [class-variance-authority](https://cva.style), [clsx](https://github.com/lukeed/clsx), [tailwind-merge](https://github.com/dcastil/tailwind-merge) | Component style and variants (we wrote the components ourselves following shadcn/ui) | MIT, Apache-2.0 (cva) |
| [React Router](https://reactrouter.com) | Routing | MIT |
| [TanStack Query](https://tanstack.com/query) | Loads data from the API and keeps it fresh | MIT |
| [openapi-typescript](https://openapi-ts.dev) | Makes the API types (development only) | MIT |
| [Playwright](https://playwright.dev) | Browser tests (development only) | Apache-2.0 |
| [i18next](https://www.i18next.com), [react-i18next](https://react.i18next.com) | English and Bangla | MIT |
| [Recharts](https://recharts.org) | Charts | MIT |
| [Leaflet](https://leafletjs.com) | Partner-shop map | BSD-2-Clause |
| [React Leaflet](https://react-leaflet.js.org) | Leaflet in React | Hippocratic License 2.1 |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) tiles | Map background | ODbL, © OpenStreetMap contributors |
| [lucide-react](https://lucide.dev) | Icons | ISC |
| [Fontsource](https://fontsource.org): [Inter](https://fonts.google.com/specimen/Inter), [Hind Siliguri](https://fonts.google.com/specimen/Hind+Siliguri) | English and Bangla type, bundled | SIL Open Font License |

### Libraries and services used by the server

| Name | Use | Licence |
|---|---|---|
| [FastAPI](https://fastapi.tiangolo.com), [Uvicorn](https://github.com/Kludex/uvicorn) | The API and its web server | MIT, BSD-3-Clause |
| [Pydantic Settings](https://github.com/pydantic/pydantic-settings), [python-multipart](https://github.com/Kludex/python-multipart) | Settings; photo uploads | MIT, Apache-2.0 |
| [SQLAlchemy](https://www.sqlalchemy.org), [asyncpg](https://github.com/MagicStack/asyncpg), [Alembic](https://alembic.sqlalchemy.org) | Database access and migrations | MIT, Apache-2.0, MIT |
| [PostgreSQL](https://www.postgresql.org) with [pgvector](https://github.com/pgvector/pgvector) | The database, with search by meaning | PostgreSQL License |
| [MinIO](https://github.com/minio/minio), [Boto3](https://github.com/boto/boto3) | Photo storage and its client | AGPL-3.0, Apache-2.0 |
| [PyJWT](https://github.com/jpadilla/pyjwt), [argon2-cffi](https://github.com/hynek/argon2-cffi) | Login tokens and password hashes | MIT |
| [HTTPX](https://www.python-httpx.org), [structlog](https://www.structlog.org) | Calls to other services; logs | BSD-3-Clause, MIT or Apache-2.0 |
| [Pillow](https://python-pillow.github.io), [fpdf2](https://github.com/py-pdf/fpdf2) | Photos; the PDF of the EPR report | MIT-CMU, LGPL-3.0 |
| [pytest](https://pytest.org), pytest-asyncio, [Ruff](https://docs.astral.sh/ruff/), [mypy](https://mypy-lang.org), [import-linter](https://github.com/seddonym/import-linter) | Tests and code checks (development only) | MIT, Apache-2.0, MIT, MIT, BSD-2-Clause |
| [Docker](https://www.docker.com), [GitHub Actions](https://github.com/features/actions), [Vercel](https://vercel.com) | Packaging, tests and deploy, website hosting | Services |

### Libraries used by the drop-off agent

| Name | Use | Licence |
|---|---|---|
| [LangGraph](https://github.com/langchain-ai/langgraph) | Runs the agent's steps; pauses and resumes a held drop-off | MIT |
| [langgraph-checkpoint-postgres](https://github.com/langchain-ai/langgraph) | Saves the agent's memory in PostgreSQL | MIT |
| [Psycopg 3](https://www.psycopg.org/psycopg3/) | PostgreSQL driver for the agent's memory | LGPL-3.0 |
| [OpenCV](https://opencv.org) (`opencv-python-headless`) | Finds dark and blurred photos and the mat; compares piles to catch a photo used twice | Apache-2.0 |
| [NumPy](https://numpy.org) | Image arrays | BSD-3-Clause |
| [PP-OCRv6](https://github.com/PaddlePaddle/PaddleOCR) text models (PaddleOCR), [ONNX version](https://github.com/RapidAI/RapidOCR) by RapidOCR | Read brand names from packs and the weight on the scale display | Apache-2.0 |
| [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz) | Compares the read text with the brand names | MIT |
| [Hypothesis](https://hypothesis.works) | Property tests for the weight split (tests only) | MPL-2.0 |
| [PyYAML](https://pyyaml.org), types-PyYAML | Reads the detector class list and the training settings | MIT, Apache-2.0 |

### Used to run the demo without Docker

| Name | Use | Licence |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | Installs the Python packages | MIT or Apache-2.0 |
| [pixeltable-pgserver](https://pypi.org/project/pixeltable-pgserver/) with [PostgreSQL](https://www.postgresql.org) and [pgvector](https://github.com/pgvector/pgvector) | The database, installed as a Python package | Apache-2.0, PostgreSQL License |

### Libraries and models used by the EPR assistant

ONNX Runtime also runs the plastic detector and the brand reader.

| Name | Use | Licence |
|---|---|---|
| [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (Wang et al.), [8-bit ONNX version](https://huggingface.co/Xenova/multilingual-e5-small) by Xenova | Finds the guideline clauses that fit a question | MIT |
| [ONNX Runtime](https://onnxruntime.ai) | Runs the model on the CPU | MIT |
| [Tokenizers](https://github.com/huggingface/tokenizers) | Splits text for the model | Apache-2.0 |
| [Ollama](https://ollama.com) with [Qwen2.5 7B](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct) | Optional: plans and writes answers on our own computer | MIT, Apache-2.0 |
| [Gemini API](https://ai.google.dev): `gemini-3.8-live`, with `gemini-3.1-flash-lite` and `gemini-3.5-flash-lite` as backup | Optional: plans and writes answers. The live demo uses it | Google API terms |
| [websockets](https://websockets.readthedocs.io) | Talks to the Gemini Live model | BSD-3-Clause |
| [EPR guideline 2026](https://www.dpp.gov.bd/bgpress/bangla/index.php/document/get_extraordinary/62642), S.R.O. No. 293-Law/2026 | The clauses in `data/epr/clauses.jsonl`, copied from the gazette. The English text is our own unofficial translation. | Government gazette |

### Tools used to train the models

Only the scripts in `ml/` use these. They are installed separately and are not part of the app.

| Name | Use | Licence |
|---|---|---|
| [Ultralytics YOLO26](https://docs.ultralytics.com/models/yolo26/), with its weights trained on [COCO](https://cocodataset.org) | Plastic detector | AGPL-3.0 |
| [EfficientNetV2-S](https://docs.pytorch.org/vision/stable/models/efficientnetv2.html) ([Tan and Le](https://arxiv.org/abs/2104.00298)), torchvision weights trained on ImageNet | Brand model | BSD-3-Clause |
| [EfficientNet-B0](https://docs.pytorch.org/vision/stable/models/efficientnet.html) ([Tan and Le](https://arxiv.org/abs/1905.11946)) and [ConvNeXt-Tiny](https://docs.pytorch.org/vision/stable/models/convnext.html) ([Liu et al.](https://arxiv.org/abs/2201.03545)), torchvision weights trained on ImageNet | Compared with EfficientNetV2-S for the brand model. Not part of the app | BSD-3-Clause |
| [DINOv2](https://github.com/facebookresearch/dinov2) (Meta) | Found packs that look alike while we sorted the photos by brand. Not part of the app | Apache-2.0 |
| [MobileSAM](https://github.com/ChaoningZhang/MobileSAM) | Cut single items out of the public photos, for artificial mat photos | Apache-2.0 |
| [PyTorch](https://pytorch.org), torchvision | Training | BSD-3-Clause |
| [ONNX](https://onnx.ai), [OnnxSlim](https://github.com/inisis/OnnxSlim) | Turn the trained models into the files that the app loads | Apache-2.0, MIT |
| [Kaggle Notebooks](https://www.kaggle.com/docs/notebooks) | Free graphics cards for the training | Service |

We drew the illustrations (the mat, the scale display and the logo) as SVG by hand. The demo pictures in `mockup/public/demo/` are made by our script `ml/src/phero_ml/demo_photos.py`: it cuts single items out of the photos of the datasets above and puts them on a drawn mat. The scale pictures are drawn. None of them is an AI-generated image.

## AI-use disclosure

As rule §7.1 requires, we list every AI tool used in this project here and keep the list up to date.

| Tool | What it was used for |
|---|---|
| Claude Code (Anthropic) | Helped write the React web app (`mockup/`) with its connection to the API, the demo pictures and the browser tests, the Demo Day slides, script and guide, this README and the two architecture diagrams (`docs/architecture.svg`, `docs/agent-architecture.svg`) |
| Claude (Anthropic) | Helped Tamim draft the planning documents on 12 Dec 2026: the requirements (`docs/srs.md`), the build plan (`docs/buildplan.md`), the team journal (`docs/journal.md`) and the working rules for Claude Code (`CLAUDE.md`) |
| Google Gemini AI | Used to create the [3-minute pitch video](https://youtu.be/wUxP7ISJFaw). The video carries a watermark that marks it as AI-made. |

**Build phase (from 11 Dec 2026).** Claude Code (Anthropic) also helped Tamim write the drop-off agent, its business rules and their tests (`backend/src/phero/infrastructure/ai/`, `backend/src/phero/domain/`, `backend/tests/agents/`), the dataset and training scripts (`ml/`), the EPR assistant with its test questions, the connection to Gemini, the rate limits, and the speed and tamper tests (`infra/load/`). It also typed the guideline clauses from the pages of the gazette and translated them into English (`data/epr/clauses.jsonl`), and sorted the sachet photos by brand (`ml/configs/brand_packs.csv`).

**AI inside the app.** The EPR assistant can use a language model to plan and write answers and the summary of the EPR report. The live demo uses Google Gemini (`gemini-3.8-live`, with two smaller Gemini models as backup); on our own computer it can also use Qwen2.5 through Ollama. Every number and citation is checked before anyone sees it. Without a language model, the assistant shows the matching clause itself. No language model decides about money, kilograms or payouts.

## License

[MIT](LICENSE) © 2026 Team MIST_Dreamers
