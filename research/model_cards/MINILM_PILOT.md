# MiniLM retrieval pilot model card

Frozen encoder: `sentence-transformers/all-MiniLM-L6-v2`, revision
`c9745ed1d9f207416be6d2e6f8de32d1f16199bf`, Apache-2.0, 384 dimensions.
Reranker: `cross-encoder/ms-marco-MiniLM-L6-v2`, revision
`233902d25c440f23af6f7d6e94d2946bac0bee0a`, Apache-2.0. Sources:
[encoder card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
and [reranker card](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2).
Models are English-focused ranking tools; relevance does not establish truth.

The project compares exact normalized inner-product search, deterministic RRF
and reranking. Safe serialization is required and remote custom code is disabled.
The tiny adapted encoder uses shared query/document weights and 16 licensed
training pairs. Training manifests record safe checkpoint hashes and reload
equivalence. It is a research candidate only, with no approved online use.

See M2.md and measured artifacts for results. Every exploratory nDCG comparison
interval spans zero; tiny adaptation did not improve frozen RRF. Source-domain
bias, pretraining overlap, paragraph truncation, near duplicates, small sample
size and single seed limit interpretation. Unsupported uses include clinical or
other consequential decisions, scientific fact certification, protected-trait
inference and claims of SOTA or employer-scale deployment. No private documents
or user queries were used to train these candidates.
