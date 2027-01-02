"""Offline A2.5 processing. Default is a read-only integrity check."""
from collections import Counter
import json
import shutil
import unicodedata
import argparse
from pathlib import Path
import time

import fitz

from common import (DATA, HERE, atomic, check_space, digest, exclusive, file_hash,
                    location, now, read)
from structure import extract, structure, clean, lines

ROOT = HERE.parents[1]
INPUT = DATA / "manifests/pilot_handoff.json"
OUTPUT = DATA / "processed/a2_5"
PIN = "af5089a162a6294f35daa5fe95a1e8f5f443cabdac0fca6b92a5cd078be62948"
VERSION = "2.5.2"
RESERVE = {"reserve_bytes": 8 * 1024**3}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def config():
    return dict(version=VERSION, pymupdf=fitz.VersionBind, unicode=unicodedata.unidata_version,
                sparse_below=80, reserve_bytes=RESERVE["reserve_bytes"],
                sha256={name: file_hash(HERE / name) for name in
                        ("process.py", "structure.py", "common.py", "processed.schema.json",
                         "judgment.schema.json", "manifests.schema.json")})


def checked(path, checksum):
    require(file_hash(path) == checksum, f"checksum mismatch: {path}")


def verify(manifest):
    """Frozen S01 adapter. No ranking or subject rules in the processing engine."""
    checked(manifest, PIN)
    h = read(manifest)
    require(h["license"] and h["provider"] and h["source"], "missing rights or provider")
    for name, expected in h["input_sha256"].items():
        checked(ROOT / name, expected)
    require(read(HERE / "policy.json")["reserve_bytes"] >= RESERVE["reserve_bytes"], "policy floor")
    m = DATA / "manifests"
    ledger = read(m / "acquisitions.json")["records"]
    screening = read(DATA / "processed/screening.json")["records"]
    candidates = {c["document_id"]: c for c in read(m / "next/candidates.json")["candidates"]}
    sources = {s["year"]: s for s in read(m / "next/sources.json")["sources"]}
    require(len(h["documents"]) == 140, "handoff count")
    docs = {}
    for d in h["documents"]:
        key = d["document_id"]
        r, c, s = ledger[key], candidates[key], screening[key]
        require(key not in docs and location(d["year"], r["stem"]) ==
                (key, d["source_id"], d["source_url"]), "identity mismatch")
        require(r["status"] == "ACQUIRED" and r["source_url"] == d["source_url"] == c["source_url"]
                and r["sha256"] == d["pdf_sha256"] == s["pdf_sha256"]
                and d["metadata_sha256"] == r["source_sha256"] == c["source_sha256"]
                == sources[d["year"]]["sha256"], "source provenance mismatch")
        pdf = DATA / "raw" / (key + ".pdf")
        require(ROOT / d["pdf"] == pdf and pdf.stat().st_size == d["bytes"], "source path mismatch")
        checked(pdf, d["pdf_sha256"])
        require(s["outcome"] == d["outcome"] and s["domains"] == d["screen_domains"]
                and s["legal_status"] == d["legal_status"] == "unreviewed" and not d["accepted"]
                and s["pages"] == d["pages"] and s["text_sha256"] == d["text_sha256"], "screening mismatch")
        docs[key] = (d, c["original"], s["evidence"])
    require(set(docs) == set(screening) == {k for k, v in ledger.items() if v["status"] == "ACQUIRED"},
            "inconsistent identity sets")
    return h, docs


