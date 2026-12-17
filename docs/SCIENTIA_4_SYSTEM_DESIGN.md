# Scientia AI 4.0 system design

## Runtime architecture

```mermaid
flowchart LR
  U[Researcher] --> W[React workspace]
  W -->|HTTPS bearer session| A[FastAPI and Uvicorn]
  A --> D[(SQLite development profile)]
  A --> P[(PostgreSQL and pgvector profile)]
  A --> F[Scoped PDF and artifact storage]
  A --> L[Lexical retrieval and extractive QA]
  A --> M[Opt-in model registry]
  M --> N[Dense retrieval and verification models]
  A --> J[Bounded application jobs]
  J --> Q[Separate research worker]
```

## Request path

1. The React client sends an authenticated request. The API validates the input size and schema, checks the session, and applies the requesting user's ownership scope.
2. Document operations validate file type, byte limits, and PDF parsing constraints before writing to the configured private storage root.
3. The keyless CPU path uses expanded BM25 and extractive QA. Answers include source spans and page metadata where available. Unsupported or empty evidence can produce an abstention.
4. Lab corpora are imported into owner-scoped, immutable versions. Freeze operations record manifests and checksums. Retrieval rebuilds a scoped lexical handle and checks manifest integrity.
5. Optional model serving requires an operator-selected registry entry. The server verifies SHA-256 inventory and a readiness probe, loads local-only model artifacts, caches a bounded corpus embedding matrix, and falls back to lexical retrieval on busy, missing, timed-out, or invalid-model paths.
6. Long research imports and index jobs run through a separate worker process. The API does not train models in request threads.

## Persistence and deployment profiles

SQLite supports local development. PostgreSQL migrations and pgvector routes support the durable deployment profile. Relational and vector migrations, copied-database recovery, and local backup/restore have disposable-environment evidence. Uploaded PDFs and generated artifacts require persistent object or mounted-volume storage alongside PostgreSQL. The free Render profile uses ephemeral filesystem storage and is for disposable demonstrations only.

## Research components

| Component | Implemented | Limit |
| --- | --- | --- |
| BM25 | Default retrieval and fixed baseline | Experimental Research Lab route can choose BM25, dense, RRF, or RRF with cross-encoder; falls back to BM25 when optional components are unavailable |
| Dense retrieval | Frozen/fine-tuned offline comparisons and opt-in serving | Model serving is disabled by default and bounded to small corpora |
| RRF and cross-encoder reranking | Offline comparisons | No cost-matched learned selective reranking |
| Claim verification | Lexical, frozen NLI, and three fine-tuned seeds | Incomplete three-class held-out labels |
| QA | Extractive fallback and evidence-conditioned generation evaluation | No independent semantic support audit |
| Multimodal | Caption, OCR, CLIP, and fusion runs on a small rights-reviewed gallery | Independent relevance and OCR labels remain open |
| Adaptive routing | Research question and utility specification | Router code, training data, and evaluation are not implemented |

## Operations

The CI workflow runs backend checks, frontend checks, database checks, and container jobs on hosted Linux runners. Docker Compose includes keyless CPU and optional research profiles. Local measurements do not establish hosted latency, throughput, multi-worker behavior, or 100k-record capacity. See [`FASTAPI_MIGRATION.md`](upgrade/FASTAPI_MIGRATION.md), [`DATABASE_MIGRATION.md`](upgrade/DATABASE_MIGRATION.md), and [`LEVEL_C_FINAL_REPORT.md`](../LEVEL_C_FINAL_REPORT.md).
