"""Pilot annotations by row in the deterministic full JURIX conversion.
Only explicit singular Section + number mentions. No expert review.
"""
import json
from pathlib import Path

ANNOTATIONS = {
    1:["Section 4"], 4:[], 5:[], 6:[], 7:[], 8:[],
    619:["section 37-A"], 782:["Section 409"], 934:["Section 304-B"],
    1951:["Section 302/307/149/147/148"], 1997:["Section 3"],
    2092:["Section 19"], 2629:["section 29(2)"], 3375:["Section 2(o)"],
    4342:["Section 27"], 5009:["Section 28"], 5058:["Section 117A"],
    5126:["Section 17"], 5336:["Section 46","Section 56"],
    5422:["Section 46","Section 56"], 5534:["Section 34","Section 306","Section 34"],
    5588:["Section 304-B","Section 2"], 5892:["Section 302","Section 376(2)(f)"],
    6355:["Section 56"], 6759:["Section 5A"], 6929:["Section 257"],
    6984:["Section 482"], 7012:["Section 257"], 7064:["Section 11"],
    8329:["section 111 (d)"], 8340:["Section 85A"], 8350:["Section 85A"],
    8832:["section 6"], 8833:[], 8910:["Section 5-A"], 8911:[],
    8930:["Section 299"], 8949:["Section 304, Part II"], 9033:["Section 5-A"],
    9178:["Section 300"],
}


if __name__ == "__main__":
    root = Path("module2_local")
    rows = (root/"jurix-0.jsonl").read_text(encoding="utf8").splitlines()
    with (root/"spans.jsonl").open("w", encoding="utf8",newline="\n") as out:
        for i, mentions in ANNOTATIONS.items():
            row = json.loads(rows[i])
            row["spans"] = []
            end = 0
            for phrase in mentions:
                start = row["text"].index(phrase,end)
                end = start+len(phrase)
                row["spans"].append([start,end,"PROVISION"])
            print(json.dumps(row,sort_keys=True),file=out)
