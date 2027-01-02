"""Offline B0 scoring. Never imported by inference."""
import json,math,statistics as st, csv,sqlite3,hashlib,shutil,collections,re
from pathlib import Path as P
E=P('evaluation')
B=E/'benchmarks'
O=E/'raw_outputs/B0'
M=E/'metrics'
R=E/'reports'
assert shutil.disk_usage('.').free>4.02*2**30
def read(f):return f.read_text(encoding='utf8')
def load(f):return json.loads(read(f))
def save(f,obj):f.write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding='utf8')
def table(f,arr,cols):
 with f.open('w',newline='',encoding='utf8') as file:
  writer=csv.DictWriter(file,fieldnames=cols.split())
  writer.writeheader()
  writer.writerows(arr)
gt=load(B/'review/A1_5_GROUND_TRUTH_PACKAGE.json')
assert all(hashlib.sha256(P(p).read_bytes()).hexdigest()==s for p,s in gt['input_sha256'].items())
plan=dict(BL01=30,BL02=30,BL03=30,BL04=100,BL05=15,BL06=10,BL07=30,BL09=90,LMT=60)
data={}
for k in plan:
 f=(O if k in ('BL04','BL06','LMT') else O/'services')/('B0_'+k+'.jsonl')
 data[k]=list(map(json.loads,read(f).splitlines())) if f.exists() else []
 assert len(data[k])==len({x['id'] for x in data[k]})
def bench(file):
 with (B/file).open(encoding='utf-8-sig') as stream:return list(csv.DictReader(stream))
for k,lang in zip(['BL01','BL02','BL03'],['en','ta','hi']):
 expected={x['instance_id']:x['query'] for x in bench('D07_retrieval90.csv') if x['language']==lang}
 assert {x['id']:x['query'] for x in data[k]}==expected
assert {x['id']:x['query'] for x in data['BL05']}=={x['id']:x['unverified_hypothesis'] for x in bench('D07_citation15.csv')}
assert {x['id']:x['query'] for x in data['BL07']}=={x['instance_id']:x['prompt'] for x in bench('D07_assistant30.csv')}
assert {x['id'] for x in data['BL06']}=={x['id'] for x in bench('D04_summ10.csv')}
assert {x['id'] for x in data['BL04'][0]['output']}=={x['id'] for x in bench('D03_ner100.csv')}
assert {x['id'] for x in data['BL09']}=={x['id']+'-'+m for x in data['BL01'] for m in ('local','disabled','unavailable')}
assert {(x['order'],x['lang'],x['id']) for x in data['LMT']}=={(x['order'],l,x[l+'_id']) for x in bench('D05_lmt30.csv') for l in ('ta','hi')}
db=sqlite3.connect((E/'snapshots/phase1_baseline.db').resolve().as_uri()+'?immutable=1',uri=True)
# Provisional single-target qrels from independently located corpus passages.
pool={}
for uid,title,body in db.execute('select id,title,judgment_text from legal_documents'):
 for rid,ref in gt['references'].items():
  sid=ref['statute_passage_ids'][0]
  p=gt['passages'][sid]
  if p['status']!='verified_statutory_passage':continue
  act=gt['sources'][p['source']]['title']
  norm=lambda t:re.sub('[^a-z0-9]','',t.lower()).removeprefix('the')
  m=re.match(r'Section (\w+) in (.+)',title or '',re.I)
  if not m or norm(m[2])!=norm(act):continue
  if m[1] not in re.findall(r'\b\d+[A-Z]*\b',p['pinpoint'].split(' p')[0].split('(')[0]):continue
  if len(body or '')>100:pool.setdefault(rid,[]).append(uid)
print('provision candidates',pool)
# Evidence links are scoring annotations only, never passed to the system.
checks=json.loads(read(P(__file__).with_name('b0_annotations.json')))
assert all(set(ids)<=set(pool.get(r,[])) for r,ids in checks['targets'].items())
metrics=[];detail={};coverage=[];errors=[]
def add(k,c,metric,value,n,base):
 metrics.append(dict(experiment=k,category=c,metric=metric,value=value,n=n,denominator=base))
