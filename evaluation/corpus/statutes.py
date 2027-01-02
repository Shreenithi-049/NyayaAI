"""A2.9 offline court-reference import. No HTTP client or production writes."""
import sqlite3, re, json, csv, io, shutil, os, argparse
from collections import Counter, defaultdict
from pathlib import Path
import fitz
from consolidate import OUT, REPORT, ROOT, HERE, DATA, MIB, verify_final, first, load, read, check, csvrows, file_hash, digest, rel

HOME=DATA/'statutes/pass_01'
PIN='9cb1dd0718671f9ab94ed3192849093651c7f3791903b4aad2bde25edb189500'
A1=REPORT.parent/'A1_5/AUTHORITATIVE_SOURCE_MANIFEST.csv'
A2=REPORT/'A2_2_STATUTORY_SOURCE_INVENTORY.csv'
INPUTS=[A1,A2,OUT/'handoff.json',OUT/'statutes.json',REPORT/'A2_8_CONSOLIDATED_CORPUS_INVENTORY.csv',
        REPORT/'A2_2_LICENCE_AND_USAGE_MATRIX.csv',REPORT/'A2_7_DEFERRED_WORK_REGISTER.csv',
        REPORT/'A2_8_FINAL_CLOSURE.md',REPORT/'A2_9_HANDOFF_INSTRUCTIONS.md',REPORT/'A2_8_CONSOLIDATED_QUALITY_REPORT.md',
        ROOT/'evaluation/research/PHASE2_LEGAL_DOMAIN_SCOPE.md',HERE/'statutes.py',HERE/'statute_sources.json',HERE/'test_statutes.py']
MHA='https://www.mha.gov.in/MHA1/Par2017/pdfs/par2025-pdfs/RS17122025/1989.pdf#page=1'
KINDS='CONTAINS_PROVISION AMENDS INSERTS SUBSTITUTES OMITS REPEALS COMMENCES HAS_VERSION REFERENCES_PROVISION SAVINGS_OR_TRANSITION POTENTIAL_SUCCESSOR_PROVISION'.split()
LIMITS=dict(enactments=10,attempts=30,transfer=100*MIB,individual=20*MIB,workspace=250*MIB,workers=2)
NAMES={'ipc':'IPC','crpc':'CrPC','iea':'IEA','bnss':'BNSS','bns':'BNS','bsa':'BSA'}
PREVIOUS={'bns':'ipc','bnss':'crpc','bsa':'iea'}
RIGHTS='Internal research reference only. Credit publishing court. Third-party rights excluded. Release pending.'

def norm(s):
    return ' '.join(re.findall('[a-z0-9]+',s.lower())).removeprefix('the ')

def uid(kind,*parts):
    return kind+'-'+digest(json.dumps(parts,ensure_ascii=False))

def usage():
    return sum(p.stat().st_size for p in HOME.rglob('*') if p.is_file())+sum(p.stat().st_size for p in REPORT.glob('A2_9_*') if 'HANDOFF_INSTRUCTIONS' not in p.name)

def guard(n):
    check(usage()+n+2*MIB<=LIMITS['workspace'] and shutil.disk_usage(DATA).free>=8192*MIB+n+2*MIB,'reserve or workspace')

def save(path,value):
    check((path.resolve().is_relative_to(HOME.resolve()) or
           (path.resolve().parent==REPORT.resolve() and path.name.startswith('A2_9_') and path not in INPUTS)),'isolation')
    if isinstance(value,list) and path.suffix=='.csv':
        buf=io.StringIO(newline='')
        w=csv.DictWriter(buf,fieldnames=list(value[0]))
        w.writeheader()
        w.writerows(value)
        value=buf.getvalue()
    raw=(value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,sort_keys=True)).encode()
    if path.exists():
        check(path.read_bytes()==raw,'immutable '+str(path))
        return
    guard(len(raw))
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.pending')
    if not tmp.exists():
        with tmp.open('xb') as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
    check(tmp.read_bytes()==raw,'partial write')
    os.replace(tmp,path)

