# Scientia AI 3.0 portfolio case study

**Audience:** Microsoft Applied Sciences Specialist and Amazon Applied Science Internship reviewers.

## Technical case study

Researchers need to retrieve useful evidence across papers, inspect its source, and know when an answer or ranking deserves less confidence. Scientia combines a React research workspace with a Flask API and durable research artifacts. The keyless baseline uses expanded BM25 for document retrieval, and caption BM25 remains the default for scientific figures. The optional model path supports controlled experimentation with checksum-verified model artifacts.

The main comparison used the official MuLMS-Img test partition restricted to the same 43 candidates with captions and published human image-text transcriptions. We evaluated 76 published domain-expert queries and counted a hit when a known associated figure appeared at the cutoff. The pinned MiniLM dense caption encoder used normalized embeddings. Unlisted query–figure pairs were unjudged. An exploratory paired query bootstrap used 2,000 resamples with seed 42. [Protocol and rights audit](upgrade/M3_EXTERNAL_JUDGMENTS.md)

| Known-target metric | Caption BM25 | Dense captions | Human transcription BM25 |
| --- | ---: | ---: | ---: |
| Hit@1 | 55.3% | 53.9% | 28.9% |
| Hit@5 | 86.8% | 93.4% | 52.6% |
| Hit@10 | 93.4% | 93.4% | 60.5% |
| MRR@10 | 0.706 | 0.685 | 0.387 |

Dense Hit@5 improved by 6.6 percentage points, with an exploratory 95% interval of 0.0 to 14.5 points. Lower dense Hit@1 and MRR, plus an interval touching zero, supported retaining caption BM25 as the default. Human transcription is a published reference. A separate Tesseract run returned text on eight of nine rights-reviewed PMC figures. It measures execution and text yield. Recognition accuracy and matched pixel-based retrieval remain open. [Manuscript](../research/manuscript/SCIENTIA_AI.md) · [Publication figure](../research/manuscript/mulms-retrieval.pdf)

The transfer work used a different MiniLM checkpoint trained on authored smoke pairs. Flask checks artifacts, lazily or proactively initializes the model, and serves real authenticated evidence on CPU or GPU through an experimental route. One model and one owner/version/checksum-scoped document embedding matrix are retained per process. Chromium rendered GPU evidence. On an 80-record loopback workload, startup warm-up returned lexical evidence in 19.5 ms while the GPU was still loading. A cached warm GPU request had a 21 ms median versus 151 ms uncached. Across 300 requests at concurrency 1, 4 and 8, there were no HTTP errors or timeouts. Fallback rates of 0%, 78% and 91% exposed the concurrency ceiling. [Measured application results](upgrade/LIVE_INFERENCE.md)

Responsible AI controls include tenant checks before model work, attributable evidence, experimental models disabled by default, source and license records, private reviewer packets, and honest separation of recovered reports from historical unreproduced claims. Independent human judgments, calibrated claim and QA evaluation, and authorized hosted production checks remain open. [Acceptance matrix](upgrade/FINAL_ACCEPTANCE_MATRIX.md)

## Resume bullets

- Built a Flask and React scientific research workspace with tenant-scoped document retrieval, source-backed answers, frozen experiments, and authenticated experimental CPU/GPU inference verified through HTTP and Chromium.
- Benchmarked lexical and dense caption retrieval on 76 published MuLMS-Img queries across 43 figures. Measured 93.4% versus 86.8% known-target Hit@5 and retained BM25 after weaker dense top-rank results and an inconclusive paired interval.
- Added checksum-verified startup warm-up and corpus embedding reuse. Reduced median warm GPU loopback latency from 151 ms to 21 ms on an 80-record workload and quantified lexical fallback across 300 authenticated load requests.

## Two-minute explanation

**0:00–0:30.** I built Scientia to help researchers move from a paper or figure to evidence they can inspect. Flask and React support authenticated uploads, owned corpora and source-linked evidence. The default lexical pipeline works on CPU.

**0:30–1:10.** I compared caption BM25 with pinned MiniLM embeddings on 76 published MuLMS queries over 43 figures using an identical gallery. Dense Hit@5 was 93.4%, compared with 86.8% for BM25. Dense did worse at rank one and on reciprocal rank. The paired interval included zero, and the dataset supplied known associations with incomplete relevance, so I kept BM25 as the default. The separate OCR run established that the engine operated on the sampled figures.

**1:10–1:45.** I integrated a separately identified test checkpoint into the real authenticated API and verified CPU and GPU retrieval in Flask and GPU evidence in the browser. The server checks artifact hashes before loading. Startup warm-up moves the heavy initialization off the first request path, and the scoped cache avoids encoding an unchanged corpus repeatedly.

**1:45–2:00.** The warm GPU median went from 151 ms to 21 ms on a local workload. At higher concurrency, frequent lexical fallback showed the capacity tradeoff. The result is an engineering portfolio candidate. Scientific promotion and production deployment require separate evidence.

## Five-minute technical presentation