def mean(k,c,metric,values,base):
 add(k,c,metric,st.mean(values) if values else None,len(values),base)
def ratio(k,c,metric,num,den):add(k,c,metric,num/den if den else None,num,den)
def fail(k,x,reason):
 errors.append(dict(experiment=k,id=x['id'],reason=reason))
def cov(k,executed,success,a,b,reason):
 coverage.append(dict(experiment=k,planned=plan[k],executed=executed,success=success,failed=executed-success,A=a,B=b,C=plan[k]-a-b,exclusion=reason))
def ids(x):return [str(y['id']) for y in x.get('output',{}).get('results',[])]
for k in ['BL01','BL02','BL03']:
 arr=data[k]; scored=[]
 for x in arr:
  r=x['reference'];v=gt['references'][r];targets=checks['targets'].get(r)
  d=detail[x['id']]=dict(category='C',evidence=v['statute_passage_ids']+v['judgment_ids'],returned=len(ids(x)))
  if 'error' in x:fail(k,x,x['error']);continue
  if 'modelUnavailable' in x['output']['warnings']:fail(k,x,'model unavailable');continue
  if not targets:fail(k,x,'No confirmed in-corpus target. Absence undetermined.');continue
  rank=next((i for i,e in enumerate(ids(x),1) if e in map(str,targets)),None)
  d.update(category='B',targets=targets,rank=rank,rr=1/rank if rank else 0)
  scored.append(d)
  if not rank:fail(k,x,'Confirmed provision not returned in top ten')
  elif rank>5:fail(k,x,'Confirmed provision below rank five')
 ok=[x for x in arr if 'output' in x]
 ratio(k,'operational','nonempty',sum(bool(ids(x)) for x in ok),len(ok))
 for n in (5,10):
  hits=[int(bool(x['rank'] and x['rank']<=n)) for x in scored]
  mean(k,'B','known statutory target hit@'+str(n),hits,30)
  mean(k,'B','known target precision lower bound@'+str(n),[v/n for v in hits],30)
 mean(k,'B','known target MRR@10',[x['rr'] for x in scored],30)
 cov(k,len(arr),len(ok),0,len(scored),'Incomplete relevance pool outside selected provisions')
for k in ['BL02','BL03']:
 en={x['reference']:ids(x) for x in data['BL01'] if 'output' in x}
 vals=[]
 for x in data[k]:
  if 'output' not in x or x['reference'] not in en:continue
  a,b=set(ids(x)),set(en[x['reference']])
  detail[x['id']]['english_jaccard']=len(a&b)/len(a|b) if a|b else None
  if a|b:vals.append(len(a&b)/len(a|b))
 mean(k,'operational','English ID Jaccard@10 excluding empty unions',vals,30)
def prf(k,name,tp,fp,fn):
 ratio(k,'A',name+' precision',tp,tp+fp)
 ratio(k,'A',name+' recall',tp,tp+fn)
 ratio(k,'A',name+' F1',2*tp,2*tp+fp+fn)
ner=next(iter(data['BL04']),{}).get('output',[])
labels=collections.defaultdict(lambda:[0,0,0])
for x in ner:
 for label,val in x['counts'].items():labels[label]=list(map(sum,zip(val,labels[label])))
 if any(fp+fn for tp,fp,fn in x['counts'].values()):fail('BL04',x,'span or label mismatch')
for label,v in sorted(labels.items()):prf('BL04',label,*v)
if labels:
 prf('BL04','micro',*map(sum,zip(*labels.values())))
 mean('BL04','A','macro F1',[2*t/(2*t+p+n) for t,p,n in labels.values()],len(labels))
