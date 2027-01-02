"""A2.10 offline planning. No import of application code that initializes models."""
import ast,ctypes,csv,gzip,html,io,json,math,os,platform,random,re,shutil,sqlite3,statistics,sys,winreg
from pathlib import Path
from collections import Counter,defaultdict
from types import SimpleNamespace
from importlib.metadata import version,PackageNotFoundError,distribution
import statutory_links as a
from statutory_links import BASE,DATA,ROOT,REPORT,HERE,OUT,MIB,first,load,read,check,rel,csvrows,file_hash
WORK=DATA/'scalability/a2_10'
BE=ROOT/'backend_fastapi'
SERV=BE/'app/services'
DB=BE/'nyayaai.db'
CACHE=Path.home()/'.cache/huggingface/hub'
MODEL=CACHE/'models--BAAI--bge-m3'
PIN='c68e87030f90e4c0cbbbec081b5e47b30cb0f50fc98c7caffada6ae9835c2494'
INV=a.s.INPUTS[4]
SEED=20270102
G=1024*MIB
def save(p,obj):
    if p.suffix=='.csv':
        buf=io.StringIO(newline='')
        w=csv.DictWriter(buf,fieldnames=list(obj[0]))
        w.writeheader()
        w.writerows(obj)
        obj=buf.getvalue()
    raw=(obj if isinstance(obj,str) else json.dumps(obj,ensure_ascii=False,indent=1)).encode()
    check(shutil.disk_usage(DATA).free>8*G+len(raw)+MIB,'disk')
    check(p.resolve().is_relative_to(WORK.resolve()) or p.parent==REPORT and p.name.startswith(('A2_10_','A2_11_')),'scope')
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():check(p.read_bytes()==raw,'immutable '+str(p))
    else:
        with p.open('xb') as f:f.write(raw)

def size(d):
    return sum(p.stat().st_size for p in d.rglob('*') if p.is_file())

def stats(x):
    y=sorted(x)
    return dict(n=len(x),total=sum(x),mean=statistics.mean(x),median=statistics.median(x),min=y[0],
                p90=y[math.ceil(.9*len(y))-1],p95=y[math.ceil(.95*len(y))-1],max=y[-1])

def hardware():
    kernel=ctypes.windll.kernel32
    buf=ctypes.create_string_buffer(64)
    ctypes.c_ulong.from_buffer(buf).value=64
    check(kernel.GlobalMemoryStatusEx(buf),'RAM')
    ram,avail=(ctypes.c_uint64.from_buffer(buf,i).value for i in (8,16))
    length=ctypes.c_ulong()
    kernel.GetLogicalProcessorInformationEx(0,None,ctypes.byref(length))
    buf=ctypes.create_string_buffer(length.value)
    cores=None
    if kernel.GetLogicalProcessorInformationEx(0,buf,ctypes.byref(length)):
        offset=cores=0
        while offset<length.value:
            offset+=ctypes.c_ulong.from_buffer(buf,offset+4).value
            cores+=1
    def reg(path,name):
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,path) as k:return winreg.QueryValueEx(k,name)[0]
    cpu=reg(r'HARDWARE\DESCRIPTION\System\CentralProcessor\0','ProcessorNameString')
    gpu=[]
    for n in range(8):
        try:gpu.append(reg(r'SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'+f'\\{n:04d}','DriverDesc'))
        except OSError:pass
    libs={}
    for name in 'numpy torch sentence-transformers transformers tokenizers SQLAlchemy PyMuPDF faiss-cpu pyarrow'.split():
        try:libs[name]=version(name)
        except PackageNotFoundError:libs[name]='not found'
    cuda=[l for l in Path(distribution('torch').locate_file('torch/version.py')).read_text().splitlines() if l.startswith('cuda')]
    main=(MODEL/'refs/main').read_text().strip()
    snap=MODEL/'snapshots'/main
    caches={p.name:size(p) for p in CACHE.glob('models--*')}
    weights={str(p.relative_to(MODEL)):p.stat().st_size for p in (MODEL/'snapshots').rglob('*') if p.suffix in ('.bin','.safetensors')}
    pins={p.name:file_hash(p) for p in snap.glob('*.json')}
    return dict(os=platform.platform(),machine=platform.machine(),cpu=cpu,cores=cores,logical=os.cpu_count(),
        ram=ram,available=avail,gpu_drivers=gpu,smi=bool(shutil.which('nvidia-smi')),cuda_build=cuda,
        python=sys.version,venv=rel(Path(sys.executable)),libs=libs,sqlite=sqlite3.sqlite_version,
        volumes={d:shutil.disk_usage(d)._asdict() for d in {ROOT.anchor,CACHE.anchor}},
        caches=caches,module2=size(BE/'module2_local'),main=main,weights=weights,pins=pins,
        hidden=read(snap/'config.json')['hidden_size'],tokenizer=read(snap/'tokenizer_config.json').get('tokenizer_class'))

