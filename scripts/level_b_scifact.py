"""Freeze a paper-disjoint SciFact diagnostic and score its cited-evidence lexical baseline."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from research_lab.claims import ARCHIVE_SHA

LABELS = ["CONTRADICT", "NOT_ENOUGH_INFO", "SUPPORT"]


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def normalize(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def papers(row):
    return {str(doc) for doc in row["cited_doc_ids"]} | set(row["evidence"])


def groups(rows):
    """Group repeated claims and every paper linked by a common claim."""
    parent = {}

    def root(key):
        while key in parent:
            key = parent[key]
        return key

    for row in rows:
        claim = "claim:" + normalize(row["claim"])
        for paper in sorted(papers(row)):
            left, right = sorted((root(claim), root("paper:" + paper)))
            if left != right:
                parent[right] = left
    result = defaultdict(list)
    for row in rows:
        result[root("claim:" + normalize(row["claim"]))].append(row)
    return result


def freeze(archive):
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != ARCHIVE_SHA:
            raise ValueError("SciFact archive checksum mismatch.")
    with tarfile.open(archive) as source:
        def read(name):
            with source.extractfile("data/" + name + ".jsonl") as stream:
                return [json.loads(line) for line in stream if line.strip()]

        corpus = {str(row["doc_id"]): row["abstract"] for row in read("corpus")}
        official_train = read("claims_train")
        retrospective = read("claims_dev")
    heldout_papers = set().union(*(papers(row) for row in retrospective))
    heldout_claims = {normalize(row["claim"]) for row in retrospective}
    eligible = [
        row for row in official_train
        if not papers(row) & heldout_papers and normalize(row["claim"]) not in heldout_claims
    ]
    splits = {name: {} for name in ("train", "validation", "calibration")}
    splits["retrospective_dev"] = groups(retrospective)
    for key, rows in groups(eligible).items():
        bucket = int(digest("scientia-b-v1:" + key), 16) % 10
        split = "validation" if bucket == 0 else "calibration" if bucket == 1 else "train"
        splits[split][key] = rows
    manifest = {"archive_sha256": ARCHIVE_SHA, "excluded_train_claims": len(official_train) - len(eligible)}
    manifest["splits"] = {
        split: [
            {"group": digest(key), "claim_ids": sorted(row["id"] for row in rows),
             "paper_ids": sorted(set().union(*(papers(row) for row in rows)))}
            for key, rows in sorted(partition.items())
        ]
        for split, partition in splits.items()
    }
    return manifest, splits, corpus


def pairs(partition, corpus):
    result = []
    for group, rows in sorted(partition.items()):
        for row in rows:
            terms = set(normalize(row["claim"]).split())
            for doc in map(str, row["cited_doc_ids"]):
                labels = {item["label"] for item in row["evidence"].get(doc, [])}
                if len(labels) > 1:
                    continue
                sentences = sorted(corpus[doc], key=lambda text: -len(terms & set(normalize(text).split())))
                result.append((digest(group), row["claim"] + " [SEP] " + " ".join(sentences[:5]),
                               next(iter(labels), "NOT_ENOUGH_INFO")))
    return result


def score(splits, corpus):
    import numpy as np
    import sklearn
    from scipy.optimize import minimize_scalar
    from scipy.special import softmax
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import classification_report, f1_score

    data = {split: pairs(partition, corpus) for split, partition in splits.items()}
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=20000)
    model = LogisticRegression(max_iter=500, class_weight="balanced", random_state=42)
    _, text, gold = zip(*data["train"])
    model.fit(vectorizer.fit_transform(text), gold)
    group, text, gold = zip(*data["retrospective_dev"])
    gold = np.array(gold)
    probabilities = model.predict_proba(vectorizer.transform(text))
    predictions = model.classes_[probabilities.argmax(axis=1)]
    def calibration_metrics(probs, labels):
        targets = labels[:, None] == model.classes_
        confidence = probs.max(axis=1)
        correct = model.classes_[probs.argmax(axis=1)] == labels
        bins = np.minimum((10 * confidence).astype(int), 9)
        ece = sum(abs((confidence - correct)[bins == i].sum()) for i in range(10)) / len(labels)
        risk = []
        for threshold in np.linspace(0, 1, 11):
            retained = confidence >= threshold
            risk.append({"threshold": float(threshold), "coverage": float(retained.mean()),
                         "error_rate": float(1 - correct[retained].mean()) if retained.any() else None})
        return {"brier": float(np.mean(((probs - targets) ** 2).sum(axis=1))),
                "ece_equal_width_10": float(ece), "risk_coverage": risk}

    _, cal_text, cal_gold = zip(*data["calibration"])
    cal_logits = model.decision_function(vectorizer.transform(cal_text))
    cal_targets = np.array(cal_gold)[:, None] == model.classes_

    def temperature_loss(log_temperature):
        probs = softmax(cal_logits / np.exp(log_temperature), axis=1)
        return -np.log(np.maximum(probs[cal_targets], 1e-15)).mean()

    fit = minimize_scalar(temperature_loss, bounds=(-3, 3), method="bounded")
    if not fit.success:
        raise RuntimeError("Temperature calibration failed.")
    temperature = float(np.exp(fit.x))
    calibrated = softmax(model.decision_function(vectorizer.transform(text)) / temperature, axis=1)
    clusters = defaultdict(list)
    for index, key in enumerate(group):
        clusters[key].append(index)

    def macro(y, pred):
        return f1_score(y, pred, labels=LABELS, average="macro", zero_division=0)

    rng = np.random.default_rng(42)
    samples = list(clusters.values())
    bootstrap = []
    for _ in range(2000):
        indices = np.concatenate([samples[i] for i in rng.integers(len(samples), size=len(samples))])
        bootstrap.append(macro(gold[indices], predictions[indices]))
    majority = Counter(row[2] for row in data["train"]).most_common(1)[0][0]
    return {
        "scope": "Cited-document diagnostic on previously scored official development claims.",
        "sklearn_version": sklearn.__version__,
        "pairs": {split: dict(Counter(row[2] for row in values)) for split, values in data.items()},
        "macro_f1": macro(gold, predictions),
        "majority_macro_f1": macro(gold, np.full(gold.shape, majority)),
        "macro_f1_ci95_cluster_bootstrap": np.quantile(bootstrap, [0.025, 0.975]).tolist(),
        "bootstrap_clusters": len(samples),
        "uncalibrated": calibration_metrics(probabilities, gold),
        "calibrated": {"temperature": temperature, **calibration_metrics(calibrated, gold)},
        "per_class": classification_report(gold, predictions, labels=LABELS, output_dict=True, zero_division=0),
    }


def write(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    manifest, splits, corpus = freeze(args.archive)
    if args.manifest.exists():
        if json.loads(args.manifest.read_text()) != manifest:
            raise ValueError("Existing split manifest differs from the deterministic freeze.")
    else:
        write(args.manifest, manifest)
    if args.report:
        result = score(splits, corpus)
        result["manifest_sha256"] = digest(args.manifest.read_text())
        write(args.report, result)
