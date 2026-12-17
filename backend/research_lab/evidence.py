"""Keyless extractive claims with strict evidence-ID and quotation validation."""
import re

from qa_engine import QAEngine
from research_lab.schemas import LabError


def validate_claims(claims, hits):
    by_id = {hit["element_id"]: hit for hit in hits}
    for claim in claims:
        ids = claim.get("evidence_ids")
        if not isinstance(ids, list) or not ids or any(identifier not in by_id for identifier in ids):
            raise LabError("Citation references evidence outside the retrieved set.", "invalid_citation", 400)
        quote = claim.get("quote")
        if not isinstance(quote, str) or not quote or any(quote not in by_id[identifier]["text"] for identifier in ids):
            raise LabError("Quotation is not an exact substring of cited evidence.", "invalid_quote", 400)
        if claim.get("text", quote) != quote:
            raise LabError("Extractive claims must equal the verified quotation.", "unsupported_claim", 400)
    return True


def extractive_qa(question, hits):
    tokens = set(QAEngine.TOKEN_RE.findall(question.lower())) - QAEngine.STOP_WORDS
    candidates = []
    for hit in hits:
        if hit.get("distance", 1) > QAEngine.MAX_LEXICAL_DISTANCE:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", hit["text"]):
            overlap = tokens & set(QAEngine.TOKEN_RE.findall(sentence.lower()))
            if overlap and len(overlap) / max(len(tokens), 1) >= .2:
                candidates.append((len(overlap), hit["rank"], sentence, hit))
    candidates.sort(key=lambda value: (-value[0], value[1], value[2]))
    if not candidates:
        return {"answer": None, "claims": [], "evidence": [], "abstained": True,
                "reason": "No sufficient lexical evidence found.", "mode": "local_extractive", "verification_status": "unverified"}
    _, _, sentence, hit = candidates[0]
    sentence = sentence[:1200]
    claim = {"text": sentence, "quote": sentence, "evidence_ids": [hit["element_id"]],
             "verification_status": "exact_extraction_not_entailment_verified"}
    validate_claims([claim], hits)
    return {"answer": sentence, "claims": [claim], "evidence": [hit], "abstained": False,
            "reason": None, "mode": "local_extractive", "verification_status": "unverified",
            "coverage": "one extracted sentence; not a complete answer guarantee"}
