"""Offline review queue. Does not make legal acceptance decisions."""
from collections import Counter
import json
import fitz

from common import (DATA, HERE, args, atomic, check_space, digest, exclusive, file_hash,
                    location, now, policy, read)
from relevance import classify


def inspect_pdf(path, p):
    with fitz.open(path) as pdf:
        if not pdf.is_pdf or pdf.needs_pass or not 0 < len(pdf) <= 1000:
            raise ValueError("unsupported PDF")
        pages = [" ".join(page.get_text().split()) for page in pdf]
        repaired = pdf.is_repaired
    text = " ".join(pages).strip()
    result = classify(pages, p)
    readable = bool(text) and sum(ch.isalpha() for ch in text) >= 0.4 * len(text) and text.count("\ufffd") <= len(text)*.01
    result.update(readable=readable, pages=len(pages), characters=len(text),
                  text_sha256=digest(text) if text else None)
    if not readable or repaired or any(not page for page in pages) or len(text) < 300:
        result.update(outcome="uncertain", reason="review text quality, length or page coverage")
    return result


def screen(data, p, execute=False):
    folder = data / "manifests"
    ledger = folder / "acquisitions.json"
    stamp = file_hash(ledger)
    records = read(ledger)["records"]
    destination = data / "processed/screening.json"
    version = digest(file_hash(HERE / "relevance.py") + file_hash(HERE / "screen.py")
                     + fitz.VersionBind + json.dumps(p["domains"], sort_keys=True))
    old = read(destination) if destination.exists() else {}
    cache = old.get("records", {}) if old.get("version") == version else {}
    output, seen = {}, {}
    reused = 0
    partitions = {}
    for doc, r in records.items():
        if r["status"] != "ACQUIRED":
            continue
        expected, source_id, url = location(r["year"], r["stem"])
        if doc != expected or doc != r["document_id"] or url != r["source_url"]:
            raise ValueError("ledger identity mismatch")
        year = r["year"]
        if year not in partitions:
            partitions[year] = file_hash(data / f"metadata/parquet/year={year}/metadata.parquet")
        if partitions[year] != r["source_sha256"]:
            raise ValueError("source snapshot mismatch")
        path = data / "raw" / (doc + ".pdf")
        checksum = file_hash(path)
        if checksum != r["sha256"] or path.stat().st_size != r["bytes"]:
            raise ValueError("PDF integrity failure " + doc)
        prior = cache.get(doc, {})
        if prior.get("pdf_sha256") == checksum and prior.get("source_sha256") == partitions[year] and not prior.get("duplicate_of"):
            row = prior.copy()
            reused += 1
        else:
            try:
                details = inspect_pdf(path, p)
            except (RuntimeError, ValueError, OSError) as exc:
                details = dict(outcome="uncertain", reason=type(exc).__name__, readable=False,
                               evidence={}, domains=[], text_sha256=None)
            row = dict(document_id=doc, source_id=source_id, source_url=url,
                       source_sha256=partitions[year], pdf_sha256=checksum, reviewed_at=now(),
                       legal_status="unreviewed", **details)
        key = row["text_sha256"] or checksum
        if key in seen:
            row.update(duplicate_of=seen[key], outcome="rejected", domains=[], reason="duplicate normalized text")
        else:
            seen[key] = doc
        output[doc] = row
    summary = dict(total=len(output), readable=sum(r["readable"] for r in output.values()),
                   accepted=0, duplicates=sum("duplicate_of" in r for r in output.values()),
                   outcomes=dict(Counter(r["outcome"] for r in output.values())),
                   domains={d: sum(d in r["domains"] and r["outcome"] == "provisional"
                                   for r in output.values()) for d in p["domains"]})
    report = dict(version=version, ledger_sha256=stamp, summary=summary, records=output)
    if execute and report != old:
        with exclusive(folder / "pilot"):
            if stamp != file_hash(ledger):
                raise ValueError("Ledger changed, rerun screening")
            check_space(destination.parent, p, len(json.dumps(report).encode()))
            atomic(destination, report)
    print(json.dumps(dict(summary, reused=reused)))
    return report


if __name__ == "__main__":
    opts = args(__doc__).parse_args()
    screen(DATA, policy(opts.config), opts.execute)
