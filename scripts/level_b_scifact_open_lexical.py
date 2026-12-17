"""Apply the established lexical claim classifier to the new SciFact-Open cohort."""
import argparse
import json
from pathlib import Path
import time

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from level_b_neural_claims import LABELS, file_sha, retrieve_candidates
from level_b_scifact import freeze, normalize, pairs, write
from level_b_scifact_open import make_cohort, metrics


def input_text(row, corpus):
    terms = set(normalize(row[3]).split())
    ranked = sorted(corpus[row[2]], key=lambda text: -len(terms & set(normalize(text).split())))
    return row[3] + " [SEP] " + " ".join(ranked[:5])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("original", "opened", "manifest", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    frozen, rows, corpus = make_cohort(args.original, args.opened)
    if frozen != json.loads(args.manifest.read_text()):
        raise ValueError("The held-out cohort differs from the freeze.")
    _, splits, original_corpus = freeze(args.original)
    _, inputs, gold = zip(*pairs(splits["train"], original_corpus))
    labels = [LABELS.index(label) for label in gold]
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=20000)
    model = LogisticRegression(max_iter=500, class_weight="balanced", random_state=42)
    model.fit(vectorizer.fit_transform(inputs), labels)
    start = time.perf_counter()
    logits = model.decision_function(vectorizer.transform([input_text(row, corpus) for row in rows]))
    elapsed = time.perf_counter() - start
    selected, retrieval = retrieve_candidates(rows, corpus)
    cite = np.array([row["evidence_provenance"] == "citation" for row in frozen["pairs"]])
    write(args.output, {"scope": "Existing lexical procedure applied to the new held-out evidence-bearing cohort.",
        "source_sha256": file_sha(Path(__file__)), "manifest_sha256": file_sha(args.manifest),
        "retrieval": retrieval, "inference_seconds": elapsed,
        "metrics": {name: metrics([row for row, keep in zip(rows, mask) if keep], logits[mask])
                    for name, mask in (("cited_evidence", cite), ("pooled_evidence", ~cite),
                                       ("retrieved_known_evidence", selected))}})
