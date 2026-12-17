"""Download the named public benchmark only with --download; prepare train pilot."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

URL = "https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/scifact.zip"
EXPECTED_MD5 = "5f7d1de60b170fc8027bb7898e2efca1"
MIRROR_REVISION = "b3b5335604bf5ee3c4447671af975ea25143d4f5"
QRELS_REVISION = "2938d17dc3b09882fdb8c12bbbe2e2dc0e75a029"


def mirror_pilot(root, download=False):
    """Pinned publisher mirror; pyarrow is optional and used only offline."""
    import pyarrow.parquet as parquet
    root.mkdir(parents=True, exist_ok=True)
    urls = {
        "corpus.parquet": f"https://huggingface.co/datasets/BeIR/scifact/resolve/{MIRROR_REVISION}/corpus/corpus-00000-of-00001.parquet",
        "queries.parquet": f"https://huggingface.co/datasets/BeIR/scifact/resolve/{MIRROR_REVISION}/queries/queries-00000-of-00001.parquet",
        "train.tsv": f"https://huggingface.co/datasets/BeIR/scifact-qrels/resolve/{QRELS_REVISION}/train.tsv",
    }
    for name, url in urls.items():
        path = root / name
        if not path.exists():
            if not download:
                raise ValueError(f"Missing mirror file {name}; use --download.")
            partial = path.with_suffix(path.suffix + ".part")
            with urlopen(url, timeout=30) as response, partial.open("wb") as out:
                count = 0
                while block := response.read(65536):
                    count += len(block)
                    if count > 6 * 1024 * 1024:
                        raise ValueError("Mirror file exceeds budget.")
                    out.write(block)
            partial.replace(path)
    corpus_hash = hashlib.sha256((root / "corpus.parquet").read_bytes()).hexdigest()
    if corpus_hash != "243324b35f03d82bd6d98a5f575966876e86cad7ce16e5333a35b1b793dc4f45":
        raise ValueError("Pinned mirror corpus checksum mismatch.")
    records = []
    for batch in parquet.ParquetFile(root / "corpus.parquet").iter_batches(batch_size=128):
        for raw in batch.to_pylist():
            if len(records) == 1000:
                break
            records.append({"record_id": str(raw["_id"]), "title": raw["title"], "text": raw["text"],
                            "license": "CC-BY-SA-4.0", "source_type": "abstract", "split": "unspecified",
                            "source_uri": "https://huggingface.co/datasets/BeIR/scifact"})
        if len(records) == 1000:
            break
    ids = {r["record_id"] for r in records}
    judgments = {}
    with (root / "train.tsv").open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            judgments.setdefault(row["query-id"], {})[row["corpus-id"]] = int(row["score"])
    eligible = [qid for qid in sorted(judgments, key=int) if set(judgments[qid]) <= ids]
    selected = set(eligible[:30])
    queries = []
    for batch in parquet.ParquetFile(root / "queries.parquet").iter_batches(batch_size=128):
        for raw in batch.to_pylist():
            if raw["_id"] in selected:
                queries.append({"query_id": raw["_id"], "text": raw["text"], "judgments": judgments[raw["_id"]]})
    queries.sort(key=lambda q: int(q["query_id"]))
    source = {"url": "https://huggingface.co/datasets/BeIR/scifact", "revision": MIRROR_REVISION,
              "qrels_revision": QRELS_REVISION, "license": "CC-BY-SA-4.0", "retrieved_at": "2026-11-28",
              "license_source": "https://huggingface.co/datasets/BeIR/scifact",
              "selection": "first_1000_mirror_corpus_records_first_30_numeric_train_queries_all_positives_present",
              "original_train_queries": len(judgments), "eligible_train_queries": len(eligible),
              "selected_queries": len(queries), "selected_records": len(records),
              "files": {name: {"url": url, "sha256": hashlib.sha256((root / name).read_bytes()).hexdigest()} for name, url in urls.items()}}
    (root / "records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    (root / "queries.json").write_text(json.dumps(queries), encoding="utf-8")
    (root / "source.json").write_text(json.dumps(source, indent=2), encoding="utf-8")
    print(json.dumps(source, indent=2))


def prepare(root, download=False):
    root.mkdir(parents=True, exist_ok=True)
    archive = root / "scifact.zip"
    if not archive.exists():
        if not download:
            raise ValueError("Archive missing. Add --download for the approved public source.")
        partial = root / "scifact.zip.part"
        with urlopen(URL, timeout=30) as response, partial.open("wb") as out:
            count = 0
            while block := response.read(65536):
                count += len(block)
                if count > 20 * 1024 * 1024:
                    raise ValueError("Archive exceeds download budget.")
                out.write(block)
        if hashlib.md5(partial.read_bytes()).hexdigest() != EXPECTED_MD5:
            raise ValueError("Downloaded archive checksum mismatch; partial file not published.")
        partial.replace(archive)
    data = archive.read_bytes()
    if hashlib.md5(data).hexdigest() != EXPECTED_MD5:
        raise ValueError("Published archive MD5 mismatch.")
    revision = hashlib.sha256(data).hexdigest()
    with ZipFile(archive) as zipped:
        if sum(f.file_size for f in zipped.infolist()) > 50 * 1024 * 1024:
            raise ValueError("Archive expansion budget exceeded.")
        # Read named members; never extract arbitrary ZIP paths.
        records = []
        with zipped.open("scifact/corpus.jsonl") as stream:
            for line in stream:
                raw = json.loads(line)
                records.append({"record_id": str(raw["_id"]), "title": raw["title"], "text": raw["text"],
                                "license": "CC-BY-SA-4.0", "source_type": "abstract", "split": "unspecified",
                                "source_uri": "https://huggingface.co/datasets/BeIR/scifact"})
                if len(records) == 1000:
                    break
        ids = {r["record_id"] for r in records}
        judgments = {}
        with zipped.open("scifact/qrels/train.tsv") as stream:
            for row in csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8"), delimiter="\t"):
                judgments.setdefault(row["query-id"], {})[row["corpus-id"]] = int(row["score"])
        eligible = [qid for qid in sorted(judgments, key=int) if set(judgments[qid]) <= ids]
        selected = eligible[:30]
        queries = []
        with zipped.open("scifact/queries.jsonl") as stream:
            for line in stream:
                raw = json.loads(line)
                if raw["_id"] in selected:
                    queries.append({"query_id": raw["_id"], "text": raw["text"], "judgments": judgments[raw["_id"]]})
        queries.sort(key=lambda q: int(q["query_id"]))
    (root / "records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    (root / "queries.json").write_text(json.dumps(queries), encoding="utf-8")
    source = {"url": URL, "revision": revision, "license": "CC-BY-SA-4.0", "retrieved_at": "2026-11-28",
              "license_source": "https://huggingface.co/datasets/BeIR/scifact",
              "selection": "first_1000_corpus_records_first_30_numeric_train_queries_all_positives_present",
              "original_train_queries": len(judgments), "eligible_train_queries": len(eligible),
              "selected_queries": len(queries), "selected_records": len(records)}
    (root / "source.json").write_text(json.dumps(source, indent=2), encoding="utf-8")
    print(json.dumps(source, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--mirror", action="store_true", help="Use pinned Hugging Face publisher mirror; requires pyarrow.")
    args = parser.parse_args()
    (mirror_pilot if args.mirror else prepare)(args.output, args.download)
