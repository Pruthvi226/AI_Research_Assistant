"""Select disjoint train-only positives from the downloaded SciFact pilot source."""
import csv
import json
from pathlib import Path
import pyarrow.parquet as parquet

ROOT = Path(__file__).resolve().parents[1]


if __name__ == "__main__":
    source = ROOT / ".codex-test/research/scifact"
    corpus = {r["record_id"]: r for r in (json.loads(line) for line in (source / "records.jsonl").read_text(encoding="utf-8").splitlines())}
    evaluated = json.loads((source / "queries.json").read_text(encoding="utf-8"))
    reserved_queries = {query["query_id"] for query in evaluated}
    reserved_papers = {doc for query in evaluated for doc, grade in query["judgments"].items() if grade > 0}
    qrels = {}
    with (source / "train.tsv").open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            if int(row["score"]) > 0:
                qrels.setdefault(row["query-id"], []).append(row["corpus-id"])
    questions = {}
    for batch in parquet.ParquetFile(source / "queries.parquet").iter_batches(batch_size=128):
        questions.update({r["_id"]: r["text"] for r in batch.to_pylist() if r["_id"] in qrels})
    pairs, selected_papers, selected_queries = [], set(), []
    for qid in sorted(qrels, key=int):
        positives = qrels[qid]
        if qid in reserved_queries or set(positives) & (reserved_papers | selected_papers):
            continue
        if not all(doc in corpus for doc in positives):
            continue
        doc = corpus[sorted(positives)[0]]
        pairs.append({"query": questions[qid], "positive": doc["title"] + "\n" + doc["text"], "split": "train", "license": "CC-BY-SA-4.0"})
        selected_papers.update(positives)
        selected_queries.append(qid)
        if len(pairs) == 16:
            break
    if len(pairs) != 16:
        raise ValueError("Not enough disjoint train pairs.")
    (source / "training-pairs.json").write_text(json.dumps(pairs), encoding="utf-8")
    audit = {"train_query_ids": selected_queries, "train_positive_document_ids": sorted(selected_papers),
             "evaluation_query_ids": sorted(reserved_queries), "evaluation_positive_document_ids": sorted(reserved_papers),
             "shared_positive_papers": len(selected_papers & reserved_papers), "shared_query_ids": len(set(selected_queries) & reserved_queries),
             "source_split": "official_train", "pair_count": len(pairs), "near_duplicate_audit": "not_performed",
             "negative_policy": "other batch positives; false-negative risk remains", "steps_preregistered": 4,
             "selection": "first numeric eligible train IDs with disjoint positive-paper IDs, before training"}
    (source / "training-selection.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    print(json.dumps({"pair_count": len(pairs), "shared_papers": audit["shared_positive_papers"], "shared_queries": audit["shared_query_ids"]}))