cov('BL04',len(ner),len(ner),len(ner),0,'Historical sample')
for k in ['BL06','LMT']:
 ok=[x for x in data[k] if 'output' in x]
 for x in data[k]:
  if 'error' in x:fail(k,x,x['error'])
 if k=='BL06':
  for i,name in enumerate(('ROUGE-1','ROUGE-2','ROUGE-L')):mean(k,'A',name+' F1',[x['output']['rouge'][i] for x in ok],10)
 else:
  for l in ('hi','ta'):mean(k,'A',l+' character similarity',[x['output']['character_similarity'] for x in ok if x['lang']==l],30)
 cov(k,len(data[k]),len(ok),len(ok),0,'Overlap only. Semantic and factual review outstanding.')
for k in ['BL05','BL07','BL09']:
 arr=data[k]
 ok=[x for x in arr if 'output' in x]
 for x in arr:
  v=x.get('output',{})
  if 'error' in x:fail(k,x,x['error'])
  if k=='BL05':
   p=gt['propositions'][x['id']]
   detail[x['id']]=dict(category='C',evidence=p['proposed_evidence_ids'],provisional_label=p['proposed_classification'],status=v.get('status'),citations=len(v.get('citations',[])))
   if 'output' in x:fail(k,x,'No returned citations' if not v.get('citations') else 'Verify identity, existence and proposition support independently')
  elif k=='BL07':
   p=gt['assistant'][x['reference']]
   detail[x['id']]=dict(category='C',evidence=p['evidence_ids'],status=v.get('status'),language_returned=v.get('language'))
   if 'output' in x:fail(k,x,'Offline fallback, answer review pending')
 if k=='BL05':
  ratio(k,'operational','any citation',sum(bool(x['output'].get('citations')) for x in ok),len(ok))
  ratio(k,'operational','supporting primary authority',sum(bool(x['output'].get('primary_authority')) for x in ok),len(ok))
 if k=='BL07':
  for lang in ['en','ta','hi']:
   sub=[x for x in ok if x['lang']==lang]
   ratio(k,'operational',lang+' delivered',len(sub),10)
   ratio(k,'operational',lang+' locale flag aligned',sum(x['output'].get('language')==lang for x in sub),len(sub))
 if k=='BL09':
  for mode in ['local','disabled','unavailable']:
   a=[x for x in arr if x['mode']==mode]
   v=[x for x in a if x.get('output',{}).get('success')]
   ratio(k,'operational',mode+' returned',len(v),len(a))
   ratio(k,'operational',mode+' nonempty local results',sum(bool(ids(x)) for x in v),len(a))
   ratio(k,'operational',mode+' warnings',sum(bool(x['output']['warnings']) for x in v),len(v))
   if mode=='unavailable':
    sim=[x for x in a if x.get('simulated_calls')]
    ratio(k,'operational','simulated outage returned with warning',sum(bool(x.get('output',{}).get('warnings')) for x in sim),len(sim))
 cov(k,len(arr),len(ok),0,0,'Operational only' if k=='BL09' else 'No returned citations' if k=='BL05' else 'Chat provider unavailable')
 if k=='BL09':coverage[-1]['C']=0
timings=[]
for k,a in data.items():
 for x in a:
  seconds=x['output']['seconds'] if k=='BL06' and 'output' in x else x['seconds']
  timings.append(dict(experiment=k,id=x['id'],seconds=seconds,error=x.get('error'),timeout='timeout' in str(x.get('error','')).lower() or 'timedout' in str(x.get('error','')).lower(),external_sent=x['external_sent'],blocked=len(x['blocked_network_events'])))
 t=[x for x in timings if x['experiment']==k]
 if not t:continue
 values=sorted(x['seconds'] for x in t)
 for name,value in [('mean',st.mean(values)),('median',st.median(values)),('min',min(values)),('max',max(values)),('p95',values[math.ceil(.95*len(values))-1]),('first',t[0]['seconds'])]:
  add('BL08','operational',k+' '+name+' seconds',value,len(t),len(t))
 if len(t)>1:mean('BL08','operational',k+' subsequent mean seconds',[v['seconds'] for v in t[1:]],len(t)-1)
 ratio('BL08','operational',k+' error rate',sum(bool(v['error']) for v in t),len(t))
 ratio('BL08','operational',k+' explicit timeout rate',sum(v['timeout'] for v in t),len(t))
