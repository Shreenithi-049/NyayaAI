"""2.7.11 development overlay. All anchors index unmodified A2.5 physical pages."""
from collections import defaultdict
from decimal import Decimal
import re
import legal_rules as base
import domains
from common import digest

VERSION = "2.7.11"
SCALE = {"thousand":1000, "lakh":100000, "crore":10000000, "million":1000000}
TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20,100,10)))
MONEY = re.compile(
    r"(?<![\w.])(?:₹|Rs\.?|INR|Rupees)[ \t]*(?:\r?\n[ \t]*)?"
    r"(?:(?P<number>(?:\d{1,3}(?:,[ \t]*\d{2})*,[ \t]*\d{3}|\d{1,3}(?:,[ \t]*\d{3})+|\d+)(?:\.\d+)?)"
    r"(?:\s+(?P<scale>thousands?|lakhs?|crores?|million))?"
    r"|(?P<words>twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)[ \t]+(?P<unit>thousand|lakh|crore))"
    r"(?:/-)?(?!\w|[.,/-]\d|/\s*\d|\s*\(\d|\s+of\s+\d{4})",re.I)


def amounts(page):
    for m in MONEY.finditer(page.text):
        if re.search(r"(?:section|article|case|appeal|no\.?)\s*$",page.text[:m.start()][-24:],re.I):
            continue
        if m[0]!=page.raw[m.start():m.end()]:
            continue
        unit=m['unit'] or m['scale']
        number=Decimal(re.sub(r'[,\s]','',m['number'])) if m['number'] else Decimal(TENS[m['words'].lower()])
        if unit:
            number*=SCALE[unit.lower().rstrip('s')]
        yield base.mention(page,'money',*m.span(),'currency_amount',currency='INR',
                           amount=format(number,'f'),scale=unit)


WORD=r"(?!(?:Sir|Saheb|His|Her|Thereafter|Justice|Court|The|And|At|Of|He|She|Ltd|Limited|Act|Advocate|Counsel|State|Union|High|Chief|Judge|Jr|Honourable)\b)[A-Z][a-z]+(?:[’'-][A-Z]?[a-z]+)*"
WORD=rf"(?:{WORD}|[A-Z]['’][A-Z][a-z]+)"
INITIAL=r"(?:[A-Z]\.[ \t]*){1,5}(?:\r?\n[ \t]*)?"
PERSON=rf"(?:{INITIAL})?{WORD}(?:[ \t]+(?:{INITIAL})?{WORD}){{0,3}}(?![\w’'-])"
HONOR=re.compile(rf"\b(?P<title>Mr\.|Ms\.|Mrs\.|Dr\.|Shri|Smt\.?|Justice|Adv\.)\s+(?P<name>{PERSON})")
WRITER=re.compile(rf"\b({PERSON})(?=\s+in\s+(?:his|her|their)\s+(?:book\b|work\b|[A-Z]))")
NARRATIVE=re.compile(rf"\b(?:partner|claimant|deceased|witness|accused|plaintiff|appellant|respondent),\s+({PERSON})(?=,\s+(?:[a-z]))")
SUFFIX=re.compile(rf"(?m)^[ \t]*({PERSON}),\s*(?:CJI|J|CJ)\.(?=\s|$)")
COUNSEL=re.compile(r",\s*(?:learned\s+)?(?:senior\s+|sr\.?\s+)?(?:advocate|counsel|adv\.)",re.I)


def persons(page):
    for m in HONOR.finditer(page.text):
        if not m['name'][0].isupper() or m[0]!=page.raw[m.start():m.end()]:
            continue
        tail=page.text[m.end():m.end()+100]
        kind='judge' if m['title']=='Justice' or re.match(r",\s*(?:J|CJ|CJI)\.",tail) else (
            'advocate' if COUNSEL.match(tail) or m['title']=='Adv.' else 'person')
        yield base.mention(page,kind,*m.span('name'),'honorific_context')
    for rx,kind in ((WRITER,'person'),(NARRATIVE,'person'),(SUFFIX,'judge')):
        for m in rx.finditer(page.text):
            if m[0]!=page.raw[m.start():m.end()]:
                continue
            if rx!=SUFFIX and not re.search(r"\s|\.",m[1]):
                continue
            yield base.mention(page,kind,*m.span(1),'role_context')


