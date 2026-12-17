# Scientia NFCorpus Transformer Bi-Encoder (CuPy v1)

**Status:** Completed development training; not a production model.
**Training date:** 15 December 2026
**Checkpoint:** [`research/checkpoints/nfcorpus-transformer-cupy-v1/model_best.npz`](../checkpoints/nfcorpus-transformer-cupy-v1/model_best.npz)
**Checkpoint SHA-256:** `b6bbefc26f2df0a248ce47ffb5245aef7eef978fafb7da1722aacb22ca2d57b1`

## Model and training

This is a 2-layer, pre-LayerNorm Transformer bi-encoder trained from random initialization with a manual CuPy/CUDA implementation. The model has 128 hidden dimensions, four attention heads, a 384-wide feed-forward block, maximum sequence length 96, masked mean pooling, and L2-normalized embeddings. It uses the locally cached MiniLM WordPiece tokenizer only; no pretrained encoder weights were loaded.

Training used the NFCorpus fixed-corpus protocol. Parameters were updated from 2,590 official training queries and 110,575 positive qrels. The 324 official development queries (11,385 positive qrels) were query-disjoint from training and used for checkpoint selection. All queries search the same 3,633-document corpus, which is standard fixed-corpus retrieval; this does not test source-paper-disjoint generalization. The official test qrels were not read.

For each training query in each epoch, one positive was sampled and paired with one BM25 top-100 document not judged positive for that query. These unjudged documents can include relevant items, so false-negative sampling is a limitation. Optimization used pairwise softplus ranking loss, Adam, global gradient clipping at 1.0, batch size 24, learning rate 2e-4, temperature 0.08, and margin 0.10. Five epochs produced 540 optimizer updates; epoch 4 was selected using development nDCG@10.

## Development results

| Method | nDCG@10 | Recall@100 |
| --- | ---: | ---: |
| BM25 | 0.26816 | 0.20277 |
| CuPy Transformer, selected epoch 4 | 0.02290 | 0.06577 |

Paired query bootstrap for Transformer minus BM25 nDCG@10 was **-0.24526**, with a 95% percentile interval of **[-0.27692, -0.21446]** over 5,000 resamples. This development result does not support the from-scratch Transformer as a useful retrieval replacement. Keep the sparse baseline as the stronger method.

## Execution and integrity

The training process peaked at 783,618,048 bytes RSS under a 20 GiB process cap. CuPy reserved 415,228,416 bytes from the allocator under a 5 GiB pool cap on an RTX 3050 Laptop GPU with 6 GiB VRAM. Training and evaluation took about 64 seconds. All 26 saved parameter tensors differ from deterministic initialization; the total parameter update L2 norm was 5.45145. A nine-probe finite-difference check covered attention, feed-forward, layer normalization, and token embeddings; maximum relative error was 0.00150.

Reproduction commands from the repository root:

```powershell
$env:CUPY_CACHE_DIR = (Join-Path (Get-Location) '.codex-test\transformer\cupy-cache')
.\.venv\Scripts\python.exe -B scripts\train_nfcorpus_transformer_cupy.py
.\.venv\Scripts\python.exe -B scripts\validate_nfcorpus_transformer_gradients.py
```

On this host, NVRTC temporary-file ACLs required running the command in the authorized elevated local execution context; the script redirects temp/cache paths into the ignored local workspace. The ignored local inputs required for reproduction are under `.codex-test/research/nfcorpus/nfcorpus` and `.codex-test/models/all-MiniLM-L6-v2/tokenizer.json`. Their hashes and sizes are in the training report. The training script reads only `qrels/train.tsv` and `qrels/dev.tsv`.

## Limitations

- From-scratch training is not pretrained MiniLM fine-tuning; results are substantially below BM25.
- Single seed and one frozen configuration; development was used for epoch selection and is exploratory.
- Standard query-disjoint fixed-corpus evaluation only; no source-paper-disjoint or untouched test result.
- BM25 unjudged hard negatives can be false negatives.
- This checkpoint is not integrated into the prototype and has no GPU-serving path.
- No cross-encoder training or independent superiority claim.

## Artifacts

- Training report: [`research/reports/nfcorpus-transformer-cupy-v1.json`](../reports/nfcorpus-transformer-cupy-v1.json)
- Gradient check: [`research/reports/nfcorpus-transformer-gradient-check-v1.json`](../reports/nfcorpus-transformer-gradient-check-v1.json)
- Training code: [`scripts/train_nfcorpus_transformer_cupy.py`](../../scripts/train_nfcorpus_transformer_cupy.py)
- Gradient validator: [`scripts/validate_nfcorpus_transformer_gradients.py`](../../scripts/validate_nfcorpus_transformer_gradients.py)
