# Phero

**An AI agent network that turns neighbourhood shops into plastic-collection points that brands pay for.**

*Phero* (ফেরো) means "return it" in Bangla.

| | |
|---|---|
| Team | MIST_Dreamers, MIST, Dhaka |
| Team leader | Alif Ul Haque |
| Event | Aethermind 2026 National Innovation Challenge |
| Category | Daily Goods (FMCG) & Retail |
| SDG targets | 12.5 (also 11.6 and 8.5) |

> **Round 1 status.** As the rulebook requires (§5.3), this repository holds only documentation and a frontend mockup (React, sample data, no backend).
> We will write all backend, database and AI/ML code during the build window, which starts on **11 Dec 2026 at 12:00 PM**.

## Round 1 links

| | Link |
|---|---|
| Live mockup | _to be added after deploy_ |
| Pitch deck (PDF, 7 slides) | _to be added_ |
| 3-minute video | _to be added_ |
| Repository | https://github.com/alif-ul-haque/Phero |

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

![Phero architecture](docs/architecture.svg)

## The mockup

A click-through of the core loop, built as a **React + TypeScript** web app with no backend. Every brand, company, shop and person in it is fictional, and all numbers are sample data. The shop and picker screens switch between English and Bangla.

**Tech stack** (the same frontend stack the build will use):

| Layer | Choice |
|---|---|
| Framework | React 19 + TypeScript, built with Vite |
| Styling | Tailwind CSS v4, with shadcn/ui-style components (Button, Card, Badge, Progress, …) |
| Routing | React Router |
| Languages | i18next + react-i18next (English and Bangla, Bangla digits) |
| Charts | Recharts |
| Map | Leaflet + react-leaflet on OpenStreetMap tiles |
| Icons and fonts | lucide-react; Inter and Hind Siliguri bundled through Fontsource |

| Screen | Route | What it shows |
|---|---|---|
| Home | `/` | The idea in one screen and links to every view |
| Shop app | `/shop` | New drop-off: picker phone, mat photo, scale photo, typed kg. Then the agent steps and one of three outcomes: **paid** (`/shop/result`: detections, brand shares, kg per brand, integrity checks, Bangla SMS, ledger entry), **blocked** (`/shop/blocked`: duplicate photo) or **held** (`/shop/held`: type 25 kg) |
| Picker Passport | `/passport` | 30-day verified income record, recent drop-offs, consent-based sharing with an NGO |
| Brand dashboard | `/brand` | kg per EPR category against the 15% target, monthly trend, partner-shop map, SKU and end-of-life tables, a sample EPR-agent answer, CSV export |
| EPR report | `/report` | The auditor-ready report, printable as PDF |
| Auditor view | `/audit` | Any batch's photos, GPS, checks, ledger entry and chain of custody. Includes a hash-chain verify demo and a tamper demo |

## Running the project locally

### Round 1: the React mockup (what this repository holds now)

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

**3. Walk through the demo**

1. Click **Try a drop-off**. For both photos, either choose **Use sample photo** or take your own with the phone camera. Then click **Check and pay**.
2. On the result screen, click **Fraud demo** to see a duplicate photo blocked. Start a new drop-off and type **25** kg to see it held for review.
3. Open **Picker Passport**, **Brand dashboard**, **EPR report** (Save as PDF) and **Auditor** (Verify hash chain, Tamper demo).
4. The **বাংলা / English** button in the top-right corner switches the language. The choice is remembered.

**Notes**

- Fonts and all libraries are bundled, so after `npm install` the app works offline. Only the map tiles on the brand dashboard need the internet.
- The mockup never sends anything anywhere. Photos you take stay in your browser.
- The brand dashboard, report, passport and auditor screens load on demand, so the shop app stays small on low-end phones.

### After the build (planned from 11 Dec 2026)

During the build window, the rest of the system will be added to this repository: a FastAPI backend, PostgreSQL with the ledger, and the ML models, behind this same React frontend. It will run with a single command through Docker Compose. That setup is also our offline fallback for Demo Day.

```bash
cp .env.example .env      # add AI Studio / bKash sandbox / SMS keys, or leave them empty for simulated mode
docker compose up --build
# frontend  → http://localhost:5173
# API docs  → http://localhost:8000/docs
```

