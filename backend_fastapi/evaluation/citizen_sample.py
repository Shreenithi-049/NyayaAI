"""Reproduce the English NER subset and score rendered OCR fixtures."""
from collections import Counter, defaultdict
import hashlib
import json
from itertools import islice
from pathlib import Path

from app.services.module2_cpu import _pass
from evaluation.citizen import evaluate


def error_rate(reference, actual):
    previous = list(range(len(actual)+1))
    for i, a in enumerate(reference, 1):
        current = [i]
        for j, b in enumerate(actual, 1):
            current.append(min(current[-1]+1, previous[j]+1, previous[j-1]+(a != b)))
        previous = current
    return previous[-1]/len(reference)


def sample():
    data = Path("module2_local/ner.jsonl")
    model = data.parent/"opennyai-760ae7d1"/"ner"
    if hashlib.sha256(data.read_bytes()).hexdigest() != json.loads((model/"metrics.json").read_text())["version"]:
        raise ValueError("Unexpected dataset digest")
    with data.open(encoding="utf8") as stream:
        rows = list(islice((r for r in map(json.loads, stream) if r["split"] == "test"), 100))
    outputs = {i: {} for i in range(len(rows))}
    _pass(model, [(i, row["text"]) for i,row in enumerate(rows)], outputs, True, None)
    errors = defaultdict(Counter)
    for i, row in enumerate(rows):
        gold = {(a,b,label) for a,b,label in row["spans"]}
        pred = {(e["start"],e["end"],e["entity_group"]) for e in outputs[i]["entities"]}
        for a,b,label in gold - pred:
            counts = errors[label]
            counts["missed"] += 1
            if any(x == a and y == b for x,y,_ in pred):
                counts["wrong_label_same_span"] += 1
            elif any(x < b and y > a for x,y,_ in pred):
                counts["overlapping_boundary"] += 1
            else:
                counts["no_overlap"] += 1
        for a,b,label in pred - gold:
            errors[label]["extra"] += 1
    Path("../docs/citizen-ner-errors.json").write_text(json.dumps(errors, indent=2), encoding="utf8")
    return evaluate([dict(language="en", reviewed=True,
                          gold=[[label,a,b] for a,b,label in row["spans"]],
                          predicted=[[e["entity_group"], e["start"], e["end"]]
                                     for e in outputs[i]["entities"]]) for i,row in enumerate(rows)])


if __name__ == "__main__":
    print(json.dumps(sample(), indent=2))
    fixtures = json.loads(Path("../docs/citizen-ocr-sample.json").read_text(encoding="utf8"))
    for lang, row in fixtures.items():
        a,b = row["original"],row["recovered"]
        print(lang, "CER", error_rate(a,b), "WER", error_rate(a.split(),b.split()))
