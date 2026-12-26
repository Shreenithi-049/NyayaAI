"""Conservative passage selection independent of retrieval rank."""
import re
from app.services.query_intelligence import normalize, words, references

# Search aliases only. No equivalence between repealed and successor legislation.
ALIASES = {
    "ipc": "Indian Penal Code", "bns": "Bharatiya Nyaya Sanhita",
    "crpc": "Code of Criminal Procedure", "bnss": "Bharatiya Nagarik Suraksha Sanhita",
    "cpc": "Code of Civil Procedure", "ibc": "Insolvency and Bankruptcy Code",
    "ni act": "Negotiable Instruments Act", "it act": "Information Technology Act",
    "arbitration act": "Arbitration and Conciliation Act",
    "contract act": "Indian Contract Act", "sarfaesi": "Securitisation and Reconstruction of Financial Assets and Enforcement of Security Interest Act",
    "iea": "Indian Evidence Act", "bsa": "Bharatiya Sakshya Adhiniyam",
}
ALIASES.update({
    "transfer of property act":"Transfer of Property Act",
    "tpa":"Transfer of Property Act",
    "commercial courts act":"Commercial Courts Act",
    "arbitration and conciliation act":"Arbitration and Conciliation Act",
    "भारतीय दंड संहिता":"Indian Penal Code", "இந்திய தண்டனைச் சட்டம்":"Indian Penal Code",
    "भारतीय संविदा अधिनियम":"Indian Contract Act", "இந்திய ஒப்பந்தச் சட்டம்":"Indian Contract Act",
    "भारतीय न्याय संहिता":"Bharatiya Nyaya Sanhita", "भारतीय नागरिक सुरक्षा संहिता":"Bharatiya Nagarik Suraksha Sanhita",
    "सिविल प्रक्रिया संहिता":"Code of Civil Procedure", "உரிமையியல் நடைமுறைச் சட்டம்":"Code of Civil Procedure",
})


def provisions(value):
    text = normalize(value)
    found = set(references(text))
    number_pattern = r"(?:\d+[a-z]*|[ivxlcdm]+)\b(?:\(\w+\))*"
    sequence = rf"{number_pattern}(?:(?:,\s*|\s+and\s+){number_pattern})*"
    for match in re.finditer(rf"\b(sections?|orders?|rules?|articles?|clauses?)\s+({sequence})", text):
        kind = match[1].rstrip("s")
        for number in re.split(r",\s*|\s+and\s+",match[2]):
            if number.isdigit() and len(number)==4 and int(number)>=1800 and "," in match[2]:
                continue
            found.add((kind,number))
    return found


GENERIC = set("show find explain decisions judgment judgments supreme high cases precedent precedents whether indian india act code section article under applicable provision relevant please regarding related interpretation judicial legal from this that held court".split())
HOLD = re.compile(r"^(?:we|i|this court) (?:therefore |accordingly )?(?:hold|conclude|find|holds|concludes|finds) that (.+)$", re.I)
REPORTED = re.compile(r"\b(?:counsel|submitted|argued|contended|learned advocate|quoted|dissent|overruled|distinguished|earlier decision)\b", re.I)

def acts(text):
    original = str(text)
    text = normalize(text).replace(".", "").replace("&", "and")
    found = {title for alias,title in ALIASES.items()
             if any(re.search(r"(?<!\w)"+re.escape(v)+r"(?!\w)", text)
                    for v in (alias, title.lower()))}
    for m in re.finditer(r"\b([A-Z][a-z]+(?: (?:[A-Z][a-z]+|of|and|the)){0,7} Act)\b", original):
        if not any(m[1] in v or v in m[1] for v in found):
            found.add(m[1])
    return found

def identities(text):
    return sorted(acts(text)) + [f"{kind.title()} {num.upper()}" for kind,num in sorted(provisions(text))]

def propositions(text):
    return list(dict.fromkeys(p.strip() for p in re.split(r"[;\n।]+|(?<=[?!])\s+|(?<=\.)\s+(?=[A-Z])", text) if p.strip()))

def passage(query, text, *, full=False):
    wanted = provisions(query)
    laws = acts(query)
    terms = words(query) - GENERIC - {w for law in laws for w in words(law)}
    terms -= {num for _,num in wanted}
    terms -= {k for k in ALIASES if ALIASES[k] in laws}
    if wanted and not laws and any(kind != "article" for kind,_ in wanted):
        return None
    best, weight = None, -1
    if not text:
        return None
    previous = ""
    for raw in re.split(r"\n\s*\n|\n(?=\s*\d+[.)]\s)",text):
        reporting = bool(re.search(r"(?:as follows|quoted|observed|held|submitted|reads|stated)\s*[:–-]?\s*$", previous, re.I))
        previous = raw
        raw = raw.strip()
        number = re.match(r"^(?:¶\s*)?(\d{1,4})[.)]\s+",raw)
        for sentence in re.split(r"(?<=[.!?।])\s+(?=[A-Z\u0900-\u097f\u0b80-\u0bff])",raw):
            if not sentence or len(sentence)>2400:
                continue
            plain = re.sub(r"^(?:¶\s*)?\d{1,4}[.)]\s+","",sentence)
            if wanted and not wanted.issubset(provisions(plain)):
                continue
            if laws and (not laws.issubset(acts(plain)) or (wanted and acts(plain) != laws)):
                continue
            overlap = terms & words(plain)
            if not (wanted or laws) and (not terms or len(overlap)<min(2,len(terms)) or len(overlap)*2<len(terms)):
                continue
            if (wanted or laws) and terms and not overlap and len(terms)>1:
                continue
            relation = "related"
            match = HOLD.fullmatch(normalize(plain).rstrip("."))
            if full and number and match and not reporting and not REPORTED.search(raw) and not re.search('[“”"]',raw):
                assertion = match[1]
                target = normalize(query).strip(" .")
                if assertion == target:
                    relation = "supporting"
                elif assertion == "it is not the case that "+target:
                    relation = "limiting"
            score = (10000 if relation!="related" else 0) + len(overlap)
            if score > weight:
                weight = score
                best = dict(number=int(number[1]) if number else None, text=sentence,
                            relationship=relation, terms=sorted(overlap), offset=text.find(sentence))
    return best

def disposition(text):
    # Require an operative clause in the closing part, never a reported prayer.
    tail = (text or "").strip()[-4000:]
    lines = re.split(r"(?<=[.!?।])\s+|\n+",tail)
    for line in reversed(lines[-8:]):
        if REPORTED.search(line) or re.search(r"\b(?:below|earlier|previously|sought|prayed|would|should|may|was|were|trial court)\b",line,re.I):
            continue
        if re.search(r"^(?:\d+[.)]\s*)?(?:(?:accordingly|therefore|consequently|hence|in the result)[, ]+)?(?:the |this |present )*(?:appeals?|suit|petition|application|(?:interim |conditional )?relief|bail|order|conviction|matter|claim|award|proceedings)\s+(?:is |are |hereby |stands |partly |partially |thus )*(?:allowed|dismissed|granted|withdrawn|refused|denied|rejected|set aside|remanded|quashed|upheld|decreed|disposed of)\b",line.strip(),re.I):
            return line.strip()
    return ""
