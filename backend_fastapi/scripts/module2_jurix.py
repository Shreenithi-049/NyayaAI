"""Prepare Law-AI JURIX 2019. Run from backend_fastapi."""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
import unicodedata

LABELS = {"Ratio of the decision":"RATIO","Facts":"FAC","Precedent":"PRECEDENT",
          "Argument":"ARGUMENT","Statute":"STA","Ruling by Lower Court":"RLC",
          "Ruling by Present Court":"RPC"}


def build(root, limit):
    files = sorted((root/"jurix/data/text").glob("*.txt"))
    if len(files) != 50:
        raise ValueError("Expected 50 JURIX judgments")
    rng = random.Random(42)
    rng.shuffle(files)
    seen = set()
    rows = []
    for i,f in enumerate(files):
        split = "train" if i<40 else "dev" if i<45 else "test"
        sentences = []
        for line in f.read_text(encoding="utf8").splitlines():
            text,label = line.split("\t")
            key = " ".join(unicodedata.normalize("NFKC",text).casefold().split())
            if not key or key in seen:
                continue
            seen.add(key)
            sentences.append(dict(group=f.stem,split=split,text=text,role=LABELS[label]))
        if not sentences:
            raise ValueError("Possible duplicate judgment")
        rng.shuffle(sentences)
        rows.extend(sentences[:limit or None])
    for split in ("train","dev","test"):
        print(split,Counter(row["role"] for row in rows if row["split"]==split))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit",type=int,default=0,help="Maximum sentences per judgment, 0 for all")
    args = parser.parse_args()
    root = Path("module2_local")
    rows = build(root,args.limit)
    (root/f"jurix-{args.limit}.jsonl").write_text(
        "".join(json.dumps(row,sort_keys=True)+"\n" for row in rows),encoding="utf8",newline="\n")
