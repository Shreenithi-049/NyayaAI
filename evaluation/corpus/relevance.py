"""Shared phrase matching. Evidence is provisional and only for review."""
from functools import lru_cache
import re
import unicodedata

OTHER = re.compile(
    r"\b(motor vehicles act|motor accident|mact|fatal accident|land acquisition act|"
    r"acquisition of land|medical negligence|medical treatment|disciplinary proceedings|"
    r"industrial disputes act|service rules|reservation in promotion|pension|"
    r"scheduled caste|divorce|marriage|child custody|dowry|rape|murder|"
    r"offence punishable|criminal appeal|bail application|anticipatory bail|"
    r"prevention of corruption act|narcotic drugs|death sentence|income tax act|"
    r"central excise|customs act|goods and services tax|cenvat credit|"
    r"demolition of structures|preventive detention|caste certificate|"
    r"protection of children from sexual offences act)\b")
BUSINESS = re.compile(
    r"\b(business|commercial|banking|bank|borrower|lender|company|partnership|"
    r"lease rentals|supplier|dealer|developer|enterprise|franchise|"
    r"manufacturer|industrial undertaking|construction company|merchant|"
    r"trade|invoice|purchase order|payment of dues|contractor|tender)\b")
GENERIC = {"compensation", "damages", "contractor", "injunction", "insurance policy",
           "arbitrator", "stock exchange", "ibc", "patents", "specified value",
           "outstanding dues", "central excise", "restraining order", "liquidator"}


def words(text):
    return re.sub(r"[\W_]+", " ", unicodedata.normalize("NFKC", text).casefold()).strip()


@lru_cache(maxsize=32)
def pattern(terms):
    return re.compile(r"\b(?:" + "|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True)) + r")\b")


def patterns(p):
    return {k: pattern(tuple(words(t) for t in rule["terms"])) for k, rule in p["domains"].items()}


def metadata_hits(info, p):
    hits = {}
    fields = {k: words(info[k] or "") for k in ("title", "description", "petitioner", "respondent")}
    for domain, regex in patterns(p).items():
        for field, text in fields.items():
            issue = text.partition("headnotes")[0] if field == "description" else ""
            for term in sorted(set(regex.findall(text))):
                if term == "compensation" and not BUSINESS.search(text):
                    continue
                if term in GENERIC and OTHER.search(text):
                    continue
                label = "description.issue" if term in issue and issue != text else field
                hits.setdefault(domain, []).append([label, term])
    return hits


def weight(hits):
    return sum((10 if field == "description.issue" else 3 if field == "description" else 1)
               * (1 if term in GENERIC else 3)
               for field, term in hits)


def classify(pages, p):
    """Keep bounded page evidence, with frequencies across the full document."""
    signals = {}
    regexes = patterns(p)
    for number, page in enumerate(pages, 1):
        text = words(page)
        for domain, regex in {**regexes, "other": OTHER, "context": BUSINESS}.items():
            for match in regex.finditer(text):
                term = match.group()
                item = signals.setdefault(domain, {}).setdefault(term, {
                    "count": 0, "page": number,
                    "normalized_passage": text[max(0, match.start()-110):match.end()+130]})
                item["count"] += 1
    scores = {d: sum(min(x["count"], 4) * (1 if t in GENERIC else 2)
                     for t, x in signals.get(d, {}).items()) for d in regexes}
    other = sum(x["count"] for x in signals.get("other", {}).values())
    context = sum(x["count"] for x in signals.get("context", {}).values())
    # An isolated list of authorities is weak evidence, especially in long opinions.
    strong = {d for d, score in scores.items() if score >= 4 and
              any(t not in GENERIC and x["count"] >= 2 for t, x in signals[d].items())
              and d not in ("injunction", "damages")}
    # References to international commercial arbitration alone do not establish
    # a commercial courts procedure issue.
    if not set(signals.get("procedure", {})) - {"commercial arbitration"}:
        strong.discard("procedure")
    labels = []
    for d, score in scores.items():
        if not score:
            continue
        if d in ("injunction", "damages"):
            if d == "damages" and not set(signals[d]) - {"compensation"}:
                continue
            if score >= 3 and (strong or (context >= 4 and not other and
                                          set(signals[d]) - GENERIC)):
                labels.append(d)
        elif d in strong:
            labels.append(d)
    labels.sort(key=lambda d: (-scores[d], d))
    if labels:
        # Suppress marginal secondary matches in long, citation-heavy judgments.
        labels = [d for d in labels if scores[d] * 4 >= scores[labels[0]]]
    cheque = signals.get("recovery", {})
    cheque_issue = ("negotiable instruments act" in cheque and
                    any("cheque" in term for term in cheque))
    if labels and (strong or not other) and (other < 3 or max(scores.values()) > other * 2 or cheque_issue):
        outcome, reason = "provisional", "repeated domain evidence, requires merits review"
    elif other >= 2 and not strong and not any(
            set(signals.get(d, {})) - GENERIC for d in regexes if d not in ("damages", "injunction")):
        outcome, reason = "rejected", "out-of-scope signals dominate, no specific commercial issue found"
        labels = []
    else:
        outcome, reason = "uncertain", "weak, mixed or absent commercial evidence"
    return dict(outcome=outcome, reason=reason, domains=labels, scores=scores, evidence=signals)