def dbinfo():
    wal=Path(str(DB)+'-wal')
    check(not wal.exists() or not wal.stat().st_size,'active WAL')
    db=sqlite3.connect(DB.as_uri()+'?mode=ro&immutable=1',uri=True)
    db.execute('pragma query_only=on')
    def row(sql):return db.execute(sql).fetchone()
    result=dict(files={p.name:p.stat().st_size for p in BE.glob('nyayaai*.db*') if p.is_file()},
        fts=row("select sqlite_compileoption_used('ENABLE_FTS5')")[0],journal=row('pragma journal_mode')[0],
        indexes={},plan=[],sha256=file_hash(DB))
    for t in ['legal_documents','multilingual_index']:
        result['indexes'][t]=[[x[1],x[2],[y[2] for y in db.execute('pragma index_info('+x[1]+')')]] for x in db.execute('pragma index_list('+t+')')]
    result['plan']=db.execute('explain query plan select document_id,embedding_vector from multilingual_index where model_name=? and embedding_dim=?',('BAAI/bge-m3',1024)).fetchall()
    result['vectors']=db.execute('select model_name, embedding_dim,count(*),count(distinct document_id),sum(length(embedding_vector)),sum(length(cast(chunk_text as blob))) from multilingual_index group by 1,2').fetchall()
    result['docs']=row('select count(*),sum(length(embedding)),sum(length(multilingual_embedding)) from legal_documents')
    result['page']=row('pragma page_size')[0]
    result['freepages']=row('pragma freelist_count')[0]
    result['dimensions']=Counter(len(json.loads(v)) for v, in db.execute('select embedding_vector from multilingual_index'))
    db.close()
    return result

def chunk_functions():
    env=dict(re=re,html=html,LegalDocument=object)
    for file in ['legal_document_processor','multilingual_indexing_service']:
        p=SERV/(file+'.py')
        tree=ast.parse(p.read_text(encoding='utf-8-sig'))
        for node in ast.walk(tree):
            if isinstance(node,ast.Assign) and getattr(node.targets[0],'id','') in ('CHUNK_SIZE','CHUNK_OVERLAP'):
                env[node.targets[0].id]=ast.literal_eval(node.value)
            if isinstance(node,ast.FunctionDef) and node.name in ('_chunk_text','_best_text','number_paragraphs','clean_judgment_text'):
                node.decorator_list=[]
                exec(compile(ast.Module(body=[node],type_ignores=[]),str(p),'exec'),env)
    check((env['CHUNK_SIZE'],env['CHUNK_OVERLAP'])==(6000,500),'chunk config')
    return env

