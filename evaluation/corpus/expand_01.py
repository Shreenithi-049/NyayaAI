"""Isolated S01 pass 1. No pilot mutations. Dry run performs HEAD probes only."""
import argparse
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import os
import random
import re
import shutil
import time
import fitz
import pyarrow.parquet as pq

import acquire
import dedup
import process
import run_2711 as revised
import rules_2711 as rules
from common import HERE,DATA,policy,read,location,atomic,exclusive,check_space,file_hash,digest,now
from prepare_review import ROOT,REPORT,load,check,csvrows
from paired import verify_lock
from select_candidates import FIELDS,normalize
from legal_rules import code

PIN='11b237f4fb427ff9cc4f297368011120b391f7f338caec343b8d4c16e79da74f'
LOCK='9cccd6197320dc19f5c6f87360482af9dd245075a7b6e92c451daaaaa68b9853'
WORK=DATA/'expansion/pass_01'
META=WORK/'metadata'
LEDGER=WORK/'ledger.json'
PLAN=META/'selected.json'
MIB=2**20
SEED=20270101
P=policy()
P.update(max_candidates=150,accepted_target=100,seed=SEED)
GROUPS={
 'commercial':(150,'contract arbitration commercial_recovery commercial_procedure commercial_injunction'),
 'criminal':(150,'criminal_substantive criminal_procedure'),
 'civil':(120,'civil civil_procedure evidence damages'),
 'constitutional':(100,'constitutional human_rights'),
 'property':(100,'property_land'),
 'corporate':(80,'corporate banking insolvency securities'),
 'family':(60,'family succession'),
 'employment':(60,'labour service'),
 'taxation':(50,'taxation'),
 'consumer':(50,'consumer motor_insurance'),
 'administrative':(40,'administrative'),
 'ip':(20,'intellectual_property'),
 'other':(20,'environment cyber election international other unknown')}
GROUP={label:g for g,(_,labels) in GROUPS.items() for label in labels.split()}
RISK=re.compile(r'\b(?:identity (?:is )?(?:withheld|protected)|name withheld|sealed cover|in camera|not for publication|not to be published|publication (?:is )?prohibited|anonymi[sz]ed|pocso|rape victim|sexual assault|juvenile|minor victim|xxx+)\b',re.I)
ADMIT='TECHNICALLY_ADMITTED_PROVISIONAL'


def guard(extra=0):
    check_space(DATA,P,extra+64*MIB)


def save(path,obj):
    check(path.resolve().is_relative_to(WORK.resolve()),'outside expansion')
    guard(len(json.dumps(obj).encode()))
    for n in range(5):
        try:
            atomic(path,obj)
            return
        except PermissionError:
            if n==4:
                raise
            time.sleep(.25)


def verify():
    h=load(DATA/'validation/a2_7_13/handoff.json',PIN)
    verify_lock(LOCK)
    for a in h['artifacts']:
        check(file_hash(ROOT/a['path'])==a['sha256'],a['path'])
    check(h['status']=='CONDITIONALLY_COMPLETE_TECHNICAL' and h['lock']['sha256']==LOCK,'handoff')
    return read(DATA/'manifests/pilot_handoff.json')


def group_counts():
    rows=csvrows(REPORT/'A2_6_MULTI_DOMAIN_COVERAGE.csv')
    counts=Counter()
    for r in rows:
        if r['domain']!='unknown':
            counts[GROUP[r['domain']]]+=int(r['primary'])
    return counts


def keys(m):
    out=set()
    for f in ('nc_display','case_id','cnr'):
        v=code(m.get(f) or '')
        if len(v)>6 and v not in ('unknown','notavailable'):
            out.add((f,v,m.get('decision_date') if f=='cnr' else None))
    if m.get('decision_date') and m.get('title'):
        out.add(('title',code(m['title']),m['decision_date']))
    return out


