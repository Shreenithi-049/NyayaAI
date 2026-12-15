"""Validate the OpenNyAI MiniLM export on CPU without modifying its weights."""
import gc
import hashlib
import json
import math
from pathlib import Path

from scripts.module2_bundle import check, sha

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT.parent/"docs/module2/results"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(folder, archive_hash):
    import torch
    from transformers import AutoTokenizer, AutoModelForTokenClassification, AutoModelForSequenceClassification
    torch.set_num_threads(2)
    check(folder)
    results = {"archive_sha256":archive_hash,"tasks":{}}
    for task,cls in [("ner",AutoModelForTokenClassification),("roles",AutoModelForSequenceClassification)]:
        path = folder/task
        audit = json.loads((REPORTS/(task+"-audit.json")).read_text())
        m = json.loads((path/"metrics.json").read_text())
        require(m["version"]==audit["version"],"Unexpected training data")
        require(m["distribution"]=={k:v["labels"] for k,v in audit["splits"].items()},"Label counts differ")
        names = sorted(m["distribution"]["train"])
        labels = ["O"]+[p+n for n in names for p in ("B-","I-")] if task=="ner" else names
        require(labels==m["labels"],"Unexpected labels")
        require(m["epoch"]==1+max(range(len(m["validation"])),key=lambda i:m["validation"][i]["macro avg"]["f1-score"]),
                "Incorrect selected epoch")
        test = m["test"]
        for name in names:
            require(test[name]["support"]==m["distribution"]["test"].get(name,0),"Bad support "+name)
            for metric in ("precision","recall","f1-score"):
                require(0<=test[name][metric]<=1,"Metric out of range")
        require(math.isclose(test["macro avg"]["f1-score"],sum(test[k]["f1-score"] for k in names)/len(names)),
                "Bad macro F1")
        if task=="roles":
            matrix = test["matrix"]
            require(test["classes"]==names and [sum(row) for row in matrix]==[test[k]["support"] for k in names],
                    "Bad confusion matrix")
            require(math.isclose(sum(row[i] for i,row in enumerate(matrix))/sum(map(sum,matrix)),test["accuracy"]),
                    "Bad accuracy")
        tokenizer = AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False)
        model,info = cls.from_pretrained(path,local_files_only=True,use_safetensors=True,
                                         trust_remote_code=False,output_loading_info=True)
        require(not any(info.values()),"Unexpected weights "+str(info))
        require(model.config.id2label==dict(enumerate(labels)) and model.config.label2id=={v:i for i,v in enumerate(labels)},
                "Bad bidirectional mappings")
        require(tokenizer.is_fast and len(tokenizer)==model.get_input_embeddings().num_embeddings==30522,
                "Vocabulary mismatch")
        require(model.config.hidden_size==384 and model.config.num_hidden_layers==6,"Unexpected encoder")
        require(all(torch.isfinite(p).all() for p in model.parameters()),"Non-finite weights")
        x = tokenizer("The appeal was dismissed.",return_tensors="pt")
        with torch.inference_mode():
            y = model.cpu().eval()(**x).logits
        require(y.shape[-1]==len(labels) and torch.isfinite(y).all(),"Invalid CPU logits")
        results["tasks"][task] = dict(weights=sha(path/"model.safetensors"),tokenizer=sha(path/"tokenizer.json"),
                architecture=model.config.architectures[0],labels=labels,selected_epoch=m["epoch"],
                dataset=m["version"],validation_macro_f1=[r["macro avg"]["f1-score"] for r in m["validation"]],
                baseline_macro_f1=m["baseline"]["macro avg"]["f1-score"],test=test)
        del model,tokenizer
        gc.collect()
    require(results["tasks"]["ner"]["tokenizer"]==results["tasks"]["roles"]["tokenizer"],"Tokenizer disagreement")
    return results


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("archive",type=Path)
    parser.add_argument("expected")
    args = parser.parse_args()
    digest = sha(args.archive)
    require(digest==args.expected.lower(),"Archive digest mismatch")
    import zipfile
    from scripts.module2_bundle import ALLOWED
    with zipfile.ZipFile(args.archive) as archive:
        for key in ALLOWED:
            require(hashlib.sha256(archive.read(key)).hexdigest()==sha(args.folder/key),"Installed file differs "+key)
    result = validate(args.folder,digest)
    (REPORTS/"colab-validation.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    print("Both models passed validation")
