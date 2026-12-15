"""Run from backend_fastapi. JSONL schema in docs/module2/DATASET_CARD.md."""
import argparse
import hashlib
import json
import random
import os
import time
import unicodedata
from collections import Counter
from pathlib import Path

import torch
from sklearn.metrics import classification_report, confusion_matrix
from transformers import (AutoTokenizer, AutoModelForTokenClassification,
                          AutoModelForSequenceClassification, set_seed)


def prepare(path):
    groups, seen = {}, {}
    splits = {k: [] for k in ("train", "dev", "test")}
    for line in path.read_text(encoding="utf8").splitlines():
        row = json.loads(line)
        text = row["text"]
        key = " ".join(unicodedata.normalize("NFKC", text).casefold().split())
        split = row["split"]
        if not key or not row["group"] or groups.setdefault(row["group"], split) != split:
            raise ValueError("Empty input or judgment leakage")
        if key in seen:
            if seen[key] != split:
                raise ValueError("Duplicate crosses partitions")
            continue
        seen[key] = split
        end = 0
        for start, stop, label in row.get("spans", []):
            if not end <= start < stop <= len(text) or not label:
                raise ValueError("Check span boundaries")
            end = stop
        splits[split].append(row)
    if not all(splits.values()):
        raise ValueError("Need all three splits")
    return splits


def entities(tags, offsets):
    spans = []
    for tag, (a, b) in zip(tags, offsets):
        if tag.startswith("I-") and spans and spans[-1][2] == tag[2:] and prev != "O":
            spans[-1][1] = b
        elif tag != "O":
            spans.append([a, b, tag[2:]])
        prev = tag
    return spans


