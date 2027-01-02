"""Build the empty isolated schema, approvals and pilot plan without importing encoders."""
from b1 import *
from scalability import WORK,MODEL as BGE,CACHE,INV as SOURCE,OUT,BE,a,first,load,read as load_json,rel,csvrows,save as unused,verify_report
import random,csv,io
from datetime import datetime
from urllib.parse import quote
from hashlib import sha256
from collections import Counter

B0=ROOT/'evaluation/snapshots/phase1_baseline.db'
METRICS=ROOT/'evaluation/metrics/PHASE1_BASELINE_CONFIGURATION.json'
RIGHTS=REPORT/'A2_2_LICENCE_AND_USAGE_MATRIX.csv'
PIN='4d64cd0fc3956e2640ef9c9a5dec78f1822aa045d6843f9d0e04a894109215b4'
SEED=20270102
def put(p,obj):
    if p.suffix=='.csv':
        f=io.StringIO(newline='')
        w=csv.DictWriter(f,fieldnames=list(obj[0]))
        w.writeheader()
        w.writerows(obj)
        obj=f.getvalue()
    raw=(obj if isinstance(obj,str) else json.dumps(obj,sort_keys=True,indent=1)).encode()
    require(p.resolve().is_relative_to(BASE.resolve()) or p.parent==REPORT and p.name.startswith('A2_11_') and 'A2_11_HANDOFF_INSTRUCTIONS' not in p.name,'scope')
    if p.exists():require(p.read_bytes()==raw,'drift '+str(p))
    else:
        require(shutil.disk_usage(DATA).free>8*G+128*M+len(raw),'reserve')
        with p.open('xb') as f:f.write(raw)

def history():
    config=load(METRICS,read(next((ROOT.parent/'NyayaAI_Backups').glob('B0*/SHA256SUMS.json')))[rel(METRICS)])
    require(digest(B0)==config['inputs'][str(B0.relative_to(ROOT))] and not Path(str(B0)+'-wal').stat().st_size,'baseline')
    return config

def pins():
    hist=history()
    models={}
    for key,hub in [('bge',BGE),('mini',CACHE/'models--sentence-transformers--all-MiniLM-L6-v2')]:
        path=hub/'snapshots'/(hub/'refs/main').read_text().strip()
        files={str(p.relative_to(path)):digest(p) for p in path.rglob('*') if p.is_file() and p.name!='README.md'}
        models[key]=dict(path=str(path),files=files,pooling=read(path/'1_Pooling/config.json'),sequence=read(path/'sentence_bert_config.json'))
    past={k:v for k,v in hist['inputs'].items() if 'models--BAAI--bge-m3' in k}
    for k,v in past.items():
        p=BGE/k.split('models--BAAI--bge-m3')[1].lstrip('\\/')
        require(digest(p)==v,'B0 model mismatch')
    return dict(variant=VARIANT,status='PARTIALLY_VERIFIED',historical_bge=past,models=models,
        versions=hist['packages'],chunk_size=6000,overlap=500,bge=MODEL,mini='all-MiniLM-L6-v2',bge_dim=1024,
        mini_dim=384,precision='native CPU defaults',batch=1,device='cpu',serialization='JSON',database=rel(DB),
        sources={rel(p):digest(p) for p in [SERV/(n+'.py') for n in ('multilingual_search_service','multilingual_indexing_service',
        'semantic_search_service','hybrid_search','query_intelligence','legal_document_processor','multilingual_embedding_service',
        'embedding_service','acquisition_repository','open_courts','case_processing_service','document_display_type','legal_document_presentation')]+
        [SERV/'legal_topics.json',BE/'app/repositories/document_repository.py']})

def key(s):
    return re.sub('[^a-z0-9]','',(s or '').lower())

