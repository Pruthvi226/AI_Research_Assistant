"""Evaluate evidence-bearing SciFact-Open claim pairs on a frozen disjoint cohort."""
import argparse
from collections import Counter
import json
from pathlib import Path
import tarfile

import numpy as np
from scipy.special import softmax
from sklearn.metrics import classification_report, f1_score
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from level_b_neural_claims import LABELS, encode, file_sha, predict, retrieve_candidates, rows_for_claim
from level_b_scifact import digest, freeze, groups, normalize, papers, write


def load_rows(archive, name):
    member = archive.getmember(name)
    with archive.extractfile(member) as stream:
        return [json.loads(line) for line in stream if line.strip()]


def make_cohort(orig, opened):
    old_manifest, splits, _ = freeze(orig)
    prior_claims = [row for partition in splits.values() for group in partition.values() for row in group]
    old_ids = {row["id"] for row in prior_claims}
    old_texts = {normalize(row["claim"]) for row in prior_claims}
    old_papers = set().union(*(papers(row) for row in prior_claims))
    with tarfile.open(orig) as archive:
        prior_corpus = {str(x["doc_id"]): x for x in load_rows(archive, "data/corpus.jsonl")}
    titles = {normalize(prior_corpus[i]["title"]) for i in old_papers if i in prior_corpus}
    abstracts = {normalize(" ".join(prior_corpus[i]["abstract"])) for i in old_papers if i in prior_corpus}
    with tarfile.open(opened) as archive:
        claims = load_rows(archive, "data/claims.jsonl")
        metadata = {row["id"]: row for row in load_rows(archive, "data/claims_metadata.jsonl")}
        documents = {str(row["doc_id"]): row for row in load_rows(archive, "data/corpus_candidates.jsonl")}
    conflicts = {doc for doc, row in documents.items()
                 if doc in old_papers or normalize(row["title"]) in titles
                 or normalize(" ".join(row["abstract"])) in abstracts}
    excluded, provenance = Counter(), {}
    accepted = []
    for claim in claims:
        if claim["id"] in old_ids or normalize(claim["claim"]) in old_texts:
            excluded["prior_claim"] += 1
            continue
        meta = metadata[claim["id"]]
        source = str(meta["source_doc_id"])
        if source in old_papers or source in conflicts or normalize(meta["source_metadata"]["title"]) in titles:
            excluded["prior_source_document"] += 1
            continue
        evidence = {}
        for doc, item in claim["evidence"].items():
            if doc not in documents or doc in conflicts:
                excluded["overlapping_or_unavailable_evidence_pair"] += 1
                continue
            evidence[doc] = [item]
            provenance[claim["id"], doc] = item["provenance"]
        if evidence:
            accepted.append({**claim, "evidence": evidence, "cited_doc_ids": sorted(evidence)})
    corpus = {doc: row["abstract"] for doc, row in documents.items() if doc not in conflicts}
    result, rows = [], []
    for group, cluster in sorted(groups(accepted).items()):
        for claim in cluster:
            paired, _, _ = rows_for_claim(claim, group, corpus)
            rows.extend(paired)
            result.extend({"claim_id": row[1], "document_id": row[2], "group": row[0],
                           "evidence_provenance": provenance[row[1], row[2]]} for row in paired)
    return ({"original_archive_sha256": old_manifest["archive_sha256"], "open_archive_sha256": file_sha(opened),
             "excluded": dict(excluded), "candidate_documents": len(corpus), "pairs": result}, rows, corpus)


def metrics(rows, logits):
    gold = np.array([r[5] for r in rows])
    prediction = logits.argmax(axis=1)
    fixed = [0, 1]
    clusters = sorted({r[0] for r in rows})
    contingency = np.zeros((len(clusters), 3, 3), dtype=int)
    index = {group: i for i, group in enumerate(clusters)}
    for row, truth, pred in zip(rows, gold, prediction):
        contingency[index[row[0]], truth, pred] += 1
    rng = np.random.default_rng(42)
    counts = rng.multinomial(len(clusters), np.full(len(clusters), 1 / len(clusters)), 2000)
    resamples = (counts @ contingency.reshape(-1, 9)).reshape(-1, 3, 3)
    diagonals = np.diagonal(resamples, axis1=1, axis2=2)[:, :2]
    denominator = (resamples.sum(axis=1) + resamples.sum(axis=2))[:, :2]
    bootstrap = np.divide(2 * diagonals, denominator, out=np.zeros(denominator.shape),
                          where=denominator > 0).mean(axis=1)
    return {"pairs": len(rows), "clusters": len(clusters),
            "macro_f1": f1_score(gold, prediction, labels=fixed, average="macro", zero_division=0),
            "macro_f1_ci95": np.quantile(bootstrap, [.025, .975]).tolist(),
            "confusion_matrix": contingency.sum(axis=0).tolist(),
            "per_class": classification_report(gold, prediction, labels=fixed,
                target_names=LABELS[:2], zero_division=0, output_dict=True),
            "neutral_predictions": int((prediction == 2).sum())}


def main(args):
    manifest, rows, corpus = make_cohort(args.original, args.open_archive)
    if args.manifest.exists():
        if manifest != json.loads(args.manifest.read_text()):
            raise ValueError("The SciFact-Open cohort differs from the freeze.")
    else:
        write(args.manifest, manifest)
    if not args.report:
        return
    selected, retrieval = retrieve_candidates(rows, corpus)
    citation = np.array([r["evidence_provenance"] == "citation" for r in manifest["pairs"]])
    results = {}
    for path in args.models:
        tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
        model = AutoModelForSequenceClassification.from_pretrained(path, local_files_only=True,
                                                                    use_safetensors=True).cuda()
        logits, latency = predict(model, encode(tokenizer, rows), tokenizer)
        results[str(path.parent.name if path.name == "checkpoint" else path.name)] = {
            name: metrics([r for r, eligible in zip(rows, mask) if eligible], logits[mask])
            for name, mask in (("cited_evidence", citation), ("pooled_evidence", ~citation),
                               ("retrieved_known_evidence", selected))
        }
        results[str(path.parent.name if path.name == "checkpoint" else path.name)]["ms_per_pair_p50_p95"] = (
            np.quantile(latency, [.5, .95]).tolist())
        del model
    write(args.report, {"scope": "Held-out SciFact-Open evidence-bearing pairs; pooled candidate gallery; "
                                  "no semantic equivalence assertion for non-exact paper aliases.",
                        "manifest_sha256": file_sha(args.manifest), "source_sha256": file_sha(Path(__file__)),
                        "retrieval": retrieval, "scored_models": results,
                        "limitations": ["Unjudged candidates excluded from classification.",
                                        "Neutral predictions on evidence pairs count as misses. No true-neutral recall estimate.",
                                        "The official 500K-gallery end-to-end benchmark remains distinct."]})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("open_archive", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--models", nargs="+", type=Path)
    main(parser.parse_args())