def reconcile(page,source,obj):
    meta=base.metadata(page,source,obj)
    raw=source.get('decision_date')
    found=meta['extracted']
    meta['date_trace']=dict(raw=raw, parsed=base.date_value(raw) if raw else None,
        timestamp=None,method='calendar only, no zone conversion',printed=found.get('decision_date'),
        conflict='decision_date' in meta['conflicts'])
    coram=re.search(r"(?im)^CORAM\s*:[ \t]*([^\r\n]{3,240})",page.raw[:800])
    meta['judicial_roles']=dict(source_judge=source.get('judge'),source_author=source.get('author_judge'),
        caption_bench=found.get('bench'),coram=page.ref(*coram.span(1)) if coram else None,
        membership_conflict='judges' in meta['conflicts'],author_mentions=[])
    return meta


def coords(m):
    e=m['evidence']
    return e['page'],e['start'],e['end']


def extract(pages,meta,registry):
    result={}
    for m in base.entities(pages,meta,registry):
        if m['type']=='money' or (m['type'] in ('person','advocate','judge') and m['method']=='context_regex'):
            continue
        if m['type']=='government_body' and m['method']=='caption' and re.search(r"\s+&\s+(?:Anr|Ors)\.",m['evidence']['surface']):
            continue
        if m['method']=='explicit_byline' and (m['evidence']['page']>1 or m['evidence']['start']>800):
            m['method']='unconfirmed_byline'
        result[m['id']]=m
    for pg in pages:
        for fn in (amounts,persons):
            for item in fn(pg):
                result.setdefault(item['id'],item)
    specific={coords(m) for m in result.values() if m['type'] in ('advocate','judge','party')}
    selected=[]
    for m in result.values():
        n,a,b=coords(m)
        if m['type']=='person' and (n,a,b) in specific:
            continue
        if m['method']=='role_context' and any(p==n and x<a and y==b for p,x,y in specific):
            continue
        selected.append(m)
    meta['judicial_roles']['author_mentions']=[m['id'] for m in selected if m['method'] in ('bench_author_note','explicit_byline')]
    return link_statutes(pages,selected)

# A definition must directly follow a named instrument. Do not bridge pages.
DEFINITION=re.compile(
    r"\s*(?:\(Act\s+\d+\s+of\s+\d{4}\)\s*)?\(\s*"
    r"(?:hereinafter\s+(?:referred\s+to\s+as|called)\s+)?"
    r"[\"'‘“]?(?:the\s+)?([A-Z]{2,8}|(?:[A-Z]\w+\s+)?Act)[\"'’”]?\s*\)")
GENERIC=re.compile(r"\b(?:the\s+)?(?:Amending\s+)?Act\b")
LONG=re.compile(r"\b[A-Z][a-z]+ [A-Z][a-z]+,\s+(?:[A-Za-z]+\s+){2,14}\(Amendment\)\s+Act,\s+\d{4}")
HEAD=re.compile(r"\s*[-–—:]\s*")
SECTION=re.compile(r"(?:ss?\.|sections?)\s*(\d+[a-z]?)",re.I)


