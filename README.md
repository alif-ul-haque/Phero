# Phero

**An AI agent network that turns neighbourhood shops into plastic-collection points that brands pay for.**

*Phero* (ফেরো) means "return it" in Bangla.

| | |
|---|---|
| Team | MIST_Dreamers, MIST, Dhaka |
| Event | Aethermind 2026 National Innovation Challenge |
| Category | Daily Goods (FMCG) & Retail |
| SDG targets | 12.5 (also 11.6 and 8.5) |

> **Round 1 status.** As the rulebook requires (§5.3), this repository holds only documentation and a static frontend mockup.
> We will write all backend, database and AI/ML code during the build window, which starts on **11 Dec 2026 at 12:00 PM**.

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

## Repository layout (Round 1)

| Path | What it holds |
|---|---|
| `docs/` | Project proposal (PDF), build plan (PDF), architecture diagram |
| `mockup/` | Static frontend mockup with sample data and no backend |
| `LICENSE` | MIT |

## Team

| Member | Role |
|---|---|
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

## AI-use disclosure

As rule §7.1 requires, we list every AI tool used in this project here and keep the list up to date.

| Tool | What it was used for |
|---|---|
| Claude Code (Anthropic) | Helped draft this README and the architecture diagram (`docs/architecture.svg`) |

## License

[MIT](LICENSE) © 2026 Team MIST_Dreamers
