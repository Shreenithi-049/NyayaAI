"""Local-only B1 pilot. Importing this module opens no DB and loads no encoder."""
import threading,uuid
import argparse,ast,ctypes,hashlib,json,math,os,re,shutil,sqlite3,sys,time
from pathlib import Path
from types import SimpleNamespace
from contextlib import closing,contextmanager

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
DATA=HERE/'data'
BASE=DATA/'retrieval/b1'
DB=BASE/'database/b1.sqlite'
SERV=ROOT/'backend_fastapi/app/services'
REPORT=ROOT/'evaluation/reports/a2'
INV=REPORT/'A2_11_B1_ELIGIBILITY_INVENTORY.csv'
PILOT=BASE/'pilot/selection.json'
CONFIG=BASE/'configuration/baseline.json'
HAND=BASE/'manifests/handoff.json'
MODEL='BAAI/bge-m3'
VARIANT='B1-P1-local-5617a9f6'
YES='ELIGIBLE_FOR_ISOLATED_RESEARCH'
G=1024**3
M=1024**2

def require(ok,why):
    if not ok:raise ValueError(why)

def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()

def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def read(p):
    return json.loads(p.read_text(encoding='utf8'))

def fingerprint(obj):
    return sha(json.dumps(obj,sort_keys=True))

def offline():
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',
                      TOKENIZERS_PARALLELISM='false',CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1')

def resources():
    b=ctypes.create_string_buffer(64)
    ctypes.c_ulong.from_buffer(b).value=64
    require(ctypes.windll.kernel32.GlobalMemoryStatusEx(b),'memory unavailable')
    mem=ctypes.c_uint64.from_buffer(b,16).value
    counters=ctypes.create_string_buffer(80)
    ctypes.c_ulong.from_buffer(counters).value=80
    ok=ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),counters,80)
    return dict(ram=mem,disk=shutil.disk_usage(DATA).free,peak_ws=ctypes.c_size_t.from_buffer(counters,8).value if ok else None,
                working=ctypes.c_size_t.from_buffer(counters,16).value if ok else None,
                db=DB.stat().st_size if DB.exists() else 0,
                temporary=sum(p.stat().st_size for p in DB.parent.glob('b1.sqlite-*')))

def guard(floor=6,measurement=None):
    x=measurement or resources()
    require(not _breach,'resource monitor stop')
    require(math.isfinite(floor) and floor>=2 and x['ram']>=floor*G,'RAM threshold')
    require(x['disk']>=8*G+128*M,'disk guard')
    require(x['db']+x['temporary']<128*M,'pilot workspace guard')
    return x

_breach=[]

def watch(stop,floor):
    while not stop.wait(3):
        try:
            guard(floor)
            event('sample')
        except Exception as exc:
            _breach.append(str(exc))
            return

RELEASE=REPORT/'A2_11_EXECUTION_V2.json'
LEGACY_PIN='62261373e6b942f7bd174221c42b8cb4d4a7376cf547ec844226d8bf87775199'
_lock=threading.Lock()
_context={}

def begin(stage,authorization,cfg):
    global _context,_start,_wall,_cpu
    _start=time.perf_counter()
    _wall=time.time()
    _cpu=time.process_time()
    _context=dict(run_id=uuid.uuid4().hex,stage=stage,authorization=authorization,
                  config=cfg,infrastructure=digest(Path(__file__)))

def elapsed(t):
    return time.perf_counter()-t

def event(kind,**data):
    with _lock:
        record=dict(_context,**data)
        record.update(at=time.time(),kind=kind,resources=resources(),elapsed_s=elapsed(_start),
                      wall_s=time.time()-_wall,cpu_s=time.process_time()-_cpu)
        with (BASE/'logs/events-v2.jsonl').open('a',encoding='utf8') as f:
            f.write(json.dumps(record)+'\n')

def validate_path(path):
    p=Path(path)
    require(p.is_absolute() and p==DB and p.resolve()==DB and DB.parent.resolve()==DB.parent,'isolated path only')
    for f in [p,*p.parent.glob(p.name+'-*')]:
        require(not f.is_symlink() and (not f.exists() or f.stat().st_nlink==1 and f.resolve()==f),'linked database')
    return p