def inventory():
    history()
    terms=next(r for r in csvrows(RIGHTS) if r['id']=='S01')
    require(terms['research']=='Yes under attribution','licence')
    with closing(sqlite3.connect(B0.as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
        db.execute('pragma query_only=on')
        legacy=db.execute('select id,title,case_name,citation,document_url,source_file,coalesce(judgment_text,extracted_text) from legal_documents').fetchall()
    require(len(legacy)==190,'B0')
    baseline=set()
    for i,title,name,cite,url,f,t in legacy:
        baseline.update(key(x) for x in (title,name,cite,url,f) if len(key(x))>6)
        if t:baseline.add(sha(' '.join(t.split())))
    env=dict(datetime=datetime,re=re,sha256=sha256,quote=quote)
    src=SERV/'open_courts.py'
    nodes=[x for x in ast.parse(src.read_text()).body if getattr(x,'name','') in ('candidate','root')]
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(src),'exec'),env)
    items={}
    for n in range(1,6):
        selected=first.selected() if n==1 else read(OUT.parent/f'batch_{n:02}/candidates.json')['items']
        items[n]=selected
    result=[]
    seen=set()
    for r in csvrows(SOURCE):
        n=int(r['batch'])
        if n==0:continue
        require(n in items,'partition')
        k=r['document_id']
        raw=items[n][k]['original']
        rec=env['candidate']('supreme','metadata/parquet/year='+r['year']+'/metadata.parquet',raw)
        require(rec and rec['url']==r['source_url'],'provider mismatch')
        ids={r['pdf_sha256'],r['text_sha256'],k,rec['key']}
        require(not ids.intersection(seen),'duplicate expansion identity')
        seen.update(ids)
        possible=bool(baseline.intersection({key(rec[x]) for x in ('title','citation','url','key')}|{r['text_sha256'],key(raw.get('nc_display'))}))
        risk=re.search(r'\b(withheld|in camera|not for publication|name suppressed|identity concealed|sealed cover|minor victim|child victim|rape victim|redacted)\b',
                       ' '.join(str(raw.get(x) or '') for x in ('title','description')),re.I)
        reason=''
        decision=YES
        if r['sensitivity'] or risk:decision,reason='DEFERRED_SENSITIVITY_REVIEW','sensitivity or restriction cue'
        elif r['technical_review'] or r['status']!=first.ADMIT:decision,reason='DEFERRED_TECHNICAL_REVIEW','technical flags'
        elif not all(r[x] for x in ('acquired_at','source_url','metadata_sha256','pdf_sha256','processed_sha256')) or 'CC BY 4.0' not in r['rights']:
            decision,reason='DEFERRED_RIGHTS_REVIEW','attribution incomplete'
        elif possible:decision,reason='UNRESOLVED','possible B0 overlap'
        elif r['conflicts'] or r['source_year_matches']!='True':decision,reason='DEFERRED_TECHNICAL_REVIEW','unresolved metadata'
        row=dict(r,partition='expansion',research='conditional',decision=decision,deferral=reason,
            provider_key=rec['key'],title=rec['title'],citation=rec['citation'] or '',duplicate='possible' if possible else 'no_match',
            attribution='Dattam Labs, Indian Supreme Court Judgments via eCourts. Text extracted and normalized.',
            licence=terms['licence_text'],restrictions='Isolated research only. No publication. '+terms['safeguards'])
        require(allowed(row)==(decision==YES),'eligibility drift')
        result.append(row)
    return result

def select(rows):
    sample=read(WORK/'measurements.json')['sample']
    byid={r['document_id']:r for r in rows if allowed(r)}
    pool=[x for x in sample if x['document_id'] in byid]
    random.Random(SEED).shuffle(pool)
    chosen=[]
    for lo,hi in [(2,4),(6,8),(16,24),(4,6),(7,8)]:
        options=[x for x in pool if lo<=x['chunks']<=hi and x not in chosen]
        options.sort(key=lambda x:(x['domain'] in {v['domain'] for v in chosen},x['year'] in {v['year'] for v in chosen}))
        for x in options:
            try:text,parts=prepare(byid[x['document_id']])
            except ValueError:continue
            if len(parts)==x['chunks']:
                chosen.append(dict(x,body_sha=sha(text)))
                pool.remove(x)
                break
    require(len(chosen)==5 and sum(r['chunks'] for r in chosen)<=50 and chosen[0]['chunks']<=10,'selection')
    return chosen

