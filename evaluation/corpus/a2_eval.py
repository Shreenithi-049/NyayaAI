"""Development-only evaluation. No benchmark payloads or model imports on startup."""
import argparse
import enum
import itertools
import json
import math
import statistics
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
import b1_batch as batch
import b1_v2 as v
from b1_research import Research
from b1_retrieval import methods

DATA=v.REPORT/'A2_12_MULTILINGUAL_QUERY_INVENTORY.csv'
HAND=v.REPORT/'A2_12_HANDOFF.json'
NA='NOT_EVALUATED'
LANG=('en','ta','hi')
AUTH=v.VARIANT+'-A2.12-query-only'
CLOCK=time.perf_counter
env={}
methods('multilingual_indexing_service',env,functions=['detect_language'],
        constants=['_TAMIL_RANGE','_DEVANAGARI_RANGE','_SCRIPT_THRESHOLD'])


def canonical(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))


def validate(r):
    q=r.get('query')
    if not isinstance(q,str) or not q.strip() or len(q)>512 or '\0' in q:
        return 'malformed_query'
    if r.get('language') not in LANG:
        return 'unsupported_language'
    if r['language']!=env['detect_language'](q) or (r['language']=='en' and not q.isascii()):
        return 'language_mismatch'
    if r['literal'] and r['literal'] not in q:
        return 'identifier_mismatch'


def dataset():
    rows=batch.rows(DATA)
    v.require(len(rows)==len({r['query_id'] for r in rows})==36,'dataset size')
    for cid in sorted({r['concept'] for r in rows}):
        group=[r for r in rows if r['concept']==cid]
        v.require(sorted(r['language'] for r in group)==sorted(LANG) and
                  len({(r['operation'],r['scope'],r['intent'],r['literal']) for r in group})==1,'parallel group')
    return rows


def offline(service,r,k):
    # Structured slots are authored inputs. Never send a translated query.
    intent=r['intent']
    args=dict(query=r['literal'] or r['query'],limit=k)
    if intent=='number':
        args['mode']='number'
    if intent=='section':
        args['query'],args['section']=r['literal'].split()
    if intent=='outside':
        args.update(court='Madras High Court')
    if intent=='insufficient':
        args.update(minimum=10)
    if intent in ('outside','insufficient') and r['language']!='en':
        # Validate candidate availability independently of the text parser.
        if intent=='outside' and not any(d['court']==args['court'] for d in service.docs.values()):
            return 'no_match',[]
        if intent=='insufficient' and len(service.docs)<args['minimum']:
            return 'insufficient_coverage',[]
    op=r['operation']
    g=service.search({op:args})['groups'][op]
    return g['status'],g['results']


@contextmanager
def dense_adapter(service):
    """Bind the original no-plan BGE search to read-only pilot tables."""
    import sqlalchemy as sa
    from sqlalchemy.orm import Session,registry,load_only
    import numpy as np
    from loguru import logger
    sys.path.insert(0,str(v.ROOT/'backend_fastapi'))
    try:
        from app.services.document_display_type import display_document_type
        from app.services.legal_document_presentation import clean_overview
    finally:
        sys.path.pop(0)

    class Category(enum.Enum):
        JUDGMENT='JUDGMENT'

    class Doc:
        pass

    class Chunk:
        pass

    class Query:
        expected_dim=1024
        model_name=v.MODEL

        def embed(self,text):
            v.require(text==self.text,'unexpected query')
            return self.vector

    provider=Query()
    engine=sa.create_engine('sqlite://',creator=lambda:v.connect(v.DB))
    mapper=registry()
    try:
        mapper.map_imperatively(Doc,sa.Table('legal_documents',mapper.metadata,
            sa.Column('category',sa.Enum(Category)),autoload_with=engine))
        mapper.map_imperatively(Chunk,sa.Table('multilingual_index',mapper.metadata,autoload_with=engine))
        scope=dict(env,np=np,re=v.re,json=json,logger=logger,load_only=load_only,
                   LegalDocument=Doc,MultilingualIndex=Chunk,multilingual_embedding_service=provider,
                   display_document_type=display_document_type,clean_overview=clean_overview)
        methods('multilingual_search_service',scope,{'MultilingualSearchService':['search','_resolve_query_language']},
            ['_parse_compatible_vector','_cosine_similarity','_clean_title','_extract_case_number',
             '_resolve_source_url','_format_result'],
            ['DEFAULT_TOP_K','MAX_TOP_K','_SNIPPET_MAX_CHARS','SUPPORTED_QUERY_LANGUAGES','SUPPORTED_DOCUMENT_LANGUAGES'])
        search=scope['MultilingualSearchService']().search
        keys={d['id']:k for k,d in service.docs.items()}
        with Session(engine) as db:
            def lookup(r,vector,k):
                v.vector(vector,1024)
                provider.text=r['query'].strip()
                provider.vector=vector
                payload=search(db,provider.text,query_language=r['language'],top_k=k,official_only=False)
                results=[]
                for row in payload['results']:
                    key=keys[row['document_id']]
                    c=service.chunks[key][row['matched_chunk_index']]
                    results.append(service.document(key,'judgment','BGE cosine',passage=c['chunk_text'],
                        offsets=[c['start_char'],c['end_char']],chunk=c['stable_chunk'],
                        score=row['similarity_score'],verification='unjudged'))
                return payload['status'],results
            yield lookup
    finally:
        mapper.dispose()
        engine.dispose()


