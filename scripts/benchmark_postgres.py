"""Compare workspace reads and vector retrieval on a dedicated PostgreSQL fixture database."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
from statistics import median
import sys
import tempfile
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from database import DBManager
from persistence import postgres_engine


def measure(fn, count, concurrency):
    def once(index):
        start = time.perf_counter()
        value = fn(index)
        return (time.perf_counter() - start) * 1000, value
    start = time.perf_counter()
    with ThreadPoolExecutor(concurrency) as pool:
        results = list(pool.map(once, range(count)))
    elapsed = time.perf_counter() - start
    samples = sorted(duration for duration, _ in results)
    return {
        "p50_ms": median(samples), "p95_ms": samples[(95 * count + 99) // 100 - 1],
        "p99_ms": samples[(99 * count + 99) // 100 - 1], "operations_per_second": count / elapsed,
    }, [value for _, value in results]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vectors", type=int, default=10_000)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    url = os.environ["SCIENTIA_BENCHMARK_POSTGRES_URL"]
    postgres = DBManager(url)
    postgres.verify_schema()
    owner = "benchmark-" + uuid.uuid4().hex
    db_results = {}
    with tempfile.TemporaryDirectory() as folder:
        sqlite = DBManager(str(Path(folder) / "fixture.db"))
        for name, db in (("sqlite", sqlite), ("postgres", postgres)):
            db.create_user(owner, owner + "@example.test", "synthetic-not-a-password-hash")
            db.save_auth_session(owner + "-fixture-token", owner, 2**31)
            for i in range(250):
                doc = f"{owner}-{i}"
                db.save_document(doc, f"{i}.pdf", "", {}, owner, chunks=["authored research corpus"])
                db.add_chat_msg(doc, "user", "fixture inquiry", owner)
            metrics = {}
            for workers in (1, 4):
                for label, operation in (
                    ("auth", lambda _: db.get_session_user(owner + "-fixture-token", 0)),
                    ("documents", lambda i: db.get_document(f"{owner}-{i % 250}", owner)),
                    ("history", lambda i: db.get_chat_history(f"{owner}-{i % 250}", owner)),
                    ("write_message", lambda i: db.add_chat_msg(f"{owner}-{i % 250}", "user", "fixture write", owner)),
                ):
                    metrics[f"{label}_{workers}"], _ = measure(operation, 100, workers)
            db_results[name] = metrics

    import faiss
    import numpy as np
    from research_lab.postgres_search import VectorQuery, search
    from persistence import connect

    faiss.omp_set_num_threads(1)
    rng = np.random.default_rng(29)
    vectors = rng.normal(size=(args.vectors, 384)).astype("float32")
    queries = rng.normal(size=(100, 384)).astype("float32")
    faiss.normalize_L2(vectors)
    faiss.normalize_L2(queries)
    start = time.perf_counter()
    exact = faiss.IndexFlatIP(384)
    exact.add(vectors)
    build_exact = time.perf_counter() - start
    start = time.perf_counter()
    ann = faiss.IndexHNSWFlat(384, 16, faiss.METRIC_INNER_PRODUCT)
    ann.add(vectors)
    build_ann = time.perf_counter() - start
    pg = postgres_engine(url)
    start = time.perf_counter()
    with pg.begin() as connection:
        cursor = connection.connection.driver_connection.cursor()
        with cursor.copy("""
            COPY research_embeddings
            (owner_id,kind,source_id,model,model_revision,dimensions,content_checksum,embedding) FROM STDIN
        """) as copy:
            for index, vector in enumerate(vectors):
                copy.write_row((owner, "chunk", str(index), "authored", "29", 384, "0" * 64, "[" + ",".join(map(str, vector)) + "]"))
    pg_ingest = time.perf_counter() - start
    with pg.connect() as conn:
        sizes = dict(conn.exec_driver_sql("""
            SELECT relname,pg_total_relation_size(oid) FROM pg_class
            WHERE relname IN ('research_embeddings','idx_embeddings_cosine_384')
        """).all())
    truth = exact.search(queries, 10)[1]
    stats = {}
    for label, model in (("faiss_exact",exact),("faiss_hnsw",ann)):
        timing, results = measure(lambda i: model.search(queries[i:i+1], 10)[1][0],100,1)
        stats[label] = {**timing, "recall_at_10": float(np.mean([len(set(a)&set(b))/10 for a,b in zip(truth,results)]))}
    for method in ("exact", "hnsw"):
        def query(i):
            with connect(url) as connection:
                if method == "hnsw":
                    connection.execute("SET LOCAL enable_seqscan=off")
                    connection.execute("SET LOCAL enable_bitmapscan=off")
                return [int(hit["source_id"]) for hit in search(connection, owner, VectorQuery(
                    kind="chunk", model="authored", model_revision="29",
                    embedding=queries[i].tolist(), method=method, top_k=10
                ))]
        timing, results = measure(query,100,1)
        stats[f"pgvector_{method}"] = {**timing, "recall_at_10": float(np.mean([len(set(a)&set(b))/10 for a,b in zip(truth,results)]))}
    result = {"database": db_results, "vectors": stats, "vector_count": args.vectors, "dimensions": 384,
              "build_seconds": {"faiss_exact":build_exact,"faiss_hnsw":build_ann,"pgvector_copy_with_indexes":pg_ingest},
              "faiss_index_bytes": {"exact":len(faiss.serialize_index(exact)), "hnsw":len(faiss.serialize_index(ann))},
              "postgres_relation_bytes": sizes}
    args.output.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
