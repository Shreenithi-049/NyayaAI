"""Offline B1 workload and bounded, separately authorized shard execution."""
import argparse
import csv
import json
import time
from contextlib import closing
from pathlib import Path
import b1_v2 as v

PIN='e5ebb811beaa071a869079ecdb2381d6dafab365beeeb0accae22c2387903f05'
INDEX=v.REPORT/'A2_11_REMAINING_WORKLOAD_INVENTORY.csv'
ROOT=v.BASE/'batches_v3'
PILOT=v.DB
CFG=v.read(v.RELEASE)['algorithm']
FINAL=v.REPORT/'A2_11_FINAL_HANDOFF.json'


def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def verify(weights=False):
    v.require(v.digest(v.RELEASE)==PIN,'V2 release')
    h=v.read(v.RELEASE)
    v.require(v.digest(Path(v.__file__))==h['runner_sha256'] and
              v.digest(PILOT)==h['database_sha256'],'runner or pilot drift')
    v.require(v.fingerprint(v.verify_inputs(v.LEGACY_PIN,weights))==CFG,'configuration')


def build():
    verify()
    import fitz
    from types import SimpleNamespace
    env=v.text_functions()
    out=[]
    with closing(v.connect(PILOT)) as db:
        for r in rows(v.INV):
            k=r['document_id']
            x=dict(document_id=k,pdf_sha256=r['pdf_sha256'],config=CFG,state='excluded',
                   reason=r['deferral'] or r['decision'],body_sha='',chunks=0,chunk_ids='',
                   completed=0,pending=0,missing_mini='',text_bytes=0)
            out.append(x)
            if not v.allowed(r):
                continue
            try:
                body,m=v.prepare(r)
                chunks=[c for _,c,_ in m]
                x.update(state='pending',reason=r['decision'])
            except ValueError as error:
                if str(error) not in ('page mapping quarantine','chunk shift','empty page mapping','quarantine'):
                    raise
                with fitz.open(v.ROOT/r['pdf']) as pdf:
                    raw='\n'.join(p.get_text() for p in pdf).strip()
                body=env['_best_text'](SimpleNamespace(judgment_text=env['clean_judgment_text'](raw)))
                chunks=env['_chunk_text'](body)
                x.update(state='quarantine',reason=str(error))
            ids=[v.chunk_key(k,i,c) for i,c in enumerate(chunks)]
            x.update(body_sha=v.sha(body),chunks=len(ids),chunk_ids=' '.join(ids),
                     pending=len(ids),missing_mini=1,text_bytes=len(body.encode()))
            if db.execute('select 1 from legal_documents where stable_id=?',(k,)).fetchone():
                d,p=v.inspect_doc(db,k,CFG)
                v.require(v.complete(d,p) and d['body_sha']==x['body_sha'] and len(ids)==d['chunk_count'],'pilot')
                x.update(state='complete',completed=len(ids),pending=0,missing_mini=0)
    with INDEX.open('x',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=out[0])
        w.writeheader()
        w.writerows(out)

from contextlib import contextmanager
import threading


@contextmanager
def shard(k):
    # Single-process CLI only. Never bind a caller-supplied path.
    v.require(v.re.fullmatch('sc-[0-9a-f]{64}',k),'identity')
    path=ROOT/k/'b1.sqlite'
    v.require(path.resolve()==path and ROOT.resolve()==ROOT,'batch path')
    old=v.DB
    v.DB=path
    try:
        yield v.validate_path(path)
    finally:
        v.DB=old


def check(db,x,r,prepare=False):
    k=x['document_id']
    v.require(v.schema(db)==v.read(v.RELEASE)['schema'] and
              db.execute('pragma integrity_check').fetchone()[0]=='ok' and
              not db.execute('pragma foreign_key_check').fetchone(),'shard integrity')
    ids=[a[0] for a in db.execute('select stable_id from legal_documents')]
    v.require(ids in ([],[k]),'unexpected document')
    if prepare:
        v.checkpoint(db,r,dict(document_id=k,body_sha=x['body_sha'],chunks=int(x['chunks'])),CFG)
    elif not ids:
        return
    d,p=v.inspect_doc(db,k,CFG)
    chunks=[a[0] for a in db.execute('select stable_chunk from multilingual_index order by chunk_index')]
    v.require(chunks==x['chunk_ids'].split() and d['body_sha']==x['body_sha'] and
              json.loads(d['provenance'])==r and d['pdf_sha']==x['pdf_sha256'] and
              d['document_url']==r['source_url'] and d['source_file']==r['provider_key'],'checkpoint drift')
    x.update(state='complete' if v.complete(d,p) else 'partial',completed=len(chunks)-len(p),
             pending=len(p),missing_mini=int(d['embedding'] is None))
    return d,p


