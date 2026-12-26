"""Source-bound question answering and limited, auditable plain-language rewrites."""
import re
from app.services.module2 import EXHIBIT, PARTY, answer

PLAIN = {
    "in the instant case":"in this case", "in the present case":"in this case",
    "in view of the fact that":"because", "in the event that":"if",
    "for the aforesaid reasons":"for the reasons above", "aforesaid":"previously mentioned",
    "hereinafter":"from this point on", "prior to":"before", "subsequent to":"after",
    "in respect of":"about", "pursuant to":"under", "inter alia":"among other things",
    "the impugned order":"the order being challenged", "the impugned judgment":"the judgment being challenged",
    "is hereby dismissed":"is dismissed", "is hereby allowed":"is allowed",
    "we are of the considered opinion that":"we conclude that",
    "is quashed":"is set aside", "are quashed":"are set aside",
}
PATTERN = re.compile(r"\b(?:"+"|".join(map(re.escape,PLAIN))+r")\b",re.I)


def simplify(text):
    def replace(m):
        value = PLAIN[m[0].lower()]
        return value.capitalize() if m[0][0].isupper() else value
    simple = PATTERN.sub(replace,text)
    ruling = re.fullmatch(r"(?:The )?(appeal|petition|application) is (dismissed|allowed)[.]?",simple,re.I)
    if ruling:
        decision = "rejected" if ruling[2].lower()=="dismissed" else "granted"
        return f"The court {decision} the {ruling[1].lower()}."
    return simple


def explanation(result):
    sections = result["sections"]
    items = []
    used = set()
    for key in ("decision","deadlines","obligations","issues","facts","arguments","statements","requested","reasoning","findings","granted","provisions"):
        candidates = [sid for sid in sections.get(key,[]) if sid not in used]
        if key=="decision":
            candidates.reverse()
        for sid in candidates:
            raw = result["sources"][sid]
            text = raw.get("pivot",raw["text"])
            if len(re.findall(r"[^\W\d_]+", text)) < 4 or len(text)<12 or len(text)>850 or text.startswith("--- Page"):
                continue
            if re.fullmatch(r"[\W\d]*(?:(?:INR|Rs|rupees|lakh|crore|only|and|of)\b[\W\d]*)+", text, re.I):
                continue
            if not re.search(r"[.!?।]\s*$", text) and not re.search(
                    r"\b(is|are|was|were|shall|must|whether|held|find|agreed|directed|ordered|allowed|dismissed)\b", text, re.I):
                continue
            simplified = simplify(text)
            items.append(dict(source=sid,section=key,text=simplified,
                              method="plain" if simplified!=text else "excerpt"))
            used.add(sid)
            break
    return items