def connect(path,mode='ro'):
    require(mode in ('ro','rw','rwc'),'mode')
    p=validate_path(path)
    if mode=='rwc':require(not p.exists(),'already initialized')
    db=sqlite3.connect(p.as_uri()+'?mode='+mode,uri=True)
    db.row_factory=sqlite3.Row
    db.execute('pragma foreign_keys=on')
    db.execute('pragma temp_store=memory')
    if mode=='ro':db.execute('pragma query_only=on')
    if mode!='rwc':require(db.execute('pragma application_id').fetchone()[0]==21101,'foreign DB')
    return db

SCHEMA="""
PRAGMA application_id=21101;
CREATE TABLE legal_documents(
 id INTEGER PRIMARY KEY,stable_id TEXT NOT NULL UNIQUE,source_file TEXT NOT NULL UNIQUE,
 source TEXT NOT NULL,document_url TEXT NOT NULL UNIQUE,external_id TEXT,uploaded_by TEXT,
 title TEXT NOT NULL,case_name TEXT,court TEXT,year INTEGER,citation TEXT,category TEXT,document_type TEXT,
 judgment_text TEXT,extracted_text TEXT,description TEXT,summary TEXT,detected_language TEXT,
 embedding TEXT,multilingual_embedding TEXT,indexing_status TEXT NOT NULL,
 pdf_sha TEXT NOT NULL UNIQUE,body_sha TEXT NOT NULL UNIQUE,config TEXT NOT NULL,eligibility TEXT NOT NULL,
 provenance TEXT NOT NULL,chunk_count INTEGER NOT NULL);
CREATE TABLE multilingual_index(
 id INTEGER PRIMARY KEY,document_id INTEGER NOT NULL REFERENCES legal_documents(id),stable_chunk TEXT UNIQUE NOT NULL,
 chunk_index INTEGER NOT NULL,chunk_text TEXT NOT NULL,content_hash TEXT NOT NULL,
 start_char INTEGER,end_char INTEGER,source_spans TEXT NOT NULL,document_language TEXT NOT NULL,
 model_name TEXT NOT NULL,embedding_dim INTEGER NOT NULL,embedding_id TEXT UNIQUE NOT NULL,
 embedding_vector TEXT,vector_sha TEXT,indexed_at REAL,UNIQUE(document_id,chunk_index,model_name));
CREATE INDEX by_doc ON multilingual_index(document_id);
"""
def initialize(path):
    with closing(connect(path,'rwc')) as db:
        db.executescript(SCHEMA)
        require(db.execute('pragma integrity_check').fetchone()[0]=='ok','schema')

def allowed(row):
    return (row['batch'] in ('1','2','3','4','5') and row['partition']=='expansion' and
            row['decision']==YES and row['duplicate']=='no_match' and row['status']=='TECHNICALLY_ADMITTED_PROVISIONAL'
            and not any(row[x] for x in ['sensitivity','technical_review','conflicts']) and row['research']=='conditional')

def text_functions():
    from scalability import chunk_functions
    return chunk_functions()

def prepare(row):
    require(allowed(row),'excluded')
    path=ROOT/row['pdf']
    require(path.resolve().is_relative_to((DATA/'expansion').resolve()) and path.stem==row['document_id']
            and digest(path)==row['pdf_sha256'],'PDF provenance')
    import fitz
    with fitz.open(path) as f:pages=[page.get_text() for page in f]
    env=text_functions()
    raw='\n'.join(pages).strip()
    require(len(raw)>=300 and sum(x.isalpha() for x in raw)>=len(raw)*.4 and raw.count('\ufffd')<=len(raw)*.01,'quarantine')
    text=env['_best_text'](SimpleNamespace(judgment_text=env['clean_judgment_text'](raw)))
    chunks=env['_chunk_text'](text)
    # Exact physical-page spans in the immutable PDF extraction. No guessed raw offsets after cleanup.
    refs=[]
    pos=0
    for page,source in enumerate(pages,1):
        part=env['clean_judgment_text'](source)
        if not part:continue
        at=text.find(part,pos)
        require(at>=0,'page mapping quarantine')
        refs.append((page,at,at+len(part),len(source),sha(source)))
        pos=at+len(part)
    mapping=[]
    for i,c in enumerate(chunks):
        start=i*5500
        end=start+len(c)
        require(text[start:end]==c,'chunk shift')
        spans=[(p,0,n,h,max(start,b),min(end,z)) for p,b,z,n,h in refs if b<end and z>start]
        require(spans,'empty page mapping')
        mapping.append((start,c,spans))
    return text,mapping

