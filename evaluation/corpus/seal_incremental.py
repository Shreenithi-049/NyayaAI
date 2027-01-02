"""Enrich and verify one Pass 2 batch offline. Seal only after gate checks."""
from incremental import *
from concurrent.futures import ProcessPoolExecutor
from enrich import validate
import io


def csvfile(path,rows):
    buf=io.StringIO(newline='')
    writer=csv.DictWriter(buf,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    publish(path,buf.getvalue())


def publish(path,text):
    raw=text.encode('utf8')
    if not path.exists():
        with path.open('xb') as f:f.write(raw)
    check(path.read_bytes()==raw,'report changed '+str(path))


def transform(spec):
    path,k,row,ids=spec
    src=path/'processed'/(k+'.json')
    obj=load(src,row['processed_sha256'])
    registry={key:set(v) for key,v in read(path/'registry/citations.json').items()}
    seed=dict(document_id=k,source_id=obj['source_id'],input_sha256=row['processed_sha256'],
        historical_screening=obj['historical_screening'],technical_review=obj['technical_review'],
        ocr_review=obj['ocr_review'],duplicates=[x for x in row['matches'] if x['target'] in ids],
        legal_status='unreviewed',accepted=False,retrieval_eligible=False,legal_treatment='pending')
    dest=path/'enriched'/(k+'.json')
    if not dest.exists():
        t=time.monotonic()
        revised_record=revised.revise(obj,seed,registry,read(HERE/'taxonomy.json'),ids)
        put(dest,revised_record)
    return k,file_hash(dest)


def enrich_all(path,admitted):
    stamp=time.monotonic()
    registry=defaultdict(list)
    for k,r in admitted.items():
        source=load(path/'processed'/(k+'.json'),r['processed_sha256'])
        pg=source['pages'][0]
        meta=rules.reconcile(rules.base.Page(k,1,pg['text']),source['original_metadata'],source)
        for field in ('neutral_citation','reported_citation'):
            if field in meta['extracted']:
                registry[meta['extracted'][field]['value']].append(k)
    file=path/'registry/citations.json'
    if file.exists():
        check(read(file)==registry,'registry drift')
    else:
        put(file,registry)
    jobs=[(path,k,r,set(admitted)) for k,r in admitted.items()]
    log=path/'logs/enrichment.json'
    if log.exists():
        return read(log)
    hashes={}
    with ProcessPoolExecutor(max_workers=2) as pool:
        for offset in range(0,len(jobs),10):
            guard(35*MIB)
            hashes.update(pool.map(transform,jobs[offset:offset+10]))
            if len(hashes)%40==0:print('verified enrichment writes',len(hashes),flush=True)
    result=dict(hashes=hashes,seconds=round(time.monotonic()-stamp,3))
    put(log,result)
    return result


def batch_row(i,path,k,r,c,obj=None,d=None):
    row=dict(batch=i,document_id=k,source_id=c['source_id'],year=c['year'],court=c['original']['court'],
        language='English',selection=c['reason'],status=r['status'],reason=r.get('reason',''),
        source_url=c['source_url'],acquired_at=r.get('acquired_at',''),metadata_sha256=c['metadata_sha256'],
        pdf=(path/'raw'/(k+'.pdf')).relative_to(ROOT).as_posix() if r.get('pdf_sha256') else '',
        pdf_sha256=r.get('pdf_sha256',''),text_sha256=r.get('text_sha256',''),pages=r.get('pages',''),
        processed='',processed_sha256='',enriched='',enriched_sha256='',version='',primary='',secondary='',confidence='',
        conflicts='',warnings='',sensitivity='|'.join(r.get('sensitivity',[])),rights='S01 CC BY 4.0 conditional; publication review pending',
        legal_review='LEGAL_REVIEW_PENDING',production_eligible=False)
    if d:
        f=path/'enriched'/(k+'.json')
        row.update(processed=(path/'processed'/(k+'.json')).relative_to(ROOT).as_posix(),processed_sha256=r['processed_sha256'],
            enriched=f.relative_to(ROOT).as_posix(),enriched_sha256=file_hash(f),version=d['version'],
            primary=d['domains']['primary'],secondary='|'.join(d['domains']['secondary']),confidence=d['domains']['confidence'],
            conflicts='|'.join(d['metadata']['conflicts']),warnings='|'.join(obj['warnings']))
    return row


def tally(t,obj,d):
    m=obj['metrics']
    t.update({key:m[key] for key in ('physical_pages','raw_chars','clean_chars','mapped_lines','eligible_lines','paragraphs','mapped','uncertain')})
    t.update(mentions=len(d['mentions']),relationships=len(d['relationships']),
             populated=sum(bool(v) for v in d['metadata']['normalized'].values()),fields=len(d['metadata']['normalized']),
             conflicts=len(d['metadata']['conflicts']),conflict_docs=int(bool(d['metadata']['conflicts'])),
             warning_docs=int(bool(obj['warnings'])),technical_review=int(bool(obj['technical_review'])),
             ocr=len(obj['ocr_review']),uncertain_domain=int(d['domains']['confidence']=='uncertain'))
    for m in d['mentions']:
        t[m['type']]+=1
        if m['type'] in ('statute','provision'):
            t[m['type']+'_'+str(m['resolved'])]+=1
        if m['type']=='citation':
            t['citation_'+m['role']]+=1


def audit(i,path,prev,cs,state,admitted,log):
    inventory=[];docs={};tot=Counter()
    pdf={r['pdf_sha256'] for r in prev['docs'].values()}
    texts={r['text_sha256'] for r in prev['docs'].values()}
    check(not set(admitted)&set(prev['docs']),'identity collision')
    check(set(log['hashes'])==set(admitted),'manifest coverage')
    for k,r in state['records'].items():
        c=cs[k]
        check(location(c['year'],c['original']['path'])==(k,c['source_id'],c['source_url']),'source mismatch')
        obj=d=None
        if r.get('pdf_sha256'):
            check(file_hash(path/'raw'/(k+'.pdf'))==r['pdf_sha256'],'pdf checksum')
        if k in admitted:
            check(r['pdf_sha256'] not in pdf and r['text_sha256'] not in texts,'duplicate admitted')
            pdf.add(r['pdf_sha256']);texts.add(r['text_sha256'])
            obj=load(path/'processed'/(k+'.json'),r['processed_sha256'])
            d=load(path/'enriched'/(k+'.json'),log['hashes'][k])
            process.validate(obj);validate(d,obj);revised.validate_edges(d,set(admitted))
            check(obj['source_url']==c['source_url'] and obj['source_pdf_sha256']==r['pdf_sha256']
                  and d['input_sha256']==r['processed_sha256'] and d['version']=='2.7.11'
                  and d['document_id']==k and obj['licence'] and obj['metrics']['clean_chars']>0
                  and obj['metrics']['eligible_lines']==obj['metrics']['mapped_lines']
                  and all(g['refs'] for g in obj['paragraphs']),'traceability')
            tally(tot,obj,d)
            docs[k]=dict(primary=d['domains']['primary'],status=ADMIT,legal='LEGAL_REVIEW_PENDING',production_eligible=False)
        inventory.append(batch_row(i,path,k,r,c,obj,d))
    return inventory,docs,tot


def seal(i):
    pilot=verify()
    path=folder(i)
    if (path/'seal.sha256').exists():
        print('verified',sealed(i)['batch'])
        return
    prev=prior(i,pilot)
    state=read(path/'ledger.json')
    cs=load(path/'candidates.json',state['plan'])['items']
    check(read(path/'dry.json')['sha256']==state['plan'],'dry-run mismatch')
    records=state['records']
    admitted={k:r for k,r in records.items() if r['status']==ADMIT}
    downloaded=sum('pdf_sha256' in r for r in records.values())
    extracted=sum(bool(r.get('extracted')) for r in records.values())
    attempts=len(state['events']);received=sum(a['received'] for a in state['events'])
    check(prev['attempts']+attempts<=1100 and sum(a['charged'] for a in state['events'])==state['charged']
          and received<=state['charged']<=BUDGET-prev['charged']
          and all(a['status']!='reserved' and a['received']<=a['charged']<=20*MIB for a in state['events']),'budget')
    check(gate(len(admitted),downloaded,extracted,TARGETS[i]),f'Gate failed {len(admitted)} {extracted}/{downloaded}')
    guard(80*MIB)
    log=enrich_all(path,admitted)
    inventory,docs,tot=audit(i,path,prev,cs,state,admitted,log)
    verify()
    guard()
    check(not list((path/'raw').glob('*.part')),'incomplete transfer')
    stats={x.name:sum(f.stat().st_size for f in x.rglob('*') if f.is_file()) for x in path.iterdir() if x.is_dir()}
    issues=Counter(r['reason'] for r in records.values() if 'reason' in r)
    sens=sum(bool(r['sensitivity']) for r in inventory if r['status']==ADMIT)
    years=Counter(r['year'] for r in inventory if r['status']==ADMIT)
    reasons=Counter(c['reason'] for k,c in cs.items() if k in admitted)
    failed=sum(a['status']!='downloaded' for a in state['events'])
    h=dict(batch=i,gate='PASS',documents=docs,admitted=len(admitted),acquired=downloaded,attempts=attempts,
        extracted=extracted,failed_attempts=failed,issues=issues,years=years,selection=reasons,received=received,
        charged=state['charged'],timing=[state['seconds'],state['processing'],log['seconds']],statistics=tot,
        sensitive=sens,stages=stats,free=shutil.disk_usage(DATA).free,prior=len(prev['docs']),lock=first.LOCK,
        first_batch=PIN1,algorithm=rules.VERSION,hashes={})
    prefix='A2_8_BATCH_%02d_'%i
    csvfile(REPORT/(prefix+'DOCUMENT_INVENTORY.csv'),inventory)
    def report(name,body):
        publish(REPORT/(prefix+name+'.md'),f'# A2.8 • Batch {i:02} • {name.lower()}\n\n'+body+'\n')
    report('ACQUISITION_REPORT',f'S01 English Supreme Court judgments. Seed {20270101+i}. {len(cs)} candidates, {attempts} attempts, {downloaded} acquired and {failed} unsuccessful attempts. {received:,} measured PDF bytes and {state["charged"]:,} charged. Acquisition including checks took {state["seconds"]:.2f} s. Attribution and rights review apply.\n\nAdmitted selection reasons {dict(reasons)}. Years {dict(years)}.')
    report('PROCESSING_REPORT',f'{extracted}/{downloaded} digital text extractions. {len(docs)} structured and enriched, {tot["physical_pages"]:,} pages, {tot["clean_chars"]:,} cleaned characters. {tot["mapped_lines"]:,}/{tot["eligible_lines"]:,} eligible lines mapped. {tot["uncertain"]:,} uncertain boundaries. Technical checks and processing {state["processing"]:.2f} s within acquisition. Enrichment {log["seconds"]:.2f} s.\n\nLogical storage by folder in bytes {stats}.')
    report('QUALITY_REPORT',f'All admitted payloads passed integrity, identity, source mapping and endpoint gates. {tot["mentions"]:,} mentions and {tot["relationships"]:,} relationship candidates. {tot["conflicts"]} conflicts, {tot["technical_review"]} technical review flags and {sens} sensitivity flags. All require publication review.\n\nExclusions {dict(issues)}. No protected pilot text used for similarity checks. No independent accuracy measured.')
    report('CLOSURE',f'Technical gates passed. Added {len(docs)} provisional judgments for a cumulative {len(prev["docs"])+len(docs)}. Zero professional approvals or production releases. See {prefix}DOCUMENT_INVENTORY.csv and batch_{i:02}/handoff.json.')
    for f in list(path.rglob('*'))+list(REPORT.glob(prefix+'*')):
        if f.is_file() and f.name not in ('handoff.json','seal.sha256'):
            h['hashes'][os.path.relpath(f,path)]=file_hash(f)
    put(path/'handoff.json',h)
    sealfile=path/'seal.sha256'
    publish(sealfile,file_hash(path/'handoff.json'))
    print('SEALED',i,len(sealed(i)['documents']),downloaded,issues,years,tot,size(),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('batch',type=int,choices=TARGETS)
    args=parser.parse_args()
    with first.exclusive(BASE/'pass2'):
        seal(args.batch)
