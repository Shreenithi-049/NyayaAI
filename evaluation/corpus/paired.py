"""Paired protocol 1.0. Independent evaluator only for export and score."""
import argparse
from importlib.metadata import version
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import json
import re
import sys
import unicodedata

import enrich
import evaluate_review as ev
import run_2711 as revised
from common import HERE, DATA, read, check_space, digest
from prepare_review import BASE, A, B, PIN, check, csvrows, load, sha, table

VERSIONS=('2.6.1','2.7.11')
PROTOCOL='A2.7.12A-1.0'
LOCK=HERE/'paired_lock.json'
RELEASE=revised.OUT/'development/manifest.json'
RELEASE_HASH='f0835f08b93e4a72d1d2e4f9638c432e8040369b7a78e85f8d62e0bf1de54bf3'
DEV=BASE/'development/manifest.json'
OUTPUT=DATA/'validation/paired_2712a'


def fingerprint(value):
    return digest(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False))


def configuration():
    original=load(B/'handoff.json',PIN)
    current=load(RELEASE,RELEASE_HASH)
    dev=load(DEV,revised.DEV_PIN)
    check(original['version']==VERSIONS[0] and current['version']==VERSIONS[1]
          and current['baseline_sha256']==PIN and current['split_sha256']==revised.DEV_PIN,'versions')
    for manifest in (original,current):
        for name,expected in manifest['configuration'].items():
            enrich.checked(HERE/name,expected)
    enrich.checked(A/'handoff.json',original['input_sha256'])
    dev_ids=set(dev['documents'])
    check(len(dev_ids)==70 and dev_ids==current['documents'].keys(),'development membership')
    other=original['documents'].keys()-dev_ids
    check(len(other)==70,'complement size')
    paths=[B/'handoff.json',A/'handoff.json',RELEASE,DEV]
    return dict(protocol=PROTOCOL,versions=list(VERSIONS),taxonomy=read(HERE/'taxonomy.json')['version'],
        inputs={p.relative_to(enrich.ROOT).as_posix():sha(p) for p in paths},
        configuration={m['version']:m['configuration'] for m in (original,current)},
        evaluation={n:sha(HERE/n) for n in ('paired.py','prepare_review.py','review_v4.py',
            'evaluate_review.py','diagnose_2711.py','processed.schema.json')},
        partitions={name:dict(documents=70,tasks=n,sorted_id_digest=fingerprint(sorted(ids)))
                    for name,ids,n in [('development',dev_ids,60),('heldout',other,62)]},
        dependencies=dict(python=sys.version.split()[0],implementation=sys.implementation.name,
                          unicode=unicodedata.unidata_version,httpx=version('httpx'),
                          helpers={n:sha(enrich.ROOT/'backend_fastapi/app/services'/n) for n in ('open_courts.py','acquisition.py')}),
        registry='unique neutral and reported caption keys in selected partition only')


def verify_lock(expected):
    check(load(LOCK,expected)==configuration(),'Lock drift. Restore pinned code, inputs and environment.')


def window(t):
    return (t['document_id'],int(t['page']),int(t['start']),int(t['end']),t['category'])


