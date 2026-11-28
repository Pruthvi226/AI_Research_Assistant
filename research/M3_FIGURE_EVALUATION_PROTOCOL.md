# M3 figure evaluation protocol

Protocol v1, drafted before public held-out scoring. The [three-paper acquisition pilot](corpora/pmc-figure-pilot/README.md) exercises ingestion only. Freeze a separate evaluation population after rights review, with target breadth across plot, diagram, table, multi-panel and scanned pages. Keep each paper and its versions in one split. Check DOI aliases, exact image and caption hashes, and perceptual image similarity flagged for human review. Record exclusions and affiliations with pretrained model evaluation data when known. Freeze the corpus, final judgments, split and queries by SHA-256 before scoring. Record source dates and model revisions. Keep test items sealed during validation.

## Reviewer tasks

Use two reviewers per assigned item. Use neutral asset filenames, share only that reviewer's packet and allowed assets, and keep the coordinator file private. In particular, hide captions when assigning independently authored visual queries, and hide model answers and rankings during assessment. The command records labels in the terminal. Reviewers open the referenced local image or PDF separately. Recruit a third reviewer for adjudication. Record a reason for each decision.

- Relevance uses four grades from irrelevant to directly relevant. Independent reviewers write queries from images without captions, then separately grade all candidates in the small pilot or an agreed, blinded pool in the larger study. Record unjudged candidates distinctly.
- Bounding boxes use normalized top-left coordinates. Assign one item per region and use a stable page coordinate frame. Give independent reviewers page images with no predicted boxes. Mark review pages containing no relevant region using the negative-page task.
- Label caption linking, caption correctness and factual consistency independently. Preserve units, numerical values, signs, symbols and negation. Record reference corrections separately. A lexical rewrite must preserve supported claims.
- For claims, distinguish support, contradiction and insufficient evidence. Provide sufficient context without model scores and keep retrieved and cited evidence settings distinct.

Create a JSON array of items with `id`, `task`, `prompt` and `asset`. Task names are `relevance`, `bbox`, `caption_link`, `caption_correctness`, `factual_consistency`, `claim` and `negative_page`. Use relative neutral asset paths.

```sh
python scripts/review_figures.py assign items.json assignments --reviewers r1 r2
python scripts/review_figures.py review assignments/review-r1.json r1.json
python scripts/review_figures.py review assignments/review-r2.json r2.json
python scripts/review_figures.py compare assignments/coordinator.json r1.json r2.json agreement.json
python scripts/review_figures.py adjudicate agreement.json decisions.json adjudicated.json
```

The comparator validates completeness and packet hashes. It reports categorical agreement and Cohen's kappa and bounding-box IoU. A coordinator uses the adjudication export and agreed labels to create benchmark-specific judgment files. The independently authored prompt content and human labels remain external prerequisites.

## Evaluation and release criteria

Preregister validation-only selection, search limits and model inputs. Compare caption BM25, OCR BM25, dense caption, CLIP, SigLIP, one native late-interaction model, fixed RRF and query-adaptive fusion. Match evaluation candidates and queries for every method. Validate image resolution, normalization, prompts and scoring for each model. Use paper-cluster paired bootstrap intervals with 2,000 resamples and seed 42. Primary endpoint is nDCG@10 on independently authored visual queries. Report Recall@1/5/10, MRR@10, latency, index build time and peak device memory. Report caption-derived queries separately. Diagnostic associations use IoU ≥ 0.50 with one-to-one matching, figure precision/recall/F1, caption linking accuracy, and negative-page false positives. Compare caption text accuracy and separately reviewed factual changes.

Keep caption BM25 as default unless the paired 95% CI for improvement excludes zero on the primary endpoint, the candidate stays within the baseline p95 latency plus 25% on the declared reference workload, and citation provenance and authorization checks pass. Public held-out results and model promotion await the final data/query/judgment freeze and the applicable production gate.

## Published judgments reviewed

SciCap-Eval reports human judgments for caption quality on 600 arXiv figures. Those judgments target caption generation and cannot serve as PMC retrieval judgments, PDF bounding boxes or negative-page labels. The linked release repository did not resolve during review, so its dataset terms and individual source-image permissions could not be confirmed. It remains a candidate for a separately licensed caption-quality study. [Paper and artifact reference](https://aclanthology.org/2023.findings-emnlp.363/)
