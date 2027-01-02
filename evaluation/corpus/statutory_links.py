"""Offline Pass 2. Only hash-pinned expansion rows, never pilot payloads."""
import argparse,csv,gzip,io,json,os,re,shutil
from collections import Counter,defaultdict
from pathlib import Path
import statutes as s
from statutes import HOME,HAND,DATA,REPORT,ROOT,HERE,OUT,MIB,first,read,load,check,rel,csvrows,file_hash,norm

BASE=HOME.parent/'pass_02'
PILOT='ff5c9de4a9357d53cc80b0475345536d33148d6deb8178e5f8f936a0a29ac015'
LOCK='9cccd6197320dc19f5c6f87360482af9dd245075a7b6e92c451daaaaa68b9853'
PLAN=REPORT/'A2_9_STATUTORY_PRIORITY_INVENTORY.csv'
FINAL=BASE/'handoff.json'
LIMITS=dict(additions=25,attempts=60,transfer=150*MIB,individual=20*MIB,workers=2,workspace=300*MIB)
BLOCK='Local copy absent. Direct HEAD checks blocked by environment. No verified document and reuse clearance.'
REPORTS='FINAL_STATUTORY_INVENTORY FINAL_SOURCE_REGISTRY MANUAL_ACQUISITION_QUEUE MANUAL_ACQUISITION_GUIDE FINAL_ACQUISITION_REPORT FINAL_PROVISION_EXTRACTION_REPORT FINAL_TEMPORAL_METADATA_REPORT STATUTORY_LINKING_RESOLUTION_PROTOCOL EXPANSION_LINKING_REPORT LINKING_METRICS CONSOLIDATED_QUALITY_REPORT REGRESSION_TEST_REPORT REMAINING_LIMITATIONS FINAL_CLOSURE'.split()
FILES=[REPORT/('A2_9_'+x+('.csv' if i in (0,1,2,9) else '.md')) for i,x in enumerate(REPORTS)]+[REPORT/'A2_10_HANDOFF_INSTRUCTIONS.md']

def verify():
    h=load(HAND,PILOT)
    check(first.LOCK==LOCK,'lock')
    a=load(OUT/'handoff.json',s.PIN)
    s.preflight()
    s.audit()
    return len(h['files']),len(a['references'])

def usage():
    return sum(p.stat().st_size for p in list(BASE.rglob('*'))+FILES if p.is_file())

def guard(n):
    check(usage()+n+MIB<=LIMITS['workspace'] and shutil.disk_usage(DATA).free>=8192*MIB+n+MIB,'storage')

def put(path,obj):
    check(path.resolve().is_relative_to(BASE.resolve()) or path in FILES,'scope')
    if path.suffix=='.csv':
        buf=io.StringIO(newline='')
        w=csv.DictWriter(buf,fieldnames=list(obj[0]))
        w.writeheader()
        w.writerows(obj)
        obj=buf.getvalue()
    if not isinstance(obj,(str,bytes)):obj=json.dumps(obj,sort_keys=True,ensure_ascii=False)
    b=obj.encode() if isinstance(obj,str) else obj
    if path.exists():
        check(path.read_bytes()==b,'immutable '+str(path))
        return
    guard(len(b))
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.partial')
    if not tmp.exists():
        with tmp.open('xb') as f:
            f.write(b)
            f.flush()
            os.fsync(f.fileno())
    check(tmp.read_bytes()==b,'partial')
    os.replace(tmp,path)

def unique(rows,field):
    vals=[r[field] for r in rows]
    check(all(vals) and len(set(vals))==len(vals),'duplicate '+field)