def link_statutes(pages,items):
    by_page={pg.number:pg for pg in pages}
    index={x['id']:x for x in items}
    defs=defaultdict(dict)
    acts=defaultdict(list)
    for pg in pages:
        for m in LONG.finditer(pg.text):
            if m[0]!=pg.raw[m.start():m.end()]:
                continue
            item=base.mention(pg,'statute',*m.span(),'full_amendment',resolved=True,expansion=None)
            index[item['id']]=item
    for m in list(index.values()):
        if m['type']!='statute':
            continue
        n,a,b=coords(m)
        pg=by_page[n]
        acts[n].append(m)
        if not m['resolved'] or base.code(m['normalized']) in base.ABBR:
            continue
        alias=DEFINITION.match(pg.text,b)
        if alias and pg.raw[b:alias.end()]==alias[0]:
            key=base.norm(alias[1])
            if key!='act' or 'hereinafter' in alias[0]:
                defs[key].setdefault(m['normalized'],(m,pg.ref(b,alias.end())))
    for pg in pages:
        existing=acts[pg.number]
        longends={coords(x)[2] for x in existing if x['method']=='full_amendment'}
        for m in list(existing):
            if coords(m)[2] in longends and m['method']!='full_amendment':
                existing.remove(m)
                del index[m['id']]
    for key,options in defs.items():
        if any(x[0]['method']=='full_amendment' for x in options.values()):
            defs[key]={k:v for k,v in options.items() if v[0]['id'] in index}
    for pg in pages:
        existing=acts[pg.number]
        for key in defs:
            if not key.isalpha() or key=='act':
                continue
            for match in re.finditer(r'\b'+re.escape(key.upper())+r'\b',pg.text):
                m=base.mention(pg,'statute',*match.span(),'defined_alias',resolved=False,expansion=None)
                if m['id'] not in index:
                    index[m['id']]=m
                    existing.append(m)
        for match in GENERIC.finditer(pg.text):
            if match[0]!=pg.raw[match.start():match.end()] or any(coords(x)[1]<=match.end()-1<coords(x)[2] for x in existing):
                continue
            if match[0]=='Act' and not re.search(r'\bthe\s+$',pg.text[max(0,match.start()-6):match.start()],re.I):
                continue
            m=base.mention(pg,'statute',*match.span(),'generic_reference',resolved=False,expansion=None)
            index[m['id']]=m
            existing.append(m)
        for m in existing:
            key=re.sub('^the ','',m['normalized'])
            options=defs.get(key,{})
            generic=key in ('act','amending act') or key.endswith(' amending act')
            if len(options)>1:
                m.update(resolved=False,expansion=None,status='ambiguous')
            elif options:
                full,context=next(iter(options.values()))
                if coords(full)[:2]<coords(m)[:2]:
                    m.update(resolved=True,expansion=full['evidence']['surface'],definition=full['id'],
                             context=context,status='defined')
                else:
                    m.update(resolved=False,expansion=None,status='unresolved')
            elif generic:
                m.update(resolved=False,expansion=None,status='unresolved')
            m.setdefault('status','identified' if m['resolved'] else 'unresolved')
    for m in index.values():
        if m['type']!='provision':
            continue
        n,a,b=coords(m)
        pg=by_page[n]
        target=index.get(m['statute'])
        if target and (not target['resolved'] or re.search(r'\.\s+[A-Z]',pg.text[b:coords(target)[1]+1])):
            target=None
        if not target:
            for act in sorted(acts[n],key=coords):
                x=coords(act)[1]
                if b<=x<=b+60 and re.fullmatch(r'\s*(?:(?:of|under)\s+)?(?:the\s+)?',pg.text[b:x],re.I):
                    if act['resolved']:
                        target=act
                    elif act['status']=='ambiguous':
                        m['status']='ambiguous'
                    break
        section=SECTION.match(m['normalized'])
        if not target and section and not re.match(r'\s+(of|under)\b',pg.text[b:],re.I):
            # Require the very same numbered section in an instrument heading on this page.
            candidates={}
            for act in acts[n]:
                end=coords(act)[2]
                if end>=a or not act['resolved']:
                    continue
                separator=HEAD.match(pg.text,end)
                if not separator:
                    continue
                head=base.PROVISION.match(pg.text,separator.end())
                if not head or head.end()>a or not SECTION.match(head[0]):
                    continue
                if SECTION.match(head[0])[1].lower()!=section[1].lower():
                    continue
                gap=pg.text[head.end():a]
                if len(gap)>1800 or re.search(r'\n\s*\d+\.\s+',gap):
                    continue
                if any(end<coords(x)[1]<a and x['normalized']!=act['normalized']
                       and x['normalized']!='constitution of india' for x in acts[n]):
                    continue
                candidates[act['normalized']]=act,head
            if len(candidates)==1:
                target,head=next(iter(candidates.values()))
                m.update(context=pg.ref(*head.span()),method='same_section_heading')
        m.update(statute=target['id'] if target else None,resolved=bool(target),
                 status='linked' if target else m.get('status','unresolved'))
    return list(index.values())


