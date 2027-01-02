"""Batch-specific offline audit. --seal writes the two reports and immutable batch handoff."""
from expand_01 import *
from prepare_review import table
from enrich import validate
import io,csv
pilot=verify()
cs=selected()
l=read(LEDGER)
validate_budget(l)
e=read(WORK/'manifests/enrichment.json')
ids=set(e['documents'])
assert len(ids)==100 and ids=={k for k,r in l['records'].items() if r['status']==ADMIT}
assert file_hash(LEDGER)==e['ledger'] and file_hash(WORK/'registry/citations.json')==e['registry']
assert all(set(values)<=ids for values in read(WORK/'registry/citations.json').values())
assert len(list((WORK/'raw').glob('*.pdf')))==102 and not list(WORK.rglob('*.part'))
tot=Counter();counts=Counter();sec=Counter();inv=[];warnings=Counter();conflict=Counter();dup=Counter()
hashes={d['pdf_sha256'] for d in pilot['documents']}
texts={d['text_sha256'] for d in pilot['documents']}
files=[]
for k,r in l['records'].items():
 c=cs[k]
 p=WORK/'raw'/(k+'.pdf')
 assert file_hash(p)==r['pdf_sha256'] and r['pdf_sha256'] not in hashes and r['text_sha256'] not in texts
 hashes.add(r['pdf_sha256']);texts.add(r['text_sha256'])
 row=dict(document_id=k,source_id=c['source_id'],year=c['year'],court=c['original']['court'],language='English',rank=c['rank'],
         selection=c['reason'],status=r['status'],reason=r.get('reason',''),pdf=p.relative_to(ROOT).as_posix(),
         source_url=c['source_url'],acquired_at=r['acquired_at'],licence=pilot['license'],metadata_sha256=c['metadata_sha256'],
         bytes=p.stat().st_size,pdf_sha256=r['pdf_sha256'],text_sha256=r['text_sha256'],pages=r['pages'],
         legal_status='LEGAL_REVIEW_PENDING',production_eligible=False)
 if k in ids:
  obj=load(WORK/'processed'/(k+'.json'),r['processed_sha256'])
  d=load(WORK/'enriched'/(k+'.json'),e['documents'][k]['sha256'])
  assert d['input_sha256']==r['processed_sha256'] and d['version']=='2.7.11' and d['document_id']==k
  process.validate(obj);validate(d,obj);revised.validate_edges(d,ids)
  assert all(g['refs'] for g in obj['paragraphs'])
  m=obj['metrics'];meta=d['metadata'];dom=d['domains']
  text=' '.join(' '.join(x['text'] for x in obj['pages']).split())
  signals=sorted({m[0].lower() for m in RISK.finditer(text) if not m[0].lower().startswith('xxx')})
  row['sensitivity_review']='|'.join(signals)
  row['rights_status']='INTERNAL_RESEARCH_ONLY_PUBLICATION_PENDING'
  counts[dom['primary']]+=1;sec.update(dom['secondary'])
  conflict.update(meta['conflicts']);warnings.update(obj['warnings']);dup.update(x['kind'] for x in d['duplicates'])
  tot.update({f:m[f] for f in ('physical_pages','mapped','paragraphs','uncertain','mapped_lines','eligible_lines','clean_chars','raw_chars','sparse_pages')})
  tot.update(metadata=sum(bool(v) for v in meta['normalized'].values()),fields=len(meta['normalized']),mentions=len(d['mentions']),
             relationships=len(d['relationships']),domain_uncertain=int(dom['confidence']=='uncertain'),ocr=len(obj['ocr_review']),
             warning_docs=int(bool(obj['warnings'])),conflict_docs=int(bool(meta['conflicts'])))
  for a in d['mentions']:
   tot[a['type']]+=1
   if a['type'] in ('statute','provision'):tot[a['type']+'_'+str(a['resolved'])]+=1
   if a['type']=='citation':tot['citation_'+a['role']]+=1
  row.update(processed_sha256=r['processed_sha256'],enriched_sha256=e['documents'][k]['sha256'],primary=dom['primary'],
             secondary='|'.join(dom['secondary']),confidence=dom['confidence'],conflicts='|'.join(meta['conflicts']),
             warnings='|'.join(obj['warnings']),technical_review='|'.join(obj['technical_review']))
 inv.append(row)
