# NFCorpus grouping gate result

The NFCorpus protocol was frozen before test qrels were opened. The frozen qrels were then used only to build the predeclared global evidence/query graph. That graph has 23 connected components for 3,237 judged queries. One component contains 3,214 queries, connected transitively by shared positive evidence-document IDs. The deterministic 60/15/15/10 assignment therefore produced 3,214 train queries, 11 validation queries, 12 calibration queries, and **zero test queries**. The independent-component gate failed.

No NFCorpus retrieval outcomes, policy comparisons, or neural adapter training were run. The full 3,633-document corpus remains intact. The test qrels were not used to compute a retrieval metric. The frozen protocol, source qrel hashes, graph membership, and zero cross-partition violations are in `nfcorpus-freeze-v1.json` and `nfcorpus-global-grouped-splits-v1.json`.

This is a benchmark-design blocker, not evidence for or against the router. NFCorpus cannot supply the requested independent grouped test under this protocol. ArguAna was then considered under its own frozen protocol.