def sample(rows,h):
    from tokenizers import Tokenizer
    tok=Tokenizer.from_file(str(MODEL/'snapshots'/h['main']/'tokenizer.json'))
    tok.no_truncation()
    tok.no_padding()
    env=chunk_functions()
    rng=random.Random(SEED)
    by_size=sorted(rows,key=lambda r:(int(r['pages']),r['document_id']))
    results=[]
    for i in range(100):
        block=by_size[i*len(rows)//100:(i+1)*len(rows)//100]
        r=rng.choice(block)
        path=ROOT/r['processed']
        check(path.resolve().is_relative_to((DATA/'expansion').resolve()),'scope')
        obj=load(path,r['processed_sha256'])
        raw='\n'.join(p['text'] for p in obj['pages']).strip()
        cleaned=env['clean_judgment_text'](raw)
        text=env['_best_text'](SimpleNamespace(judgment_text=cleaned))
        chunks=env['_chunk_text'](text)
        tokens=[len(tok.encode(chunk).ids) for chunk in chunks]
        results.append(dict(document_id=r['document_id'],batch=r['batch'],year=r['year'],domain=r['primary'],pages=int(r['pages']),
            chars=len(text),text_bytes=len(cleaned.encode()),paragraph_bytes=len(json.dumps(env['number_paragraphs'](cleaned)).encode()),
            chunks=len(chunks),chunk_bytes=sum(len(x.encode()) for x in chunks),tokens=sum(tokens),max_tokens=max(tokens),
            overlap=sum(map(len,chunks))-len(text)))
    return results


def profile(rows):
    # Pilot uses inventory file metadata only. Protected validation subtree excluded.
    bags=defaultdict(list)
    assigned=set()
    def add(group,p):
        if p in assigned:return
        assigned.add(p)
        bags[group].append(p.stat().st_size)
    batches=defaultdict(list)
    sizes=[]
    review=Counter()
    sample_edges=[]
    for r in rows:
        group='pilot' if r['batch']=='0' else 'expansion'
        total=0
        for field in ('pdf','processed','enriched','corrected'):
            if not r[field]:continue
            p=ROOT/r[field]
            add(group+' '+field,p)
            if field!='corrected':total+=p.stat().st_size
        batches[r['batch']].append(total)
        sizes.append((total,r['document_id']))
        if group=='pilot':continue
        review['sensitivity']+=bool(r['sensitivity'])
        review['technical']+=bool(r['technical_review'])
        review['screen_pool']+=not (r['sensitivity'] or r['technical_review'])
        review['conflicts']+=bool(r['conflicts'])
        review['domain_edges']+=1+len([k for k in r['secondary'].split('|') if k])
        raw=(ROOT/r['enriched']).read_text(encoding='utf8')
        at=re.search(r'"relationships"\s*:\s*\[',raw).end()-1
        edges,end=json.JSONDecoder().raw_decode(raw,at)
        review['edges']+=len(edges)
        sample_edges.append(len(raw[at:end].encode()))
    check(review['edges']==130425,'relationship count')
    for root in DATA.iterdir():
        if root.name in ('validation','scalability'):continue
        for p in root.rglob('*'):
            if p in assigned or not p.is_file():continue
            parts=p.relative_to(DATA).parts
            if root.name=='statutes':
                name='statutory derived links' if p.name.endswith('.jsonl.gz') else 'statutory registries and processing'
            elif 'quarantine' in parts or p.suffix=='.pdf':name='quarantine and nonmember raw'
            elif 'registry' in parts or p.name in ('citations.json','citation_links.csv'):name='citation registry and derived links'
            elif 'a2_7_11' in parts:name='development work and manifests'
            elif 'logs' in parts or p.suffix=='.jsonl':name='logs'
            elif 'validation' in parts:name='expansion quality profiles'
            else:name='metadata ledgers and other supporting files'
            add(name,p)
    for p in (DATA/'validation').glob('*'):
        if p.is_file():add('evaluation metadata',p)
    for d in [DATA/'validation/a2_7_1/development',DATA/'validation/a2_7_13']:
        for p in d.rglob('*'):
            if p.is_file():add('evaluation development and handoff',p)
    add('evaluation metadata',DATA/'validation/a2_7_1/audit.json')
    for r in read(a.HOME/'raw/references.json').values():add('external court PDFs',Path(r['local_path']))
    footprint=sum(map(sum,bags.values()))
    extras={'relationships embedded expansion only':sample_edges,'all core documents':[x[0] for x in sizes]}
    extras.update({'core batch '+k:v for k,v in batches.items()})
    for name,d in [('evaluation datasets',ROOT/'evaluation/datasets'),('evaluation snapshots',ROOT/'evaluation/snapshots'),
                   ('existing reports',ROOT/'evaluation/reports')]:
        extras[name]=[f.stat().st_size for f in d.rglob('*') if f.is_file() and not f.name.startswith(('A2_10_','A2_11_'))]
    profile=[dict(group=k,additive=int(k in bags),**stats(v)) for k,v in {**bags,**extras}.items() if v]
    return dict(profile=profile,footprint=footprint,largest=sorted(sizes,reverse=True)[:5],review=review)

def provider(rows):
    from datetime import datetime
    from hashlib import sha256
    from urllib.parse import quote
    env=dict(datetime=datetime,sha256=sha256,quote=quote,re=re)
    source=SERV/'open_courts.py'
    nodes=[n for n in ast.parse(source.read_text()).body if isinstance(n,ast.FunctionDef) and n.name in ('candidate','root')]
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(source),'exec'),env)
    keys=Counter()
    c=Counter()
    for i in range(1,6):
        items=first.selected() if i==1 else read(a.s.first.WORK.parent/f'pass_02/batch_{i:02}/candidates.json')['items']
        for r in rows:
            if int(r['batch'])!=i:continue
            raw=items[r['document_id']]['original']
            try:rec=env['candidate']('supreme','metadata/parquet/year='+r['year']+'/metadata.parquet',raw)
            except (TypeError,ValueError):rec=None
            if rec and rec['url']==r['source_url']:
                keys[rec['key']]+=1
                c['matched']+=1
                if not r['sensitivity'] and not r['technical_review']:c['screen_pool']+=1
            else:c['review']+=1
    c['duplicate_keys']=sum(v-1 for v in keys.values())
    return c


BANDS={'low':(.85,.15,.03,256),'expected':(1,.25,.05,384),'high':(1.35,.40,.08,640)}
TARGETS=(1000,2000,5000,10000,25000)