def registry():
    acts=read(HOME/'enactments/records.json')
    versions=read(HOME/'versions/records.json')
    unique(acts.values(),'id')
    unique(acts.values(),'sha256')
    unique(versions.values(),'id')
    byid={}
    for k,a in acts.items():
        v=versions[k]
        check(a['id']==v['enactment'] and a['sha256']==v['source_sha256'] and a['rights'] and a['publisher'],'source')
        v.update(amendment_date=None,repeal_date=None,transitional=None,provision_commencement={})
        path=HOME/f'provisions/{k}.json'
        units=read(path)
        unique(units,'id')
        check(all(u['version']==v['id'] and u['clean'] for u in units),'units')
        sections={u['number']:u['id'] for u in units if u['type']=='section'}
        check(len(sections)==sum(u['type']=='section' for u in units),'section collision')
        byid[k]=dict(act=a,edition=v,sections=sections,units=rel(path),fragments=len(units),
                     source=rel(HOME/'raw/references.json'),predecessor=s.PREVIOUS.get(k),
                     temporal='unverified',legal='pending',production_eligible=False)
    return byid

def queue(rows):
    out=[]
    for r in rows:
        if r['availability'].startswith('local'):continue
        title=r['title'].replace('Income Tax Act','Income-tax Act').replace('Environment Protection Act','Environment (Protection) Act')
        url=r['evidence']
        portal='https://'+url.split('/')[2]+'/'
        historic='legacy' in r['status'] or 'historical' in r['status']
        out.append(dict(priority=r['rank'],title=title,year=r['year'],number_as_recorded=r['number'],
            landing=portal,unverified_lead=url,verified_document='',blocker=BLOCK,
            caution='2019 repeal passage only. Obtain 1986 text separately.' if r['rank']=='10' else
                'Adoption year. Require amendment cutoff.' if r['rank']=='5' else 'Check identity before reuse.',
            edition='original and dated pre-repeal texts' if historic else 'enacted and dated consolidated text',
            evidence='Gazette commencement by provision, amendments, repeal and savings, local variations',
            rights='pending',procedure='Verify title and number, save official edition, terms and dated Gazette evidence. See guide.',
            modules='research, document analysis, citation review',domain=r['domain'],demand=r['indicator_hits']))
    check(len(out)<=LIMITS['additions'],'queue scope')
    return out

def lexicon(reg):
    lookup=defaultdict(set)
    for k,r in reg.items():
        a=r['act']
        for name in (a['title'],a['short_title'],*a['aliases'],
            'Act No '+a['number']+' of '+str(a['number_year']),'Act '+a['number']+' of '+str(a['number_year'])):
            lookup[norm(name)].add(k)
        if k in ('ipc','iea'):
            lookup[norm(a['title']).removeprefix('indian ')].add(k)
    return lookup

def definitions(pages,reg):
    local=defaultdict(list)
    rx=re.compile(r'\b('+'|'.join(re.escape(r['act']['short_title']) for r in reg.values())+
        r')(?:,?\s+(\d{4}))?\s*\(\s*(?:hereinafter\s+(?:referred to as\s+)?)?["“‘\x27]?([A-Z][A-Za-z.]{1,9})["”’\x27]?\s*\)')
    names={v['act']['short_title']:k for k,v in reg.items()}
    for pg,text in enumerate(pages,1):
        for m in rx.finditer(text):
            k=names[m[1]]
            if m[2] and int(m[2])!=reg[k]['act']['year']:continue
            if sum(x.isupper() for x in m[3])<2:continue
            local[norm(m[3].replace('.',''))].append((k,pg,*m.span()))
    return local

def identity(label,lookup,local):
    key=norm(re.sub(r'(?<=[a-zA-Z])\.(?=[a-zA-Z])','',label))
    defs=local.get(key,[])
    ids=set(lookup.get(key,()))|{d[0] for d in defs}
    if len(ids)>1 or (not ids and key in ('it act','pc act','evidence act','penal code','act','code')):
        return None,'ambiguous',defs
    if not ids:return None,'unresolved',defs
    return next(iter(ids)),'definition' if defs else 'registry',defs

