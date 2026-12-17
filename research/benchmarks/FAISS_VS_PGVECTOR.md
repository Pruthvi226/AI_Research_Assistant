# FAISS versus pgvector

The benchmark used 10,000 seeded and L2-normalized synthetic vectors with 384 dimensions. Both systems answered the same 100 independent queries at K=10 against FAISS exact inner-product similarity as ground truth. Cosine and inner-product rankings coincide for these normalized vectors. FAISS 1.16 ran in-process with one OpenMP thread. PostgreSQL 16.15 with pgvector 0.6.0 used one loopback client and owner, model-revision and kind predicates. HNSW engines used their respective defaults. The pgvector HNSW expression index was confirmed in a subsequent EXPLAIN control. PostgreSQL may choose a filtered exact plan when it estimates that plan is cheaper. The benchmark does not record the execution plan for every timed query.

| Path | Recall@10 | p50 ms | p95 ms | p99 ms | Queries/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| faiss exact | 1.000 | 0.793 | 0.853 | 0.943 | 1209.5 |
| faiss hnsw | 0.124 | 0.123 | 0.227 | 0.323 | 6094.1 |
| pgvector exact | 1.000 | 8.648 | 11.966 | 15.323 | 111.2 |
| pgvector hnsw | 1.000 | 8.178 | 10.185 | 13.896 | 118.1 |

FAISS exact construction took 0.013 s and serialized to 14.65 MiB. FAISS HNSW construction took 1.577 s and serialized to 16.02 MiB. PostgreSQL COPY with all indices active took 59.52 s. Its embedding table plus indices occupied 41.48 MiB, including a 19.54 MiB HNSW index. PostgreSQL latency includes network, tenant filtering and connection handling. Synthetic vectors have no human relevance labels, so nDCG and MRR were not measured. FAISS exact was faster here. Recall is highly sensitive to search settings and vector distributions. The 100K and 1M tiers, filtered ANN across many tenants, incremental-update latency, RSS and concurrent vector throughput remain unmeasured.

[Raw aggregates](postgres-loopback-results.json) · [Runner](../../scripts/benchmark_postgres.py) · [Database profile](../../docs/upgrade/DATABASE_MIGRATION.md)
