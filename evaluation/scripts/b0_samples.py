"""Restricted inputs stay local. Retain offsets and summary/translation digests only."""
import hashlib,json,re,time
from collections import Counter
from pathlib import Path

def digest(s):return hashlib.sha256(s.encode()).hexdigest()

def rouge(a,b):
 a,b=[re.findall(r'[a-z0-9]+',x.lower()) for x in (a,b)]
 def score(n):
  x,y=[Counter(zip(*(s[j:] for j in range(n)))) for s in (a,b)]
  return 2*sum((x&y).values())/max(1,sum(x.values())+sum(y.values()))
 last=[0]*(len(b)+1)
 for word in a:
  cur=[0]
  for j,v in enumerate(b):cur.append(last[j]+1 if word==v else max(cur[-1],last[j+1]))
  last=cur
 return [score(1),score(2),2*last[-1]/max(1,len(a)+len(b))]

def samples(root,rows,record):
 import pyarrow.parquet as pq
 from app.services.pdf_processor import generate_summary
 from app.services.module2_cpu import _pass
 from app.services.translation_service import translation_service
 ds=root/'evaluation/datasets'
 out=root/'evaluation/raw_outputs/B0'
 if not (out/'B0_BL06.jsonl').exists():
  data=pq.read_table(next(ds.rglob('summ/test*.parquet'))).to_pylist()
  for ptr in rows('D04_summ10.csv'):
   x=data[int(ptr['row0'])]
   assert x['id']==ptr['id']
   text=' '.join(x['document'])
   def summary():
    t=time.perf_counter()
    v=generate_summary(text)
    elapsed=time.perf_counter()-t
    return dict(sha256=digest(v),chars=len(v),seconds=elapsed,rouge=rouge(v,' '.join(x['summary'])))
   record('BL06',ptr['id'],'en',summary,category='A')
 print('summary done')
 if not (out/'B0_BL04.jsonl').exists():
  data=json.loads(next(ds.rglob('NER_TEST_JUDGEMENT.json')).read_text(encoding='utf-8-sig'))
  entries=rows('D03_ner100.csv')
  selected=[data[int(p['row0'])] for p in entries]
  assert all(str(x['id'])==p['id'] for p,x in zip(entries,selected))
  def ner():
   results={i:{} for i in range(len(entries))}
   _pass(Path('module2_local/opennyai-760ae7d1/ner'),[(i,x['data']['text']) for i,x in enumerate(selected)],results,True,None)
   scores=[]
   for i,x in enumerate(selected):
    gold={(v['start'],v['end'],v['labels'][0]) for ann in x['annotations'] for r in ann['result'] for v in [r['value']]}
    assert len(gold)==int(entries[i]['gold_span_count'])
    pred={(e['start'],e['end'],e['entity_group']) for e in results[i]['entities']}
    scores.append(dict(id=x['id'],predictions=sorted(pred),counts={label:[sum(z[2]==label for z in s) for s in (pred&gold,pred-gold,gold-pred)] for label in {z[2] for z in gold|pred}}))
   return scores
  record('BL04','batch100','en',ner,category='A')
 print('ner done')
 if len(rows('D05_lmt30.csv')):
  import torch
  torch.set_num_threads(4)
  tables={p.name.split('-')[0]:pq.read_table(p).to_pylist() for p in (ds/'IL-TUR/lmt').glob('*.parquet')}
  for p in rows('D05_lmt30.csv'):
   for l in ['hi','ta']:
    x=tables[p['split']][int(p[l+'_row0'])]
    assert x['id']==p[l+'_id'] and x['src_lang']=='EN' and x['tgt_lang']==l.upper()
    def translate():
     v=translation_service.translate_batch([x['src']],l,'en',deadline=time.monotonic()+100)[0]
     from difflib import SequenceMatcher
     return dict(sha256=digest(v),character_similarity=SequenceMatcher(None,x['tgt'],v,autojunk=False).ratio())
    record('LMT',x['id'],l,translate,order=p['order'],category='A')
 print('lmt done')