def vector(v,n):
    require(isinstance(v,list) and len(v)==n and all(type(x) in (int,float) and abs(x)<=1.00001 and math.isfinite(x) for x in v)
            and n in (384,1024) and abs(math.hypot(*v)-1)<=1e-5,'invalid vector')
    return json.dumps(v,allow_nan=False)

def chunk_key(k,i,c):
    return sha(f'{k}|{i}|{sha(c)}')

def inspect_doc(db,k,cfg):
    d=db.execute('select * from legal_documents where stable_id=?',(k,)).fetchone()
    require(d and d['config']==cfg and d['eligibility']==YES and sha(d['judgment_text'])==d['body_sha'],'document alignment')
    rows=db.execute('select * from multilingual_index where document_id=? order by chunk_index',(d['id'],)).fetchall()
    require(len(rows)==d['chunk_count']>0,'incomplete ingestion')
    pending=[]
    for i,r in enumerate(rows):
        c=r['chunk_text']
        require(r['chunk_index']==i and r['content_hash']==sha(c) and r['stable_chunk']==chunk_key(k,i,c)
                and r['start_char']==i*5500 and r['end_char']==i*5500+len(c)
                and d['judgment_text'][i*5500:i*5500+6000]==c and r['embedding_id']==sha(r['stable_chunk']+cfg)
                and r['embedding_dim']==1024 and r['model_name']==MODEL,'checkpoint mismatch')
        v=r['embedding_vector']
        require((v is None)==(r['indexed_at'] is None),'timestamp mismatch')
        if v is None:
            require(r['vector_sha'] is None,'missing vector')
            pending.append(r)
        else:
            require(sha(v)==r['vector_sha'] and vector(json.loads(v),1024)==v,'invalid checkpoint')
    require(d['indexing_status'] in ('partial','completed'),'invalid state')
    if d['embedding'] is not None:vector(json.loads(d['embedding']),384)
    require(d['multilingual_embedding']==rows[0]['embedding_vector'],'chunk zero')
    require((d['indexing_status']=='completed')==(not pending and bool(d['embedding'])),'status mismatch')
    return d,pending