def project(record,t,text):
    doc,n,start,end,category=window(t)
    check(record['version'] in VERSIONS and record['document_id']==doc and n>0 and
          0<=start<end<=len(text),'Invalid task identity or offsets')
    refs={m['id']:m for m in record['mentions']}
    mentions=[]
    for m in refs.values():
        e=m['evidence']
        if e['page']!=n:
            continue
        a,b=e['start'],e['end']
        check(0<=a<b<=len(text) and text[a:b]==e['surface'],'Invalid Unicode span')
        if a>=end or b<=start:
            continue
        target=m.get('target')
        if m.get('statute'):
            act=refs[m['statute']]
            check(act['type']=='statute','Invalid statute endpoint')
            target=act['normalized']
        mentions.append(dict(id=m['id'],entity_type=m['type'],start=a,end=b,
            normalized_value=m['normalized'],attribution=m.get('role'),target=target,evidence=e,
            definition=m.get('definition'),expansion=m.get('expansion'),statute=m.get('statute'),
            context=m.get('context'),status=m.get('status'),resolved=m.get('resolved')))
    value=None
    extra={}
    if category=='blind_inventory':
        check((start,end)==(0,len(text)),'Blind page boundaries changed')
    if category.startswith('metadata'):
        fields=['case_title','decision_date'] if category=='metadata' else [t['instructions'].split()[1].rstrip('.')]
        meta=record['metadata']
        value={f:meta['normalized'][f] for f in fields}
        extra['caption']={f:meta['extracted'].get(f) for f in fields}
    if category=='domain':
        d=record['domains']
        value=[d['primary']]+d['secondary']
        extra['labels']=d['labels']
    if category=='identity':
        value=record['duplicates']
    if category=='technical':
        value=record['technical_review']
    related={m['id'] for m in mentions}
    edges=[]
    if category=='relationship':
        for edge in record['relationships']:
            ref=edge['evidence']
            if (isinstance(ref,str) and ref in related or isinstance(ref,dict) and
                ref.get('page')==n and ref['start']<end and start<ref['end']):
                edges.append(edge)
                related.update([edge['source'],edge['target']])
    for m in mentions:
        related.update([m['statute'],m['definition']])
    extra['endpoints']={k:refs[k] for k in sorted(related-{None}) if k in refs}
    return dict(task_id=t['task_id'],document_id=doc,page=n,start=start,end=end,category=category,
                passage_sha256=digest(text),value=value,mentions=mentions,relationships=edges,**extra)


def generate(folder,manifest,anchors):
    split=folder.name
    partition=read(LOCK)['partitions'][split]
    ids=set(manifest['documents'])
    check(fingerprint(sorted(ids))==partition['sorted_id_digest'] and len(anchors)==partition['tasks']
          and manifest['split']==split and manifest['handoff']==PIN and
          anchors.keys()==manifest['tasks'].keys(),'Invalid split membership')
    hand=load(B/'handoff.json',PIN)['documents']
    taxonomy=read(HERE/'taxonomy.json')
    registry=defaultdict(set)
    bydoc=defaultdict(list)
    for key,t in anchors.items():
        check(t['task_id']==key and t['document_id']==manifest['tasks'][key] in ids,'Task mismatch')
        bydoc[t['document_id']].append(t)
    for doc in sorted(ids):
        r=hand[doc]
        old=load(B/r['output'],r['sha256'])
        for f in ('neutral_citation','reported_citation'):
            key=old['metadata']['extracted'].get(f)
            if key:
                registry[key['value']].add(doc)
    reg=fingerprint({k:sorted(v) for k,v in registry.items()})
    exports={v:dict(version=v,split=split,registry=reg,inputs={},tasks={}) for v in VERSIONS}
    for doc in sorted(ids):
        r=hand[doc]
        obj=load(A/r['input_file'],r['input_sha256'])
        old=load(B/r['output'],r['sha256'])
        check(doc==obj['document_id']==old['document_id'] and old['input_sha256']==r['input_sha256'],'Input mismatch')
        pairs=[p for p in old['duplicates'] if p['target'] in ids]
        records=[enrich.enrich(obj,registry,pairs,taxonomy,r['input_sha256']),
                 revised.revise(obj,old,registry,taxonomy,ids)]
        for v,rec in zip(VERSIONS,records):
            check(rec['version']==v,'Algorithm swapped')
            enrich.validate(rec,obj)
            exports[v]['inputs'][doc]=r['input_sha256']
            for t in bydoc[doc]:
                key=t['task_id']
                text=obj['pages'][int(t['page'])-1]['text']
                check(digest(text)==manifest['pages'][key],'Page checksum mismatch '+key)
                exports[v]['tasks'][key]=project(rec,t,text)
    align(exports,anchors)
    return exports