def preflight():
    load(OUT/'handoff.json',PIN)
    verify_final()
    guard(90*MIB)
    selected={}
    for r in csvrows(A1):
        if r['result']!='downloaded':continue
        p=Path(r['local_path'])
        check(r['access']=='reference' and r['policy_url'].endswith('.dcourts.gov.in/website-policies/')
              and r['direct_url'].startswith('https://cdnbbsr.s3waas.gov.in/') and r['usage_restrictions'].startswith('Research reference only')
              and p.stat().st_size==int(r['size_bytes'])<=LIMITS['individual']
              and file_hash(p)==r['sha256']==r['expected_sha256'],'source or rights drift')
        with fitz.open(p) as doc:
            check(doc.is_pdf and not doc.needs_pass and len(doc)==int(r['pages']),'PDF gate')
            head=norm(doc[0].get_text()).replace(' ','')
            check(norm(r['title']).replace(' ','') in head and r['year'] in head,'title or year '+r['id'])
        k=r['id']
        check(k not in selected and r['sha256'] not in [v['sha256'] for v in selected.values()],'duplicate')
        selected[k]=r
    check(0<len(selected)<=10,'cap')
    print('DRY RUN',list(selected),sum(int(r['size_bytes']) for r in selected.values()),'bytes by reference, network disabled',flush=True)
    return selected

def enactment(r):
    num,y=r['act_number_or_citation'].split(' of ')
    k=r['id']
    return dict(id=uid('act','IN','central',num,y),title=r['title']+', '+r['year'],short_title=r['title'],
        year=int(r['year']),number=num,number_year=int(y),jurisdiction='IN central',type='Act',parent=None,
        aliases=[NAMES[k]] if k in NAMES else [],alias_source=MHA if k in NAMES else None,
        language='en',publisher=r['source_url'].split('/')[2],url=r['direct_url'],sha256=r['sha256'],
        rights=RIGHTS,official_edition_verified=False)

def version(a,r):
    k=r['id']
    return dict(id=uid('version',a['id'],r['sha256']),enactment=a['id'],description='Gazette enactment copy' if k in PREVIOUS else 'court reference, consolidation cutoff unverified',
        publication='2023-12-25' if k=='bnss' else None,assent='2023-12-25' if k=='bnss' else None,
        enactment_date=r['enactment_or_judgment_date'],commencement=None,effective_from=None,effective_to=None,
        as_of='2020-03-13' if k=='iea' else None,repeal_status=r['status'],amendments=None,savings=None,
        evidence=[rel(A1)+'#'+k,r['direct_url']+'#page=1']+([MHA] if k in NAMES else []),
        verification='reported dates only; historical reconstruction unavailable',source_sha256=r['sha256'])

def edge(kind,left,right,proof):
    check(kind in KINDS and left and right and proof and proof.get('sha256') and proof.get('ref'),'unsupported relationship')
    if kind not in ('HAS_VERSION','CONTAINS_PROVISION'):
        check(proof.get('span') and proof.get('page') and proof.get('surface'),'missing passage')
        if kind=='AMENDS':check(re.search(r'\bamend(?:s|ed)?\b',proof['surface'],re.I),'no amendment cue')
    return dict(id=uid('edge',kind,left,right,proof['ref']),kind=kind,source=left,target=right,evidence=proof,verification='candidate')

