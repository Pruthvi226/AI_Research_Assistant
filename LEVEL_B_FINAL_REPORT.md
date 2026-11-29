# Level B scientific validation

**Decision — Level B remains open. Keep BM25 as the retrieval default and experimental models disabled in the default serving profile.** This continuation starts from Level A commit `4b06a09e`.

| Workstream | Verified evidence | Remaining gate |
| --- | --- | --- |
| B1 · Data rights and sampling | Restored the nine-figure, three-paper PMC seed with frozen rights and image hashes. It contains 4 train, 1 validation, and 4 test figures and no calibration partition. SciFact source checksum matched the original distribution. The new split manifest freezes claim and paper IDs. | Expand the rights-reviewed figure sample and audit third-party credits, attribution, paper lineage and transformed duplicates. Freeze paper-disjoint development, calibration and final evaluation for the intended modality comparisons. |
| B2 · Independent review | Restored the existing M3-R01 and M3-R02 blinded packets and M3-ADJ01 adjudicator configuration. The MuLMS analysis reuses published known-target associations. | Assign both reviewers and an adjudicator. Lock independent returns before adjudication and calculate agreement on the locked exports. Primary graded relevance, OCR reference transcription, extraction bounds and QA semantic judgments remain open. |
| B3 · Multimodal retrieval | Reran Tesseract 5.3.4 on all 9 checksum-verified figures. Eight yielded text. Paired analysis of the existing MuLMS caption runs gives the rank transitions below. | Collect matching rights-cleared images, independent frozen queries and reference transcriptions. Measure OCR CER/WER, matched OCR retrieval, visual embeddings, fusion, resource usage and graded relevance where judged. |
| B4 · Claims | Ran a new paper-disjoint lexical cited-document diagnostic. Macro F1 was 0.4064, with a 95% cluster bootstrap interval of 0.3515–0.4603. Majority baseline was 0.1925. Temperature scaling worsened Brier score from 0.6436 to 0.6662 and ECE from 0.0483 to 0.0826. | Freeze a genuinely untouched labeled test. Evaluate retrieved evidence separately with suitable judgments. Frozen NLI, SciBERT, fine-tuned DeBERTa and repeated training seeds remain outstanding. The original DeBERTa result remains historical. |
| B5 · Scientific QA | Reproduced the official QASPER development extractive baseline on 1,005 questions across 281 papers. Answer F1 was 0.1130, Evidence F1 0.1792, and coverage 97.0%. | Evaluate grounded and claim-verified generation on frozen splits and score independently reviewed semantic correctness, citation precision, unsupported claims and calibration. Multi-evidence and multi-hop claims remain unsupported by this baseline. |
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