These files do not exist yet. Under the rulebook (§5.3), no backend, database or AI/ML code may be added before 11 Dec, 12:00 PM.

### Deploy

On Vercel, import the repository with no extra settings: the root `vercel.json` installs and builds `mockup/`, serves `mockup/dist` and sends every route to `index.html`. On Netlify, set the base directory to `mockup`, the build command to `npm run build`, the publish directory to `dist`, and add a `/* /index.html 200` rewrite.

## Repository layout (Round 1)

| Path | What it holds |
|---|---|
| `docs/` | Project proposal (PDF), build plan (PDF), architecture diagram |
| `mockup/src/pages/` | One React component per screen (`shop/` holds the drop-off flow) |
| `mockup/src/components/` | Layout, shadcn/ui-style UI components, SVG illustrations |
| `mockup/src/data/` | Fictional sample data |
| `mockup/src/i18n/` | English and Bangla strings |
| `mockup/src/state/` | Drop-off state (React context) |
| `vercel.json` | Build and hosting config for the mockup |
| `LICENSE` | MIT |

## Team

| Member | Role |
|---|---|
| **Alif Ul Haque** | **Team leader** · AI/ML |
| Md. Ariful Islam | Backend and integrations |
| Md. Tamim Hossain | AI/ML engineer |
| Md. Ragib Hossain Rifat | Frontend, data and field work |

## Credits

### Datasets (planned for the build phase)

| Dataset | Use |
|---|---|
| [PlasticVision-BD](https://data.mendeley.com/datasets/wsxmhf8sgv) | Plastic detector training |
| [CoxPWD 2025](https://data.mendeley.com/datasets/bdzg4tjy63) | Plastic detector training |
| [UGV-NBWASTE](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12060461/) | Plastic detector training |
| BWISD | Extra variety and pre-training |
| [BDWaste](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10879810/) | Hard negatives and reject class |
| [TACO](https://arxiv.org/abs/2003.06975) | Variety of crumpled packaging |
| Phero-Sachet-BD (ours) | Brand classifier. We will publish it under CC BY 4.0 after the event. |

### Libraries and services used by the mockup

| Name | Use | Licence |
|---|---|---|
| [React](https://react.dev), [React DOM](https://react.dev) | UI framework | MIT |
| [Vite](https://vite.dev), [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react) | Dev server and build | MIT |
| [TypeScript](https://www.typescriptlang.org) | Types | Apache-2.0 |
| [Tailwind CSS](https://tailwindcss.com) | Styling | MIT |
| [shadcn/ui](https://ui.shadcn.com) patterns, [class-variance-authority](https://cva.style), [clsx](https://github.com/lukeed/clsx), [tailwind-merge](https://github.com/dcastil/tailwind-merge) | Component style and variants (we wrote the components ourselves following shadcn/ui) | MIT, Apache-2.0 (cva) |
| [React Router](https://reactrouter.com) | Routing | MIT |
| [i18next](https://www.i18next.com), [react-i18next](https://react.i18next.com) | English and Bangla | MIT |
| [Recharts](https://recharts.org) | Charts | MIT |
| [Leaflet](https://leafletjs.com) | Partner-shop map | BSD-2-Clause |
| [React Leaflet](https://react-leaflet.js.org) | Leaflet in React | Hippocratic License 2.1 |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) tiles | Map background | ODbL, © OpenStreetMap contributors |
| [lucide-react](https://lucide.dev) | Icons | ISC |
| [Fontsource](https://fontsource.org): [Inter](https://fonts.google.com/specimen/Inter), [Hind Siliguri](https://fonts.google.com/specimen/Hind+Siliguri) | English and Bangla type, bundled | SIL Open Font License |

We drew the mockup illustrations (the mat photo, the scale display and the logo) as SVG by hand. None of them is a photo or an AI-generated image.

## AI-use disclosure

As rule §7.1 requires, we list every AI tool used in this project here and keep the list up to date.

| Tool | What it was used for |
|---|---|
| Claude Code (Anthropic) | Helped write the React mockup (`mockup/`), this README and the architecture diagram (`docs/architecture.svg`) |

## License

[MIT](LICENSE) © 2026 Team MIST_Dreamers