# Physical-page Unicode anchors. Never splice wording across uncertain boundaries.
TOKEN=re.compile(r'(?im)^[ \t]*(?:(?P<chapter>CHAPTER\s+[IVXLCDM0-9]+[A-Z]?)\b|(?P<schedule>(?:THE\s+)?(?:(?:FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|EIGHTH|NINTH|TENTH|ELEVENTH|TWELFTH)\s+)?SCHEDULE(?:\s+[IVX]+)?)\b|(?P<section>(?:Article[ \t]+)?\d{1,3}[A-Z]{0,2}(?:\(\d+[A-Z]?\))?)\.(?!\d)|(?P<part>\([a-z0-9]{1,5}\))|(?P<proviso>Provided\s+(?:further\s+)?that)|(?P<explanation>Explanation)\b|(?P<illustration>Illustrations?)\b)')
NOTE=re.compile(r'(?i)^(?:subs\.|ins\.|omitted by|the act has been extended|added by|rep\.|w\.e\.f|act \d+ of)')
def parse(pages,vid,constitution=False,start=(1,0),keyname=None):
    found=[]
    seen=set()
    chapter=section=schedule=sub=clause=None
    last=0
    for pg,text in enumerate(pages,1):
        if pg<start[0]:continue
        boundary=start[1] if pg==start[0] else 0
        pattern=TOKEN
        if keyname=='cpc':
            pattern=re.compile(TOKEN.pattern.replace('CHAPTER', '(?:CHAPTER|ORDER)'))
        matches=list(pattern.finditer(text,boundary))
        for ix,m in enumerate(matches):
            pos=m.start(m.lastgroup)
            end=matches[ix+1].start() if ix+1<len(matches) else len(text)
            body=text[m.end():end].strip()
            kind=m.lastgroup
            token=m[kind]
            if kind=='chapter':
                chapter=token.strip()
                if keyname=='cpc' and chapter.startswith('ORDER') and pg>=43:schedule='First Schedule orders'
                continue
            if kind=='schedule':
                if not token.isupper() or keyname=='cpc':continue
                schedule=token
                section=sub=clause=None
            if kind=='section':
                if not body and not text[m.end():].lstrip().startswith('('):continue
                if NOTE.match(body):continue
                if ix+1<len(matches) and matches[ix+1].group('section')==token:continue
                number=re.sub(r'(?i)^article\s+','',token)
                root=int(re.match('[0-9]+',number)[0])
                if not schedule and (root<last or (root>last+25 and not (keyname=='contract' and pg==51 and root==124))):continue
                key=(schedule,chapter if schedule else None,number)
                if key in seen:continue
                seen.add(key)
                if not schedule:last=root
                section=number
                kind='article' if constitution else ('schedule_item' if schedule else 'section')
                sub=clause=None
            if kind=='part':
                if not section or not body:continue
                if token[1].isdigit():kind='subsection';sub=token;clause=None
                elif clause and re.fullmatch(r'\([ivx]+\)',token):kind='subclause'
                else:kind='clause';clause=token
            if not section and kind!='schedule':continue
            raw=text[pos:end]
            if not raw.strip():continue
            found.append(dict(id=uid('unit',vid,pg,pos),version=vid,type=kind,chapter=chapter,number=section,
                subsection=sub,clause=clause,subclause=token if kind=='subclause' else None,schedule=schedule,
                proviso=kind=='proviso',explanation=kind=='explanation',illustration=kind=='illustration',
                heading=raw.splitlines()[0],original=raw,clean=' '.join(raw.split()),page=pg,start=pos,end=end,
                confidence='heuristic',verification='unverified_fragment',effective_from=None,effective_to=None))
    return found

def valid(pages,units):
    check(len({u['id'] for u in units})==len(units),'repeated ID')
    for u in units:
        check(1<=u['page']<=len(pages) and 0<=u['start']<u['end']<=len(pages[u['page']-1])
              and pages[u['page']-1][u['start']:u['end']]==u['original'],'span')


def body_start(k,pages):
    # Offsets for these checksum-pinned editions only.
    page={'ipc':27,'iea':9}.get(k,1)
    t=pages[page-1]
    anchors=list(re.finditer(r'(?m)^ *1\.',t))
    pos=anchors[int(k in ('crpc','contract'))].start()
    check(re.search(r'(?i)title|this\s*act',t[pos:pos+160]),'body anchor')
    return page,pos

