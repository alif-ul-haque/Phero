# Model card: brand model

| | |
|---|---|
| Version in the app | `brand-92207e9baa86` (start of the file's SHA-256) |
| Task | Name the brand of one sachet that the detector found: one of 8 brands, or `other` |
| Model | EfficientNetV2-S (torchvision), started from ImageNet weights, 224 x 224 pixels, 81 MB ONNX file |
| Trained | 18 Dec 2026 on an Intel Arc B580, 16 rounds of 3,200 photos, [recipe](../src/phero_ml/train_brand.py) (`RECIPE`) |
| Brands | `bombay_sweets`, `detos`, `kurkure`, `kurmure`, `lays`, `olympic`, `pran`, `ruchi` |
| Licence | Our own model. The ImageNet weights come with torchvision (BSD-3-Clause) |

## Data

- `street`: 3,436 sachets in 1,180 packs from the public photos of the detector. 752 of them show one of the 8 brands.
- `clean`: 136 product photos from Open Food Facts (CC BY-SA 3.0).

Every sachet was sorted by eye by one reader (Claude). Details are in the [ML README](../README.md#recognise-brands-by-their-look-ml-04). It has seen **no photo of our mat** and no photo from a shop.

## Results

Cross test: five models, each tested on the fifth of the packs that it never saw ([cross_efficientnet_v2_s.json](../reports/ML-04/cross_efficientnet_v2_s.json)). The app file is trained on all packs with the same recipe.

| | `street` | `clean` |
|---|---|---|
| Right brand (top-1) | 84.8% of 752 | 90.4% of 136 |
| Macro-F1 | 0.843 | 0.801 |
| ECE, after the temperature (0.7782) | 0.008 | 0.034 |
| At confidence ≥ 0.70: named right / wrong / left unknown | 619 / 4 / 129 | 119 / 0 / 17 |
| `other` sachets given a brand at ≥ 0.70 | 55 of 2,684 | none in this set |

With the text reader after the model, as in the app ([with_reader.json](../reports/ML-04/with_reader.json)):

| Street photos, at 0.70 | Named right (of 752) | Wrong brand | `other` sachets given a brand | Names that are right |
|---|---|---|---|---|
| Brand model | 619 (82.3%) | 4 | 55 | 91.3% |
| Text reader alone | 57 (7.6%) | 0 | 2 | 96.6% |
| **Both, as in the app** | **623 (82.8%)** | 4 | 57 | 91.1% |

The ONNX file answers like the trained model: the largest difference in a probability on 40 photos is 0.0000017 ([export.json](../reports/ML-04/export.json)). One pack takes 32 ms on a CPU (median, 2 threads, groups of 16).

## Limits

- **The target of AI-02 (top-1 of at least 90% on packs from shops that the model never saw) is not tested.** There are no shop photos yet.
- **59 of 678 names on street photos are wrong (8.7%)**, 55 of them sachets of other makers that look like ours. Raising `BRAND_CONF_MIN` makes fewer but surer names (95% right at 0.89).
- The labels are by one reader, and some were corrected after looking at the model's answers. The result may be a little too friendly.
- Only 8 brands. Any other brand is `other`, so its weight stays "unattributed".
- It never decides about money. A wrong brand changes which brand's report counts the weight, not what the collector is paid.
