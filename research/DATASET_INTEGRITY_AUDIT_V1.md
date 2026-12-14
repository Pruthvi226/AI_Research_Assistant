# Dataset integrity and evaluation-scope audit

**Date:** 15 December 2026. This is a source/artifact review; this continuation did not read any previously held-out qrels or reopen a previous final evaluation.

| Dataset / source | Local evidence and intended task | Leakage / partition status | Permitted claim |
| --- | --- | --- | --- |
| SciFact | Frozen protocol, split manifest, one-pass test ranking archive and `scifact-acquisition-test-v1.json` are tracked. | The 300-query official test was observed in the earlier branch; 91 evidence papers and two normalized queries overlap train/test, with more cross-partition links documented. | Historical exploratory retrieval result only; no clean paper-disjoint generalization. Do not tune on this test. |
| ArguAna | Tracked protocol, 1,406-query/8,674-document run archive, split manifest and fixed-action report. Private local corpus/qrels are ignored under `.codex-test`. | Prior grouped split was constructed using qrel-connected components. Its 140-query test was observed in Scientia 4. The new EAR analysis filters to train/validation IDs only. | Historical test result remains descriptive; new EAR numbers are development-only. |
| NFCorpus | Grouping blocker and manifest tracked. | 3,214 of 3,237 queries form a single evidence-connected component under the chosen grouping, leaving no valid independent test. | No retrieval metrics; no claim of NFCorpus performance. |
| QASPER | Official replay and answer/evidence reports are tracked. | Official 1,451-question test outputs are already observed. The newer uncertainty diagnostic is dev-only and its confidence target is reference answer token-F1, not semantic factuality. | Preserve reported QA results and coverage trade-off; no human factuality or fresh-test claim. |
| SciFact-Open | Existing cited/retrieved-evidence model reports and restricted cohort audit are tracked. | Existing test-like judged evidence outputs were observed. Judged labels are support/contradiction-focused; true-neutral population coverage is absent. | Restricted label-set evaluation only; no full-corpus open-world verification claim. |
| MuLMS-Img | Existing caption association reports, protocols and rights notes are tracked. | Published positive associations; unlisted items are unjudged. Existing query population is partly caption-informed. | Known-target diagnostic only; not an independent human relevance judgment study. |
| Rights-screened PMC figures | Existing pilot and expanded replay contain a small individually rights-reviewed gallery with per-asset provenance. | Five-paper/13-figure expansion; queries are partly caption-informed. Original figure assets/review materials are private/local. | Exploratory gallery comparison; no broad visual retrieval or independent-query generalization claim. |
| SciDocs, TREC-COVID and additional biomedical benchmarks | No authorized local data/checkpoints identified in the tracked artifact inventory or ignored `.codex-test` tree. | No source package or unused clean partition available locally. Shell network access and Kaggle access are unavailable. | Not evaluated in this continuation. |

## Non-leakage boundary for the latest experiment

The development-oracle, EAR trainer and EAR evaluator restrict qrel/ranking rows to ArguAna train and validation query IDs from the existing split manifest. The outputs explicitly set `test_partition_labels_read=false` and `calibration_partition_labels_read=false`. The existing ArguAna test result remains historical and was not used for the new model. The new validation was already used for prior action selection and for EAR early stopping; therefore it is exploratory, not confirmatory.

No repartitioning of previously observed SciFact, ArguAna, QASPER or SciFact-Open results can create a new independent confirmatory test. For future work, choose a fresh benchmark or cross-domain protocol before accessing its labels. Standard fixed-corpus retrieval can share a corpus while keeping query qrels separate; source-paper-disjoint transfer is a different and stronger claim and should be evaluated separately.

## Provenance boundary

The machine-local ArguAna dataset and model files remain ignored/private; the public research tree contains existing ranking archives, split/protocol manifests, aggregate reports, code and checksums. The [artifact manifest](ARTIFACT_MANIFEST.json) records tracked file identity and local-only checkpoint hashes. The new audit intentionally contains no private qrels, raw credentials or private document text.


## NFCorpus train/dev follow-up

For the bounded Transformer run, only `qrels/train.tsv` and `qrels/dev.tsv` were read. They contain 2,590 and 324 distinct query IDs respectively, with zero query overlap; the corpus is shared, as required by standard fixed-corpus retrieval. The shared corpus contains 3,633 documents. Official test qrels were not opened. Train/dev positive evidence may overlap across query partitions, so this experiment does not support paper-disjoint generalization. The dev set was used to select the checkpoint and is exploratory rather than confirmatory. Input file SHA-256 values and exact counts are in [`nfcorpus-transformer-cupy-v1.json`](reports/nfcorpus-transformer-cupy-v1.json).