def process(selected):
    acts={k:enactment(r) for k,r in selected.items()}
    versions={k:version(acts[k],r) for k,r in selected.items()}
    for records in (acts,versions):
        check(len({v['id'] for v in records.values()})==len(records),'duplicate identity')
    def write(name,v):save(HOME/(name+'.json'),v)
    write('source/registry',selected)
    write('raw/references',{k:{x:r[x] for x in ('local_path','direct_url','sha256','download_date','usage_restrictions','policy_url')} for k,r in selected.items()})
    write('enactments/records',acts)
    write('versions/records',versions)
    write('aliases/records',{k:a['aliases'] for k,a in acts.items()})
    results={}
    index=defaultdict(set)
    for k,r in selected.items():
        v=versions[k]['id']
        proof=dict(sha256=r['sha256'],ref=r['direct_url'])
        edges=[edge('HAS_VERSION',acts[k]['id'],v,proof)]
        check(file_hash(Path(r['local_path']))==r['sha256'],'source drift')
        with fitz.open(r['local_path']) as f:pages=[p.get_text() for p in f]
        write('parsed/'+k,pages)
        try:
            start=body_start(k,pages)
            units=parse(pages,v,start=start,keyname=k)
            valid(pages,units)
            check(sum(c.isalpha() for p in pages for c in p)>1000 and any(u['type']=='section' for u in units),'empty')
        except (IndexError,ValueError) as e:
            results[k]=dict(status='quarantine',reason=str(e))
            write('quarantine/'+k,results[k])
            continue
        for u in units:
            edges.append(edge('CONTAINS_PROVISION',v,u['id'],dict(proof,page=u['page'],span=[u['start'],u['end']])))
            if u['type']=='section':index[k].add(u['number'])
        if k in PREVIOUS:
            old=PREVIOUS[k]
            for pg,text in enumerate(pages,1):
                m=re.search(r'(?i)The '+acts[old]['short_title']+r'(?:, \d{4})? is hereby\s*repealed',text)
                if m:
                    edges.append(edge('REPEALS',acts[k]['id'],acts[old]['id'],dict(proof,page=pg,span=list(m.span()),surface=m[0])))
                    break
        write('provisions/'+k,units)
        write('relationships/'+k,edges)
        results[k]=dict(status='technical_reference',pages=len(pages),characters=sum(map(len,pages)),
            replacement=sum(p.count('\ufffd') for p in pages),blank=sum(not p.strip() for p in pages),
            start=start,types=Counter(u['type'] for u in units),edges=Counter(e['kind'] for e in edges))
    write('validation/results',results)
    return acts,index,results

def legacy():
    dbpath=ROOT/'backend_fastapi/nyayaai.db'
    wal=Path(str(dbpath)+'-wal')
    check(not wal.exists() or not wal.stat().st_size,'active WAL')
    db=sqlite3.connect(dbpath.as_uri()+'?mode=ro&immutable=1',uri=True)
    groups=Counter()
    counts=Counter()
    urls=Counter()
    for title,category,year,url,path,txt,language in db.execute("""select title,category,year,coalesce(document_url,source),pdf_path,
        length(extracted_text),detected_language from legal_documents where category='ACT' or title like 'Section %'
        or title like 'Article %' or title like 'Constitution of India%'"""):
        name=norm(re.split(' in ',re.sub('<[^>]+>','',title),maxsplit=1)[-1])
        groups[name]+=1
        counts[category]+=1
        counts['text']+=bool(txt)
        counts['PDF']+=bool(path and (dbpath.parent/path).is_file())
        counts['language']+=bool(language)
        urls[url]+=1
    db.close()
    return groups,counts,urls

def identify(label,acts,local=None):
    key=norm(label)
    hits={k for k,a in acts.items() if key in {norm(x) for x in [a['title'],a['short_title'],*a['aliases'],
                'Act '+a['number']+' of '+str(a['number_year']),'Act No '+a['number']+' of '+str(a['number_year'])]}}
    hits.update(k for k in (local or {}).get(key,[]) if k in acts)
    if not hits:return 'unresolved',None
    if len(hits)>1:return 'ambiguous',None
    return 'matched',next(iter(hits))

def link(label,number,acts,index,local=None):
    status,k=identify(label,acts,local)
    part=re.fullmatch(r'(?i)(?:s\.|section)\s*(\d+[a-z]*)',number.strip())
    return dict(identity=status,act=acts[k]['id'] if k else None,
        provision='identifier_found' if part and k and part[1].upper() in index.get(k,set()) else 'unresolved',
        version='unresolved',exact_version_verified=False)

