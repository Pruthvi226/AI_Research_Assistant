# Final Scientia scientific acceptance matrix

**Date:** 15 December 2026
**Branch:** `upgrade/scientia-5-gpu-scientific-research`
**Starting commit:** `e4892ad01f083f0bc1ae86ca9aa46b8fffb651b6`
**Deployment:** NOT_IN_SCOPE. This matrix records local scientific/prototype completion, not a claim that every requested component is complete.

Experiment-completion `status` and research `hypothesis_outcome` are separate dimensions. A completed experiment can have an unsupported hypothesis. See the machine-readable [task ledger](FINAL_TASK_LEDGER.json) for dependencies, evidence and blockers for every gate.

| Gate | Status | Hypothesis outcome | Evidence / remaining work |
| --- | --- | --- | --- |
| G01 Repository and historical research audit | PASS | NOT_TESTED | Current branch/ancestry and prior artifacts reviewed; history preserved. |
| G02 GPU environment verified | PASS | NOT_TESTED | RTX 3050 6GB, CC 8.6; CuPy CUDA kernel executed. ORT CUDA provider dependency failure recorded. |
| G03 Transformer forward/backward/optimizer update | PASS | NOT_TESTED | Actual CuPy CUDA Transformer backward propagation and 540 Adam updates; nine finite-difference probes across attention, FFN, LayerNorm and embeddings had max relative error 0.00150. |
| G04 Dataset provenance/leakage audit | PARTIAL | NOT_TESTED | Prior split overlaps documented; no new independent source/labels available. |
| G05 Development oracle headroom | PASS | NOT_TESTED | Train/validation-only oracle and candidate recall analysis completed; existing test labels excluded. |
| G06 Optimized sparse baselines | PARTIAL | INCONCLUSIVE | Historical baselines exist; no new single-frozen-protocol sweep on an unused benchmark. |
| G07 GPU transformer bi-encoder training | PASS | NOT_SUPPORTED | Two-layer 128-dim from-scratch CuPy bi-encoder trained on NFCorpus train queries; dev nDCG@10 0.02290 vs BM25 0.26816 (paired delta -0.24526; 95% CI [-0.27692, -0.21446]). Not a pretrained fine-tune. |
| G08 GPU transformer cross-encoder training | BLOCKED_EXTERNAL | NOT_TESTED | Same environment blocker; cached model is a quantized ONNX inference export only. |
| G09 Scientia-EAR evaluation | PASS | NOT_SUPPORTED | Residual MLP did not beat fixed fusion on exploratory validation; rank-50 sensitivity was worse. |
| G10 Strong hybrid retrieval comparison | PARTIAL | NOT_CONFIRMATORY | Frozen local MiniLM scored nDCG@10 0.3036 vs BM25 0.2682; dev-tuned RRF reached 0.3099; frozen cross-encoder top-50 reranking reached 0.2965. Same 324-query dev set, CPU-only quantized ONNX inference, no paired uncertainty, no confirmatory cohort. Scratch transformer remained at 0.0229. |
| G11 Independent/appropriately scoped held-out evaluation | PARTIAL | NOT_SUPPORTED | Query-disjoint official NFCorpus train/dev evaluation on a shared fixed corpus; dev selected epoch and is exploratory, not confirmatory. Test qrels were not read; source-paper-disjoint protocol remains infeasible. |
| G12 Scientific superiority assessment | PASS | NOT_SUPPORTED | Prior router failed NI; ArguAna policy fell back to TF-IDF; EAR below simple fusion; scratch NFCorpus Transformer substantially below BM25. Frozen pretrained MiniLM is a stronger development reference but no tuned or independent superiority claim is established. |
| G13 Statistical validation | PARTIAL | NOT_SUPPORTED | Paired query bootstrap on 324 NFCorpus dev queries: Transformer minus BM25 nDCG@10 -0.24526, 95% percentile CI [-0.27692, -0.21446]; dev-only and exploratory. |
| G14 Ablation and sensitivity | PARTIAL | NOT_SUPPORTED | Three-seed EAR and proxy-negative sensitivity done; transformer/feature/temperature ablations not run. |
| G15 Scientific claim verification | PARTIAL | INCONCLUSIVE | Prior SciFact-Open reports retained; this continuation did not train a new verifier or recover private weights. |
| G16 Evidence-grounded QA | PARTIAL | INCONCLUSIVE | Official QASPER results retained; no new evidence selector/generator training or semantic human review. |
| G17 Calibration and selective prediction | PARTIAL | INCONCLUSIVE | Prior QASPER development confidence audit retained; no new independent calibrator/coverage study. |
| G18 Multimodal retrieval | PARTIAL | INCONCLUSIVE | Small caption/OCR/CLIP/PMC pilots exist; visual GPU inference and independent queries remain unavailable. |
| G19 GPU inference optimization | BLOCKED_EXTERNAL | NOT_TESTED | ORT CUDA provider still cannot load `cublasLt64_13.dll`/cuDNN 9 dependencies; the trained CuPy research checkpoint is not integrated into a serving path. |
| G20 Model registry/checkpoint integrity | PARTIAL | NOT_TESTED | CuPy Transformer checkpoint, frozen-baseline card, diagnostic report, input hashes and model card are recorded; no application registry/serving integration. |
| G21 Fully functional local prototype | PARTIAL | NOT_TESTED | Existing FastAPI/React/Postgres/pgvector/Research Lab retained; new model paths unavailable, no app source changed this continuation. |
| G22 End-to-end integration tests | PARTIAL | NOT_TESTED | Backend 86 passed, 3 skipped, 16 subtests; frontend 7 passed, lint/build pass. After disk recovery, production build succeeded and Playwright in installed Chrome completed 6 passed / 4 skipped. Skips require opt-in connected Flask API, isolated lab API/worker, or live external API. Transformer E2E is unavailable. |
| G23 Artifact reproducibility | PARTIAL | NOT_TESTED | Training script, local-input hashes, checkpoint and gradient report are recorded; manifest hashes verify; no independent fresh restore from remote storage. |
| G24 Research manuscript and PDF | PASS | NOT_TESTED | Manuscript and regenerated PDF include prior negative findings and the NFCorpus from-scratch Transformer training and its negative development result. |
| G25 Technical presentation | PASS | NOT_TESTED | Scientia 5 presentation includes 30-minute defense outline. |
| G26 Interview guide (150 project questions) | PASS | NOT_TESTED | Integrated guide includes 150 numbered Q&A plus mathematical/system topics. |
| G27 Verified resume bullets and leadership examples | PASS | NOT_TESTED | Four evidence-backed bullets/STAR examples; no invented customer/team outcome. |
| G28 Final Git commit | PASS | NOT_TESTED | Final closeout commit recorded on the current branch; exact HEAD SHA is in the completion report. |
| G29 Verified GitHub push | BLOCKED_EXTERNAL | NOT_TESTED | Invalid Pruthvi226 keyring token and unreachable local proxy; no other account used. |

