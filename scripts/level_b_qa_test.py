"""Score frozen QASPER methods and an NLI citation gate on the official test split."""
import argparse
import json
from pathlib import Path
import runpy
import tarfile
import time

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from level_b_grounded_qa import (ARCHIVE_SHA, EVALUATOR_SHA, Generator, TYPES, answer_type, candidates,
                                 infer, is_abstention, paper_split, sha, summarize)
from research_lab.evidence import extractive_qa
from research_lab.retrieval import build_engine, ranked_hits

TEST_SHA = "72a52a41193e2838b8074f80ac074b94f956b84886c36a61c58a7df4171bdd72"


def extract(papers):
    result = {}
    for paper_id, paper in sorted(papers.items()):
        records = [{"record_id": str(i), "title": "", "elements": [
            {"element_id": str(i), "text": text, "page": None}], "source_uri": "",
            "source_type": "full_text", "license": "CC-BY-4.0"} for i, (_, text) in enumerate(candidates(paper))]
        engine = build_engine(records)
        for row in paper["qas"]:
            question = row["question"]
            answer = extractive_qa(question, ranked_hits(engine, records, question, 5))
            result[row["question_id"]] = {"answer": answer["answer"] or "Unanswerable",
                                           "evidence": [hit["text"] for hit in answer["evidence"]]}
    return result


@torch.inference_mode()
def verify(generator, tokenizer, model, questions, outputs):
    pairs = [(qid, data) for qid, data in outputs.items()
             if not is_abstention(data["answer"]) and data["evidence"]]
    scores = {}
    for start in range(0, len(pairs), 16):
        chunk = pairs[start:start + 16]
        prompts = [
            f"Rewrite the question and answer as one declarative claim. Preserve the meaning. "
            f"Question: {questions[qid]} Answer: {obj['answer']} Claim:"
            for qid, obj in chunk
        ]
        tokens = generator.tokenizer(prompts, padding=True, truncation=True, max_length=160,
                                     return_tensors="pt").to("cuda")
        generated = generator.generator.generate(**tokens, max_new_tokens=48, do_sample=False)
        claims = generator.tokenizer.batch_decode(generated, skip_special_tokens=True)
        indexed_pairs = [(qid, i, passage, claim) for (qid, obj), claim in zip(chunk, claims) if claim.strip()
                         for i, passage in enumerate(obj["evidence"])]
        if not indexed_pairs:
            continue
        tokens = tokenizer([pair[2] for pair in indexed_pairs], [pair[3] for pair in indexed_pairs],
                           max_length=256, truncation=True, padding=True, return_tensors="pt").to("cuda")
        probabilities = model(**tokens).logits.softmax(dim=1).cpu().numpy()
        for (qid, index, _, _), probability in zip(indexed_pairs, probabilities):
            scores.setdefault(qid, []).append((index, float(probability[1])))
    return scores


def gated(outputs, scores, threshold):
    result = {}
    for qid, data in outputs.items():
        matched = [data["evidence"][i] for i, score in scores.get(qid, []) if score >= threshold]
        result[qid] = {"answer": data["answer"], "evidence": matched} if matched else abstain()
    return result


def abstain():
    return {"answer": "Unanswerable", "evidence": []}


def question_text(papers):
    return {q["question_id"]: q["question"] for paper in papers.values() for q in paper["qas"]}


