"""Prepare A2.7.1 once from pinned local inputs. No PDF parsing or scoring."""
import csv
import hashlib
import html
import json
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = HERE / 'data'
REPORT = ROOT / 'evaluation/reports/a2'
BASE = DATA / 'validation/a2_7_1'
A = DATA / 'processed/a2_5'
B = DATA / 'processed/a2_6'
PIN = '787f4f986143b4417e7224fd9e003bb06b1c2b1b6ab219f54ec73232c530a2e6'
SEED = 'NyayaAI-A271-v1'
FILES = {
    'A2_6_FINAL_CLOSURE.md':'c6b45eca459c74ac2fafc12d93b7781708e75fadeb4b1b832980bc4c3fb477da',
    'A2_6_TEST_REPORT.md':'f55952620cb5459a3651d4a8e9ba663dc2f3c4cc6ad3fcc98d922f7bd0b5ee20',
    'A2_6_MANUAL_VALIDATION_QUEUE.csv':'fe6d7aae3ef2de29bc5e7211df1fc91210a898b04f23ded4ac9ca0713f4fe26b',
    'A2_6_DOCUMENT_ENRICHMENT_METRICS.csv':'6159ac914b79c041893215a474e30b750c6a662a3eeeb71a1ddbe61d48f748c6',
    'A2_5_TECHNICAL_REVIEW_QUEUE.csv':'43754f9dd75f97ec0a8ea13ba9548829b3ea30d6c4630900f54cfb13bd5d8ef9'
}
SHEETS = dict(blind_inventory='blind', metadata='metadata', metadata_conflict='conflicts',
              domain='domains', technical='technical', identity='duplicate',
              mention='mentions', relationship='relationships')


def check(ok, msg):
    if not ok:
        raise ValueError(str(msg))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path, expected):
    check(sha(path) == expected, path)
    return json.loads(path.read_text(encoding='utf8'))


