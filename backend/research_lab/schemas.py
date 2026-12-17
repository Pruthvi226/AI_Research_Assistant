"""Strict canonical records. Uploaded instructions are always data."""
from __future__ import annotations

import hashlib
import json
import re

LICENSES = {"CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "MIT", "Apache-2.0", "synthetic"}
SPLITS = {"train", "dev", "test", "unspecified"}


class LabError(ValueError):
    def __init__(self, message, code="invalid_lab_input", status=400):
        super().__init__(message)
        self.code, self.status = code, status


def canonical_json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def checksum(value):
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def text(value, name, maximum=4000, minimum=1):
    if not isinstance(value, str) or not minimum <= len(value.strip()) <= maximum:
        raise LabError(f"{name} must contain {minimum}–{maximum} characters.")
    return value.strip()


def integer(value, name, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise LabError(f"{name} must be an integer from {minimum} to {maximum}.")
    return value


def canonical_record(raw, owner, corpus, version):
    if not isinstance(raw, dict):
        raise LabError("invalid_schema")
    if "owner_id" in raw or "user_id" in raw:
        raise LabError("owner_is_server_assigned")
    license_id = raw.get("license")
    if license_id not in LICENSES:
        raise LabError("unknown_license")
    record_id = text(raw.get("record_id"), "record_id", 100)
    title = text(raw.get("title"), "title", 1000)
    body = text(raw.get("text"), "text", 100000)
    split = raw.get("split", "unspecified")
    if split not in SPLITS:
        raise LabError("invalid_split")
    doi = raw.get("doi", "")
    if not isinstance(doi, str):
        raise LabError("invalid_doi")
    doi = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", doi.strip(), flags=re.I).lower()
    if doi and not re.fullmatch(r"10\.\d{4,9}/\S+", doi):
        raise LabError("invalid_doi")
    source_type = raw.get("source_type", "abstract")
    if source_type not in {"abstract", "full_text", "synthetic"}:
        raise LabError("invalid_source_type")
    authors = raw.get("authors", [])
    if not isinstance(authors, list) or len(authors) > 200 or any(not isinstance(a, str) or len(a) > 300 for a in authors):
        raise LabError("invalid_authors")
    year = raw.get("year")
    if year is not None:
        integer(year, "year", 1000, 2200)
    page = raw.get("page")
    if page is not None:
        integer(page, "page", 1, 100000)
    if source_type in {"abstract", "synthetic"} and page is not None:
        raise LabError("metadata_has_no_page")
    language = text(raw.get("language", "en"), "language", 32)
    source_uri = text(raw.get("source_uri", "user-provided"), "source_uri", 2000)
    # The URI is provenance only. Never fetch arbitrary user URLs.
    content_hash = checksum(" ".join((title + " " + body).lower().split()))
    element = {"element_id": checksum([record_id, body]), "document_id": record_id,
               "type": "text", "page": page, "section": None, "bbox": None,
               "text": body, "artifact_ref": None, "parser_version": "canonical-json-v1",
               "checksum": checksum(body)}
    return {"record_id": record_id, "corpus_id": corpus, "dataset_version": version,
            "owner_id": owner, "doi": doi, "title": title, "authors": authors, "year": year,
            "source_uri": source_uri, "license": license_id, "content_hash": content_hash,
            "language": language, "source_type": source_type, "access_scope": "private",
            "elements": [element], "quality_flags": [], "split": split}