def plan(pilot):
    taxonomy=read(HERE/'taxonomy.json')
    check(set(GROUP)=={n['id'] for n in taxonomy['nodes']},'taxonomy')
    patterns={n['id']:re.compile(r'\b(?:'+'|'.join(re.escape(s) for s in n['phrases'])+r')\b',re.I)
              for n in taxonomy['nodes'] if n['phrases']}
    sources=read(DATA/'manifests/next/sources.json')['sources']
    existing={d['document_id'] for d in pilot['documents']}
    seen=set()
    for c in read(DATA/'manifests/next/candidates.json')['candidates']:
        if c['document_id'] in existing:
            seen.update(keys(c['metadata']))
    pool=[]
    skip=Counter()
    for source in sorted(sources,key=lambda x:-x['year']):
        year=source['year']
        file=DATA/f'metadata/parquet/year={year}/metadata.parquet'
        check(file_hash(file)==source['sha256'],'metadata hash')
        tab=pq.ParquetFile(file).read()
        check(set(FIELDS)<=set(tab.column_names) and tab.num_rows==source['rows'],'metadata schema')
        for row in tab.to_pylist():
            k,s,u=location(year,row['path'])
            m=normalize(row)
            if k in existing or keys(m)&seen:
                skip['identity']+=1
                continue
            text=' '.join(m[x] or '' for x in ('title','description'))
            direct=not m['available_languages'] and 'open_pdf(' in (row['raw_html'] or '') and row['path'] in row['raw_html']
            if (not m['title'] or m['court']!='Supreme Court of India' or not (direct or 'ENG' in (m['available_languages'] or ''))
                or RISK.search(text) or not row['path'].startswith(str(year)+'_')):
                skip['restricted_or_ineligible']+=1
                continue
            found={label:sorted({s.lower() for s in rx.findall(text)}) for label,rx in patterns.items()}
            hits={label:v for label,v in found.items() if v}
            pool.append(dict(document_id=k,source_id=s,source_url=u,year=year,metadata_sha256=source['sha256'],
                original={f:row.get(f) for f in FIELDS},hits=hits,uncertainty='provisional metadata only'))
            seen.update(keys(m))
            existing.add(k)
    rng=random.Random(SEED)
    rng.shuffle(pool)
    prior=group_counts()
    deficits={g:max(1,t-prior[g]) for g,(t,_) in GROUPS.items()}
    picked=[]
    used=Counter()
    for rank in range(1,151):
        g='explore'
        if rank%10:
            for candidate_group in sorted(deficits,key=lambda x:(used[x]+.5)/deficits[x]):
                def strength(c):
                    return max([len(v) for k,v in c['hits'].items() if GROUP[k]==candidate_group] or [0])
                best=max(pool,key=lambda c:(strength(c),c['year']))
                if strength(best):
                    g=candidate_group
                    used[g]+=1
                    break
        if g=='explore':
            best=pool[0]
        pool.remove(best)
        best.update(rank=rank,reason=g)
        picked.append(best)
    check(len(set(x['document_id'] for x in picked))==150 and len(used)>=8,'dry diversity or duplicate')
    return dict(batch='A28-S01-01',seed=SEED,sources=sources,groups=GROUPS,pilot_primary=prior,
                excluded=skip,candidates=picked,limits={k:v for k,v in P.items() if k!='domains'})


def probe(c):
    with acquire.request('HEAD',c['source_url'],P['timeout_seconds']) as response:
        size=acquire.headers(response,P,True)
        check(size is not None,'no verified size')
        return size


def dry(pilot):
    guard(850*MIB)
    data=plan(pilot)
    examples=[data['candidates'][i] for i in (0,1,9)]
    sizes={c['document_id']:probe(c) for c in examples}
    if PLAN.exists():
        check(read(PLAN)==json.loads(json.dumps(data)),'selection drift')
    else:
        save(PLAN,data)
    result=dict(checked=now(),free=shutil.disk_usage(DATA).free,head=sizes,plan=file_hash(PLAN),
        estimated_bytes=850*MIB,selection=Counter(x['reason'] for x in data['candidates'][:100]),
        excluded=data['excluded'],pilot_primary=data['pilot_primary'])
    save(META/'verified.json',result)
    print(result,flush=True)

def selected():
    dryrun=read(META/'verified.json')
    check(dryrun['plan']=='5e09e04df480058c55e54cb13a0fa16e9e46a311e7e64674308d9c73765addca','unverified plan')
    cs=load(PLAN,dryrun['plan'])['candidates']
    for c in cs:
        check(location(c['year'],c['original']['path'])==(c['document_id'],c['source_id'],c['source_url']),'identity')
    return {c['document_id']:c for c in cs}