def ingest(db,row,text,mapping,cfg):
    require(allowed(row) and text and mapping,'ineligible')
    k=row['document_id']
    if db.execute('select 1 from legal_documents where stable_id=?',(k,)).fetchone():
        d,_=inspect_doc(db,k,cfg)
        require(d['document_url']==row['source_url'] and d['source']=='dattam_supreme' and json.loads(d['provenance'])==row,'provenance drift')
        stored=db.execute('select source_spans from multilingual_index where document_id=? order by chunk_index',(d['id'],))
        require([x[0] for x in stored]==[json.dumps(x[2]) for x in mapping],'mapping drift')
        require((d['pdf_sha'],d['body_sha'],d['chunk_count'],d['source_file'])==
                (row['pdf_sha256'],sha(text),len(mapping),row['provider_key']),'resume drift')
        return False
    with db:
        doc=db.execute("""insert into legal_documents(stable_id,source_file,source,document_url,title,case_name,court,
            year,citation,category,document_type,judgment_text,description,detected_language,indexing_status,pdf_sha,
            body_sha,config,eligibility,provenance,chunk_count) values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (k,row['provider_key'],'dattam_supreme',row['source_url'],row['title'],row['title'],row['court'],int(row['year']),
             row['citation'],'JUDGMENT','judgment',text,text[:400],'en','partial',row['pdf_sha256'],sha(text),cfg,YES,
             json.dumps(row),len(mapping))).lastrowid
        for i,(b,c,spans) in enumerate(mapping):
            ck=chunk_key(k,i,c)
            db.execute("""insert into multilingual_index(document_id,stable_chunk,chunk_index,chunk_text,content_hash,
                start_char,end_char,source_spans,document_language,model_name,embedding_dim,embedding_id)
                values(?,?,?,?,?,?,?,?,?,?,?,?)""",(doc,ck,i,c,sha(c),b,b+len(c),json.dumps(spans),'en',MODEL,1024,sha(ck+cfg)))
        inspect_doc(db,k,cfg)
    return True

@contextmanager
def transaction(db):
    """Measure SQLite commit separately and roll back on interruption."""
    timing={}
    started=time.perf_counter()
    try:
        yield timing
        t=time.perf_counter()
        db.commit()
        timing.update(commit_s=elapsed(t),transaction_s=elapsed(started))
    except BaseException:
        db.rollback()
        raise


def commit_chunk(db,r,v):
    t=time.perf_counter()
    encoded=vector(v,1024)
    validation=elapsed(t)
    with transaction(db) as timing:
        cur=db.execute('update multilingual_index set embedding_vector=?,vector_sha=?,indexed_at=? where embedding_id=? and embedding_vector is null',
                       (encoded,sha(encoded),time.time(),r['embedding_id']))
        require(cur.rowcount==1,'duplicate embedding')
        if r['chunk_index']==0:db.execute('update legal_documents set multilingual_embedding=? where id=?',(encoded,r['document_id']))
        db.execute("""update legal_documents set indexing_status='completed' where id=? and embedding is not null
            and not exists(select 1 from multilingual_index where document_id=? and embedding_vector is null)""",(r['document_id'],r['document_id']))


    return dict(validation_s=validation,**timing)

def commit_mini(db,k,cfg,v):
    t=time.perf_counter()
    value=vector(v,384)
    validation=elapsed(t)
    with transaction(db) as timing:
        cur=db.execute("""update legal_documents set embedding=?, indexing_status='completed'
                          where stable_id=? and embedding is null and indexing_status='partial'""",(value,k))
        require(cur.rowcount==1,'duplicate MiniLM')
        inspect_doc(db,k,cfg)
    return dict(validation_s=validation,**timing)

def checkpoint(db,row,sel,cfg):
    body,mapping=prepare(row)
    require(sha(body)==sel['body_sha'] and len(mapping)==sel['chunks'],'preprocessing drift')
    ingest(db,row,body,mapping,cfg)
    return inspect_doc(db,sel['document_id'],cfg)

def complete(doc,pending):
    return not pending and doc['embedding'] is not None and doc['indexing_status']=='completed'

def limits(stage,docs,chunks,batch):
    require(stage in ('trial','pilot'),'stage')
    d,n=(1,10) if stage=='trial' else (5,50)
    require(1<=docs<=d and 1<=chunks<=n and 1<=batch<=4,'pilot limits')

def verify_inputs(pin,weights):
    require(digest(HAND)==pin,'untrusted handoff')
    h=read(HAND)
    for name,target in h['references'].items():
        require(digest(ROOT/name)==target,name)
    config=read(CONFIG)
    require(fingerprint(config)==h['fingerprint'] and config['variant']==VARIANT,'config drift')
    for name,target in config['sources'].items():require(digest(ROOT/name)==target,name)
    if weights:
        from importlib.metadata import version
        for lib,v in config['versions'].items():require(version(lib)==v,lib+' drift')
        for entry in config['models'].values():
            path=Path(entry['path'])
            require({str(p.relative_to(path)):digest(p) for p in path.rglob('*') if p.is_file() and p.name!='README.md'}==entry['files'],'checkpoint drift')
    return config

def schema(db):
    return fingerprint([tuple(r) for r in db.execute("select type,name,sql from sqlite_master order by name")])

def load_encoder(config,key,floor):
    before=guard(floor)
    t=time.perf_counter()
    offline()
    import torch
    from sentence_transformers import SentenceTransformer
    torch.set_num_threads(1)
    require(os.environ.get('HF_HUB_OFFLINE')=='1','network')
    path=Path(config['models'][key]['path'])
    require(path.is_absolute() and path.is_dir(),'no local checkpoint')
    encoder=SentenceTransformer(str(path),device='cpu',trust_remote_code=False)
    require(encoder.get_sentence_embedding_dimension()==(1024 if key=='bge' else 384),'dimension')
    require(encoder.max_seq_length==config['models'][key]['sequence']['max_seq_length'],'sequence')
    require(str(next(encoder.parameters()).dtype)=='torch.float32','precision')
    event('model_loaded',key=key,before=before,seconds=time.perf_counter()-t)
    guard(floor)
    return encoder

def run(dbpath,stage,docs,chunks,batch=1,execute=False,authorization='',pin='',ram=6,stop_ram=2):
    import csv
    validate_path(dbpath)
    limits(stage,docs,chunks,batch)
    require(ram>=6 and stop_ram>=2 and ram>=stop_ram,'RAM configuration')
    if execute:
        require(authorization==VARIANT+'-'+stage and pin,'separate provisional authorization required')
        guard(ram)
    trusted=pin or RELEASE.with_suffix('.sha256').read_text().strip()
    require(digest(RELEASE)==trusted,'execution pin')
    release=read(RELEASE)
    require(release['runner_sha256']==digest(Path(__file__)) and release['legacy_pin']==LEGACY_PIN,'release drift')
    config=verify_inputs(LEGACY_PIN,execute)
    require(fingerprint(config)==release['algorithm'],'algorithm drift')
    cfg=fingerprint(config)
    with INV.open(encoding='utf8',newline='') as f:rows={r['document_id']:r for r in csv.DictReader(f)}
    selection=read(PILOT)[:docs]
    require(len(selection)==docs and all(allowed(rows[x['document_id']]) for x in selection),'pilot selection')
    with closing(connect(dbpath,'rw' if execute else 'ro')) as db:
        require(schema(db)==read(HAND)['schema'],'schema drift')
        keys=[x['document_id'] for x in selection]
        present={r[0] for r in db.execute('select stable_id from legal_documents')}
        require(present<=set(keys),'other documents')
        require(not db.execute('pragma foreign_key_check').fetchone(),'orphan')
        for sel in selection:
            k=sel['document_id']
            if k in present:
                state=checkpoint(db,rows[k],sel,cfg)
                if stage=='pilot' and k==keys[0]:require(complete(*state),'trial first')
        if stage=='pilot':require(keys[0] in present,'trial first')
        done=db.execute('select count(*) from multilingual_index where embedding_vector is not null').fetchone()[0]
        print(stage,'authorized capacity',docs,chunks,'already embedded',done,'resources',resources())
        if not execute:return
        remaining=chunks-done
        require(remaining>=0,'prior checkpoint exceeds limit')
        encoder=None
        guard(ram)
        starts={}
        for sel in selection:
            k=sel['document_id']
            guard(stop_ram)
            starts[k]=time.perf_counter()
            event('document_start',document=k)
            row=rows[k]
            try:
                doc,pending=checkpoint(db,row,sel,cfg)
                event('checkpoint',document=k,seconds=elapsed(starts[k]),pending=len(pending))
            except (ValueError,sqlite3.IntegrityError) as e:
                event('quarantine_stop',document=k,error=str(e))
                raise
            if complete(doc,pending):
                event('document_finish',document=k,reused=True,seconds=elapsed(starts[k]))
                continue
            if not pending:continue
            if not remaining:break
            if encoder is None:
                guard(ram)
                encoder=load_encoder(config,'bge',stop_ram)
            for start in range(0,len(pending),batch):
                if not remaining:break
                group=pending[start:start+min(batch,remaining)]
                guard(stop_ram)
                data=[r['chunk_text'][:8000] for r in group]
                if len(data)==1:data=[data[0].strip()]
                ids=[r['embedding_id'] for r in group]
                event('batch_start',document=k,chunks=ids)
                t=time.perf_counter()
                token_counts=[len(encoder.tokenizer(x,truncation=False)['input_ids']) for x in data]
                t=time.perf_counter()
                count_s=elapsed(t)
                t=time.perf_counter()
                cpu=time.process_time()
                output=encoder.encode(data,batch_size=batch,normalize_embeddings=True,show_progress_bar=False)
                seconds=elapsed(t)
                cpu_s=time.process_time()-cpu
                guard(stop_ram)
                require(len(output)==len(group),'batch count')
                for r,v in zip(group,output):
                    guard(stop_ram)
                    timing=commit_chunk(db,r,v.tolist())
                    event('chunk_commit',document=k,chunk=r['embedding_id'],**timing)
                    remaining-=1
                event('bge',document=k,chunks=ids,count_tokens_s=count_s,cpu_s_batch=cpu_s,seconds=seconds,tokens=token_counts,rate=len(group)/max(seconds,1e-9),
                      dimension=1024,valid=True,left=remaining)
            if not remaining:break
        if encoder is not None:
            import gc
            del encoder
            gc.collect()
        mini=None
        for k in keys:
            if not db.execute('select 1 from legal_documents where stable_id=?',(k,)).fetchone():continue
            doc,pending=inspect_doc(db,k,cfg)
            if pending or doc['embedding']:continue
            if k not in starts:
                starts[k]=time.perf_counter()
                event('document_start',document=k)
            if mini is None:
                guard(stop_ram+0.5)
                mini=load_encoder(config,'mini',stop_ram)
            guard(stop_ram)
            t=time.perf_counter()
            cpu=time.process_time()
            output=mini.encode(doc['judgment_text'][:8000],show_progress_bar=False)
            seconds=elapsed(t)
            cpu_s=time.process_time()-cpu
            guard(stop_ram)
            timing=commit_mini(db,k,cfg,output.tolist())
            event('mini',document=k,seconds=seconds,cpu_s_batch=cpu_s,**timing)
            event('document_finish',document=k,reused=False,seconds=elapsed(starts[k]))
        guard(stop_ram)
        for k in starts:
            doc,pending=inspect_doc(db,k,cfg)
            if not complete(doc,pending):
                event('document_partial',document=k,pending=len(pending),seconds=elapsed(starts[k]))
        total=db.execute("select count(*) from legal_documents where indexing_status='completed'").fetchone()[0]
        event('summary',completed=total,planned=docs,smoke_candidate=total==docs)
        print('complete',total,'of',docs)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--db',required=True,type=lambda x:Path(x).absolute())
    p.add_argument('--stage',choices=['trial','pilot'],default='trial')
    for key,n in [('docs',1),('chunks',10),('batch',1),('ram',6),('stop-ram',2)]:
        p.add_argument('--'+key,default=n,type=int)
    p.add_argument('--authorization',default='')
    p.add_argument('--pin',default='')
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--execute',action='store_true')
    mode.add_argument('--dry-run',action='store_true')
    args=vars(p.parse_args())
    args.pop('dry_run')
    args['dbpath']=args.pop('db')
    validate_path(args['dbpath'])
    if args['execute']:
        import threading
        from common import exclusive
        require(args['authorization']==VARIANT+'-'+args['stage'] and args['pin'],'approval required')
        require(args['ram']>=6 and 2<=args['stop_ram']<=args['ram'],'RAM configuration')
        guard(args['ram'])
        with exclusive(BASE/'checkpoints/runner'):
            begin(args['stage'],args['authorization'],fingerprint(read(CONFIG)))
            event('start',batch=args['batch'],pin=args['pin'])
            stop=threading.Event()
            monitor=threading.Thread(target=watch,args=(stop,args['stop_ram']),daemon=True)
            monitor.start()
            outcome='failed'
            try:
                run(**args)
                outcome='returned'
            except (Exception,KeyboardInterrupt) as error:
                outcome='interrupted' if isinstance(error,KeyboardInterrupt) else 'failed'
                event('stopped',error=type(error).__name__,detail=str(error)[:240])
                raise
            finally:
                stop.set()
                monitor.join()
                event('finish',outcome=outcome,breach=_breach)
                if outcome=='returned':require(not _breach,'monitor stop')
    else:run(**args)