def span(m,pages):
    e=m['evidence']
    p,b,z=e['page'],e['start'],e['end']
    check(1<=p<=len(pages) and 0<=b<z<=len(pages[p-1]) and pages[p-1][b:z]==e['surface'],'source offset')
    return p,b,z

def locate(number,sections):
    match=re.fullmatch(r'(?i)\s*(?:s\.|section)\s*(\d+[a-z]{0,2})\s*',number)
    return sections.get(match[1].upper()) if match else None

def level(act,unit):
    check(not unit or act,'orphan')
    return 2 if unit else 1 if act else 0

def resolve_doc(d,pages,reg,lookup):
    local=definitions(pages,reg)
    mentions=[m for m in d['mentions'] if m['type'] in ('statute','provision')]
    unique(mentions,'id')
    spans={m['id']:span(m,pages) for m in mentions}
    matches={}
    at=defaultdict(list)
    for m in mentions:
        if m['type']=='statute':
            mid=m['id']
            matches[mid]=identity(m['evidence']['surface'],lookup,local)
            pg,b,z=spans[mid]
            at[pg].append((b,z,mid))
    for m in mentions:
        mid=m['id']
        pg,b,z=spans[mid]
        old=m.get('statute')
        is_prov=m['type']=='provision'
        if is_prov:check(bool(old)==m['resolved'] and (not old or old in matches),'baseline pointer')
        ref=old if is_prov else mid
        conflict=False
        if is_prov:
            candidates=[sid for start,end,sid in at[pg] if z<=start<=z+28 and
                re.fullmatch(r'\s*(?:(?:of|under)\s+(?:the\s+)?)?',pages[pg-1][z:start],re.I)]
            if not ref and len(candidates)==1:ref=candidates[0]
            if old and any(matches[x][0] and matches[old][0] and matches[x][0]!=matches[old][0] for x in candidates):
                conflict=True
        k,why,defs=matches.get(ref,(None,'unresolved',[]))
        if conflict:k,why=None,'conflict'
        r=reg.get(k,{})
        act=r.get('act',{}).get('id')
        unit=locate(m['evidence']['surface'],r['sections']) if k and is_prov else None
        yield dict(document=d['document_id'],mention=mid,kind=m['type'],original=m['status'],original_resolved=m['resolved'],
                   original_target=old,reference=ref,span=[pg,b,z],act=act,unit=unit,
                   edition=r.get('edition',{}).get('id'),level=level(act,unit),basis=why,definition_spans=defs,
                   temporal='unknown',verification='candidate',rights='internal only',source_version=d['version'])


def validate(row,reg):
    check(row['level']==level(row['act'],row['unit']) and row['temporal']=='unknown','unsupported resolution')
    if row['act']:
        r=reg[row['act']]
        check(r['edition']['id']==row['edition'] and (not row['unit'] or row['unit'] in r['sections'].values()),'target')
    else:check(row['edition'] is None,'edition')

def measure(c,row):
    p=row['kind']=='provision'
    prefix='provision' if p else 'statute'
    c[prefix]+=1
    c[prefix+'_L'+str(row['level'])]+=1
    c[prefix+'_'+row['basis']]+=1
    old=row['original_resolved']
    if old:c[prefix+'_baseline']+=1
    if row['act']:
        c[prefix+('_retained' if old else '_new')]+=1
        if row['unit']:c['located_existing' if old else 'located_new']+=1
    elif old:c[prefix+'_unsupported']+=1
    if p and row['original_target']:check(row['reference']==row['original_target'],'lost pointer')

