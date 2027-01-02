"""Offline A2.6 enrichment over checksummed A2.5 text only."""
import argparse
from collections import Counter, defaultdict
from contextlib import nullcontext
import csv
import json
import re
from pathlib import Path
import time

from common import DATA, HERE, exclusive, atomic, read, file_hash, digest, check_space, now
from legal_rules import source_pages, metadata, entities, code, REPORT, CASE, date_value, caption
from domains import classify
from dedup import profile, legacy, compare

ROOT = HERE.parents[1]
INPUT = DATA/"processed/a2_5/handoff.json"
OUTPUT = DATA/"processed/a2_6"
PIN = "bfffcdf7a326a89fb78cd7dacfcfecbe6614622f06997461efa4b564a539f144"
VERSION = "2.6.1"
LIMIT = {"reserve_bytes": 8*1024**3}
LEGACY = ROOT/"backend_fastapi/nyayaai.db"


def require(test, message):
    if not test:
        raise ValueError(message)


def checked(path, sha):
    require(file_hash(path)==sha, "Integrity mismatch: "+str(path))


def configuration():
    return {name:file_hash(HERE/name) for name in
            ("enrich.py","legal_rules.py","domains.py","dedup.py","taxonomy.json",
             "enrichment.schema.json","common.py")}


def preflight(path):
    checked(path,PIN)
    state=read(path)
    for name,sha in state["configuration"]["sha256"].items():
        checked(HERE/name,sha)
    for name,sha in state["supporting_sha256"].items():
        checked(ROOT/name,sha)
    source = DATA/"manifests/pilot_handoff.json"
    checked(source,state["input_sha256"])
    old = {r["document_id"]:r for r in read(source)["documents"]}
    rows = state["documents"]
    require(len(rows)==140 and set(rows)==set(old), "identity mismatch")
    review = ROOT/"evaluation/reports/a2/A2_5_TECHNICAL_REVIEW_QUEUE.csv"
    with review.open(encoding="utf8") as f:
        flags = {(x["document_id"],x["reason"]) for x in csv.DictReader(f)}
    require(flags=={(k,w) for k,r in rows.items() for w in r["technical_review"]},"technical queue")
    registry = defaultdict(set)
    profiles = []
    for k,r in rows.items():
        file=path.parent/r["output"]
        checked(file,r["output_sha256"])
        checked(ROOT/r["pdf"],r["pdf_sha256"])
        obj=read(file)
        require(obj["document_id"]==r["document_id"]==k and r["status"]=="processed"
                and obj["historical_screening"]["outcome"]==old[k]["outcome"]==r["screening"]
                and obj["technical_review"]==r["technical_review"]
                and obj["legal_review_status"]==r["legal_status"]=="unreviewed"
                and not any([obj["accepted"],obj["retrieval_eligible"],r["accepted"],r["retrieval_eligible"]]),
                "Unexpected source record")
        # A collection-wide reference directory remains stable for subsets and resume.
        header=caption(obj["pages"][0]["text"])
        for m in re.finditer(REPORT,header[0] if header else "",re.I):
            registry[code(m[0])].add(k)
        raw=obj["original_metadata"]
        values=dict(case_title=raw.get("title"),court=raw.get("court"),
                    cnr=raw.get("cnr"),decision_date=date_value(raw.get("decision_date") or ""),
                    neutral_citation=raw.get("nc_display"))
        # Source identifiers are available for blocking without running NER.
        docket=re.search(CASE,obj["pages"][0]["text"][:650],re.I)
        values["case_number"]=docket[0] if docket else None
        body=" ".join(g["cleaned_text"] for g in obj["paragraphs"] if g["method"]!="running_header")
        profiles.append(profile(k,r["pdf_sha256"],old[k]["text_sha256"],obj["source_url"],
                                values,body,"en" if "/english/" in obj["source_url"] else None))
    profiles.extend(legacy(LEGACY))
    pairs,stats=compare(profiles)
    return rows,registry,pairs,stats


def sample(rows):
    chosen=[k for k,r in rows.items() if r["technical_review"]]
    groups=defaultdict(list)
    for k,r in rows.items():
        groups[r["source_id"].split("/")[0],r["screening"]].append(k)
    order=lambda key:(rows[key]["metrics"]["physical_pages"],key)
    for group in sorted(groups):
        choices=[k for k in groups[group] if k not in chosen]
        if choices:
            chosen.append(sorted(choices,key=order)[0])
    for k in sorted(rows,key=order,reverse=True):
        if len(chosen)>=10:
            break
        if k not in chosen:
            chosen.append(k)
    return chosen[:10]


