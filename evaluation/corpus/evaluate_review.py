"""Split-specific independent evaluation. No scoring of live worksheets."""
import argparse
import json
import unicodedata
from datetime import date
from collections import Counter
from prepare_review import BASE, PIN, SHEETS, check, csvrows, load, sha
import shutil


def norm(value):
    return ' '.join(unicodedata.normalize('NFC',value or '').casefold().split())


def ratio(a,b):
    return a/b if b else None


def prf(tp,fp,fn):
    return dict(tp=tp,fp=fp,fn=fn,precision=ratio(tp,tp+fp),recall=ratio(tp,tp+fn),
                f1=ratio(2*tp,2*tp+fp+fn))


def accuracy(values):
    return dict(n=len(values),correct=sum(values),accuracy=ratio(sum(values),len(values)))


def linking(values):
    return dict(eligible=len(values),unresolved=values.count(None),incorrect=values.count(False),
                coverage=ratio(sum(x is not None for x in values),len(values)),
                **accuracy([x for x in values if x is not None]))


def labels(pairs):
    scores={}
    for label in sorted(set().union(*(a|b for a,b in pairs))):
        scores[label]=prf(sum(label in a&b for a,b in pairs),sum(label in b-a for a,b in pairs),
                          sum(label in a-b for a,b in pairs))
    return dict(documents=len(pairs),per_domain=scores,
                micro=prf(*(sum(v[k] for v in scores.values()) for k in ('tp','fp','fn'))),
                macro_f1=ratio(sum(v['f1'] for v in scores.values()),len(scores)))


def span(m):
    return int(m['start']),int(m['end']),m['entity_type']


def inventory(gold,pred,relaxed=False):
    # One-to-one. Prefer exact spans before overlapping equal normalized values.
    options=[]
    for i,a in enumerate(gold):
        x,y,t=span(a)
        for j,b in enumerate(pred):
            u,v,s=span(b)
            if t==s and (x==u and y==v or relaxed and max(x,u)<min(y,v)
                         and norm(a['normalized_value'])==norm(b['normalized_value'])):
                options.append((abs(x-u)+abs(y-v),i,j))
    used=set()
    matches={}
    for _,i,j in sorted(options):
        if i not in matches and j not in used:
            matches[i]=pred[j]
            used.add(j)
    return (len(used),len(pred)-len(used),len(gold)-len(used)),matches


def signed(row):
    return all(row.get(x,'').strip() for x in ('reviewer','review_date','evidence'))


def validate_signature(row,k):
    check(signed(row) and row['qualification'].strip(),k)
    check(date.fromisoformat(row['review_date']).isoformat()==row['review_date'],k)


