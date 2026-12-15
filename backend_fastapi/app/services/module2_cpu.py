"""CPU-only neural inference. Keep just one classification head and encoder resident."""
import gc
from time import monotonic


def spans(votes, labels):
    result = []
    previous = "O"
    for (a,b),scores in sorted(votes.items()):
        tag = labels[int(scores.argmax())]
        if tag.startswith("I-") and previous!="O" and result[-1]["entity_group"]==tag[2:]:
            result[-1]["end"] = b
        elif tag!="O":
            result.append(dict(start=a,end=b,entity_group=tag[2:]))
        previous = tag
    return result


def _pass(directory, rows, result, ner, deadline):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoModelForTokenClassification, AutoTokenizer

    cls = AutoModelForTokenClassification if ner else AutoModelForSequenceClassification
    tokenizer = AutoTokenizer.from_pretrained(directory,local_files_only=True,trust_remote_code=False)
    model = cls.from_pretrained(directory,local_files_only=True,trust_remote_code=False,
                                use_safetensors=True).cpu().eval()
    labels = model.config.id2label
    with torch.inference_mode():
        ordered = sorted(rows,key=lambda item:len(item[1]))
        for pos in range(0,len(ordered),8):
            if deadline and monotonic()>deadline:
                raise TimeoutError
            group = ordered[pos:pos+8]
            batch = tokenizer([text for _,text in group],max_length=256,stride=48,truncation=True,padding=True,
                              return_overflowing_tokens=True,return_offsets_mapping=True,return_tensors="pt")
            mapping = batch.pop("overflow_to_sample_mapping").tolist()
            offsets = batch.pop("offset_mapping").tolist()
            logits = torch.cat([model(**{k:v[i:i+8] for k,v in batch.items()}).logits
                                for i in range(0,len(mapping),8)])
            votes = [{} for _ in group]
            if ner:
                for idx,window,scores in zip(mapping,offsets,logits):
                    for (a,b),score in zip(window,scores):
                        if b>a:
                            votes[idx][a,b] = votes[idx].get((a,b),0)+score
            for idx,(start,_) in enumerate(group):
                if ner:
                    result[start]["entities"] = spans(votes[idx],labels)
                else:
                    selected = [i for i,n in enumerate(mapping) if n==idx]
                    result[start]["role"] = labels[int(logits[selected].mean(0).argmax())]


def predict(root,rows,*,judicial=True,deadline=None):
    result = {start:{} for start,_ in rows}
    for task in (("ner","roles") if judicial else ("ner",)):
        if deadline and monotonic()>deadline:
            raise TimeoutError
        _pass(root/task,rows,result,task=="ner",deadline)
        gc.collect()
    return result