def align(exports,anchors):
    a,b=[exports[v] for v in VERSIONS]
    check(a['registry']==b['registry'] and a['inputs']==b['inputs'] and a['split']==b['split'],
          'Registry, split or input mismatch')
    for v,x in zip(VERSIONS,(a,b)):
        check(v==x['version'] and x['tasks'].keys()==anchors.keys(),'Version or task mismatch')
        for k,t in x['tasks'].items():
            check(t['task_id']==k and window(t)==window(anchors[k]) and
                  t['passage_sha256']==a['tasks'][k]['passage_sha256'],'Source mismatch '+k)

def eligible(r):
    return (ev.signed(r) and not r['uncertainty'] and not any(m['uncertainty'] for m in r['spans'])
            and r['expected_value'].strip() not in ('','?','NA'))


def metrics(data,pred,adj,codes):
    result=ev.evaluate(data,pred,adj,codes)
    counts=Counter()
    primary,sets=[],[]
    excluded=Counter()
    for key,r in data['rows'].items():
        if not eligible(r):
            continue
        p=pred[key]
        if r['category']=='domain':
            expected=r['expected_value'].strip().split('|')
            primary.append(expected[0]==p['value'][0])
            sets.append(set(expected)==set(p['value']))
        if r['category']=='blind_inventory':
            for kind in ('statute','provision'):
                gold=[m for m in r['spans'] if m['entity_type']==kind]
                found=[m for m in p['mentions'] if m['entity_type']==kind]
                for f,n in zip(('tp','fp','fn'),ev.inventory(gold,found)[0]):
                    counts[kind,f]+=n
        a=adj.get(key,{})
        for field in ('outcome','evidence_mapping'):
            excluded[field+'_'+(a.get(field) or 'unreviewed')]+=1
    result.update(primary_domain=ev.accuracy(primary),complete_set=ev.accuracy(sets),
                  adjudication_counts=dict(excluded))
    for kind in ('statute','provision'):
        result[kind+'_extraction']=ev.prf(*(counts[kind,f] for f in ('tp','fp','fn')))
    return result


def compare(a,b):
    if isinstance(a,dict) or isinstance(b,dict):
        left,right=a or {},b or {}
        return {k:compare(left.get(k),right.get(k)) for k in sorted(left.keys()|right.keys())}
    numeric=isinstance(a,(int,float)) and isinstance(b,(int,float))
    return dict(original=a,corrected=b,absolute_difference=abs(b-a) if numeric else None)


def identity(row):
    for f in ('reviewer','qualification'):
        value=row.get(f,'').strip()
        check(value.lower() not in ('','na','n/a','?','pending','unknown','none','ai','placeholder','tbd'),
              'Supply actual independent reviewer and qualification')
    check(date.fromisoformat(row['review_date'])<=date.today(),'Invalid review date')


def complete(data):
    check(data['split']=='heldout' and len(data['rows'])==62,'All 62 independent tasks required')
    pages=0
    for key,r in data['rows'].items():
        identity(r)
        check(ev.signed(r) and (r['expected_value'].strip() or r['uncertainty'].strip()),
              'Incomplete reference '+key)
        if r['category']=='blind_inventory':
            check(r['expected_value'].strip()=='complete','Finish blind inventory '+key)
            pages+=1
        for m in r['spans']:
            identity(m)
            check(ev.signed(m),'Unsigned inventory '+key)
            if m['entity_type'] in ('provision','citation') and not m['uncertainty']:
                check(m['target'].strip(),'Use explicit target, NA or ? for '+key)
    check(pages==3,'Complete all three blind pages')


def approval(auth,lock,reference):
    check(auth and auth.get('authorization')=='AUTHORIZE PAIRED HELDOUT A2.7.12A'
          and auth.get('independent_references_complete') is True
          and auth.get('verified_human_credentials') is True,'Independent evaluator authorization required')
    identity(auth)
    check(auth['lock_sha256']==lock and auth['reference_sha256']==reference,
          'Authorization does not match lock and frozen reference')
    for f in ('manifest_sha256','anchors_sha256'):
        check(re.fullmatch('[a-f0-9]{64}',auth.get(f,'')),'Supply trusted '+f)


