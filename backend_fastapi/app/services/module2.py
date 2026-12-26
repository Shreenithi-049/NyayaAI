"""Extractive analysis. All offsets are relative to the reader text."""
import re
from collections import defaultdict
from functools import partial
from pathlib import Path
import os
from bisect import bisect_right
from time import monotonic
from app.services.multilingual_ner_service import MultilingualNERService

EXHIBIT = re.compile(r"\b(?:Exhibit|Ex)\.?\s*[-:]?\s*[A-Z]{0,3}[-./ ]?\d+(?:/\d+)*\b", re.I)
PARTY = r"(?:plaintiff|defendant|appellant|petitioner|respondent)(?:\s+no\.?\s*\d+)?"
ISSUE = re.compile(r"\bissue\s*(?:no\.?\s*)?(\d+)\b", re.I)
TYPES = {
    "electronic": r"e-?mail|CCTV|electronic record|WhatsApp",
    "financial": r"invoice|bank statement|cheque|ledger|receipt",
    "expert": r"expert report|expert opinion",
    "oral": r"testimony|deposition",
    "contractual": r"agreement|contract|deed",
    "official": r"official record|certificate",
    "physical": r"physical evidence",
    "documentary": r"documentary evidence|affidavit|letter",
}
ENTITIES = {
    "amount": r"(?:₹|Rs\.?|INR)\s*\d[\d,]*(?:\.\d+)?(?:\s+(?:lakh|crore)s?)?",
    "date": r"\b\d{1,2}[-/.]\d{1,2}[-/.]\d{4}\b",
    "provision": r"\b(?:section|article|rule|regulation)\s+\d+(?:-?[A-Z])?(?:\s*\(\w+\))*",
    "statute": r"\b(?-i:(?:[A-Z][a-z]+ ){1,6}(?:Act|Code))(?:,? \d{4})?\b",
    "citation": r"\(\d{4}\)\s+\d+\s+SCC\s+\d+",
    "party": PARTY,
    "exhibit": EXHIBIT.pattern,
}
ROLES = {"FAC":"facts", "ISSUE":"issues", "ARG_PETITIONER":"arguments",
         "ARGUMENT":"arguments", "PRECEDENT":"precedents",
         "ARG_RESPONDENT":"arguments", "ANALYSIS":"reasoning", "RATIO":"reasoning",
         "PRE_RELIED":"precedents", "PRE_NOT_RELIED":"precedents", "STA":"provisions",
         "PREAMBLE":"background", "RLC":"history", "RPC":"ruling_candidates"}


def model_path():
    override = os.getenv("NYAYAAI_MODULE2_MODELS")
    if override is not None:
        return "" if override.lower()=="rules" else override
    folder = Path(__file__).resolve().parents[2]/"module2_local"/"opennyai-760ae7d1"
    return str(folder) if folder.is_dir() else ""


def model_version():
    root = model_path()
    if not root:
        return "rules"
    paths = [Path(root, task, file) for task in ("ner","roles")
             for file in ("config.json","model.safetensors","tokenizer.json","metrics.json")]
    return (root,tuple(p.stat().st_mtime_ns if p.is_file() else None for p in paths))


def models(version):
    if version == "rules":
        return None
    from app.services.module2_cpu import predict
    root = Path(version[0]).resolve()
    for task in ("ner","roles"):
        if not (root/task/"model.safetensors").is_file():
            raise FileNotFoundError(task)
    return partial(predict,root)


def passages(text):
    for match in re.finditer(r"\S.*?(?=(?<!\bEx\.)(?<!\bNo\.)(?<!\bRs\.)(?<!\bv\.)(?<!\bvs\.)(?<!\bMr\.)(?<!\bDr\.)(?<=[.!?।])\s+|(?<=:)[ \t]+(?-i:ORDER)\b|\n|$)", text, re.I):
        if re.fullmatch(r"---\s*Page\s+\d+\s*---", match[0].strip()):
            continue
        start = match.start()
        while start < match.end():
            end = min(start + 900, match.end())
            if end < match.end() and not text[end].isspace():
                boundary = text.rfind(" ", start + 600, end)
                if boundary > start:
                    end = boundary
            yield start, text[start:end]
            start = end
            while start < match.end() and text[start].isspace():
                start += 1