def demand(acts,index):
    agg=read(OUT/'statutes.json')
    freq=Counter()
    table=[]
    for status,group in agg.items():
        for label,n in group.items():
            if status=='identified':freq[norm(label)]+=n
            table.append(dict(kind='instrument',status=status,label=label,count=n))
    counts=Counter()
    links=[]
    for row in csvrows(INPUTS[4]):
        if row['batch']=='0':continue
        path=ROOT/row['enriched']
        check(path.resolve().is_relative_to((DATA/'expansion').resolve()),'scope')
        doc=load(path,row['enriched_sha256'])
        mentions={m['id']:m for m in doc['mentions']}
        counts.update(m['normalized'] for m in mentions.values() if m['type']=='provision')
        if row['document_id'] not in SAMPLE:continue
        local=defaultdict(set)
        pages=load(ROOT/row['processed'],row['processed_sha256'])['pages']
        for k,a in acts.items():
            for p in pages:
                for m in re.finditer(re.escape(a['short_title'])+r'(?:,?\s+'+str(a['year'])+r')?\s*\(([A-Z][A-Za-z.]{1,9})\)',p['text']):
                    local[norm(m[1])].add(k)
        for m in mentions.values():
            if m['type'] not in ('statute','provision'):continue
            ref=m if m['type']=='statute' else mentions.get(m.get('statute'),{})
            label=ref.get('normalized','')
            result=link(label,m['normalized'] if m['type']=='provision' else '',acts,index,local)
            links.append(dict(document=doc['document_id'],mention=m['id'],kind=m['type'],**result))
    check(sum(counts.values())==53337 and sum(x['count'] for x in table)==35231,'aggregate')
    table.extend(dict(kind='provision',status='surface_only',label=k,count=v) for k,v in counts.items())
    save(HOME/'validation/derived_links.json',links)
    return freq,sorted(table,key=lambda x:-x['count']),counts,links

SAMPLE=[x['document_id'] for x in csvrows(INPUTS[4]) if x['batch']=='1'][:10]


def priorities(freq):
    import math
    out=[]
    evidence=read(HERE/'statute_sources.json')
    def add(title,year,num,domain,url,status='operative status pending',local=False,aliases=()):
        label=title+' '+year
        bare=freq[norm(title)]
        dated=freq[norm(label)]
        hits=bare+dated+sum(freq[norm(x)] for x in aliases)
        if title in ('Consumer Protection Act','Income Tax Act'):hits-=bare
        transition=any(x in status for x in ('legacy','successor','historical'))
        diversity=domain in ('constitutional','labour','tax','family','environment','technology','IP','consumer','property')
        score=round(10*math.log2(1+hits)+15*transition+12*local+8*diversity+5*(domain in ('procedure','evidence','constitutional','limitation')),2)
        out.append(dict(title=title,year=year,number=num,domain=domain,dated=dated,bare_context_only=bare,
            indicator_hits=hits,cues='|'.join(aliases),score=score,status=status,evidence=evidence.get(label,url),
            availability='local research only' if local else 'indexed lead only',applicability='unverified'))
    for r,domain in zip(csvrows(A1),'constitutional criminal criminal procedure procedure evidence evidence motor contract technology procedure consumer'.split(),strict=True):
        k=r['id']
        state='historical repeal and savings review' if k in PREVIOUS.values() else 'successor candidate' if k in PREVIOUS or k=='consumer' else 'status pending'
        add(r['title'],r['year'],r['act_number_or_citation'],domain,r['direct_url'],state,bool(r['local_path']),
            {'iea':['evidence act','evidence act 1872'],'ipc':['penal code 1860']}.get(k,[]))
    for r,domain in zip(csvrows(A2),'contract arbitration commercial procedure civil limitation commercial corporate insolvency banking IP IP IP IP'.split(),strict=True):
        title=r['statute']
        if title in ('Indian Contract Act','Code of Civil Procedure'):continue
        num=r['act_number_year']
        add(title.removesuffix(' 2015'),'2015' if title.endswith('2015') else num.split('/')[-1],num,domain,r['india_code_evidence'])
    for title,domain in zip(list(evidence)[:9]+['Income Tax Act 2025'],
            'property property consumer family family environment tax labour banking tax'.split(),strict=True):
        name,y=re.match(r'(.+?) (\d{4})',title).groups()
        state={'1986':'legacy repeal candidate' if domain=='consumer' else 'status pending','1947':'legacy transition check',
               '1961':'legacy transition check','2025':'successor candidate'}.get(y,'status pending')
        add(name,y,'',domain,evidence[title],state,aliases=['sarfaesi act'] if domain=='banking' else [])
    return [dict(rank=i,**r) for i,r in enumerate(sorted(out,key=lambda x:-x['score']),1)]

