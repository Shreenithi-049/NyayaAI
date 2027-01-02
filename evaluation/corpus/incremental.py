"""A2.8 Pass 2. Default offline plan. Execution requires --execute."""
import argparse
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import csv, json, os, random, re, shutil, threading, time
from urllib.parse import urlsplit
import fitz
import pyarrow.parquet as pq
import expand_01 as first
from common import HERE,DATA,atomic,check_space,now,file_hash,exclusive,digest,location,read
from prepare_review import ROOT,REPORT,load,check,csvrows
from expand_01 import ADMIT,MIB,GROUP,GROUPS,RISK,keys,normalize,FIELDS,P
import acquire,process,dedup,run_2711 as revised,rules_2711 as rules
from legal_rules import code

BASE=DATA/'expansion/pass_02'
PIN1='dcd2c34084e2dc721511db3b31e40ba2453052f25f2bef9b703abf7c1cb9018f'
TARGETS={2:200,3:200,4:200,5:160}
LIMIT=1024*MIB
BUFFER=48*MIB
BUDGET=750*MIB
H=first.WORK/'manifests/handoff.json'
def folder(i):
    check(i in TARGETS,'batch ID')
    return BASE/f'batch_{i:02}'
def size():
    return sum(p.stat().st_size for p in BASE.rglob('*') if p.is_file()) if BASE.exists() else 0
def guard(n=0):
    check_space(DATA,P,n+BUFFER)
    check(size()+n+BUFFER<=LIMIT,'1 GiB Pass 2 ceiling')
def put(path,obj):
    check(path.resolve().is_relative_to(BASE.resolve()),'unsafe destination')
    n=len(json.dumps(obj,ensure_ascii=False).encode())
    check_space(DATA,P,n+BUFFER)
    if n>2*MIB:
        guard(n)
    path.parent.mkdir(parents=True,exist_ok=True)
    for i in range(6):
        try:
            atomic(path,obj)
            return
        except PermissionError:
            if i==5:raise
            time.sleep(.25)
def protected():
    b0,ph=sorted((ROOT.parent/'NyayaAI_Backups').iterdir())
    files=[b0/'SHA256SUMS.json',ph/'Project_source/backend_fastapi/nyayaai.db',ROOT/'backend_fastapi/nyayaai.db']
    sig={str(p):file_hash(p) for p in files}
    for sub in ['backend_fastapi/app','backend_fastapi/scripts','frontend/src','frontend/public','backend_fastapi/module2_local']:
        d={str(p.relative_to(ROOT)):[p.stat().st_size,p.stat().st_mtime_ns] for p in (ROOT/sub).rglob('*')
           if p.is_file() and (p.suffix=='.safetensors' if sub.endswith('local') else '__pycache__' not in str(p))}
        sig[sub]=digest(json.dumps(d,sort_keys=True))
    return sig
def verify():
    pilot=first.verify()
    for name,h in load(H,PIN1)['artifacts'].items():
        check(file_hash(ROOT/name)==h,name)
    if (BASE/'protected.json').exists():
        check(read(BASE/'protected.json')==protected(),'protected state changed')
    return pilot

def metadata(fetch=False):
    sources=read(DATA/'manifests/next/sources.json')['sources'][:]
    for year in (2019,2022):
        url=acquire.BASE+f'metadata/parquet/year={year}/metadata.parquet'
        file=BASE/'metadata'/f'{year}.parquet'
        if not file.exists() and fetch:
            guard(8*MIB)
            file.parent.mkdir(parents=True,exist_ok=True)
            with acquire.request('GET',url,60) as r:
                check(r.status==200 and 0<int(r.getheader('Content-Length'))<8*MIB,'metadata access')
                data=r.read(8*MIB)
                check(len(data)==int(r.getheader('Content-Length')) and data[:4]==data[-4:]==b'PAR1','metadata')
            first.write_pdf(file,data)
            put(file.with_suffix('.json'),dict(year=year,url=url,observed_at=now(),sha256=file_hash(file)))
        if file.exists():
            sources.append(read(file.with_suffix('.json')))
    for source in sources:
        y=source['year']
        f=BASE/'metadata'/f'{y}.parquet' if y<2023 else DATA/f'metadata/parquet/year={y}/metadata.parquet'
        check(file_hash(f)==source['sha256'],'metadata hash')
        tab=pq.ParquetFile(f).read()
        check(set(FIELDS)<=set(tab.column_names),'schema '+str(y))
        yield source,tab

