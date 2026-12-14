# Scientia AI 4.0 novelty audit

> **Historical audit.** For the final adaptive evidence-acquisition question, use the expanded 25-work [focused prior-art audit](../research/novelty_audit_adaptive_acquisition_v2.md), which reflects the December 2026 full-corpus experiment and does not claim algorithmic novelty.

**Audit date:** 14 December 2026. This is a positioning review, not a systematic review.

## Conclusion

The working title describes an important engineering and evaluation question. The current code and evidence do not justify a novelty claim for cost-aware adaptive retrieval, confidence-based routing, selective retrieval, or evidence verification. Prior work already routes retrieval based on query complexity or model confidence, while recent work explicitly optimizes quality against latency and token cost. The SciFact study is now complete, but it finds no confirmed quality-preserving cost reduction: the router fails noninferiority, and the post-run split-overlap audit makes inference exploratory. Any follow-up would need globally paper-disjoint splits, broader datasets, and independent evidence evaluation.

## Closest prior work

| Work | Relevant overlap | Difference Scientia would need to establish |
| --- | --- | --- |
| [Adaptive-RAG, NAACL 2024](https://aclanthology.org/2024.naacl-long.389/) | Learns to select increasingly complex retrieval/QA strategies from query complexity. | Scientific evidence actions, paper-level evaluation, calibration, and a cost-matched comparison would need to be shown as a substantive advance, not a new domain label. |
| [FLARE, 2023](https://arxiv.org/abs/2305.06983) | Iteratively retrieves when generated future content has low-confidence tokens. | Scientia's evidence-sufficiency and additional-retrieval action overlaps the confidence trigger. Any difference requires a defined task and baseline. |
| [Self-RAG, ICLR 2024](https://openreview.net/forum?id=hSyW5go0v8) | Learns retrieval, generation, and self-critique decisions, including support judgments. | A separately trained light router and explicit inference cost accounting could differ, but this needs same-data experiments. |
| [Cost-Aware Query Routing in RAG, 2026](https://arxiv.org/abs/2606.02581) | Routes among strategy bundles with a scalar objective trading quality against latency and token cost. | Its direct overlap means the utility equation alone cannot be a contribution. Scientia needs a careful method comparison and a genuinely different scientific-QA setting or empirical finding. |
| [CARE, 2026](https://www.sciencedirect.com/science/article/pii/S0306457326006771) | Lightweight cost-aware binary routing between hybrid retrieval and a more expensive reasoning retriever, evaluated on BEIR-derived QA. | A multi-action scientific router would need to outperform this type of simple gate at equal cost under globally independent evidence-paper groups; the current study does not establish that. |

## What the repository actually establishes

The branch evaluates fixed BM25, dense, RRF, reranking, figure-search, NLI, and QA pathways. It includes one small matched figure gallery and multi-seed NLI results. It does not implement a learned retrieval router, matched-budget random routing, a validation-selected cost objective, calibrated action probabilities, or a quality-cost Pareto frontier. Current serving selects a fixed lexical path by default and an explicitly enabled dense path for staging.

## Minimum evidence for a future novelty claim

1. Pre-register a paper-disjoint data split with independent train, validation, calibration, and test partitions.
2. Log per-query outcomes and measured compute cost for each eligible action. Ensure every probe or feature is charged.
3. Compare fixed retrieval, Adaptive-RAG-style query-complexity routing, confidence thresholds, random matched-budget routing, and a learned router.
4. Select weights using validation only, evaluate once on the held-out test, and bootstrap at paper level.
5. Include retrieval quality, answer/evidence quality, calibration, abstention, latency, memory, and action frequency.
6. Ask independent reviewers to judge evidence sufficiency, citation correctness, and unsupported claims. Keep unjudged items unlabeled.
7. Search the literature again before submission. This audit can become stale.

## References

- Jeong et al. “Adaptive-RAG: Learning to Adapt Retrieval-Augmented Large Language Models through Question Complexity.” NAACL 2024.
- Jiang et al. “Active Retrieval Augmented Generation.” 2023.
- Asai et al. “Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection.” ICLR 2024.
- “Cost-Aware Query Routing in RAG: Empirical Analysis of Retrieval Depth Tradeoffs.” 2026.
- “When is LLM-based reasoning retrieval worth the cost? Lightweight cost-aware query routing for retrieval-augmented generation.” Information Processing & Management, 2026.
