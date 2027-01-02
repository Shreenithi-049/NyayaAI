from pathlib import Path as P
import json,hashlib,csv,collections,shutil,os,sys
B=P('evaluation/benchmarks')
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''):h.update(block)
 return h.hexdigest()
def rows(f):return list(csv.DictReader((B/f).open(encoding='utf-8-sig')))
p=B/'review/A1_5_GROUND_TRUTH_PACKAGE.json'
o=json.loads(p.read_text(encoding='utf8'))
print(sha(p),shutil.disk_usage('.').free)
for file,h in o['input_sha256'].items():assert sha(P(file))==h,file
for key,file,field in [('references','retrieval90','query'),('assistant','assistant30','prompt')]:
 a=rows('D07_'+file+'.csv');assert sorted((i['instance_id'],i[field],k) for k,v in o[key].items() for i in v['instances'])==sorted((x['instance_id'],x[field],x.get('intent_id',x.get('scenario_id'))) for x in a)
 print(key,len(o[key]),len(a))
for x in rows('D07_citation15.csv'):
 v=o['propositions'][x['id']];assert (v['intent_id'],v['hypothesis'])==(x['retrieval_intent'],x['unverified_hypothesis'])
for section in ['references','assistant','propositions','judgments','passages','summaries']:
 a=o[section];print(section,len(a))
 for v in a if isinstance(a,list) else a.values():
  assert v['eligible_for_scoring'] is False
  for k in ['statute_passage_ids','judgment_ids','proposed_evidence_ids','evidence_ids']:
   assert all(i in o['passages'] or i in o['judgments'] for i in v.get(k,[]))
assert all(x['source'] in o['sources'] for x in o['passages'].values())
assert [x['id'] for x in rows('D04_summ10.csv')]==[x['id'] for x in o['summaries']]
print(collections.Counter(x['proposed_relevance'] for x in o['references'].values()),o['policy']['reviewers'])
for k in ['passages','judgments']:print(collections.Counter(x['status'] for x in o[k].values()))
back=P('../NyayaAI_Backups/Baseline_2026_12_27')
app=P('backend_fastapi/app')
print('backup diff',[str(f) for f in app.rglob('*.py') if not (back/'Project_source'/f).exists() or sha(f)!=sha(back/'Project_source'/f)][:8])
for f in [P('backend_fastapi/nyayaai.db'),P('evaluation/snapshots/phase1_baseline.db')]:print(f,sha(f))

import datetime,platform,subprocess,importlib.metadata as meta,sqlite3
e=P('evaluation')
metrics=e/'metrics'
assert shutil.disk_usage('.').free>4.05*2**30
def git(*args):return subprocess.check_output(['git',*args],text=True).strip()
gitrev=git('rev-parse','HEAD')
assert gitrev=='e48ed7dee65457c71f305ff5688ed5d3f4c9b41c'
assert not git('diff','HEAD','--','backend_fastapi/app')
models=list(P('backend_fastapi/module2_local').glob('*/*/model.safetensors'))
tree=back/'Project_source'
code=sorted(app.rglob('*.py'))
assert all(sha(f)==sha(tree/f) for f in code+models)
def treehash(paths):return hashlib.sha256(json.dumps([(str(f),sha(f)) for f in paths]).encode()).hexdigest()
prod=P('backend_fastapi/nyayaai.db')
snap=e/'snapshots/phase1_baseline.db'
assert sha(prod)==sha(tree/prod)
def logical(f):
 assert not P(str(f)+'-wal').exists() or not P(str(f)+'-wal').stat().st_size
 db=sqlite3.connect(f.resolve().as_uri()+'?immutable=1',uri=True)
 db.execute('pragma temp_store=memory')
 h=hashlib.sha256()
 for (t,) in db.execute("select name from sqlite_master where type='table' order by name"):
  for row in db.execute('select * from "'+t+'"'):h.update(repr(row).encode())
 print('corpus',db.execute('select count(*) from legal_documents').fetchone())
 db.close()
 return h.hexdigest()