def relations(key, mentions, domains, pairs, meta=None):
    result=[]
    def link(kind, target, ref, method, source=key):
        result.append(dict(source=source,target=target,type=kind,evidence=ref,method=method,
                           confidence="candidate",review="pending"))
    parties={m["role"]:m["id"] for m in mentions if m["type"]=="party" and m.get("role")}
    if meta and "neutral_citation" in meta["extracted"] and code(meta["normalized"].get("court") or "")=="supremecourtofindia" and not any(m["type"]=="court" and m["method"]=="caption" for m in mentions):
        ref=meta["extracted"]["neutral_citation"]["evidence"]
        if "insc" in code(ref["surface"]) and "neutral_citation" not in meta["conflicts"]:
            link("DECIDED_BY_COURT","court:supremecourtofindia",ref,"source_court_and_INSC")
    for m in mentions:
        t,method,uid=m["type"],m["method"],m["id"]
        if t=="court" and method=="caption":
            link("DECIDED_BY_COURT",uid,uid,method)
        elif t=="judge" and method in ("explicit_byline","bench_author_note"):
            link("AUTHORED_BY_JUDGE",uid,uid,method)
        elif t=="party":
            link("INVOLVES_PARTY",uid,uid,method)
        elif t=="advocate" and method=="explicit_counsel" and m["role"] in parties:
            link("REPRESENTED_BY_ADVOCATE",uid,uid,method,parties[m["role"]])
        elif t in ("citation","precedent") and m["role"] not in ("current","quoted_name"):
            link("CITES_JUDGMENT",m["target"] or "unresolved:"+uid,uid,method)
        elif t in ("statute","provision"):
            link("REFERENCES_"+t.upper(),uid,uid,method)
    for label in domains["labels"]:
        link("CLASSIFIED_UNDER_DOMAIN","domain:"+label["domain"],label["evidence"][0],domains["method"])
    for pair in pairs:
        if pair["kind"] not in ("related_case","different_dates_or_orders"):
            link("HAS_LANGUAGE_VARIANT" if pair["kind"]=="possible_translation" else "POSSIBLE_DUPLICATE_OF",
                 pair["target"],dict(document_id=key,matched=pair["matched"],similarity=pair["similarity"]),
                 "document_comparison")
    return result


def enrich(obj, registry, pairs, taxonomy, sha):
    pages,warnings=source_pages(obj)
    meta=metadata(pages[0],obj["original_metadata"],obj)
    mentions=entities(pages,meta,registry)
    domains=classify(pages,taxonomy)
    key=obj["document_id"]
    return dict(version=VERSION,document_id=key,input_sha256=sha,source_id=obj["source_id"],
                metadata=meta,mentions=mentions,domains=domains,duplicates=pairs,
                relationships=relations(key,mentions,domains,pairs,meta),warnings=warnings,
                historical_screening=obj["historical_screening"],technical_review=obj["technical_review"],
                ocr_review=obj["ocr_review"],legal_status="unreviewed",accepted=False,
                retrieval_eligible=False,legal_treatment="pending")


def validate(record,obj):
    required=read(HERE/"enrichment.schema.json")["required"]
    require(set(required)<=record.keys() and record["document_id"]==obj["document_id"],"invalid schema")
    require(record["historical_screening"]==obj["historical_screening"] and
            record["technical_review"]==obj["technical_review"] and record["legal_status"]=="unreviewed"
            and not record["accepted"] and not record["retrieval_eligible"],"invalid status")
    pages,_=source_pages(obj)
    def verify(ref):
        require(1<=ref["page"]<=len(pages),"invalid page")
        expected=pages[ref["page"]-1].ref(ref["start"],ref["end"])
        require(all(ref[k]==v for k,v in expected.items()),"offset mismatch")
    ids={m["id"] for m in record["mentions"]}
    require(len(ids)==len(record["mentions"]),"mention collision")
    for m in record["mentions"]:
        verify(m["evidence"])
        if "context" in m:
            verify(m["context"])
        require(m["document_id"]==obj["document_id"] and
                all(not m.get(k) or m[k] in ids for k in ("statute","duplicate_of")),"invalid mention")
    for value in record["metadata"]["extracted"].values():
        verify(value["evidence"])
    for label in record["domains"]["labels"]:
        require(label["evidence"],"missing classification evidence")
        for ref in label["evidence"]:
            verify(ref)
    for edge in record["relationships"]:
        ref=edge["evidence"]
        if isinstance(ref,str):
            require(ref in ids,"dangling relationship")
        elif edge["method"]=="document_comparison":
            require(any(x["target"]==edge["target"] for x in record["duplicates"]),"dangling pair")
        else:
            verify(ref)