def slots(state):
    records=state['records'].values()
    return max(0,min(2,150-len(state['attempts']),100-sum(r['status']==ADMIT for r in records),
                     (250*MIB-state['charged'])//(20*MIB)))


def transfer(c):
    data=bytearray()
    size=0
    requested=False
    try:
        size=probe(c)
        guard(20*MIB)
        requested=True
        with acquire.request('GET',c['source_url'],60) as resp:
            check(acquire.headers(resp,P)==size and not resp.getheader('Transfer-Encoding'),'length changed')
            while len(data)<size:
                block=resp.read(min(65536,size-len(data)))
                if not block:
                    raise OSError('short transfer')
                data.extend(block)
        return dict(received=len(data),charged=size,status='downloaded',time=now()),data
    except Exception as exc:
        retry=getattr(exc,'retry',isinstance(exc,(OSError,acquire.http.client.HTTPException)))
        return dict(received=len(data),charged=max(len(data),size if requested else 0),
                    time=now(),status='failed',retry=retry,reason=str(exc)[:220]),None


def write_pdf(path,data):
    guard(len(data))
    if path.exists():
        check(file_hash(path)==acquire.hashlib.sha256(data).hexdigest(),'existing PDF differs')
        return
    temp=path.with_suffix('.part')
    with temp.open('xb') as f:
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except OSError:
            f.close()
            temp.unlink(missing_ok=True)
            raise
    for attempt in range(5):
        try:
            os.replace(temp,path)
            return
        except PermissionError:
            if attempt==4:
                raise
            time.sleep(.25)


def stats():
    return {name:sum(f.stat().st_size for f in (WORK/name).glob('*') if f.is_file())
            for name in ('raw','processed','enriched','quarantine','metadata','logs','validation','registry')}


def process_new(c,r,pilot,records,profiles):
    k=c['document_id']
    pdf=WORK/'raw'/(k+'.pdf')
    check(file_hash(pdf)==r['pdf_sha256'],'PDF changed')
    prior=list(pilot['documents'])+[v for key,v in records.items() if key!=k and v['status']==ADMIT]
    if any(d['pdf_sha256']==r['pdf_sha256'] for d in prior):
        raise ValueError('duplicate PDF')
    with fitz.open(pdf) as f:
        check(f.is_pdf and not f.needs_pass and not f.is_repaired and 0<len(f)<=1000,'invalid PDF')
        texts=[' '.join(p.get_text().split()) for p in f]
    text=' '.join(texts).strip()
    r.update(text_sha256=digest(text),pages=len(texts),characters=len(text))
    check(not any(d['text_sha256']==r['text_sha256'] for d in prior),'duplicate text')
    check(all(texts) and len(text)>=300 and sum(ch.isalpha() for ch in text)>.4*len(text)
          and text.count('\ufffd')<=.01*len(text),'text quality')
    check(re.search(r'\b(?:the|of|and)\b',text,re.I) and 'S.C.R.' in text[:230],'English reporter identity')
    check(not RISK.search(text[:550]) and not re.search(r'\b(?:not for publication|publication is prohibited|shall not be published|identity shall not be disclosed)\b',text,re.I),'restricted content review')
    neutral=code(c['original'].get('nc_display') or c['original'].get('case_id') or '')
    if re.fullmatch(r'\d{4}insc\d+',neutral):
        check(neutral in code(text[:250]),'neutral mismatch')
    d=dict(c,**{x:r[x] for x in ('pdf_sha256','pages','text_sha256','acquired_at')},
           pdf=pdf.relative_to(ROOT).as_posix(),outcome='not_screened',primary=None,screen_domains=[],
           evidence_pointer=None,legal_status='unreviewed')
    doc=process.process_document(d,c['original'],{},pilot,pdf)
    process.validate(doc)
    metrics=doc['metrics']
    check(doc['technical_status']=='processed' and not doc['ocr_review'] and
          metrics['mapped']==metrics['paragraphs'] and metrics['retention']>=.95,'technical coverage')
    meta=rules.reconcile(rules.base.source_pages(doc)[0][0],c['original'],doc)
    vals=meta['normalized'].copy()
    vals['decision_date']=meta['date_trace']['printed']['value'] if meta['date_trace']['printed'] else vals['decision_date']
    vals['case_title']=vals['case_title'] or c['original']['title']
    candidate=dedup.profile(k,r['pdf_sha256'],r['text_sha256'],c['source_url'],vals,
        ' '.join(g['cleaned_text'] for g in doc['paragraphs'] if g['method']!='running_header'),'en')
    pairs,_=dedup.compare([*profiles.values(),candidate])
    issues=pairs.get(k,[])
    check(not any(p['kind'] not in ('related_case','different_dates_or_orders') for p in issues),'duplicate or near candidate')
    target=WORK/'processed'/(k+'.json')
    save(target,doc)
    profiles[k]=candidate
    save(WORK/'validation'/(k+'.json'),dict(profile=candidate,pairs=issues,metrics=metrics,
         warnings=doc['warnings'],rights='conditional research only',source_id=c['source_id']))
    r.update(status=ADMIT,processed_sha256=file_hash(target),warnings=doc['technical_review'])


def run(pilot):
    cs=selected()
    start=time.monotonic()
    state=read(LEDGER) if LEDGER.exists() else dict(batch='A28-S01-01',plan=file_hash(PLAN),records={},
           attempts=[],charged=0,seconds=0,started=now(),processing_seconds=0,initial_free=shutil.disk_usage(DATA).free)
    check(state['plan']==file_hash(PLAN),'plan drift')
    validate_budget(state)
    records=state['records']
    profiles={}
    for k,r in records.items():
        if r['status']==ADMIT:
            profiles[k]=read(WORK/'validation'/(k+'.json'))['profile']
            load(WORK/'processed'/(k+'.json'),r['processed_sha256'])
            check(file_hash(WORK/'raw'/(k+'.pdf'))==r['pdf_sha256'],'PDF changed')
    elapsed=state['seconds']
    def persist():
        state['seconds']=round(elapsed+time.monotonic()-start,3)
        save(LEDGER,state)
    def admit(k,r):
        begin=time.monotonic()
        try:
            guard(100*MIB)
            process_new(cs[k],r,pilot,records,profiles)
        except (ValueError,RuntimeError,fitz.FileDataError) as e:
            if 'disk_reserve' in str(e):
                raise
            r.update(status='QUARANTINED',reason=str(e)[:200])
            save(WORK/'quarantine'/(k+'.json'),dict(record=r,pdf='raw/'+k+'.pdf'))
        state['processing_seconds']+=time.monotonic()-begin
        persist()
    for k,r in records.items():
        if r['status']=='DOWNLOADED':
            admit(k,r)
    for a in state['attempts']:
        if a['status']=='reserved':
            a['status']='interrupted'
            k=a['id']
            pdf=WORK/'raw'/(k+'.pdf')
            partial=pdf.with_suffix('.part')
            if partial.exists():
                os.replace(partial,WORK/'quarantine'/partial.name)
            if pdf.exists():
                records[k]=dict(status='DOWNLOADED',acquired_at=a['time'],pdf_sha256=file_hash(pdf))
                admit(k,records[k])
            else:
                records[k]=dict(status='REJECTED_TECHNICAL',reason='interrupted reservation')
            persist()
    if not slots(state) and (WORK/'logs/acquisition.json').exists():
        print('No remaining acquisition slots')
        return
    with ThreadPoolExecutor(max_workers=2) as pool:
        while slots(state):
            todo=[k for k in cs if k not in records or records[k]['status']=='retry'][:slots(state)]
            if not todo:
                break
            guard(150*MIB)
            pending=[]
            for k in todo:
                a=dict(id=k,status='reserved',charged=20*MIB,time=now(),received=0)
                state['charged']+=a['charged']
                state['attempts'].append(a)
                pending.append(a)
            persist()
            futures=[pool.submit(transfer,cs[k]) for k in todo]
            for a,f in zip(pending,futures):
                k=a['id'];event,body=f.result()
                if body is not None:
                    write_pdf(WORK/'raw'/(k+'.pdf'),body)
                    records[k]=dict(status='DOWNLOADED',pdf_sha256=acquire.hashlib.sha256(body).hexdigest(),acquired_at=event['time'])
                else:
                    retry=event['retry'] and sum(x['id']==k for x in state['attempts'])<=P['retries']
                    records[k]=dict(status='retry' if retry else 'REJECTED_TECHNICAL',reason=event['reason'])
                state['charged']+=event['charged']-a['charged']
                a.update(event)
                persist()
                if body is not None:
                    admit(k,records[k])
            print(len(state['attempts']),dict(Counter(x['status'] for x in records.values())),state['charged'],flush=True)
            if any(x.get('reason') in ('http_429','http_401','http_403','http_451') for x in pending):
                break
    save(WORK/'logs/acquisition.json',dict(stages=stats(),free=shutil.disk_usage(DATA).free,
         events=state['attempts'],finished=now()))

def validate_budget(state):
    attempts=state['attempts']
    check(len(attempts)<=150 and sum(a['charged'] for a in attempts)==state['charged']<=250*MIB,'budget')
    check(all(0<=a['received']<=a['charged']<=20*MIB for a in attempts),'individual limits')
    check(sum(r['status']==ADMIT for r in state['records'].values())<=100,'count limit')


def finish(pilot):
    started=time.monotonic()
    cs=selected()
    ledger=read(LEDGER)
    validate_budget(ledger)
    rows=ledger['records']
    ids={k for k in rows if rows[k]['status']==ADMIT}
    check(bool(ids) and not ids.intersection(x['document_id'] for x in pilot['documents']),'identity')
    check(not any(r['status']=='DOWNLOADED' for r in rows.values()),'resume acquisition first')
    profiles=[read(WORK/'validation'/(k+'.json'))['profile'] for k in sorted(ids)]
    pairs,comparison=dedup.compare(profiles)
    check(all(t['kind'] in ('different_dates_or_orders','related_case') for v in pairs.values() for t in v),'duplicate gate')
    registry=defaultdict(set)
    taxonomy=read(HERE/'taxonomy.json')
    for k in sorted(ids):
        doc=load(WORK/'processed'/(k+'.json'),rows[k]['processed_sha256'])
        check(doc['document_id']==k and file_hash(WORK/'raw'/(k+'.pdf'))==rows[k]['pdf_sha256'],'input integrity')
        page=rules.base.source_pages(doc)[0][0]
        fields=rules.reconcile(page,doc['original_metadata'],doc)['extracted']
        for f in ('neutral_citation','reported_citation'):
            if f in fields:
                registry[fields[f]['value']].add(k)
    file=WORK/'registry/citations.json'
    snapshot={k:sorted(v) for k,v in sorted(registry.items())}
    if file.exists():
        check(read(file)==snapshot,'registry changed')
    else:
        save(file,snapshot)
    index=WORK/'manifests/enrichment.json'
    state=read(index) if index.exists() else dict(version=rules.VERSION,registry=file_hash(file),
        ledger=file_hash(LEDGER),documents={},seconds=0)
    check(state['ledger']==file_hash(LEDGER) and state['registry']==file_hash(file),'inputs changed')
    elapsed=state['seconds']
    for k in sorted(ids):
        dest=WORK/'enriched'/(k+'.json')
        if k in state['documents']:
            load(dest,state['documents'][k]['sha256'])
            continue
        guard(64*MIB)
        doc=load(WORK/'processed'/(k+'.json'),rows[k]['processed_sha256'])
        seed=dict(document_id=k,source_id=cs[k]['source_id'],input_sha256=rows[k]['processed_sha256'],
            historical_screening=doc['historical_screening'],technical_review=doc['technical_review'],
            ocr_review=doc['ocr_review'],duplicates=pairs.get(k,[]),legal_status='unreviewed',
            accepted=False,retrieval_eligible=False,legal_treatment='pending')
        result=revised.revise(doc,seed,registry,taxonomy,ids)
        save(dest,result)
        state['documents'][k]=dict(sha256=file_hash(dest),input_sha256=rows[k]['processed_sha256'],
            primary=result['domains']['primary'],warnings=doc['technical_review'],legal_status='LEGAL_REVIEW_PENDING',
            production_eligible=False)
        state.update(seconds=round(elapsed+time.monotonic()-started,3),comparison=comparison)
        save(index,state)
        if len(state['documents'])%20==0:
            print('enriched',len(state['documents']),flush=True)
    check(state['documents'].keys()==ids,'coverage')
    print(stats(),state['seconds'],comparison)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['dry','acquire','enrich'])
    action=parser.parse_args().action
    pilot=verify()
    guard()
    for part in ['metadata','raw','processed','enriched','quarantine','logs','validation','registry','manifests']:
        (WORK/part).mkdir(parents=True,exist_ok=True)
    with exclusive(WORK/'pass'):
        if (WORK/'manifests/handoff.json').exists():
            raise SystemExit('Closed batch. Use audit_01.py to verify it.')
        if action=='dry':
            dry(pilot)
        elif action=='acquire':
            run(pilot)
        else:
            finish(pilot)
