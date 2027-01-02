from pathlib import Path as P
import os,sys,json,csv,sqlite3,time,hashlib,random,shutil
root=P(__file__).resolve().parents[2]
os.chdir(root)
if __name__=='__main__' and sys.argv[1:]==['all']:
 import subprocess
 for step in (['b0_verify.py'],['b0.py','smoke'],['b0.py'],['b0.py','datasets'],['b0_verify.py'],['b0_metrics.py']):
  subprocess.run([sys.executable,'-B','-u',str(root/'evaluation/scripts'/step[0]),*step[1:]],check=True)
 sys.exit(0)
os.environ['HF_MODULES_CACHE']=str(root/'evaluation/raw_outputs/modules')
B=root/'evaluation/benchmarks'
def rows(f):return list(csv.DictReader((B/f).open(encoding='utf-8-sig')))
os.chdir('backend_fastapi')
sys.path.insert(0,os.getcwd())
os.environ.update(DATABASE_URL="sqlite:///:memory:",JWT_SECRET="evaluation",OPENAI_API_KEY="",GEMINI_API_KEY="",INDIAN_KANOON_API_TOKEN="",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",PYTHONDONTWRITEBYTECODE="1")
import tempfile
tempfile.gettempdir()
assert shutil.disk_usage(root).free>4.1*2**30
attempts=[]
def guard(e,a):
 if e in ('socket.connect','socket.getaddrinfo','socket.sendto'):
  attempts.append(e)
  raise OSError('offline')
 if e=='sqlite3.connect' and str(a[0])!=':memory:' and 'immutable=1' not in str(a[0]):raise PermissionError('db guard')
 if e=='open' and not isinstance(a[0],int) and a[2] & (os.O_CREAT|os.O_RDWR|os.O_WRONLY|os.O_TRUNC) and not P(a[0]).resolve().is_relative_to(root/'evaluation/raw_outputs') and str(a[0]).lower() not in ('nul','/dev/null'):raise PermissionError('write guard')
sys.addaudithook(guard)
import sqlalchemy as sa
from sqlalchemy.orm import Session
from app.services import hybrid_search
from app.services.citation_service import citation_service
from app.services.citizen_chat_service import answer_turn
from app.schemas.citizen_chat import CitizenChatRequest
def connect():
 c=sqlite3.connect((root/'evaluation/snapshots/phase1_baseline.db').as_uri()+'?immutable=1',uri=True)
 c.execute('pragma temp_store=memory')
 c.execute('pragma query_only=1')
 return c
db=Session(sa.create_engine('sqlite://',creator=connect))
qs=rows('D07_retrieval90.csv')
import datetime,statistics,re
from collections import Counter
import torch
random.seed(42)
torch.manual_seed(42)
torch.set_num_threads(1)
out=root/'evaluation/raw_outputs/B0'
out.mkdir(exist_ok=True)
if 'datasets' not in sys.argv:
 out=out/'services'
 out.mkdir(exist_ok=True)
 # Same underlying Phase I translator, co-located to avoid a second torch runtime.
 from app.services import cached_translation_service as ct
 ct.translation_service=ct.local_translation_service
def record(bl,uid,lang,fn,query=None,**meta):
 path=out/('B0_'+bl+'.jsonl')
 if path.exists() and any(json.loads(line)['id']==uid for line in path.read_text(encoding='utf8').splitlines()):return
 assert shutil.disk_usage(root).free>4.05*2**30
 t=time.perf_counter()
 attempts.clear()
 item=dict(id=uid,lang=lang,query=query,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),**meta)
 try:
  value=fn()
  item['output']=value.model_dump(mode='json') if hasattr(value,'model_dump') else value
 except Exception as ex:
  item['error']=type(ex).__name__+': '+str(ex)[:240]
  db.rollback()
 item.update(seconds=time.perf_counter()-t,blocked_network_events=list(attempts),external_sent=0)
 with (out/('B0_'+bl+'.jsonl')).open('a',encoding='utf8') as stream:
  print(json.dumps(item,default=str,ensure_ascii=False),file=stream)
 return item
def retrieve(q,source='local'):
 x=hybrid_search.retrieve(db,q,source=source)
 for i,d in enumerate(x['results'],1):
  d['rank']=i
  for key in list(d):
   if key not in ('rank','title','id','external_id','doc_id','display_document_type','match_kind','retrieval_score','similarity','source_url','matched_terms'):del d[key]
 return x
def run():
 for q in sorted(qs,key=lambda x:x['language']!='en'):
  l=q['language']
  if l!='en':torch.set_num_threads(4)
  record(dict(en='BL01',ta='BL02',hi='BL03')[l],q['instance_id'],l,lambda:retrieve(q['query']),q['query'],reference=q['intent_id'])
 print('retrieval finished')
 for q in rows('D07_citation15.csv'):
  s=q['unverified_hypothesis']
  record('BL05',q['id'],'en',lambda:citation_service.find(db,s),s,reference=q['retrieval_intent'])
 print('citation finished')
 for q in rows('D07_assistant30.csv'):
  s,l=q['prompt'],q['language']
  record('BL07',q['instance_id'],l,lambda:answer_turn(db,CitizenChatRequest(question=s,locale=l,response_language=l)),s,reference=q['scenario_id'])
 print('assistant finished')
 from app.services import indian_kanoon_service as ik
 from app.services.ik_transport import SourceUnavailable
 original=ik.search_judgments
 calls=[]
 def outage(*a,**kw):
  calls.append(1)
  raise SourceUnavailable('sourceUnavailable')
 try:
  for mode in ['local','disabled','unavailable']:
   if mode=='unavailable':ik.search_judgments=outage
   for q in qs:
    if q['language']!='en':continue
    calls.clear()
    record('BL09',q['instance_id']+'-'+mode,'en',lambda:retrieve(q['query'],'local' if mode=='local' else 'all'),q['query'],mode=mode,simulated_calls=calls)
 finally:ik.search_judgments=original

if __name__=='__main__':
 if 'smoke' in sys.argv: print(retrieve(qs[0]['query']))
 elif 'datasets' in sys.argv:
  from b0_samples import samples
  samples(root,rows,record)
 else:
  run()
