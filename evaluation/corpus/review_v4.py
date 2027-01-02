"""Create independent V4 forms without touching original or assisted worksheets."""
import csv
import json
import re
import shutil
from prepare_review import (BASE, A, B, PIN, SHEETS, BLANK, SPAN, FILES, ROOT,
                            REPORT, HERE, check, csvrows, load, sha, table)

MODULES = {
    'blind':'M1 M2 M3 M4 M5',
    'metadata':'M2 M3 M5', 'conflicts':'M2 M3 M5',
    'technical':'M1 M5', 'duplicate':'M2 M5', 'domains':'M1 M3 M5',
    'relationships':'M3 M5', 'mentions':'M1 M2 M3 M4 M5'
}
NOTES = {
    'blind':'Check original language and terminology. Record explicit events, procedural and payment context, currency and relevant dates in evidence when present.',
    'mentions':'Record context, original wording, statutory version or authority, currency, payment dates and event details where applicable.',
    'relationships':'Identify speaker, direction and authority. Separate references from legal treatment.'
}


def headers(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return next(csv.reader(f))


def prepare():
    check(shutil.disk_usage(BASE).free > 8*2**30+32*2**20,'reserve')
    hand=load(B/'handoff.json',PIN)
    for name,h in FILES.items():
        check(sha(REPORT/name)==h,name)
    check(sha(HERE/'taxonomy.json')==hand['configuration']['taxonomy.json'],'taxonomy')
    docs=hand['documents']
    previous=load(A/'handoff.json',hand['input_sha256'])['documents']
    seen=set()
    tasks=set()
    packages={}
    for split in ('development','heldout'):
        folder=BASE/split
        review=folder/'review'
        manifest=json.loads((folder/'manifest.json').read_text())
        check(manifest['handoff']==PIN and manifest['split']==split and not (folder/'v4').exists(),split)
        ids=set(manifest['documents'])
        check(len(ids)==70 and not seen & ids,split)
        seen.update(ids)
        forms={}
        critical=[]
        anchors={}
        owners={}
        for cat,file in SHEETS.items():
            path=review/(file+'.csv')
            rows=csvrows(path)
            for r in rows:
                k,d=r['task_id'],r['document_id']
                check(k not in tasks and d in ids and manifest['tasks'][k]==d and r['category']==cat,k)
                tasks.add(k)
                check(not any(r[x] for x in BLANK),k)
                page=review/'pages'/(k+'.txt')
                check(sha(page)==manifest['pages'][k],k)
                text=page.read_bytes().decode()
                check(text==json.loads((A/docs[d]['input_file']).read_bytes())['pages'][int(r['page'])-1]['text'],k)
                start,end=0,len(text)
                if cat in ('mention','relationship'):
                    start,end=map(int,re.search(r'\[(\d+),(\d+)\)',r['instructions']).groups())
                check(0<=start<end<=len(text),k)
                r.update(passage='../review/pages/'+k+'.txt',start=start,end=end,modules=MODULES[file])
                if file in NOTES:
                    r['instructions']+='. '+NOTES[file]
                anchors[k]={x:str(y) for x,y in r.items() if x not in BLANK}
                owners[k]=r
                if file in ('technical','duplicate','conflicts') or (file=='domains' and docs[d]['domain_status']=='uncertain'):
                    critical.append(dict(task_id=k,document_id=d,sheet=file+'.csv'))
            forms[file]=(rows,headers(path)+['start','end','modules','qualification'])
        check(anchors.keys()==manifest['tasks'].keys(),split)
        inv=[]
        for r in csvrows(review/'inventory.csv'):
            check(not any(r[x] for x in SPAN[1:]),'inventory')
            parent=owners[r['task_id']]
            inv.append(dict(r,document_id=parent['document_id'],page=parent['page']))
        forms['inventory']=(inv,SPAN+['document_id','page','qualification'])
        source=review/'acceptance.csv'
        rows=csvrows(source)
        check(len(rows)==70 and {r['document_id'] for r in rows}==ids,split)
        for r in rows:
            d=r['document_id']
            row=docs[d]
            check(sha(A/row['input_file'])==row['input_sha256']==previous[d]['output_sha256']
                  and sha(B/row['output'])==row['sha256']
                  and sha(ROOT/r['pdf'])==previous[d]['pdf_sha256']==r['pdf_sha256']
                  and not row['accepted'] and not row['retrieval_eligible']
                  and r['legal_status']=='pending' and r['production_eligible']=='false'
                  and not any(r[x] for x in ('outcome','recommendation','reviewer','evidence')),d)
            r.update(task_id='A-'+d,technical_admission='integrity checked',source_review='pending',
                     professional_validation='pending')
        forms['acceptance']=(rows,headers(source)+['task_id','technical_admission','source_review','professional_validation','uncertainty'])
        forms['critical_index']=(critical,['task_id','document_id','sheet'])
        packages[folder]=(forms,anchors)
    check(seen==docs.keys() and len(tasks)==122 and sum(len(f['critical_index'][0]) for f,_ in packages.values())==61,'coverage')
    for folder,(forms,anchors) in packages.items():
        out=folder/'v4'
        out.mkdir()
        for name,(rows,fields) in forms.items():
            table(out/(name+'.csv'),rows,fields)
        (out/'anchors.json').write_text(json.dumps(anchors,sort_keys=True),encoding='utf8')
        print(folder.name,len(anchors),len(forms['critical_index'][0]),sum(p.stat().st_size for p in out.iterdir()))


if __name__=='__main__':
    prepare()