def collect(folder,v4=False,validate=False):
    manifest=json.loads((folder/'manifest.json').read_text())
    check(manifest['split']==folder.name and manifest['handoff']==PIN,'wrong split')
    review=folder/'review'
    forms=folder/'v4' if v4 else review
    if v4:
        anchors=json.loads((forms/'anchors.json').read_text(encoding='utf8'))
        codes={x['code'] for x in csvrows(review/'labels.csv')}
        acceptance=csvrows(forms/'acceptance.csv')
        check(len(acceptance)==len(manifest['documents']) and
              {x['document_id'] for x in acceptance}==set(manifest['documents']),'acceptance')
        for x in acceptance:
            check(x['professional_validation']==x['legal_status']=='pending'
                  and x['production_eligible']=='false',x['task_id'])
            if x['outcome'] or x['recommendation']:
                validate_signature(x,x['task_id'])
    data={}
    for cat,file in SHEETS.items():
        for r in csvrows(forms/(file+'.csv')):
            k=r['task_id']
            check(k not in data and r['category']==cat and manifest['tasks'][k]==r['document_id']
                  and r['document_id'] in manifest['documents'],k)
            check(sha(review/'pages'/(k+'.txt'))==manifest['pages'][k],k)
            if v4:
                check(all(r[f]==v for f,v in anchors[k].items()),k)
                value=r['expected_value'].strip()
                if any(r[f] for f in ('expected_value','expected_date','uncertainty','evidence','reviewer','qualification','review_date')):
                    validate_signature(r,k)
                    check(value or r['uncertainty'],k)
                    if value not in ('','?','NA') and not r['uncertainty']:
                        if cat=='blind_inventory':
                            check(value=='complete',k)
                        if cat=='domain':
                            check(set(value.split('|'))<=codes,k)
                        if cat=='metadata' or (cat=='metadata_conflict' and 'decision_date' in r['instructions']):
                            day=r['expected_date'] if cat=='metadata' else value
                            check(day in ('?','NA') or date.fromisoformat(day).isoformat()==day,k)
            data[k]=dict(r,spans=[])
    check(data.keys()==manifest['tasks'].keys(),'task mismatch')
    inventory_ids=set()
    for s in csvrows(forms/'inventory.csv'):
        k=s['task_id']
        check(data[k]['category']=='blind_inventory',k)
        inventory_ids.add(k)
        if v4:
            check(all(s[f]==data[k][f] for f in ('page','document_id')),k)
        if any(v for f,v in s.items() if f not in ('task_id','document_id','page')):
            if v4:
                validate_signature(s,k)
            if not s['uncertainty']:
                x,y,t=span(s)
                text=(review/'pages'/(k+'.txt')).read_bytes().decode()
                check(0<=x<y<=len(text) and t in TYPES and s['normalized_value'].strip()
                      and signed(s) and span(s) not in map(span,
                          [m for m in data[k]['spans'] if not m['uncertainty']]), k)
            data[k]['spans'].append(s)
    if v4:
        check(inventory_ids=={k for k,r in data.items() if r['category']=='blind_inventory'},'blind pages')
    if not validate:
        check(any(signed(r) and r['expected_value'].strip() for r in data.values()),'no independent annotations')
    return dict(split=folder.name,manifest=sha(folder/'manifest.json'),rows=data)


TYPES=set('court judge advocate party person organisation government_body tribunal statute provision precedent citation case_identifier date money location'.split())


