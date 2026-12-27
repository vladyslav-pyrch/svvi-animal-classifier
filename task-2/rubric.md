---
type: rubric
---
# Assignment 2 · evidence for all 20 points

By **Vladyslav Pyrch**

Use the visible [assignment pages](<../src/model/Zadanie č.2 1.pdf>) as the grading source. Page 4 and page 5 specify the documentation evidence. The [example](<../src/model/Príklad dokumentácie zadania č.2 1.pdf>) illustrates section order, readable figures and comparisons. Its measurements, class choices and sample code are not project evidence.

Use the Slovak headings below in order. In the working copy add a run ID, evidence path and final figure or page for **each** row. The three rows for task 2 total 2 points. Task 10 grades the document as a whole.

| Task | Points | Required evidence and check |
|---|---:|---|
| 1. Dataset | 0.5 | Name and link the data source. Show several images and counts by class for every split. The brief requires at least four classes and approximately equal training counts. Show class counts after deduplication and the boundaries between groups of frames. |
| 2. Trénovanie CNN | 1 | Screenshot training code, print `class_indices`, test probability rows from `predict(test_set)`, their argmax indices and `summary()`. For train and test directory generators use `class_mode='categorical'` and `shuffle=False`. Use one output per class, softmax and `categorical_crossentropy`. Check prediction row order against filenames. |
| 2a. Graf priebehu trénovania | 0.5 | Supply a labeled training and validation accuracy curve against epoch from actual history. Discuss divergence or convergence. Keep loss curves when useful. |
| 2b. Vizualizácia siete | 0.5 | Provide a legible network diagram with legend, e.g. a VisualKeras layered view. Reconcile layers with the summary. |
| 3. Testovanie obrázka z každej triedy | 0.5 | Run one separate image per class through the same preprocessing. Show images and raw prediction vectors. |
| 4. Výpis názvu predikovanej triedy | 0.5 | Show a code screenshot and the resulting names from argmax and the saved index mapping. |
| 5. Obrázok s predikciou | 0.5 | Show a code screenshot and actual images with predicted text drawn into them. Distinguish truth from prediction. |
| 6. Presnosť, konfúzna matica a klasifikačný report | 1 | Capture evaluation loss and accuracy, independent accuracy score, labeled confusion matrix and per-class classification report. Comment on actual errors, support and interpretation. |
| 7. Uloženie, načítanie a kompilácia siete | 1 | Capture the saved JSON and HDF5 together in File Explorer, alongside the reload output, recompilation and loaded network summary. Confirm the new instance is used. Use a real capture of the new files. |
| 8. Tri experimenty | 9 | For each additional variant explain exactly which parameters changed, from what to what, why and with what goal. Include each summary, curves, unique model and trained weights. Retain the baseline for comparison. |
| 9. Vyhodnotenie experimentov | 2 | Present result screenshots and compare confusion matrices, accuracy and training times with units on the same split. Interpret trade-offs and limits in words. |
| 10. Dokumentácia | 3 | Chronological numbered headings, legible proof for each item, short evaluations of results and training behavior, conclusion and an accurate AI-use declaration. |

## Evidence in the reviewed edition

The [run record](results.json) and [reproduction guide](README.md) accompany the 12-page Slovak PDF. The local review in `output/check.md` maps each row to a specific artifact and page.

| Report pages | Evidence |
|---|---|
| 1 | Task 1. Class examples, counts, frame ranges, exclusions and the dataset link. |
| 2–3 | Task 2. Code, ordered predictions, summary, learning curves and the VisualKeras diagram. |
| 4–5 | Tasks 3–5. Individual vectors, name lookup, annotated images and a misclassification sequence. |
| 6–7 | Tasks 6–7. Metrics, matrix, class report, real File Explorer view and restored model summary. |
| 8–10 | Task 8. Filters, kernel and hidden-width experiments with summaries, settings, curves and paired file names. |
| 11–12 | Tasks 9–10. Accuracy, times, four matrices, repeated errors, limits, conclusion, AI use and references. |

Use the [submission instructions](../src/model/sumbition-requirements.md) to check individual files. A review of these materials does not establish a grade or confirm submission.