def adjudicate(rows,v,keys,export_hash):
    a={r['task_id']:r for r in rows}
    check(len(a)==len(rows) and a.keys()==set(keys),'Complete one adjudication per task')
    for key,r in a.items():
        check(r['version']==v and r['export_sha256']==export_hash,'Wrong version or prediction digest')
        identity(r)
        check(r['outcome'] in ('correct','incorrect','missing','uncertain','NA')
              and r['evidence_mapping'] in ('correct','incorrect','uncertain','NA')
              and r['rationale'].strip(),'Finish adjudication '+key)
    return a


def save(path,value):
    check_space(path.parent,enrich.LIMIT,len(json.dumps(value).encode()))
    with path.open('x',encoding='utf8') as f:
        json.dump(value,f,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=1)


def authorized(args):
    check(args.authorization and args.reference,'Provide --authorization and --reference')
    auth=read(args.authorization)
    approval(auth,args.lock,args.reference)
    folder=BASE/'heldout'
    manifest=load(folder/'manifest.json',auth['manifest_sha256'])
    anchors=load(folder/'v4/anchors.json',auth['anchors_sha256'])
    gold=load(folder/'v4/frozen.json',args.reference)
    complete(gold)
    check(gold==ev.collect(folder,True),'Frozen and validated independent forms differ')
    check(gold['rows'].keys()==anchors.keys(),'Anchor and reference IDs differ')
    out=OUTPUT/args.reference
    binding=dict(lock=args.lock,reference=args.reference,authorization=sha(args.authorization))
    if args.action=='export':
        check(not out.exists(),'Export exists. Archive it before another round.')
        check_space(DATA,enrich.LIMIT,64*2**20)
        exports=generate(folder,manifest,anchors)
        out.mkdir(parents=True)
        hashes={}
        for v,x in exports.items():
            path=out/(v+'.json')
            save(path,x)
            hashes[v]=sha(path)
            table(out/(v+'.csv'),[dict(version=v,task_id=k,export_sha256=hashes[v]) for k in sorted(anchors)],
                  'version task_id export_sha256 outcome evidence_mapping rationale reviewer qualification review_date'.split())
        save(out/'bundle.json',dict(binding,hashes=hashes))
        print(sha(out/'bundle.json'))
        return
    check(args.bundle,'Supply archived --bundle SHA256')
    bundle=load(out/'bundle.json',args.bundle)
    check(all(bundle[k]==value for k,value in binding.items()),'Authorization or freeze changed')
    exports={v:load(out/(v+'.json'),bundle['hashes'][v]) for v in VERSIONS}
    align(exports,anchors)
    forms=[out/(v+'.csv') for v in VERSIONS]
    check(not forms[0].samefile(forms[1]),'Separate adjudication files required')
    decisions=[adjudicate(csvrows(path),v,anchors,bundle['hashes'][v]) for v,path in zip(VERSIONS,forms)]
    codes={x['id'] for x in read(HERE/'taxonomy.json')['nodes']}
    scores=[metrics(gold,exports[v]['tasks'],a,codes) for v,a in zip(VERSIONS,decisions)]
    save(out/'paired.json',dict(binding,bundle=args.bundle,adjudications=[sha(p) for p in forms],
                                metrics=compare(*scores)))
    print(out/'paired.json')


def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['verify','development','export','score'])
    p.add_argument('--lock',required=True)
    p.add_argument('--authorization',type=Path)
    p.add_argument('--reference')
    p.add_argument('--bundle')
    args=p.parse_args()
    verify_lock(args.lock)
    if args.action=='verify':
        print('Verified',PROTOCOL)
    elif args.action=='development':
        folder=DEV.parent
        exports=generate(folder,load(DEV,revised.DEV_PIN),read(folder/'v4/anchors.json'))
        print({v:(len(x['inputs']),len(x['tasks']),fingerprint(x)) for v,x in exports.items()})
    else:
        authorized(args)


if __name__=='__main__':
    try:
        main()
    except (ValueError,KeyError,OSError) as err:
        raise SystemExit('Stopped. Check required files, pins and signed fields. '+str(err))
