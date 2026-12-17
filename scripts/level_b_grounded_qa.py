"""Evaluate reranked, evidence-conditioned generation on frozen QASPER development IDs."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy
import sys
import tarfile
import time

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
import torch
from transformers import AutoModelForSeq2SeqLM, AutoModelForSequenceClassification, AutoTokenizer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from research_lab.qa_benchmark import ARCHIVE_SHA, EVALUATOR_SHA

TYPES = ("extractive", "abstractive", "boolean", "none", "mixed")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def paper_split(identifier):
    return int(hashlib.sha256(("scientia-qa-v1:" + identifier).encode()).hexdigest(), 16) % 10


def answer_type(refs):
    unique = {ref["type"] for ref in refs}
    return next(iter(unique)) if len(unique) == 1 else "mixed"


def candidates(paper):
    sections = [(section["section_name"] or "", p) for section in paper["full_text"]
                for p in section["paragraphs"] if p.strip()]
    return sections or [("", "")]


def shortlist(sections, questions):
    vectorizer = TfidfVectorizer(stop_words="english", token_pattern=r"(?u)\b\w+\b")
    try:
        vectors = vectorizer.fit_transform([title + " " + paragraph for title, paragraph in sections])
    except ValueError:
        return [list(range(min(12, len(sections)))) for _ in questions]
    queries = vectorizer.transform(questions)
    paragraph_scores = (queries @ vectors.T).toarray()
    titles = sorted({title for title, _ in sections})
    title_vectors = vectorizer.transform(titles)
    title_scores = (queries @ title_vectors.T).toarray()
    positions = {title: i for i, title in enumerate(titles)}
    scores = paragraph_scores + .2 * title_scores[:, [positions[title] for title, _ in sections]]
    return np.argsort(-scores, axis=1, kind="stable")[:, :12].tolist()


class Generator:
    def __init__(self, ranker_path, generator_path):
        self.rank_tokenizer = AutoTokenizer.from_pretrained(ranker_path, local_files_only=True)
        self.ranker = AutoModelForSequenceClassification.from_pretrained(
            ranker_path, local_files_only=True, use_safetensors=True).cuda().eval()
        self.tokenizer = AutoTokenizer.from_pretrained(generator_path, local_files_only=True)
        self.generator = AutoModelForSeq2SeqLM.from_pretrained(
            generator_path, local_files_only=True, use_safetensors=True).cuda().eval()

    @torch.inference_mode()
    def score_paper(self, paper, classifier):
        questions = [qa["question"] for qa in paper["qas"]]
        sections = candidates(paper)
        shortlists = shortlist(sections, questions)
        pairs = [(question, sections[index][1]) for question, indices in zip(questions, shortlists)
                 for index in indices]
        rank_scores = []
        for start in range(0, len(pairs), 32):
            query, documents = zip(*pairs[start:start + 32])
            inputs = self.rank_tokenizer(list(query), list(documents), padding=True, truncation=True,
                                         max_length=256, return_tensors="pt").to("cuda")
            rank_scores.extend(self.ranker(**inputs).logits.squeeze(-1).cpu().tolist())
        answer_types = classifier.predict(questions)
        features, evidence, prompts = [], [], []
        offset = 0
        for question, indices, kind in zip(questions, shortlists, answer_types):
            row = rank_scores[offset:offset + len(indices)]
            offset += len(indices)
            order = sorted(range(len(indices)), key=lambda i: (-row[i], indices[i]))
            passages = [sections[indices[i]][1] for i in order[:3] if sections[indices[i]][1]]
            evidence.append(passages)
            best = row[order[0]]
            margin = best - row[order[1]] if len(order) > 1 else 0.
            features.append([best, margin, float(kind == "none")])
            instruction = {
                "boolean": "Answer yes or no.",
                "extractive": "Answer with a short phrase from the passages.",
                "abstractive": "Answer with one short sentence.",
                "none": "Answer Unanswerable when the passages are insufficient.",
            }.get(kind, "Answer briefly.")
            excerpts = [self.tokenizer.decode(
                self.tokenizer(passage, add_special_tokens=False, max_length=140, truncation=True).input_ids,
                skip_special_tokens=True) for passage in passages]
            context = "\n".join(f"Passage {i + 1}: {text}" for i, text in enumerate(excerpts))
            prompts.append(f"Use only these passages. {instruction} If insufficient, say Unanswerable.\n"
                           f"Question: {question}\n{context}\nAnswer:")
        answers = []
        for start in range(0, len(prompts), 8):
            inputs = self.tokenizer(prompts[start:start + 8], padding=True, truncation=True,
                                    max_length=512, return_tensors="pt").to("cuda")
            generated = self.generator.generate(**inputs, max_new_tokens=36, do_sample=False)
            answers.extend(self.tokenizer.batch_decode(generated, skip_special_tokens=True))
        return [{"answer": answer.strip() or "Unanswerable", "evidence": passages,
                 "answer_type": str(kind), "features": feature}
                for answer, passages, kind, feature in zip(answers, evidence, answer_types, features)]


def infer(model, papers, classifier):
    predictions = {}
    for identifier, paper in sorted(papers.items()):
        if not paper["qas"]:
            continue
        outputs = model.score_paper(paper, classifier)
        for row, prediction in zip(paper["qas"], outputs):
            predictions[row["question_id"]] = {**prediction, "paper_id": identifier}
    return predictions


def is_abstention(answer):
    return answer.strip().casefold().rstrip(".") in {"unanswerable", "unknown", "cannot answer", "not enough information"}


def summarize(gold, predictions, evaluator):
    result = evaluator["evaluate"](gold, predictions)
    result["coverage"] = sum(not is_abstention(x["answer"]) for x in predictions.values()) / len(gold)
    result["citation_precision_reference_overlap"] = float(np.mean([
        len(set(x["evidence"]) & set().union(*(r["evidence"] for r in gold[q]))) / len(set(x["evidence"]))
        for q, x in predictions.items() if x["evidence"]
    ])) if any(x["evidence"] for x in predictions.values()) else None
    return result


def main(args):
    if sha(args.dataset) != ARCHIVE_SHA or sha(args.evaluator) != EVALUATOR_SHA:
        raise ValueError("QASPER archive or evaluator hash differs.")
    evaluator = runpy.run_path(str(args.evaluator))
    get_gold = evaluator["get_answers_and_evidence"]
    with tarfile.open(args.dataset) as archive:
        train = json.load(archive.extractfile("qasper-train-v0.3.json"))
        dev = json.load(archive.extractfile("qasper-dev-v0.3.json"))
    if train.keys() & dev.keys():
        raise ValueError("QASPER paper IDs overlap.")
    fit_papers = {key: val for key, val in train.items() if paper_split(key) >= 2}
    cal_papers = {key: train[key] for key in sorted(train) if paper_split(key) == 1}
    # Bound calibration inference before evaluating official dev.
    cal_papers = dict(list(cal_papers.items())[:40])
    fit_gold, cal_gold, gold = [get_gold(papers, True) for papers in (fit_papers, cal_papers, dev)]
    questions = [question for paper in fit_papers.values() for question in paper["qas"]]
    classifier = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=2),
                               LogisticRegression(max_iter=500, class_weight="balanced", random_state=42))
    classifier.fit([q["question"] for q in questions], [answer_type(fit_gold[q["question_id"]]) for q in questions])
    model = Generator(args.ranker, args.generator)
    start = time.perf_counter()
    calibration = infer(model, cal_papers, classifier)
    dev_predictions = infer(model, dev, classifier)
    elapsed = time.perf_counter() - start
    f1 = evaluator["token_f1_score"]
    def target(prediction, references):
        return int(max(f1(prediction["answer"], ref["answer"]) for ref in references) >= .5)
    confidence_model = LogisticRegression(C=.1).fit(
        [obj["features"] for obj in calibration.values()],
        [target(obj, cal_gold[q]) for q, obj in calibration.items()])
    confidences = dict(zip(dev_predictions,
                           confidence_model.predict_proba([obj["features"] for obj in dev_predictions.values()])[:, 1]))
    baseline = json.loads(args.baseline.read_text())
    baseline_rows = {x["question_id"]: x for x in baseline["per_query"]}
    if set(baseline_rows) != set(gold):
        raise ValueError("The frozen baseline question IDs differ.")
    answered_baseline = {q for q, row in baseline_rows.items() if not row["abstained"]}
    def predictions_at(keep):
        return {q: {"answer": obj["answer"], "evidence": obj["evidence"]}
                if q in keep and not is_abstention(obj["answer"]) else {"answer": "Unanswerable", "evidence": []}
                for q, obj in dev_predictions.items()}
    answered = {q for q, obj in dev_predictions.items() if not is_abstention(obj["answer"])}
    raw = predictions_at(answered)
    common = answered & answered_baseline
    constrained = predictions_at(common)
    baseline_common = {}
    for q, row in baseline_rows.items():
        baseline_common[q] = {**row} if q in common else {
            "answer_f1": max(f1("Unanswerable", ref["answer"]) for ref in gold[q]),
            "evidence_f1": max(evaluator["paragraph_f1_score"]([], ref["evidence"]) for ref in gold[q]),
        }
    dev_targets = np.array([target(obj, gold[q]) for q, obj in dev_predictions.items()])
    probabilities = np.array(list(confidences.values()))
    bins = np.minimum((probabilities * 10).astype(int), 9)
    strata = {kind: {q: refs for q, refs in gold.items() if answer_type(refs) == kind} for kind in TYPES}
    strata["multiple_reference_passages"] = {q: refs for q, refs in gold.items()
                                             if any(len(set(ref["evidence"])) > 1 for ref in refs)}
    report = {
        "scope": "Previously scored official development set. Reference overlap is a proxy, and entails no human semantic judgment.",
        "archive_sha256": sha(args.dataset), "evaluator_sha256": sha(args.evaluator), "source_sha256": sha(Path(__file__)),
        "baseline_sha256": sha(args.baseline), "hardware": torch.cuda.get_device_name(), "runtime_seconds": elapsed,
        "artifacts": {path.name: {f.name: sha(f) for f in sorted(path.iterdir()) if f.is_file()}
                      for path in (args.ranker, args.generator)},
        "fit_paper_ids": sorted(fit_papers), "calibration_paper_ids": sorted(cal_papers),
        "calibration_questions": len(calibration), "dev_questions": len(gold),
        "answer_type_accuracy": sum(obj["answer_type"] == answer_type(gold[q]) for q, obj in dev_predictions.items()) / len(gold),
        "generator": summarize(gold, raw, evaluator), "baseline_original": baseline["metrics"],
        "common_answer_mask": {"count": len(common), "coverage": len(common) / len(gold),
            "generator": summarize(gold, constrained, evaluator),
            "baseline_answer_f1": float(np.mean([r["answer_f1"] for r in baseline_common.values()])),
            "baseline_evidence_f1": float(np.mean([r["evidence_f1"] for r in baseline_common.values()]))},
        "strata": {name: {"questions": len(refs), **summarize(refs, {q: raw[q] for q in refs}, evaluator)}
                   for name, refs in strata.items() if refs},
        "calibration": {"brier": float(np.mean((probabilities - dev_targets) ** 2)),
            "ece": float(sum(abs((probabilities - dev_targets)[bins == i].sum()) for i in range(10)) / len(gold)),
            "target": "Best-reference answer token F1 at least 0.5 before selective abstention.",
            "selective": [{"threshold": threshold, **summarize(gold, predictions_at(
                {q for q in answered if confidences[q] >= threshold}), evaluator)}
                for threshold in (.1, .25, .5, .75)]},
        "per_question": [{"id": q, "paper_id": obj["paper_id"], "predicted_type": obj["answer_type"],
                          "answered": q in answered, "confidence": float(confidences[q]),
                          "answer_f1": max(f1(raw[q]["answer"], ref["answer"]) for ref in gold[q]),
                          "evidence_f1": max(evaluator["paragraph_f1_score"](raw[q]["evidence"], ref["evidence"])
                                             for ref in gold[q])}
                         for q, obj in dev_predictions.items()],
    }
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dataset", "evaluator", "baseline", "ranker", "generator", "output"):
        parser.add_argument(name, type=Path)
    main(parser.parse_args())
