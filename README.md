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

> **Round 1 status.** As the rulebook requires (§5.3), this repository holds only documentation and a static frontend mockup.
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

A static click-through of the core loop with no backend and no build step. Every brand, company, shop and person in it is fictional, and all numbers are sample data. The shop and picker screens switch between English and Bangla.

| Screen | Route | What it shows |
|---|---|---|
| Shop app | `#/shop` | New drop-off: picker phone, mat photo, scale photo, typed kg. Then the agent steps and one of three outcomes: **paid** (detections, brand shares, kg per brand, integrity checks, Bangla SMS, ledger entry), **blocked** (duplicate photo) or **held** (type 25 kg) |
| Picker Passport | `#/passport` | 30-day verified income record, recent drop-offs, consent-based sharing with an NGO |
| Brand dashboard | `#/brand` | kg per EPR category against the 15% target, monthly trend, partner-shop map, SKU and end-of-life tables, a sample EPR-agent answer, CSV export |
| EPR report | `#/report` | The auditor-ready report, printable as PDF |
| Auditor view | `#/audit` | Any batch's photos, GPS, checks, ledger entry and chain of custody. Includes a hash-chain verify demo and a tamper demo |

## Running the project locally

### Round 1: the static mockup (what this repository holds now)

**Prerequisites:** Git and a modern browser (Chrome, Edge or Firefox). Node.js 18+ or Python 3 is optional and only needed for options B and C below. There is nothing to install or build.

**1. Clone the repository**

```bash
git clone https://github.com/alif-ul-haque/Phero.git
cd Phero
```

**2. Start the mockup.** Pick one of these options.

| Option | Command | Then open |
|---|---|---|
| A. No tools | Double-click `mockup/index.html` | It opens in your browser |
| B. Node.js | `npx serve mockup` | http://localhost:3000 |
| C. Python | `python -m http.server 8000 --directory mockup` | http://localhost:8000 |

**3. Walk through the demo**

1. Click **Try a drop-off**. For both photos, either choose **Use sample photo** or take your own with the phone camera. Then click **Check and pay**.
2. On the result screen, click **Fraud demo** to see a duplicate photo blocked. Start a new drop-off and type **25** kg to see it held for review.
3. Open **Picker Passport**, **Brand dashboard**, **EPR report** (Save as PDF) and **Auditor** (Verify hash chain, Tamper demo).
4. The **বাংলা / English** button in the top-right corner switches the language.

**Notes**

- The map, the Leaflet library and the web fonts load from the internet. Without a connection the mockup still works: the map turns into a list of shops and the text uses system fonts.
- The mockup never sends anything anywhere. Photos you take stay in your browser.

### After the build (planned from 11 Dec 2026)

During the build window, the full system will be added to this repository: a React shop app and dashboard, a FastAPI backend, PostgreSQL with the ledger, and the ML models. It will run with a single command through Docker Compose. That setup is also our offline fallback for Demo Day.

```bash
cp .env.example .env      # add AI Studio / bKash sandbox / SMS keys, or leave them empty for simulated mode
docker compose up --build
# frontend  → http://localhost:5173
# API docs  → http://localhost:8000/docs
```

These files do not exist yet. Under the rulebook (§5.3), no backend, database or AI/ML code may be added before 11 Dec, 12:00 PM.

### Deploy

On Vercel, import the repository. `vercel.json` serves the `mockup/` folder as a static site with no build step. On Netlify, set the publish directory to `mockup`.

## Repository layout (Round 1)

| Path | What it holds |
|---|---|
| `docs/` | Project proposal (PDF), build plan (PDF), architecture diagram |
| `mockup/` | Static frontend mockup with sample data and no backend |
| `vercel.json` | Static hosting config for the mockup |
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
| [Leaflet](https://leafletjs.com) 1.9.4 (via unpkg) | Partner-shop map | BSD-2-Clause |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) tiles | Map background | ODbL, © OpenStreetMap contributors |
| [Inter](https://fonts.google.com/specimen/Inter), [Hind Siliguri](https://fonts.google.com/specimen/Hind+Siliguri) (Google Fonts) | English and Bangla type | SIL Open Font License |

We drew all mockup illustrations (the mat photo, the scale display and the icons) as SVG by hand. None of them is a photo or an AI-generated image.

## AI-use disclosure

As rule §7.1 requires, we list every AI tool used in this project here and keep the list up to date.

| Tool | What it was used for |
|---|---|
| Claude Code (Anthropic) | Helped write the static mockup (`mockup/`), this README and the architecture diagram (`docs/architecture.svg`) |

## License

[MIT](LICENSE) © 2026 Alif Ul Haque and Team MIST_Dreamers