coverage.append(dict(experiment='BL08',planned=sum(plan.values())-99,executed=len(timings),success=len(timings),failed=0,A=0,B=0,C=0,exclusion='One NER batch. Includes supplementary translations and control runs.'))
for k in ['BL01','BL02','BL03']:
 for metric in ['recall@10','nDCG@10','judgment accuracy']:
  add(k,'C',metric,None,0,30)
for k,items in [('BL05',['citation identity','existence','statute correctness','support','fabrication rate']),('BL06',['BERTScore','factual correctness','issue preservation','statutory correctness','outcome correctness','unsupported statements']),('BL07',['legal correctness','relevance','completeness','grounding','citation correctness','unsupported statements','clarification','abstention','consistency']),('LMT',['legal meaning','terminology'])]:
 for name in items:add(k,'C',name,None,0,plan[k])
for x in data['BL09']:
 detail[x['id']]=dict(category='operational',status=x.get('output',{}).get('status'),mode=x['mode'])
 if not ids(x):fail('BL09',x,'Empty local ranking under '+x['mode'])
for x in data['BL06']+data['LMT']:
 detail[x['id']]=dict(category='A' if 'output' in x else 'C',**x.get('output',{}))
for x in ner:detail[x['id']]=dict(category='A',counts=x['counts'])
if data['BL06']:
 import pyarrow.parquet as pq
 docs=pq.read_table(next((E/'datasets/IL-TUR/summ').glob('test*.parquet'))).to_pylist()
 byid={x['id']:x for x in docs}
 patterns={'section numbers':r'\b(?:section|sec\.?|s\.)\s*(\d+[a-z]?)\b','outcome words':r'\b(dismissed|allowed|remanded|acquitted|affirmed|quashed|reversed|convicted|upheld)\b'}
 for x in data['BL06']:
  doc=byid[x['id']]
  text=' '.join(doc['document'])
  ref=' '.join(doc['summary'])
  # Extractive generator returns a source prefix. Reconstruct only in memory.
  pred=text[:x['output']['chars']]
  assert hashlib.sha256(pred.encode()).hexdigest()==x['output']['sha256']
  d=detail[x['id']]
  d.update(source_prefix=True,reference_characters=len(ref))
  for label,pattern in patterns.items():
   a,b=[set(re.findall(pattern,v.lower())) for v in (pred,ref)]
   d[label]=[len(a&b),len(b)]
 for label in patterns:
  n,total=map(sum,zip(*(detail[x['id']][label] for x in data['BL06'])))
  ratio('BL06','A',label+' lexical recall only',n,total)
for t in timings:t['scoring']=detail.get(t['id'],{}).get('category','A' if t['experiment']=='BL04' else 'C')
add('BL09','operational','external sent across all runs',sum(x['external_sent'] for x in timings),len(timings),len(timings))
save(O/'B0_BL08.json',timings)
prefix='PHASE1_BASELINE_'
table(M/(prefix+'METRICS.csv'),metrics,'experiment category metric value n denominator')
table(M/(prefix+'ERROR_ANALYSIS.csv'),errors,'experiment id reason')
table(M/(prefix+'SCORING_COVERAGE.csv'),coverage,'experiment planned executed success failed A B C exclusion')
save(M/(prefix+'METRICS.json'),dict(metrics=metrics,coverage=coverage,labels=labels,details=detail,annotations=checks,raw_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [O/'B0_BL08.json',*O.glob('services/*.jsonl'),*[O/('B0_'+k+'.jsonl') for k in ('BL04','BL06','LMT')]] if p.exists()}))
for x in coverage:print(x['experiment'],x['executed'],x['success'],x['A'],x['B'])
