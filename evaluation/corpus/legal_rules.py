"""Deterministic English pilot rules. All offsets refer to untouched A2.5 page text."""
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import datetime
from functools import lru_cache
import re
import unicodedata

from common import digest

DATE = r"(?:\d{1,2}(?:st|nd|rd|th)?[ \t]+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?),?[ \t]+\d{4}|\d{1,2}[-./]\d{1,2}[-./]\d{4})"
CASE = r"(?:Civil|Criminal|Transfer|Review|Writ|Special Leave|Contempt|Arbitration|Miscellaneous|Curative|Original|Election)(?:\s+(?:Appeals?|Petitions?|Applications?|Suit|Case|Reference|Civil|Criminal|Special Leave)){1,3}(?:\s*\((?:C|Civil|Crl\.?|Criminal)\))?\s+Nos?(?:\(s\))?\.?\s*[\d,/-]+(?:\s*(?:to|&|-)\s*\d+)?(?:\s+of\s+\d{4})?"
REPORT = (r"\b(?:19|20)\d{2}\s*INSC\s*\d+\b|"
          r"[\[(]?(?:18|19|20)\d{2}[\])]?\s+(?:(?:Supp\.?\s*)?\(?\d+\)?\s+)?"
          r"(?:S\.?\s*C\.?\s*[CR]\.?|SCC\s+OnLine\s+(?:SC|[A-Za-z]+)|All\s+ER|CriLJ|LLJ)"
          r"(?:\s*\((?:Cri|Civ|L&S)\))?\s+\d+\b|"
          r"\bA\.?I\.?R\.?\s+(?:19|20)\d\d\s+(?:S\.?C\.?|[A-Za-z]{2,12})\s+\d+")
CASE = CASE.replace("Civil|Criminal|Transfer", "Petition for Special Leave to|Civil|Criminal|Transfer")
NAME = r"(?:M/s\.?[ \t]+)?[A-Z][\w.’'\-]*(?:[ \t]+(?:[A-Z][\w.’'\-]*|of|and|&|the)){0,6}"
VERSUS = re.compile(rf"\b{NAME}[ \t]+(?:v\.|vs\.?|versus)[ \t]+{NAME}")
ORG = re.compile(r"\b(?:Ltd\.?|Limited|Corporation|University|Bank|Company|Board|Authority|Society|Trust|LLP|Industries|Agency)\b", re.I)
GOV = re.compile(r"^(?:Union of India|State of |Government of |Ministry of |Union Territory|Govt\.|Central Government)", re.I)
ABBR = {"ipc":"Indian Penal Code", "bns":"Bharatiya Nyaya Sanhita",
        "crpc":"Code of Criminal Procedure", "bnss":"Bharatiya Nagarik Suraksha Sanhita",
        "bsa":"Bharatiya Sakshya Adhiniyam", "cpc":"Code of Civil Procedure",
        "ibc":"Insolvency and Bankruptcy Code", "iea":"Indian Evidence Act"}
ACT = re.compile(
    r"\b(?:(?i:Constitution of India|Indian Penal Code|Code of (?:Civil|Criminal) Procedure|"
    r"Bharatiya (?:Nagarik Suraksha Sanhita|Nyaya Sanhita|Sakshya Adhiniyam)|"
    r"Indian Evidence Act|Indian Contract Act|Arbitration and Conciliation Act|"
    r"Insolvency and Bankruptcy Code|Negotiable Instruments Act|Commercial Courts Act|"
    r"Consumer Protection Act|Motor Vehicles Act|Hindu Marriage Act|Right to Information Act|"
    r"Specific Relief Act|Transfer of Property Act|Companies Act|Limitation Act)|"
    r"(?:[A-Z][\w-]+(?:\s+(?:of|the|and|for|to|&|\([A-Za-z-]+\)|[A-Z][\w-]+)){0,7}\s+"
    r"(?:Act|Rules|Ordinance|Regulations|Code)))(?:,?\s+(?:18|19|20)\d{2})?\b|"
    r"\b(?:I\.?P\.?C|Cr\.?\s*P\.?C|C\.?P\.?C|BNS[S]?|BSA|IEA|IBC)\b")
