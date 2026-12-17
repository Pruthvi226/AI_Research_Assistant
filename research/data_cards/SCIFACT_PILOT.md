# SciFact pilot data card

Source: [BEIR SciFact publisher card](https://huggingface.co/datasets/BeIR/scifact),
declared CC-BY-SA-4.0; train relevance labels from
[BEIR SciFact qrels](https://huggingface.co/datasets/BeIR/scifact-qrels).
Attribution: SciFact, Wadden et al. (2020), and BEIR, Thakur et al. (2021).
This project makes no claim to owning or independently verifying paper findings.

Subsequent original-source review found layered terms: [SciFact's original
license](https://github.com/allenai/scifact/blob/master/LICENSE.md) assigns
CC-BY-4.0 to claims/evidence annotations and ODC-By-1.0 to the S2ORC abstracts.
The mirror's CC-BY-SA declaration is retained faithfully in the frozen M1
manifest, but is not a complete account of underlying obligations. Honor the
original attribution/database terms as well. No frozen records were rewritten
and no trained weights were published. Any redistribution or promotion requires
review of these combined terms rather than treating the allowlist as legal proof.

The pinned revisions, retrieval date, file checksums and exact selection counts
are in `scifact-pilot-source.json`. Of 809 training queries, 184 had all positive
documents in the first 1000 mirror corpus records; the first 30 numeric IDs were
selected before running the baseline. The data are public scientific abstracts,
not full-text papers, and no page geometry is inferred. All 1000 records passed
the initial exact/schema/license-declaration gate. Paper domains are unreported;
English is the declared source language. Near duplicates and domain bias have
not been audited. Selection and gallery restriction introduce substantial bias.

No test labels were used in M1, no private uploads were included, and no data
were transmitted to an AI provider. Data stays local; only source metadata and
measured ID/ranking artifacts are retained in source control. Reuse must honor
the source terms, attribution and share-alike obligations. Suitable for local
software/pilot evaluation; insufficient for clinical claims or model promotion.