def inventory(source,deep=False):
    items=rows(INDEX)
    v.require(len({x['document_id'] for x in items})==len(items)==len(source),'inventory')
    allowed_dirs={x['document_id'] for x in items if x['state']=='pending'}
    v.require(ROOT.resolve()==ROOT and all(p.name in allowed_dirs and p.is_dir() for p in ROOT.glob('*')),'unexpected shard')
    for x in items:
        k=x['document_id']
        r=source[k]
        v.require(x['config']==CFG and x['pdf_sha256']==r['pdf_sha256'] and
                  v.allowed(r)==(x['state']!='excluded'),'eligibility')
        for field in ('pending','completed','chunks','text_bytes','missing_mini'):
            x[field]=int(x[field] or 0)
        if x['state']=='pending':
            with shard(k) as path:
                if path.exists():
                    with closing(v.connect(path)) as db:
                        check(db,x,r)
                if deep:
                    body,m=v.prepare(r)
                    v.require(v.sha(body)==x['body_sha'] and
                              [v.chunk_key(k,i,c) for i,(_,c,_) in enumerate(m)]==x['chunk_ids'].split(),'source drift')
    return items


def plan(items,a):
    result=dict(documents=[],chunks=0,seconds=0,bytes=0,blocked=None)
    for x in items:
        if x['state'] not in ('partial','pending'):
            continue
        n=x['pending']
        seconds=round(60+24*n+int(x['missing_mini']))
        growth=512*1024+6*x['text_bytes']+96*1024*n
        if len(result['documents'])>=a.docs:
            break
        if (result['chunks']+n>a.chunks or result['seconds']+seconds>a.seconds or
            result['bytes']+growth>a.growth_mib*v.M or growth>=128*v.M):
            result['blocked']=x['document_id']
            break
        result['documents'].append(x['document_id'])
        result['chunks']+=n
        result['seconds']+=seconds
        result['bytes']+=growth
    selected=set(result['documents'])
    result['pending_by_document']={x['document_id']:[x['pending'],x['missing_mini']]
                                    for x in items if x['document_id'] in selected}
    result['authorization']=v.VARIANT+'-batch-'+v.fingerprint([CFG,result,
        [a.docs,a.chunks,a.seconds,a.growth_mib,a.ram,a.floor],v.digest(INDEX)])
    return result


def size():
    return sum(p.stat().st_size for p in ROOT.rglob('*') if p.is_file())


def process(db,x,r,models,guard):
    expected=x['pending'],x['missing_mini']
    guard()
    d,p=check(db,x,r,True)
    k=x['document_id']
    v.require((len(p),int(d['embedding'] is None))==expected,'stale plan')
    for row in p:
        guard()
        model=models('bge')
        text=row['chunk_text'][:8000].strip()
        guard()
        start=time.perf_counter()
        vector=model.encode([text],batch_size=1,normalize_embeddings=True,show_progress_bar=False)[0].tolist()
        duration=v.elapsed(start)
        guard()
        timing=v.commit_chunk(db,row,vector)
        v.event('chunk_commit',document=k,chunk=row['embedding_id'],encode_s=duration,**timing)
    if d['embedding'] is None:
        guard()
        mini=models('mini')
        guard()
        start=time.perf_counter()
        vector=mini.encode(d['judgment_text'][:8000],show_progress_bar=False).tolist()
        duration=v.elapsed(start)
        guard()
        timing=v.commit_mini(db,k,CFG,vector)
        v.event('mini',document=k,encode_s=duration,**timing)
    v.require(v.complete(*check(db,x,r)),'incomplete')


