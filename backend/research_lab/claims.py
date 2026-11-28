"""Optional real train/dev scientific claim classification; no provider calls."""
import hashlib
import json
from pathlib import Path
import re
import tarfile
import uuid

from research_lab.schemas import checksum

ARCHIVE_SHA = "11c621288d41ac144d29b13b0f8503b3820b7d6e8b1f6ff24dff335c196d76be"


def benchmark(config):
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import classification_report, confusion_matrix, f1_score
    root = Path(__file__).resolve().parents[2]
    archive = root / ".codex-test/research/scifact-original.tar.gz"
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA:
        raise ValueError("Original SciFact archive checksum mismatch.")
    with tarfile.open(archive) as source:
        def rows(name):
            member = source.getmember("data/" + name)
            if member.size > 20 * 1024 * 1024:
                raise ValueError("Dataset file exceeds budget.")
            return [json.loads(line) for line in source.extractfile(member) if line.strip()]
        corpus = {str(row["doc_id"]): row for row in rows("corpus.jsonl")}
        train, dev = rows("claims_train.jsonl"), rows("claims_dev.jsonl")
    labels = ["CONTRADICT", "NOT_ENOUGH_INFO", "SUPPORT"]
    excluded = {"train": 0, "dev": 0}

    def examples(claims, split):
        result = []
        for claim in claims:
            query_terms = set(re.findall(r"\w+", claim["claim"].lower()))
            for doc_id in claim["cited_doc_ids"]:
                doc_id = str(doc_id)
                evidence = claim["evidence"].get(doc_id, [])
                evidence_labels = {item["label"] for item in evidence}
                if len(evidence_labels) > 1:
                    excluded[split] += 1
                    continue
                label = next(iter(evidence_labels)) if evidence_labels else "NOT_ENOUGH_INFO"
                sentences = corpus[doc_id]["abstract"]
                ranked = sorted(enumerate(sentences), key=lambda item: (-len(query_terms & set(re.findall(r"\w+", item[1].lower()))), item[0]))
                context = " ".join(sentence for _, sentence in ranked[:5])
                result.append({"claim_id": str(claim["id"]), "document_id": doc_id,
                               "text": claim["claim"] + " [SEP] " + context, "label": label})
        return result
    training, evaluation = examples(train, "train"), examples(dev, "dev")
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=20000)
    x_train = vectorizer.fit_transform([row["text"] for row in training])
    model = LogisticRegression(max_iter=500, class_weight="balanced", random_state=42)
    model.fit(x_train, [row["label"] for row in training])
    x_dev = vectorizer.transform([row["text"] for row in evaluation])
    predictions = model.predict(x_dev)
    probabilities = model.predict_proba(x_dev)
    gold = [row["label"] for row in evaluation]
    majority = max(labels, key=lambda label: sum(row["label"] == label for row in training))
    targets = np.array([[float(label == actual) for label in model.classes_] for actual in gold])
    checkpoint = root / ".codex-test/research/claim-tfidf-v1"
    if checkpoint.exists():
        raise ValueError("Claim checkpoint output exists; use a fresh configuration/version.")
    staging = checkpoint.with_name(checkpoint.name + ".pending-" + uuid.uuid4().hex)
    staging.mkdir(parents=True)
    np.savez_compressed(staging / "weights.npz", coef=model.coef_, intercept=model.intercept_, idf=vectorizer.idf_)
    (staging / "vocabulary.json").write_text(json.dumps({key: int(value) for key, value in vectorizer.vocabulary_.items()}), encoding="utf-8")
    (staging / "model.json").write_text(json.dumps({"classes": model.classes_.tolist(), "ngram_range": [1, 2], "source_sha256": ARCHIVE_SHA}), encoding="utf-8")
    staging.rename(checkpoint)
    train_papers = {row["document_id"] for row in training}
    dev_papers = {row["document_id"] for row in evaluation}
    return {"task": "scifact_cited_document_classification", "split": "official_dev", "seed": 42,
            "source_sha256": ARCHIVE_SHA, "config_hash": checksum(config), "training_pairs": len(training),
            "dev_pairs": len(evaluation), "excluded_conflicts": excluded, "classes": labels,
            "metrics": {"macro_f1": f1_score(gold, predictions, labels=labels, average="macro", zero_division=0),
                        "majority_macro_f1": f1_score(gold, [majority] * len(gold), labels=labels, average="macro", zero_division=0),
                        "multiclass_brier": float(np.mean(np.sum((probabilities - targets) ** 2, axis=1)))},
            "per_class": classification_report(gold, predictions, labels=labels, output_dict=True, zero_division=0),
            "confusion_matrix": confusion_matrix(gold, predictions, labels=labels).tolist(),
            "split_audit": {"shared_paper_ids": len(train_papers & dev_papers),
                            "shared_exact_claims": len({row["claim"] for row in train} & {row["claim"] for row in dev}),
                            "policy": "official splits retained; no re-splitting or dev tuning"},
            "per_example": [{"claim_id": row["claim_id"], "document_id": row["document_id"], "gold": row["label"], "predicted": str(prediction)} for row, prediction in zip(evaluation, predictions)],
            "limitations": ["Cited-document candidates, not open retrieval; gold rationales are not used as features.",
                            "Lexical classifier, not scientific fact certification; no NLI transformer has been evaluated.",
                            "Official claim splits may share papers; audit is reported, not concealed."]}
