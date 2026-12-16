# Brand data (DATA-01)

Two files feed the drop-off agent. Both are filled from real measurements and real packs, never guessed.

| File | Used for | Read by |
|---|---|---|
| `skus.csv` | Splitting the typed kg between brands (FR-BRD-03) and the weight plausibility check (FR-INT-05) | Tamim's attribution service, through the `skus` table |
| `lexicon.csv` | Reading brand names from the text printed on packs (OCR fallback, FR-BRD-02) | Tamim's OCR step (ML-05) |

Until a product has a row here, the agent uses a provisional weight per detector class (`ml/configs/labelmap.yaml`), for example 3 g for a sachet. Those numbers are not weighed.

## `skus.csv`: one row per product

| Column | What to write | Example |
|---|---|---|
| `brand_key` | Short lowercase id of the brand, the same in both files and in the database (`brands.key`) | `radhuni` |
| `product` | Product name as printed, with pack size | `Radhuni Turmeric Powder 50 g` |
| `detector_class` | What the detector sees: `sachet_packet`, `polythene_film`, `pet_bottle`, `cup_container`, `straw_cutlery`, `other_hard` | `sachet_packet` |
| `epr_category` | `flexible`, `rigid`, `eps`, `single_use`, `other` (SRS Appendix B) | `flexible` |
| `pack_type` | `mono_film`, `multilayer`, `pet`, `rigid_other`, `other` | `multilayer` |
| `unit_weight_g` | Weight of **one empty, clean, dry pack** in grams, up to 2 decimals | (measured) |
| `packs_weighed` | How many empty packs were weighed together to get that number | `10` |
| `weighed_on` | Date of weighing, `YYYY-MM-DD` | `2026-12-16` |

Detector class and EPR category go together as in SRS Appendix B: `sachet_packet` and `polythene_film` → `flexible`; `pet_bottle`, `cup_container` and `other_hard` → `rigid`; `straw_cutlery` → `single_use`.

### How to weigh

1. Collect at least 10 empty packs of the same product. Cut them open, empty them, wipe them clean and let them dry.
2. Put all of them on the scale together and read the total in grams.
3. `unit_weight_g` = total ÷ number of packs, rounded to 2 decimals. Write the number of packs in `packs_weighed`.
4. Weighing many packs together makes a kitchen scale (1 g steps) accurate enough for packs of 2–3 g.

A row with an empty or zero `unit_weight_g` is not allowed: leave the product out until it is weighed.

## `lexicon.csv`: one row per brand

| Column | What to write | Example |
|---|---|---|
| `brand_key` | Same key as in `skus.csv` | `radhuni` |
| `name_en` | Brand name in English, as printed | `Radhuni` |
| `name_bn` | Brand name in Bangla, as printed on the pack | `রাঁধুনী` |
| `other_spellings` | Other ways the name appears on packs (old logos, short forms), separated by `\|`; may be empty | `Radhuni Masala` |

Copy the names from the packs themselves, letter by letter. The OCR step matches the text it reads against these names, so a spelling that is not on any pack only adds false matches.

## Checklist before sending to Tamim

- [ ] Every `brand_key` in `skus.csv` has a row in `lexicon.csv`.
- [ ] No empty or zero `unit_weight_g`; every row has `packs_weighed` and `weighed_on`.
- [ ] Values in `detector_class`, `epr_category` and `pack_type` are from the lists above.
- [ ] Saved as UTF-8 (Bangla letters must survive; in Excel use *CSV UTF-8*).
