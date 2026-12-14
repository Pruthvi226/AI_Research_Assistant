# Scientia autonomous completion progress

**Updated:** 15 December 2026
**Starting branch / HEAD:** `upgrade/scientia-5-gpu-scientific-research` / `e4892ad01f083f0bc1ae86ca9aa46b8fffb651b6`
**Starting state:** clean working tree; HEAD descended from `9946061d369a85fa9a13de3bf7f06de0f0dfb20f`; foundation and Scientia 4 branches retained. No reset or history rewrite.

## Current state

The previously committed Scientia 5 package and verified negative results were re-audited. This continuation verified the RTX 3050 Laptop GPU (6,144 MiB, compute capability 8.6), ran a fresh CuPy CUDA kernel successfully, and confirmed 5.41 GB currently free VRAM. It also identified that the installed ONNX Runtime CUDA provider cannot initialize because `cublasLt64_13.dll` is missing; its CUDA session falls back to CPU. Previous completed CUDA MLP training remains documented as an earlier run.

The initial environment audit found no PyTorch/Transformers installation or trainable transformer weights. Only CPython 3.13 is installed; the official Windows PyTorch install guide currently lists 3.9–3.12. PyTorch and Transformers are absent, no Hugging Face cache or trainable model checkpoint is present, `nvcc` and the full CUDA Toolkit are absent, only 503,963,648 bytes are free, and only 2.30 GB RAM was available. The shell package-index proxy points to `127.0.0.1:9`, and pip finds no reachable index; Kaggle CLI, credentials and `~/.kaggle/kaggle.json` are absent. The precise evidence is in [GPU environment audit](GPU_ENVIRONMENT_AUDIT_2026-12-15.md). At that point, no substitute transformer or additional MLP had been trained; the later user-requested CuPy Transformer run is recorded below.

## Completed in this continuation

- Rechecked repository state, commit ancestry, prior negative results and available local data/model artifacts.
- Ran the backend suite: 86 passed, 3 skipped, 16 subtests passed.
- Ran frontend unit tests: 7 passed; ESLint clean; production Vite build succeeded. Initial sandbox `spawn EPERM` was resolved in the elevated test context.
- Rebuilt the production frontend with `REACT_APP_API_URL=http://127.0.0.1:5000` and reran Playwright in installed Chrome after disk recovery: 6 passed, 4 skipped. The skips are explicitly gated: connected API test needs a separately started Flask API, lab tests need an isolated API/worker, and live Crossref requires opt-in. No app source was changed.
- Added an auditable inventory of historical experiments, task status/dependencies/evidence/blockers, dataset integrity scope, GPU environment facts, and the final 29-gate scientific matrix.
- Re-reviewed the existing 25-work adaptive-retrieval prior-art audit and added a focused retrieval-model overlap audit. Existing research method names remain engineering labels, not novelty claims.
- Prepared an integrated interview guide with 150 numbered questions, a 30-minute technical defense outline, evidence-based Leadership Principle stories and resume bullets.
- Preserved the earlier data split/test boundaries. No previous SciFact, ArguAna, QASPER or SciFact-Open test labels were opened for this continuation.

## Disk recovery and final browser retry

After the user cleared C: on 15 December 2026, `DriveInfo.AvailableFreeSpace` reported 55,268,638,720 bytes. The intact staged progress blob was restored to the worktree. The production Vite build succeeded, and the complete configured Playwright run finished with 6 passed and 4 environment-gated skips; there were no ENOSPC trace failures. The repository now has room for artifact regeneration and a local Git commit.

## User-requested bounded Transformer run

- Trained a two-layer, 128-dimensional Transformer bi-encoder from random initialization with CuPy on the RTX 3050 Laptop GPU; the cached MiniLM tokenizer was used, but no pretrained encoder weights were reused.
- Dataset: official NFCorpus `train.tsv` (2,590 query IDs; 110,575 positive judgments) for updates and `dev.tsv` (324 query IDs; 11,385 positive judgments) for checkpoint selection/evaluation. Query overlap was zero; the shared corpus contained 3,633 documents. The official test qrels were not opened.
- Five epochs / 540 optimizer updates completed. Peak Python RSS was 783,618,048 bytes; CuPy reserved 415,228,416 bytes under a 5 GiB GPU-pool cap; elapsed training/evaluation was 64.3 seconds. This stayed far below the user-requested 20 GiB process cap.
- Selected dev nDCG@10 was 0.02290 vs BM25 0.26816; paired query-bootstrap delta -0.24526, 95% CI [-0.27692, -0.21446]. The hypothesis is not supported; the sparse baseline remains preferable.
- Nine finite-difference checks covered attention, feed-forward, LayerNorm and token embeddings; maximum relative error was 0.00150. All 26 checkpoint parameter tensors differ from initialization; checkpoint SHA-256 and optimizer count are in the report.
- Reproduction: `scripts/train_nfcorpus_transformer_cupy.py`; artifacts and limits are recorded in `research/model_cards/SCIENTIA_NFCORPUS_TRANSFORMER_CUPY_V1.md`. This is an exploratory fixed-corpus development run, not pretrained fine-tuning or source-paper-disjoint generalization.

