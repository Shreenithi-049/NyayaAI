"""Immutable single-split extraction. The default split is development."""
from collections import defaultdict
import argparse
import time

from common import HERE, DATA, file_hash, read, check_space, exclusive
from enrich import checked, require, validate, relations, write_checked, LIMIT, ROOT
from prepare_review import BASE, A, B, PIN
import rules_2711 as rules

DEV_PIN='8078061375de90e4188767f8e972c192370a7e0d5fb3134ac2d87f61cfe8c75c'
OUT=DATA/'processed/a2_7_11/release'


def validate_edges(record, ids):
    key=record['document_id']
    mentions={m['id']:m for m in record['mentions']}
    targets=set(mentions)|set(ids)|{'court:supremecourtofindia'}
    targets.update('domain:'+x['domain'] for x in record['domains']['labels'])
    seen=set()
    for m in mentions.values():
        for ref in ('definition','statute'):
            if m.get(ref):
                target=mentions[m[ref]]
                require(target['type']=='statute' and target['resolved'],'unsupported statutory target')
        if m.get('target'):
            require(m['target'] in ids,'cross-partition citation')
    for edge in record['relationships']:
        s,t,kind=edge['source'],edge['target'],edge['type']
        ref=edge['evidence']
        require(s==key or s in mentions,'unsupported source')
        require(t in targets or (isinstance(ref,str) and t=='unresolved:'+ref and ref in mentions),'unsupported target')
        if kind=='AUTHORED_BY_JUDGE':
            require(t in record['metadata']['judicial_roles']['author_mentions'],'unsupported authorship')
        signature=(s,t,kind,str(ref))
        require(signature not in seen,'duplicate edge')
        seen.add(signature)


def revise(obj, old, registry, taxonomy, ids):
    pages,warnings=rules.base.source_pages(obj)
    meta=rules.reconcile(pages[0],obj['original_metadata'],obj)
    mentions=rules.extract(pages,meta,registry)
    domains=rules.classify(pages,taxonomy)
    pairs=[p for p in old['duplicates'] if p['target'] in ids]
    key=obj['document_id']
    revised=dict(old,version=rules.VERSION,metadata=meta,mentions=mentions,domains=domains,
                 warnings=warnings,duplicates=pairs,
                 relationships=relations(key,mentions,domains,pairs,meta))
    validate(revised,obj)
    validate_edges(revised,ids)
    return revised


def run(split,split_pin):
    start=time.monotonic()
    path=BASE/split/'manifest.json'
    checked(path,split_pin)
    checked(B/'handoff.json',PIN)
    baseline=read(B/'handoff.json')
    selection=read(path)
    ids=selection['documents']
    require(selection['split']==split and selection['handoff']==PIN and
            len(ids)==len(set(ids))==70 and baseline['version']=='2.6.1','split mismatch')
    configuration=baseline['configuration']
    for name,h in configuration.items():
        checked(HERE/name,h)
    configuration.update({f:file_hash(HERE/f) for f in ('rules_2711.py','run_2711.py')})
    taxonomy=read(HERE/'taxonomy.json')
    registry=defaultdict(set)
    for k in ids:
        row=baseline['documents'][k]
        checked(A/row['input_file'],row['input_sha256'])
        checked(B/row['output'],row['sha256'])
        old=read(B/row['output'])
        require(old['document_id']==k and old['version']=='2.6.1' and
                old['input_sha256']==row['input_sha256'],'baseline mismatch')
        for field in ('neutral_citation','reported_citation'):
            value=old['metadata']['extracted'].get(field)
            if value:
                registry[value['value']].add(k)
    check_space(DATA,LIMIT,64*2**20)
    folder=OUT/split
    folder.mkdir(parents=True,exist_ok=True)
    with exclusive(folder/'run'):
        manifest=folder/'manifest.json'
        state=dict(version=rules.VERSION,baseline='2.6.1',baseline_sha256=PIN,
                   split=split,split_sha256=split_pin,configuration=configuration,documents={})
        if manifest.exists():
            previous=read(manifest)
            require(all(previous[x]==v for x,v in state.items() if x!='documents'),'version mismatch')
            state=previous
        for k in ids:
            row=baseline['documents'][k]
            out=folder/(k+'.json')
            if k in state['documents']:
                checked(out,state['documents'][k]['sha256'])
                continue
            obj=read(A/row['input_file'])
            old=read(B/row['output'])
            result=revise(obj,old,registry,taxonomy,ids)
            write_checked(out,result)
            state['documents'][k]=dict(output=out.name,sha256=file_hash(out),
                input=str((A/row['input_file']).relative_to(ROOT)),input_sha256=row['input_sha256'],
                baseline=str((B/row['output']).relative_to(ROOT)),baseline_sha256=row['sha256'],
                legal_status=result['legal_status'],accepted=False,retrieval_eligible=False)
            state['seconds']=round(time.monotonic()-start,3)
            write_checked(manifest,state)
        print(split,len(state['documents']),state['seconds'],sum(f.stat().st_size for f in folder.glob('*.json')))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--custodian-split-sha256',help='Only for authorized held-out custodian after lock')
    pin=parser.parse_args().custodian_split_sha256
    run('heldout' if pin else 'development',pin or DEV_PIN)