def trace(s,h):
    key=h['source_id']
    if not h['passage'] or not h['offsets'] or not h['sha256'] or not h['url']:
        return False
    if h['type']=='judgment':
        return (s.docs[key]['pdf_sha']==h['sha256'] and
                s.docs[key]['judgment_text'][slice(*h['offsets'])]==h['passage'] and
                any(c['stable_chunk']==h['chunk'] and c['chunk_text']==h['passage'] for c in s.chunks[key]))
    if h['type']=='provision':
        act=s.acts[h['statute']]
        return act['act']['sha256']==h['sha256'] and any(
            (u['id'],u['original'],u['page'],[u['start'],u['end']])==
            (h['provision_id'],h['passage'],h['page'],h['offsets']) for u in v.read(v.ROOT/act['units']))
    meta=s.enriched(key)
    records=meta['mentions'] if h['type']=='occurrence' else meta['metadata']['extracted'].values()
    return h['sha256']==s.source[key]['pdf_sha256'] and any(
        e and (e.get('surface'),e.get('page'),[e.get('start'),e.get('end')])==
        (h['passage'],h['page'],h['offsets']) for e in ((m or {}).get('evidence') for m in records))


def measure(s,r,k,model=None,lookup=None,blocked=None):
    start=CLOCK()
    status=validate(r) or blocked
    hits=[]
    retrieval=inference=None
    error=None
    try:
        if not status:
            if lookup:
                v.guard(2)
                t=CLOCK()
                vector=model.encode([r['query'].strip()],batch_size=1,normalize_embeddings=True,
                                    show_progress_bar=False)[0].tolist()
                inference=CLOCK()-t
                v.guard(2)
            t=CLOCK()
            status,hits=lookup(r,vector,k) if lookup else offline(s,r,k)
            retrieval=CLOCK()-t
        traced=sum(trace(s,h) for h in hits)
    except Exception as exc:
        status='query_failure'
        error=type(exc).__name__+' '+str(exc)[:160]
        traced=0
        hits=[]
    ids=[h['provision_id'] or h['source_id'] for h in hits]
    return dict(query_id=r['query_id'],concept=r['concept'],language=r['language'],operation=r['operation'],
                intent=r['intent'],status=status,error=error,ids=ids,scores=[h['score'] for h in hits],
                passages=[v.sha(h['passage']) if h['passage'] else None for h in hits],traced=traced,
                identity=(r['known_source'] in ids if r['known_source'] and r['literal'] and not lookup else None),
                expected=(status in r['expected_offline'].split('|') if not lookup and not blocked else None),
                inference_s=inference,retrieval_s=retrieval,total_s=CLOCK()-start)


def mean(xs):
    xs=list(xs)
    return statistics.mean(xs) if xs else NA


def relevance(ids,k,grades=None,verified=False):
    names=('precision_at_k','recall_at_k','mrr','ndcg_at_k','hit_at_k')
    if not verified or not grades or not any(g>0 for g in grades.values()):
        return dict.fromkeys(names,NA)
    v.require(all(type(g)==int and 0<=g<=4 for g in grades.values()) and
              len(set(ids))==len(ids) and set(ids)<=grades.keys(),'incomplete judgments')
    top=[grades[x] for x in ids[:k]]
    count=sum(g>0 for g in top)
    def dcg(values):
        return sum((2**g-1)/math.log2(i+2) for i,g in enumerate(values))
    return dict(zip(names,[count/k,count/sum(g>0 for g in grades.values()),
                  next((1/i for i,g in enumerate(top,1) if g),0),
                  dcg(top)/dcg(sorted(grades.values(),reverse=True)[:k]),int(count>0)]))


def metrics(rows,k):
    attempted=[x for x in rows if x['retrieval_s'] is not None]
    pairs=[]
    for a,b in itertools.combinations(attempted,2):
        if a['concept']==b['concept'] and a['language']!=b['language'] and a['ids'] and b['ids']:
            x,y=a['ids'][:k],b['ids'][:k]
            pairs.append((len(set(x)&set(y))/len(set(x)|set(y)),
                          sum(i==j for i,j in zip(x,y))/max(len(x),len(y))))
    total=sum(len(x['ids']) for x in rows)
    return dict(relevance=relevance([],k),queries=len(rows),attempted=len(attempted),pairs=len(pairs),
        overlap=mean(p[0] for p in pairs),rank_consistency=mean(p[1] for p in pairs),
        identity_rate=mean(int(x['identity']) for x in rows if x['identity'] is not None),
        citation_validity=mean(int(x['status']=='resolved_identity' and x['identity'] is True)
                               for x in rows if x['operation']=='citation'),
        traceability=sum(x['traced'] for x in rows)/total if total else NA,
        results=total,empty_rate=mean(int(not x['ids']) for x in attempted),
        unsupported=sum(x['status']=='unsupported_language' for x in rows),
        failures=sum(x['status'] in ('query_failure','model_unavailable','resource_stop') for x in rows),
        latency_s={key:mean(x[key] for x in rows if x[key] is not None)
                   for key in ('total_s','retrieval_s','inference_s')})