def sources(selected):
    rows=[]
    def add(title,who,url,kind,access,terms='No reuse clearance',policy='',sha=''):
        rows.append(dict(title=title,publisher=who,url=url,format=kind,access=access,terms=terms,policy=policy,sha256=sha))
    for k,r in selected.items():
        add(r['title'],r['source_url'].split('/')[2],r['direct_url'],'court PDF','local checksum verified',r['usage_restrictions'],r['policy_url'],r['sha256'])
    for who,url,access in [('India Code','https://www.indiacode.nic.in/','web redirect, no readable lines. Direct timeout'),
          ('Legislative Department','https://legislative.gov.in/','web redirect, no readable lines. Direct timeout'),
          ('eGazette','https://egazette.gov.in/','web inaccessible. Direct timeout'),
          ('Ministry of Home Affairs','https://www.mha.gov.in/','web accessible')]:
        add('Portal',who,url,'HTML',access)
    add('Criminal law transition','Ministry of Home Affairs',MHA,'PDF','indexed parliamentary answer only')
    for t,url in read(HERE/'statute_sources.json').items():
        add(t,url.split('/')[2],url,'PDF' if '.pdf' in url.lower() else 'HTML','search index evidence only')
    return rows

def report(name,title,body):
    save(REPORT/('A2_9_'+name+'.md'),'# '+title+'\n\n'+body.strip()+'\n')