def evaluate(data,pred,adjudication,codes):
    counts=Counter(unreviewed=0,uncertain=0,not_applicable=0,reviewed=0,complete_pages=0)
    fields={}
    pairs=[]
    exact=Counter()
    citations=Counter()
    strict_value=Counter()
    relaxed=Counter()
    links={'provision':[], 'citation':[]}
    evidence=[]
    normalized=[]
    attribution=[]
    spot={}
    for k,r in data['rows'].items():
        p=pred[k]
        cat=r['category']
        check((r['document_id'],cat,int(r['page']))==(p['document_id'],p['category'],p['page']),k)
        value=r['expected_value'].strip()
        if r['uncertainty'] or any(s['uncertainty'] for s in r['spans']):
            counts['uncertain']+=1
            counts['uncertain_spans']+=sum(bool(s['uncertainty']) for s in r['spans'])
            continue
        if not signed(r) or not value:
            counts['unreviewed']+=1
            continue
        if value=='?':
            counts['uncertain']+=1
            continue
        if value=='NA':
            counts['not_applicable']+=1
            continue
        counts['reviewed']+=1
        if cat=='blind_inventory':
            check(value=='complete',k)
            counts['complete_pages']+=1
            a,matches=inventory(r['spans'],p['mentions'])
            citation_rows=[[m for m in group if m['entity_type']=='citation'] for group in (r['spans'],p['mentions'])]
            citations.update(dict(zip(('tp','fp','fn'),inventory(*citation_rows)[0])))
            correct=sum(norm(r['spans'][i]['normalized_value'])==norm(m['normalized_value']) for i,m in matches.items())
            strict_value.update(tp=correct,fp=len(p['mentions'])-correct,fn=len(r['spans'])-correct)
            b,_=inventory(r['spans'],p['mentions'],True)
            exact.update(dict(zip(('tp','fp','fn'),a)))
            relaxed.update(dict(zip(('tp','fp','fn'),b)))
            for i,g in enumerate(r['spans']):
                m=matches.get(i,{})
                if m:
                    normalized.append(norm(g['normalized_value'])==norm(m['normalized_value']))
                t=g['entity_type']
                if t in ('citation','precedent') and m and g.get('attribution') not in (None,'','NA','?'):
                    role=m.get('attribution')
                    attribution.append(g['attribution']==('cited' if role in ('local','unresolved') else role))
                if t in links and g['target'].strip() in ('','?'):
                    counts[t+'_reference_unresolved']+=1
                elif t in links and g['target'].strip()!='NA':
                    target=m.get('target')
                    links[t].append(norm(target)==norm(g['target']) if norm(target) not in ('','?','unresolved') else None)
        elif cat=='domain':
            expected=set(value.split('|'))
            check(expected<=codes,k)
            pairs.append((expected,set(p['value'])))
        elif cat.startswith('metadata'):
            for f,actual in p['value'].items():
                expected=r['expected_date'].strip() if cat=='metadata' and f=='decision_date' else value
                if expected not in ('','NA','?'):
                    fields.setdefault(f,[]).append(norm(expected)==norm(actual))
                else:
                    counts['excluded_fields']+=1
        a=adjudication.get(k,{})
        if a.get('reviewer') and a.get('review_date') and a.get('rationale'):
            check(a['outcome'] in ('','correct','incorrect','missing','uncertain','NA') and a['evidence_mapping'] in ('','correct','incorrect','uncertain','NA'),k)
            if a['evidence_mapping'] in ('correct','incorrect'):
                evidence.append(a['evidence_mapping']=='correct')
            if cat in ('mention','relationship'):
                spot.setdefault(cat,Counter())[a['outcome'] or 'unreviewed']+=1
        elif cat in ('mention','relationship'):
            spot.setdefault(cat,Counter())['unreviewed']+=1
    def targeted(c):
        tp,fp=c['correct'],c['incorrect']
        return dict(outcomes=c,precision=ratio(tp,tp+fp),recall=None,f1=None)
    rel=spot.get('relationship',Counter())
    return dict(split=data['split'],tasks=len(pred),status=counts,
                citation_extraction=prf(*(citations[x] for x in ('tp','fp','fn'))),
                normalized_entities=prf(*(strict_value[x] for x in ('tp','fp','fn'))),
                relationship_attribution=accuracy([True]*rel['correct']+[False]*rel['incorrect']),
                exact=prf(*(exact[x] for x in ('tp','fp','fn'))),
                relaxed=prf(*(relaxed[x] for x in ('tp','fp','fn'))),
                attribution=accuracy(attribution),normalization=accuracy(normalized),links={t:linking(v) for t,v in links.items()},
                metadata={f:accuracy(v) for f,v in fields.items()},domains=labels(pairs),
                evidence=accuracy(evidence),targeted={t:targeted(v) for t,v in spot.items()})


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('split',choices=['development','heldout'])
    parser.add_argument('--v4',action='store_true')
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--freeze',action='store_true')
    mode.add_argument('--validate',action='store_true')
    mode.add_argument('--frozen',metavar='SHA256')
    args=parser.parse_args()
    folder=BASE/args.split
    path=folder/('v4/frozen.json' if args.v4 else 'frozen.json')
    if args.validate:
        rows=collect(folder,args.v4,True)['rows']
        print(args.split,len(rows),'tasks verified,',sum(bool(r['expected_value']) for r in rows.values()),'values supplied')
        return
    if args.freeze:
        data=collect(folder,args.v4)
        check(not path.exists() and shutil.disk_usage(folder).free>8*2**30+32*2**20,'snapshot exists or low space')
        with path.open('x',encoding='utf8') as f:
            json.dump(data,f,ensure_ascii=False)
        print(sha(path))
        return
    data=load(path,args.frozen)
    check(data['split']==args.split,'split mismatch')
    manifest=load(folder/'manifest.json',data['manifest'])
    comparison=folder/'comparison'
    pred=load(comparison/'predictions.json',manifest['predictions'])
    adjudication=csvrows(comparison/'adjudication.csv')
    decisions={x['task_id']:x for x in adjudication}
    check(len(adjudication)==len(pred) and decisions.keys()==pred.keys()==data['rows'].keys(),'IDs')
    codes={x['code'] for x in csvrows(folder/'review/labels.csv')}
    print(json.dumps(evaluate(data,pred,decisions,codes),indent=2))


if __name__=='__main__':
    main()
