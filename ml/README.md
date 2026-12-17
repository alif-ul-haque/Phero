# Phero ML

Scripts that prepare the data and train the models. The app itself does not import this folder: it only loads the finished model files.

## Build the training set for the plastic detector (ML-01)

From `ml/`, with the backend environment active (Git Bash):

```bash
export PYTHONPATH=src
python -m phero_ml.download   # 2.8 GB into data/raw/, continues after a lost connection
python -m phero_ml.build      # about 2 minutes, writes data/processed/detector/
python -m pytest
```

Images never go into git. The same input always gives the same training set: compare `manifest_sha256` in [reports/ML-01/stats.json](reports/ML-01/stats.json).

| File in `data/processed/detector/` | Use |
|---|---|
| `merged.yaml` | Train on all four datasets |
| `baseline.yaml` | Train on PlasticVision-BD only, for experiment E1. Same test photos as `merged.yaml` |
| `manifest.csv` | Split, session and source file of every photo |

## What is in it

Numbers from [stats.json](reports/ML-01/stats.json), built on 17 Dec 2026.

| Dataset | Files | Without copies | Used |
|---|---|---|---|
| PlasticVision-BD | 15,104 | 6,356 | 6,313 |
| CoxPWD 2025 | 4,195 | 4,195 | 3,644 |
| UGV-NBWASTE | 3,600 | 3,575 | 2,240 |
| BWISD | 14,062 | 5,853 | 1,797 |
| **Total** | **36,961** | **19,979** | **13,994** |

| Class | Train | Val | Test |
|---|---|---|---|
| `sachet_packet` | 3,526 | 454 | 415 |
| `polythene_film` | 3,726 | 661 | 474 |
| `pet_bottle` | 1,562 | 193 | 211 |
| `cup_container` | 1,704 | 204 | 204 |
| `straw_cutlery` | 2,086 | 255 | 257 |
| `other_hard` | 690 | 88 | 104 |
| **Photos** | **11,060** | **1,480** | **1,454** |

## Rules

1. **Labels.** [configs/labelmap.yaml](configs/labelmap.yaml) says what every label becomes. Medicine strips, styrofoam, glass and paper get no box, so the detector learns to ignore them (SRS Appendix B).
2. **Unclear labels.** The whole photo is left out. BWISD calls foil snack packets "Metal" and puts bottles, packets and cups under "Plastic". Without a box, they would teach the detector to ignore real sachets.
3. **Copies.** PlasticVision-BD and BWISD contain turned copies of their photos. We keep the copy with the fewest black corners, because training makes its own copies.
4. **Split by session, not by photo (AI-06).** Photos taken within two minutes of each other stay together, and so do photos that look alike. The build stops if a session is in two splits. This matters: the original split of UGV-NBWASTE has photos with the same source name in training and in test.
5. **Photos without plastic** are limited to 10% of the others.
6. **Rare classes** are shown up to 3 times per round in training. Val and test have every photo once.

## Train the detector, stage 1 (ML-02)

Two YOLO26s models with the same recipe ([configs/det_stage1.yaml](configs/det_stage1.yaml)): `merged` on all four datasets, and `baseline` on PlasticVision-BD only. Both are scored on the same test photos, together and per dataset.

We train on Kaggle with [notebooks/kaggle_det.ipynb](notebooks/kaggle_det.ipynb):

1. Kaggle > Create > New Notebook > File > Import Notebook, and choose the file.
2. On the right: Accelerator **GPU T4 x2**, Internet **On**.
3. **Save Version > Save & Run All (Commit)**. The browser can be closed.
4. Download `phero_det_stage1.zip` from the **Output** tab. It holds the weights and the scores.

On a computer with a graphics card: `python -m phero_ml.train_det merged`, then `baseline`. After a stop, the same command goes on from the last epoch. Windows needs more than 16 GB of RAM for this: on our PC with an Intel Arc B580, most tries ran out of memory.

Weights (`*.pt`) never go into git.

### Result

Trained on 17 Dec 2026, 40 epochs each, on the training set of `stats.json` (same SHA-256). mAP@0.5 on the test photos, from [reports/ML-02/](reports/ML-02/):

| Test photos | Photos | `baseline` | `merged` |
|---|---|---|---|
| PlasticVision-BD | 633 | 0.911 | 0.912 |
| CoxPWD 2025 | 404 | 0.681 | 0.902 |
| UGV-NBWASTE | 237 | 0.543 | 0.794 |
| BWISD | 180 | 0.691 | 1.000 |
| **All** | **1,454** | **0.673** | **0.884** |
| All, without `other_hard` | 1,454 | 0.808 | 0.917 |

How to read it:

- **Compare the last row.** PlasticVision-BD has no `other_hard` items, so the baseline can only get 0 there, which pulls its average down.
- On its own dataset the baseline is just as good. More datasets help on **other** photos.
- The baseline is much weaker on photos from other sources. The same can happen to `merged` on our mat, which it has never seen. That is why we need mat photos.
- The 1.000 on BWISD is an easy test, not a perfect model: 109 of the 180 photos come from one evening, and the photos taken on the same table shortly before are in training.

