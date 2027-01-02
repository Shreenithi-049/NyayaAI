"""Blocked comparisons, for review only. Never collapse a source identity."""
from collections import defaultdict
from itertools import combinations
from pathlib import Path
import re
import sqlite3
from zlib import crc32

from common import digest, file_hash
from legal_rules import code, norm, date_value


def sketch(text):
    tokens = re.findall(r"\w+",norm(text))
    # Bottom-k five-token shingle sample for blocking. No vector model.
    return sorted({crc32(" ".join(tokens[i:i+5]).encode()) for i in range(len(tokens)-4)})[:128]


def profile(key, pdf, text, source, values, body, language=None, subtype=None):
    def field(k):
        return code(values.get(k) or "")
    return dict(id=key, pdf=pdf, text=text, source=source, court=field("court"),
                number=field("case_number"), cnr=field("cnr"), date=values.get("decision_date"),
                title=field("case_title"), neutral=field("neutral_citation"), sketch=sketch(body),
                language=language, subtype=subtype)


def legacy(db):
    if Path(str(db)+"-wal").exists() and Path(str(db)+"-wal").stat().st_size:
        raise ValueError("Legacy database has pending WAL")
    if file_hash(db)!="ee75a33c8763834b33350b659ee4029e073dc1eb0d9629ce9f6f8b1fe5cdb74b":
        raise ValueError("Unexpected legacy database checksum")
    con = sqlite3.connect(db.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    try:
        rows = con.execute("""SELECT id,title,case_name,court,judgment_date,citation,document_url,
                              judgment_text,extracted_text FROM legal_documents
                              WHERE id NOT IN (1,19,67)""")
        for i,title,case,court,date,cite,url,j,e in rows:
            if re.match(r"^(Section |Article |Constitution of India)",title,re.I):
                continue
            body = (j or e or "").strip()
            values = dict(case_title=title or case, court=court, decision_date=date_value(date) if date else None,
                          neutral_citation=cite if cite and "insc" in cite.lower() else None)
            yield profile("legacy:"+str(i),None,digest(" ".join(body.split())) if body else None,
                          url,values,body)
    finally:
        con.close()


def compare(profiles):
    blocks = defaultdict(set)
    docs = {p["id"]:p for p in profiles}
    for k,p in docs.items():
        for field in ("pdf","text","source","cnr","number","neutral","title"):
            if p[field]:
                blocks[field,p[field]].add(k)
        for token in p["sketch"][:24]:
            blocks["token",token].add(k)
    pairs, skipped = set(), 0
    for (kind,_),members in blocks.items():
        if len(members)>64:
            skipped+=1
            continue
        for a,b in combinations(sorted(members),2):
            if not (a.startswith("legacy:") and b.startswith("legacy:")):
                pairs.add((a,b))
    outcomes = defaultdict(list)
    for a,b in sorted(pairs):
        x,y=docs[a],docs[b]
        matched = [k for k in ("pdf","text","source","court","number","date","title","cnr","neutral")
                   if x[k] and x[k]==y[k]]
        same = set(matched)
        s,t=set(x["sketch"]),set(y["sketch"])
        cutoff = sorted(s|t)[:128]
        similarity = len(set(cutoff)&s&t)/max(1,len(cutoff))
        related = "cnr" in same or {"number","court"}<=same or {"title","court"}<=same
        identity = "source" in same or "neutral" in same or {"title","number","court","date"}<=same
        if "pdf" in same:
            kind = "exact_file"
        elif "text" in same:
            kind = "duplicate_content"
        elif related and x["date"] and y["date"] and x["date"]!=y["date"]:
            kind = "different_dates_or_orders"
        elif (identity or (related and "date" in same)) and x["language"] and y["language"] and x["language"]!=y["language"]:
            kind = "possible_translation"
        elif identity:
            kind = "same_identity_or_format"
        elif similarity>=.72 and len(cutoff)>=24:
            kind = "near_duplicate"
        elif related or "title" in same:
            kind = "related_case"
        else:
            continue
        for key,target in ((a,b),(b,a)):
            if not key.startswith("legacy:"):
                outcomes[key].append(dict(target=target,kind=kind,matched=matched,
                                          similarity=round(similarity,4),review="pending",
                                          canonical_recommendation=min(a,b) if "pdf" in same else None))
    return outcomes, dict(compared_pairs=len(pairs),oversized_blocks=skipped,
                          legacy_count=sum(x.startswith("legacy:") for x in docs))
