# MiniLM staging checkpoint model card

The staging checkpoint is `training/step2`, derived from the pinned [MiniLM pilot encoder](MINILM_PILOT.md). It was trained for two optimizer steps on authored synthetic pairs. Exact weights, optimizer tensors and training-manifest SHA-256 hashes are recorded in the [recovery manifest](../../RECOVERY_MANIFEST.json). It is an engineering verification checkpoint.

| Gate | Evidence |
| --- | --- |
| Data and checkpoint provenance | Authored training pairs, pinned base encoder and rebuilt immutable version, with separate-session recovery verified. [Restore report](../reports/kaggle-restore-smoke.json) |
| CPU/GPU execution and safety | Real authenticated CPU/GPU response, cross-tenant denial, staging-only flag, lexical fallback and prior model re-selection. [Live inference](../../docs/upgrade/LIVE_INFERENCE.md) |
| Evaluation and calibration | No independent superiority, calibration or reliability experiment for the staged checkpoint. The MuLMS dense study used the frozen base encoder, which is a distinct artifact. [Dense report](../reports/m3-mulms-dense-caption.json) |
| Promotion | Experimental staging only. Caption BM25 and lexical retrieval remain defaults. [Promotion protocol](../M3_FIGURE_EVALUATION_PROTOCOL.md) |

The staged checkpoint should not be used to infer scientific correctness or to verify claims. Its availability demonstrates architectural integration and recovery, with no implied generalization from the authored examples.
