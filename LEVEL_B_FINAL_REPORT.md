# Level B scientific validation

**Decision — Level B remains open. Keep BM25 as the retrieval default and experimental models disabled in the default serving profile.** This continuation starts from Level A commit `4b06a09e`.

| Workstream | Verified evidence | Remaining gate |
| --- | --- | --- |
| B1 · Data rights and sampling | Restored the nine-figure, three-paper PMC seed with frozen rights and image hashes. It contains 4 train, 1 validation, and 4 test figures and no calibration partition. SciFact source checksum matched the original distribution. The new split manifest freezes claim and paper IDs. | The pilot now covers 13 figures across five papers. Expand independent coverage and continue the per-figure rights and lineage audit. Freeze paper-disjoint development, calibration and final evaluation for the intended modality comparisons. |
| B2 · Independent review | Restored the existing M3-R01 and M3-R02 blinded packets and M3-ADJ01 adjudicator configuration. The MuLMS analysis reuses published known-target associations. | Assign both reviewers and an adjudicator. Lock independent returns before adjudication and calculate agreement on the locked exports. Primary graded relevance, OCR reference transcription, extraction bounds and QA semantic judgments remain open. |
| B3 · Multimodal retrieval | Reran Tesseract 5.3.4 on all 9 checksum-verified figures. Eight yielded text. Paired analysis of the existing MuLMS caption runs gives the rank transitions below. | Five matched modes ran on the 9- and 13-figure galleries. A powered independent query set, reference transcriptions, OCR CER/WER and graded relevance remain open. |
| B4 · Claims | Ran a new paper-disjoint lexical cited-document diagnostic. Macro F1 was 0.4064, with a 95% cluster bootstrap interval of 0.3515–0.4603. Majority baseline was 0.1925. Temperature scaling worsened Brier score from 0.6436 to 0.6662 and ECE from 0.0483 to 0.0826. | A new three-seed DeBERTa campaign and two-class held-out SciFact-Open evidence evaluation are recorded below. Three-class held-out and full-corpus retrieval verification remain open. The original DeBERTa results remain historical. |
| B5 · Scientific QA | Reproduced the official QASPER development extractive baseline on 1,005 questions across 281 papers. Answer F1 was 0.1130, Evidence F1 0.1792, and coverage 97.0%. | Grounded generation and model-scored citation alignment are evaluated below. Independent semantic and unsupported-claim judgments remain open. |
| B6 · Manuscript | Added the measured results, negative findings and limitations to the manuscript. | Complete the independent research gates before a scientific release. |

## Interpretation

On MuLMS, dense captions gained 12 known targets at rank 1 and lost 13 relative to BM25. Both hit for 29 queries and neither hit for 22. At rank 5, dense gained six and lost one. MRR@10 moved from 0.706 to 0.685. The paired 95% intervals for dense minus lexical span −0.132 to 0.118 at rank 1 and 0.000 to 0.145 at rank 5. The gallery has 43 candidates and 76 queries. Unlisted pairs are unjudged, and query bootstrap intervals may understate uncertainty from paper clustering. [Lexical associations](research/reports/m3-mulms-annotation-diagnostic.json) · [Dense report](research/reports/m3-mulms-dense-caption.json) · [OCR rerun](research/reports/level-b-pmc-ocr-readback.json)

SciFact uses the original train pool after excluding 272 claims whose normalized text or cited/annotated papers overlap official dev. Connected claim/paper groups yield 441 train, 40 validation, and 56 calibration claims. The retrospective evaluation has 300 claims and 340 cited-document pairs, bootstrapped in 247 connected groups. Paper and normalized-claim overlaps are zero across the four partitions. Calibration used 59 pairs and selected a temperature of 0.361. The report includes per-class scores and risk–coverage curves for both confidence settings. Official dev was previously scored in Level A and the official test archive lacks public gold labels for claim classification. This run uses the publisher's cited-document candidate construction. It assigns no labels to unjudged retrieved documents. [Frozen IDs](research/corpora/scifact-level-b-splits.json) · [Claim results](research/reports/level-b-scifact-lexical.json) · [SciFact data terms](research/M3_PROTOCOL.md)