def reports(selected,results,freq,table,counts,links,tests):
    ranking=priorities(freq)
    for name,data in [('CORPUS_STATUTORY_FREQUENCY_REPORT',table),('STATUTORY_PRIORITY_INVENTORY',ranking),
                      ('AUTHORITATIVE_SOURCE_REGISTRY',sources(selected))]:
        save(REPORT/('A2_9_'+name+'.csv'),data)
    groups,c,urls=legacy()
    report('EXISTING_STATUTORY_REPOSITORY_AUDIT','Statutory holdings before import',f"""Read-only immutable SQLite snapshot, empty WAL. legal_documents contained {c['ACT']} ACT rows and {c['JUDGMENT']} additional JUDGMENT rows identified by article, section or Constitution titles. These resolve to {len(groups)} title families, {len(urls)} distinct source URLs and {sum(n-1 for n in urls.values())} excess URL occurrences. Title screening can miss other misclassifications.

"""+'\n'.join(f'- {name} ({v})' for name,v in groups.items())+f"""

Indian Kanoon references, including a Constitution copy with unconfirmed edition. {c['PDF']} PDF paths exist and {c['text']} rows carry extracted text. The ACT entries have descriptions without extracted bodies. No populated detected language fields. English headings alone cannot verify document language or completeness. No reliable version, amendment, structured subsection, official number or permission registry found in this table. Exclude from authoritative ingestion. hybrid_search.py uses query_intelligence statute_title_matches and topical filters. This cannot resolve a provision as of a date.

Separately the A1.5 manifest supplies nine English court copies and three held candidates. See the priority CSV for Act numbers and the source registry for URLs and rights. Gated benchmark collections remain outside the repository.""")
    report('SOURCE_ACCESS_AND_RIGHTS_REPORT','Internal research use only',"""Credit the District Courts of Pathanamthitta and Nalanda on every excerpt. Preserve source URLs, dates, original checksums and accurate context. A1.5 documented conditional reference use. Court policy pages timed out on direct recheck. Third-party content is excluded from any inferred grant. No commercial, training or publication clearance.

See A2_9_AUTHORITATIVE_SOURCE_REGISTRY.csv and the priority inventory. Portal checks were limited to HTML or indexed evidence. No statutory document GETs. India Code leads and original Gazette, amendment, rule, regulation and commencement sources require item-specific verification. Court hosting establishes provenance but cannot certify consolidation. No unofficial substitutes.""")
    report('VERSION_AWARE_STATUTORY_ARCHITECTURE','Statutory records and evidence',"""statutes.py defines executable record constructors. All storage is under evaluation/corpus/data/statutes/pass_01. raw/references.json pins original external files. Never relocate without checksum verification. source, enactments, aliases and versions preserve A1 fields, numbers, titles and rights. Act identity uses jurisdiction, number and numbering year independently of short-title year. Version identity adds PDF SHA-256. Language is English for these sources. Parent and unsupported dates are nullable. Separate records are required for rules, amendments and notifications.

parsed stores unmodified PyMuPDF page strings. provisions stores version-specific anchors, hierarchy hints, original and whitespace-folded fragments and nullable effective bounds. Offsets count Unicode code points from zero with exclusive ends, physical pages from one. relationships supports """+', '.join(KINDS)+""". All edges are candidates. No successor equivalence. validation holds sample links separately. Atomic checked writes reject changed outputs. Run statutes.py for dry verification, --execute for local import and --audit for sealed verification. Two-worker ceiling, sequential local reads.

Ranking uses ten times log2(1 + cue hits), plus 15 for transition, 12 for local feasibility, 8 for selected breadth gaps and 5 for cross-module procedural, evidence, limitation or constitutional utility. Bare tax and consumer titles are excluded from competing edition scores. Other bare and alias cues are demand indicators only. Dates and legal importance cannot be derived from these scores.""")
    report('PILOT_ACQUISITION_REPORT','Local pilot',f"""Dry run passed for {len(selected)} distinct enactments. Reused {sum(int(r['size_bytes']) for r in selected.values()):,} bytes by checksum reference. Zero new PDF downloads, transfer bytes or failed document attempts. All eligible A1 references fit the ten-item cap. Three historical pairs, procedure, contract and technology cover the feasible pilot. Constitution, motor and consumer leads remain on hold. The first priorities by indicator score are """+', '.join(x['title']+' '+x['year'] for x in ranking[:6])+'.')
    types=Counter()
    edges=Counter()
    lines=[]
    for k,r in results.items():
        types.update(r['types']);edges.update(r['edges'])
        lines.append(f"|{k}|{r['pages']}|{r['types']['section']}|{sum(r['types'].values())}|")
    report('PROVISION_EXTRACTION_REPORT','Candidate fragments',"""|Source|Pages|Section anchors|All fragments|
|---|---:|---:|---:|
"""+'\n'.join(lines)+f"""

{dict(types)}. Counts include partial, page-bounded fragments. Repeated headings, columns, inline clauses, footnotes and schedule transitions can mislead the parser. Page text retains annotations and continuations. No missing text reconstructed. IPC starts on physical page 27, Evidence Act on 9. Contract numbering resumes at printed 124. No constitutional text admitted.

The separate frequency CSV combines the authorized instrument aggregate with a count-only pass on expansion provision labels. Most frequent surfaces {counts.most_common(8)}. Section numbers span unrelated Acts. No judgment-level relinking in this count pass.""")
    report('TEMPORAL_METADATA_REPORT','Historical scope',f"""Nine reported enactment dates from A1.5. Only BNSS carries explicit publication and assent fields here (page 1). Evidence Act page 1 reports a March 2020 update. No verified validity intervals, commencement dates or historical reconstructions. Null means unknown. Keep printed amendments and subsequent notifications separate.

[MHA transition evidence]({MHA}) identifies IPC/BNS, CrPC/BNSS and IEA/BSA. {edges['REPEALS']} explicit repeal passages captured. Review savings and exceptions before using any date. No direct amendment instruments admitted, zero AMENDS edges. The priority CSV flags transition leads including consumer, labour and tax legislation. An indexed identity alone cannot establish present operation.""")
    stat=Counter((x['kind'],x['identity']) for x in links)
    report('PILOT_LINKING_REPORT','Ten-document adapter check',f"""First ten Batch 01 IDs in sealed inventory order. {len(links)} mentions. {dict(stat)}. {sum(x['provision']=='identifier_found' for x in links)} simple section identifiers found. Zero version or applicability determinations. Exact normalized titles, confirmed aliases, numbered Acts and local parenthetical abbreviations only. Missing linked instruments and complex or grouped provision numbers remain open. IT Act is ambiguous outside local context. Preserve the source mentions. See validation/derived_links.json.""")
    report('PILOT_QUALITY_REPORT','Technical checks',f"""Nine technical references and nine unique versions. All SHA-256 pins, identity fields, raw page spans and per-version anchor IDs checked. No quarantine. {sum(types.values()):,} candidate anchors. {dict(edges)}. Mixed encodings, joined words, edition gaps and footnote confusion still require inspection. No statutory accuracy or currency certification. {tests} offline tests passed. A2.8 verification includes algorithm lock and scoped production, B0 and backup fingerprints.""")
    return dict(types=types,edges=edges,priorities=len(ranking),links=len(links),identifiers=sum(x['provision']=='identifier_found' for x in links))


