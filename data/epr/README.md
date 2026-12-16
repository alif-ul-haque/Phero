# EPR guideline clauses (DATA-03)

`clauses.jsonl` is the knowledge base of the EPR question assistant (FR-QA, AG-05). Every clause in it must be copied from the official gazette, word for word. Never write a clause from memory or from a news summary: the assistant cites these texts as law.

## Official source

| | |
|---|---|
| Title (Bangla) | প্লাস্টিক বর্জ্য ব্যবস্থাপনা সংক্রান্ত উৎপাদনকারীর সম্প্রসারিত দায়িত্ব বিষয়ক নির্দেশিকা, ২০২৬ |
| Title (English) | Extended Producer Responsibility Guidelines for Plastic Waste Management, 2026 |
| Reference | S.R.O. No. 293-Law/2026 (এস.আর.ও. নং ২৯৩-আইন/২০২৬) |
| Published | Bangladesh Gazette, Extraordinary, 13 August 2026, pages 22235–22270 (36 pages) |
| Issued by | Ministry of Environment, Forest and Climate Change |
| Gazette page | https://www.dpp.gov.bd/bgpress/bangla/index.php/document/get_extraordinary/62642 |
| PDF | https://www.dpp.gov.bd/bgpress/bangla/index.php/home/download_file/gazettes/62642_41454.pdf |
| PDF SHA-256 | `3d776093d3171d06bf247a5939e00e7f326114d4349e1dfab09b1ea20c58276c` (downloaded 2026-12-16) |

The PDF is not stored in git (large files stay out of the repo). Download it from the link above and check the SHA-256.

**The PDF's text cannot be copied as Unicode.** It uses a legacy (non-Unicode) Bangla font, so copy-paste and text extraction give garbled characters, for example `evsjv‡`k †M‡RU` instead of `বাংলাদেশ গেজেট`. Type the clauses from the printed page, or convert with a Bijoy-to-Unicode converter and then check every word against the PDF.

## `clauses.jsonl` format

One JSON object per line, UTF-8:

```json
{"ref": "<section and sub-section as numbered in the gazette>", "lang": "bn", "heading": "<section heading>", "text": "<clause text, word for word>"}
```

| Field | Rule |
|---|---|
| `ref` | The numbering used in the gazette, so a citation can be found in the PDF |
| `lang` | `bn` for the gazette text. An English line (`en`) is a translation and must say so in its heading, e.g. `"(unofficial translation)"` |
| `heading` | The section heading from the gazette |
| `text` | The clause, exactly as printed. Bangla digits stay Bangla digits |

Target: at least 20 key clauses (DATA-03): definitions of obligated entities and the five plastic categories, registration, collection and recycling targets, PRO rules, plastic credits, the fee formula, annual reporting, inspection and penalties.
