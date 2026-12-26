"""Offline scoring for independently reviewed, fixed-corpus records."""
import json
import sys
from math import log2
from statistics import mean
from collections import defaultdict


def evaluate(records):
    values = defaultdict(list)
    counts = defaultdict(lambda: [0, 0, 0])
    groups = defaultdict(dict)
    for row in records:
        if row.get("reviewed") is not True:
            raise ValueError("Independent review required")
        lang = row["language"]
        if "ranked" in row:
            ranked = row["ranked"][:10]
            relevant = set(row["relevant"])
            seen = set()
            hits = []
            for key in ranked:
                hits.append(int(key in relevant and key not in seen))
                seen.add(key)
            values[lang + ".P5"].append(sum(hits[:5])/5)
            values[lang + ".duplicates10"].append(1-len(seen)/max(1,len(ranked)) if ranked else 0)
            if relevant:
                values[lang + ".R10"].append(sum(hits)/len(relevant))
                values[lang + ".MRR10"].append(1/(hits.index(1)+1) if any(hits) else 0)
                ideal = sum(1/log2(i+2) for i in range(min(10,len(relevant))))
                values[lang + ".nDCG10"].append(sum(h/log2(i+2) for i,h in enumerate(hits))/ideal)
            if "exact" in row:
                values[lang + ".top1"].append(int(ranked[:1] == [row["exact"]]))
            if "group" in row:
                groups[row["group"]][lang] = seen
        if "gold" in row:
            gold, pred = (set(map(tuple, row[key])) for key in ("gold", "predicted"))
            for entity in gold | pred:
                for label in (entity[0], "micro"):
                    c = counts[lang + "." + label]
                    c[0] += entity in gold and entity in pred
                    c[1] += entity in pred
                    c[2] += entity in gold
        for key, flag in row.get("checks", {}).items():
            if type(flag) is not bool:
                raise ValueError("Use boolean checks")
            values[lang + "." + key].append(int(flag))
    for variants in groups.values():
        for a, left in variants.items():
            for b, right in variants.items():
                if a < b and left | right:
                    values[a+"-"+b+".Jaccard10"].append(len(left & right)/len(left | right))
    result = {k: dict(n=len(v), mean=mean(v)) for k,v in values.items()}
    for key,(tp,p,g) in counts.items():
        result[key] = dict(predicted=p, gold=g, precision=tp/p if p else None,
                           recall=tp/g if g else None, f1=2*tp/(p+g))
    return result


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf8") as source:
        print(json.dumps(evaluate(json.load(source)), indent=2))
