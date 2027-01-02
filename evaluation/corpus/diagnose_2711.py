"""Read-only development diagnostics. Print CSV to stdout."""
from collections import Counter
import csv
import sys
from common import read
from evaluate_review import inventory,prf
from prepare_review import BASE,ROOT,csvrows,load
from run_2711 import OUT,DEV_PIN,checked,validate_edges
from enrich import validate

FOLDER=BASE/'development'
AI=FOLDER/'ai_assisted'
OUTPUT=OUT/'development'


def main():
    split=load(FOLDER/'manifest.json',DEV_PIN)
    manifest=read(OUTPUT/'manifest.json')
    ids=set(split['documents'])
    assert ids==manifest['documents'].keys()
    checked(AI/'inventory.csv','27256549284bfce55b8f783798d562e22d7a0abde71e8447614f9f0717a424f2')
    checked(AI/'targeted.csv','a60599db83a660f2678212ea1b587b0fad71e31a5e0d9308dfb7e3e4f4c6324c')
    inv=csvrows(AI/'inventory.csv')
    proposals=csvrows(AI/'targeted.csv')
    counts=[Counter(),Counter()]
    changes=[]
    for doc,row in manifest['documents'].items():
        before=load(ROOT/row['baseline'],row['baseline_sha256'])
        after=load(OUTPUT/row['output'],row['sha256'])
        source=load(ROOT/row['input'],row['input_sha256'])
        validate(after,source)
        validate_edges(after,ids)
        assert after['duplicates']==before['duplicates']
        for i,record in enumerate([before,after]):
            out=counts[i]
            mentions=record['mentions']
            out['documents']+=1
            out['mentions']+=len(mentions)
            out['edges']+=len(record['relationships'])
            out.update(m['type'] for m in mentions)
            out.update(m['type']+' unresolved' for m in mentions if m.get('resolved') is False)
            out.update('conflict '+c for c in record['metadata']['conflicts'])
            out['local citation']+=sum(m.get('role')=='local' for m in mentions)
            for key in sorted({x['task_id'] for x in inv if x['document_id']==doc}):
                gold=[x for x in inv if x['task_id']==key]
                n=int(gold[0]['page'])
                for x in gold:
                    assert source['pages'][n-1]['text'][int(x['start']):int(x['end'])]==x['evidence']
                candidates=[dict(entity_type=m['type'],**m['evidence']) for m in mentions if m['evidence']['page']==n]
                (tp,fp,fn),matches=inventory(gold,candidates)
                overlap=sum(any(int(g['start'])<m['end'] and int(g['end'])>m['start'] for m in candidates)
                            for j,g in enumerate(gold) if j not in matches)
                out.update({key+' exact':tp,key+' boundary':overlap,key+' absent':fn-overlap,key+' spurious':fp-overlap})
                if not any(x['uncertainty'] for x in gold):
                    out.update(tp=tp,fp=fp,fn=fn)
            for task in proposals:
                if task['document_id']!=doc:
                    continue
                k=task['task_id']
                if task['category']=='domain':
                    labels=[record['domains']['primary']]+record['domains']['secondary']
                    proposed=task['expected_value'].split('|')
                    out['primary /22']+=labels[0]==proposed[0]
                    out['set /22']+=set(labels)==set(proposed)
                    out['domain '+k]='|'.join(labels)
                if task['category'] in ('mention','relationship'):
                    v=read(FOLDER/'v4/anchors.json')[k]
                    anchors=[m for m in mentions if all(m['evidence'][f]==int(v[f]) for f in ('page','start','end'))]
                    out['anchor '+k]='|'.join(m['type']+':'+str(m.get('status',m.get('role',m.get('resolved','detected')))) for m in anchors)
        b={m['id']:m for m in before['mentions']}
        a={m['id']:m for m in after['mentions']}
        for key in b.keys() & a.keys():
            if a[key]['type']=='provision':
                changes.append((bool(b[key]['statute']),bool(a[key]['statute'])))
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['AI-assisted development diagnostic','2.6.1','2.7.11'])
    for out in counts:
        for key,value in prf(out['tp'],out['fp'],out['fn']).items():
            out[key]=value
    for name in sorted(counts[0].keys()|counts[1].keys()):
        writer.writerow([name,counts[0][name],counts[1][name]])
    for direction,n in sorted(Counter(changes).items()):
        writer.writerow(['provision linked '+str(direction[0])+' to '+str(direction[1]),'',n])


if __name__=='__main__':
    main()
