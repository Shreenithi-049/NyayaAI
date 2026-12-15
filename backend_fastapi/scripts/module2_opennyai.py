"""Convert pinned OpenNyAI exports without extracting arbitrary archive paths."""
import argparse
import hashlib
import json
import re
import unicodedata
import zipfile
from collections import Counter
from pathlib import Path

DATASETS = {
    "ner": ("InLegalNER", "2e32a46e6714424979db8677b39dbc0aa7e308e7"),
    "roles": ("InRhetoricalRoles", "fc6664bae469e6c47acf253704622d593dc7465e"),
}
SPLITS = ("test", "dev", "train")


def filename(task, split):
    return "NER_"+split.upper()+".zip" if task=="ner" else split+".json"


def download(root, token):
    from huggingface_hub import snapshot_download
    for task,(repo,revision) in DATASETS.items():
        snapshot_download("opennyaiorg/"+repo, repo_type="dataset", revision=revision,
                          token=token, allow_patterns=[filename(task,s) for s in SPLITS],
                          local_dir=root/repo, max_workers=1)


def records(path):
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as archive:
            for name in sorted(archive.namelist()):
                if re.fullmatch(r"NER_[A-Z]+_(JUDGEMENT|PREAMBLE)\.json", name):
                    yield from json.loads(archive.read(name))
    else:
        yield from json.loads(path.read_bytes())


def digest(text):
    normalized = " ".join(unicodedata.normalize("NFKC",text).casefold().split())
    return hashlib.sha256(normalized.encode()).hexdigest()


def convert(root,task):
    repo,revision = DATASETS[task]
    groups, seen, report = {}, set(), {}
    dest = root/(task+".jsonl")
    with dest.open("w",encoding="utf8",newline="\n") as out:
        for split in SPLITS:
            stats,labels,domains = Counter(),Counter(),Counter()
            path = root/repo/filename(task,split)
            for record in records(path):
                stats["input"] += 1
                text = record["data"]["text"]
                meta = record["meta"]
                if task=="ner":
                    group = re.search(r"/doc/(\d+)",meta["source"])[1]
                    domains[meta["source"].split("_")[0]] += 1
                else:
                    group = digest(text)
                    domains[meta["group"]] += 1
                if groups.setdefault(group,split)!=split:
                    stats["earlier_partition"] += 1
                    continue
                if len(record["annotations"])!=1:
                    stats["ambiguous"] += 1
                    continue
                annotations = [v["value"] for v in record["annotations"][0]["result"]]
                spans = []
                last = 0
                for v in sorted(annotations,key=lambda x:x["start"]):
                    a,b = v["start"],v["end"]
                    if (not last<=a<b<=len(text) or text[a:b]!=v["text"]
                            or len(v["labels"])!=1):
                        stats["invalid_document"] += 1
                        break
                    spans.append([a,b,v["labels"][0]])
                    last = b
                else:
                    examples = ([dict(text=text,spans=spans)] if task=="ner" else
                                [dict(text=text[a:b],role=label) for a,b,label in spans])
                    for example in examples:
                        key = digest(example["text"])
                        if not example["text"].strip() or key in seen:
                            stats["duplicate_or_blank"] += 1
                            continue
                        seen.add(key)
                        stats["examples"] += 1
                        labels.update([label for _,_,label in spans] if task=="ner" else [example["role"]])
                        print(json.dumps(dict(example,group=group,split=split),sort_keys=True),file=out)
            if not labels:
                raise ValueError(f"No labels in {path.name}")
            report[split] = dict(stats,labels=labels,domains=domains,
                                 sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    if set(report["test"]["labels"]) - set(report["train"]["labels"]):
        raise ValueError("Unseen test classes")
    audit = dict(repo=repo,revision=revision,splits=report,
                 version=hashlib.sha256(dest.read_bytes()).hexdigest())
    (root/(task+"-audit.json")).write_text(json.dumps(audit,indent=2))
    print(task,{k:{key:v for key,v in r.items() if isinstance(v,int)} for k,r in report.items()})


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    root = parser.parse_args().root
    for task in DATASETS:
        convert(root,task)