def link_all(reg,write=False):
    rows=[r for r in csvrows(s.INPUTS[4]) if r['batch'] in ('1','2','3','4','5')]
    unique(rows,'document_id')
    check(len(rows)==860,'scope')
    lookup=lexicon(reg)
    idx={v['act']['id']:v for v in reg.values()}
    c=Counter(lost=0,L3=0,L4=0,provision_conflict=0,statute_conflict=0,located_new=0)
    hits=Counter()
    coverage={}
    for i in range(1,6):
        path=BASE/f'links/batch_{i:02}.jsonl.gz'
        buf=io.BytesIO()
        with gzip.GzipFile(fileobj=buf,mode='wb',mtime=0,compresslevel=5) as stream:
            for row in rows:
                if int(row['batch'])!=i:continue
                def source(field):
                    p=ROOT/row[field]
                    check(p.resolve().is_relative_to((DATA/'expansion').resolve()) and p.stem==row['document_id'],'payload scope')
                    return load(p,row[field+'_sha256'])
                d=source('enriched')
                obj=source('processed')
                check(d['version']=='2.7.11' and obj['document_id']==d['document_id']==row['document_id'],'alignment')
                pages=[pg['text'] for pg in obj['pages']]
                expected={m['id'] for m in d['mentions'] if m['type'] in ('statute','provision')}
                coverage[d['document_id']]=len(expected)
                for out in resolve_doc(d,pages,reg,lookup):
                    expected.remove(out['mention'])
                    validate(out,idx)
                    measure(c,out)
                    if out['act']:hits[out['act']]+=1
                    stream.write((json.dumps(out,separators=(',',':'))+'\n').encode())
                check(not expected,'missing mention')
                c['documents']+=1
        if write:put(path,buf.getvalue())
        print(i,c['documents'],c['statute'],c['provision'],flush=True)
    check((c['statute'],c['provision'],c['provision_baseline'])==(35231,53337,13532),'baseline')
    c.update(distinct_acts=len(hits),total=c['statute']+c['provision'],unlinked=c['provision']-c['provision_baseline'])
    if write:put(BASE/'coverage.json',coverage)
    print(c,flush=True)
    return c

def setup():
    verify()
    guard(120*MIB)
    r=registry()
    q=queue(csvrows(PLAN))
    check(len(q)+len(r)==34,'plan')
    print('Dry gate',len(r),'local',len(q),'blocked. No approved new editions',flush=True)
    return r,q


def tables(reg,q):
    lookup={(r['act']['short_title'],str(r['act']['year'])):k for k,r in reg.items()}
    inventory=[]
    sources=[]
    raw=read(HOME/'source/registry.json')
    for item in csvrows(PLAN):
        k=lookup.get((item['title'],item['year']))
        r=reg.get(k,{})
        a=r.get('act',{})
        v=r.get('edition',{})
        origin=raw.get(k,{})
        inventory.append(dict(priority=item['rank'],title=item['title'],year=item['year'],number=item['number'],
            status='technical reference' if k else 'candidate only',act=a.get('id'),edition=v.get('id'),
            version_description=v.get('description'),aliases='|'.join(a.get('aliases',[])),sections=len(r.get('sections',{})),
            registry_key=k,temporal='unverified',review='pending',production_eligible=False,authoritative_edition=False,
            rights=a.get('rights','unknown'),source=a.get('url',''),sha256=a.get('sha256')))
        sources.append(dict(priority=item['rank'],title=item['title'],year=item['year'],
            publisher_or_lead_host=a.get('publisher',item['evidence'].split('/')[2]),lead=item['evidence'],
            official_document_verified=False,court_reference=a.get('url',''),sha256=a.get('sha256'),
            acquired=origin.get('download_date'),policy=origin.get('policy_url'),rights=a.get('rights','unknown'),
            status='existing court reference, digest verified' if k else BLOCK))
    check(sum(bool(x['act']) for x in inventory)==len(reg),'inventory')
    put(FILES[0],inventory)
    put(FILES[1],sources)
    put(FILES[2],q)

