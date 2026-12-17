"""Bounded QASPER dev evaluation using the reviewed official local evaluator."""
import hashlib
import json
from pathlib import Path
import runpy
import tarfile
import time

from research_lab.evidence import extractive_qa
from research_lab.retrieval import build_engine, ranked_hits
from research_lab.schemas import checksum

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE_SHA = "a28fdf966db827bcee3d873107d6b6669864fb7ca8fbf73a192f5e39191bdb5a"
EVALUATOR_SHA = "781aba7cd8e524bef4f0a1b4bf3504e5b02cb1d8d5bf32a8f0a89dfa83e86bfe"


def answerability_strata(gold, per_query):
    groups = {"answerable": [], "unanswerable": [], "mixed_references": []}
    for row in per_query:
        unanswerable = {ref["answer"] == "Unanswerable" for ref in gold[row["question_id"]]}
        group = "mixed_references" if len(unanswerable) > 1 else (
            "unanswerable" if True in unanswerable else "answerable"
        )
        groups[group].append(row)
    result = {}
    for group, rows in groups.items():
        count = len(rows)
        result[group] = {"questions": count}
        if count:
            result[group].update({
                "answer_f1": sum(row["answer_f1"] for row in rows) / count,
                "evidence_f1": sum(row["evidence_f1"] for row in rows) / count,
                "coverage": sum(not row["abstained"] for row in rows) / count,
            })
    return result


def evaluate_qasper(config):
    if config.get("distance_threshold") != .78 or config.get("overlap_threshold") != .2:
        raise ValueError("This frozen pilot uses fixed thresholds .78 and .2; create a new protocol for tuning.")
    maximum = config.get("max_questions", 20)
    if type(maximum) is not int or not 1 <= maximum <= 2000:
        raise ValueError("max_questions must be between 1 and 2000.")
    archive = ROOT / ".codex-test/research/qasper-train-dev.tgz"
    evaluator = ROOT / ".codex-test/research/qasper-evaluator.py"
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA or hashlib.sha256(evaluator.read_bytes()).hexdigest() != EVALUATOR_SHA:
        raise ValueError("QASPER source/evaluator checksum mismatch.")
    official = runpy.run_path(str(evaluator))  # Only this reviewed, exact-hash official script.
    with tarfile.open(archive) as source:
        member = source.getmember("qasper-dev-v0.3.json")
        if member.size > 20 * 1024 * 1024:
            raise ValueError("Dev file exceeds bounded pilot budget.")
        data = json.load(source.extractfile(member))
    gold_subset, predictions, per_query = {}, {}, []
    for paper_id in sorted(data, key=lambda value: tuple(int(part) for part in value.split("."))):
        paper = data[paper_id]
        records = []
        for section in paper["full_text"]:
            for paragraph in section["paragraphs"]:
                if not paragraph.strip():
                    continue
                identifier = f"{paper_id}:{len(records)}"
                records.append({"record_id": identifier, "title": "", "elements": [{"element_id": checksum(identifier), "text": paragraph, "page": None}],
                                "source_uri": f"https://arxiv.org/abs/{paper_id}", "source_type": "full_text", "license": "CC-BY-4.0"})
        engine = build_engine(records)
        selected_qas = []
        for qa in paper["qas"]:
            if len(predictions) == maximum:
                break
            start = time.perf_counter()
            hits = ranked_hits(engine, records, qa["question"], 5)
            answer = extractive_qa(qa["question"], hits)
            evidence = [hit["text"] for hit in answer["evidence"]]
            predictions[qa["question_id"]] = {"answer": answer["answer"] or "Unanswerable", "evidence": evidence}
            selected_qas.append(qa)
            per_query.append({"question_id": qa["question_id"], "paper_id": paper_id,
                              "abstained": answer["abstained"], "evidence_ids": [hit["element_id"] for hit in answer["evidence"]],
                              "latency_ms": (time.perf_counter() - start) * 1000})
        if selected_qas:
            gold_subset[paper_id] = {**paper, "qas": selected_qas}
        if len(predictions) == maximum:
            break
    gold = official["get_answers_and_evidence"](gold_subset, True)
    metrics = official["evaluate"](gold, predictions)
    for row in per_query:
        qid = row["question_id"]
        row["answer_f1"] = max(official["token_f1_score"](predictions[qid]["answer"], ref["answer"]) for ref in gold[qid])
        row["evidence_f1"] = max(official["paragraph_f1_score"](predictions[qid]["evidence"], ref["evidence"]) for ref in gold[qid])
    # Raw public text predictions stay local; report only IDs, metrics and checksums.
    raw_output = ROOT / ".codex-test/research/qasper-predictions.json"
    raw_output.write_text(json.dumps(predictions), encoding="utf-8")
    complete = len(predictions) == sum(len(paper["qas"]) for paper in data.values())
    return {"task": "qasper_extractive_qa", "split": "official_dev" if complete else "official_dev_pilot", "denominator": len(predictions),
            "papers": len(gold_subset), "metrics": metrics, "per_query": per_query,
            "answerability": answerability_strata(gold, per_query),
            "coverage": sum(not row["abstained"] for row in per_query) / len(per_query),
            "dataset_sha256": ARCHIVE_SHA, "evaluator_sha256": EVALUATOR_SHA, "config_hash": checksum(config),
            "prediction_checksum": checksum(predictions), "source_code_hash": checksum(Path(__file__).read_text(encoding="utf-8")),
            "limitations": [("Full official dev; test split not evaluated." if complete else f"First {maximum} dev questions; no full-dataset score or model selection."),
                "Single-sentence lexical extraction cannot reliably answer boolean/abstractive questions.",
                "No human citation/entailment audit; source-ID and quote checks validate provenance only.",
                "No page positions are available in the source paragraphs."]}
