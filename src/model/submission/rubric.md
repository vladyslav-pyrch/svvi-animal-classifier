---
type: rubric
---
# Assignment 2 · evidence for all 20 points

By **Vladyslav Pyrch**

Use the visible [assignment pages](<../Zadanie č.2 1.pdf>) as the grading source. Page 4 and page 5 specify the documentation evidence. The [example](<../Príklad dokumentácie zadania č.2 1.pdf>) illustrates section order, readable figures and comparisons. Its measurements, class choices and sample code are not project evidence.

Use the Slovak headings below in order. In the working copy add a run ID, evidence path and final figure or page for **each** row. The three rows for task 2 total 2 points. Task 10 grades the document as a whole.

| Task | Points | Required evidence and check |
|---|---:|---|
| 1. Dataset | 0.5 | Name and link the data source. Show several images and counts by class for every split. The brief requires at least four classes and approximately equal training counts. The [80/10/10 split](../docs/dataset.md) preserves natural proportions across ten classes. Disclose the unequal counts and keep the original equal-count run as evidence. |
| 2. Trénovanie CNN | 1 | Screenshot training code, print `class_indices`, test probability rows from `predict(test_set)`, their argmax indices and `summary()`. For train and test directory generators use `class_mode='categorical'` and `shuffle=False`. Use one output per class, softmax and `categorical_crossentropy`. Check prediction row order against filenames. |
| 2a. Graf priebehu trénovania | 0.5 | Supply a labeled training and validation accuracy curve against epoch from actual history. Discuss divergence or convergence. Keep loss curves when useful. |
| 2b. Vizualizácia siete | 0.5 | Provide a legible network diagram with legend, e.g. a VisualKeras layered view. Reconcile layers with the summary. |
| 3. Testovanie obrázka z každej triedy | 0.5 | Run one separate image per class through the same preprocessing. Show images and raw prediction vectors. |
| 4. Výpis názvu predikovanej triedy | 0.5 | Show a code screenshot and the resulting names from argmax and the saved index mapping. |
| 5. Obrázok s predikciou | 0.5 | Show a code screenshot and actual images with predicted text drawn into them. Distinguish truth from prediction. |
| 6. Presnosť, konfúzna matica a klasifikačný report | 1 | Capture evaluation loss and accuracy, independent accuracy score, labeled confusion matrix and per-class classification report. Comment on actual errors, support and interpretation. |
| 7. Uloženie, načítanie a kompilácia siete | 1 | Capture the saved JSON and HDF5 together in File Explorer, alongside the reload output, recompilation and loaded network summary. Confirm the new instance is used. The student supplies the folder capture. |
| 8. Tri experimenty | 9 | For each additional variant explain exactly which parameters changed, from what to what, why and with what goal. Include each summary, curves, unique model and trained weights. Retain the baseline for comparison. |
| 9. Vyhodnotenie experimentov | 2 | Present result screenshots and compare confusion matrices, accuracy and training times with units on the same split. Interpret trade-offs and limits in words. |
| 10. Dokumentácia | 3 | Chronological numbered headings, legible proof for each item, short evaluations of results and training behavior, conclusion and an accurate AI-use declaration. |

The [baseline record](../docs/baseline.md) traces tasks 1–7 to the prepared split and the saved network. The [experiment record](../docs/experiments.md) covers tasks 8–9 for `compact`, `gap` and `flip` against the same baseline. The earlier equal-count training run is a separate comparison for task 1. Check task 10 across the complete paper.

### Current paper and hand-in files

The local combined paper is `submission/output/hand-in/Zadanie-2-CNN.pdf`. Sections 1–7 cover the original baseline on pages 1–12, section 8 covers the three experiments on pages 13–19 and section 9 compares them on pages 20–23. Sections 9.4–9.10 on pages 24–30 integrate the [second experimental series](../docs/resolution.md) using `flip64`, `flip128` and `deep160`. They cover the controlled settings, layer summaries, learning curves, validation selection, test metrics, per-class results, time and final conclusion. Page 31 records sources, the runtime, reproduction steps for both series and AI assistance. The local `submission/output/report/outline.md` maps each criterion to its evidence. The 13-page baseline draft and code snapshots in `submission/output/baseline/` remain historical references.

Page 11 includes the student's actual `submission/output/baseline/screens/explorer.png` with `baseline.json` and `baseline.hdf5` visible together. Preserve this capture when regenerating the report. If the underlying run changes, renew the screenshot and inspect that page again.

The local `hand-in/` directory holds the combined paper, eight Python source files and seven JSON/HDF5 pairs. A separate full-screen screenshot with project code visible in the IDE is still required. Review the unequal training counts against task 1 before hand-in. The point total is a completeness check. Awarded points depend on evaluation. Follow [the individual file requirements](../sumbition-requirements.md) and check `submission/output/check.md` before submitting.
