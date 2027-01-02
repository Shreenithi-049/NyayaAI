"""Rank local S01 metadata. No HTTP operations."""
from datetime import datetime
import json

import pyarrow.parquet as pq
from relevance import metadata_hits, weight, BUSINESS, words

from common import (BASE, DATA, args, atomic, check_space, digest, exclusive,
                    file_hash, layout, location, now, policy, read)

FIELDS = ("title", "petitioner", "respondent", "description", "judge", "author_judge",
          "citation", "case_id", "cnr", "decision_date", "disposal_nature", "court",
          "available_languages", "path", "nc_display", "year")


def clean(value):
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return " ".join(str(value).split()) or None


def normalize(row):
    info = {k: clean(row.get(k)) for k in FIELDS}
    info["decision_date"] = None
    for fmt in ("%d-%m-%Y", "%Y-%m-%d"):
        try:
            info["decision_date"] = datetime.strptime(clean(row.get("decision_date")) or "", fmt).date().isoformat()
            break
        except ValueError:
            pass
    return info


def identities(candidate):
    info = candidate["metadata"]
    keys = {candidate["document_id"]}
    for field in ("cnr", "case_id"):
        val = info.get(field)
        if val and info.get("decision_date") and val.lower() not in ("na", "n/a", "unknown", "null"):
            keys.add(f"{field}:{val.casefold()}:{info['decision_date']}")
    return keys


def candidate(row, year, source_hash, p):
    info = normalize(row)
    doc, original, url = location(year, row.get("path"))
    evidence = metadata_hits(info, p)
    return dict(document_id=doc, source_id=original, source_url=url, year=year,
                source_sha256=source_hash, metadata=info, original={k: row.get(k) for k in FIELDS},
                status="CANDIDATE", evidence=evidence, classification="provisional",
                score=sum(weight(h) for h in evidence.values()))


def rank(rows, p, records=None):
    def order(c):
        return (-c["score"], digest(str(p["seed"]) + c["document_id"]), c["source_sha256"])

    records = records or {}
    pinned = {}
    seen = {key for r in records.values() for key in r["identities"]}
    unique, repeats = [], []
    for c in sorted(rows, key=order):
        keys = identities(c)
        doc = c["document_id"]
        if doc in records:
            r = records[doc]
            if (r["document_id"] != doc or r["source_url"] != c["source_url"]
                    or r["source_sha256"] != c["source_sha256"] or keys != set(r["identities"])):
                raise ValueError("Ledger provenance mismatch")
            pinned[doc] = c
            continue
        if seen.intersection(keys):
            repeats.append(dict(document_id=c["document_id"], status="DUPLICATE",
                                reason="same source or possible same decision, review"))
        else:
            seen.update(keys)
            unique.append(c)
    if set(pinned) != set(records) or len(records) > p["max_candidates"]:
        raise ValueError("Selection must retain every ledger identity")
    selected = []
    counts = dict.fromkeys(p["domains"], 0)
    attempts = sum(max(1, r["attempts"]) for r in records.values())
    slots = max(0, min(p["max_candidates"] - attempts, len(unique)))
    explore = min(max(int(p["explore_percent"] > 0), slots * p["explore_percent"] // 100),
                  sum(not c["score"] for c in unique))
    if slots == 1 and unique[0]["score"]:
        explore = 0
    pools = {k: sorted((c for c in unique if k in c["evidence"]),
                       key=lambda c: (-weight(c["evidence"][k]), order(c)), reverse=True)
             for k in counts}
    used = set()
    while len(selected) < slots - explore:
        for group in pools.values():
            while group and group[-1]["document_id"] in used:
                group.pop()
        available = [k for k, pool in pools.items() if pool]
        if not available:
            break
        domain = min(available, key=lambda k: (counts[k] / p["domains"][k]["target"],
                                               -pools[k][-1]["score"], k))
        c = pools[domain].pop()
        selected.append(dict(c, primary=domain, reason="indicator and flexible target"))
        used.add(c["document_id"])
        counts[domain] += 1
    weak = [c for c in unique if not c["score"]]
    # Spend half the exploratory allocation on business context, preserving a blind sample.
    preferred = [c for c in weak if BUSINESS.search(words(c["metadata"]["title"] or ""))][:explore//2]
    weak = preferred + [c for c in weak if c not in preferred]
    selected.extend(dict(c, primary=None, reason="seeded exploration") for c in weak[:explore])
    selected = [dict(pinned[doc], primary=None, reason="retained ledger identity")
                for doc in sorted(pinned)] + selected
    for i, c in enumerate(selected, 1):
        c["rank"] = i
        c["secondary"] = sorted(set(c["evidence"]) - {c["primary"]})
    return selected, repeats


def select(data, p, execute=False):
    sources, rows, skips = [], [], []
    for year in sorted(set(p["years"])):
        key = f"metadata/parquet/year={year}/metadata.parquet"
        path = data / key
        if not path.is_file():
            raise FileNotFoundError(f"Local metadata required: {path}. No download attempted.")
        checksum = file_hash(path)
        table = pq.ParquetFile(path)
        if "path" not in table.schema_arrow.names:
            raise ValueError("Missing S01 path column")
        sources.append(dict(year=year, url=BASE + key, sha256=checksum,
                            rows=table.metadata.num_rows, status="LOCAL", observed_at=now()))
        for batch in table.iter_batches(batch_size=512, columns=sorted(set(FIELDS) & set(table.schema_arrow.names))):
            for row in batch.to_pylist():
                try:
                    raw = json.loads(json.dumps(row, default=str))
                    rows.append(candidate(raw, year, checksum, p))
                except ValueError as exc:
                    skips.append(dict(year=year, row=len(rows)+len(skips), reason=str(exc)))
        if file_hash(path) != checksum:
            raise ValueError("Metadata changed during selection")
    folder = data / "manifests"
    ledger = folder / "acquisitions.json"
    stamp = file_hash(ledger) if ledger.exists() else None
    records = read(ledger)["records"] if stamp else {}
    chosen, repeats = rank(rows, p, records)
    result = dict(version=1, created_at=now(), source="S01", policy_sha256=digest(json.dumps(p, sort_keys=True)),
                  candidates=chosen, duplicates=repeats, skipped=skips)
    if execute:
        layout(data)
        with exclusive(folder / "pilot"):
            check_space(folder, p, len(json.dumps(result).encode()))
            if stamp != (file_hash(ledger) if ledger.exists() else None):
                raise ValueError("Ledger changed during ranking")
            if records:
                folder = folder / "next"
                folder.mkdir(exist_ok=True)
            atomic(folder / "sources.json", dict(version=1, sources=sources))
            result["manifest_sha256"] = file_hash(folder / "sources.json")
            atomic(folder / "candidates.json", result)
    return result


if __name__ == "__main__":
    options = args(__doc__).parse_args()
    result = select(DATA, policy(options.config), options.execute)
    print("manifest written" if options.execute else "dry run",
          {k: len(result[k]) for k in ("candidates", "duplicates", "skipped")})