def reports(reg,q,c):
    tables(reg,q)
    put(FILES[9],[dict(metric=k,count=c[k]) for k in sorted(c)])
    def md(i,title,text):
        put(FILES[i],'# '+title+'\n\n'+text.strip()+'\n')
    md(3,'Manual acquisition guide',"""The queue is in A2_9_MANUAL_ACQUISITION_QUEUE.csv, sorted by inherited priority. Start with the Constitution and high-demand historical and current editions. No action is needed to run the offline audit.

1. Use the official portal and search the title, year and number. Check the ministry and jurisdiction. A lead may identify only a repeal clause or another edition.
2. Record the issuing authority, landing and original file URLs, retrieval date and reuse policy. Retain attribution and any written permission. Stop if access or rights are uncertain.
3. Preserve the original PDF and its SHA-256 outside sealed directories. Obtain the dated consolidation, enacted wording, amendment instruments, commencement notifications and applicable repeal or savings clauses separately.
4. Submit to an authorized reviewer for identity, scope, text, effective dates and restrictions before a future import. Keep historical and successor instruments separate.""")
    md(4,'Pass 2 acquisition',"""34 candidates screened. All nine local official-court references in the A1.5 collection already belong to Pass 1. No additional eligible copy found. The sandbox denied sockets for India Code (Constitution and Limitation leads), the Income Tax portal, Legislative Department, Gazette and the two court policies. External execution declined. This is a local access limitation. Remote availability remains unknown. Indexed leads cannot establish edition identity or rights.

The dry run admitted zero new sources. Zero source-document attempts, bytes, failed transfers or quarantines. The 25 remaining candidates are queued. Limits were 25 additions, 60 attempts, 150 MiB total, 20 MiB per source and two workers. The adapter has no network acquisition path. The 300 MiB workspace and 8 GiB reserve are checked before writes including pending files. See handoff and audit output for logical storage.

Credit Pathanamthitta and Nalanda District Courts. Internal reference use subject to recorded terms, accurate context and third-party exclusions. No redistribution or commercial clearance inferred.""")
    types=Counter()
    validation=read(HOME/'validation/results.json')
    for r in validation.values():types.update(r['types'])
    md(5,'Reused extraction',f"""Reverified {sum(x['pages'] for x in validation.values()):,} physical pages by source pin and {sum(types.values()):,} candidate fragments by page span. Counts {dict(types)}. No new extraction, reconstruction or OCR. Source strings are preserved in Pass 1. Headers, schedules, footnotes, omissions, amendment annotations and page boundaries require manual interpretation. A section anchor may cover only part of the provision.""")
    md(6,'Temporal scope',"""Preserved nine edition IDs with separate publication, assent, enactment, commencement, effective interval, as-of, amendment, repeal, savings and transition fields. Unknowns are null. The provision commencement map is empty for every edition. One recorded publication and assent pair (BNSS), one reported update (Evidence Act). No verified applicable interval.

Preserved IPC/BNS, CrPC/BNSS and IEA/BSA as six identities. Three candidate repeal passages remain pinned in Pass 1. No amendment edge added and no section equivalence inferred. Check notification dates, exceptions and savings independently. Never select an applicable version from a judgment date alone.""")
    md(7,'Statutory resolution protocol',"""One JSON line per locked mention, joined by document and mention ID. Source version, original status, original statute pointer and physical page with zero-based half-open Unicode offsets are retained. Join reference to the statute mention for evidence. Definition spans point to explicit parenthetical abbreviations within the same judgment. Registry keys link editions and provision IDs to Pass 1. See registry.json and the sealed inventory for paths.

- L0 detected, including unresolved or ambiguous identities.
- L1 single registry identity from normalized title, number and Act year, verified alias or explicit local definition. Year-qualified shortened Penal Code and Evidence Act forms are candidate cues. Bare titles may hide older versions.
- L2 also locates a simple section number within the matched edition. Grouped, subsection and other complex surfaces remain open.
- L3 requires independent edition verification. L4 additionally requires temporal and substantive review. Both are disabled.

Provision association uses the original pointer or a single immediately following statute mention on the same page with a short connector. A competing matched target is flagged as conflict. No cross-page propagation, frequency inference or automatic temporal inference. An imported edition ID at L1 identifies the reference inspected only.""")
    empty=sum(n==0 for n in read(BASE/'coverage.json').values())
    md(8,'Expansion linking',f"""860 expansion judgments, 88,568 references. {860-empty} judgments have at least one statutory mention. The other {empty} have zero recorded statutory mentions and appear in coverage.json. No pilot payloads. Levels below are exclusive.

|Mention|Total|L0|L1|L2|L3|L4|
|---|---:|---:|---:|---:|---:|---:|
|Statute|35,231|{c['statute_L0']:,}|{c['statute_L1']:,}|0|0|0|
|Provision|53,337|{c['provision_L0']:,}|{c['provision_L1']:,}|{c['provision_L2']:,}|0|0|

Statutes originally marked identified {c['statute_baseline']:,}. Registry matches retained {c['statute_retained']:,}, newly matched {c['statute_new']:,}. Ambiguous {c['statute_ambiguous']:,}, unresolved excluding ambiguity {c['statute_unresolved']:,}.

Of 13,532 original provision associations, all pointers are preserved. {c['provision_retained']:,} have a registry match, including {c['located_existing']:,} with an anchor. {c['provision_unsupported']:,} lack registry support. Of 39,805 originally unlinked, {c['provision_new']:,} gain a candidate association including {c['located_new']:,} anchors. {c['lost']} pointers lost, {c['provision_conflict']} competing-target conflicts. Ambiguous {c['provision_ambiguous']:,}, unresolved excluding ambiguity {c['provision_unresolved']:,}.

On the same 53,337 provision denominator, original associations {100*13532/53337:.2f}%, union including new candidates {100*(13532+c['provision_new'])/53337:.2f}%. The stricter registry subset covers {100*(c['provision_L1']+c['provision_L2'])/53337:.2f}% and located anchors {100*c['provision_L2']/53337:.2f}%. Original extraction did not verify edition anchors. No legal accuracy inferred.""")
    md(10,'Technical quality',"""Nine distinct source hashes, identities and editions. Existing page spans, relationship evidence and all expansion offsets checked. All 88,568 records align with the sealed inputs. Original targets remain unchanged. A matched unit must belong to its edition. No automatic legal validation. Unverified boundaries, publication terms and unavailable editions remain open.""")
    md(11,'Regression and preservation',"""166 offline tests passed, comprising the original 151 and 15 derived-link tests. Run backend_fastapi/venv/Scripts/python.exe -B -m unittest discover -s evaluation/corpus -p "test_*.py".

Rechecked 61 Pass 1 and 74 A2.8 handoff references and nested batch seals, including the 2.7.11 lock. Prior preservation checks compare the B0 checksum manifest, Phase I backup database and production database by digest and application/model inventories by metadata. These checks do not rehash entire backups.""")
    md(12,'Remaining limitations',"""25 titles need acquisition and rights verification. All nine imported editions need completeness, currency, publication and independent professional review. Local abbreviations can be overloaded. Bare titles, omitted numbers, footnotes and compound citations need source checks. No successor equivalence, statutory accuracy, benchmark or temporal applicability claims. Professional approvals and production eligibility remain zero.""")
    md(13,'A2.9 closure',"""CONDITIONALLY_COMPLETE_TECHNICAL. Nine existing technical reference editions, zero additions, 25 queued. Preferred 30–34 inventory unmet. All authorized expansion mentions linked or explicitly retained as unresolved. No certified editions, independent legal approvals or production releases. Further acquisition and evaluation remain separate. A2.10 has not started.""")
    md(14,'Future handoff only',"""Verify evaluation/corpus/data/statutes/pass_02/handoff.json against the supplied digest and run backend_fastapi/venv/Scripts/python.exe -B evaluation/corpus/statutory_links.py --audit. Use registry.json and links/batch_01.jsonl.gz through batch_05.jsonl.gz only for permitted internal research. Resolve IDs through the sealed Pass 1 records and A2.8 inventory. Keep L0 and ambiguous records visible, preserve original links and require independent review before using any edition for a legal conclusion. No production or A2.10 actions authorized by this handoff.""")