def respond(result,question,previous=()):
    """Select the requested event. Follow-ups can refer only to this document."""
    refs = result["sources"]
    q = question.strip().casefold()
    parts = [part.strip() for part in re.split(r"\?\s+|\s+and\s+(?=(?:who|what|why|which|how)\b)", q) if part.strip()]
    if len(parts) > 1:
        combined = []
        for part in parts[:4]:
            hits, _ = respond(result, part, previous)
            combined.extend(hits[:2])
        return list(dict.fromkeys(combined))[:5], "related" if combined else "unknown"
    prior = {key for key in previous if key in refs}
    if re.fullmatch(r"(?:on )?(?:what|which) page(?: is (?:this|that))?[?. ]*", q):
        hits = list(dict.fromkeys(k for k in previous if k in refs and refs[k].get("page_marker")))[:5]
        return hits, "excerpt" if hits else "unknown"
    if prior and re.search(r"\b(?:what|which) page\b", q):
        return list(dict.fromkeys(k for k in previous if k in refs and refs[k].get("page_marker")))[:5], "excerpt"
    for pattern, section in ((r"(?:what|which|when|any|show|list|explain).{0,20}(?:deadlines?|time limits?|due dates?)|when (?:is|must|should)", "deadlines"),
                             (r"(?:what|which|list|explain).{0,20}(?:obligations|duties|must i do)", "obligations"),
                             (r"(?:what|which|list|explain).{0,20}(?:arguments|submissions)", "arguments")):
        if re.fullmatch(pattern+r"(?: apply| are there| exist)?[?. ]*", q):
            hits = result["sections"].get(section, [])[:5]
            return hits, "excerpt" if hits else "unknown"
    numbers = {m[0].casefold() for m in EXHIBIT.finditer(question)}
    party = re.search(r"\b("+PARTY+r")\b",q)
    if not numbers and not prior and re.search(r"\b(it|its|them|those)\b",q) and not party:
        return [],"unknown"
    if prior and re.search(r"\b(passages?|paragraphs?|sources?|supporting (?:text|evidence))\b", q) and re.search(r"\b(answer|support|this|that|those|previous)\b", q):
        return list(dict.fromkeys(k for k in previous if k in refs))[:5], "excerpt"
    if not numbers and not re.search(r"\d", q):
        topic = re.fullmatch(
            r"(?:(?:what (?:is|was|are|were)|explain|summari[sz]e|show me) )?"
            r"(?:the )?(?:key |material )?(facts|procedural history|case history|legal reasoning|reasoning)"
            r"(?: (?:of|in) (?:this|the) case)?[.?]?", q)
        if topic:
            section = topic[1].split()[-1]
            hits = result["sections"].get(section, [])[:5]
            return hits, "excerpt" if hits else "unknown"
        if re.fullmatch(r"(?:what (?:are|were) (?:the )?)?arguments\??", q):
            return result["sections"].get("arguments", [])[:5], "excerpt"
        if re.search(r"\b(final judg[e]?ment|final disposition)\b", q) and "why" not in q:
            return result["sections"].get("decision", [])[-2:], "excerpt"
        if re.search(r"\b(explain (?:this|the) (?:judg[e]?ment|case)|summary|important points)\b", q):
            return result.get("overview", [])[:5], "excerpt"
        for pattern, labels in ((r"\bparties\b", {"party","petitioner","respondent"}),
                                (r"\bjudges?\b", {"judge"}), (r"\bwhich court\b", {"court"})):
            if re.search(pattern, q):
                keys = [e["source"] for e in result.get("entities", [])
                        if e["type"].lower() in labels and e["source"] in refs]
                return list(dict.fromkeys(keys))[:5], "related"
    follow = prior and re.search(r"\b(it|this|that|those|they|these|why|its|them)\b",q)
    evidence = result["evidence"]
    if numbers:
        evidence = [e for e in evidence if (e["exhibit_number"] or "").casefold() in numbers]
        if not evidence:
            return [],"unknown"
    elif follow:
        related = [e for e in evidence if prior.intersection(e["sources"])]
        evidence = related
    event = None
    for pattern,field in (
        (r"\b(why|purpose|prove|establish)\b.*\b(submit\w*|produc\w*|tender\w*)\b|\bpurpose\b","purpose"),
        (r"\b(reliance|relied|rely|relies|weight|insufficient)\b","reliance"),
        (r"\b(admit\w*|admissib\w*|excluded)\b","admissibility"),
        (r"\b(challeng\w*|disput\w*|object\w*)\b","objections"),
        (r"\b(submit\w*|produced|filed|tendered|presented)\b","submissions"),
        (r"\b(findings?|established)\b","findings"),
        (r"\bissues?\b","issues")):
        if re.search(pattern,q):
            event = field
            break
    is_evidence = numbers or re.search(r"\b(evidence|exhibits?|testimony|documents)\b",q) or (
        follow and any(prior.intersection(e["sources"]) for e in evidence))
    if re.fullmatch(r"(?:what|which) evidence (?:supports|supported) (?:this|the) (?:decision|ruling|verdict)\??", q):
        keys = [sid for item in result["evidence"] for status, sid in item["reliance"]
                if status in ("relied", "partial")]
        return list(dict.fromkeys(keys))[:5], "related" if keys else "unknown"
    if re.fullmatch(r"(?:what|which) arguments (?:were|are) (?:presented|made|raised)\??", q):
        keys = result["sections"].get("arguments", [])[:5]
        return keys, "excerpt" if keys else "unknown"
    if is_evidence:
        keys = []
        for e in evidence:
            if party and event!="objections" and result["parties"].get(party[1],"-")!=e["submitted_by"]:
                continue
            if any(re.search(r"\b"+word+r"\b",q) and word!=e["type"] for word in
                                  ("electronic","financial","contractual","physical","oral","expert")):
                continue
            if event in ("submissions","objections","reliance","admissibility"):
                keys.extend(sid for actor,sid in e[event] if not party or event!="objections"
                            or actor==result["parties"].get(party[1]))
            elif event=="purpose":
                if e["purpose"]:
                    keys.append(e["purpose"])
            elif event:
                keys.extend(e[event])
            else:
                keys.extend(e["sources"])
        if event or numbers or party:
            return list(dict.fromkeys(keys))[:5],"event" if keys else "unknown"
    if re.search(r"\b(why|reason\w*|basis|grounds?)\b",q):
        pool = result["sections"].get("reasoning",[])
        if pool:
            ranked = answer(result,question)
            chosen = [key for key in ranked if key in pool]
            if not chosen and re.fullmatch(r"why did the court make (?:this|that|the) decision\??",q):
                chosen = pool[-3:]
            if not chosen and follow:
                target = min(refs[key]["start"] for key in prior)
                chosen = [key for key in pool if refs[key]["start"]<target][-1:]
            if chosen:
                return chosen[:3],"related"
    if re.search(r"\b(final (?:decision|order|result|outcome)|decided?|outcome|verdict|ruling)\b",q):
        keys = result["sections"].get("decision",[])
        return (keys[-2:], "excerpt") if keys else ([], "unknown")
    if re.search(r"\b(overview|summari[sz]e|case about|simple terms)\b",q):
        return result.get("overview",[])[:5],"excerpt"
    if re.search(r"\b(provisions?|statutes?|sections?|precedents?)\b",q) and not re.search(r"\d",q):
        key = "precedents" if "precedent" in q else "provisions"
        return result["sections"].get(key,[])[:4],"related"
    matches = answer(result,question)
    return matches,"related" if matches else "unknown"


def short_answer(result,keys,basis):
    """Compress only explicit, unambiguous events. Keep uncertain hits as excerpts."""
    if not keys or basis not in ("event","excerpt"):
        return []
    statements = []
    for sid in keys:
        ref = result["sources"][sid]
        text = ref.get("pivot",ref["text"])
        if len(text)>850:
            continue
        brief = simplify(text)
        if basis=="event" and any(sid in e["evaluation"] for e in result["evidence"]):
            brief = re.sub(r"^(?:we|this court)\s+(?=did |admitted |relied |partly relied |rejected |excluded )",
                           "The court ",brief,flags=re.I)
        if brief!=text:
            statements.append({"source":sid,"text":brief})
    return statements