def budget(n,band,m,p,free):
    check(n>=0 and free>=0,'inputs')
    f,dbpad,idxpad,tmp=BANDS[band]
    r=m['sample']
    db=m['db']
    mean=lambda k:statistics.mean(x[k] for x in r)
    docs,mini,firstvec=db['docs']
    count=math.ceil(n*f*mean('chunks'))
    json_bytes=math.ceil(count*db['vectors'][0][4]/db['vectors'][0][2])
    duplicates=math.ceil(n*(firstvec+mini)/docs)
    text=math.ceil(n*f*mean('chunk_bytes'))
    doc=math.ceil(n*f*(mean('text_bytes')+mean('paragraph_bytes')+16384))
    meta=256*count
    payload=json_bytes+duplicates+text+doc+meta
    overhead=math.ceil(dbpad*payload)
    index=math.ceil(idxpad*payload)
    clone=db['files'][DB.name]
    b1=clone+payload+overhead+index
    temporary=tmp*MIB
    extra=max(0,n-1000)
    actual={x['group']:x['total'] for x in p['profile']}
    scale=lambda k:math.ceil(actual[k]*extra*f/860)
    raw=scale('expansion pdf')
    processed=scale('expansion processed')
    enriched=scale('expansion enriched')
    marginal=read(OUT/'handoff.json')['storage']['preseal_bytes']/760
    growth=max(raw+processed+enriched,math.ceil(extra*f*(marginal+actual['statutory derived links']/860)))
    peak=b1+growth+temporary
    remain=free-peak
    emb=dict(judgments=n,band=band,chunks=count,bge_float32=count*4096,bge_float16_hypothetical=count*2048,
             chunk_json=json_bytes,chunk0_and_minilm_json=duplicates,chunk_text=text,chunk_metadata=meta,
             document_text_paragraphs_and_metadata=doc,db_padding=overhead,index_allowance=index,
             optional_flat_float32_copy_excluded=count*4096,clone=clone,b1_persistent=b1,temporary=temporary)
    scenario=dict(judgments=n,band=band,additional=extra,chunks=count,added_raw=raw,added_processed=processed,
        added_enriched=enriched,embedded_relationships_subset=scale('relationships embedded expansion only'),
        additional_corpus=growth,serialized_vectors=json_bytes+duplicates,db_index_overhead=overhead+index,
        b1_database=b1,temporary=temporary,peak_increment=peak,free_at_peak=remain,
        extra_free_needed=max(0,8*G-remain),storage_fits=remain>=8*G,
        additional_processing_and_enrichment_seconds=round(extra*f*(384.48+293.67)/760,1),
        embedding_seconds='unknown')
    return emb,scenario