def audit_links(reg,c):
    idx={v['act']['id']:v for v in reg.values()}
    seen=set()
    targets=set()
    referenced=set()
    actual=Counter()
    for i in range(1,6):
        with gzip.open(BASE/f'links/batch_{i:02}.jsonl.gz','rt',encoding='utf8') as stream:
            for line in stream:
                row=json.loads(line)
                key=row['document'],row['mention']
                check(key not in seen and row['source_version']=='2.7.11','output alignment')
                seen.add(key)
                if row['kind']=='statute':targets.add(key)
                if row['reference']:referenced.add((row['document'],row['reference']))
                validate(row,idx)
                measure(actual,row)
    check(referenced<=targets and len(seen)==88568 and all(c[k]==v for k,v in actual.items()),'output integrity')
    coverage=read(BASE/'coverage.json')
    observed=Counter(x[0] for x in seen)
    expected={r['document_id'] for r in csvrows(s.INPUTS[4]) if r['batch'] in ('1','2','3','4','5')}
    check(len(expected)==860 and set(coverage)==expected and set(observed)<=expected
          and all(observed[k]==v for k,v in coverage.items()),'coverage')

def audit():
    h=load(FINAL,BASE.joinpath('seal.sha256').read_text().strip())
    for f,sha in h['references'].items():check(file_hash(ROOT/f)==sha,f)
    audit_links(read(BASE/'registry.json'),h['metrics'])
    guard(0)
    print('Pass 2 verified',file_hash(FINAL),len(h['references']),usage(),shutil.disk_usage(DATA).free,flush=True)