def experiment(variant,method,**pins):
    v.require(variant in ('B0','B1','B2') and method in
              ('lexical','dense','bm25','hybrid','graph','reranking'),'experiment')
    required={'candidates','queries','labels','model','chunking','algorithm','ranking','metrics'}
    v.require(required==set(pins) and all(v.re.fullmatch('[a-f0-9]{64}',x) for x in pins.values()),'controls')
    return dict(variant=variant,method=method,pins=pins,fingerprint=v.fingerprint([variant,method,pins]))


def comprehensive(config,rankings,labels,approval,k):
    v.require(config==experiment(config['variant'],config['method'],**config['pins']) and
              k>0 and rankings and approval.get('independent') is True and approval.get('reviewer') and
              approval.get('experiment')==config['fingerprint'] and
              v.fingerprint(labels)==config['pins']['labels'] and labels.keys()==rankings.keys(),'label gate')
    v.require(all(labels.values()),'missing assessments')
    return {q:relevance(ids,k,labels[q],True) for q,ids in rankings.items()}


def parse(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument('--mode',choices=['offline','query','comprehensive'],required=True)
    p.add_argument('--corpus',choices=['pilot5','B1','B2'],required=True)
    p.add_argument('--top-k',type=int,choices=range(1,6),default=3)
    p.add_argument('--limit',type=int,default=12)
    p.add_argument('--authorization')
    a=p.parse_args(argv)
    if a.mode=='comprehensive':
        p.error('expanded candidate and independent review gate closed')
    if a.corpus!='pilot5' or not 1<=a.limit<=12:
        p.error('only pilot5 with 1-12 query inference calls')
    if a.mode=='query' and a.authorization!=AUTH:
        p.error('separate query approval required')
    return a


def run(a):
    v.require(a.corpus=='pilot5' and 1<=a.top_k<=5,'candidate scope')
    service=Research()
    rows=dataset()
    results=[]
    v.require(len(service.docs)==5 and service.coverage['chunks']==47,'pilot scope')
    info=dict(mode=a.mode,k=a.top_k,corpus=a.corpus,dataset=v.digest(DATA),release=v.digest(batch.FINAL),
              runner=v.digest(Path(__file__)),algorithm=batch.CFG,coverage=service.coverage)
    if a.mode=='offline':
        results=[measure(service,r,a.top_k) for r in rows]
    else:
        v.require(a.mode=='query' and a.authorization==AUTH and a.corpus=='pilot5' and
                  1<=a.limit<=12,'query only')
        v.require(v.digest(HAND)==HAND.with_suffix('.sha256').read_text().strip(),'handoff')
        for name,pin in v.read(HAND)['references'].items():
            v.require(v.digest(v.ROOT/name)==pin,'release mismatch')
        rows=[r for r in rows if r['intent']=='lexical'][:a.limit]
        info['limit']=a.limit
        stop=threading.Event()
        thread=threading.Thread(target=v.watch,args=(stop,2),daemon=True)
        v.begin('evaluation',AUTH,batch.CFG)
        blocked=None
        load_error=None
        thread.start()
        try:
            try:
                v.guard()
                config=v.verify_inputs(v.LEGACY_PIN,True)
                v.guard()
                t=CLOCK()
                model=v.load_encoder(config,'bge',2)
                info_load=CLOCK()-t
            except Exception as e:
                blocked='resource_stop' if v._breach or 'guard' in str(e) or 'threshold' in str(e) else 'model_unavailable'
                load_error=type(e).__name__+' '+str(e)[:180]
                model=None
                info_load=None
            with dense_adapter(service) as lookup:
                for r in rows:
                    item=measure(service,r,a.top_k,model,lookup,blocked)
                    results.append(item)
                    if item['error'] or v._breach:
                        blocked='resource_stop' if v._breach or 'threshold' in str(item['error']) or 'guard' in str(item['error']) else 'query_failure'
        finally:
            stop.set()
            thread.join()
    return dict(configuration=info,fingerprint=v.fingerprint(info),rows=results,
                metrics=metrics(results,a.top_k),load_error=load_error if a.mode=='query' else None,
                load_s=info_load if a.mode=='query' else None)


if __name__=='__main__':
    args=parse()
    if args.mode=='query':
        from common import exclusive
        with exclusive(v.BASE/'checkpoints/runner'):
            output=run(args)
    else:
        output=run(args)
    print(canonical(output))
    if output['metrics']['failures'] or any(r['expected'] is False for r in output['rows']):
        sys.exit(1)