def run(args, task, data):
    set_seed(42)
    if args.require_gpu and not torch.cuda.is_available():
        raise RuntimeError("A CUDA GPU runtime is required for this run")
    ner = task == "ner"
    def counts(rows):
        return Counter(label for r in rows for label in
                       ([s[2] for s in r["spans"]] if ner else [r["role"]]))
    distribution = {k: counts(rows) for k, rows in data.items()}
    names = sorted(distribution["train"])
    labels = ["O"] + [p+n for n in names for p in ("B-", "I-")] if ner else names
    ids = {v: i for i, v in enumerate(labels)}
    tokenizer = AutoTokenizer.from_pretrained(args.base,revision=args.revision)
    cls = AutoModelForTokenClassification if ner else AutoModelForSequenceClassification
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = cls.from_pretrained(args.base,revision=args.revision,
                               id2label=dict(enumerate(labels)), label2id=ids).to(device)
    amp = args.amp and device=="cuda"
    dtype = torch.bfloat16 if amp and torch.cuda.is_bf16_supported() else torch.float16
    scaler = torch.amp.GradScaler("cuda",enabled=amp and dtype==torch.float16)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr)
    out = args.out / task
    out.mkdir(parents=True, exist_ok=True)
    checkpoint = args.out/(task+"-resume.pt")
    config = dict(base=args.base,revision=args.revision,labels=labels,
                  version=hashlib.sha256(args.input.read_bytes()).hexdigest(),
                  device=device,seed=42,lr=args.lr,batch=args.batch,patience=args.patience,
                  entity_weight=args.entity_weight,amp=amp)
    best, first, resume_pos = -1, 0, 0
    best_weights = None

    def save(step,pos):
        if not args.resume:
            return
        state = dict(config=config,model=model.state_dict(),optimizer=optimizer.state_dict(),
                     scaler=scaler.state_dict(),step=step,pos=pos,result=result,best=best,
                     best_weights=best_weights,rng=torch.get_rng_state(),
                     cuda_rng=torch.cuda.get_rng_state() if device=="cuda" else None)
        tmp = checkpoint.with_suffix(".tmp")
        torch.save(state,tmp)
        os.replace(tmp,checkpoint)

    def epoch(rows, train=False):
        model.train(train)
        truth, pred = [], []
        start = time.perf_counter()
        ordered = random.Random(42+step).sample(rows,len(rows)) if train else rows
        size = args.batch if train else 1
        for pos in range(resume_pos if train else 0,len(ordered),size):
            group = ordered[pos:pos+size]
            r = group[0]
            x = tokenizer([item["text"] for item in group], max_length=256, truncation=True, stride=48,
                          return_overflowing_tokens=True, return_offsets_mapping=True,
                          padding=True, return_tensors="pt")
            offsets = x.pop("offset_mapping").tolist()
            mapping = x.pop("overflow_to_sample_mapping").tolist()
            votes, tokens = [], {}
            for i in range(0, len(offsets), args.batch):
                batch = {k: v[i:i+args.batch].to(device) for k, v in x.items()}
                windows = offsets[i:i+args.batch]
                if train:
                    def tag(item, a, b):
                        if a == b:
                            return -100
                        for s, e, label in item["spans"]:
                            if a < e and b > s:
                                return ids[("B-" if a <= s else "I-")+label]
                        return ids["O"]
                    items = [group[j] for j in mapping[i:i+args.batch]]
                    targets = ([[tag(item,*o) for o in w] for item,w in zip(items,windows)] if ner
                               else [ids[item["role"]] for item in items])
                    optimizer.zero_grad()
                    target = torch.tensor(targets, device=device)
                    with torch.autocast(device_type=device,dtype=dtype,enabled=amp):
                        if ner and args.entity_weight != 1:
                            logits = model(**batch).logits
                            weights = logits.new_full((len(labels),),args.entity_weight)
                            weights[0] = 1
                            loss = torch.nn.functional.cross_entropy(
                                logits.flatten(0,1),target.flatten(),weight=weights)
                        else:
                            loss = model(**batch, labels=target).loss
                    scaler.scale(loss).backward()
                    scaler.unscale_(optimizer)
                    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.)
                    scaler.step(optimizer)
                    scaler.update()
                else:
                    with torch.no_grad():
                        logits = model(**batch).logits.cpu()
                    if ner:
                        for w, scores in zip(windows, logits):
                            for pair, score in zip(w, scores):
                                if pair[1] > pair[0]:
                                    key = tuple(pair)
                                    tokens[key] = tokens.get(key, 0) + score
                    else:
                        votes.extend(logits)
            if train:
                if args.save_every and (pos//size+1)%args.save_every==0:
                    save(step,pos+size)
                    print(task,step+1,pos+size,len(rows),flush=True)
                continue
            if ner:
                gold = {(a,b): l for a,b,l in r["spans"]}
                guesses = {(a,b): l for a,b,l in entities(
                    [labels[int(v.argmax())] for v in tokens.values()], tokens)}
                for key in gold.keys() | guesses.keys():
                    truth.append(gold.get(key, "O"))
                    pred.append(guesses.get(key, "O"))
            else:
                truth.append(r["role"])
                pred.append(labels[int(torch.stack(votes).mean(0).argmax())])
        if not train:
            classes = sorted(set(names) | (set(truth)-{"O"}))
            report = classification_report(truth, pred, labels=classes, output_dict=True, zero_division=0)
            if not ner:
                report["matrix"] = confusion_matrix(truth, pred, labels=classes).tolist()
                report["classes"] = classes
            report["seconds"] = time.perf_counter()-start
            return report

    if args.resume and checkpoint.exists():
        state = torch.load(checkpoint,map_location="cpu",weights_only=True)
        if state["config"]!=config:
            raise ValueError("Incompatible resume checkpoint. Use a fresh output folder.")
        model.load_state_dict(state["model"])
        optimizer.load_state_dict(state["optimizer"])
        if scaler.is_enabled() and state["scaler"]:
            scaler.load_state_dict(state["scaler"])
        first,resume_pos = state["step"],state["pos"]
        result,best,best_weights = state["result"],state["best"],state["best_weights"]
        torch.set_rng_state(state["rng"])
        if device=="cuda":
            torch.cuda.set_rng_state(state["cuda_rng"])
        del state
        print("Resuming",task,first,resume_pos,flush=True)
    else:
        result = dict(config,distribution={k:dict(v) for k,v in distribution.items()},
                      precision=str(dtype) if amp else "float32",
                      baseline=epoch(data["test"]),validation=[])
    for step in range(first,args.epochs):
        if best_weights is not None and step-result["epoch"]>=args.patience:
            break
        epoch(data["train"], True)
        resume_pos = 0
        report = epoch(data["dev"])
        result["validation"].append(report)
        score = report["macro avg"]["f1-score"]
        if score > best:
            best = score
            result["epoch"] = step+1
            best_weights = {k:v.detach().cpu().clone() for k,v in model.state_dict().items()}
            model.save_pretrained(out,safe_serialization=True)
            tokenizer.save_pretrained(out)
        print(task,"epoch",step+1,"dev macro F1",score,flush=True)
        save(step+1,0)
    model.load_state_dict(best_weights)
    model.save_pretrained(out,safe_serialization=True)
    tokenizer.save_pretrained(out)
    del best_weights
    del optimizer, model
    model = cls.from_pretrained(out).to(device)
    result["test"] = epoch(data["test"])
    (out/"metrics.json").write_text(json.dumps(result, indent=2))
    print(task, result["test"]["macro avg"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--base", default="sentence-transformers/all-MiniLM-L6-v2")
    parser.add_argument("--revision")
    parser.add_argument("--amp",action="store_true")
    parser.add_argument("--require-gpu",action="store_true")
    parser.add_argument("--resume",action="store_true")
    parser.add_argument("--save-every",type=int,default=500)
    parser.add_argument("--task", choices=["ner", "roles", "both"], default="both")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--lr", type=float, default=3e-5)
    parser.add_argument("--batch", type=int, default=4)
    parser.add_argument("--entity-weight", type=float, default=1.)
    parser.add_argument("--patience", type=int, default=2)
    args = parser.parse_args()
    torch.set_num_threads(2)
    for task in (["ner", "roles"] if args.task == "both" else [args.task]):
        run(args, task, prepare(args.input))