QASPER results by reference agreement:

| References | Questions | Answer F1 | Evidence F1 | Coverage |
| --- | ---: | ---: | ---: | ---: |
| Answerable | 870 | 0.1151 | 0.1911 | 97.7% |
| Unanswerable | 60 | 0.0500 | 0.0500 | 95.0% |
| Mixed | 75 | 0.1384 | 0.1441 | 90.7% |

The extractive system answered 57 of 60 unanimously unanswerable questions. Scores use the reviewed official evaluator and its best-reference rule. [QA results](research/reports/level-b-qasper-dev.json) · [QASPER data card](research/data_cards/QASPER_PILOT.md)

## Corpus decisions and sample sizes

PMC systematic acquisition uses the authorized cloud channel and figure-level review of third-party credits. SciOL is a candidate training source subject to per-item provenance and license verification. MuLMS annotations support the existing association diagnostic. The underlying MuLMS image rights remain unresolved for matched visual evaluation. SciFact-Open is a candidate for retrieved-evidence evaluation with pooled judgments. Preserve the distinction between unjudged documents and assessed negatives. QASPER published judgments support reference-based scores, with new independent review needed for semantic and citation conclusions about generated answers. [PMC copyright notice](https://pmc.ncbi.nlm.nih.gov/about/copyright/) · [SciOL and MuLMS-Img paper](https://openaccess.thecvf.com/content/WACV2024/html/Tarsi_SciOL_and_MuLMS-Img_Introducing_a_Large-Scale_Multimodal_Scientific_Dataset_and_WACV_2024_paper.html) · [Existing external judgment audit](docs/upgrade/M3_EXTERNAL_JUDGMENTS.md)

A 95% interval with a ±5 percentage point half-width for a binary rate requires about 385 independent judgments under worst-case variance. For a paired 10-point change in Hit@1 and 30% discordance, the normal approximation gives about 233 independent queries at 80% power and two-sided 5% alpha. With four queries per paper and a planning intrapaper correlation of 0.20, the design effect is 1.6, giving 373 queries, rounded to 94 papers of four queries. Estimate clustering and discordance from a separate pilot before freezing the sample. For class-specific claim recall, budget by evaluable cases per class and plan separately for the rarer contradiction label. The current 7 contradiction calibration pairs illustrate the uncertainty. These calculations are design targets.

## Recovery and rerun

Restore the approved private checkpoint using `python scripts/kaggle_checkpoints.py restore <new-directory>`. That procedure verified all 86 files from version 10 during this continuation. Keep raw abstracts, source figures, review packets and unreviewed outputs off the public branch. Scientific outputs here contain IDs, hashes and aggregate or per-query scores.

```sh
mkdir -p .codex-test/research
curl -fL https://scifact.s3-us-west-2.amazonaws.com/release/latest/data.tar.gz \
  -o .codex-test/research/scifact-original.tar.gz
python scripts/level_b_scifact.py .codex-test/research/scifact-original.tar.gz \
  research/corpora/scifact-level-b-splits.json --report /tmp/scientia-claims-rerun.json
python scripts/ocr_pmc_pilot.py <restored-directory>/corpora/pmc-figure-pilot /tmp/scientia-ocr-rerun.json
curl -fL https://qasper-dataset.s3.us-west-2.amazonaws.com/qasper-train-dev-v0.3.tgz \
  -o .codex-test/research/qasper-train-dev.tgz
curl -fL https://raw.githubusercontent.com/allenai/qasper-led-baseline/main/scripts/evaluator.py \
  -o .codex-test/research/qasper-evaluator.py
```

Use scikit-learn 1.6.1 for the lexical rerun. For QASPER copy `configs/qasper_level_b.yaml`, change only `output` to a fresh path, and run `python scripts/lab.py evaluate --config <copy>`. The runners verify the input hashes. The QA config hash records the output setting, and timing fields vary by run.

## GPU claim verification and calibration

Three seeds fine-tuned the 142-million-parameter DeBERTa-v3-small NLI model on Tesla T4 GPUs. The training protocol used 488 cited-document pairs, 42 validation pairs and 59 separate calibration pairs. The selector ranked abstract sentences by claim overlap and concatenated up to three for scoring. Training positives could use annotated rationale sentences. Class-weighted loss and the hardest cited neutral per claim dropped 20 lower-overlap neutral pairs. The audit excludes conflicting annotations and keeps unjudged retrieved candidates out of training. No independent false-negative review was available. The released model was pinned at revision `fa2804872c3b4bd748f38c0185cc85775361e735`. [Pretrained model card](https://huggingface.co/cross-encoder/nli-deberta-v3-small)

| Method | SciFact dev cited macro F1 (95% CI) | SciFact dev retrieved judged macro F1 | SciFact-Open cited macro F1 | SciFact-Open pooled macro F1 | SciFact-Open retrieved known-evidence macro F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Existing lexical classifier | 0.406 (0.351–0.460) | — | 0.377 | 0.391 | 0.281 |
| Frozen DeBERTa | 0.521 (0.461–0.572) | 0.476 | 0.453 | 0.637 | 0.630 |
| Fine-tuned seed 13 | 0.693 (0.631–0.745) | 0.660 | 0.713 | 0.836 | 0.796 |
| Fine-tuned seed 29 | 0.671 (0.606–0.727) | 0.622 | 0.741 | 0.816 | 0.802 |
| Fine-tuned seed 41 | 0.681 (0.620–0.734) | 0.687 | 0.725 | 0.825 | 0.783 |

The dev lexical reference was 0.406 on 340 cited pairs. The NLI run deduplicated one repeated cited pair and scored 339. Dev retrieval found known evidence for 153 of 188 evidence-bearing claims and scored 229 judged candidate pairs. Fine-tuning took 26–28 seconds per seed. Warm model-forward median/p95 was approximately 2.6–2.7/3.3–3.4 milliseconds per pair in batches of 16. The reports record per-class precision, recall, confusion matrices, clustered intervals, CUDA memory and source/checkpoint hashes. [Frozen report](research/reports/level-b-scifact-nli-frozen.json) · [Seed 13](research/reports/level-b-scifact-nli-seed-13.json) · [Seed 29](research/reports/level-b-scifact-nli-seed-29.json) · [Seed 41](research/reports/level-b-scifact-nli-seed-41.json)

The separate SciFact-Open cohort (118 claims, 299 evidence pairs) freezes claim IDs, evidence provenance and paper groups. It filters overlaps with fitting, calibration and retrospective evaluation by claim ID or normalized text, and paper ID, title or abstract. The candidate index contains 11,622 papers. It retrieved known evidence for 75 of 118 claims and recovered 110 judged evidence pairs in 1,180 candidates. This is a pooled-candidate experiment. SciFact-Open supplies positive and negative *stance* evidence for this cohort, with unjudged document pairs excluded from classification. The score averages support and contradiction; neutral predictions count as misses and true-neutral recall remains unmeasured. The full 500,000-paper retrieval benchmark and non-exact paper alias review remain open. [Publisher protocol](https://github.com/dwadden/scifact-open/blob/main/doc/data.md) · [Frozen cohort](research/corpora/scifact-open-level-b-test.json) · [Held-out neural results](research/reports/level-b-scifact-open-neural.json) · [Held-out lexical comparison](research/reports/level-b-scifact-open-lexical.json)

The prior lexical temperature was 0.361, which sharpened confidence on the small calibration split and worsened Brier and ECE on retrospective dev. This suggests a confidence mismatch between the fit and evaluation partitions. The calibration set had just seven contradiction examples, limiting class-specific diagnosis. The neural checkpoints had the opposite pattern. Temperature scaling reduced ECE from 0.216–0.264 to 0.040–0.058 across the three seeds, Brier from 0.479–0.543 to 0.398–0.424 and NLL from 1.129–1.373 to 0.693–0.732. Regularized logistic calibration also improved the fine-tuned checkpoints over raw probabilities but trailed scalar temperature scaling on these three metrics. Each calibrator was fit only on the calibration set. Risk–coverage curves are in the seed reports. Keep current deployment and abstention settings pending held-out confidence evaluation.

## Matched figure retrieval

The gallery expanded to 13 individually reviewed figures from five PMC papers. Four additional figures came from PMC7561171 and PMC10734976. The manifest preserves source URLs, hashes, credit and figure-level inclusion decisions. Attribution and license details accompany the assets in the private checkpoint. The experimenter wrote one caption-informed query per figure before ranking. All five modes used the same query and gallery bytes. [Rights review](research/corpora/pmc-figure-expansion/review.json) · [Source provenance](research/corpora/pmc-figure-expansion/sources.json) · [Expanded report](research/reports/level-b-figure-expanded-replay.json)

| Mode | Expanded Hit@1 | Expanded MRR |
| --- | ---: | ---: |
| Caption BM25 | 0.923 | 0.962 |
| Dense caption MiniLM | 1.000 | 1.000 |
| OCR BM25, actual Tesseract | 0.308 | 0.417 |
| LAION CLIP | 0.615 | 0.753 |
| Equal reciprocal-rank fusion | 0.769 | 0.885 |

The report includes Hit@3/5, timings and paired paper-bootstrap MRR differences. Caption wording informed the questions, and five paper clusters provide weak precision. OCR CER/WER and semantic relevance remain pending an independent query and judgment set with matching transcriptions. BM25 remains the default.

## Grounded QASPER development diagnostic

An answer-type classifier and section-aware lexical shortlist fed a MiniLM cross-encoder. FLAN-T5-small generated answers from the top three reranked paragraphs. On the previously scored 1,005-question dev split, generation reached **0.179 Answer F1** and **0.260 Evidence F1** at **90.1% coverage**. At the same 87.4% question mask, generation scored 0.181/0.273 against extraction at 0.128/0.196. The dev answer-type classifier was 38.2% accurate across unanimous reference types and the mixed category. The confidence model fit on separate training papers yielded ECE 0.027 and Brier 0.126 for best-reference answer F1 ≥0.5. A threshold of 0.25 cut coverage to 7.6%, so the heuristic is unsuitable for default use. [Dev results and strata](research/reports/level-b-qasper-grounded-dev.json) · [Generator card](https://huggingface.co/google/flan-t5-small) · [Reranker card](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2)

## Reproduction and remaining inputs

The new runners use Torch with CUDA, Transformers, NumPy, SciPy and scikit-learn. Download the original SciFact and QASPER archives as above. For SciFact-Open, use the publisher's archive with SHA-256 `8f4dc238b2eff422bab5c7918fcbddb6996b29d37cb887942ef6ee1a16fb3415`. The QASPER official test archive has SHA-256 `72a52a41193e2838b8074f80ac074b94f956b84886c36a61c58a7df4171bdd72`. [SciFact-Open download procedure](https://github.com/dwadden/scifact-open/blob/main/script/get_data.sh) · [QASPER test source](https://huggingface.co/datasets/allenai/qasper/blob/main/dataset_infos.json)

Restore base model artefacts from the pinned repositories and verify the file hashes recorded in the experiment reports. The grounded QA generator and reranker revisions are `0fc9ddf78a1e988dac52e2dac162b0ede4fd74ab` and `233902d25c440f23af6f7d6e94d2946bac0bee0a`. The figure MiniLM and CLIP revisions are `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` and `1a25a446712ba5ee05982a381eed697ef9b435cf`.

```sh
python scripts/level_b_neural_claims.py SCIFACT_TAR research/corpora/scifact-level-b-splits.json BASE_NLI OUTPUT --seed 13
python scripts/level_b_scifact_open.py SCIFACT_TAR OPEN_TAR research/corpora/scifact-open-level-b-test.json --report REPORT --models BASE_NLI SEED13 SEED29 SEED41
python scripts/level_b_scifact_open_lexical.py SCIFACT_TAR OPEN_TAR research/corpora/scifact-open-level-b-test.json REPORT
python scripts/level_b_grounded_qa.py QASPER_TRAIN_DEV EVALUATOR research/reports/level-b-qasper-dev.json RANKER FLAN REPORT
python scripts/level_b_qa_test.py QASPER_TRAIN_DEV QASPER_TEST EVALUATOR RANKER FLAN SEED13 REPORT
python scripts/acquire_pmc_figures.py research/corpora/pmc-figure-expansion/review.json EXPANDED_CORPUS
python scripts/level_b_figure_replay.py EXPANDED_CORPUS research/corpora/pmc-figure-expansion/replay-queries.json MINILM CLIP REPORT
```

Repeat the neural training command with seeds 29 and 41 and fresh output directories. Omit `--seed` for frozen inference. `SEED13`, `SEED29` and `SEED41` denote the respective `checkpoint` directories. Keep source-paper text and raw outputs in the authorized environment. For the independent gates, provide two distinct reviewers for M3-R01 and M3-R02, an adjudicator for M3-ADJ01, and locked exports after initial assignments. A powered figure benchmark needs independent queries over a rights-cleared gallery and human reference transcripts for OCR. A release-quality claim confidence test needs genuinely held-out, paper-disjoint support, contradiction and explicitly reviewed insufficient-evidence pairs. A generated QA semantic audit needs blinded answer, citation and unsupported-claim judgments.

## Official QASPER test

The published test archive provided 1,451 questions from 416 papers. Paper IDs were disjoint from official train and dev. The answer-type classifier fit on 2,087 training questions, and the NLI citation threshold was selected on 108 separate calibration questions. [Split IDs](research/corpora/qasper-level-b-paper-splits.json) · [Test report](research/reports/level-b-qasper-grounded-test.json)

| Method | Answer F1 | Evidence F1 | Coverage | Citation reference overlap |
| --- | ---: | ---: | ---: | ---: |
| Extraction | 0.115 | 0.194 | 97.9% | 0.220 |
| Grounded generation | 0.233 | 0.289 | 89.2% | 0.232 |
| Generation with the calibration-selected NLI gate | 0.233 | 0.289 | 89.2% | 0.232 |

At the shared 87.5% mask, generation scored 0.233 Answer F1 and 0.297 Evidence F1 versus 0.130 and 0.218 for extraction. Generation Answer F1 was 0.202 for unanimous extractive, 0.097 for abstractive, 0.594 for Boolean and 0.177 for unanswerable references. It scored 0.215 on the 570 questions with a reference containing at least two text passages.

Calibration selected an NLI cutoff of 0.0, so the gate produced the same answers and evidence as generation alone. At a diagnostic 0.5 entailment cutoff, 339 of 1,295 generated answers had no selected passage scoring at or above the cutoff. This proxy combines question-to-claim rewriting and model entailment. It leaves human unsupported-claim rates and cross-passage entailment unverified. Citation overlap measures agreement with the reference evidence set. Keep the NLI gate and generator out of the default serving profile until independent evidence is available.

## Isolated automated figure review

An exploratory four-figure pilot used two isolated automated sessions and a third adjudication session. The reviewers agreed on 13 of 16 figure relevance pairs (Cohen's κ 0.739), all four caption-link and all four caption-correctness items, and three of four factual-consistency items. The adjudicator reexamined all four disputes against the figures. Tesseract yielded nonempty output for all four figures. No compatible human OCR references were available. The pilot used one paper, caption-informed queries and unrecoverable model version metadata. Level B remains open pending independent human judgments, semantic QA review and a genuinely held-out three-class confidence study. [Automated pilot methodology and artifacts](research/evaluation/automated_review/README.md)

## Checkpoint metrics readback

The four archived logit exports matched their checkpoint SHA-256 hashes. Replaying the stored SciFact logits and frozen groups reproduced the recorded three-class retrospective cited-pair confusion matrices, Macro F1, 2,000-resample clustered confidence intervals, and calibration metrics. The retrospective cohort contains 339 pairs, including 130 constructed cited-document neutral examples. The calibration split contains 59 pairs, including seven contradictions. Exact paper and claim IDs were disjoint across the four frozen partitions. The audit did not repeat text-level near-duplicate review. [Readback results](research/reports/level-b-artifact-readback.json)

| Retrospective method | Macro F1 | Micro F1 | 95% clustered Macro F1 interval |
| --- | ---: | ---: | ---: |
| Frozen DeBERTa | 0.521 | 0.540 | 0.461–0.572 |
| Fine-tuned seed 13 | 0.693 | 0.720 | 0.631–0.745 |
| Fine-tuned seed 29 | 0.671 | 0.693 | 0.606–0.727 |
| Fine-tuned seed 41 | 0.681 | 0.711 | 0.620–0.734 |

The separately reported SciFact-Open cited-evidence Macro F1 of 0.713–0.741 averages support and contradiction. The retrospective three-class results above use a different cohort and labeling protocol. No verified held-out neutral cohort was recovered, and full-corpus evidence verification remains open.

Recalculating Hit@1/3/5 and MRR from the stored target ranks reproduced all five matched 13-figure mode results. The official QASPER report contains the exact grounded-generation scores 0.2326205104 Answer F1 and 0.2895449146 Evidence F1 for 1,451 questions. The selected NLI threshold remains zero and both output modes have identical recorded metrics. The earlier report's 0.289 Evidence F1 is retained as its historical display value. No new generation, model selection, or test-data tuning was performed during this readback.

### Remaining evaluation inputs

| Requirement | Status | Dependency |
| --- | --- | --- |
| QA semantic correctness, citation sufficiency, and unsupported atomic claims | PASS for exploratory pilot. BLOCKED_EXTERNAL for confirmatory validation. | Version 13 preserves question-level diagnostics. The exact archived candidate text remains unavailable. The official protocol replay froze fresh candidates for a six-question blinded automated pilot. A broader, independent human judgment study is still required. |
| Held-out three-class cited-evidence calibration | BLOCKED_EXTERNAL | The published SciFact-Open freeze contains evidence-bearing support and contradiction pairs. The held-out confusion matrices contain zero gold neutral pairs. Add rights-cleared, explicitly judged insufficient-evidence pairs in claim- and paper-disjoint partitions with independent annotation and near-duplicate review. Unjudged retrieved papers cannot serve as neutral examples. |
| Full-corpus claim retrieval | NOT_IMPLEMENTED in this continuation | The recorded SciFact-Open corpus contains 11,622 pooled candidate papers. A full-corpus result needs the authorized full collection, retrieval configuration, and the published pooled-assessment protocol. |
| OCR CER, WER, number and symbol preservation | BLOCKED_EXTERNAL | Compatible independent transcriptions for the rights-reviewed figures are absent. Actual OCR coverage and retrieval metrics are available. |
| Independent human relevance and factual review | BLOCKED_EXTERNAL | Lock exports from human M3-R01 and M3-R02 reviewers and use a separate M3-ADJ01 adjudicator. The automated pilot has its own aliases and provenance. |

For official QASPER reproduction, the existing runner requires these local inputs and a CUDA environment. Preserve the runner and configuration checksums from the official report. Export predictions and citation passages to private storage before reference access if conducting a new blinded audit. The current runner keeps those values in memory and writes only scored diagnostics.

| Input | Required digest or revision |
| --- | --- |
| QASPER train/development archive | SHA-256 `a28fdf966db827bcee3d873107d6b6669864fb7ca8fbf73a192f5e39191bdb5a` |
| QASPER official test archive | SHA-256 `72a52a41193e2838b8074f80ac074b94f956b84886c36a61c58a7df4171bdd72` |
| QASPER official evaluator | SHA-256 `781aba7cd8e524bef4f0a1b4bf3504e5b02cb1d8d5bf32a8f0a89dfa83e86bfe` |
| MiniLM reranker local snapshot | Revision `233902d25c440f23af6f7d6e94d2946bac0bee0a` |
| FLAN-T5-small local snapshot | Revision `0fc9ddf78a1e988dac52e2dac162b0ede4fd74ab` |
| Restored DeBERTa seed-13 NLI snapshot | Weights SHA-256 `baeaac8708f0b0a77e52fae11068360490804b6a1a56720e259062b29baefb1b` |

[Official QA runner](scripts/level_b_qa_test.py) · [Pinned QA artifacts](research/reports/level-b-qasper-grounded-dev.json) · [Held-out claims protocol](scripts/level_b_scifact_open.py)

The same Tesseract configuration was rerun against all 13 SHA-256-verified gallery images. Twelve produced text and one produced an empty output, for an empty-output rate of 7.7%. The raw recognition output was not retained in the repository. [Gallery OCR readback](research/reports/level-b-ocr-gallery-readback.json)

An independent statistical audit re-derived the partition counts, claim metrics and reviewer agreements from raw exports. The three fine-tuned seeds averaged 0.6817 retrospective Macro F1 with a sample standard deviation of 0.0109. Using shared clustered bootstrap draws, Macro F1 differences versus frozen DeBERTa were 0.1721 (95% interval 0.1170–0.2303), 0.1504 (0.0968–0.2043) and 0.1602 (0.1050–0.2174) for seeds 13, 29 and 41. These are descriptive uncertainty estimates for the retrospective cited-evidence cohort. The independent audit also confirmed all four adjudications corresponded to actual disagreements and calculated a quadratic weighted relevance κ of 0.9255 on the same 16 pairs. This statistic credits agreement between adjacent relevance grades.

The independent QASPER audit matched the official archive and evaluator hashes and reconciled all 1,451 test question IDs with the archived report. No paper ID, normalized paper title or question ID crossed the frozen source partitions. Identical normalized question strings did cross partitions, including 66 fit–test strings, so the paper-disjoint split does not establish text-level uniqueness. The report's common answer mask forces abstention outside the shared set before computing scores over all 1,451 questions. It does not condition scores on only the common answered items.

The independent statistical reviewer also downloaded the original AI2 SciFact archive, matched its pinned SHA-256, regenerated the lexical freeze, and reproduced 0.4064 Macro F1 (95% interval 0.3515–0.4603). Exact normalized claims, titles and abstracts were disjoint across the retrospective partitions. A separate casefolded Unicode token-set Jaccard screen at 0.80 found one train/development pair, claims 782 and 783, with similarity 0.8333. The claims cite different papers and differ in susceptibility versus resistance wording. The finding establishes lexical overlap. Its effect on the reported metrics has not been measured. [SciFact source and protocol](https://github.com/allenai/scifact)

### Official QASPER GPU replay

The exact archived test protocol ran again on one Tesla T4 with SHA-256-verified QASPER archives, evaluator, MiniLM ranker, FLAN-T5-small generator and seed-13 DeBERTa checkpoint. The runner and dependency hashes matched the archive. An export hook froze the replayed candidates and selected passages before official reference scoring. Both extraction and grounded generation outputs covered all 1,451 questions. Metrics, common-mask results, subtype scores, calibration, support counts and all per-question entailment diagnostics exactly matched the archived report. Generation and verification took 252.25 seconds. The historical candidate strings were unavailable for a byte-for-byte text comparison. The tracked replay report contains metrics and checksums, while paper excerpts and candidate text remain outside the repository and release snapshot. [Replay results and checksums](research/reports/level-b-qasper-official-replay.json) · [Official QASPER download hashes](https://huggingface.co/datasets/allenai/qasper/blob/main/dataset_infos.json)

The replay supplied 12 anonymous candidates for a pre-frozen six-question semantic pilot, one question per test paper. Two isolated automated reviewers agreed on 10 of 12 answer-correctness ratings, 9 of 12 citation-relevance ratings, and 11 of 12 ratings each for citation sufficiency, citation completeness and source consistency. A third isolated agent adjudicated eight candidates with label or atomic-claim disagreements. Final correctness ratings were one partial and five incorrect for extraction, and two partial and four incorrect for generation. The six generation candidates included one contradicted and one unsupported source-consistency judgment. The sample contained zero abstentions, so no published-reference agreement was calculable for that dimension. This small exploratory result leaves broader semantic and human judgments open. [Semantic pilot results and checksum metadata](research/evaluation/automated_review/qa-semantic-pilot-v1.json)