pilot_domains={r['domain']:int(r['primary']) for r in csvrows(REPORT/'A2_6_MULTI_DOMAIN_COVERAGE.csv')}
coverage=[dict(group=GROUP[k],domain=k,pilot_original=v,batch_primary=counts[k],batch_secondary=sec[k],combined_provisional=v+counts[k]) for k,v in pilot_domains.items()]

guard()
assert all(a['status']=='downloaded' and a['received']==a['charged']==(WORK/'raw'/(a['id']+'.pdf')).stat().st_size for a in l['attempts'])
assert len(set(x['document_id'] for x in inv))==len(l['attempts'])
assert len(coverage)==33 and sum(counts.values())==100
assert not list(WORK.rglob('tmp*'))
assert tot['mapped_lines']==tot['eligible_lines']
out=WORK/'manifests/handoff.json'
reports={REPORT/'A2_8_BATCH_01_DOCUMENT_INVENTORY.csv':inv,REPORT/'A2_8_BATCH_01_DOMAIN_COVERAGE.csv':coverage}
def report_bytes(records):
    stream=io.StringIO(newline='')
    writer=csv.DictWriter(stream,fieldnames=list(records[0]))
    writer.writeheader()
    writer.writerows(records)
    return stream.getvalue().encode('utf-8-sig')

def seal():
    for path,records in reports.items():
        content=report_bytes(records)
        if not path.exists():
            with path.open('xb') as f:
                f.write(content)
        check(path.read_bytes()==content,'existing report differs')
    paths=[p for p in WORK.rglob('*') if p.is_file() and p.suffix in ('.pdf','.json') and p!=out]
    paths+=list(reports)+[HERE/name for name in ('expand_01.py','audit_01.py','test_expand_01.py')]
    paths+=[REPORT/('A2_8_'+name+'.md') for name in ('EXPANSION_ARCHITECTURE','MULTI_DOMAIN_SAMPLING_PLAN',
        'BATCH_01_ACQUISITION_REPORT','BATCH_01_PROCESSING_REPORT','BATCH_01_QUALITY_REPORT',
        'STORAGE_AND_SCALABILITY_REPORT','BATCH_01_CLOSURE')]
    paths.append(REPORT/'A2_2_LICENCE_AND_USAGE_MATRIX.csv')
    state=dict(batch='A28-S01-01',closed_at=now(),status='CLOSED_TECHNICAL_ONLY',
        handoff_sha256=PIN,lock_sha256=LOCK,algorithm=rules.VERSION,processing=process.config(),
        acquisition=dict(plan_sha256=file_hash(PLAN),candidates=len(cs),attempts=len(l['attempts']),
            downloads=len(inv),failed=0,duplicates=0,quarantined=len(inv)-len(ids),
            admitted=len(ids),transferred_pdf_bytes=sum(x['received'] for x in l['attempts']),
            charged_bytes=l['charged'],remaining_attempts=150-len(l['attempts']),
            remaining_bytes=250*MIB-l['charged'],remaining_admissions=0,limits=read(PLAN)['limits']),
        source=dict(provider=pilot['provider'],registry=pilot['source'],license=pilot['license'],
                    restrictions='Internal research only. Review rights, publication restrictions and redaction before release.'),
        timing_seconds=dict(acquisition_including_processing=l['seconds'],processing=l['processing_seconds'],enrichment=e['seconds']),
        storage_bytes=dict(stages=stats(),free=shutil.disk_usage(DATA).free,reserve=8*2**30),
        pilot=140,combined_provisional=240,professional_acceptance=0,production_eligible=0,
        statistics=tot,conflicts=conflict,warnings=warnings,domain_primary=counts,domain_secondary=sec,
        inventory=next(iter(reports)).relative_to(ROOT).as_posix(),dedup=e['comparison'],
        artifacts={p.relative_to(ROOT).as_posix():file_hash(p) for p in sorted(paths)})
    with out.open('x',encoding='utf8') as f:
        json.dump(state,f,ensure_ascii=False,indent=1,sort_keys=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--seal',action='store_true')
    args=parser.parse_args()
    if args.seal and not out.exists():
        seal()
    if out.exists():
        for p,h in read(out)['artifacts'].items():
            check(file_hash(ROOT/p)==h,p)
        print(file_hash(out),len(read(out)['artifacts']))
    print(tot,counts,sec)
    print('flags',sum(bool(x.get('sensitivity_review')) for x in inv))
    print('free',shutil.disk_usage(WORK).free,'workspace',sum(f.stat().st_size for f in WORK.rglob('*') if f.is_file()))