def run():
    import subprocess,sys
    reg,q=setup()
    put(BASE/'dry.json',dict(limits=LIMITS,approved=[],attempts=0,bytes=0,blocked=len(q),reason=BLOCK))
    put(BASE/'registry.json',reg)
    c=link_all(reg,True)
    put(BASE/'metrics.json',c)
    audit_links(reg,c)
    result=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s','evaluation/corpus','-p','test_*.py'],
                          cwd=ROOT,capture_output=True,text=True)
    print(result.stderr[-600:],flush=True)
    check(result.returncode==0 and 'Ran 166 tests' in result.stderr and result.stderr.strip().endswith('OK'),'tests')
    verify()
    reports(reg,q,c)
    refs=FILES+[HAND,OUT/'handoff.json',PLAN,s.INPUTS[4],HERE/'statutory_links.py',HERE/'test_statutory_links.py',
                HOME/'enactments/records.json',HOME/'versions/records.json',HOME/'raw/references.json']
    refs.extend(f for f in BASE.rglob('*') if f.is_file() and f not in (FINAL,BASE/'seal.sha256'))
    put(FINAL,dict(status='CONDITIONALLY_COMPLETE_TECHNICAL',stage='A2.9',algorithm_lock=LOCK,
        additions=0,editions=len(reg),pending=len(q),metrics=c,attempts=0,transfer=0,limits=LIMITS,
        tests=166,professional_approvals=0,production_eligible=0,preseal_bytes=usage(),
        references={rel(f):file_hash(f) for f in refs}))
    put(BASE/'seal.sha256',file_hash(FINAL))
    audit()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--execute',action='store_true')
    group.add_argument('--audit',action='store_true')
    args=parser.parse_args()
    if args.audit or args.execute and (BASE/'seal.sha256').exists():
        verify()
        audit()
    elif args.execute:
        with first.exclusive(BASE.parent/'linking'):run()
    else:setup()