HAND=HOME/'manifests/handoff.json'

def audit():
    h=load(HAND,HAND.with_suffix('.sha256').read_text().strip())
    for path,sha in h['files'].items():check(file_hash(ROOT/path)==sha,path)
    ids=set()
    for k,r in read(HOME/'source/registry.json').items():
        check(file_hash(Path(r['local_path']))==r['sha256'],'raw')
        pages=read(HOME/f'parsed/{k}.json')
        units=read(HOME/f'provisions/{k}.json')
        valid(pages,units)
        for u in units:
            check(u['id'] not in ids,'identity')
            ids.add(u['id'])
        for edge_record in read(HOME/f'relationships/{k}.json'):
            e=edge_record['evidence']
            if 'surface' in e:
                check(pages[e['page']-1][slice(*e['span'])]==e['surface'],'relationship proof')
    guard(0)
    print('verified',file_hash(HAND),len(h['files']),len(ids),usage(),shutil.disk_usage(DATA).free)

def run():
    import sys,subprocess
    selected=preflight()
    save(HOME/'logs/dry.json',dict(limits=LIMITS,selected=list(selected),attempts=0,transferred=0))
    a,index,res=process(selected)
    check(all(v['status']=='technical_reference' for v in res.values()),'quarantine review')
    freq,table,c,links=demand(a,index)
    tests=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s','evaluation/corpus','-p','test_*.py'],
                         cwd=ROOT,capture_output=True,text=True)
    print(tests.stderr[-1300:],flush=True)
    check(tests.returncode==0 and 'Ran 151 tests' in tests.stderr and tests.stderr.strip().endswith('OK'),'tests')
    stats=reports(selected,res,freq,table,c,links,151)
    verify_final()
    report('PASS_01_CLOSURE','A2.9 Pass 1 | local technical pilot',"""Nine internal research references imported from A1.5, no new source downloads. No legal validation, production eligibility or full-corpus linking. All 135 original plus 16 new tests passed. No independent legal evaluation performed. Raw files remain at their recorded external locations.

The 34-item inventory supports planning toward 30–50 enactments. Additional rights clearance, official editions, historical notifications, state amendments and source-specific parser review are required. Re-budget before expansion. No A2.10 work. See evaluation/corpus/data/statutes/pass_01/manifests/handoff.json and its adjacent digest. Verify with backend_fastapi/venv/Scripts/python.exe -B evaluation/corpus/statutes.py --audit.""")
    paths=INPUTS+list(REPORT.glob('A2_9_*'))+[p for p in HOME.rglob('*') if p.is_file() and p.parent!=HAND.parent]
    save(HAND,dict(stage='A2.9 Pass 1',status='internal technical reference only',a28=PIN,
        limits=LIMITS,tests=151,records=res,statistics=stats,attempts=0,transferred=0,
        workspace_preseal=usage(),legally_verified=0,production_eligible=0,files={rel(p):file_hash(p) for p in paths}))
    save(HAND.with_suffix('.sha256'),file_hash(HAND))
    audit()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--execute',action='store_true')
    mode.add_argument('--audit',action='store_true')
    args=parser.parse_args()
    if args.audit or args.execute and HAND.with_suffix('.sha256').exists():
        preflight()
        audit()
    elif args.execute:
        with first.exclusive(HOME.parent/'pass1'):run()
    else:preflight()