def sealed(i):
    d=folder(i)
    h=load(d/'handoff.json',(d/'seal.sha256').read_text().strip())
    check(h['batch']==i and h['gate']=='PASS' and h['admitted']==TARGETS[i],'previous batch gate')
    for path,expected in h['hashes'].items():
        check(file_hash(d/path)==expected,path)
    return h

def prior(i,pilot):
    counts=first.group_counts()
    docs={r['document_id']:r for r in pilot['documents']}
    blocked=set(docs)
    identities=set()
    for c in read(DATA/'manifests/next/candidates.json')['candidates']:
        if c['document_id'] in docs:
            identities.update(keys(c['metadata']))
    profiles=[]
    tries=charge=0
    for b in range(1,i):
        if b==1:
            root=first.WORK
            cs=first.selected()
            ledger=read(first.LEDGER)
            domains=read(root/'manifests/enrichment.json')['documents']
        else:
            h=sealed(b)
            root=folder(b)
            cs=read(root/'candidates.json')['items']
            ledger=read(root/'ledger.json')
            domains=h['documents']
            tries+=len(ledger['events'])
            charge+=ledger['charged']
        for k,r in ledger['records'].items():
            blocked.add(k)
            identities.update(keys(normalize(cs[k]['original'])))
            if r['status']==ADMIT:
                check(k not in docs,'prior collision')
                docs[k]=r
                profiles.append(read(root/'validation'/(k+'.json'))['profile'])
                domain=domains[k]['primary']
                if domain!='unknown':counts[GROUP[domain]]+=1
    return dict(docs=docs,blocked=blocked,identities=identities,profiles=profiles,
                counts=counts,attempts=tries,charged=charge)

def selection(i,prev):
    rng=random.Random(20270101+i)
    tax=read(HERE/'taxonomy.json')
    cues={'intellectual_property':'patents|copyright|trade marks|trademarks|licensing of designs',
          'constitutional':'fundamental right|constitutional validity|article 14|article 19|article 21',
          'environment':'pollution|forest|environment|green tribunal|wildlife',
          'family':'matrimonial|marriage|custody of child|divorce|maintenance',
          'property_land':'tenancy|land acquisition|eviction|immovable property',
          'service':'recruitment|disciplinary proceedings|pension|promotion',
          'administrative':'regulatory|natural justice|administrative action',
          'consumer':'deficiency in service|consumer|ncdrc'}
    rx={node['id']:re.compile(r'\b(?:'+'|'.join(re.escape(x) for x in node['phrases']+
        cues.get(node['id'],'').split('|') if x)+r')\b',re.I)
        for node in tax['nodes'] if node['phrases'] or node['id'] in cues}
    pool=[];skip=Counter();sources=[]
    existing=set(prev['blocked']);seen=set(prev['identities'])
    for src,tab in metadata():
        year=src['year']
        sources.append(dict(src,rows=tab.num_rows))
        for row in tab.to_pylist():
            stem=row['path']
            if not stem or not re.fullmatch(str(year)+r'_[A-Za-z0-9_-]+',stem):
                skip['invalid']+=1
                continue
            k,s,u=location(year,stem)
            meta=normalize(row)
            if k in existing or keys(meta)&seen:
                skip['duplicate_or_prior']+=1
                continue
            text=' '.join(meta[x] or '' for x in ('title','description'))
            if RISK.search(text) or re.search(r'\b(?:withheld|redacted|identity concealed|in camera|minor child|victim of rape)\b',text,re.I):
                skip['sensitive']+=1
                continue
            if not meta['title'] or meta['court']!='Supreme Court of India' or ('ENG' not in (meta['available_languages'] or '') and not ('open_pdf(' in (row['raw_html'] or '') and stem in row['raw_html'])):
                skip['invalid']+=1
                continue
            hits={name:sorted(set(v.casefold() for v in pat.findall(text))) for name,pat in rx.items()}
            hits={name:v for name,v in hits.items() if v}
            existing.add(k);seen.update(keys(meta))
            pool.append(dict(document_id=k,source_id=s,year=year,source_url=u,
                metadata_sha256=src['sha256'],original={f:row.get(f) for f in FIELDS},hits=hits,
                uncertainty='metadata hypothesis only'))
    rng.shuffle(pool)
    buckets=defaultdict(list)
    for c in pool:
        for g in {GROUP[n] for n in c['hits']}:
            score=sum(len(v) for n,v in c['hits'].items() if GROUP[n]==g)
            buckets[g].append((score,c))
    for g in buckets:buckets[g].sort(key=lambda x:x[0])
    deficit={g:max(1,target-prev['counts'][g]) for g,(target,_) in GROUPS.items()}
    weights={2019:.10,2022:.12,2023:.18,2024:.28,2025:.32}
    items={};years=Counter();groups=Counter()
    for rank in range(1,min(len(pool),TARGETS[i]+90,1100-prev['attempts'])+1):
        choice=None
        if rank%5:
            for g in sorted(deficit,key=lambda g:((groups[g]+.5)/deficit[g],g)):
                while buckets[g]:
                    _,c=buckets[g].pop()
                    if c['document_id'] not in items:
                        choice=c;break
                if choice:break
        if not choice:
            g='explore'
            choice=min((x for x in pool if x['document_id'] not in items),
                       key=lambda x:(years[x['year']]+1)/weights[x['year']])
        years[choice['year']]+=1;groups[g]+=1
        items[choice['document_id']]=dict(choice,rank=rank,reason=g)
    return dict(batch=i,seed=20270101+i,year_weights=weights,prior_counts=prev['counts'],deficits=deficit,
                sources=sources,skips=skip,items=items)

