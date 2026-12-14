# Scientia AI 5.0 acceptance matrix

**Branch:** `upgrade/scientia-5-gpu-scientific-research`
**Base:** `9946061d369a85fa9a13de3bf7f06de0f0dfb20f`
**Release status:** local research package; no deployment.

| Gate | Status | Evidence / limitation |
| --- | --- | --- |
| G1. Preserve verified Scientia 4 base | PASS | New branch starts at the specified commit; prior branch is preserved. |
| G2. Inspect repository and prior research records | PASS | Existing manuscripts, reports, model cards, acceptance records, and source tree reviewed. |
| G3. Verify available hardware | PASS | RTX 3050 Laptop GPU, 6 GB VRAM; CUDA CuPy and ONNX Runtime available. |
| G4. Recover requested private Kaggle checkpoint | BLOCKED_EXTERNAL | No Kaggle credentials/CLI/session; no checkpoint restored. |
| G5. Run GPU training | PASS | Three-seed 961-parameter FP32 CuPy MLP trained on CUDA; run reports and checkpoints retained. |
| G6. Verify gradients | PASS | CUDA finite-difference probes passed; max reported relative error below 0.05%. |
| G7. Restrict new model analysis to development | PASS | New scripts filter qrels/runs to train and validation query IDs; prior test labels were not opened. |
| G8. Development oracle audit | PASS | Train/validation union oracle computed and labeled explicitly unattainable. |
| G9. Train the proposed residual ranker | PASS | Scientia-EAR working-title MLP implemented and reproduced over three seeds. |
| G10. Include fixed retrieval references | PASS | TF-IDF and simple three-retriever base fusion evaluated on the common validation candidate pool. |
| G11. Test proxy-negative sensitivity | PASS | Rank-floor 50 sensitivity run completed; reported as worse, not concealed. |
| G12. Establish model superiority | FAIL | Residual MLP does not beat simple base fusion consistently; no independent test estimate. |
| G13. Establish a novel algorithm | FAIL | Prior-art review finds pairwise ranking, residual rescoring, hybrid fusion, and adaptive retrieval are established. No novelty claim. |
| G14. Establish scientific evidence reasoning | FAIL | Features are retrieval and lexical-coverage signals; no entity/citation reasoning or evidence semantics validated. |
| G15. Validate on independent external corpus | BLOCKED_EXTERNAL | No clean new dataset/checkpoint/independent labels available within session resources. |
| G16. Preserve prior test protocol and results | PASS | Existing SciFact, ArguAna, NFCorpus, and QASPER findings are retained with original caveats. |
| G17. Update model card | PASS | `research/model_cards/SCIENTIA_EAR_ARGUANA_DEV_V1.md`. |
| G18. Update acceptance matrix | PASS | This 25-gate matrix distinguishes completed diagnostics from failed scientific hypotheses. |
| G19. Update manuscript and PDF | PASS | Manuscript updated, 11-page PDF regenerated, and Scientia 5 section visually inspected. |
| G20. Produce measured figures | PASS | Development-only comparison plotted from run reports; no end-to-end latency/Pareto claim is available. |
| G21. Update technical presentation | PASS | Scientia 5 GPU diagnostic and limitations added. |
| G22. Prepare project defense questions | PASS | At least 50 Scientia 5 project questions added to existing interview preparation. |
| G23. Build artifact hash manifest | PASS | SHA-256/byte-size manifest generated from tracked artifacts and local-only checkpoint reporting. |
| G24. Run code checks/regressions | PASS | New scripts compile; existing repository suite: 86 passed, 3 skipped, 16 subtests passed. Sandboxed attempt had Windows ACL fixture errors; elevated rerun passed. |
| G25. Push branch or deploy | BLOCKED_EXTERNAL | `gh` authentication invalid and network/proxy unavailable; deployment was not part of this task. |

## Research conclusion

This work closes a GPU training and reproducibility feasibility question. It does **not** establish improved retrieval, independent generalization, scientific reasoning, or a novel method. The strongest observed validation reference is simple fixed base fusion; the negative-depth sensitivity weakens the learned ranker further. Test/calibration qrels were excluded from new model work. The model remains a local diagnostic, and BM25 remains the application default.


## Bounded Transformer follow-up (15 December 2026)

The later user-requested training run used a 2-layer, 128-dimensional CuPy Transformer bi-encoder on the RTX 3050, trained from random initialization under a 20 GiB process-RSS cap. It completed 540 optimizer updates with peak RSS 783,618,048 bytes and a 415,228,416-byte CuPy pool reservation. Nine finite-difference probes passed with max relative error 0.00150.

On official query-disjoint NFCorpus train/dev partitions, selected dev nDCG@10 was 0.02290 and Recall@100 was 0.06577 versus BM25 0.26816 and 0.20277. The paired nDCG@10 difference was -0.24526 (95% query-bootstrap CI [-0.27692, -0.21446]). The outcome is negative; BM25 remains stronger. This is from-scratch development training, not pretrained fine-tuning, paper-disjoint transfer, or confirmatory test evaluation. The official test qrels were not read. See the dedicated model card and training report.

## Pretrained reference and feasibility continuation

Frozen, quantized ONNX models were evaluated with CPUExecutionProvider on the same 324 NFCorpus dev queries: all-MiniLM-L6-v2 dense nDCG@10 0.3036, BM25+MiniLM RRF 0.3099 (k=10 selected on dev), and MS MARCO cross-encoder reranking BM25 top-50 nDCG@10 0.2965. The full BM25 and TF-IDF scores were 0.2682 and 0.2662. These are exploratory comparisons, not fine-tuned-model results. Cross-encoder Recall@100 is capped at the candidate pool's 0.1790.

The scratch model's random-pair document cosine averaged 0.9874, and 99.0% of documents exceeded 96 tokens (median raw length 358 WordPieces). Gradients passed finite-difference checks; anisotropy, severe truncation and weak learning from random initialization are leading explanations, not proven unique causes. Pretrained fine-tuning remained blocked by missing PyTorch/Transformers, CPython 3.13-only runtime, disabled package index/unreachable proxy, and no trainable pretrained weights. See [diagnostics](reports/nfcorpus-transformer-diagnostics-v1.json), [frozen-baseline card](model_cards/SCIENTIA_NFCORPUS_FROZEN_BASELINES_V1.md), and [environment audit](GPU_ENVIRONMENT_AUDIT_2026-12-15.md). Test qrels were not read.