def execute(a,items,source,batch):
    v.require(batch['documents'] and a.authorization==batch['authorization'],'batch authorization')
    v.guard(a.ram)
    config=v.verify_inputs(v.LEGACY_PIN,True)
    v.guard(a.ram)
    ROOT.mkdir(exist_ok=True)
    v.require(v.resources()['disk']>=8*v.G+128*v.M+batch['bytes'],'disk forecast')
    before=size()
    deadline=time.monotonic()+a.seconds
    cache={}
    def guard():
        v.guard(a.floor)
        v.require(time.monotonic()<deadline,'duration budget')
        v.require(size()-before<a.growth_mib*v.M,'growth budget')
    def models(key):
        if key not in cache:
            guard()
            v.guard(a.ram if key=='bge' else a.floor+0.5)
            cache[key]=v.load_encoder(config,key,a.floor)
        return cache[key]
    stop=threading.Event()
    monitor=threading.Thread(target=v.watch,args=(stop,a.floor),daemon=True)
    v.begin('batch',a.authorization,CFG)
    v.event('start',plan=batch,scheduler=v.digest(Path(__file__)))
    monitor.start()
    count=done=0
    try:
        for k in batch['documents']:
            guard()
            v.require(a.growth_mib*v.M-(size()-before)>=512*1024,'growth headroom')
            x=next(y for y in items if y['document_id']==k)
            n=x['pending']
            with shard(k) as path:
                path.parent.mkdir(exist_ok=True)
                if not path.exists():
                    v.initialize(path)
                with closing(v.connect(path,'rw')) as db:
                    # Cap persistent growth even during a single native SQLite operation.
                    free=a.growth_mib*v.M-(size()-before)
                    page=db.execute('pragma page_size').fetchone()[0]
                    cap=min(64*v.M,path.stat().st_size+free)//page
                    v.require(free>0 and db.execute(f'pragma max_page_count={cap}').fetchone()[0]<=cap,'page cap')
                    process(db,x,source[k],models,guard)
            count+=1
            done+=n
            guard()
            elapsed=v.elapsed(v._start)
            v.event('progress',documents=count,chunks=done,rate=done/elapsed,
                    remaining_s=elapsed*(len(batch['documents'])-count)/count)
    except BaseException as error:
        v.event('stopped',reason=str(error),error=type(error).__name__,breach=v._breach)
        raise
    finally:
        stop.set()
        monitor.join()
        v.event('finish',documents=count,chunks=done,planned=len(batch['documents']),breach=v._breach)
    v.require(not v._breach,'monitor stop')
    print(json.dumps(dict(run=v._context['run_id'],documents=count,chunks=done)))


def parser():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['status','plan','execute','resume','verify','progress'])
    for name,value in [('docs',25),('chunks',2000),('seconds',60000),('growth-mib',512),('ram',6),('floor',2)]:
        p.add_argument('--'+name,type=int,default=value)
    p.add_argument('--authorization')
    return p


def main(argv=None):
    a=parser().parse_args(argv)
    v.require(min(a.docs,a.chunks,a.seconds,a.growth_mib)>0 and a.ram>=6 and 2<=a.floor<=a.ram,'limits')
    verify(a.action=='verify')
    sealed()
    return dispatch(a)


def sealed():
    h=v.read(FINAL)
    v.require(v.digest(FINAL)==FINAL.with_suffix('.sha256').read_text().strip(),'handoff')
    for name,pin in h['references'].items():
        v.require(v.digest(v.ROOT/name)==pin,name)


def dispatch(a):
    source={r['document_id']:r for r in rows(v.INV)}
    def run():
        items=inventory(source,a.action=='verify')
        batch=plan(items,a)
        if a.action in ('execute','resume'):
            return execute(a,items,source,batch)
        active=[x for x in items if x['state'] in ('partial','pending')]
        reply=dict(complete=sum(x['state']=='complete' for x in items),pending=len(active),
                   partial=sum(x['state']=='partial' for x in items),
                   completed_chunks=sum(x['completed'] for x in items),
                   pending_chunks=sum(x['pending'] for x in active),
                   missing_mini=sum(x['missing_mini'] for x in active),
                   quarantined=sum(x['state']=='quarantine' for x in items),
                   shard_bytes=size(),resources=v.resources(),warning='Suspension inflates elapsed time. Review awake windows.')
        reply['estimated_seconds']=24*reply['pending_chunks']+61*len(active)
        if a.action=='plan':
            reply['plan']=batch
        if a.action=='progress':
            log=v.BASE/'logs/events-v2.jsonl'
            if log.exists():
                for line in log.read_text(encoding='utf8').splitlines():
                    try:
                        e=json.loads(line)
                    except ValueError:
                        reply['log_warning']='incomplete log record'
                        continue
                    if e.get('stage')=='batch':
                        if e['kind']=='start':
                            reply['latest']={}
                        reply.setdefault('latest',{})[e['kind']]=e
        print(json.dumps(reply))
    if a.action in ('execute','resume'):
        from common import exclusive
        v.require(a.authorization,'authorization required')
        with exclusive(v.BASE/'checkpoints/runner'):
            v.require(ROOT.resolve()==ROOT,'isolation')
            run()
    else:
        run()


if __name__=='__main__':
    main()

