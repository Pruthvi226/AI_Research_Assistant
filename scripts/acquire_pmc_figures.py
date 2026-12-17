"""Retrieve individually reviewed figures from the official PMC Cloud bucket."""

import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlparse
from urllib.request import urlopen
from xml.etree import ElementTree

from freeze_figure_corpus import freeze

BUCKET = "https://pmc-oa-opendata.s3.amazonaws.com/"
XLINK = "{http://www.w3.org/1999/xlink}href"
LICENSES = {"CC BY": "https://creativecommons.org/licenses/by/4.0/",
            "CC0": "https://creativecommons.org/publicdomain/zero/1.0/"}


def download(url, limit):
    with urlopen(url, timeout=30) as response:
        if not response.geturl().startswith(BUCKET):
            raise ValueError("Unexpected PMC Cloud redirect")
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("PMC Cloud object exceeds the pilot size limit")
    return data


def article_rows(review, assets):
    version = review["version"]
    if not re.fullmatch(r"PMC[1-9][0-9]*\.[1-9][0-9]*", version):
        raise ValueError("Invalid PMC Cloud version")
    paper = version.split(".")[0]
    base = f"{BUCKET}{version}/{version}"
    raw = download(base + ".json", 1_000_000)
    metadata = json.loads(raw)
    license_url = review["license"]
    if (metadata["pmcid"] != paper or str(metadata["version"]) != version.split(".")[1]
            or not metadata["is_pmc_openaccess"] or metadata["is_retracted"]
            or LICENSES.get(metadata["license_code"]) != license_url):
        raise ValueError(f"PMC Cloud metadata differs from the rights review for {version}")
    xml = download(base + ".xml", 5_000_000)
    article = ElementTree.fromstring(xml)
    licenses = article.findall("./front/article-meta/permissions/license")
    if len(licenses) != 1:
        raise ValueError(f"Ambiguous article license for {version}")
    source_license = licenses[0].get(XLINK, "") + " " + " ".join(licenses[0].itertext())
    if license_url not in source_license.replace("http://creativecommons.org/", "https://creativecommons.org/"):
        raise ValueError(f"JATS license differs from the rights review for {version}")
    included = review["include"]
    exclusions, rows, sources = [], [], []
    media = {unquote(urlparse(link).path.lstrip("/")) for link in metadata.get("media_urls", [])
             if urlparse(link).netloc == "pmc-oa-opendata"}
    seen = set()
    for fig in article.iter("fig"):
        figure = fig.get("id")
        if figure not in included:
            exclusions.append({"paper_id": paper, "figure_id": figure,
                               "reason": review["exclude"].get(figure, "Figure was outside the reviewed pilot selection.")})
            continue
        caption = fig.find("caption")
        graphics = fig.findall("graphic")
        if figure in seen or caption is None or len(graphics) != 1 or fig.findall(".//permissions"):
            raise ValueError(f"Unexpected structure or separate figure permissions for {paper}/{figure}")
        seen.add(figure)
        name = graphics[0].get(XLINK, "")
        key = f"{version}/{name}"
        if PurePosixPath(name).name != name or key not in media or not re.fullmatch(r"[\w.-]+", name):
            raise ValueError(f"Unrecognized media object for {paper}/{figure}")
        url = BUCKET + key
        data = download(url, 20_000_000)
        asset = f"{paper}/{name}"
        path = assets / asset
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        digest = sha256(data).hexdigest()
        evidence = f"https://pmc.ncbi.nlm.nih.gov/articles/{paper}/#{figure}"
        rows.append({"paper_id": paper, "figure_id": figure, "split": review["split"],
                     "caption": " ".join(" ".join("".join(child.itertext()).split()) for child in caption),
                     "asset": asset, "asset_sha256": digest, "article_license": license_url,
                     "figure_license": license_url, "rights_evidence": evidence,
                     "attribution": f'{review["credit"]}, {metadata["title"]}'})
        sources.append({"figure_id": figure, "asset": asset, "url": url, "sha256": digest,
                        "rights_basis": included[figure]})
    if seen != included.keys():
        raise ValueError(f"Reviewed figures missing from {version}")
    return rows, exclusions, {"version": version, "license": license_url, "doi": metadata["doi"],
                              "metadata_url": base + ".json", "metadata_sha256": sha256(raw).hexdigest(),
                              "jats_url": base + ".xml", "jats_sha256": sha256(xml).hexdigest(), "figures": sources}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh output directory")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output.parent) as folder:
        staged = Path(folder) / "corpus"
        assets = staged / "images"
        assets.mkdir(parents=True)
        rows, exclusions, sources = [], [], []
        for review in json.loads(args.review.read_text()):
            accepted, skipped, source = article_rows(review, assets)
            rows.extend(accepted)
            exclusions.extend(skipped)
            sources.append(source)
        index = staged / "reviewed.jsonl"
        index.write_text("".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in rows))
        for name, payload in (("frozen", freeze(index, assets)), ("exclusions", exclusions), ("sources", sources)):
            (staged / f"{name}.json").write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
        staged.rename(args.output)


if __name__ == "__main__":
    main()
