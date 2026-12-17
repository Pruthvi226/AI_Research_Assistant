# SQLite versus PostgreSQL

The benchmark ran SQLite WAL and a loopback PostgreSQL 16.15 server on the same Kaggle host. Both used the same application repositories, equivalent auth and document indexes, one synthetic account, 250 documents and seeded histories. PostgreSQL used a three-connection pool. Each row represents 100 independent operations. Client latency includes connection acquisition and result conversion. The authentication operation queries the existing session join; it does not run password hashing.

| Engine | Operation | Clients | p50 ms | p95 ms | p99 ms | Operations/s |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| sqlite | auth | 1 | 0.797 | 3.946 | 6.832 | 721.8 |
| sqlite | documents | 1 | 0.665 | 0.781 | 0.822 | 1389.4 |
| sqlite | history | 1 | 0.550 | 0.648 | 0.685 | 1690.4 |
| sqlite | write message | 1 | 12.795 | 18.766 | 23.459 | 73.0 |
| sqlite | auth | 4 | 1.746 | 4.231 | 6.436 | 1810.5 |
| sqlite | documents | 4 | 2.076 | 3.793 | 4.496 | 1722.0 |
| sqlite | history | 4 | 1.953 | 2.795 | 3.412 | 1860.5 |
| sqlite | write message | 4 | 6.667 | 11.993 | 739.651 | 117.7 |
| postgres | auth | 1 | 0.646 | 0.859 | 0.971 | 1430.5 |
| postgres | documents | 1 | 0.714 | 1.071 | 1.128 | 1248.0 |
| postgres | history | 1 | 0.611 | 0.930 | 1.065 | 1427.0 |
| postgres | write message | 1 | 2.072 | 2.265 | 2.379 | 475.3 |
| postgres | auth | 4 | 2.421 | 3.235 | 10.073 | 1158.7 |
| postgres | documents | 4 | 2.804 | 3.510 | 4.564 | 1055.9 |
| postgres | history | 4 | 2.485 | 3.506 | 4.897 | 1150.6 |
| postgres | write message | 4 | 2.883 | 5.007 | 7.179 | 893.0 |

PostgreSQL had lower session-read and write tails in this run. SQLite had lower single-client document and history tails. At four clients the three-connection PostgreSQL pool can add queue time. Local results do not establish capacity for managed PostgreSQL. Separate browser and API tests exercised end-to-end authentication. The vector and full-text paths only apply to PostgreSQL. This comparison does not include hosted I/O, database process memory, long-running queries, failover or connection exhaustion.

[Raw aggregates](postgres-loopback-results.json) · [Runner](../../scripts/benchmark_postgres.py)