PROVISION = re.compile(
    r"\b(?:Sections?|Sec\.|s\.|ss\.|Articles?|Art\.|Rules?|Regulations?|Orders?|Schedules?|Ordinance|Notifications?)"
    r"\s*(?:No\.?\s*)?(?:\d+[A-Z]?(?:[-/]\w+)*(?:\s*\([\w-]{1,6}\))*|(?<=\s)(?-i:[IVXLCDM]+)\b)"
    r"(?:(?:,\s*|\s+(?:and|to|&)\s+)\d{1,3}[A-Z]?\b(?:\(\w+\))?){0,5}"
    r"|\b(?:First|Second|Third|Fourth|Fifth|Sixth|Seventh|Eighth|Ninth|Tenth|Eleventh|Twelfth) Schedule\b", re.I)
PATTERNS = {
    "court": re.compile(r"\b(?:Supreme Court of India|Supreme Court|[A-Z][a-z]+ High Court|High Court of [A-Z][a-z]+|High Court)\b"),
    "tribunal": re.compile(r"\b(?:National Company Law (?:Appellate )?Tribunal|National Green Tribunal|Central Administrative Tribunal|Motor Accidents? Claims Tribunal|NCLAT|NCLT|DRT|ITAT)\b"),
    "government_body": re.compile(r"\b(?:Union of India|Central Government|Government of India|State of [A-Z][a-z]+(?: Pradesh| Nadu| Bengal)?|Ministry of [A-Z][a-z]+(?: [A-Z][a-z]+){0,2})\b"),
    "case_identifier": re.compile(CASE, re.I),
    "date": re.compile(rf"\b{DATE}\b", re.I),
    "money": re.compile(r"(?:₹|Rs\.?|INR)\s*[\d,]+(?:\.\d+)?(?:\s*(?:lakhs?|crores?|million))?(?:/-)?", re.I),
    "location": re.compile(r"\b(?:New Delhi|Mumbai|Chennai|Kolkata|Bengaluru|Hyderabad|Maharashtra|Tamil Nadu|Uttar Pradesh|West Bengal|Karnataka|Kerala|Gujarat|Rajasthan|Odisha|Madhya Pradesh)\b"),
    "organisation": re.compile(r"\b[A-Z][\w.-]+(?:[ \t]+[A-Z][\w.-]+){0,4}[ \t]+(?:Limited|Ltd\.|Corporation|LLP)\b"),
}
COUNSEL = re.compile(rf"\b(?:Mr\.|Ms\.|Mrs\.|Shri|Dr\.)\s+({NAME})(?=,\s*(?i:(?:learned\s+)?(?:senior |sr\.? )?(?:advocate|counsel|adv\.)))")
PERSON = re.compile(rf"\b(?:Mr\.|Ms\.|Mrs\.|Shri|Dr\.)[ \t]+({NAME})")
JUDGE = re.compile(rf"\bJustice[ \t]+({NAME})")
AUTHOR = re.compile(rf"(?im:^[ \t]*(?:judgment (?:delivered |authored )?by|author(?:ed by)?\s*:)[ \t]*(?:justice )?)({NAME})")
REP = re.compile(rf"\b(?:Mr\.|Ms\.|Shri|Dr\.)[ \t]+({NAME}),\s*(?i:(?:learned )?(?:senior )?(?:counsel|advocate) for (?:the )?(appellant|petitioner|respondent|defendant))\b")


def tidy(s):
    return " ".join(unicodedata.normalize("NFC", s).split())


def norm(s):
    return tidy(s).casefold()


def code(s):
    return "".join(ch for ch in norm(s) if ch.isalnum())


