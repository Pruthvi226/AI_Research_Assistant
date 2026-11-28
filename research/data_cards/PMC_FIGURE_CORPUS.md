# Candidate PMC figure corpus

Use the [PMC Open Access Subset](https://pmc.ncbi.nlm.nih.gov/tools/openftlist/) through an [authorized retrieval service](https://pmc.ncbi.nlm.nih.gov/tools/developers/) after source review. PMC states that some images and other material may have distinct rights. Inspect the article license and the individual figure's credit line before collection. Exclude figures with unclear rights, incompatible licenses, or third-party material whose reuse has not been confirmed. [PMC copyright notice](https://pmc.ncbi.nlm.nih.gov/about/copyright)

The first freeze accepts CC BY 4.0 and CC0 1.0 for both levels. A curator must verify each rights declaration and record source attribution. The validator checks the declaration format and image bytes. It cannot establish copyright ownership. Keep the reviewed JSONL and images private until publication rights and attribution are verified.

One JSON object per figure contains the following string fields.

| Fields | Required contents |
| --- | --- |
| `paper_id`, `figure_id` | Canonical PMC accession and stable figure ID within the article |
| `split` | Preassigned `train`, `validation` or `test`, grouped by paper before scoring |
| `caption` | Original source caption |
| `asset`, `asset_sha256` | Relative image path and lowercase SHA-256 |
| `article_license`, `figure_license` | Canonical Creative Commons license URLs |
| `rights_evidence`, `attribution` | Source PMC article URL, optionally with a figure fragment, and credit statement |

```sh
python scripts/freeze_figure_corpus.py .codex-test/research/pmc-reviewed.jsonl \
  .codex-test/research/pmc-images .codex-test/research/pmc-freeze.json
```

The manifest records the input checksum, paper and figure counts, asset and caption hashes, and source provenance. Exact image and normalized caption duplicates are rejected even within one split. Review near-duplicate images and versions of the same paper separately, then freeze independent visual and caption-derived query judgments. This increment validates synthetic fixture data. A [nine-figure public-source acquisition pilot](../corpora/pmc-figure-pilot/README.md) is frozen. Independent annotations have yet to be collected.

## Caption retrieval baseline

Freeze judgments before model selection. Use a JSON array whose records contain a unique `id`, query `text`, `origin` (`caption_derived` or `independent_visual`), and a `relevant` object mapping `PMC_ID/figure_id` to integer grades from 1 to 3. Supply the SHA-256 recorded at the judgment freeze. Candidate figures are restricted to the chosen partition.

```sh
python scripts/evaluate_figure_captions.py reviewed.jsonl frozen.json judgments.json report.json \
  --queries-sha256 FROZEN_JUDGMENT_SHA256 --split test
```

The report keeps per-query rankings, relevance grades and latency, with Recall@1/5/10, MRR@10 and nDCG@10 grouped by query origin. The runner was checked on authored fixtures. Public measurements still require reviewed figures and independent judgments.