def analyze(text, kind, language="en", pivot=None, predictor=None, deadline=None):
    judicial = kind in {"judgment","order","appeal"}
    refs, inventory, parties, entities = {}, {}, {}, []
    sections = defaultdict(list)
    issues = {}
    markers = [(m.start(),m[1]) for m in re.finditer(r"(?m)^---\s*Page\s+(\d+)\s*---\s*$", text)]
    predictions = {}
    if predictor:
        # A translated sentence keeps its source ID, but not its character offsets.
        inputs = [(start, (pivot or {}).get(f"S{start}", line))
                  for start, line in passages(text)
                  if judicial or not pivot or pivot.get(f"S{start}", line) == line]
        if inputs:
            predictions = predictor(inputs,judicial=judicial,deadline=deadline)
    for start, original in passages(text):
        if deadline and monotonic()>deadline:
            raise TimeoutError
        sid = f"S{start}"
        refs[sid] = dict(text=original, start=start, end=start+len(original), language=language)
        marker = bisect_right(markers,(start,"\uffff"))-1
        if marker>=0:
            refs[sid]["page_marker"] = markers[marker][1]
        line = pivot.get(sid, original) if pivot else original
        def add(section):
            if not sections[section] or sections[section][-1] != sid:
                sections[section].append(sid)
        for label, regex in ENTITIES.items():
            for m in re.finditer(regex, original, re.I):
                entities.append(dict(type=label, text=m[0], start=start+m.start(), end=start+m.end(), source=sid,method="rules"))
                if label == "citation" and judicial:
                    add("precedents")
                if label in ("provision","statute"):
                    add("provisions")
        if start in predictions:
            if line != original:
                refs[sid]["role_from_translation"] = True
            for ent in predictions[start]["entities"] if line == original else ():
                a,b = ent.get("start"),ent.get("end")
                if (type(a) is not int or type(b) is not int or not 0 <= a < b <= len(line)
                        or not line[a:b].strip() or not ent.get("entity_group")):
                    continue
                if ent["entity_group"] in ("PROVISION", "STATUTE"):
                    add("provisions")
                if judicial and ent["entity_group"] == "PRECEDENT":
                    add("precedents")
                matched = next((e for e in reversed(entities[-50:]) if e["start"]==start+a
                                and e["end"]==start+b and e["type"].upper()==ent["entity_group"]),None)
                if matched:
                    matched["method"]="both"
                    continue
                entities.append(dict(type=ent["entity_group"], text=line[a:b], start=start+a, end=start+b, source=sid,method="model"))
            if judicial:
                role = predictions[start]["role"]
                refs[sid]["predicted_role"] = role
                if role in ROLES and len(re.findall(r"[^\W\d_]+", line)) >= 4:
                    add(ROLES[role])
        lower = line.lower()
        duty = re.search(r"\b(shall|must|agrees? to|required to|obligated to|directed to|ordered to|called upon to)\b", lower)
        due_date = re.search(r"\b(?:within|no later than|on or before|by|before|not later than)\s+(?:the\s+)?(?:\d+|[a-z]+(?:[- ]\w+)?\s+(?:days?|weeks?|months?|hours?))\b", lower)
        reported = re.search(r"\b(alleged|argued|submitted|contended|claimed|sought|prayed|whether)\b",lower)
        if not reported and duty and (kind in ("contract","legal_notice") or
                                     judicial and re.search(r"\b(directs?|directed|ordered)\b",lower)):
            add("obligations")
            if due_date:
                add("deadlines")
        if kind in ("legal_notice","petition") and re.search(r"\b(?:request(?:s|ed)?|pray(?:s|ed)?|demand(?:s|ed)?|seek(?:s)?|called upon)\b",lower):
            add("requested")
            if due_date:
                add("deadlines")
        if kind in ("legal_notice","petition","affidavit") and re.search(r"\b(demand|declare|affirm|notify|request)\b",lower):
            add("statements")
        issue = ISSUE.search(line)
        if judicial and re.match(r"^(?:issue\s*(?:no\.?\s*)?\d+\s*[:.-]|whether\b|the issue (?:is|was))", lower):
            add("issues")
            if issue:
                issues.setdefault(issue[1], []).append(sid)
        argument = re.search(r"\b(alleged|argued|submitted that|contended|claimed|asserted|according to|urged|sought|prayed|argues|submits that|contends|alleges)\b", lower)
        if argument:
            for section in ("facts","findings","decision","ruling_candidates","reasoning"):
                if sid in sections.get(section,()):
                    sections[section].remove(sid)
            add("arguments")
        if re.search(r"\b(sought|prayed|claimed)\b", lower):
            add("requested")
        court = judicial and not argument and re.match(r"^(?:we|the court|this court|i)\b", lower)
        hypothetical = re.search(r"\b(if|may|might|would|should|could|unless|whether)\b",lower)
        if judicial and not argument:
            if re.match(r"^(?:\d+[.)]\s*)?(?:the )?(?:cases?|appeals?|petitions?) (?:is|are) remitted to\b", lower):
                add("decision")
            if re.match(r"^(?:facts?|background)\b", lower):
                add("facts")
            if re.search(r"\b(?:appealed against|trial court|lower court)\b",lower):
                add("history")
            if court and re.search(r"\b(find|found|hold|held|conclude)\b",lower):
                add("findings")
            if court and re.search(r"\b(because|since|therefore|in view of|for these reasons)\b", lower):
                add("reasoning")
            if court and not hypothetical and re.search(r"\b(?:award|grant|direct)(?:s|ed)?\b",lower) and not re.search(r"\b(?:not|cannot|never|no)\b",lower):
                add("interim" if "interim" in lower else "granted")
            if not hypothetical and re.match(
                r"^(?:(?:\d+[.)]|\([ivxlcdm]+\))\s*)?(?:order\s*[:.-]?\s+)?(?:(?:accordingly|hence|therefore),?\s+)?"
                r"(?:(?:we|this court|the court) (?:hereby )?(?:dismiss|allow|dispose|reject)\b"
                r"|(?:(?:the|these|this|both) )?(?:(?:instant|present) )?(?:appeal|suit|petition|application)s? (?:is devoid of merits? and )?(?:is|are|stand|stands) "
                r"(?:(?:hereby|accordingly|therefore|partly|partially) )*(?:dismissed|allowed|disposed|rejected)\b)",lower):
                add("interim" if "interim" in lower else "decision")
        exhibits = list(EXHIBIT.finditer(original))
        category = next((k for k,v in TYPES.items() if re.search(r"\b(?:"+v+r")s?\b",lower)),None)
        if not exhibits and not (category and re.search(r"\b(produced|filed|tendered|relied|submitted|admitted|marked|disputed)\b",lower)):
            continue
        for exhibit in exhibits or [None]:
            number = exhibit[0] if exhibit else None
            key = re.sub(r"\s+", "", number.casefold()) if number else sid
            e = inventory.setdefault(key,dict(id=f"E{start}_{exhibit.start() if exhibit else 0}",
                exhibit_number=number, type=None, sources=[], submitted_by=None, purpose=None,
                objections=[], evaluation=[], admissibility=[], reliance=[], findings=[], issues=[], submissions=[],
                impact=[], original_exhibit_available=False, confidence=None))
            if sid not in e["sources"]:
                e["sources"].append(sid)
            if len(exhibits)>1 or (pivot and line != original):
                continue
            e["type"] = e["type"] or category
            subject = re.match(r"^(?:the )?("+PARTY+r")\s+(?:has )?(produced|filed|tendered|submitted|challenged|disputed|objected to)\b",lower)
            if subject and not argument:
                party = subject[1]
                pid = parties.setdefault(party, "P"+str(len(parties)+1))
                if subject[2] in ("challenged","disputed","objected to"):
                    e["objections"].append([pid,sid])
                else:
                    e["submitted_by"] = pid if e["submitted_by"] in (None,pid) else "conflict"
                    e["submissions"].append([pid,sid])
                    if re.search(r"\bto (?:prove|show|establish|demonstrate)\b",lower):
                        e["purpose"] = sid
            if issue and len(ISSUE.findall(line)) == 1:
                e["issues"].append(issue[1])
            if court and exhibit and not hypothetical:
                before = lower[:exhibit.start()].strip()
                after = lower[exhibit.end():]
                if re.fullmatch(r"(?:we|this court|the court|i) (?:find|found|consider)",before) and re.match(r"\s+(?:to be )?insufficient\b",after):
                    e["reliance"].append(["insufficient",sid])
                    e["evaluation"].append(sid)
                if re.fullmatch(r"(?:we|this court|the court|i) admit(?:s|ted)?",before) and re.match(r",? but (?:do|did|does) not rely (?:on|upon) it\b",after):
                    e["reliance"].append(["not_relied",sid])
                for field, patterns in {
                    "admissibility":{"admitted":"admit(?:s|ted)?", "excluded":"exclude[ds]?"},
                    "reliance":{"not_relied":"(?:do|did|does) not rely on|decline to rely on",
                                "partial":"(?:partly|partially) rel(?:y|ied) on",
                                "relied":"(?:rely|relies|relied) (?:on|upon)",
                                "rejected":"reject(?:s|ed)?"}
                }.items():
                    for status, verb in patterns.items():
                        if re.fullmatch(r"(?:we|this court|the court|i) (?:"+verb+")",before):
                            e[field].append([status,sid])
                            e["evaluation"].append(sid)
                            if status in ("relied","partial") and sid in sections["findings"]:
                                e["findings"].append(sid)
                            if status in ("relied","partial") and re.search(r"\band (?:therefore |accordingly )?(?:dismiss|allow|award|grant)\b",lower):
                                e["impact"].append(sid)
    for e in inventory.values():
        if e["submitted_by"] == "conflict":
            e["submitted_by"] = None
        e["issues"] = sorted({issues[i][0] for i in e["issues"] if len(issues.get(i,[]))==1})
        e["relationship_basis"] = "same_passage" if e["issues"] else None
    for sid,r in refs.items():
        if text[r["start"]:r["end"]] != r["text"]:
            raise ValueError("Invalid source")
    for ent in entities:
        if text[ent["start"]:ent["end"]] != ent["text"]:
            raise ValueError("Invalid entity")
    offsets = [r["start"] for r in refs.values()]
    seen = {(e["start"],e["end"]) for e in entities}
    for item in MultilingualNERService().extract_entities(text,language):
        a,b = item.start_offset,item.end_offset
        if item.is_uncertain or a is None or b is None or (a,b) in seen or text[a:b]!=item.entity_text:
            continue
        index = bisect_right(offsets,a)-1
        if index<0:
            continue
        sid = f"S{offsets[index]}"
        if b>refs[sid]["end"]:
            continue
        entities.append(dict(type=item.entity_type,text=item.entity_text,start=a,end=b,source=sid,method="rules"))
        seen.add((a,b))
    sections = {k:v for k,v in sections.items() if v}
    for e in inventory.values():
        for pid,sid in e["submissions"]+e["objections"]:
            if pid not in parties.values() or sid not in e["sources"]:
                raise ValueError("Invalid attribution")
        if not set(e["issues"]) <= set(sections.get("issues",[])) or not set(e["findings"]) <= set(sections.get("findings",[])):
            raise ValueError("Invalid relationship")
        for _,sid in e["admissibility"]+e["reliance"]:
            if sid not in e["sources"] or re.sub(r"\s+","",e["exhibit_number"].casefold()) not in re.sub(r"\s+","",refs[sid]["text"].casefold()):
                raise ValueError("Invalid exhibit reference")
    priorities = ("issues","facts","arguments","reasoning","findings","decision","granted","deadlines") if judicial else ("obligations","deadlines","statements","requested")
    overview = list(dict.fromkeys(sections[k][-1 if k=="decision" else 0] for k in priorities if k in sections))
    return dict(kind=kind, sources=refs, entities=entities, sections=sections,overview=overview,
                evidence=list(inventory.values()), parties=parties,
                mode="hybrid" if predictions else "rules", pivot=bool(pivot))


def answer(result, question):
    from sklearn.feature_extraction.text import TfidfVectorizer
    refs = result["sources"]
    if not refs or not re.search(r"\w",question):
        return []
    rows = {k:r.get("pivot",r["text"]) for k,r in refs.items()}
    for section, keys in result["sections"].items():
        for k in keys:
            rows[k] += " "+section
    for e in result["evidence"]:
        for k in e["sources"]:
            rows[k] += " evidence "+(e["type"] or "")
        for status,k in e["reliance"]+e["admissibility"]:
            rows[k] += " "+status.replace("_"," ")
    asked = {m[0].casefold() for m in EXHIBIT.finditer(question)}
    if asked:
        rows = {k:v for k,v in rows.items() if asked.intersection(m[0].casefold() for m in EXHIBIT.finditer(v))}
    vectorizer = TfidfVectorizer(stop_words="english",token_pattern=r"(?u)\b\w+\b")
    if not rows or not vectorizer.build_analyzer()(question):
        return []
    matrix = vectorizer.fit_transform([*rows.values(),question])
    scores = (matrix[:-1] @ matrix[-1].T).toarray().ravel()
    return [k for k,s in sorted(zip(rows,scores),key=lambda pair:-pair[1]) if s>0][:4]