def date_value(s):
    s = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", tidy(s), flags=re.I).replace(",", "")
    for fmt in ("%d %B %Y", "%d %b %Y", "%d-%m-%Y", "%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def canonical(field, value):
    if not value:
        return None
    if field in ("date", "decision_date"):
        return date_value(value) or norm(value)
    if field in ("neutral_citation", "reported_citation", "citation", "case_identifier", "case_number", "cnr"):
        return code(value)
    return norm(re.sub(r"\b(?:versus|vs\.?)\s+", "v. ", value, flags=re.I))


class Page:
    def __init__(self, doc, number, text, excluded=()):
        self.doc, self.number, self.raw = doc, number, text
        self.starts = [0] + [m.end() for m in re.finditer(r"\r\n?|\n", text)]
        chars = list(text)
        for line in excluded:
            start = self.starts[line-1]
            end = self.starts[line] if line < len(self.starts) else len(text)
            chars[start:end] = "\n" * (end-start)
        self.text = "".join(chars)
        self.excluded = set(excluded)

    def ref(self, a, b):
        first, last = bisect_right(self.starts, a), bisect_right(self.starts, b-1)
        if not 0 <= a < b <= len(self.raw) or any(n in self.excluded for n in range(first, last+1)):
            raise ValueError("invalid page evidence")
        return dict(page=self.number, lines=[first, last], start=a, end=b, surface=self.raw[a:b])


def source_pages(record):
    """Ignore only corroborated A2.5 reporter margins. Keep dubious flags visible."""
    flagged = defaultdict(set)
    for unit in record["paragraphs"]:
        if unit["method"] == "running_header":
            for i, lo, hi in unit["refs"]:
                flagged[i].update(range(lo, hi+1))
    pages, warnings = [], []
    for pg in record["pages"]:
        n = pg["page"]
        skip = flagged[n]
        if skip and (not pg.get("printed_folio") or skip != set(range(1, pg["header_lines"]+1))):
            warnings.append(f"ambiguous_margin:{n}")
            skip = set()
        pages.append(Page(record["document_id"], n, pg["text"], skip))
    return pages, warnings


def caption(text):
    return re.search(r"(?im)^[ \t]*[\[(](?:19|20)\d{2}[\])][ \t]+\d+[ \t]+S\.?C\.?R\.?[ \t]+\d+[^\n]*",text[:250])


def metadata(page, source, record):
    text = page.raw
    lead = text[:1200]
    found = {}
    def add(field, span):
        start, end = span
        while start < end and text[start].isspace():
            start += 1
        while end > start and text[end-1].isspace():
            end -= 1
        if start < end:
            ref = page.ref(start, end)
            found[field] = dict(value=canonical(field, ref["surface"]), evidence=ref)
    line = caption(lead)
    if line:
        for m in re.compile(REPORT,re.I).finditer(lead,line.start(),line.end()):
            add("neutral_citation" if "insc" in code(m[0]) else "reported_citation", m.span())
    case = re.search(CASE, lead[:650], re.I)
    if case:
        add("case_number", case.span())
        typ = re.match(r".*?(?=\s+No)", case[0], re.I | re.S)
        if typ:
            add("case_type", (case.start(), case.start()+typ.end()))
    # Only the decision date inside the reporter caption, immediately before the bench.
    date = re.search(rf"(?m)^[ \t]*({DATE})[ \t]*\r?\n\s*(?=\[)", lead[:800], re.I)
    if date:
        add("decision_date", date.span(1))
        bench = re.match(r"\[([^\]]{2,500})\]", lead[date.end():])
        if bench:
            add("bench", (date.end()+1, date.end()+bench.end()-1))
    if case and ("neutral_citation" in found or "reported_citation" in found):
        a, b = line.end(), case.start()
        marker = re.match(r"\s*Case Details\s*",lead[a:b],re.I)
        if marker:
            a += marker.end()
        title = lead[a:b].rstrip(" \r\n\t(")
        if 0 < len(title) < 440 and re.search(r"\s(?:v\.|vs\.?|versus)\s", title, re.I):
            add("case_title", (a, a+len(title)))
    for field, expression in [
            ("reportable", r"(?im)^\s*((?:non[- ]|not )?reportable)\s*$"),
            ("court", r"(?im)^[ \t]*(Supreme Court of India)[ \t]*$"),
            ("subtype", r"(?im)^[ \t]*(J *U *D *G *E? *M *E *N *T|O *R *D *E *R)[ \t]*$")]:
        match = re.search(expression, lead)
        if match:
            add(field, match.span(1 if match.lastindex else 0))
    for role in ("appellant", "respondent", "petitioner", "defendant"):
        m = re.search(r"(?im)^([^\n]{2,100}?)\s*\.{2,}\s*"+role+r"s?\b", lead[:650])
        if m:
            add(role, m.span(1))
    if "bench" in found:
        bench = found["bench"]["evidence"]
        names = []
        for m in re.finditer(r"(?:^|,\s*|\s+and\s+)([^,]+?)(?=\s+and\s+|,|$)", bench["surface"]):
            name = m[1].strip(" *\t\n")
            if not name or code(name) in ("j","jj","cji","cj","and","chiefjusticeofindia"):
                continue
            names.append(name)
        if names:
            found["judges"] = dict(value=", ".join(map(norm, names)), evidence=bench)
    fields = {"case_title":"title","court":"court","decision_date":"decision_date",
              "case_number":None,"case_type":None,"cnr":"cnr","petitioner":"petitioner",
              "respondent":"respondent","appellant":None,"defendant":None,"judges":"judge",
              "bench":None,"reportable":None,"neutral_citation":"nc_display",
              "reported_citation":"citation","language":None,"subtype":None}
    values, conflicts, unresolved, partial = {}, [], [], []
    for field, key in fields.items():
        value = source.get(key) if key else None
        if field == "neutral_citation" and not value and re.fullmatch(r"\d{4}\s*INSC\s*\d+", str(source.get("case_id")), re.I):
            value = source["case_id"]
        if field == "language" and "/english/" in record["source_url"]:
            value = "English"
        sv = canonical(field, str(value)) if value else None
        tv = found.get(field, {}).get("value")
        if field == "subtype" and tv:
            tv = code(tv)
        if field=="judges" and sv and tv and {code(n) for n in sv.split(",")} < {code(n) for n in tv.split(",")}:
            partial.append(field)
            values[field]=tv
        elif sv and tv and code(sv) != code(tv):
            conflicts.append(field)
            values[field] = None
        else:
            values[field] = tv or sv
            if not values[field]:
                unresolved.append(field)
    return dict(source=source, extracted=found, normalized=values, conflicts=conflicts,
                missing=unresolved, partial_source=partial, language_basis="source URL only", review="pending")


def mention(page, kind, start, end, method="context_regex", **attrs):
    ref = page.ref(start, end)
    uid = digest(f"{page.doc}|{page.number}|{start}|{end}|{kind}")
    return dict(id=uid, document_id=page.doc, type=kind, normalized=canonical(kind, ref["surface"]),
                evidence=ref, method=method, confidence="candidate", review="pending", **attrs)


def actors(page, meta):
    if page.number != 1:
        return
    fields = meta["extracted"]
    for field, kind in (("case_number","case_identifier"),("court","court"),("bench","judge")):
        if field not in fields:
            continue
        ref = fields[field]["evidence"]
        if field == "bench":
            for name in fields.get("judges", {}).get("value","").split(", "):
                if len(name) < 3:
                    continue
                match = re.search(re.escape(name).replace(r"\ ",r"\s+"), ref["surface"], re.I)
                if match:
                    item=mention(page, kind, ref["start"]+match.start(), ref["start"]+match.end(), "bench")
                    note=re.search(r"(?im)^[ \t]*\*\s*Author\b",page.raw)
                    if note and re.match(r",?\*",ref["surface"][match.end():]):
                        item.update(method="bench_author_note",context=page.ref(*note.span()))
                    yield item
        else:
            yield mention(page, kind, ref["start"], ref["end"], "caption")
    if "case_title" in fields:
        ref = fields["case_title"]["evidence"]
        sep = re.search(r"\s+(?:v\.|vs\.?|versus)\s+", ref["surface"], re.I)
        for a,b in [(ref["start"],ref["start"]+sep.start()),(ref["start"]+sep.end(),ref["end"])]:
            surface = page.raw[a:b]
            role = next((r for r in ("petitioner","respondent","appellant","defendant")
                         if code(surface) == code(meta["normalized"].get(r) or "")), None)
            yield mention(page,"party",a,b,"caption",role=role)
            if GOV.search(surface) or ORG.search(surface):
                yield mention(page,"government_body" if GOV.search(surface) else "organisation",a,b,"caption")


def statutes(page):
    text = page.text
    acts = []
    for m in ACT.finditer(text):
        if not page.raw[m.start():m.end()] == m[0]:
            continue
        name = m[0]
        prefix=re.match(r"(?:(?:List of Acts|Headnotes|As|Under|The|See|Held)\s+)+",name)
        start=m.start()+(prefix.end() if prefix else 0)
        name=text[start:m.end()]
        if re.match(r"^(?:(?:This|Said|That|Learned|Hon.ble|State) )?(?:Act|Rules|Code|Ordinance)\b",name):
            continue
        alias = ABBR.get(code(name))
        if alias and not re.search(r"(?i)(section|order|rule|article|under|of the|of|s\.)[^.;\n]{0,52}$", text[max(0,m.start()-75):m.start()]):
            alias = None
        r = mention(page,"statute",start,m.end(), expansion=alias)
        r["resolved"] = bool(alias) or (code(name) not in ABBR and not re.match(r"^[A-Z]{2,6}\s+(Act|Code)\b",name))
        acts.append(r)
        yield r
    provisions = list(PROVISION.finditer(text))
    for i,m in enumerate(provisions):
        if m[0] != page.raw[m.start():m.end()]:
            continue
        target = None
        for act in acts:
            start = act["evidence"]["start"]
            if start < m.end() or start-m.end()>90:
                continue
            gap = text[m.end():start]
            gap = PROVISION.sub("",gap)
            if re.fullmatch(r"\s*(?:(?:of|under|the|and|read with|r/w|,|&|\.)\s*)*",gap,re.I):
                if act["resolved"]:
                    target = act["id"]
            break
        yield mention(page,"provision",*m.span(), statute=target, resolved=bool(target))


def citations(page, meta, registry, seen):
    for pattern,kind in ((re.compile(REPORT,re.I),"citation"),(VERSUS,"precedent")):
        for m in pattern.finditer(page.text):
            if m[0] != page.raw[m.start():m.end()]:
                continue
            title = meta["extracted"].get("case_title",{}).get("evidence")
            if kind == "precedent" and page.number == 1 and title and m.start()<title["end"]:
                continue
            r = mention(page, kind, *m.span(), "report_pattern" if kind=="citation" else "case_name")
            normkey = r["normalized"]
            targets = registry.get(normkey, set()) if kind=="citation" else set()
            own = page.number == 1 and kind=="citation" and any(
                v["evidence"]["start"]==m.start() for k,v in meta["extracted"].items()
                if k in ("neutral_citation","reported_citation"))
            if page.doc in targets:
                own = True
            if kind=="precedent":
                sides=re.split(r"\s+(?:v\.|vs\.?|versus)\s+",m[0],flags=re.I)
                if len(sides)!=2 or len(code(sides[1]))<2:
                    continue
                if any(code(sides[0]) in code(x) and code(sides[1]) in code(x)
                       for x in [meta.get("source",{}).get("title") or ""]):
                    continue
            quoted = page.text[max(0,m.start()-1):m.start()] in ("“",'"',"'")
            status = ("current" if own else "quoted_name" if quoted and kind=="precedent"
                      else "cited_name" if kind=="precedent" else "local" if len(targets)==1 else "unresolved")
            r.update(role=status, target=next(iter(targets)) if status=="local" else None,
                     duplicate_of=seen.get((kind,normkey)))
            seen.setdefault((kind,normkey),r["id"])
            yield r


def entities(pages, meta, registry):
    items, seen = {}, {}
    for pg in pages:
        for r in actors(pg,meta):
            items[r["id"]] = r
        for m in AUTHOR.finditer(pg.text):
            r = mention(pg,"judge",*m.span(1),"explicit_byline")
            r["context"] = pg.ref(*m.span())
            items[r["id"]] = r
        for m in REP.finditer(pg.text):
            r = mention(pg,"advocate",*m.span(1),"explicit_counsel",role=m[2].casefold())
            r["context"] = pg.ref(*m.span())
            items[r["id"]] = r
        for name,pattern in list(PATTERNS.items()) + [("person",PERSON),("advocate",COUNSEL),("judge",JUDGE)]:
            for match in pattern.finditer(pg.text):
                a,b = match.span(1 if pattern in (PERSON,COUNSEL,JUDGE) else 0)
                if pg.raw[a:b] == pg.text[a:b]:
                    r = mention(pg,name,a,b)
                    items.setdefault(r["id"], r)
        for r in statutes(pg):
            items[r["id"]] = r
        for r in citations(pg,meta,registry,seen):
            items[r["id"]] = r
    return list(items.values())
