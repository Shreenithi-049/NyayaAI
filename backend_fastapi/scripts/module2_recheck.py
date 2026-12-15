"""Offline inference-only replay of both held-out splits. Never exports source text."""
import gc
import json
import hashlib
from pathlib import Path
from time import perf_counter

from scripts.module2_benchmark import peak_mib
from app.services.module2_cpu import _pass


def replay(root,task):
    from sklearn.metrics import classification_report, confusion_matrix
    metrics = json.loads((root/task/"metrics.json").read_text())
    data = root.parent/(task+".jsonl")
    if hashlib.sha256(data.read_bytes()).hexdigest()!=metrics["version"]:
        raise ValueError("Dataset digest mismatch")
    with data.open(encoding="utf8") as stream:
        rows = [r for r in map(json.loads,stream) if r["split"]=="test"]
    predictions = {i:{} for i in range(len(rows))}
    start = perf_counter()
    _pass(root/task,[(i,r["text"]) for i,r in enumerate(rows)],predictions,task=="ner",None)
    seconds = perf_counter()-start
    gc.collect()
    truth,guess = [],[]
    for i,row in enumerate(rows):
        if task=="roles":
            truth.append(row["role"])
            guess.append(predictions[i]["role"])
        else:
            actual = {(a,b):label for a,b,label in row["spans"]}
            predicted = {(e["start"],e["end"]):e["entity_group"] for e in predictions[i]["entities"]}
            for key in actual.keys()|predicted.keys():
                truth.append(actual.get(key,"O"))
                guess.append(predicted.get(key,"O"))
    labels = sorted(metrics["distribution"]["train"])
    scores = classification_report(truth,guess,labels=labels,output_dict=True,zero_division=0)
    if task=="roles":
        scores["matrix"] = confusion_matrix(truth,guess,labels=labels).tolist()
        scores["classes"] = labels
    print(task,len(rows),seconds,scores["macro avg"],flush=True)
    return dict(examples=len(rows),seconds=seconds,metrics=scores,peak_mib=peak_mib(),dataset=metrics["version"])


if __name__=="__main__":
    import torch
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    args = parser.parse_args()
    torch.set_num_threads(2)
    for name in ["ner","roles"]:
        report = replay(args.folder,name)
        Path("../docs/module2/results/cpu-"+name+"-test.json").write_text(json.dumps(report,indent=2))