## Export the detector (ML-03)

Needs the training tools: `pip install -e ".[train]"`.

```bash
python -m phero_ml.export_det runs/merged/weights/best.pt --score
```

This writes `ml/models/detector/model.onnx`, the file that the app loads, and `reports/ML-03/export.json`. It runs the original and the ONNX file on 20 test photos and stops if they find different items. `--score` also tests the ONNX file on all test photos, because the app uses another output of YOLO26 than the training scores do.

Result for stage 1: the same 85 items on 60 photos, with boxes at most 0.0003 pixels apart. On all test photos the ONNX file has an mAP@0.5 of 0.862, against 0.884 in training.

```bash
python eval/eval_det.py   # backend environment, about 6 minutes
```

This scores the detector **as the app uses it**, with one confidence limit, and writes [reports/ML-03/in_app.json](reports/ML-03/in_app.json). It finds 82.9% of the items with the right class, and 85.9% of its boxes are right. On the validation photos a limit of 0.40 is slightly better than our 0.25 (F1 0.781 and 0.774). We keep 0.25 until we can choose it on mat photos.

Data, scores and limits are in the [model card](models/detector.md).

**For stage 2:** set `degrees` and `perspective` to 0. Turning a photo by a few degrees makes the label boxes 7 to 9% bigger, and the detector has learned to draw boxes that are too big.

## Model files for the app

```bash
python -m phero_ml.fetch_models                # into ml/models/
python -m phero_ml.fetch_models --to /models   # into another folder
```

[models/manifest.json](models/manifest.json) lists every file with its source, fixed version and SHA-256. A file with another SHA-256 is refused. It holds the search model of the EPR assistant, the text models of the brand reader, and our own detector, which is a file in a GitHub release.

## Read brand names from packs (ML-05)

```bash
python eval/eval_ocr.py   # from ml/, backend environment, under a minute
```

We looked at 270 sachets from the public photos and wrote down the brand that a person can see ([eval/ocr_packs.csv](eval/ocr_packs.csv)). 120 of them (`dev`) were used to choose the settings. The other 150 (`test`) were labelled before the reader saw them. Result in [reports/ML-05/brand_ocr.json](reports/ML-05/brand_ocr.json):

| `test` packs | Number | Named correctly |
|---|---|---|
| Name in Latin letters | 37 | 11 (30%) |
| Name only in Bangla letters | 20 | 0 |
| No readable name | 93 | none was given a name |

**No pack got a wrong brand.** One pack takes about 0.12 seconds (median, 2 threads).

- We planned to use Tesseract. In a first try on the `dev` packs it read none of the 18 names that we looked for, and needed 3 to 9 seconds for a pack. PaddleOCR's small models read text at any angle and run in the ONNX Runtime that we already use.
- The reader does not know Bangla letters, and it misses decorated logos. Both are the job of the brand model (ML-04).
- Rules against wrong names: short names need a second word ("SUN" was read on a dirty ZISUN pack), and a name must be 90% the same (Kurmure and Kurkure are two brands). A product name is no proof either: two companies sell "Lexus" biscuits.
- The packs were labelled by one reader (Claude, from the photos). `eval/ocr_lexicon.csv` was written with these packs in view, so a real lexicon may fit less well.

## Test the EPR assistant (E6, AG-08)

From `backend/`, with a database that has the clauses in it (see the [AI README](../backend/src/phero/infrastructure/ai/README.md)):

```bash
python ../ml/eval/eval_qa.py --provider cache --name no-model
python ../ml/eval/eval_qa.py --provider ollama --name qwen2.5-7b --budget 60
```

- [eval/epr_golden.jsonl](eval/epr_golden.jsonl) holds 58 questions: 38 `dev` questions that we used while building, and 20 `test` questions that we wrote afterwards. Only the `test` score tells how good the assistant is.
- `refs` are the right clauses, `say` the numbers and `match` the words that must be in the answer.
- Results with all answers are in [reports/E6/](reports/E6/). **Read the answers too.** Our first score was 92%, but two "correct" answers said the opposite of the law. That is why `match` exists.
- After the first `test` run we corrected one wrong pattern in `plan-bn` and stopped the model from choosing a plastic category that the question does not name. Both were run again.
- The first version of this test used clauses from news reports. Its scores cannot be compared with these.

## Known limits

- These are street and beach photos, not our mat. Real accuracy can only be measured on mat photos (ML-03, E1).
- In UGV-NBWASTE often only the main item has a box. Other plastic in the background has none, which teaches the detector a wrong lesson now and then.
- File names in PlasticVision-BD have no time. Two photos of one item from different sides can be in two splits if they do not look alike.
- `other_hard` is the smallest class, and some of its items (light switches, buckets) are not packaging.
- Photos are at most 640 pixels wide, so very small items are hard to see.
