# PMC scientific figure acquisition pilot

The frozen acquisition contains **nine figures from three papers**, with four training, one validation, and four test figures. Each paper belongs to one partition. This convenience sample validates acquisition, rights screening, and reproducibility. The planned 100-paper pilot and its independent judgments remain open. [PMC Cloud access](https://pmc.ncbi.nlm.nih.gov/tools/pmcaws/) · [PMC reuse policy](https://pmc.ncbi.nlm.nih.gov/about/copyright/)

The allowlist records which figures were individually reviewed and why they were included. The allowlisted figures are author-generated examples with no separate permissions block or external credit in their captions. Ambiguous credits and adaptations were excluded. The source manifest records official object URLs, exact metadata and JATS SHA-256 values, and per-image checksums. The frozen manifest preserves attribution, licenses, figure IDs and partition counts. The reviewed JSONL maps figure IDs to source captions and image paths.

```sh
python scripts/acquire_pmc_figures.py research/corpora/pmc-figure-pilot/review.json \
  .codex-test/research/pmc-figure-pilot
cmp research/corpora/pmc-figure-pilot/frozen.json .codex-test/research/pmc-figure-pilot/frozen.json
```

The sample is small and concentrated on charts and graph layouts. It does not cover the breadth needed for retrieval comparisons, tables, OCR or extraction claims. Source figures and captions stay in private artifact storage. The initial [leakage audit](leakage-audit.json) found no flagged pairs among 36 comparisons using grayscale difference hashes at Hamming distance at most six. No DOI aliases were found among the two available DOIs. The preprint without a DOI requires separate lineage review. The screen can miss cropped, recolored or otherwise transformed duplicates. Negative pages, human annotations and a separately frozen evaluation population are still required before held-out scoring.
