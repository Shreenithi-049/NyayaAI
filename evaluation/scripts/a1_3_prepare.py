"""A1.3 local checks. Run from repo root with Python 3.10 and pyarrow. No network."""
from pathlib import Path as P
import collections, hashlib, json, csv, random, shutil, zipfile, unicodedata
import pyarrow.parquet as pq

e=P("evaluation")
d=e/"datasets"
b=e/"benchmarks"
a=P("backend_fastapi/module2_local")
def sha(path):
    digest=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            digest.update(chunk)
    return digest.hexdigest()

def write(path, rows):
    if shutil.disk_usage(path.parent).free < 4*1024**3+8*1024**2:
        raise OSError("Keep 4 GiB free")
    with path.open("w",newline="",encoding="utf8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def key(text):
    if isinstance(text,list):
        text=" ".join(text)
    return hashlib.sha256(" ".join(unicodedata.normalize("NFKC", text).casefold().split()).encode()).digest()

def check():
    rows=[]
    texts=collections.defaultdict(set)
    codes=collections.defaultdict(set)
    refs=collections.defaultdict(list)
    langs=collections.Counter()
    pairs={}
    summaries=[]
    labels=set()
    lookup=collections.defaultdict(list)
    for path in sorted(d.rglob("*")):
        parts=path.relative_to(d).parts
        if not path.is_file() or parts[0] not in ("IL-PCSR","IL-TUR","Indian Legal NER","law AI document similarity repository"):
            continue
        task=parts[1] if parts[0]=="IL-TUR" else parts[0]
        code={"IL-PCSR":"D01","Indian Legal NER":"D03","summ":"D02/D04","lmt":"D02/D05",
              "law AI document similarity repository":"D06"}.get(task,"D02")
        split=path.stem.split("-")[0]
        row=dict(dataset=code,path=path.as_posix(),bytes=path.stat().st_size,sha256=sha(path),
                 format=path.suffix[1:],records="",check="opaque checksum only",fields="")
        rows.append(row)
        if "__MACOSX" in parts:
            row["check"]="AppleDouble metadata excluded"
            continue
        if code=="D06":
            continue
        if path.suffix==".parquet":
            par=pq.ParquetFile(path)
            n=0
            row["fields"]=";".join(par.schema_arrow.names)
            for batch in par.iter_batches(batch_size=128,use_threads=False):
                batch.validate(full=True)
                n+=len(batch)
                for i in range(len(batch)):
                    def get(name):
                        return batch.column(name)[i].as_py()
                    if task=="lmt":
                        lang=get("tgt_lang")
                        langs[split,get("src_lang"),lang]+=1
                        if lang in ("HI","TA") and get("src").strip() and get("tgt").strip():
                            pairs.setdefault((split,get("src").strip()),{}).setdefault(lang,[]).append((n-len(batch)+i,get("id")))
                    elif task=="summ":
                        h=key(get("document"))
                        texts[task,split].add(h)
                        if split=="test" and any(get("document")) and any(get("summary")):
                            summaries.append((n-len(batch)+i,get("id"),h))
                    elif task in ("IL-PCSR","pcr","lner","rr"):
                        codes[task,split].add(get("id"))
                        texts[task,split].add(key(get("text")))
                        if task=="rr":
                            langs["rr",split,"sentences"]+=len(get("text"))
                        if task=="IL-PCSR" and "queries" in split:
                            for kind in ["statute","precedent"]:
                                refs[split,kind].append(get("relevant_"+kind+"_ids") or [])
            assert n==par.metadata.num_rows
            row.update(records=n,check="decoded and Arrow validated")
        elif path.suffix==".zip":
            with zipfile.ZipFile(path) as z:
                assert z.testzip() is None
                members=[x for x in z.namelist() if x.endswith(".json") and "__MACOSX" not in x]
                assert len(members)==2
                for member in members:
                    assert z.read(member)==(path.parents[1]/"extracted"/path.stem/P(member).name).read_bytes()
            assert row["sha256"]==sha(a/"InLegalNER"/path.name)
            row.update(check="CRC and extracted JSON and Phase I archive match")
        elif path.suffix==".json":
            data=json.loads(path.read_text(encoding="utf8"))
            invalid=0
            for i,record in enumerate(data):
                s=record["data"]["text"]
                spans=[]
                for item in record["annotations"][0]["result"]:
                    v=item["value"]
                    start,end=v["start"],v["end"]
                    invalid+=int(not 0<=start<end<=len(s) or s[start:end]!=v.get("text",s[start:end]))
                    spans.append([start,end,v["labels"][0]])
                    labels.update(v["labels"])
                texts["ner",path.parent.name].add(key(s))
                if "TEST" in path.name:
                    lookup[s,repr(spans)].append((path.name,i,record["id"]))
            row.update(records=len(data),check=f"JSON parsed, offset/text discrepancies {invalid}")
    print("labels",sorted(labels),"languages and RR",dict(langs))
    for (split,kind),values in refs.items():
        print(split,kind,"nonempty",sum(map(bool,values)),"unresolved references",
              sum(x not in codes["IL-PCSR",kind+"_candidates"] for v in values for x in v))
    def pool(task):
        return set().union(*(v for (t,_),v in texts.items() if t==task))
    print("exact overlaps PCR/PCSR",len(pool("pcr")&pool("IL-PCSR")),"NER/LNER",len(pool("ner")&pool("lner")),
          "NER train/test",len(texts["ner","NER_TRAIN"]&texts["ner","NER_TEST"]),
          "SUMM train/test",len(texts["summ","train"]&texts["summ","test"]))
    model=json.loads((a/"opennyai-760ae7d1/ner/metrics.json").read_text())
    assert sha(a/"ner.jsonl")==model["version"]
    sample=[]
    with (a/"ner.jsonl").open(encoding="utf8") as f:
        for line in f:
            x=json.loads(line)
            if x["split"]!="test":
                continue
            found=lookup[x["text"],repr(x["spans"])]
            assert len(found)==1,len(found)
            name,i,idx=found[0]
            sample.append(dict(order=len(sample)+1,file=name,row0=i,id=idx,gold_span_count=len(x["spans"])))
            if len(sample)==100:
                break
    print("NER",len(sample),sum(x["gold_span_count"] for x in sample))
    assert len(sample)==100
    write(b/"D03_ner100.csv",sample)
    assert len(summaries)==100
    chosen=random.Random(42).sample([x for x in summaries if x[2] not in texts["summ","train"]],10)
    write(b/"D04_summ10.csv",[dict(order=k,split="test",row0=i,id=idx,seed=42) for k,(i,idx,h) in enumerate(chosen,1)])
    rng=random.Random(42)
    seen=set()
    translation=[]
    for split,count in (("acts",0),("cci_faq",15),("ip",15)):
        valid={}
        for (part,src),targets in sorted(pairs.items()):
            if part==split and set(targets)=={"HI","TA"} and all(len(t)==1 for t in targets.values()) and key(src) not in seen:
                if targets["HI"][0][1].split("/")[0] == targets["TA"][0][1].split("/")[0]:
                    valid.setdefault(key(src),targets)
        print(split,"eligible",len(valid))
        for h in rng.sample(list(valid),count):
            seen.add(h)
            hi,ta=valid[h]["HI"][0],valid[h]["TA"][0]
            translation.append(dict(order=len(translation)+1,split=split,hi_row0=hi[0],hi_id=hi[1],ta_row0=ta[0],ta_id=ta[1],seed=42))
    write(b/"D05_lmt30.csv",translation)
    for path in sorted(b.glob("D07_*.csv")):
        with path.open(encoding="utf8",newline="") as stream:
            content=csv.DictReader(stream)
            fields=";".join(content.fieldnames)
            rows.append(dict(dataset="D07",path=path.as_posix(),bytes=path.stat().st_size,
                             sha256=sha(path),format="csv",records=sum(1 for _ in content),
                             check="new design only",fields=fields))
    write(d/"DATASET_CHECKSUMS.csv",rows)
    print(collections.Counter(x["dataset"] for x in rows),len(rows))

if __name__=="__main__":
    check()
