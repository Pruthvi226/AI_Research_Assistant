# BEIR ArguAna external retrieval study v1

## Status and provenance

ArGuAna was selected after the frozen NFCorpus independence check failed. It was unused in this repository. The official archive MD5 is `8ad3e3c2a5867cdced806d6503f29b99`; the source contains 8,674 corpus documents and 1,406 queries. BEIR notes that query documents occur in the corpus, so inference masks the corpus row with the same query ID. Five positive qrel document IDs are missing from the official corpus; they remain in the judgment denominator and are recorded in the grouped split manifest. See the [BEIR ArguAna card](https://huggingface.co/datasets/BeIR/arguana).

The global graph uses positive evidence IDs, DOI/PMID where available, normalized exact query hashes and near-duplicate query text. It produced 1,297 components, with largest size 2. The fixed full corpus remains searchable for every partition. The deterministic 60/15/15/10 assignment contains 844 train, 211 validation, 211 calibration and 140 test queries; all 140 test queries belong to separate groups. No accepted link crosses partitions. Since qrels were used to build this partition, it is a retrospective grouped evaluation of an unseen benchmark, not the untouched official test. No test metric was calculated until the action set, adapter, router and fallback were frozen.

## Locked methods

Actions: Scientia expanded BM25, independent Okapi BM25, TF-IDF cosine, frozen all-MiniLM-L6-v2 dense retrieval, train-only diagonal metric adapter over the frozen MiniLM backbone, BM25+dense RRF, and MS MARCO MiniLM-L6-v2 cross-encoder over BM25 top 100. All methods use the full corpus and identical source text/tokenization for sparse actions. ArguAna self-query documents are masked from results. The adapter trained on grouped train queries and used validation pairwise loss for early stopping; calibration and test labels were not used. This is a shared diagonal projection adapter, not full transformer fine-tuning.

Neural models and dense vector ranking ran on the NVIDIA RTX 3050 6 GB using CUDA ONNX Runtime 1.32.0 and CuPy 14.2.0. Both ONNX sessions reported `CUDAExecutionProvider`; GPU activity was observed during encoding and retrieval. The software/provenance hashes are in [the test freeze](../protocols/arguana-test-freeze-v1.json). MiniLM's model card lists a mixed pretraining corpus including S2ORC pairs, a possible scientific-paper contamination caveat; the cross-encoder card says it was trained on MS MARCO. [MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) · [MS MARCO cross-encoder card](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2)

## Validation and policy selection

Primary metric was graded nDCG@10 with gain `2^relevance-1`; epsilon remained 0.01. Validation selected TF-IDF as the strongest fixed reference (nDCG@10 0.5580). A direct utility router's best validation route had mean loss 0.00937 and mean latency 17.46 ms. Its calibration mean predicted loss was 0.00731, but the 95th-percentile residual adjustment yielded an empirical upper-loss estimate 0.4991. The predeclared conservative selector therefore triggered the fixed TF-IDF fallback. This bound is an empirical diagnostic, not a coverage guarantee. The query-complexity and predicted cross-encoder marginal-gain controls had no eligible route under epsilon and used Okapi BM25 as their default; they are descriptive comparisons.

## Held-out grouped results

| Action | nDCG@10 | Recall@10 | Mean ms/query | 95% grouped CI for nDCG delta vs TF-IDF |
|---|---:|---:|---:|---:|
| TF-IDF cosine (reference and selected fallback) | 0.5360 | 0.8429 | 47.31 | reference |
| BM25 + dense RRF | 0.5191 | 0.8429 | 78.22 | [-0.0594, 0.0259] |
| Frozen MiniLM dense | 0.5017 | 0.8071 | 2.08 | [-0.1019, 0.0324] |
| Cross-encoder over BM25 top 100 | 0.4718 | 0.7714 | 2,545.08 | [-0.1227, -0.0056] |
| Okapi BM25 | 0.4653 | 0.7357 | 71.65 | [-0.1087, -0.0339] |
| Scientia expanded BM25 | 0.4638 | 0.7214 | 171.39 | [-0.1137, -0.0309] |
| Train-adapted MiniLM | 0.2887 | 0.4571 | 1.98 | [-0.3269, -0.1678] |

Selected fallback was identical to TF-IDF: 0.5360 nDCG@10, 47.31 ms mean, 44.85/66.53/74.26 ms P50/P95/P99. It had a 46.4% test-query rate above the validation TF-IDF mean-cost budget (45.96 ms). Its quality difference and interval against the reference are zero by construction; the matched random control preserves its 100% TF-IDF action mix and therefore also ties. The primary tests are uninformative for learned superiority (Holm-adjusted p=1.0 for both comparisons). No efficiency or quality improvement was established. Test cost-model errors are listed in the machine-readable report; ridge latency MAE was 5.42 ms for TF-IDF versus 9.37 ms for the train-mean baseline, and 40.91 versus 65.66 ms for the cross-encoder.

Timing covered three deterministic interleaved repeats. Cold ONNX session load was 1,001 ms for the encoder and 301 ms for the cross-encoder; lexical index build was 6,922 ms, dense embedding cache generation was 243,983 ms, and GPU dense-vector index construction was 56 ms. These setup costs are separated from warm query latency. GPU timing is not compared to prior CPU SciFact measurements.

## Artifacts and interpretation

- [Grouped split manifest](arguana-global-grouped-splits-v1.json)
- [Pre-test and software freeze](../protocols/arguana-test-freeze-v1.json)
- [Policy selection report](../reports/arguana-policy-selection-v1.json)
- [Held-out grouped metrics](../reports/arguana-external-test-v1.json)
- [Run cost/environment report](../reports/arguana-retrieval-run-v1.json)
- [Per-query rankings and latency archive](../artifacts/arguana-retrieval-rankings-gpu-v1.jsonl.gz)
- [NFCorpus grouping failure report](../reports/nfcorpus-grouping-blocker.md)

This cross-domain retrieval result does not validate scientific-claim verification or QA factuality. The selected policy made no adaptive routing improvement, and the train-adapted MiniLM projection failed badly on held-out groups. Keep the product's BM25 default pending a better-calibrated route and further independent replication.
