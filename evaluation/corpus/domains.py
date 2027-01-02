"""Issue-weighted provisional domain selection with evidence anchors."""
from collections import defaultdict, Counter
from functools import lru_cache
import re
from legal_rules import norm


@lru_cache(maxsize=4)
def matcher(phrases):
    return re.compile(r"\b(?:"+"|".join(re.escape(s).replace(r"\ ", r"[\s-]+")
                                          for s in sorted(phrases, key=len, reverse=True))+r")\b", re.I)


def classify(pages, taxonomy):
    nodes = {x["id"]:x for x in taxonomy["nodes"]}
    terms = defaultdict(list)
    for name,node in nodes.items():
        for phrase in node["phrases"]:
            terms[phrase].append(name)
    rx = matcher(tuple(terms))
    hits = defaultdict(list)
    for page in pages:
        text = page.text
        issue = re.search(r"issue[s]? for consideration", text, re.I) if page.number==1 else None
        stop = re.search(r"head\s*notes|held\s*:", text[issue.end():], re.I) if issue else None
        until = issue.end()+min(1200,stop.start() if stop else 700) if issue else 0
        for m in rx.finditer(text):
            if m[0] != page.raw[m.start():m.end()]:
                continue
            term = re.sub(r"[\s-]+"," ",m[0].casefold())
            for name in terms[term]:
                position = "issue" if issue and issue.end()<=m.start()<until else "opening" if page.number==1 else "body"
                hits[name].append((term, position, page, m.start(), m.end()))
    candidates, incidental = [], []
    for name, matches in hits.items():
        node = nodes[name]
        freq = Counter(x[0] for x in matches)
        positions = Counter(x[1] for x in matches)
        npages = len({x[2].number for x in matches})
        support = None
        if node.get("requires"):
            context = matcher(tuple(node["requires"]))
            for _,_,pg,a,b in matches:
                m = context.search(pg.text,max(0,a-400),b+400)
                if m and m[0]==pg.raw[m.start():m.end()]:
                    support = pg.ref(*m.span())
                    break
        # Multiple occurrences and either issue context, breadth or recurring central terminology.
        score = (min(2, positions["issue"])*7 + min(3,positions["opening"])*2 +
                 min(5,npages) + min(4,len(freq))*2 + min(5,len(matches)//3))
        eligible = (len(matches)>=2 and (positions["issue"] or
                    (positions["opening"]>=3 and len(freq)>=2) or
                    (positions["opening"] and npages>=2) or
                    (len(freq)>=2 and npages>=2 and len(matches)>=5) or
                    (len(matches)>=10 and npages>=3)))
        if not eligible or (node.get("requires") and not support):
            incidental.append(name)
            continue
        evidence, used = [], set()
        for term,zone,pg,a,b in sorted(matches,key=lambda m: {"issue":0,"opening":1,"body":2}[m[1]]):
            if len(evidence)>1 and (term,pg.number) in used:
                continue
            used.add((term,pg.number))
            ref = pg.ref(a,b)
            ref.update(zone=zone, passage=pg.raw[max(0,a-70):b+70])
            evidence.append(ref)
            if len(evidence)==3:
                break
        if support:
            evidence.append(support)
        candidates.append(dict(domain=name,parent=node["parent"],score=score,occurrences=len(matches),
                               evidence=evidence,review="pending"))
    candidates.sort(key=lambda x:(-x["score"],x["domain"]))
    kept = [c for c in candidates if c["score"]>=max(9,candidates[0]["score"]*.6)][:4]
    uncertain = not kept or kept[0]["score"]<15 or (len(kept)>1 and kept[0]["score"]-kept[1]["score"]<=2)
    return dict(version=taxonomy["version"],method="issue-weighted phrases",review="pending",
                primary=kept[0]["domain"] if kept else "unknown",
                secondary=[x["domain"] for x in kept[1:]],labels=kept,
                confidence="uncertain" if uncertain else "provisional",
                incidental=sorted(incidental+[x["domain"] for x in candidates[len(kept):]]))
