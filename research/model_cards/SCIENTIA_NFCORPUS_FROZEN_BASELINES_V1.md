# NFCorpus frozen transformer baselines (v1)

**Status:** development-only, CPU inference; no fine-tuning performed  
**Date:** 15 December 2026  
**Dataset:** NFCorpus official train/dev partitions; 3,633-document shared corpus  
**Weights:** local quantized ONNX exports in ignored `.codex-test/models`; hashes are in the diagnostic report.

## Models and method

The local encoder config identifies `sentence-transformers/all-MiniLM-L6-v2` (6-layer, 384-dimensional BERT encoder). The cross-encoder config identifies `cross-encoder/ms-marco-MiniLM-L-6-v2` (6-layer BERT sequence classifier). Both are quantized ONNX exports with tokenizer/config files, not PyTorch checkpoints. Parameters stayed frozen. Inference used ONNX Runtime `CPUExecutionProvider` because this machine's CUDA provider cannot load its required dependencies.

The bi-encoder used the same document text construction and plain query text across the shared corpus; mean pooling and L2 normalization were applied to the encoder outputs. We measured full-corpus dense retrieval and fused its rankings with full-corpus BM25 using reciprocal-rank fusion. The RRF constant was selected from four values using the same 324-query dev set, so that result is exploratory and dev-tuned. The cross-encoder rescored BM25's top 50 documents per query; it cannot retrieve a relevant document missing from that candidate pool.

## Development results

| System | nDCG@10 | Recall@100 | Scope |
| --- | ---: | ---: | --- |
| BM25 full corpus | 0.2682 | 0.2028 | 324 dev queries |
| TF-IDF full corpus | 0.2662 | 0.2070 | 324 dev queries |
| Frozen MiniLM dense | 0.3036 | 0.3030 | 324 dev queries |
| BM25 + frozen MiniLM RRF, k=10 | 0.3099 | 0.2871 | k selected on these dev queries |
| BM25 top-50 candidate pool | 0.2682 | 0.1790 | candidate ceiling reference |
| Frozen MS MARCO MiniLM cross-encoder on BM25 top 50 | 0.2965 | 0.1790 | same 324 dev queries |
| From-scratch CuPy Transformer | 0.0229 | 0.0658 | same dev set; not pretrained |

The frozen dense encoder beat BM25 on these exploratory dev metrics; this is not an independent or confirmatory superiority claim. RRF's fusion constant was dev-selected. The cross-encoder improved the ranking of its candidates but had a substantially lower recall ceiling than full-corpus retrieval. The official NFCorpus test qrels were not read.

CPU cost was substantial in this environment: encoding 3,633 corpus documents took 90.79 seconds; query encoding took 0.51 seconds; scoring 16,200 cross-encoder pairs took 398.57 seconds (1.23 seconds per query for 50 candidates). These are local batch timings, not production latency measurements; index construction, application/API overhead, and CUDA inference were not measured.

## Scratch Transformer diagnosis

The scratch model's training loss decreased from 0.6264 to 0.4619 by epoch 4, then rose slightly to 0.4647 at epoch 5. Finite-difference checks passed, and its attention key-padding mask and masked-mean pooling were reviewed. Therefore, the negative retrieval result is not explained by a detected backward-pass bug. Stronger direct failure signals are:

- Mean cosine similarity between random distinct document embeddings was 0.9874, indicating a highly anisotropic representation space.
- 99.0% of NFCorpus documents exceed the model's 96-token input limit (raw tokenizer lengths; median 358, 95th percentile 559). Query truncation was 0%; median query length was 6 tokens.
- The run drew 12,950 positive query-document slots per epoch from 110,575 positive train judgments. The compact encoder began from random token embeddings and had no pretrained semantic representation.
- Unjudged BM25 hard negatives may include relevant documents; the positive-only qrels cannot identify this false-negative rate.

These findings support insufficient representation learning and severe document truncation as leading explanations. They do not prove a unique cause. The full metrics, input hashes, and scope controls are in [`nfcorpus-transformer-diagnostics-v1.json`](../reports/nfcorpus-transformer-diagnostics-v1.json); the training and gradient details remain in [`SCIENTIA_NFCORPUS_TRANSFORMER_CUPY_V1.md`](SCIENTIA_NFCORPUS_TRANSFORMER_CUPY_V1.md).

## Model provenance references

- [all-MiniLM-L6-v2 model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
- [MS MARCO MiniLM cross-encoder model card](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2)