def publish():
    m=read(WORK/'measurements.json')
    h,d,r=m['hardware'],m['db'],m['sample']
    p=read(WORK/'profile.json')
    audit=read(WORK/'audit.json')
    checkpoint=read(WORK/'checkpoint.json')
    free=h['volumes'][ROOT.anchor]['free']
    margin=(free-8*G)/G
    prof={x['group']:x for x in p['profile']}
    files=[]
    def report(name,title,body):
        path=REPORT/(('A2_10_'+name) if name!='next' else 'A2_11_HANDOFF_INSTRUCTIONS')
        path=path.with_suffix('.md')
        save(path,'# '+title+'\n\n'+body.strip()+'\n')
        files.append(path)
    def table(name,data):
        path=REPORT/('A2_10_'+name+'.csv')
        save(path,data)
        check(len(csvrows(path))==len(data),name)
        files.append(path)
    table('CHUNK_DISTRIBUTION_REPORT',r)
    table('CORPUS_STORAGE_PROFILE',p['profile'])
    budgets=[budget(n,b,m,p,free) for n in TARGETS for b in BANDS]
    table('EMBEDDING_STORAGE_ESTIMATES',[x for x,y in budgets])
    table('EXPANSION_SCENARIOS',[y for x,y in budgets])
    pool={b:budget(803,b,m,p,free) for b in BANDS}
    expected=pool['expected'][0]
    high=pool['high'][0]
    summ=stats([x['chunks'] for x in r])
    total=lambda k:sum(x[k] for x in r)
    cpu=h['cpu']
    report('HARDWARE_RESOURCE_AUDIT','Local hardware and runtime',f"""Windows build {platform.version()} ({h['machine']}). {cpu}, {h['cores']} physical cores and {h['logical']} logical processors. Windows physical memory {h['ram']/G:.2f} GiB, {h['available']/G:.2f} GiB available at observation. CIM denied access. Used Windows topology, memory APIs and registry instead. Display driver {h['gpu_drivers']}. Dedicated and available VRAM unknown. No nvidia-smi found. Installed PyTorch reports no CUDA build. Budget for CPU.

{h['venv']} running Python {h['python']}. SQLite {h['sqlite']}. Package versions {h['libs']}.

C drive {h['volumes'][ROOT.anchor]['total']/G:.2f} GiB total, {free/G:.3f} GiB free, {margin:.3f} GiB above reserve. All relevant roots share this volume. backend_fastapi/module2_local {h['module2']/MIB:.2f} MiB. Hugging Face hub under ~/.cache/huggingface/hub, logical bytes below. Links can share allocations.

"""+'\n'.join(f'- {name} {v:,}' for name,v in h['caches'].items())+f"""

BGE refs/main {h['main']}. Weight SHA-256 by relative snapshot path

"""+'\n'.join(f'- {name} {v}' for name,v in checkpoint['weights'].items())+f"""

SQLite files and sidecars in bytes {d['files']}. No separate active FAISS index located. Measurement JSON records tokenizer and configuration digests. Neither cached revision proves the weight revision used to create B0 rows.""")
    report('EXISTING_RETRIEVAL_ARCHITECTURE','Phase I retrieval as implemented',f"""1. acquisition_repository.Repository.store cleans text and stores numbered paragraphs, metadata and a 384-dimensional all-MiniLM-L6-v2 JSON vector from up to 8,000 characters. Multilingual indexing prefers judgment_text, extracted_text, description, summary then title. It strips HTML and windows at 6,000 characters with 500 overlap, including the final short tail.
2. The configured default and all {d['vectors'][0][2]} stored chunk vectors identify BAAI/bge-m3, dimension 1,024 confirmed from vector lengths and cached config. SentenceTransformer loads by name without a revision pin, Windows Torch threads set to one. Cached {h['tokenizer']} fast tokenizer. Normalized encoding with 8,000-character cap and batch size four. Retries individually. Model instances are cached. Existing chunk index, SHA-256, model, dimension, language and vector validity govern reuse. Document locks and staged writes protect updates. Chunk zero is copied as JSON into legal_documents.
3. The public multilingual API requests official_only. document_repository accepts validated Indian Kanoon identities or documented Dattam keys and URLs, deduplicates by provider and checks completed indexing, document vector and compatible chunk zero. It does not make an arbitrary account upload publicly searchable. The lower-level search defaults to official_only false. Keep direct internal calls isolated and enforce ownership separately.
4. multilingual_search_service streams compatible rows in groups of 128. NumPy cosine, optional language selection and expanded query variants use max(original, .55 original + .45 strongest variant). Per-document best chunk prefers direct provision evidence, then similarity and chunk ID. Fetch metadata in groups of 400. Top-k defaults to 10 and caps at 50. Planned ranking may scan all documents first.
5. semantic_search_service adds ASCII MiniLM cosine and an indexed identifier fallback. query_intelligence applies citation, number, provision, title, caption, token coverage, fuzzy and intent gates. General fusion is .78 semantic + .22 positive MiniLM + .14 coverage + .08 overlap after thresholds. Deduplication and score-gap cutoffs (.35 or .105) can shorten results.
6. hybrid_search requests 50 local results, filters type, year and court, checks sufficiency before optional live Indian Kanoon, merges identities and can diversify. Freeze local-only routes, language handling, translation/cache state, query expansions, paging and limits. No active BM25, FTS ranking or FAISS call found in this path. Comparison-service chunking is separate.""")
    report('DATABASE_SCALABILITY_REPORT','SQLite feasibility',f"""Read-only immutable inspection with zero WAL length. Phase I config requests WAL and a 30 s busy timeout. The immutable connection's reported journal mode cannot describe live contention. No dbstat virtual table available. Page size {d['page']}, freelist {d['freepages']}. The {d['files'][DB.name]/MIB:.2f} MiB file includes all tables and indexes. No per-index allocation claimed.

legal_documents has {d['docs'][0]} rows with ID, external ID, case name, file hash, type and unique source_file/category access paths. multilingual_index has {d['vectors'][0][2]} rows with text, hash, JSON vector, model, dimension and language. Document, language and unique document/chunk/model indexes support lookup and resume. No dedicated court, year, citation, owner or provision index observed. Metadata and lexical gates can require scanning. The compatible-vector predicate alone plans SCAN multilingual_index. Citation and statutory evidence use text or metadata, not the A2.9 graph.

Four read-only passes over existing BGE rows, selecting and JSON-decoding only, took {[round(x,3) for x in checkpoint['decode_seconds']]} seconds. No vector inference, ranking or concurrency measured. This probe excludes joins and query encoding. Historical Phase I retrieval means were 6.675 s English, 7.616 s Tamil and 7.414 s Hindi. Neither measurement gives embedding throughput. BGE per-query decoding grows with compatible chunk count. Use bounded readers, one writer and WAL monitoring. Keep expensive writes out of the frozen evaluation window.

SQLite and NumPy suffice for an isolated trial. FTS5 compile flag {d['fts']} could support lexical candidates in B2 after recall tests. A separate dense index adds at least another vector copy plus IDs and implementation overhead. Consider ANN only after latency and ranking comparisons. Consider a server database if measured writer contention or isolation needs exceed SQLite. No alternative was implemented.""")
    report('GRAPH_STORAGE_FEASIBILITY','Dependency and provenance sizing',f"""Authorized 860-document enrichment contains 130,425 candidate relationships. Their serialized JSON arrays occupy {prof['relationships embedded expansion only']['total']/MIB:.2f} MiB inside enrichment. The derived statutory files contain 88,568 occurrences, including unmatched records. Judicial lookup has 159 exact derived matches. All of these are technical evidence only.

Optional relational sizing for NyayaRipple and NyayaTrace, outside B1. Allow 256 bytes per judgment, 512 per enactment and edition, 160 per section anchor, 128 per relationship or statutory occurrence or exact judicial link, 48 per domain assignment, 96 per evidence pointer and 256 per judgment provenance row. Using 860 judgments, nine enactments, nine editions, 2,672 anchors, {p['review']['domain_edges']} domain assignments, one version edge per edition and one evidence pointer per candidate gives approximately {(860*512+18*512+2672*160+(130425+88568+159+9)*224+1271*48)/MIB:.1f} MiB before indexes. With 50% overhead allow {1.5*(860*512+18*512+2672*160+(130425+88568+159+9)*224+1271*48)/MIB:.1f} MiB. This is a hypothetical sidecar. Scenarios charge only retained artifacts, not this copy.

Prefer SQLite typed source/target IDs and indexed evidence pointers for repeatable joins. NyayaRipple can traverse filtered adjacency views, keeping unresolved targets and version levels distinct. NyayaTrace should return original page, Unicode span, mention ID, artifact digest, provenance and review status. In-memory adjacency is useful for bounded neighborhoods but adds RAM and rebuild costs. Evaluate a graph database only if measured multi-hop workloads warrant another service. Never infer authority, treatment, amendment or applicability from reachability.""")

    lines=[]
    for n in TARGETS:
        cases=[y for x,y in budgets if y['judgments']==n]
        lo,y,hi=cases
        lines.append(f"|{n:,}|{y['chunks']:,}|{lo['peak_increment']/G:.3f}|{y['peak_increment']/G:.3f}|{hi['peak_increment']/G:.3f}|{y['free_at_peak']/G:.3f}|{y['extra_free_needed']/G:.3f}|{hi['extra_free_needed']/G:.3f}|")
    report('RESOURCE_BUDGET','Capacity decision and assumptions',f"""Retain 1,000 provisional judgments. Permit planning only for isolated retrieval. All figures below are planning estimates in GiB, except counts. Current free {free/G:.3f}, reserve 8.000. Negative free indicates an infeasible counterfactual.

|Target|Chunks|Low peak added|Expected peak added|High peak added|Expected free|Extra needed expected|Extra needed high|
|---|---:|---:|---:|---:|---:|---:|---:|
"""+'\n'.join(lines)+f"""

### Measured sample

Seed {SEED}. Sort the 860 expansion rows by page count then ID and select one random record per equal-count stratum. {len(set(x['domain'] for x in r))} provisional primary labels and {len(set(x['year'] for x in r))} source years. No pilot text. Join stored page strings by newline to approximate open_courts PDF input. Execute extracted Phase I clean_judgment_text, number_paragraphs, _best_text and _chunk_text function bodies without constructing services. The saved A2.5 pages can differ from fresh Phase I PDF extraction. Use the cached tokenizer.json with special tokens, no padding or truncation. Tokenization is measured on English texts only.

{summ['n']} judgments produced {summ['total']} chunks, mean {summ['mean']}, median {summ['median']}, range {summ['min']}–{summ['max']}, nearest-rank P90/P95 {summ['p90']}/{summ['p95']}. {total('tokens'):,} tokens including repeated context, {total('tokens')/summ['total']:.1f} per chunk, maximum {max(x['max_tokens'] for x in r):,}. Overlap adds {total('overlap'):,} characters to {total('chars'):,} ({100*total('overlap')/total('chars'):.2f}%). Approximately {round(860*summ['mean']):,} chunks extrapolated to the 860. No embeddings generated.

### Measured storage

{p['footprint']:,} logical bytes ({p['footprint']/MIB:.2f} MiB) across scoped research artifacts including external statutory originals. Sum only additive=1 in the profile. The other rows are embedded subsets, batch summaries or separate evaluation assets. Sizes in bytes, percentiles nearest-rank. Pilot sizes use authorized inventory file metadata only. Protected evaluation subtrees excluded. Working development artifacts and corrected release files are distinct stored copies, not extra judgments. Archives, applications, caches, reports and B0 are outside the corpus total. Largest combined core payload {p['largest'][0][0]/MIB:.2f} MiB for {p['largest'][0][1]}. Batches 01–05 mean PDF + processing + enrichment MiB per document {', '.join(format(prof['core batch '+str(i)]['mean']/MIB,'.3f') for i in range(1,6))}. Observed Pass 2 logical increment 523.78 MiB / 760 = 0.689 MiB per admission including support files. Prior 48 MiB buffer was a guard. No continuously observed temporary peak.

### Projection method

CSV storage fields are bytes. Each scenario treats all N research judgments as new B1 rows beside the unchanged 190 legacy rows to bound capacity. Existing research files already occupy disk. Only growth beyond 1,000 adds research artifacts. Charge observed marginal bytes plus incremental derived links, floored at the sum of projected PDF, processed and enriched growth. Relationship subset is informational only. No separate PDF copies or graph, duplicate database snapshot, downloads or cache rebuild included.

Low/expected/high scale average lengths and marginal bytes by 0.85/1/1.35 as sensitivity cases, not statistical confidence intervals. Ceiling of mean chunks times length factor times count. JSON uses {d['vectors'][0][4]/1390:.2f} bytes per BGE vector plus measured first-vector and MiniLM duplicates per document. Raw 4,096-byte float32 and hypothetical 2,048-byte float16 are alternatives only. Keep baseline JSON and precision. Sampled UTF-8 chunk text and paragraph JSON plus cleaned text, 16 KiB extra document fields and 256 bytes per chunk. Allow 15/25/40% SQLite padding and 3/5/8% current index overhead on payload. No dbstat measurement. Optional flat vector copy excludes ANN structure costs.

Add the existing SQLite clone once and 256/384/640 MiB temporary disk for WAL, stage and validation. These are planning allowances conditional on bounded transactions. A full second backup or export requires additional capacity. Processing plus enrichment extrapolate prior 384.48 + 293.67 seconds per 760. No comparable historical embedding throughput found. Measure seconds per chunk and MiniLM document in a later authorized trial before scheduling. Raw CPU and RAM do not establish sustained feasibility.""")
    report('B1_INTEGRATION_PLAN','A2.11 isolated experiment plan',f"""Planning only. Proposed future location evaluation/corpus/data/b1/run-ID/b1.sqlite with same-file SQLite vectors, restricted run manifest and separate mapping and checkpoint logs. No environment created. Keep original B0 and Phase I intact.

1. Begin with frozen B0 identities, model evidence, rankings and an isolated consistent SQLite clone. Verify dependencies, B0 digest, both encoders, tokenizer, precision, prompts, translation/cache state, input hashes and benchmark ID set. Cached BGE refs/main alone cannot establish the checkpoint used for prior vectors. Stop if identity cannot be established for a strict comparison.
2. The 860 expansion rows reproduced all 860 Dattam URLs with zero repeated provider keys via open_courts.candidate. Hold 49 sensitivity and eight separate technical flags. The remaining 803 are a screening ceiling only. Resolve 272 metadata-conflict records as relevant, deduplicate against B0 by provider ID, hash and judgment identity and document each decision. Require internal-use rights, privacy review and acceptance before inclusion. Publication stays blocked. No professional acceptances recorded. Hold all 140 pilot rows pending equivalent checks, including three exceptions among them. Exclude quarantines and all protected payloads. Keep benchmark labels, splits and answers outside ingestion.
3. Preserve source dattam_supreme, original URL, provider key derived from case_id or path, null uploader and external ID. Map corpus ID to provider key, row ID and chunk ordinal. No gate bypass. Use original page extraction and cleaner, BAAI/bge-m3 1,024-dim normalized JSON at 6,000/500 characters and 384-dim MiniLM, native batches of four, single writer. Keep CPU execution and avoid concurrent model loads beyond baseline needs. With about {h['available']/G:.2f} GiB available and a ~2.12 GiB weight file, runtime memory is unproven. Check offline loading and peak process memory only after authorization.
4. Later stage ten cleared judgments first, then bounded transactions of at most 25 pending measurements. Preserve per-document atomic updates. Record content SHA, revision, language, vector length, ordered chunk hashes and count. Check chunk zero equality, nonzero finite vectors, primary keys, foreign keys, expected searchability, no duplicates and no changes to prior vectors. Resume by verified complete document, retry incomplete rows only. Stop before reserve breach, memory pressure or mismatch. Checkpoint WAL between bounded loads. Keep B0 immutable for rollback.
5. Estimated 803-row ceiling {expected['chunks']:,} new chunks, {expected['b1_persistent']/MIB:.1f} MiB persistent clone including indexes, {expected['temporary']/MIB:.0f} MiB temporary, {(expected['b1_persistent']+expected['temporary'])/G:.3f} GiB expected added peak. High case {(high['b1_persistent']+high['temporary'])/G:.3f} GiB including 640 MiB temporary. Recheck disk immediately before execution.
6. Freeze B1 after verification. Compare B0 and B1 with identical local-only routes, query set, languages, translation, depths, thresholds, ranking and metrics. Record provider, English selection, caption/title, cleaner, deduplication and OCR differences. Do not silently replace Phase I inputs with A2.5 cleaned text. Keep the nine restricted statutory references outside judgment-only B1. A separately authorized statutory experiment needs rights and edition checks. B2 changes algorithms against the same frozen B1 inventory.""")
    report('REGRESSION_AND_INTEGRITY_REPORT','Offline checks',f"""173 passed including all 166 original tests and seven planning tests. Reproduce with backend_fastapi/venv/Scripts/python.exe -B -m unittest discover -s evaluation/corpus -p "test_*.py".

Verified A2.9 {PIN}, A2.8 {a.s.PIN} and lock {a.LOCK}. Repeated nested offline audits checked 33 final statutory references, 61 pilot references, 74 expansion references, nested batch and development pins, and derived link integrity. Pilot preservation relies on authorized manifests. No protected evaluation payloads opened, scored or rehashed. Split preservation relies on isolation and prior authorized pins.

Production database SHA-256 {audit['database']}. Existing protected-state checks cover B0 checksum manifest, Phase I backup database and production database digests, application and module inventory metadata. BGE weight digests and tokenizer/config fingerprints rechecked, other cache sizes compared. No complete backup-tree or held-out byte audit claimed.""")
    report('FINAL_CLOSURE','A2.10 assessment complete',"""Retain the 1,000 provisional judgments. Defer additional acquisition. The working SQLite design fits a bounded disk budget for a future eligible judgment trial, with model memory and query latency still unproven. The expected 2,000 scenario breaches the reserve. Larger targets require storage and new measurements. No independent legal accuracy or production readiness established. Zero production-eligible judgments and enactments.""")
    report('next','A2.11 planning handoff',"""Verify evaluation/corpus/data/scalability/a2_10/handoff.json and its references. Review A2_10_B1_INTEGRATION_PLAN.md, resource scenarios and rights exclusions before authorization. First resolve B0 checkpoint provenance, eligible records, available memory and the 8 GiB reserve. No B1 database, inference, indexing or acquisition has been started. B2 and statutory integration remain separate.""")
    check(len(files)==13,'deliverables')
    sources=[a.FINAL,OUT/'handoff.json',INV,HERE/'scalability.py',HERE/'test_scalability.py',
             BE/'app/repositories/document_repository.py',BE/'app/core/database.py',BE/'app/core/config.py']
    sources.extend(SERV/(name+'.py') for name in ['multilingual_indexing_service','multilingual_embedding_service',
        'multilingual_search_service','semantic_search_service','query_intelligence','hybrid_search','open_courts',
        'legal_document_processor','acquisition_repository','embedding_service'])
    for name in ['A2_10_HANDOFF_INSTRUCTIONS','A2_1_STORAGE_FEASIBILITY','A2_3_B1_INTEGRATION_PLAN',
                 'A2_8_FINAL_CLOSURE','A2_8_FINAL_STORAGE_REPORT','A2_9_FINAL_CLOSURE','A2_9_REMAINING_LIMITATIONS']:
        sources.append(REPORT/(name+'.md'))
    sources.extend(WORK/name for name in ['measurements.json','profile.json','checkpoint.json','audit.json'])
    path=WORK/'handoff.json'
    save(path,dict(stage='A2.10',status='assessment complete',recommendation='retain 1000, defer acquisition',
        reserve=8*G,hardware=h,database=d,checkpoint=checkpoint,corpus_bytes=p['footprint'],sample=summ,
        seed=SEED,assumptions=dict(bands=BANDS,order='length factor, db padding, index padding, temporary MiB',
            chunk_metadata=256,extra_document_fields=16384,embedding_time=None,units='bytes unless specified'),
        scenarios=[y for x,y in budgets],B1=pool,eligibility=dict(technical_ceiling=803,accepted=0,production=0,
            restrictions='require rights, sensitivity, acceptance, deduplication and checkpoint verification. Exclude pilot and statutes'),
        integrity=audit,lock=a.LOCK,references={rel(f):file_hash(f) for f in files+sources}))
    save(WORK/'seal.sha256',file_hash(path))
    verify_report()

def verify_report():
    path=WORK/'handoff.json'
    h=load(path,(WORK/'seal.sha256').read_text().strip())
    for k,v in h['references'].items():check(file_hash(ROOT/k)==v,k)
    check(file_hash(DB)==h['database']['sha256'],'database drift')
    print('verified',file_hash(path),len(h['references']),shutil.disk_usage(DATA).free)

if __name__=='__main__':
    if sys.argv[1:]==['--publish']:publish()
    else:verify_report()