def main(args):
    if (sha(args.train_dev), sha(args.test), sha(args.evaluator)) != (ARCHIVE_SHA, TEST_SHA, EVALUATOR_SHA):
        raise ValueError("QASPER source hash differs.")
    evaluator = runpy.run_path(str(args.evaluator))
    get_gold = evaluator["get_answers_and_evidence"]
    with tarfile.open(args.train_dev) as archive:
        train = json.load(archive.extractfile("qasper-train-v0.3.json"))
        dev = json.load(archive.extractfile("qasper-dev-v0.3.json"))
    with tarfile.open(args.test) as archive:
        test = json.load(archive.extractfile("qasper-test-v0.3.json"))
    if (train.keys() | dev.keys()) & test.keys():
        raise ValueError("Official QASPER papers overlap.")
    fit_papers = {key: value for key, value in train.items() if paper_split(key) >= 2}
    cal_keys = [key for key in sorted(train) if paper_split(key) == 1][:40]
    cal_papers = {key: train[key] for key in cal_keys}
    fit_questions = question_text(fit_papers)
    fit_gold = get_gold(fit_papers, True)
    cal_gold = get_gold(cal_papers, True)
    classifier = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=2),
                               LogisticRegression(max_iter=500, class_weight="balanced", random_state=42))
    classifier.fit(list(fit_questions.values()), [answer_type(fit_gold[q]) for q in fit_questions])
    generator = Generator(args.ranker, args.generator)
    tokenizer = AutoTokenizer.from_pretrained(args.nli, local_files_only=True)
    nli = AutoModelForSequenceClassification.from_pretrained(args.nli, local_files_only=True,
                                                              use_safetensors=True).cuda().eval()
    if nli.config.id2label[1].lower() != "entailment":
        raise ValueError("Unsupported NLI label configuration.")
    cal_generated = infer(generator, cal_papers, classifier)
    cal_nli = verify(generator, tokenizer, nli, question_text(cal_papers), cal_generated)
    cal_coverage = sum(not is_abstention(pred["answer"]) for pred in cal_generated.values()) / len(cal_generated)
    calibration = []
    for threshold in (0., .1, .25, .5, .75, .9):
        stats = summarize(cal_gold, gated(cal_generated, cal_nli, threshold), evaluator)
        calibration.append({"threshold": threshold, "coverage": stats["coverage"], "answer_f1": stats["Answer F1"]})
    threshold = max((row for row in calibration if row["coverage"] >= .70 * cal_coverage),
                    key=lambda row: (row["answer_f1"], row["threshold"]))["threshold"]
    # Generate and freeze predictions before accessing test references.
    start = time.perf_counter()
    generated = infer(generator, test, classifier)
    tested_scores = verify(generator, tokenizer, nli, question_text(test), generated)
    elapsed = time.perf_counter() - start
    generated = {q: obj if not is_abstention(obj["answer"]) else abstain() for q, obj in generated.items()}
    verified = gated(generated, tested_scores, threshold)
    extraction = extract(test)
    gold = get_gold(test, True)
    results = {"extraction": extraction, "generation": generated, "nli_aligned_generation": verified}
    common = {q for q in gold if all(not is_abstention(result[q]["answer"]) for result in results.values())}
    strata = {kind: {q: refs for q, refs in gold.items() if answer_type(refs) == kind} for kind in TYPES}
    strata["multiple_reference_passages"] = {q: refs for q, refs in gold.items()
                                             if any(len(set(ref["evidence"])) > 1 for ref in refs)}
    nli_diagnostic = {q: max((score for _, score in tested_scores.get(q, [])), default=0.)
                      for q, prediction in generated.items() if not is_abstention(prediction["answer"])}
    report = {
        "scope": "Official QASPER test. NLI support and reference citation overlap are automated diagnostics.",
        "test_archive_sha256": TEST_SHA, "evaluator_sha256": EVALUATOR_SHA,
        "source_sha256": sha(Path(__file__)), "source_dependencies_sha256":
            {"level_b_grounded_qa.py": sha(Path(__file__).with_name("level_b_grounded_qa.py"))},
        "papers": len(test), "questions": len(gold), "calibration_paper_ids": cal_keys,
        "calibration": calibration, "nli_threshold_chosen_on_calibration": threshold,
        "test_generation_and_verification_seconds": elapsed,
        "nli_checkpoint_sha256": sha(args.nli / "model.safetensors"),
        "metrics": {name: summarize(gold, predictions, evaluator) for name, predictions in results.items()},
        "common_answer_mask": {"count": len(common), "metrics": {
            name: summarize(gold, {q: obj if q in common else abstain() for q, obj in predictions.items()}, evaluator)
            for name, predictions in results.items()}},
        "types": {kind: {"questions": len(refs), "metrics": {
            name: summarize(refs, {q: predictions[q] for q in refs}, evaluator)
            for name, predictions in results.items()}} for kind, refs in strata.items() if refs},
        "automated_nli_support": {"answered": len(nli_diagnostic),
            "no_passage_above_half_entailment": sum(score < .5 for score in nli_diagnostic.values())},
        "per_question": [{"id": q, "nli_max_entailment": nli_diagnostic.get(q), "nli_citation_count": len(verified[q]["evidence"])}
                         for q in sorted(gold)],
    }
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("train_dev", "test", "evaluator", "ranker", "generator", "nli", "output"):
        parser.add_argument(name, type=Path)
    main(parser.parse_args())