## Still blocked / not completed

- Pretrained PyTorch transformer fine-tuning, cross-encoder training, new Scientia-Verify or transformer-QA training, and fine-tuned-model CUDA serving remain blocked. The compact CuPy from-scratch bi-encoder completed but was far below BM25; see its report and model card.
- Fresh independent dataset/labels and genuine untouched confirmatory evaluation: blocked by absent authorized local corpus/checkpoints and unavailable shell network. Previously observed tests remain historical.
- ONNX CUDA inference: blocked by the missing `cublasLt64_13.dll` and CUDA EP dependency set. Existing app's simpler CPU fallback remains the safe validated path.
- API-connected Playwright, lab-worker and live external API tests remain unrun because their opt-in services/conditions were not enabled. Docker/hosted tests were not executed. No application source was changed.
- The C: volume reached zero free bytes during the browser run and remained full after removing this turn's small browser trace/profile outputs and generated bytecode caches. The ignored older `frontend/build-test` output (1.83 MB, not tracked or referenced by source) and generated `frontend/build` output were removed during recovery; the current production build was regenerated after disk space returned. No user dataset or checkpoint was deleted.
- Push to GitHub: local `gh auth status` reports invalid keyring token and proxy refusal; no alternate identity or account was used.

## Resumption order

1. Provision supported Python 3.12 CUDA environment or authorized Kaggle GPU with sufficient storage/network and restore licensed model weights.
2. Recheck data/model provenance and freeze a valid development/validation/calibration/evaluation protocol before fitting a transformer.
3. Run bounded 3-seed bi-encoder fine-tuning and one controlled cross-encoder fine-tune only if training data/labels and resources justify it; compare against existing frozen, sparse and fixed-fusion reports.
4. Run the eligible evaluation once; preserve previous test sets. If no unused dataset is available, keep the result exploratory.
5. Resume QA/UQ/MM integration and measured CUDA-serving work after trained model checkpoints exist.

**No full-project completion claim:** a small from-scratch Transformer was trained, but its development result was negative; pretrained fine-tuning, cross-encoder training, and confirmatory evaluation remain incomplete.

## Pretrained-reference and diagnostic continuation

- Evaluated the locally cached quantized ONNX all-MiniLM-L6-v2 and MS MARCO MiniLM cross-encoder as frozen CPU models. On NFCorpus dev (324 queries), BM25 scored nDCG@10 0.26816; TF-IDF 0.26622; MiniLM full-corpus dense 0.30358; dev-selected BM25+MiniLM RRF (k=10) 0.30991; and cross-encoder reranking of BM25 top 50 scored 0.29650. The cross-encoder's Recall@100 was limited to 0.1790 by candidate recall. These are exploratory development metrics, not fine-tuning or independent confirmation. Test qrels were not opened.
- Measured CPU costs: 90.79 seconds to encode the 3,633-document corpus with MiniLM, 0.51 seconds for 324 queries, and 398.57 seconds to score 16,200 cross-encoder pairs. ORT used `CPUExecutionProvider`; GPU inference is still unavailable.
- Diagnosed the scratch Transformer: random distinct-document embedding cosine averaged 0.98738; 99.04% of documents exceed the 96-token limit (raw median 358 WordPieces, p95 559), while query median is 6 tokens and no query exceeds the limit. Training loss fell through epoch 4 and rose slightly at epoch 5; finite-difference gradients passed. These observations point to anisotropy, severe document truncation, and weak random-init representation learning as leading explanations, not a proven unique cause.
- Pretrained training remains blocked after disk recovery: PyTorch/Transformers and trainable pretrained weights are absent; only CPython 3.13 is installed; `PIP_NO_INDEX=1` and the HTTP(S) proxy is unreachable at `127.0.0.1:9`. The local ONNX files are inference-only exports. No package/proxy settings were changed.
- Added frozen-baseline model card, diagnostic report/script, updated manuscript and PDF, acceptance matrix, experiment registry, task ledger, and presentation. Official NFCorpus test qrels remain sealed. The project is still not marked fully complete.
- Pushed the committed research branch to `origin` on 15 December 2026. The remote branch is `upgrade/scientia-5-gpu-scientific-research`; pretrained fine-tuning and other blocked research gates remain open.
