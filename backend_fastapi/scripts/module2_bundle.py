"""Package only inference files. Never load a downloaded optimizer checkpoint."""
import argparse
import hashlib
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

TASKS = ("ner","roles")
FILES = ("model.safetensors","config.json","tokenizer.json","vocab.txt",
         "special_tokens_map.json","tokenizer_config.json","metrics.json")
ALLOWED = {task+"/"+name for task in TASKS for name in FILES}


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024**2),b""):
            h.update(chunk)
    return h.hexdigest()


def check(root):
    for task in TASKS:
        metrics = json.loads((root/task/"metrics.json").read_text())
        config = json.loads((root/task/"config.json").read_text())
        expected = "BertForTokenClassification" if task=="ner" else "BertForSequenceClassification"
        if config["architectures"]!=[expected] or not metrics.get("test") or not metrics.get("validation"):
            raise ValueError("Missing evaluation or incompatible architecture for "+task)
        if metrics.get("labels") and list(metrics["labels"])!=[config["id2label"][str(i)] for i in range(len(config["id2label"]))]:
            raise ValueError("Inconsistent label mapping")


def pack(root,path):
    check(root)
    tmp = path.with_suffix(".partial")
    with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for key in sorted(ALLOWED):
            z.write(root/key,key)
    tmp.replace(path)
    print("SHA256",sha(path))


def install(path,root,expected):
    if root.exists():
        raise FileExistsError("Choose a new directory to preserve existing weights")
    if sha(path)!=expected.strip().lower():
        raise ValueError("Archive checksum mismatch")
    root.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(path) as z:
        if set(z.namelist())!=ALLOWED or len(z.namelist())!=len(ALLOWED):
            raise ValueError("Unexpected or missing bundle files")
        size = sum(info.file_size for info in z.infolist())
        if size>512*1024**2 or shutil.disk_usage(root.parent).free < size+4*1024**3:
            raise ValueError("Bundle too large or disk reserve reached")
        with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
            staging = Path(tmp)/"models"
            for key in sorted(ALLOWED):
                dest = staging/key
                dest.parent.mkdir(parents=True,exist_ok=True)
                with z.open(key) as src, dest.open("xb") as target:
                    shutil.copyfileobj(src,target)
            check(staging)
            staging.rename(root)
    print("Installed",root.resolve())


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    parser.add_argument("destination",type=Path)
    parser.add_argument("--sha256",required=True)
    args = parser.parse_args()
    install(args.archive,args.destination,args.sha256)
