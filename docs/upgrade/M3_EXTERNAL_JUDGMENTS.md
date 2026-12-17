# M3 external judgments

| Source and version | Rights and annotations | Task compatibility and overlap | Acceptance |
| --- | --- | --- | --- |
| MuLMS-Img revision `22b093f1981a68a2ddbc531f5076549071f02441` | Published annotation release declares CC BY-SA 4.0. Domain experts supplied search-style queries, figure associations and image-text transcriptions. No image bytes were retrieved during the inspection. Individual underlying figure and article reuse still needs rights review before visual evaluation or redistribution. [Dataset card](https://huggingface.co/datasets/Timbrt/MuLMS-Img) · [Paper](https://openaccess.thecvf.com/content/WACV2024/papers/Tarsi_SciOL_and_MuLMS-Img_Introducing_a_Large-Scale_Multimodal_Scientific_Dataset_and_Models_for_Image-Text_Tasks_in_the_Scientific_Domain_WACV_2024_paper.pdf) | All 1,074 annotation records were inspected. The official splits have 729 train, 184 dev and 161 test figures. No filename-derived paper prefix crossed splits. Caption and query fields appeared for 43 test figures. The paired subset has 76 distinct normalized published queries. Each query has at least one associated figure. Other pairs are unjudged. DOI-level aliases, source-image rights, candidate pretraining overlap and query blinding could not be verified from these files. | PASS for the separately scoped known-target diagnostic. BLOCKED_EXTERNAL for the primary relevance gate. |
| SciCap-Eval, Hsu et al. 2023 | Paper describes 3,600 caption judgments on 600 arXiv figures. The linked repository did not resolve from this session. Annotation terms, exact released revision and source permissions remain unverified. [SciCap](https://scicap.ai/) · [Paper](https://aclanthology.org/2023.findings-emnlp.363/) | Candidate for evaluating methods that predict human preferences over the published candidate captions. Published judgments cannot score new OCR-corrected or generated captions. No overlap check is possible without the source IDs. | BLOCKED_EXTERNAL |
| SCI-3000 v1.2, DOI `10.5281/zenodo.8357124` | Zenodo API declares CC BY 4.0 and publishes archive MD5 `5b4aa2bb73ac9c4eff43bc3d9595e6f0`. The 6.8 GB bundle mixes PDF source material and annotations. Individual PDF and figure rights were not independently established. The bundle was not downloaded. [Official record](https://zenodo.org/records/8357124) | Candidate for figures, tables, captions and association. The release has an official train/test split. Need archival schema, pages-annotated coverage, human provenance checks, per-paper rights and DOI overlap before scoring. | BLOCKED_EXTERNAL |
| PDFFigures 2.0 revision `3d7ad46753d4a315cccd1c2bcab398380e88c534` | Repository carries Apache 2.0. Gold annotation JSON files are in the repository. The project distributes URLs for the underlying PDFs due to copyright considerations. PDF permissions require independent review. [Annotation format](https://github.com/allenai/pdffigures2/blob/master/evaluation/datasets/README.md) · [License](https://github.com/allenai/pdffigures2/blob/master/LICENSE.txt) | Inspected and hashed the 150-document conference and 349-document S2 annotation files. Each document record includes figures and annotated pages. Annotated pages make scoped negative-page evaluation possible where coverage is complete. Check paper aliases and choose a rights-reviewed subset. The official comparison uses IoU 0.8. The M3 protocol's IoU 0.50 must be kept as a separate metric. | BLOCKED_EXTERNAL for external extraction scoring |
| SciFact-Open revision `6fc2e2f2f97001f2fadb882600beb3e984d77aad` | The source describes S2ORC abstracts, original citation evidence and pooled document decisions. Pooled evidence sentence highlights come from models rather than independent sentence annotation. Release-level annotation terms and corpus reuse permissions were not verified. [Official schema](https://github.com/dwadden/scifact-open/blob/main/doc/data.md) · [Paper](https://aclanthology.org/2022.findings-emnlp.347/) | Original claim and citation evidence reuse makes the release unsuitable as an automatically independent test set. A confirmatory subset requires explicit normalized claim text/ID and corpus/evidence document overlap checks against the actual prior training and evaluation sets. The source schema was hashed. No new claims were scored. | BLOCKED_EXTERNAL |

The [source inspection manifest](../../research/corpora/mulms-annotations/external-source-inspection.json) preserves SHA-256 digests for inspected source files. The [MuLMS freeze](../../research/corpora/mulms-annotations/diagnostic-freeze.json) records the aggregate digest of every annotation and the paired scoring population. Data and annotation source files stay outside GitHub.

## Measured MuLMS diagnostic

The same 43 targets and 76 published queries were scored with existing BM25. Metrics reflect the first known target and cannot establish graded relevance for unjudged pairs.

| Metric | Published caption | Published human transcription |
| --- | ---: | ---: |
| Known-target Hit@1 | 0.5526 | 0.2895 |
| Known-target Hit@5 | 0.8684 | 0.5263 |
| Known-target Hit@10 | 0.9342 | 0.6053 |
| Known-target MRR@10 | 0.7061 | 0.3866 |

The report includes paired exploratory query-bootstrap intervals. Query clustering by paper was not modeled in these intervals. This study evaluates neither an OCR engine nor a visual model, and it does not satisfy or alter the preregistered nDCG gate. [Protocol](../../research/M3_MULMS_DIAGNOSTIC_PROTOCOL.md) · [Report](../../research/reports/m3-mulms-annotation-diagnostic.json)

## Reviewer packets

Prepared separate blinded packets with twelve caption association, correctness and factual-consistency items per reviewer using the four held-out PMC acquisition figures. Files use neutral image names and per-reviewer random item IDs. The placeholders are `M3-R01` and `M3-R02`. `M3-ADJ01` has a coordinator-side configuration. An adjudication queue is generated only if two real reviewer exports are available. Bounding boxes, negative pages, independent region relevance, and claim items need eligible documents and independently authored input. No reviewer identity, label, agreement score, or adjudication was generated.

## Reproduce the annotation-only diagnostic

```sh
mkdir -p .codex-test/research/mulms-source
git -C .codex-test/research/mulms-source init -q
GIT_LFS_SKIP_SMUDGE=1 git -C .codex-test/research/mulms-source fetch --depth 1 \
  https://huggingface.co/datasets/Timbrt/MuLMS-Img 22b093f1981a68a2ddbc531f5076549071f02441
GIT_LFS_SKIP_SMUDGE=1 git -C .codex-test/research/mulms-source restore --source FETCH_HEAD -- annotations
python scripts/benchmark_mulms_annotations.py score .codex-test/research/mulms-source/annotations \
  research/corpora/mulms-annotations/diagnostic-freeze.json --output .codex-test/research/mulms-rerun.json
```

To restore the reviewer packets, use a new directory and the authenticated [checkpoint restore command](KAGGLE_CHECKPOINTS.md). Keep the coordinator key and item mapping private. Share each reviewer only their own packet and neutral assets after a human accepts the assignment. The adjudicator receives disagreement items only after both reviews are complete.

Kaggle version 7 preserves both reviewer packets, neutral assets, the private coordinator mapping, the diagnostic report and protocol. All 71 files passed SHA-256 verification after download. The packet bundle is under `corpora/pmc-review-v1`.