| Time | Slide | Evidence to show |
| --- | --- | --- |
| 0:00–0:45 | Problem and baseline | The paper workspace, owned corpus, BM25 and inspectable evidence |
| 0:45–1:40 | Experimental design | Frozen MuLMS population, known associations, pinned encoder and paired query bootstrap |
| 1:40–2:40 | Results and decision | The publication figure, Hit@5 improvement, weaker top rank and retained baseline |
| 2:40–3:45 | GPU transfer and constraints | Artifact verification, asynchronous warm-up, readiness, cache and lexical fallback |
| 3:45–4:30 | Operational evidence | CPU/GPU HTTP, real Chromium evidence, tenant denial and local load results |
| 4:30–5:00 | Limits and release | Rights and independent annotation gates, tracked versus historical evidence, and Level A scope |

## Twenty technical interview questions

1. **What scientific question did you test?** Whether dense caption embeddings locate published figure associations more effectively than caption BM25 on the same frozen candidate gallery. The comparison was exploratory.
2. **Why retain caption BM25?** Dense captions improved Hit@5 but lost at rank one and on MRR. The bootstrap interval on the Hit@5 difference reached zero. BM25 is a useful CPU baseline without model initialization.
3. **Why use known-target Hit@K?** The release gives query–figure associations but lacks exhaustive graded judgments. Hit@K measures recovery of an association without treating unjudged figures as negatives.
4. **How did you keep comparisons fair?** All compared methods used the same 76 queries and 43 eligible test figures. The manifest hashes the frozen population and input annotations.
5. **What does the confidence interval tell you?** The exploratory paired Hit@5 interval was 0.0 to 14.5 percentage points above BM25. Query resampling preserves paired measurements but does not account for dependence among queries from the same paper.
6. **What were the negative findings?** Dense captions had lower rank-one and reciprocal-rank scores. Published transcriptions also ranked fewer known targets than captions in this diagnostic. Neither result establishes how a real OCR engine or visual model would rank the same gallery.
7. **How did you distinguish OCR from transcription?** The MuLMS comparison indexed published human text. The Tesseract smoke ran independently on nine approved PMC images and measured execution and output yield.
8. **What do you need to test image retrieval?** A rights-reviewed gallery and aligned queries and targets for every method. Graded claims need independent labels. Any CLIP or late-interaction result needs its own documented preprocessing and scoring.
9. **How are evaluation artifacts made reproducible?** Immutable source and corpus digests, model revision, deterministic evaluation inputs, a bootstrap seed, tracked code and reports, and verified private snapshots for model and review artifacts.
10. **Are the experimental serving and caption benchmark checkpoints the same?** No. The caption benchmark uses a pinned frozen base encoder. Serving was verified with a separately identified two-step authored-data checkpoint to test integration and recovery.
11. **How do you verify model integrity?** Registry entries name the staged version and training manifest hash. Artifact loading checks file hashes against that manifest before the model responds.
12. **What makes the model ready?** Selected artifact validation, model and tokenizer initialization, and a finite embedding probe. Model readiness is exposed separately from base API readiness.
13. **Why did the first call return lexical evidence?** Model warming and inference share one bounded worker slot. When the model is warming, requests can return attributable lexical evidence promptly with an explicit fallback reason.
14. **What makes the document cache tenant safe?** The sole in-memory matrix is keyed by authenticated owner, immutable corpus version and verified record checksum. The API checks ownership before dense or fallback retrieval.
15. **What was the throughput bottleneck?** One dense request runs per process. Most requests at concurrency four or eight fell back. Mixed latency and throughput cannot be attributed to dense performance.
16. **How did you test actual integration?** Authenticated requests reached the running Flask server over loopback. The tests verified CPU/GPU responses, version selection, invalid input, anonymous and cross-tenant denial, fallback, and real Chromium GPU evidence.
17. **How would you roll back a model?** Disable the experimental flag or select the previous verified registry version and restart the staging process. Model re-selection was tested locally. Production rollback still needs an authorized rehearsal.
18. **What can you say about scientific QA quality?** The tracked QASPER development experiment achieved Answer F1 0.113 and Evidence F1 0.179 at 97.0% coverage. High coverage relative to evidence quality motivates calibration and stricter abstention. Historical QA figures have separate, unrecovered provenance.
19. **How did you handle copyrights and human review?** Reviewed source rights individually for the PMC seed, retained attributions and exclusions, and stored images and blinded packets privately. Reviewer aliases are unassigned and no human judgments have been invented.
20. **What would qualify this for scientific and production release?** A rights-reviewed confirmatory gallery, independent labels and calibrated claim/QA evidence for scientific release. Production additionally needs authorized staging, representative load, identity, retention, monitoring, security and rollback verification.

## Reproducible demo

1. Follow the [environment and install commands](upgrade/REPRODUCIBILITY.md). Start the isolated API with `python scripts/upgrade_baseline.py serve` and configure the frontend URL as `http://127.0.0.1:5011`.
2. Sign in with a test account, upload the authored PDF generated by `python scripts/make_test_pdf.py`, and inspect the source-backed answer and its evidence.
3. Import [authored corpus records](../research/fixtures/records.jsonl) in Research Lab, freeze and index the corpus, then retrieve a lexical result. Run the evaluator with [the fixture queries](../research/fixtures/queries.json).
4. If the optional staging profile is configured, show model readiness, select **Try experimental retrieval**, and point to the model or fallback metadata. Use [the isolated CPU/GPU setup](upgrade/LIVE_INFERENCE.md).
5. Close with the published figure, acceptance matrix and deployment boundary. [Screenshots](screenshots/) · [Level A release notes](upgrade/RELEASE_CANDIDATE.md)