def sample(docs):
    groups = {}
    for key, (d, _, _) in docs.items():
        groups.setdefault((d["year"], d["outcome"]), []).append(key)
    ordered = lambda group: sorted(group, key=lambda k: (docs[k][0]["pages"], k))
    picked = [ordered(group)[len(group)//2] for _, group in sorted(groups.items())]
    ids = ordered(docs)
    for k in [ids[0], ids[-1], ids[len(ids)//4], ids[-len(ids)//4]] + ids:
        if k not in picked:
            picked.append(k)
        if len(picked) == 10:
            break
    return picked


def normalized(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().replace("_", " ").split())


def trace(pages, evidence):
    import re
    searchable = [re.sub(r"[\W_]+", " ", normalized(p["text"])).strip() for p in pages]
    count = 0
    for entries in evidence.values():
        for term, item in entries.items():
            i = item["page"]
            passage = item["normalized_passage"]
            require(1 <= i <= len(pages) and term in passage and passage in searchable[i-1],
                    "historical evidence page mismatch")
            count += 1
    return count


def vacant():
    return dict(status="pending", labels=[])


def validate(record):
    schema = read(HERE / "processed.schema.json")
    require(not set(schema["required"]) - record.keys() and record["schema_version"] == 2,
            "missing fields or schema mismatch")
    for name in ("pages", "paragraphs"):
        required = schema["properties"][name]["items"]["required"]
        require(all(set(required) <= row.keys() for row in record[name]), "missing " + name + " fields")
    taxonomy = record["legal_domains"]
    require(isinstance(taxonomy["status"], str) and isinstance(taxonomy["labels"], list)
            and all(isinstance(item, dict) for item in taxonomy["labels"]), "invalid taxonomy")
    require(record["technical_status"] in schema["properties"]["technical_status"]["enum"],
            "unknown status")


def process_document(d, original, evidence, h, pdf):
    key = d["document_id"]
    pages, alerts = extract(pdf)
    paragraphs, diagnostics = structure(key, pages)
    raw = "".join(pg["text"] for pg in pages)
    cleaned = "\n".join(g["cleaned_text"] for g in paragraphs)
    status_counts = Counter(pg["status"] for pg in pages)
    extracted = status_counts["extracted"]
    status = "processed" if pages and extracted == len(pages) else "partial" if extracted else "failed"
    if status == "processed":
        require(d["pages"] == len(pages), "physical page mismatch")
        prior = " ".join(" ".join(pg["text"].split()) for pg in pages).strip()
        require(digest(prior) == d["text_sha256"], "screening text mismatch")
        diagnostics["evidence_checked"] = trace(pages, evidence)
    else:
        alerts.append("incomplete_extraction")
    expected = "".join(clean(line) for pg in pages for n, line in enumerate(lines(pg["text"]), 1)
                       if n not in pg["removed"])
    require("".join(expected.split()) == "".join(cleaned.split()), "unexplained character loss")
    retention = len(cleaned) / len(raw) if raw else None
    if retention is not None and retention < .95:
        alerts.append("low_retention")
    if diagnostics["unusual_control_lines"]:
        alerts.append("embedded_controls")
    page_alerts = sorted({w for pg in pages for w in pg["warnings"]})
    review = sorted(set(alerts + [w for w in page_alerts if not w.startswith("retained_repeated_")]))
    metrics = dict(physical_pages=len(pages), expected_pages=d["pages"], extracted_pages=extracted,
                   blank_pages=status_counts["blank"], failed_pages=status_counts["failed"],
                   sparse_pages=sum("sparse" in pg["warnings"] for pg in pages),
                   raw_chars=len(raw), clean_chars=len(cleaned), retention=retention,
                   paragraphs=len(paragraphs), numbered=sum(g["method"] == "numbered" for g in paragraphs),
                   uncertain=sum(g["confidence"] == "uncertain" for g in paragraphs),
                   cross_page=sum(g["page_start"] != g["page_end"] for g in paragraphs),
                   linked=sum("continuation_of" in g for g in paragraphs),
                   mapped=sum(bool(g["refs"]) for g in paragraphs), **diagnostics)
    return dict(schema_version=2, processing_version=VERSION, processed_at=now(), document_id=key,
                document_type=d.get("document_type", "judgment"), original_metadata=original,
                source_id=d["source_id"], source_url=d["source_url"], source_publisher=h["provider"],
                attribution=h["provider"] + " | " + h["source"] + " | digital extraction and normalization",
                licence=h["license"], licence_url="https://creativecommons.org/licenses/by/4.0/",
                metadata_sha256=d["metadata_sha256"], acquired_at=d["acquired_at"],
                pdf=d["pdf"], source_pdf_sha256=d["pdf_sha256"],
                available_languages=original.get("available_languages"), original_language=None,
                extraction_method="PyMuPDF digital text " + fitz.VersionBind,
                extracted_text_sha256=digest(raw), cleaned_text_sha256=digest(cleaned),
                original_text_ref="#/pages", cleaned_text_ref="#/paragraphs",
                pages=pages, paragraphs=paragraphs, metrics=metrics, technical_status=status,
                warnings=sorted(set(alerts + page_alerts)), technical_review=review,
                ocr_review=[pg["page"] for pg in pages if pg["ocr_review"]],
                historical_screening={k: d[k] for k in ("outcome", "primary", "screen_domains", "evidence_pointer")},
                legal_domains=vacant(), legal_review_status=d["legal_status"], accepted=False,
                legal_relevance="pending", retrieval_eligible=False)


def save(path, value):
    check_space(path.parent, RESERVE, len(json.dumps(value, ensure_ascii=False).encode()))
    atomic(path, value)


def process_one(folder, entry, h, previous=None, force=False, pdf=None):
    d, original, evidence = entry
    key = d["document_id"]
    target = folder / (key + ".json")
    if previous and not force:
        checked(target, previous["output_sha256"])
        return previous
    require(force or not target.exists(), "orphan output requires explicit reprocessing")
    started = time.perf_counter()
    pdf = pdf or ROOT / d["pdf"]
    checked(pdf, d["pdf_sha256"])
    record = process_document(d, original, evidence, h, pdf)
    validate(record)
    save(target, record)
    return dict(output=target.name, output_sha256=file_hash(target), status=record["technical_status"],
                warnings=record["warnings"], technical_review=record["technical_review"],
                ocr_review=record["ocr_review"], metrics=record["metrics"],
                seconds=round(time.perf_counter() - started, 6), processed_at=record["processed_at"])


def run(opts):
    h, docs = verify(opts.manifest)
    cfg = config()
    folder = opts.output.resolve()
    require(folder.is_relative_to((DATA/"processed").resolve()) and folder != (DATA/"processed").resolve(),
            "use a dedicated directory beneath data/processed")
    require(opts.batch_size > 0 and (opts.limit is None or opts.limit > 0), "invalid batch or limit")
    ids = sample(docs) if opts.pilot else list(dict.fromkeys(opts.id or docs))
    require(set(ids) <= set(docs), "unknown document ID")
    ids = ids[:opts.limit]
    parent = next(x for x in (folder, *folder.parents) if x.exists())
    check_space(parent, RESERVE)
    if opts.execute:
        folder.mkdir(parents=True, exist_ok=True)
    from contextlib import nullcontext
    with exclusive(folder / "processing") if opts.execute else nullcontext():
        index = folder / "handoff.json"
        state = read(index) if index.exists() else dict(
            version=VERSION, configuration=cfg, input_sha256=PIN, supporting_sha256=h["input_sha256"],
            documents={key: dict(document_id=key, source_id=d["source_id"], pdf=d["pdf"],
                                 pdf_sha256=d["pdf_sha256"], screening=d["outcome"],
                                 legal_status=d["legal_status"], general_domains="pending",
                                 accepted=False, retrieval_eligible=False, status="not_run")
                       for key, (d, _, _) in docs.items()})
        rows = state["documents"]
        require(state["input_sha256"] == PIN and set(rows) == set(docs), "handoff changed")
        if state["configuration"] != cfg:
            require(opts.reprocess and all(key in ids or row["status"] == "not_run"
                                           for key, row in rows.items()),
                    "different configuration, use a fresh output folder or reprocess all prior outputs")
            for key, row in rows.items():
                if row["status"] != "not_run":
                    checked(folder / (key+".json"), row["output_sha256"])
                    row["status"] = "not_run"
            state.update(configuration=cfg, version=VERSION)
        pending = [k for k in ids if opts.reprocess or rows[k]["status"] == "not_run"]
        for key in set(ids)-set(pending):
            checked(folder / (key+".json"), rows[key]["output_sha256"])
        print("verified", len(docs), "selected", len(ids), "pending", len(pending), "cached", len(ids)-len(pending))
        if not opts.execute:
            return
        log = folder / "events.jsonl"
        for offset in range(0, len(pending), opts.batch_size):
            batch = pending[offset:offset+opts.batch_size]
            for key in batch:
                try:
                    check_space(folder, RESERVE, 32 * 1024**2)
                    result = process_one(folder, docs[key], h, force=opts.reprocess)
                    rows[key].update(result)
                    save(index, state)
                    event = dict(version=VERSION, document_id=key, status=result["status"], seconds=result["seconds"], at=now())
                except Exception as exc:
                    if shutil.disk_usage(folder).free > RESERVE["reserve_bytes"] + 4194304:
                        with log.open("a", encoding="utf8") as f:
                            f.write(json.dumps(dict(document_id=key, status="halted", error=str(exc), at=now()))+"\n")
                    raise
                with log.open("a", encoding="utf8") as f:
                    f.write(json.dumps(event)+"\n")
            print("batch", offset//opts.batch_size+1, Counter(x["status"] for x in rows.values()), flush=True)
        print("document seconds", round(sum(r.get("seconds", 0) for r in rows.values()), 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--execute", action="store_true")
    modes.add_argument("--dry-run", action="store_true")
    parser.add_argument("--manifest", type=Path, default=INPUT)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--pilot", action="store_true")
    choice.add_argument("--id", action="append")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--batch-size", type=int, default=10)
    parser.add_argument("--reprocess", action="store_true")
    options = parser.parse_args()
    run(options)
