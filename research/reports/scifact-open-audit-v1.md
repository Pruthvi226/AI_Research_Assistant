# SciFact-Open audit status

This is an artifact audit of the prior SciFact-Open run; no new SciFact-Open test metric was computed. The saved neural report covers 118 queries and 245 pooled evidence-bearing pairs (54 cited-evidence pairs). The frozen base model macro-F1 was 0.637 on pooled evidence pairs; three saved NLI fine-tuning seeds scored 0.836, 0.816, and 0.825. On cited evidence, the corresponding scores were 0.453 for base and 0.713, 0.741, and 0.725 for the seeds. These are the report's retained outcomes, not independently replayed results.

The corpus and labels do not provide a genuine neutral-class population for these pairs. Neutral predictions on evidence pairs count as misses; unjudged candidate pairs are excluded. Therefore the reports cannot establish neutral recall, calibration over neutral claims, or end-to-end 500K-gallery claim verification. No fine-tuned checkpoint weights were found in the workspace; only checkpoint/config hashes and prior aggregate reports are retained. Training provenance and exact replay remain unverified until those weights and environment are restored.

Primary artifacts: `level-b-scifact-open-neural.json`, `level-b-scifact-open-lexical.json`, `level-b-scifact-nli-frozen.json`, and the per-seed reports. This audit preserves their scope and limitations without relabeling the outputs as a new validation.
