"""Run a frozen or fine-tuned DeBERTa claim diagnostic on frozen SciFact partitions."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import softmax
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer, set_seed

from level_b_scifact import digest, freeze, normalize, write

LABELS = ["CONTRADICT", "SUPPORT", "NOT_ENOUGH_INFO"]
REVISION = "fa2804872c3b4bd748f38c0185cc85775361e735"


def rows_for_claim(row, group, corpus, training=False):
    terms = set(normalize(row["claim"]).split())
    examples = []
    excluded = 0
    for paper in dict.fromkeys(map(str, row["cited_doc_ids"])):
        rationale = row["evidence"].get(paper, [])
        labels = {item["label"] for item in rationale}
        if len(labels) > 1 or (not rationale and row["evidence"] and paper in row["evidence"]):
            excluded += 1
            continue
        sentences = corpus[paper]
        ranked = sorted(range(len(sentences)), key=lambda i: -len(terms & set(normalize(sentences[i]).split())))
        # Training can use annotated rationale spans. All scoring uses only claim-driven selection.
        indices = ranked[:3]
        if training and rationale:
            gold = sorted({i for item in rationale for i in item["sentences"]})
            indices = list(dict.fromkeys(gold + indices))[:max(3, len(gold))]
        label = next(iter(labels), "NOT_ENOUGH_INFO")
        examples.append((digest(group), row["id"], paper, row["claim"],
                         " ".join(sentences[i] for i in sorted(indices)), LABELS.index(label),
                         sum(len(terms & set(normalize(sentences[i]).split())) for i in ranked[:3])))
    if training:
        # Choose the hardest explicitly cited neutral per claim. Unjudged retrieved documents are excluded.
        negatives = [item for item in examples if item[5] == 2]
        examples = [item for item in examples if item[5] != 2]
        examples.extend(sorted(negatives, key=lambda item: (-item[6], item[2]))[:1])
        return examples, excluded, len(negatives) - min(len(negatives), 1)
    return examples, excluded, 0


def prepare(splits, corpus):
    data, audit = {}, {}
    for name, groups in splits.items():
        rows, conflicts, dropped = [], 0, 0
        for key, claims in sorted(groups.items()):
            for row in claims:
                examples, rejected, pruned = rows_for_claim(row, key, corpus, name == "train")
                rows.extend(examples)
                conflicts += rejected
                dropped += pruned
        data[name] = rows
        audit[name] = {"class_counts": dict(Counter(LABELS[row[5]] for row in rows)),
                       "ambiguous_pairs_excluded": conflicts, "lower_overlap_cited_neutrals_dropped": dropped}
    return data, audit


def retrieve_candidates(rows, corpus, k=10):
    ids = sorted(corpus)
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=2)
    vectors = vectorizer.fit_transform(" ".join(corpus[paper]) for paper in ids)
    claims = {row[1]: row[3] for row in rows}
    scores = (vectorizer.transform(claims.values()) @ vectors.T).toarray()
    top = {query: {ids[i] for i in np.argsort(-score, kind="stable")[:k] if score[i] > 0}
           for query, score in zip(claims, scores)}
    selected = np.array([row[2] in top[row[1]] for row in rows])
    evidence_queries = {row[1] for row in rows if row[5] != 2}
    evidence_hits = {row[1] for row, found in zip(rows, selected) if found and row[5] != 2}
    counts = sum(len(papers) for papers in top.values())
    return selected, {"k": k, "retrieved_pairs": counts, "judged_retrieved_pairs": int(selected.sum()),
                      "known_evidence_queries": len(evidence_queries), "known_evidence_hits": len(evidence_hits)}


def encode(tokenizer, rows):
    return tokenizer([r[4] for r in rows], [r[3] for r in rows], max_length=256, truncation=True)


def batches(encoded, indices, tokenizer, size):
    for offset in range(0, len(indices), size):
        batch = indices[offset:offset + size]
        tokens = tokenizer.pad([{key: value[i] for key, value in encoded.items()} for i in batch],
                               padding=True, pad_to_multiple_of=8, return_tensors="pt")
        yield batch, {key: value.cuda() for key, value in tokens.items()}


@torch.inference_mode()
def predict(model, encoded, tokenizer):
    model.eval()
    output, times = [], []
    for indices, tokens in batches(encoded, list(range(len(encoded["input_ids"]))), tokenizer, 16):
        torch.cuda.synchronize()
        start = time.perf_counter()
        with torch.autocast("cuda", dtype=torch.float16):
            logits = model(**tokens).logits
        output.extend(logits.float().cpu().numpy())
        times.append(1000 * (time.perf_counter() - start) / len(indices))
    logits = np.asarray(output)
    if not np.isfinite(logits).all():
        raise ValueError("Model produced nonfinite predictions.")
    return logits, times


def labels(rows):
    return np.array([row[5] for row in rows])


def classification(rows, probs):
    gold = labels(rows)
    pred = probs.argmax(axis=1)
    fixed_labels = list(range(3))
    groups = np.asarray([row[0] for row in rows])
    cluster_index = {group: index for index, group in enumerate(sorted(set(groups)))}
    contingency = np.zeros((len(cluster_index), 3, 3), dtype=int)
    for group, truth, guess in zip(groups, gold, pred):
        contingency[cluster_index[group], truth, guess] += 1
    rng = np.random.default_rng(42)
    weights = rng.multinomial(len(contingency), np.full(len(contingency), 1 / len(contingency)), 2000)
    sampled = (weights @ contingency.reshape(-1, 9)).reshape(-1, 3, 3)
    tp = np.diagonal(sampled, axis1=1, axis2=2)
    denominator = sampled.sum(axis=1) + sampled.sum(axis=2)
    bootstrap = np.divide(2 * tp, denominator, where=denominator > 0,
                          out=np.zeros(denominator.shape)).mean(axis=1)
    return {"pairs": len(rows), "clusters": len(contingency),
            "macro_f1": f1_score(gold, pred, labels=fixed_labels, average="macro", zero_division=0),
            "macro_f1_ci95": np.quantile(bootstrap, [0.025, 0.975]).tolist(),
            "confusion_matrix": confusion_matrix(gold, pred, labels=fixed_labels).tolist(),
            "per_class": classification_report(gold, pred, labels=fixed_labels, target_names=LABELS,
                                               zero_division=0, output_dict=True)}


def confidence_metrics(probs, gold):
    confidence = probs.max(axis=1)
    correct = probs.argmax(axis=1) == gold
    bins = np.minimum((confidence * 10).astype(int), 9)
    return {
        "brier": float(np.mean(((probs - np.eye(3)[gold]) ** 2).sum(axis=1))),
        "ece": float(sum(abs((confidence - correct)[bins == i].sum()) for i in range(10)) / len(gold)),
        "nll": float(-np.log(probs[np.arange(len(gold)), gold].clip(1e-15)).mean()),
        "risk_coverage": [
            {"threshold": t, "coverage": float(keep.mean()),
             "risk": float(1 - correct[keep].mean()) if keep.any() else None}
            for t in (0, .4, .5, .6, .7, .8, .9, .95)
            for keep in [confidence >= t]
        ]}


def calibrate(logits, gold, test, test_gold):
    def loss(log_t):
        probability = softmax(logits / np.exp(log_t), axis=1)
        return -np.log(probability[np.arange(len(gold)), gold].clip(1e-15)).mean()

    fit = minimize_scalar(loss, bounds=(-3, 3), method="bounded")
    if not fit.success:
        raise RuntimeError("Temperature fit failed.")
    temperature = float(np.exp(fit.x))
    regularized = LogisticRegression(C=0.1).fit(logits, gold)
    return {"calibration_pairs": len(gold), "temperature": temperature,
            "uncalibrated": confidence_metrics(softmax(test, axis=1), test_gold),
            "temperature_scaling": confidence_metrics(softmax(test / temperature, axis=1), test_gold),
            "regularized_logistic": confidence_metrics(regularized.predict_proba(test), test_gold),
            "regularized_logistic_parameters": {"coefficients": regularized.coef_.tolist(),
                                                "intercept": regularized.intercept_.tolist()}}


def train(model, tokenizer, encoded, data, seed):
    optimizer = torch.optim.AdamW(model.parameters(), lr=2e-5, weight_decay=.01)
    scaler = torch.amp.GradScaler("cuda")
    train_labels = labels(data["train"])
    counts = np.bincount(train_labels, minlength=3)
    weights = torch.as_tensor(len(train_labels) / (3 * counts), device="cuda", dtype=torch.float32)
    rng = np.random.default_rng(seed)
    best, state, history = -1, None, []
    for epoch in range(1, 4):
        model.train()
        losses = []
        for indices, tokens in batches(encoded["train"], rng.permutation(len(train_labels)).tolist(), tokenizer, 8):
            target = torch.from_numpy(train_labels[indices]).cuda()
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast("cuda", dtype=torch.float16):
                loss = torch.nn.functional.cross_entropy(model(**tokens).logits, target, weight=weights)
            if not torch.isfinite(loss):
                raise ValueError("Model produced a nonfinite training loss.")
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1)
            scaler.step(optimizer)
            scaler.update()
            losses.append(float(loss.detach()))
        logits, _ = predict(model, encoded["validation"], tokenizer)
        macro = f1_score(labels(data["validation"]), logits.argmax(axis=1),
                         labels=[0, 1, 2], average="macro", zero_division=0)
        history.append({"epoch": epoch, "mean_batch_loss": float(np.mean(losses)), "validation_macro_f1": macro})
        if macro > best:
            best = macro
            state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
    model.load_state_dict(state)
    return history


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main(args):
    if not torch.cuda.is_available():
        raise RuntimeError("This protocol requires CUDA.")
    manifest, splits, corpus = freeze(args.archive)
    if manifest != json.loads(args.manifest.read_text()):
        raise ValueError("Frozen partitions differ.")
    args.output.mkdir(parents=True, exist_ok=False)
    set_seed(args.seed or 42)
    data, audit = prepare(splits, corpus)
    test = data["retrospective_dev"]
    selected, retrieval = retrieve_candidates(test, corpus)
    tokenizer = AutoTokenizer.from_pretrained(args.model, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(args.model, local_files_only=True,
                                                                use_safetensors=True)
    if [str(model.config.id2label[i]).lower() for i in range(3)] != ["contradiction", "entailment", "neutral"]:
        raise ValueError("Unexpected NLI label mapping.")
    model.cuda()
    encoded = {split: encode(tokenizer, rows) for split, rows in data.items()}
    torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter()
    history = train(model, tokenizer, encoded, data, args.seed) if args.seed is not None else []
    elapsed = time.perf_counter() - start
    if args.seed is not None:
        model.save_pretrained(args.output / "checkpoint")
        tokenizer.save_pretrained(args.output / "checkpoint")
    cal_logits, _ = predict(model, encoded["calibration"], tokenizer)
    logits, times = predict(model, encoded["retrospective_dev"], tokenizer)
    probabilities = softmax(logits, axis=1)
    report = {
        "scope": "Retrospective official dev. Retrieved evaluation conditional on judged cited-document pairs.",
        "model": "cross-encoder/nli-deberta-v3-small", "revision": REVISION,
        "base_artifact_sha256": {p.name: file_sha(p) for p in sorted(args.model.iterdir()) if p.is_file()},
        "dataset_sha256": manifest["archive_sha256"], "split_manifest_sha256": file_sha(args.manifest),
        "source_sha256": file_sha(Path(__file__)), "seed": args.seed, "labels": LABELS,
        "settings": {"epochs": 3, "lr": 2e-5, "weight_decay": .01, "max_tokens": 256,
                     "training_batch": 8, "inference_batch": 16, "evidence_sentences": 3},
        "hardware": torch.cuda.get_device_name(), "torch_version": torch.__version__,
        "parameters": sum(p.numel() for p in model.parameters()), "training_wall_seconds": elapsed,
        "peak_cuda_allocated_bytes": torch.cuda.max_memory_allocated(), "training_history": history,
        "inference_batch_ms_per_pair_p50_p95": np.quantile(times, [.50, .95]).tolist(),
        "training_candidate_audit": audit,
        "retrieval": retrieval, "cited_metrics": classification(test, probabilities),
        "retrieved_judged_metrics": classification([row for row, keep in zip(test, selected) if keep], probabilities[selected]),
        "calibration": calibrate(cal_logits, labels(data["calibration"]), logits, labels(test)),
        "checkpoint_sha256": {p.name: file_sha(p) for p in sorted((args.output / "checkpoint").glob("*"))},
    }
    write(args.output / "report.json", report)
    write(args.output / "scores.json", {
        split: [{"claim_id": row[1], "paper_id": row[2], "label": row[5], "logits": values.tolist()}
                for row, values in zip(data[split], values_rows)]
        for split, values_rows in (("calibration", cal_logits), ("retrospective_dev", logits))
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int)
    main(parser.parse_args())
