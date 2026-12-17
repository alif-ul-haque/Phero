# Model card: plastic detector, stage 1

| | |
|---|---|
| Version in the app | `detector-257b9228a82d` (start of the file's SHA-256) |
| Task | Find every plastic item in a photo: a box, one of six classes and a confidence |
| Model | YOLO26s (Ultralytics 8.4.243), started from COCO weights, 640 x 640 pixels, 38 MB ONNX file |
| Trained | 17 Dec 2026 on Kaggle (Tesla T4), 40 epochs, 132 minutes, [recipe](../configs/det_stage1.yaml) |
| Licence | AGPL-3.0, like the YOLO26 weights it started from |

## Data

13,994 photos from four public Bangladeshi datasets: 11,060 for training, 1,480 to choose the best epoch, and 1,454 only for this test. Details are in the [ML README](../README.md). It has seen **no photo of our mat** yet.

## Results on the 1,454 test photos

As the app uses it (ONNX file, confidence of at least 0.25, box overlap of at least 0.5), from [in_app.json](../reports/ML-03/in_app.json):

- It finds 82.9% of the 1,665 items with the right class. It misses 14.7%, and gives 2.5% a wrong class.
- 85.9% of its boxes are right.

| Class | Items | Found with the right class |
|---|---|---|
| `pet_bottle` | 211 | 91% |
| `cup_container` | 204 | 91% |
| `straw_cutlery` | 257 | 87% |
| `sachet_packet` | 415 | 86% |
| `polythene_film` | 474 | 74% |
| `other_hard` | 104 | 67% |

mAP@0.5 of the same ONNX file is 0.862 ([export.json](../reports/ML-03/export.json)).

## Limits

- **The target of AI-01 (mAP@0.5 of at least 0.75 on mat photos from other shops) is not tested.** These are street, beach and table photos, mostly with one or two items. A mat with twenty items is harder.
- **Many items in one photo are a problem.** On the 26 real test photos with four or more items it finds only 48.2% of them. On 400 artificial mats it finds 5.0% ([in_app_mats.json](../reports/ML-03/in_app_mats.json)). Artificial mats are not real ones, but the warning is clear: stage 2 must come before real use.
- Clear bags and films are the weakest common class: one in four is missed or mixed up.
- The boxes are about 5% too wide and 6% too high (median of a sample). The recipe turns photos by up to 10 degrees, and a straight box around a turned box is bigger. That step alone makes boxes 7 to 9% bigger. Stage 2 should train without it.
- The BWISD score (mAP@0.5 of 1.00) is too good to mean much. 109 of its 180 test photos come from one evening, and the photos taken on the same table shortly before are in training.
- It knows no brands. That is the job of another model (ML-04).

The detector never decides about money. When it fails, a person checks the drop-off.
