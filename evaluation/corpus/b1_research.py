"""Local evidence groups. No model constructors or network clients."""
import datetime
import json
import re
import sys
from contextlib import closing
from collections import defaultdict
import b1_batch as batch
import b1_v2 as v
import b1_retrieval

EXP=v.DATA/'expansion/pass_02/final'
STAT=v.DATA/'statutes/pass_02'
FIELDS='source_id document_id provision_id title court decision_date citation statute version passage page offsets url sha256 method score score_semantics verification restrictions spans'.split()


def key(s):
    return re.sub('[^a-z0-9]','',str(s or '').lower())


def hit(kind,**fields):
    return dict(dict.fromkeys(FIELDS),type=kind,**fields)


def date(s):
    for fmt in ('%d-%m-%Y','%Y-%m-%d'):
        try:
            return datetime.datetime.strptime(s,fmt).date().isoformat()
        except (TypeError,ValueError):
            continue


def evidence(e):
    return dict(passage=e.get('surface'),page=e.get('page'),offsets=[e.get('start'),e.get('end')])


class Research:
    def __init__(self):
        batch.verify()
        batch.sealed()
        self.source={r['document_id']:r for r in batch.rows(v.INV)}
        self.acts=v.read(STAT/'registry.json')
        self.registry=v.read(EXP/'citations.json')
        self.links=defaultdict(list)
        for r in batch.rows(EXP/'citation_links.csv'):
            self.links[r['key']].append(r)
        self.docs={}
        self.chunks={}
        self.meta={}
        with closing(v.connect(batch.PILOT)) as db:
            for row in db.execute('select * from legal_documents order by stable_id'):
                k=row['stable_id']
                d,p=v.inspect_doc(db,k,batch.CFG)
                v.require(v.complete(d,p) and json.loads(d['provenance'])==self.source[k],'pilot')
                self.docs[k]=dict(d)
                self.chunks[k]=[dict(c) for c in db.execute(
                    'select * from multilingual_index where document_id=? order by chunk_index',(d['id'],))]
        self.coverage=dict(research=1000,judgments=len(self.docs),dense=len(self.docs),
                           chunks=sum(map(len,self.chunks.values())),editions=len(self.acts),
                           citation_keys=len(self.registry),scope='pilot judgments and separate reference registries')

    def enriched(self,k):
        if k not in self.meta:
            r=self.source[k]
            v.require(v.allowed(r),'restricted evidence')
            path=v.ROOT/r['enriched']
            v.require(v.digest(path)==r['enriched_sha256'],'metadata drift')
            self.meta[k]=v.read(path)
        return self.meta[k]

    def document(self,k,kind,method,**more):
        r=self.source[k]
        return hit(kind,source_id=k,document_id=k,title=r['title'],court=r['court'],
                   decision_date=date(self.enriched(k)['metadata']['source'].get('decision_date')),
                   citation=r['citation'],url=r['source_url'],sha256=r['pdf_sha256'],
                   restrictions=r['restrictions'],attribution=r['attribution'],method=method,**more)

    def citation(self,q,limit):
        code=key(q)
        if code not in self.registry and code not in self.links and not re.fullmatch(
                r'(?:air\d{4}[a-z]+|\d{4}\d*[a-z]+)\d+',code):
            return 'invalid_citation',[]
        owners=sorted(set(self.registry.get(code,[])))
        status='ambiguous' if len(owners)>1 else 'resolved_identity' if owners else 'unresolved'
        results=[]
        for k in owners:
            if k not in self.source or not v.allowed(self.source[k]):
                results.append(hit('citation_identity',source_id=k,document_id=k,method='registry',
                                   verification='restricted identity only',restrictions='evidence withheld'))
                continue
            meta=self.enriched(k)['metadata']['extracted']
            e=next((m.get('evidence') or {} for f,m in meta.items()
                    if f in ('neutral_citation','reported_citation') and m and m['value']==code),{})
            results.append(self.document(k,'citation_identity','registry',verification=status,
                                         normalized=code,**evidence(e)))
        for link in self.links.get(code,[]):
            if len(results)>=limit:
                break
            k=link['document_id']
            if not v.allowed(self.source[k]):
                continue
            m=next(m for m in self.enriched(k)['mentions'] if m['id']==link['mention'])
            v.require(m['normalized']==code,'citation mismatch')
            results.append(self.document(k,'occurrence','exact mention',verification='detected',
                            relationship=link['status'],candidate=link['target'] or None,
                            mention=m['id'],**evidence(m['evidence'])))
        return status,results

    def statute(self,q,limit,section=None,subsection=None,clause=None,version=None,provision=None):
        acts=[(k,r) for k,r in self.acts.items() if key(q) in
              {key(t) for t in [k,r['act']['id'],r['act']['title'],r['act']['short_title'],*r['act']['aliases']]}]
        if not acts:
            similar=[r for r in self.acts.values() if key(q) in key(r['act']['title'])]
            return ('ambiguous' if len(similar)>1 else 'missing_statute'),[]
        if len(acts)!=1:
            return 'ambiguous',[]
        k,r=acts[0]
        a=r['act']
        vid=r['edition']['id']
        if version and vid!=version:
            return 'missing_version',[]
        base=dict(source_id=a['id'],title=a['title'],statute=k,version=vid,url=a['url'],
                  sha256=a['sha256'],restrictions=a['rights'],method='reference registry',
                  predecessor=r['predecessor'],successors=[s for s,t in self.acts.items() if t['predecessor']==k])
        if section is not None and not str(section).strip():
            return 'invalid_filters',[]
        if section is None and not provision:
            if subsection or clause:
                return 'invalid_filters',[]
            return 'resolved_identity',[hit('statute',verification='L1',**base)]
        found=[]
        for u in v.read(v.ROOT/r['units']):
            if provision and u['id']!=provision:
                continue
            if section is not None and key(u['number'])!=key(section):
                continue
            if not provision and u['type']!=('clause' if clause else 'subsection' if subsection else 'section'):
                continue
            if any(t and key(t)!=key(u[f]) for f,t in [('subsection',subsection),('clause',clause)]):
                continue
            v.require(u['version']==vid,'edition mismatch')
            found.append(hit('provision',**base,provision_id=u['id'],passage=u['original'],
                             page=u['page'],offsets=[u['start'],u['end']],verification='L2 heuristic fragment',
                             section=u['number'],subsection=u['subsection'],clause=u['clause']))
        return ('ambiguous' if len(found)>1 else 'located' if found else 'missing_provision'),found[:limit]

    def judgment(self,q,limit,mode='lexical',court=None,domain=None,start=None,end=None,
                 providers=None,minimum=1):
        if mode not in ('id','title','number','citation','lexical','dense'):
            return 'invalid_filters',[]
        if any(t is not None and (not isinstance(t,str) or not t.strip()) for t in (court,domain,start,end)):
            return 'invalid_filters',[]
        if any(t and date(t)!=t for t in (start,end)) or (start and end and start>end):
            return 'invalid_filters',[]
        if type(minimum)!=int or minimum<1:
            return 'invalid_filters',[]
        if minimum>len(self.docs):
            return 'insufficient_coverage',[]
        if mode=='citation' and not (re.search(r'\d{4}',q) and re.search('[a-zA-Z]',q) and key(q)[-1:].isdigit()):
            return 'invalid_citation',[]
        eligible={}
        for k,d in self.docs.items():
            m=self.enriched(k)['metadata']
            source=m['source']
            when=date(source.get('decision_date'))
            if court and key(court)!=key(d['court']) or domain and domain.casefold()!=self.source[k]['primary'].casefold():
                continue
            if start and (not when or when<start) or end and (not when or when>end):
                continue
            number=(m['extracted'].get('case_number') or {}).get('value')
            fields=dict(id=[k],title=[d['title']],number=[number,source.get('cnr')],
                        citation=[d['citation'],source.get('case_id'),source.get('nc_display')])
            if mode in fields and key(q) not in {key(t) for t in fields[mode] if t}:
                continue
            eligible[k]=dict(document_id=d['id'],title=d['title'],court=d['court'],year=d['year'],
                             citation=d['citation'],case_number=number,header=d['judgment_text'][:1400],
                             description=d['description'],source_url=d['document_url'])
        order=[(k,{}) for k in eligible]
        if mode=='dense':
            if not providers or not all(callable(getattr(p,'embed',None)) for p in providers):
                return 'models_unavailable',[]
            if any(not d['embedding'] or any(not c['embedding_vector'] for c in self.chunks[k])
                   for k,d in self.docs.items()):
                return 'missing_embeddings',[]
            try:
                payload=b1_retrieval.route(batch.PILOT,q,*providers,batch.CFG,limit=50)
            except (RuntimeError,OSError):
                return 'models_unavailable',[]
            if payload.get('status')=='incomplete_index':
                return 'missing_embeddings',[]
            if 'modelUnavailable' in payload.get('warnings',[]):
                return 'models_unavailable',[]
            order=[(r['source_identity'],r) for r in payload['results'] if r['source_identity'] in eligible]
        if mode=='lexical':
            sys.path.insert(0,str(v.ROOT/'backend_fastapi'))
            try:
                from app.services.query_intelligence import understand,rank
            finally:
                sys.path.pop(0)
            byid={r['document_id']:k for k,r in eligible.items()}
            ranked=rank(understand(q),list(eligible.values()),50)
            order=[(byid[r['document_id']],r) for r in ranked]
        results=[]
        for k,r in order[:limit]:
            c=self.chunks[k][r.get('matched_chunk_index') or 0]
            results.append(self.document(k,'judgment',mode,verification='research only',
                    passage=c['chunk_text'],spans=json.loads(c['source_spans']),
                    offsets=[c['start_char'],c['end_char']],chunk=c['stable_chunk'],
                    score=r.get('retrieval_score'),score_semantics='baseline within group' if r.get('retrieval_score') is not None else None))
        return ('found' if results else 'unresolved' if mode=='citation' else 'no_match'),results

    def search(self,queries):
        groups={}
        for kind,options in queries.items():
            args=dict(options)
            q=args.pop('query','')
            n=args.pop('limit',10)
            results=[]
            if not isinstance(q,str) or not q.strip():
                status='empty_query'
            elif not q.isascii():
                status='unsupported_language'
            elif kind=='statute' and any(not isinstance(x,(str,int)) or not key(x) for x in args.values() if x is not None):
                status='invalid_filters'
            elif 'providers' in args and (not isinstance(args['providers'],tuple) or len(args['providers'])!=2):
                status='invalid_filters'
            elif kind not in ('judgment','statute','citation') or type(n)!=int or not 1<=n<=50 or (not key(q) and kind!='citation'):
                status='invalid_filters'
            else:
                import inspect
                method=getattr(self,kind)
                try:
                    inspect.signature(method).bind(q,n,**args)
                except TypeError:
                    status='invalid_filters'
                else:
                    status,results=method(q.strip(),n,**args)
            groups[kind]=dict(status=status,results=results[:n] if results else [],
                              unresolved=[q] if status in ('unresolved','ambiguous','missing_statute','missing_provision','invalid_citation') else [])
            if kind=='citation':
                groups[kind]['candidates']=sorted(self.registry.get(key(q),[]))
        return dict(groups=groups,coverage=self.coverage,warnings=[
            'Research only. No verified proposition, treatment, edition currency or temporal applicability.',
            'Pilot coverage only. ASCII English queries. No translation. Scores are group-specific.'])


if __name__=='__main__':
    print(json.dumps(Research().search(json.load(sys.stdin))))