assert logical(snap)==logical(prod)=='364354ccc55636f143e13b5663a18d4b16d7cf4e01f1d4e5e7e757dc330af936'
datasets={}
for x in csv.DictReader((e/'datasets/DATASET_CHECKSUMS.csv').open(encoding='utf-8-sig')):
 path=x['path']
 if '/lmt/' in path or '/summ/test-' in path or path.endswith('/NER_TEST_JUDGEMENT.json'):
  assert sha(P(path))==x['sha256']
  datasets[path]=x['sha256']
assert len(datasets)==5
cached=[]
for model in ['BAAI--bge-m3','ai4bharat--indictrans2-en-indic-dist-200M','ai4bharat--indictrans2-indic-en-dist-200M']:
 cache=P.home()/'.cache/huggingface/hub'/('models--'+model)
 for x in (cache/'snapshots').glob('*/*'):
  if x.suffix in ['.bin','.safetensors','.json','.model'] and x.is_file():cached.append(x)
config=dict(system='B0',revision=gitrev,checked_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),cpu=platform.processor(),threads=os.cpu_count(),platform=platform.platform(),python=sys.version,packages={k:meta.version(k) for k in ['torch','transformers','sentence-transformers','pyarrow','SQLAlchemy','numpy']},free_bytes=shutil.disk_usage('.').free,seed=42,model='BAAI/bge-m3',index='SQLite stored vectors included in database digest. No FAISS index identified.',isolation='immutable snapshot, no API credentials, socket guard, CPU. Service calls bypass HTTP and persistence. IndicTrans2 co-located for services.',app_py_tree_sha256=treehash(code),matched_backup_files=len(code+models)+1,logical_rows_sha256=logical(snap),source_datasets=datasets,inputs={**o['input_sha256'],**{str(f):sha(f) for f in [p,prod,snap,tree/prod,*models,*cached,*B.glob('D*.csv'),*P('evaluation/scripts').glob('b0*.py')]}})
config['protocol']=dict(K=[5,10],ner='module2_local/opennyai-760ae7d1/ner',summary='pdf_processor.generate_summary',translation='IndicTrans2 via translation_service. First 11 LMT outputs one thread. Remainder four threads, 100s deadline. Service process starts with one thread and requests four from first non-English query.',controls=['local','disabled','simulated sourceUnavailable'],external_paid=False,access='OpenNyAI and IL-TUR confirmed by user',bench='A1.4-review.1',torch_seed=42)
config['inputs']['evaluation/scripts/b0_annotations.json']=sha(P('evaluation/scripts/b0_annotations.json'))
config['inputs'][str(e/'datasets/DATASET_CHECKSUMS.csv')]=sha(e/'datasets/DATASET_CHECKSUMS.csv')
config['backup_sha256']={str(tree/f):sha(tree/f) for f in models}
config['pilot_files_excluded']={str(f):sha(f) for folder in [e/'raw_outputs',e/'raw_outputs/B0'] for f in folder.glob('B0_BL0[123].jsonl')}
config['runtime_intervals']={}
for f in (e/'raw_outputs/B0').rglob('*.jsonl'):
 if str(f) in config['pilot_files_excluded']:continue
 starts=[json.loads(line)['utc'] for line in f.read_text(encoding='utf8').splitlines()]
 if starts:config['runtime_intervals'][str(f)]=dict(first_start=min(starts),last_start=max(starts))
target=metrics/'PHASE1_BASELINE_CONFIGURATION.json'
if target.exists():
 old=json.loads(target.read_text())
 assert old['app_py_tree_sha256']==config['app_py_tree_sha256']
 config['previous_script_hashes']=old.get('previous_script_hashes',{k:v for k,v in old['inputs'].items() if k.endswith('.py')})
 for name,h in old['inputs'].items():
  if not name.endswith('.py'):assert config['inputs'][name]==h
 config['prior_check_utc']=old.get('prior_check_utc',old['checked_utc'])
target.write_text(json.dumps(config,indent=2),encoding='utf8')
print('verified',len(cached))