def capacity(target,prior_attempts,prior_bytes,state):
    return max(0,min(2,target-sum(x['status']==ADMIT for x in state['records'].values()),
        1100-prior_attempts-len(state['events']),(BUDGET-prior_bytes-state['charged'])//(20*MIB)))

def gate(admitted,downloaded,extracted,goal):
    return admitted==goal and downloaded>0 and extracted/downloaded>=.95

def dry(i,prev,path,online):
    check(len(prev['docs'])+TARGETS[i]<=1000,'target')
    guard(TARGETS[i]*MIB)
    plan=selection(i,prev)
    items=plan['items']
    check(len(items)>=TARGETS[i] and not set(items)&prev['blocked'],'candidate identities')
    group=Counter(c['reason'] for c in list(items.values())[:TARGETS[i]])
    years=Counter(c['year'] for c in list(items.values())[:TARGETS[i]])
    check(len(years)>1 and len(group)>=5,'diversity')
    print('dry',i,len(items),dict(group),dict(years),prev['attempts'],prev['charged'],size(),flush=True)
    if not online:return
    if (path/'candidates.json').exists():
        check(read(path/'candidates.json')==json.loads(json.dumps(plan)),'plan changed')
    else:put(path/'candidates.json',plan)
    probes={}
    for year in years:
        c=next(c for c in items.values() if c['year']==year)
        probes[c['document_id']]=first.probe(c)
    put(path/'dry.json',dict(at=now(),sha256=file_hash(path/'candidates.json'),probes=probes,
        estimated=TARGETS[i]*MIB,free=shutil.disk_usage(DATA).free,selection=group,years=years,
        prior_attempts=prev['attempts'],prior_bytes=prev['charged']))
    print('headers',probes,flush=True)
    return items

def download(c):
    data=bytearray()
    charge=20*MIB
    try:
        with acquire.request('GET',c['source_url'],60) as resp:
            size=acquire.headers(resp,P)
            check(size and not resp.getheader('Transfer-Encoding'),'missing length')
            charge=size
            while len(data)<size:
                block=resp.read(min(65536,size-len(data)))
                if not block:raise OSError('truncated')
                data.extend(block)
            return dict(status='downloaded',charged=charge,received=len(data),at=now()),data
    except Exception as exc:
        retry=getattr(exc,'retry',isinstance(exc,(OSError,acquire.http.client.HTTPException)))
        return dict(status='failed',reason=str(exc)[:200],received=len(data),charged=charge,
                    retry=retry,at=now()),None


def technical(k,c,r,path,pilot,previous,profiles):
    pdf=path/'raw'/(k+'.pdf')
    check(file_hash(pdf)==r['pdf_sha256'],'checksum')
    with fitz.open(pdf) as f:
        check(f.is_pdf and not f.needs_pass and 0<len(f)<=1000,'unreadable')
        texts=[' '.join(p.get_text().split()) for p in f]
        repaired=f.is_repaired
    text=' '.join(texts).strip()
    r.update(pages=len(texts),characters=len(text),text_sha256=digest(text))
    check(len(text)>=300 and sum(ch.isalpha() for ch in text)>.4*len(text) and
          text.count('\ufffd')<=.01*len(text) and bool(re.search(r'\b(?:the|of|and)\b',text,re.I)),'digital extraction')
    r['extracted']=True
    check(not repaired and all(texts),'incomplete or repaired')
    check(not any(d['pdf_sha256']==r['pdf_sha256'] or d['text_sha256']==r['text_sha256'] for d in previous.values()),'duplicate hash')
    check(not re.search(r'\b(?:not for publication|publication is prohibited|shall not be published|identity shall not be disclosed|name withheld)\b',text,re.I),'restricted')
    r['sensitivity']=sorted({m[0].lower() for m in RISK.finditer(text) if not m[0].lower().startswith('xxx')})
    head=code(text[:1300])
    raw=c['original']
    neutral=code(raw.get('nc_display') or raw.get('case_id') or '')
    title=code((raw.get('petitioner') or raw['title']).split(' versus ')[0])
    citation=code(raw.get('citation') or '')
    check((len(neutral)>7 and neutral in head) or (len(title)>4 and title[:28] in head)
          or (len(citation)>7 and citation in head),'caption identity')
    d=dict(c,**{x:r[x] for x in ('pdf_sha256','pages','text_sha256','acquired_at')},
           pdf=pdf.relative_to(ROOT).as_posix(),outcome='not_screened',primary=None,screen_domains=[],
           evidence_pointer=None,legal_status='unreviewed')
    doc=process.process_document(d,raw,{},pilot,pdf)
    process.validate(doc)
    m=doc['metrics']
    check(doc['technical_status']=='processed' and not doc['ocr_review'] and m['mapped']==m['paragraphs'] and
          m['eligible_lines']==m['mapped_lines'] and m['retention']>=.95,'mapping or quality')
    meta=rules.reconcile(rules.base.source_pages(doc)[0][0],raw,doc)
    vals=meta['normalized'].copy()
    vals['decision_date']=meta['date_trace']['printed']['value'] if meta['date_trace']['printed'] else vals['decision_date']
    vals['case_title']=vals['case_title'] or raw['title']
    candidate=dedup.profile(k,r['pdf_sha256'],r['text_sha256'],c['source_url'],vals,
        ' '.join(g['cleaned_text'] for g in doc['paragraphs'] if g['method']!='running_header'),'en')
    close=[p for p in profiles if any(p[x] and p[x]==candidate[x] for x in ('cnr','title','number','neutral','source'))
           or set(p['sketch'][:24]).intersection(candidate['sketch'][:24])]
    comparisons,_=dedup.compare(close+[candidate])
    links=comparisons.get(k,[])
    r['comparisons']=len(close)
    r['matches']=links
    check(all(x['kind'] in ('related_case','different_dates_or_orders') for x in links),'duplicate candidate')
    file=path/'processed'/(k+'.json')
    put(file,doc)
    put(path/'validation'/(k+'.json'),dict(profile=candidate,metrics=m,links=links))
    r.update(processed_sha256=file_hash(file),status=ADMIT,warnings=doc['technical_review'])
    profiles.append(candidate)
    previous[k]=r


def acquire_batch(i,path,cs,pilot,prev):
    ledger=path/'ledger.json'
    plan=file_hash(path/'candidates.json')
    state=read(ledger) if ledger.exists() else dict(plan=plan,events=[],records={},charged=0,seconds=0,processing=0,at=now())
    check(state['plan']==plan,'ledger mismatch')
    started=time.monotonic()
    elapsed=state['seconds']
    records=state['records']
    profiles=prev['profiles'][:]
    previous=prev['docs'].copy()
    def persist():
        state['seconds']=round(elapsed+time.monotonic()-started,3)
        put(ledger,state)
    def process_one(k,r):
        start=time.monotonic()
        try:
            technical(k,cs[k],r,path,pilot,previous,profiles)
        except (ValueError,RuntimeError,fitz.FileDataError) as exc:
            reason=str(exc)
            if 'reserve' in reason or 'ceiling' in reason or 'checksum' in reason:raise
            r.update(status='QUARANTINED',reason=reason[:200])
            put(path/'quarantine'/(k+'.json'),r)
        state['processing']+=time.monotonic()-start
        persist()
    for event in state['events']:
        if event['status']=='reserved':
            k=event['id'];event['status']='interrupted'
            pdf=path/'raw'/(k+'.pdf')
            partial=pdf.with_suffix('.part')
            if partial.exists():os.replace(partial,path/'quarantine'/partial.name)
            records[k]=(dict(status='downloaded',acquired_at=event['time'],pdf_sha256=file_hash(pdf)) if pdf.exists()
                        else dict(status='FAILED',reason='interrupted reservation'))
            persist()
    for k,r in records.items():
        if r['status']==ADMIT:
            load(path/'processed'/(k+'.json'),r['processed_sha256'])
            profiles.append(read(path/'validation'/(k+'.json'))['profile'])
            previous[k]=r
    for k,r in records.items():
        if r['status']=='downloaded':process_one(k,r)
    with ThreadPoolExecutor(max_workers=2) as pool:
        while True:
            slots=capacity(TARGETS[i],prev['attempts'],prev['charged'],state)
            todo=[k for k in cs if k not in records or records[k]['status']=='retry'][:slots]
            if not todo:break
            guard(42*MIB)
            for k in todo:
                state['events'].append(dict(id=k,time=now(),status='reserved',charged=20*MIB,received=0))
                state['charged']+=20*MIB
            persist()
            futures=[pool.submit(download,cs[k]) for k in todo]
            pending=state['events'][-len(todo):]
            for event,future in zip(pending,futures):
                k=event['id'];result,body=future.result()
                if body is not None:
                    pdf=path/'raw'/(k+'.pdf')
                    first.write_pdf(pdf,body)
                    records[k]=dict(status='downloaded',acquired_at=result['at'],pdf_sha256=file_hash(pdf))
                else:
                    retry=result['retry'] and sum(a['id']==k for a in state['events'])<=2
                    records[k]=dict(status='retry' if retry else 'FAILED',reason=result['reason'])
                state['charged']+=result['charged']-event['charged']
                event.update(result)
                persist()
                if body is not None:process_one(k,records[k])
            if len(state['events'])%20==0:
                print(i,len(state['events']),dict(Counter(r['status'] for r in records.values())),state['charged'],flush=True)
            check(not any(a.get('reason') in ('http_401','http_403','http_407','http_429','http_451') for a in pending),'provider restriction')
    return state


def execute(i,online):
    pilot=verify()
    path=folder(i)
    if (path/'seal.sha256').exists():
        print('verified sealed',sealed(i)['batch'])
        return
    prev=prior(i,pilot)
    items=dry(i,prev,path,online)
    if online:
        for f in ['raw','quarantine','validation','processed','enriched','logs','registry']:
            (path/f).mkdir(exist_ok=True)
        state=acquire_batch(i,path,items,pilot,prev)
        print(i,'acquisition done',Counter(x['status'] for x in state['records'].values()),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('batch',type=int,choices=TARGETS)
    parser.add_argument('--execute',action='store_true')
    args=parser.parse_args()
    if args.execute:
        with first.exclusive(BASE/'pass2'):
            execute(args.batch,True)
    else:
        execute(args.batch,False)
