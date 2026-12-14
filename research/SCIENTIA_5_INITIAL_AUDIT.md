# Scientia AI 5.0 initial audit

**Branch:** `upgrade/scientia-5-gpu-scientific-research`
**Base:** `9946061d369a85fa9a13de3bf7f06de0f0dfb20f` (Scientia 4 continuation)
**Scope:** GPU feasibility, research integrity, available local data, and continuation status. No deployment was attempted.

## Environment and inputs

- NVIDIA RTX 3050 Laptop GPU, 6 GB VRAM; CUDA-capable CuPy 14.2 and ONNX Runtime 1.32 are available. PyTorch and Kaggle CLI/authentication are unavailable. The CUDA kernel cache needed a workspace-local directory and elevated execution to compile NVRTC kernels.
- A local ArguAna corpus, queries, qrels and three-retriever ranking archive were available in ignored `.codex-test` storage. The SciFact-Open private checkpoint and source data were not present. Only existing tracked reports can support statements about those experiments.
- At audit time, the system drive had under 700 MB free and less than 2.5 GB available RAM. Installing the CUDA PyTorch stack or restoring large checkpoints was not feasible in this session.
- No Kaggle credentials/session or authorized external training session were available. No checkpoint was fetched from an external account.

## Experiment boundaries

The Scientia-EAR development study uses only ArguAna train and validation queries. Its analysis/training code filters qrels and rankings using the split manifest before computing outcomes. Calibration and test qrel records are not consumed by the new experiment. The 140-query test results already present in Scientia 4 remain sealed from this new model and were not used for design, fitting, or selection.

The analysis is retrospective and development-only. The split itself was constructed from qrel-connected groups in a prior phase; it is not a fresh official test protocol. Validation had already been used for prior action selection, and validation-driven early stopping makes model metrics exploratory. Unjudged documents are used as ranking proxies only under an explicit false-negative assumption; the negative-rank sensitivity analysis shows performance degrades when this assumption is relaxed.

## Outcome

The candidate model is a 961-parameter, 12→32→16→1 pairwise RankNet-style MLP trained in FP32 on the RTX 3050 using CuPy custom backpropagation. It is a practical GPU-training demonstration, not a transformer, not an evidence-reasoning model, and not a novel learning-to-rank method. The development results do not support promotion: simple fixed fusion is stronger on the observed validation pool, while the learned residual and direct models are weaker or uncertain. No held-out Scientia-EAR score is reported.

## External blockers

Fresh Kaggle restore, private checkpoint access, new independent labels, cross-dataset validation, and publication-quality independent review remain unavailable. GitHub push is separately blocked by invalid local `gh` authentication and network/proxy failure. These do not prevent the local experiment package from being reviewed or rerun with the included scripts and authorized local assets.