def csvrows(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf8')


def table(path, records, fields):
    with path.open('x', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(records)


def ranked(ids):
    return sorted(ids, key=lambda k: hashlib.sha256((SEED+k).encode()).digest())


def partition(year, blind, pair):
    dev = set(pair)
    for y, count in [('2024', 25), ('2025', 45)]:
        group = {k for k in year if year[k] == y}
        b = ranked(blind & group)
        dev.update(b[:(len(b)+(y=='2024'))//2])
        dev.update(ranked(group-dev-blind)[:count-len(dev & group)])
    check(len(dev)==70 and len(dev & blind)==3 and not pair & blind, 'split')
    return dict(development=dev, heldout=set(year)-dev)


def build():
    check(shutil.disk_usage(DATA).free > 8*2**30+64*2**20, 'reserve')
    hand = load(B/'handoff.json', PIN)
    rows = hand['documents']
    old = load(A/'handoff.json', hand['input_sha256'])
    check(sha(DATA/'manifests/pilot_handoff.json')==old['input_sha256'], 'manifest')
    for name, h in hand['configuration'].items():
        check(sha(HERE/name)==h, name)
    taxonomy = json.loads((HERE/'taxonomy.json').read_text(encoding='utf8'))
    for name, h in FILES.items():
        check(sha(REPORT/name)==h, name)
    tasks = csvrows(REPORT/'A2_6_MANUAL_VALIDATION_QUEUE.csv')
    metrics = {x['document_id']:x for x in csvrows(REPORT/'A2_6_DOCUMENT_ENRICHMENT_METRICS.csv')}
    tech = defaultdict(list)
    for t in csvrows(REPORT/'A2_5_TECHNICAL_REVIEW_QUEUE.csv'):
        tech[t['document_id']].append(t)
    check(len(rows)==140 and rows.keys()==metrics.keys()==old['documents'].keys(), 'population')
    docs, info, year, labels = {}, {}, {}, {}
    for k,r in rows.items():
        s = old['documents'][k]
        d = load(B/r['output'],r['sha256'])
        a = load(A/r['input_file'],r['input_sha256'])
        m = metrics[k]
        check(a['document_id']==d['document_id']==k and r['input_sha256']==s['output_sha256']
              and sha(ROOT/a['pdf'])==a['source_pdf_sha256']==s['pdf_sha256']
              and not any(x[f] for x in (a,d,r) for f in ('accepted','retrieval_eligible'))
              and r['legal_status']=='unreviewed' and r['domain']==m['primary']
              and m['historical']==r['historical_screening']['outcome']
              and m['conflicts']=='|'.join(d['metadata']['conflicts'])
              and len(a['pages'])==s['metrics']['physical_pages']==s['metrics']['extracted_pages']
              and not s['metrics']['failed_pages'], k)
        for mention in d['mentions']:
            e = mention['evidence']
            check(a['pages'][e['page']-1]['text'][e['start']:e['end']]==e['surface'], k)
        docs[k], info[k], year[k] = d,a,m['year']
        labels[k] = {l['domain'] for l in d['domains']['labels']} | {r['domain']}
    def assigned(category):
        return {t['document_id'] for t in tasks if t['task']==category}
    pairtask = next(t for t in tasks if t['task']=='identity')
    pair = {pairtask['document_id'],pairtask['system_value']}
    blind = assigned('blind_inventory')
    split = partition(year,blind,pair)
    uncertain = {k for k,r in rows.items() if r['domain_status']=='uncertain'}
    def distribution(ts):
        ids = {t['document_id'] for t in ts}
        return dict(tasks=len(ts), components=Counter(t['task'] for t in ts), documents=len(ids),
                    years=Counter(year[k] for k in ids), task_years=Counter(year[t['document_id']] for t in ts),
                    primary=Counter(rows[k]['domain'] for k in ids),
                    historical=Counter(metrics[k]['historical'] for k in ids))
    audit = dict(original=distribution(tasks), blind=distribution([t for t in tasks if t['task']=='blind_inventory']))
    check(assigned('technical')==set(tech) and len(tasks)==73, 'original tasks')
    seen = {(t['document_id'],t['focus']) for t in tasks if t['task']=='metadata_conflict'}
    def add(k,category,field=''):
        tasks.append(dict(sample_id=f'S{len(tasks)-72:03}',document_id=k,task=category,focus=field))
    for k in sorted(rows):
        for field in docs[k]['metadata']['conflicts']:
            if (k,field) not in seen:
                add(k,'metadata_conflict',field)
    for k in sorted(uncertain-assigned('domain')):
        add(k,'domain')
    def gaps():
        return set.union(*labels.values())-set.union(*(labels[k] for k in assigned('domain')))
    audit['secondary_gaps'] = sorted(gaps())
    while gaps():
        add(max(ranked(rows),key=lambda k:len(labels[k]&gaps())),'domain')
    audit['final']=distribution(tasks)
    audit['essential_docs']=len(assigned('metadata_conflict')|uncertain|pair|set(tech))
    audit['split']={}
    check(len({t['sample_id'] for t in tasks})==len(tasks), 'IDs')
    check(not BASE.exists(), 'Workspace exists. Never replace reviewer files.')
    BASE.mkdir(parents=True)
    for name, ids in split.items():
        subset = [t for t in tasks if t['document_id'] in ids]
        audit['split'][name]=distribution(subset)
        write_split(name, ids, subset, rows, docs, info, tech, taxonomy)
    save(BASE/'audit.json', audit)
    print(json.dumps(audit))

BLANK = 'expected_value expected_date uncertainty evidence reviewer review_date'.split()
SPAN = 'task_id start end entity_type normalized_value target attribution uncertainty evidence reviewer review_date'.split()


def write_split(name, ids, tasks, rows, docs, info, tech, taxonomy):
    folder = BASE/name
    review = folder/'review'
    comparison = folder/'comparison'
    pages = review/'pages'
    pages.mkdir(parents=True)
    comparison.mkdir()
    sheets = defaultdict(list)
    predictions = {}
    links = ['<!doctype html><meta charset="utf-8"><title>Source pages</title><style>body{font:16px system-ui;margin:3em}li{padding:.3em}</style>']
    def source(k):
        a = info[k]
        return dict(document_id=k,source_id=a['source_id'],pdf=a['pdf'],source_url=a['source_url'])
    def link(k,p):
        return f'<a href="{(ROOT/info[k]["pdf"]).as_uri()}#page={p}">{html.escape(info[k]["source_id"])} PDF p.{p}</a>'
    for t in tasks:
        key,k,cat = t['sample_id'],t['document_id'],t['task']
        a,d,r = info[k],docs[k],rows[k]
        field = t['focus']
        ref = t.get('system_reference','')
        p,other = 1,''
        pred = dict(document_id=k,category=cat,focus=field,reference=ref,value=t.get('system_value'))
        instruction = ''
        if cat=='technical':
            p = int(tech[k][0]['physical_pages'])
            instruction = 'Compare PDF and text for '+', '.join(x['reason'] for x in tech[k])
            if r['ocr_review']:
                check(r['ocr_review']==[p], 'OCR')
                instruction += '. Assess OCR need visually only'
        elif cat=='identity':
            other=t['system_value']
            instruction='Compare parties, docket, dates and operative orders with '+info[other]['source_id']
        elif cat=='domain':
            instruction='Read whole decision. Enter primary then secondary codes separated by |'
            pred['value']=[r['domain']]+d['domains']['secondary']
            pred['status']=r['domain_status']
        elif cat.startswith('metadata'):
            fields = [field] if cat=='metadata_conflict' else ['case_title','decision_date']
            instruction='Transcribe '+' and '.join(fields)+'. Use ISO dates'
            pred['value']={f:d['metadata']['normalized'][f] for f in fields}
            pred['alternatives']={f:d['metadata']['extracted'].get(f) for f in fields}
            pred['source']={f:d['metadata']['source'].get({'case_title':'title','judges':'judge'}.get(f,f)) for f in fields}
        else:
            p=int(re.match(r'p(\d+)',ref)[1])
        text=a['pages'][p-1]['text']
        if cat=='blind_inventory':
            instruction='All 16 types. Inventory entire file [0,'+str(len(text))+'). Mark complete only after checking omissions'
            values={m['id']:m['normalized'] for m in d['mentions']}
            pred['mentions']=[]
            for m in d['mentions']:
                e=m['evidence']
                if e['page']==p:
                    pred['mentions'].append(dict(start=e['start'],end=e['end'],entity_type=m['type'],
                        normalized_value=m['normalized'],target=values.get(m.get('statute'),m.get('target')),
                        attribution=m.get('role')))
        if cat in ('mention','relationship'):
            start,end=map(int,re.search(r'\[(\d+),(\d+)\)',ref).groups())
            instruction=f'Inspect [{start},{end}). Independently identify '+('type, value and link' if cat=='mention' else 'source, relation and target')+' in context'
            pred['anchors']=[m for m in d['mentions'] if all(m['evidence'][f]==v for f,v in [('page',p),('start',start),('end',end)])]
            if cat=='relationship':
                pred['candidates']=[edge for edge in d['relationships'] if edge['type']==field and edge['target']==pred['value']]
        passage='pages/'+key+'.txt'
        (review/passage).write_bytes(text.encode('utf8'))
        pred['page']=p
        predictions[key]=pred
        sheets[SHEETS[cat]].append(dict(task_id=key,**source(k),page=p,passage=passage,
            category=cat,instructions=instruction,other_pdf=info[other]['pdf'] if other else '',
            other_url=info[other]['source_url'] if other else ''))
        links.append(f'<li>{key} {link(k,p)} <a href="{passage}">page text</a> '+(link(other,1) if other else '')+'</li>')
    fields='task_id document_id source_id pdf source_url page passage category instructions other_pdf other_url'.split()
    for n in SHEETS.values():
        table(review/(n+'.csv'),sheets[n],fields+BLANK)
    table(review/'inventory.csv',[dict(task_id=t['task_id']) for t in sheets['blind']],SPAN)
    acceptance=[]
    historical=[]
    links.append('<h2>Document acceptance</h2>')
    for k in sorted(ids):
        a,r=info[k],rows[k]
        acceptance.append(dict(**source(k),publisher=a['source_publisher'],attribution=a['attribution'],
            licence=a['licence'],terms=a['licence_url'],pdf_sha256=a['source_pdf_sha256'],
            integrity='hashes matched',pages=len(a['pages']),technical=a['technical_status'],
            warnings='|'.join(r['technical_warnings']),ocr_pages=str(r['ocr_review']),
            legal_status='pending',production_eligible='false'))
        links.append('<li>'+link(k,1)+'</li>')
        historical.append(dict(document_id=k,commercial_history=r['historical_screening']['outcome']))
    table(review/'acceptance.csv',acceptance,list(acceptance[0])+
          'publication_restrictions rights_review technical_completeness metadata_verified document_type general_legal_relevance duplicate_status outstanding_issues reviewer qualification review_date evidence outcome recommendation'.split())
    table(comparison/'commercial_history.csv',historical,list(historical[0]))
    save(comparison/'predictions.json',predictions)
    table(comparison/'adjudication.csv',[dict(task_id=t['sample_id']) for t in tasks],
          'task_id outcome evidence_mapping rationale reviewer review_date'.split())
    (review/'index.html').write_text('\n'.join(links),encoding='utf8')
    table(review/'labels.csv',[dict(code=n['id'],parent=n['parent']) for n in taxonomy['nodes']],['code','parent'])
    save(folder/'manifest.json',dict(split=name,seed=SEED,handoff=PIN,documents=sorted(ids),
        tasks={t['sample_id']:t['document_id'] for t in tasks},predictions=sha(comparison/'predictions.json'),
        pages={p.stem:sha(p) for p in pages.iterdir()},inputs=FILES))


if __name__=='__main__':
    build()