def build():
    for sub in ('database','manifests','configuration','checkpoints','logs','validation','pilot'):
        (BASE/sub).mkdir(parents=True,exist_ok=True)
    load(WORK/'handoff.json',PIN)
    verify_report()
    rows=inventory()
    print(Counter((r['decision'],r['deferral']) for r in rows),flush=True)
    selected=select(rows)
    print([(x['document_id'],x['chunks'],x['domain'],x['year']) for x in selected],flush=True)
    config=pins()
    print('BGE pins',len(config['historical_bge']),resources(),flush=True)
    put(CONFIG,config)
    put(INV,rows)
    put(PILOT,selected)
    if not DB.exists():initialize(DB)
    with closing(connect(DB)) as db:require(not db.execute('select count(*) from legal_documents').fetchone()[0],'not empty')

def seal():
    audit=read(BASE/'validation/audit.json')
    config=read(CONFIG)
    pilot=read(PILOT)
    rows=csvrows(INV)
    good=[r for r in rows if allowed(r)]
    require(len(good)==553 and len(rows)==860 and all(x['document_id'] in {r['document_id'] for r in good} for x in pilot),'coverage')
    with closing(connect(DB)) as db:
        identity=schema(db)
        require(db.execute('pragma integrity_check').fetchone()[0]=='ok' and
                all(db.execute('select count(*) from '+t).fetchone()[0]==0 for t in ('legal_documents','multilingual_index')),'empty')
    files=[INV,CONFIG,PILOT,BASE/'validation/audit.json',METRICS,RIGHTS,SOURCE,WORK/'handoff.json',OUT/'handoff.json',a.FINAL,
           HERE/'b1.py',HERE/'b1_retrieval.py',HERE/'prepare_b1.py',HERE/'test_b1.py',HERE/'scalability.py']
    def report(name,title,text):
        path=REPORT/('A2_11_'+name+'.md')
        put(path,'# '+title+'\n\n'+text.strip()+'\n')
        files.append(path)
    report('B1_ELIGIBILITY_REPORT','Judgment-only research screening',"""Screened all 860 expansion rows from the sealed inventory. Excluded 49 sensitivity holds and eight technical exceptions before the 803-row preliminary pool. Deferred 250 more for metadata conflicts or source-year discrepancies. Conservatively hold even judge-only conflicts. 553 qualify for isolated research only. No additional licence deferrals or confirmed duplicate exclusions in that pool.

S01 records credit Dattam Labs, Indian Supreme Court Judgments via eCourts. Preserve CC BY 4.0, source link, access date and change notice. Keep all publication, privacy and order checks open. Screening uses existing flags and source metadata, without substantive legal review. Hold if new evidence arises. Internal eligibility gives no professional approval or production rights.

Provider URLs and keys reconstructed from source candidates. Compared expansion IDs, normalized text and PDF digests, provider keys and available B0 normalized title, citation, URL and text cues. B0 lacks PDF digests. Unseen duplicates remain possible. Reconcile at final import. 140 original pilot rows excluded as a cohort to protect both partitions. Three acquisition quarantines remain outside the 1,000. No protected contents used.

B0 snapshot has 190 legacy rows including 14 ACT, 161 JUDGMENT and 15 LANDMARK_CASE records. Retain those IDs and vectors unchanged in a later authorized consistent clone, preserving access filters and legacy types. Proposed maximum 743 stored rows after 553 additions, before final overlap checks. This is not a count of distinct searchable judgments. Current experimental database is empty.""")
    report('BASELINE_CHECKPOINT_PROVENANCE','PARTIALLY_VERIFIED',f"""B0 configuration digest verified against the backup SHA256SUMS.json. Phase I snapshot digest {audit['b0']}. All {len(config['historical_bge'])} BGE cache pins in the historical configuration matched. These include two snapshots. The stored vectors lack a per-row revision pin. No historical MiniLM weight pin established.

Provisional {VARIANT} chooses the complete cached BGE refs/main snapshot explicitly. Never mix it with the standalone safetensors alternative. BGE-M3 uses CLS pooling and normalization, 1,024 dimensions, sequence cap 8,192, 8,000-character input cap. MiniLM uses mean pooling and a Normalize module, 384 dimensions, sequence cap 256 and document input prefix 8,000 characters. CPU default float32 required at execution. Historical tensor runtime precision unverified. No inference.

"""+'\n'.join(f"- {k} {v['path']} with weights {[(n,h) for n,h in v['files'].items() if n.endswith(('.bin','.safetensors'))]}" for k,v in config['models'].items())+f"""

See configuration/baseline.json for all weight, tokenizer and code digests, pooling and version pins. Configuration fingerprint {fingerprint(config)}.""")
    report('EXPERIMENTAL_COMPARABILITY_REPORT','Experimental scope',"""B0 remains the original Phase I corpus and algorithms. Strict B1 would preserve that environment and change only eligible judgments. B2 will change algorithms on the same frozen expanded inventory. Until historical provenance is resolved, use B1-P1-local-5617a9f6 only after explicit approval. A five-document pilot cannot establish B0/B1 comparability.

S01 English Supreme Court selection, PDF extraction versus legacy provider bodies, metadata, restricted records, deduplication, absent analysis fields, batch size one versus four and unverified historical checkpoints can affect results. B0 used hybrid_search with local provider mode. Preserve B0 vectors. Keep statutory, graph, multilingual changes, novel ranking and benchmark labels outside this experiment.""")
    report('ISOLATED_DATABASE_ARCHITECTURE','Isolated SQLite schema',f"""Only {rel(DB)} is accepted. Application ID 21101. Initial schema fingerprint {identity}. Reject alternate paths, linked database files and wrong application IDs. Explicit read-only connections for retrieval. No production ORM engine. Empty integrity check passed. Synthetic tests use temporary DBs.

legal_documents stores source metadata, canonical ID, provenance, rights, content/config fingerprints and document vectors. multilingual_index uses document FK, ordinal, SHA-256 chunk and embedding identities, cleaned offsets, original physical-page references, language, dimension and JSON. Partial rows allow null vectors and remain non-searchable. Unique keys prevent duplicate PDF, body, URL, ordinal and vector identity. This schema is a pilot subset, not a drop-in B0 clone. The mutable DB initial digest is recorded separately from immutable handoff references.""")
    report('INCREMENTAL_INGESTION_REPORT','Bounded ingestion',"""b1.py consumes only pinned inventory and pilot IDs. Default dry run performs no writes. Execution rechecks source PDF SHA-256, extracts pages with PyMuPDF, joins with newlines and runs isolated original clean_judgment_text, _best_text and _chunk_text function bodies. The 6,000-character windows advance by 5,500. Planned hashes and counts must match. No A2.6 predictions or corrected labels enter the indexed body. English only.

Each document transaction writes text and the complete chunk plan. Page evidence stores full physical-page offsets, raw text hash and intersecting cleaned offsets. These are page-level raw bounds, not exact raw character inversions after whitespace cleanup. Mapping uncertainty stops execution. No PDF copies. On error, the active transaction rolls back. Integrity failures produce a logical quarantine stop in logs. Review without editing pinned artifacts. Resume by replaying the same command against the same DB.""")
    report('EMBEDDING_RUNNER_DESIGN','Offline runner',"""Require a pinned handoff and stage-specific approval. BGE is the normalized chunk and query encoder. Copy chunk zero into the document vector. MiniLM supplies document vectors for the Phase I acquisition contract and ASCII semantic branch. It is not used for every query or every chunk. The runner releases BGE before MiniLM. Local CPU paths only, offline Hub and Transformers, telemetry off, no remote code. No reduced precision.

Default batch one, allowed 1–4. Bound cumulative chunk capacity including prior commits. Commit each finite, dimension-checked JSON vector under its stable model/config/content key. SQLite rows serve as checkpoints. Verify body, source mapping, configuration, ordinals, hashes, chunk zero and completion on resume. A document is complete only after all BGE chunks and the MiniLM vector exist. Re-run identical authorization to resume after a stop. Never reset on fingerprint drift. Review logs/events.jsonl for timing, token lengths, throughput and resources. Smoke-test readiness is provisional until an authorized live trial.""")
    mem=audit['resources']
    report('RUNTIME_RESOURCE_SAFEGUARDS','Pilot safety envelope',f"""At audit {mem['ram']/G:.3f} GiB available RAM, {mem['disk']/G:.3f} GiB disk free. Minimum 6 GiB RAM before execution and BGE load, minimum 2 GiB while running and 2.5 GiB before MiniLM. These configurable planning floors can be raised. No execution when below threshold. Reserve 8 GiB disk plus 128 MiB margin. Database plus SQLite sidecars capped at 128 MiB at checks. The larger A2.10 estimates of 0.862 and 1.326 GiB are not pilot allocations.

Check resources between batches and sample every three seconds on CLI execution. Record Windows current and peak working set when available. Stop on breach at next safe boundary. An in-flight native call may exceed memory before returning. No continuous guarantee. No termination of other applications or pagefile edits. Recheck free space, RAM and DB alignment before resuming. Model load feasibility remains untested.""")
    report('EMBEDDING_PILOT_PLAN','Pass 2 proposal only',f"""Seed {SEED}. Use the intersection of the sealed A2.10 sample and research eligibility inventory. Shuffle within length bands, preferring unused domains and then years. Verify the first suitable input per band by text-only preparation. Five judgments, 47 chunks. No actual model load or inference.

|Order|ID|Year|Domain|Pages|Chunks|
|---|---|---|---|---:|---:|
"""+'\n'.join(f"|{i}|{x['document_id']}|{x['year']}|{x['domain']}|{x['pages']}|{x['chunks']}|" for i,x in enumerate(pilot,1))+"""

First authorize only row one with ten-chunk ceiling. Review timings, memory, dimensions, validity, resource log and resume behavior. Only after separate approval use five documents and 50 cumulative chunks. Retain partial rows for bounded resume. No automatic retrieval smoke test.""")
    report('BASELINE_RETRIEVAL_ADAPTER_REPORT','Local retrieval adapter',"""b1_retrieval.route opens only the approved SQLite file read-only, using a local SQLAlchemy mapping. Reject incomplete indexes. For the controlled English pilot only, call hybrid_search.retrieve in local mode with the existing title alias and query intelligence routines, semantic_search_service.retrieve, multilingual_search_service.search and its formatter, cosine helper and index consistency checks. Selected function bodies are compiled from pinned sources. The pilot source gate restricts rows to eligible completed Dattam Supreme documents rather than running B0's full mixed-provider deduplication.

Preserve top 50 local candidates, default ten final, court/year/type filters, provision precedence and original query variants. Original general score uses .78 semantic, .22 positive MiniLM, .14 coverage and .08 overlap following gates. Return source ID, provenance and page spans. Synthetic retrieval passed. Real query smoke requires independent authorization. Pilot excludes translation, live provider calls, private account data and global application startup.

Avoid importing the original singleton embedding, database and hybrid service modules directly. They can initialize MiniLM or create a configured engine. Pure presentation and query intelligence dependencies are imported only on an explicit retrieval call. The synthetic callback seam supplies test vectors without any encoder.""")
    report('STATUTORY_AND_CITATION_INTEGRATION_PLAN','Separate research lookups only',"""In a later approved side experiment join judgment ID and mention ID to the A2.9 links and the nine restricted edition references. Preserve L0 detection, L1 identity, L2 anchor, L3 independent version verification and L4 substantive applicability. No L3 or L4 inference. Display court credit, restrictions and evidence. Resolve A2.8 citation keys only when unambiguous and show unresolved targets. Preserve 159 exact candidates and 130,425 relationship candidates as evidence pointers. No judicial treatment inference. No text import, score boost or graph traversal in B1.""")
    report('PASS_01_REGRESSION_REPORT','Offline checks',"""191 tests passed. All 173 prior tests and 18 new synthetic infrastructure tests. Repeat with backend_fastapi/venv/Scripts/python.exe -B -m unittest discover -s evaluation/corpus -p "test_*.py". The empty schema, read-only routing, original ranking and provenance result path were tested without inference.

A2.10, A2.9 and A2.8 handoffs, nested seals and algorithm lock verified. B0 configuration and snapshot compared against pinned digests. Production DB, Phase I backup DB and B0 checksum manifest matched scoped checks. Application and module metadata inventories and pinned model files rechecked. Protected partitions preserved by exclusion and authorized manifest checks. No full backup-tree or held-out content verification claimed.""")
    report('PASS_01_CLOSURE','Pass 1 infrastructure complete',"""READY_FOR_BOUNDED_PILOT denotes infrastructure readiness only. Execution is on hold pending RAM preflight, explicit provisional variant approval and separate stage authorization. 553 research candidates, zero imported judgments, embeddings, professional approvals and production releases. No claim of strict baseline equivalence or inference feasibility. Pass 2 has not started.""")
    report('PASS_02_HANDOFF_INSTRUCTIONS','Later authorized use only',"""From repository root pin the handoff hash supplied separately. Confirm at least 6 GiB available RAM and 8 GiB disk reserve plus 128 MiB. Check rights, local model revision choice, stage authorization and DB path. No execution under this Pass 1 request.

~~~powershell
$python = 'backend_fastapi/venv/Scripts/python.exe'
$runner = 'evaluation/corpus/b1.py'
$db = 'evaluation/corpus/data/retrieval/b1/database/b1.sqlite'
$pin = (Get-Content -Raw 'evaluation/corpus/data/retrieval/b1/manifests/handoff.sha256').Trim()
& $python -B $runner --db $db --pin $pin --dry-run
# Only after explicit trial approval
& $python -B $runner --db $db --pin $pin --stage trial --docs 1 --chunks 10 --batch 1 --authorization B1-P1-local-5617a9f6-trial --execute
# Only after trial review and separate five-document approval
& $python -B $runner --db $db --pin $pin --stage pilot --docs 5 --chunks 50 --batch 1 --authorization B1-P1-local-5617a9f6-pilot --execute
~~~

Inspect logs and verified checkpoints after each stage. Confirm loading time, peak memory, available RAM, tokens, throughput, disk growth, vector validity, replay, completion and query feasibility. Do not authorize a larger run from these results alone.""")
    require(len(files)==28,'report count')
    h=dict(stage='A2.11 Pass 1',status='READY_FOR_BOUNDED_PILOT',execution='not authorized, RAM and stage approval required',
       variant=VARIANT,provenance='PARTIALLY_VERIFIED',fingerprint=fingerprint(config),database=rel(DB),
       empty_sha256=digest(DB),schema=identity,inventory=rel(INV),eligible=len(good),baseline_rows=190,actual_rows=0,
       professional_approval=0,production_eligible=0,limits=dict(start_ram_gib=6,runtime_ram_gib=2,disk_gib=8,
       disk_margin_mib=128,trial=[1,10],pilot=[5,50],batch=1),pilot=pilot,tests=audit['passed'],
       references={rel(p):digest(p) for p in files})
    put(HAND,h)
    put(HAND.with_suffix('.sha256'),digest(HAND))
    verify_inputs(digest(HAND),False)
    print(digest(HAND),len(files),resources())

if __name__=='__main__':
    build()
    seal()