def write_checked(path,data):
    check_space(path.parent,LIMIT,len(json.dumps(data).encode()))
    atomic(path,data)


def process_one(folder,key,input_file,r,registry,pairs,taxonomy,previous=None):
    target=folder/(key+".json")
    checked(input_file,r["output_sha256"])
    if previous:
        checked(target,previous["sha256"])
        require(previous["input_sha256"]==r["output_sha256"],"stale record")
        return previous
    start=time.perf_counter()
    obj=read(input_file)
    record=enrich(obj,registry,pairs,taxonomy,r["output_sha256"])
    validate(record,obj)
    write_checked(target,record)
    return dict(document_id=key,input_file=input_file.name,input_sha256=r["output_sha256"],
                output=target.name,sha256=file_hash(target),status="enriched",
                metadata_status="conflict" if record["metadata"]["conflicts"] else "pending_review",
                domain=record["domains"]["primary"],domain_status=record["domains"]["confidence"],
                duplicate_status="review" if pairs else "no_candidate",evidence_status="mapped",
                technical_warnings=r["warnings"],technical_review=r["technical_review"],
                ocr_review=r["ocr_review"],historical_screening=record["historical_screening"],
                legal_status="unreviewed",accepted=False,retrieval_eligible=False,
                version=VERSION,seconds=round(time.perf_counter()-start,6))


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--manifest",type=Path,default=INPUT)
    parser.add_argument("--output",type=Path,default=OUTPUT)
    parser.add_argument("--limit",type=int)
    scope=parser.add_mutually_exclusive_group()
    scope.add_argument("--id",action="append")
    scope.add_argument("--pilot",action="store_true")
    parser.add_argument("--refresh-pilot",action="store_true",help="Replace only a prior ten-record A2.6 trial")
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--execute",action="store_true")
    mode.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    start=time.perf_counter()
    path,folder=args.manifest.resolve(),args.output.resolve()
    require(folder.parent==(DATA/"processed").resolve() and folder.name.startswith("a2_6")
            and folder!=path.parent,"dedicated a2_6 output required")
    check_space(folder.parent,LIMIT)
    rows,registry,pairs,stats=preflight(path)
    ids=sample(rows) if args.pilot else list(dict.fromkeys(args.id or rows))
    require(set(ids)<=set(rows) and (args.limit is None or args.limit>0),"invalid selection")
    ids=ids[:args.limit]
    taxonomy=read(HERE/"taxonomy.json")
    if args.execute:
        folder.mkdir(exist_ok=True)
    with exclusive(folder/"pilot") if args.execute else nullcontext():
        index=folder/"handoff.json"
        state=read(index) if index.exists() else dict(version=VERSION,configuration=configuration(),
            input_manifest=path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path),
            input_sha256=PIN,comparison=stats,documents={})
        if args.refresh_pilot:
            require(args.pilot and args.execute and len(ids)==10 and set(state["documents"])==set(ids)
                    and state["input_sha256"]==PIN, "only a matching isolated pilot can be replaced")
            state.update(documents={},configuration=configuration(),comparison=stats)
        require(state["input_sha256"]==PIN and state["configuration"]==configuration() and
                state["comparison"]==stats,"configuration changed, use a new output directory")
        done=state["documents"]
        require(set(done)<=set(rows),"unknown output")
        for k,old in done.items():
            checked(folder/(k+".json"),old["sha256"])
        pending=[k for k in ids if k not in done]
        print("verified",len(rows),"selected",len(ids),"pending",len(pending),"cached",len(ids)-len(pending))
        if not args.execute:
            return
        for key in pending:
            check_space(folder,LIMIT,32*1024**2)
            r=rows[key]
            event=dict(id=key,version=VERSION,time=now())
            try:
                result=process_one(folder,key,path.parent/r["output"],r,registry,pairs.get(key,[]),taxonomy)
                done[key]=result
                write_checked(index,state)
                event.update(status="enriched",seconds=result["seconds"])
            except Exception as exc:
                event.update(status="halted",reason=str(exc))
                raise
            finally:
                check_space(folder,LIMIT)
                with (folder/"events.jsonl").open("a",encoding="utf8") as f:
                    f.write(json.dumps(event)+"\n")
        print("total",len(done),"active seconds",round(sum(r["seconds"] for r in done.values()),3),
              "invocation seconds",round(time.perf_counter()-start,3))


if __name__=="__main__":
    main()