# Structured issue and reasoning features supplement the unchanged taxonomy.
CONTEXT = {
    'environment':r'\b(?:water act|air act|pollution control|environmental compensation)\b',
    'administrative':r'\b(?:regulatory boards?|natural justice|regulatory powers?)\b',
    'civil_procedure':r'\b(?:implead\w*|necessary part(?:y|ies)|interim injunction|condone the delay|execution of (?:a |the )?decree)\b',
    'property_land':r'\b(?:tenancy|immovable property|title to|possession of|sale deed|suit property)\b',
    'securities':r'\b(?:stock exchange|equity shares|listing of shares)\b',
    'service':r'\b(?:appointment as|recruitment|qualifying marks|additional qualifications)\b',
    'criminal_procedure':r'\b(?:quash\w*|acquitt\w*|cognizance|criminal proceedings|compound the offence)\b',
    'criminal_substantive':r'\b(?:conviction|offence|penal code|section 138|s\.138)\b',
    'evidence':r'\b(?:burden of proof|standard of proof|circumstantial evidence)\b',
    'contract':r'\b(?:rescission|specific performance|agency|principal and agent|policy becomes effective)\b',
    'arbitration':r'\b(?:arbitration agreement|arbitral award)\b',
}
QUOTE=re.compile(r'“[^”]{1,4000}”|"(?:[^"]{1,2000})"')


def classify(pages,taxonomy):
    result=domains.classify(pages,taxonomy)
    first=pages[0]
    text=first.text
    heading=re.search(r'issues?\s+for\s+consideration',text,re.I)
    if not heading:
        return result
    start=heading.end()
    end=start+len(re.split(r'head\s*notes|held\s*:',text[start:start+1300],1,flags=re.I)[0])
    lead=text[start:end+1100]
    def has(expr):
        return bool(re.search(expr,lead,re.I))
    excluded=set()
    cheque=has(r'cheque|negotiable\s+instruments')
    criminal=has(r'quash|acquitt|convict|criminal|prosecution')
    if (cheque and criminal or has(r'recovery\s+of\s+possession')) and not has(r'recovery\s+of\s+(?:money|debt)|unpaid invoices'):
        excluded.add('commercial_recovery')
    if has(r'tenancy|dispossess') and not has(r'commercial\s+(?:court|lease|dispute)|trade\s*mark|arbitration'):
        excluded.add('commercial_injunction')
    scores={x['domain']:x for x in result['labels'] if x['domain'] not in excluded}
    parents={x['id']:x['parent'] for x in taxonomy['nodes']}
    for label in scores.values():
        label['score']=min(22,label['score'])
        if all(e.get('zone')=='body' for e in label['evidence']):
            label['score']-=4
    def hits(pg,expr,lo=0,hi=None):
        section=pg.text[lo:hi]
        quotes=[m.span() for m in QUOTE.finditer(section)]
        for m in re.finditer(expr.replace(' ',r'\s+'),section,re.I):
            if any(a<=m.start()<b for a,b in quotes):
                continue
            a,b=m.start()+lo,m.end()+lo
            if pg.raw[a:b]==m[0]:
                yield pg.ref(a,b)
    for key,expr in CONTEXT.items():
        if key.startswith('criminal') and not (criminal or has(r'penal code|offence')):
            continue
        main=list(hits(first,expr,start,end))
        if not main:
            continue
        body=[]
        for pg in pages[1:]:
            ref=next(hits(pg,expr),None)
            if ref:
                body.append(ref)
            if len(body)>=2:
                break
        if not body:
            continue
        score=23+min(len(main),3)+len(body)
        if key=='environment' and has('regulatory|pollution'):
            score+=4
        if key=='criminal_procedure' and re.search('quash',text[start:end],re.I):
            score+=4
        if key=='property_land' and has(r'implead|tenancy'):
            score-=5
        scores[key]=dict(domain=key,parent=parents[key],score=score,occurrences=len(main)+len(body),
                         evidence=main[:2]+body,review='pending',method='issue_and_body')
    ordered=sorted(scores.values(),key=lambda x:-x['score'])
    keep=[x for x in ordered if x['score']>=9][:4]
    uncertain=not keep or keep[0]['score']<15 or (len(keep)>1 and keep[0]['score']-keep[1]['score']<=2)
    result.update(method='contextual issue and body '+VERSION,labels=keep,
        primary=keep[0]['domain'] if keep else 'unknown',secondary=[x['domain'] for x in keep[1:]],
        incidental=sorted((set(result['incidental'])|excluded|set(scores))-{x['domain'] for x in keep}),
        confidence='uncertain' if uncertain else 'provisional')
    return result
