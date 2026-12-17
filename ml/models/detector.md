# Model card: plastic detector, stage 2

| | |
|---|---|
| Version in the app | `detector-0845c567d8e8` (start of the file's SHA-256) |
| Task | Find every plastic item in a photo: a box, one of six classes and a confidence |
| Model | YOLO26s (Ultralytics 8.4.243), started from COCO weights, 960 x 960 pixels, 38 MB ONNX file |
| Trained | 17 Dec 2026 on Kaggle (Tesla T4), 40 epochs, 380 minutes, run `mats960` of this [recipe](../configs/det_stage2.yaml) |
| Licence | AGPL-3.0, like the YOLO26 weights it started from |

## Data

- 13,994 photos from four public Bangladeshi datasets: 11,060 for training, 1,480 to choose the best epoch, and 1,454 only for this test.
- 4,800 artificial mats, made from single items of these photos: 4,000 for training, 400 to choose the best epoch and 400 for this test.

Details are in the [ML README](../README.md). It has seen **no real photo of our mat** yet.

## Results

As the app uses it (ONNX file, confidence of at least 0.25, box overlap of at least 0.5), from [in_app_mats960.json](../reports/ML-03/in_app_mats960.json) and [taco_mats960.json](../reports/ML-08/taco_mats960.json):

| Test photos | Photos | Items | Found with the right class | Stage 1 |
|---|---|---|---|---|
| Real photos from the four datasets | 1,454 | 1,665 | 85.4% | 82.9% |
| Those with 4 or more items | 26 | 170 | 50.6% | 48.2% |
| Artificial mats | 400 | 3,807 | 87.4% | 5.0% |
| TACO, a source never used for training | 125 | 604 | 15.9% | 8.0% |

On the 1,454 real photos it misses 12.3% of the items and gives 2.4% a wrong class. 84.6% of its boxes are right. The training score, mAP@0.5 on the same photos, is 0.885 ([mats960.json](../reports/ML-03/mats960.json)).

| Class | Items | Found with the right class |
|---|---|---|
| `pet_bottle` | 211 | 95% |
| `cup_container` | 204 | 93% |
| `sachet_packet` | 415 | 89% |
| `straw_cutlery` | 257 | 88% |
| `polythene_film` | 474 | 78% |
| `other_hard` | 104 | 68% |

## Limits

- **The target of AI-01 (mAP@0.5 of at least 0.75 on mat photos from other shops) is not tested.** There are no real mat photos yet.
- **It is weak on photos from other places.** On TACO it finds only 15.9%. These are outdoor photos from other countries, so this is not the accuracy to expect on the mat, but 85.4% is not either.
- **The score on artificial mats is too friendly.** The same program drew the mats for training and for testing. On the 26 real crowded photos it finds only half of the items.
- Clear bags and films are the weakest common class: more than one in five is missed or mixed up.
- The BWISD photos are an easy test. 109 of its 180 test photos come from one evening, and the photos taken on the same table shortly before are in training.
- It knows no brands. That is the job of another model (ML-04).

The detector never decides about money. When it fails, a person checks the drop-off.