## Hypothesis disposition

- The Scientia-EAR residual-scoring hypothesis was **not supported** by the observed validation comparison (`0.5507 ± 0.0224` vs fixed fusion `0.5665`); the validation population is reused/exploratory.
- The Scientia 4 SciFact adaptive quality-preserving cost-reduction hypothesis **failed** its predeclared noninferiority gate; its result is further limited by cross-partition evidence/query overlap.
- The grouped ArguAna policy showed **no routing gain** because the calibrated fallback used TF-IDF for every held-out query.
- The compact from-scratch NFCorpus Transformer hypothesis was **not supported** on development data; no pretrained Transformer fine-tune, cross-encoder training, or independent confirmatory retrieval evaluation was completed.
- Frozen quantized MiniLM and MS MARCO cross-encoder references were compared on NFCorpus development data. They were not fine-tuned. Dense MiniLM and dev-tuned RRF outscored BM25 on this exploratory split, while the cross-encoder reranked only BM25's top 50; this is a useful baseline result, not confirmation or a deployment decision.
- Scratch-model diagnostics found 0.9874 mean cosine across random distinct document pairs and 99.0% of corpus documents longer than the 96-token input cap. These are consistent with anisotropy and severe truncation, but do not establish a unique causal explanation.
- No scientific method is shown superior to the strongest valid baseline. Keep the application's existing baseline and CPU fallback as defaults.

## Validation resource note

The system drive temporarily reached zero free bytes during the first Playwright run. After the user cleared it, 55,268,638,720 bytes were available; the production build was regenerated and the configured Playwright suite completed with 6 passed and 4 environment-gated skips. No ENOSPC failures remained.

## Current stopping boundary

The repository and locally executable tests/artifacts have been audited and refreshed. Pretrained bi-encoder/cross-encoder fine-tuning remains blocked: PyTorch/Transformers are absent, only CPython 3.13 is installed, `PIP_NO_INDEX=1`, the configured proxy is unreachable, and no trainable pretrained checkpoint is cached. The frozen ONNX exports run on CPU only in this environment. Fresh independent evaluation and GPU serving also remain open. The project is therefore not marked fully complete.
