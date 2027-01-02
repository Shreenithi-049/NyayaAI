"""Offline, internal-only aggregate. Never dereference pilot evaluation outputs."""
from seal_incremental import *
from collections import defaultdict

OUT=BASE/'final'
PRE=DATA/'processed/a2_5/handoff.json'
OLD=DATA/'processed/a2_6/handoff.json'
DEV=DATA/'processed/a2_7_11/release/development/manifest.json'
COVER=REPORT/'A2_6_MULTI_DOMAIN_COVERAGE.csv'
PILOT=DATA/'manifests/pilot_handoff.json'


def rel(p):
    return p.relative_to(ROOT).as_posix()


def distinct(rows):
    for name in ('document_id','source_id','pdf_sha256','text_sha256','source_url'):
        values={r[name] for r in rows}
        check(len(values)==len(rows) and all(values),'duplicate or missing '+name)


def pilot_rows(pilot):
    source=read(PRE)['documents']
    baseline=read(OLD)['documents']
    dev=read(DEV)['documents']
    check(len(dev)==70 and set(dev)<=set(source)==set(baseline),'pilot manifests')
    totals=Counter()
    rows=[]
    for r in pilot['documents']:
        k=r['document_id']
        p=source[k]
        check(r['source_id']==p['source_id'] and r['pdf_sha256']==p['pdf_sha256']
              and p['output_sha256']==baseline[k]['input_sha256'],'pilot provenance')
        m=p['metrics']
        totals.update({key:v for key,v in m.items() if type(v)==int})
        totals.update(review=int(bool(p['technical_review'])),warnings=int(bool(p['warnings'])),ocr=len(p['ocr_review']))
        good=(p['status']=='processed' and r['readable'] and r['characters']>=300 and
              r['pages']==m['physical_pages']==m['extracted_pages'] and m['mapped']==m['paragraphs']
              and m['mapped_lines']==m['eligible_lines'] and m['retention']>=.95 and
              not any(m[x] for x in ('blank_pages','failed_pages','sparse_pages')) and
              not p['technical_review'] and not p['ocr_review'])
        totals['proxy']+=int(good)
        row={x:r[x] for x in ('document_id','source_id','year','source_url','acquired_at','metadata_sha256',
                              'pdf','pdf_sha256','text_sha256','pages')}
        row.update(batch=0,court='Supreme Court of India',language='English',selection='pilot',
                   status='PILOT_RECORD_CHECK_PASS' if good else 'PILOT_RECHECK',reason='equivalence pending',
                   processed=rel(PRE.parent/p['output']),processed_sha256=p['output_sha256'],
                   enriched=rel(OLD.parent/baseline[k]['output']),enriched_sha256=baseline[k]['sha256'],
                   version='2.6.1',primary='aggregate_only',secondary='aggregate_only',confidence='aggregate_only',
                   conflicts='aggregate_only',warnings='|'.join(p['warnings']),sensitivity='review_pending',
                   rights='S01 CC BY 4.0 conditional; publication review pending',
                   legal_review='LEGAL_REVIEW_PENDING',production_eligible=False,
                   technical_review='|'.join(map(str,p['technical_review'])),corrected='',corrected_sha256='',corrected_version='')
        if k in dev:
            check(dev[k]['baseline_sha256']==row['enriched_sha256'],'development ancestry')
            row.update(corrected=rel(DEV.parent/dev[k]['output']),corrected_sha256=dev[k]['sha256'],corrected_version='2.7.11')
        rows.append(row)
    return rows,totals


def expansion(n):
    rows=[]
    registry=defaultdict(set)
    mentions=[]
    statutes=Counter()
    unresolved=Counter()
    totals=Counter()
    for i in range(1,n+1):
        base=first.WORK if i==1 else folder(i)
        for src in csvrows(REPORT/('A2_8_BATCH_%02d_DOCUMENT_INVENTORY.csv'%i)):
            if src['status']!=ADMIT:continue
            k=src['document_id']
            row=dict(src)
            if i==1:
                row.update(batch=1,processed=rel(base/'processed'/(k+'.json')),enriched=rel(base/'enriched'/(k+'.json')),
                    version='2.7.11',rights=src['licence'],sensitivity=src['sensitivity_review'],legal_review=src['legal_status'])
                for key in ('licence','rank','bytes','sensitivity_review','rights_status','legal_status'):row.pop(key)
            obj=load(ROOT/row['processed'],row['processed_sha256'])
            d=load(ROOT/row['enriched'],row['enriched_sha256'])
            check(d['document_id']==k and d['version']==row['version']=='2.7.11' and
                  row['primary']==d['domains']['primary'] and row['pdf_sha256']==obj['source_pdf_sha256']
                  and str(row['production_eligible']).lower()=='false','inventory mismatch')
            row.update(technical_review='|'.join(map(str,obj['technical_review'])),corrected='',corrected_sha256='',corrected_version='')
            rows.append(row)
            tally(totals,obj,d)
            for field in ('neutral_citation','reported_citation'):
                v=d['metadata']['extracted'].get(field)
                if v and v['value']:registry[v['value']].add(k)
            for m in d['mentions']:
                if m['type']=='citation' and m['role']!='current':
                    mentions.append((k,m['id'],m['normalized']))
                if m['type']=='statute':
                    key=m.get('expansion') or m['normalized']
                    (statutes if m['resolved'] else unresolved)[key]+=1
    return rows,totals,registry,mentions,statutes,unresolved


def resolve(registry,mentions,member):
    result=[]
    counts=Counter()
    for k,mid,key in mentions:
        ids=registry.get(key,set())
        status='unresolved' if not ids else 'ambiguous' if len(ids)>1 else 'self' if k in ids else 'exact'
        target=next(iter(ids)) if status=='exact' else ''
        counts[status]+=1
        if target and member[target]!=member[k]:counts['cross']+=1
        result.append(dict(document_id=k,mention=mid,key=key,status=status,target=target))
    return result,counts


def coverage(rows,extra):
    years=[]
    for y in sorted({int(r['year']) for r in rows}):
        parts=Counter(int(r['batch']) for r in rows if int(r['year'])==y)
        years.append(dict(year=y,pilot=parts[0],**{'batch_%02d'%i:parts[i] for i in range(1,6)},total=sum(parts.values())))
    primary=Counter(r['primary'] for r in extra)
    secondary=Counter(d for r in extra for d in r['secondary'].split('|') if d)
    uncertain=Counter(r['primary'] for r in extra if r['confidence']=='uncertain')
    domains=[]
    for r in csvrows(COVER):
        k=r['domain']
        p,s=int(r['primary']),int(r['secondary'])
        domains.append(dict(domain=k,pilot_261_primary=p,pilot_261_secondary=s,
            expansion_2711_primary=primary[k],expansion_2711_secondary=secondary[k],
            primary=p+primary[k],secondary=s+secondary[k],
            uncertain_primary=int(r['uncertain_primary'])+uncertain[k]))
    check(len(domains)==33 and sum(x['primary'] for x in domains)==len(rows)
          and sum(x['expansion_2711_secondary'] for x in domains)==sum(secondary.values()),'taxonomy')
    return years,domains


def audit_collection(pilot,rows,n):
    prev=prior(n+1,pilot)
    check(set(prev['docs'])=={r['document_id'] for r in rows},'membership')
    links,stats=dedup.compare(prev['profiles'])
    kinds=Counter(x['kind'] for k,v in links.items() for x in v if k<x['target'])
    check(set(kinds)<={'different_dates_or_orders','related_case'},'review duplicate pair')
    stats.update(kinds=kinds)
    raw=list(pilot['documents'])
    entries=[]
    for i in range(1,n+1):
        path=first.WORK if i==1 else folder(i)
        ledger=read(path/'ledger.json')
        rec=ledger['records']
        raw.extend(r for r in rec.values() if r.get('pdf_sha256'))
        if i==1:
            a=read(H)['acquisition']
            entry=dict(batch=1,attempts=a['attempts'],acquired=a['downloads'],extracted=a['downloads'],
                       admitted=a['admitted'],failed_attempts=a['failed'],received=a['transferred_pdf_bytes'],
                       charged=a['charged_bytes'],timing=list(read(H)['timing_seconds'][k] for k in
                       ('acquisition_including_processing','processing','enrichment')))
        else:
            h=read(path/'handoff.json')
            entry={k:h[k] for k in ('batch','attempts','acquired','admitted','extracted','failed_attempts','received','charged','timing')}
            check(gate(h['admitted'],h['acquired'],h['extracted'],TARGETS[i]),'admission')
            check(len(ledger['events'])==h['attempts'] and ledger['charged']==h['charged'],'ledger')
        entry.update(exclusions=dict(Counter(r.get('reason',r['status']) for r in rec.values() if r['status']!=ADMIT)),
                     quarantine=sum(r['status']=='QUARANTINED' for r in rec.values()),
                     failed=sum(r['status']=='FAILED' for r in rec.values()))
        entries.append(entry)
    check(prev['attempts']<=1100 and prev['charged']<=BUDGET,'budget')
    for f in ('pdf_sha256','text_sha256'):
        vals=[a[f] for a in raw if a.get(f)]
        stats[f]=dict(available=len(vals),distinct=len(set(vals)))
    return entries,stats


def regress():
    import subprocess,sys
    cmd=[sys.executable,'-B','-m','unittest','discover','-s','evaluation/corpus','-p','test_*.py']
    result=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
    log=result.stdout+result.stderr
    print(log[-1200:],flush=True)
    check(result.returncode==0 and re.search(r'Ran 135 tests',log) and re.search(r'^OK\s*$',log,re.M),'suite')
    return re.search(r'Ran 135 tests in [\d.]+s',log)[0]


def files_under(path):
    return sum(p.stat().st_size for p in path.rglob('*') if p.is_file())


def emit_stats(t):
    return (f"{t['physical_pages']:,} pages, {t['raw_chars']:,} raw and {t['clean_chars']:,} clean characters "
            f"({100*t['clean_chars']/t['raw_chars']:.2f}% retained). {t['mapped_lines']:,}/{t['eligible_lines']:,} eligible lines "
            f"and {t['mapped']:,}/{t['paragraphs']:,} units mapped, including headers. "
            f"{t['uncertain']:,} boundaries uncertain. Use physical pages and offsets.")


def summary(n):
    pilot=verify()
    guard(32*MIB)
    p,t=pilot_rows(pilot)
    extra,u,g,m,s,w=expansion(n)
    rows=p+extra
    distinct(rows)
    metadata_index={x['document_id']:x['metadata'] for x in read(DATA/'manifests/next/candidates.json')['candidates']}
    for i in range(1,n+1):
        items=first.selected() if i==1 else read(folder(i)/'candidates.json')['items']
        for k in {x['document_id'] for x in extra if int(x['batch'])==i}:
            metadata_index[k]=normalize(items[k]['original'])
    seen={}
    for row in rows:
        k=row['document_id']
        source=metadata_index[k]
        dt=source.get('decision_date') or ''
        row['decision_year']=dt[:4] if re.fullmatch(r'\d{4}-\d\d-\d\d',dt) else 'unresolved'
        row['source_year_matches']=str(row['year'])==row['decision_year']
        # Keep hashed metadata keys in the internal join index.
        sig=sorted(digest(json.dumps(key)) for key in keys(source))
        if int(row['batch'])>1:
            check(not set(sig).intersection(seen),'cross-batch identity key collision')
        row['identity_keys_sha256']='|'.join(sig)
        seen.update(dict.fromkeys(sig,k))
    check(len(rows)==240+sum(TARGETS[i] for i in range(2,n+1))<=1000,'size')
    batches,stats=audit_collection(pilot,rows,n)
    years,domains=coverage(rows,extra)
    links,c=resolve(g,m,{r['document_id']:int(r['batch']) for r in extra})
    check(len(links)==u['citation']-u['citation_current'],'citation coverage')
    print(batches,stats,years,u,c,flush=True)
    return rows,extra,t,u,g,s,w,batches,stats,years,domains,links,c


def close():
    rows,extra,t,u,g,s,w,batches,stats,years,domains,links,c=summary(5)
    test=regress()
    verify()
    guard(32*MIB)
    OUT.mkdir(exist_ok=True)
    files=[PILOT,PRE,OLD,DEV,H,COVER,DATA/'manifests/sources.json',DATA/'manifests/next/sources.json',DATA/'manifests/next/candidates.json',
           REPORT/'A2_2_LICENCE_AND_USAGE_MATRIX.csv',DATA/'validation/a2_7_13/handoff.json',
           BASE/'protected.json',HERE/'taxonomy.json']
    files.extend((BASE/'metadata').iterdir())
    files.extend(REPORT.glob('A2_6_*REPORT.md'))
    files.extend(HERE/f for f in ['incremental.py','seal_incremental.py','consolidate.py','test_incremental.py'])
    for i in TARGETS:
        files.extend([folder(i)/'handoff.json',folder(i)/'seal.sha256'])
        files.extend(REPORT.glob('A2_8_BATCH_%02d_*'%i))
    for src,_ in metadata():
        if src['year']>=2023:files.append(DATA/f"metadata/parquet/year={src['year']}/metadata.parquet")
    def table(name,data):
        f=REPORT/('A2_8_'+name+'.csv')
        csvfile(f,data)
        check(len(csvrows(f))==len(data),'CSV count')
        files.append(f)
    def report(name,title,body):
        f=REPORT/('A2_8_'+name+'.md' if name!='handoff' else 'A2_9_HANDOFF_INSTRUCTIONS.md')
        publish(f,'# '+title+'\n\n'+body.strip()+'\n')
        files.append(f)
    table('CONSOLIDATED_CORPUS_INVENTORY',rows)
    table('FINAL_YEAR_COVERAGE',years)
    table('FINAL_DOMAIN_COVERAGE',domains)
    for filename,payload in [('citations.json',{k:sorted(v) for k,v in g.items()}),
                             ('statutes.json',dict(identified=s,unresolved=w))]:
        f=OUT/filename
        publish(f,json.dumps(payload,ensure_ascii=False,sort_keys=True,indent=1))
        files.append(f)
    csvfile(OUT/'citation_links.csv',links)
    files.append(OUT/'citation_links.csv')
    refs=len(set().union(*g.values()))
    amb=sum(len(ids)>1 for ids in g.values())
    sensitive=sum(bool(r['sensitivity']) for r in extra)
    flags=Counter(flag for r in extra for flag in r['technical_review'].split('|') if flag)
    year_checks=sum(r['source_year_matches'] for r in rows)
    named=[r for r in domains if r['domain'] not in ('unknown','other')]
    missing=[r['domain'] for r in named if not r['primary']]
    unknown=next(x['primary'] for x in domains if x['domain']=='unknown')
    uncertain=sum(x['uncertain_primary'] for x in domains)
    deficits={name:target-sum(r['primary'] for r in domains if r['domain'] in labels.split() and r['domain']!='unknown')
              for name,(target,labels) in GROUPS.items()}
    gaps=', '.join(f'{k} {v}' for k,v in deficits.items() if v>0)
    ytext=', '.join(f"{r['year']} ({r['total']})" for r in years)
    pass2=batches[1:]
    attempts,received,charged=[sum(b[k] for b in pass2) for k in ('attempts','received','charged')]
    acquired=140+sum(b['acquired'] for b in batches)
    q=sum(b['quarantine'] for b in batches)
    bystage=[sum(b['timing'][j] for b in pass2) for j in range(3)]
    ac,proc,en=bystage
    lines=['|Batch|Attempts|PDFs|Digital|Admitted|Quarantine|Failed files|Failed attempts|Received bytes|Acquisition s|Enrichment s|',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for b in batches:
        lines.append('|'+ '|'.join(str(b[k]) for k in ('batch','attempts','acquired','extracted','admitted','quarantine','failed','failed_attempts','received'))+f"|{b['timing'][0]:.1f}|{b['timing'][2]:.1f}|")
    report('FINAL_EXPANSION_REPORT','A2.8 expansion',f"""The 140 original judgments and {len(extra)} technical admissions give {len(rows)} provisional judgments. {acquired} PDFs acquired overall, {stats['pdf_sha256']['distinct']} distinct files including {q} quarantines. All provisional records are English Supreme Court of India judgments. Source years {ytext}.

"""+'\n'.join(lines)+f"""

Pass 2 used {attempts}/1,100 attempts, {received:,} measured bytes and {charged:,}/786,432,000 charged bytes. Two workers, 20 MiB individual reservation and two retries maximum. Each dry run sampled object headers by year and checked available space. The per-batch inventories retain all outcomes.

S01 via Dattam Labs and eCourts. Reused 2023–25 partitions and added 2019 and 2022. Descriptions were absent through 2023 in these partitions, then available for 162/782 and 907/1,075 rows. Seeds 20270103–20270106. Actual cumulative primary counts informed deficits at each step. Every fifth rank reserved for exploration, with additional fallback when cues ran out. See each candidates.json for indicators, exclusions and source hashes.

Of 31 named categories plus other and unknown, {len(named)-len(missing)} have primary coverage and {sum(bool(r['primary']+r['secondary']) for r in named)} appear in either role. Missing primary labels {', '.join(missing) or 'none'}. {uncertain} uncertain primary results including {unknown} unknown. Remaining group shortfalls against sampling goals include {gaps}. Use the version-specific columns in A2_8_FINAL_DOMAIN_COVERAGE.csv. These counts reflect selection and provisional classifiers.""")
    report('CONSOLIDATED_QUALITY_REPORT','A2.8 quality by cohort',f"""## Original 140

{emit_stats(t)} {t['warnings']} warning documents, {t['review']} technical flags and {t['ocr']} OCR referrals. {t['proxy']} meet recorded proxy checks for readable text of at least 300 characters, consistent source and PDF identity, complete pages and mapping, at least 95% retention and no page or technical flags. Full equivalence remains unconfirmed for all 140. Historical checks lack a uniform repeat of publication, opening identity and current evidence gates.

Original 2.6.1 aggregate reports give 41,083 mentions, 2,444 money mentions, 24,540 relationship candidates, 1,780/2,380 populated slots and 36 conflicts across 34 documents. Of 6,204 instrument mentions, 825 remain unresolved. Of 10,432 provisions, 2,872 link and 7,560 remain open. Formal citations comprise 280 current, 27 local and 4,431 unresolved, plus 2,686 separate name mentions. The 70 development corrections remain linked as alternates and excluded from aggregates. Pilot predictions are suppressed in the inventory.

## Expansion 2.7.11

{emit_stats(u)} {u['warning_docs']} warning documents, {u['technical_review']} flagged for technical review ({dict(flags)}, possibly overlapping), {u['ocr']} OCR referrals and {sensitive} sensitivity flags. Publication checks pending for all 1,000. The metadata decision year agrees with the partition year on {year_checks}/1,000 records. Printed date conflicts remain open.

- {u['mentions']:,} entity mentions including {u['money']:,} monetary mentions. {u['relationships']:,} relationship candidates.
- {u['statute']+u['provision']:,} statutory references. {u['statute_True']:,} identified and {u['statute_False']:,} open instrument mentions. {u['provision_True']:,} linked and {u['provision_False']:,} unlinked provisions.
- {u['citation']+u['precedent']:,} judicial mentions including {u['precedent']:,} names. Formal citations include {u['citation_current']:,} current, {u['citation_local']:,} local and {u['citation_unresolved']:,} unresolved in sealed outputs.
- {u['populated']:,}/{u['fields']:,} normalized fields ({100*u['populated']/u['fields']:.2f}%). {u['conflicts']} conflicts across {u['conflict_docs']} records. Preserve conflicting dates and distinguish bench, source judge and authorship.
- All admitted records passed offset and structural endpoint validation. Independent correctness remains unmeasured.""")


    report('CROSS_BATCH_DEDUPLICATION_REPORT','Identity checks',f"""All 1,000 provisional IDs, source keys, URLs, PDF hashes and whitespace-normalized text hashes are distinct. Across acquired files including quarantines, {stats['text_sha256']['distinct']} distinct text hashes from {stats['text_sha256']['available']} records. See the consolidated inventory for the membership and checksum registry.

Metadata matching used neutral and case identifiers, CNR with date and normalized title with date. Expansion-only comparison used caption, docket, court, dates and bottom-128 five-token sketches. Final blocked comparison examined {stats['compared_pairs']:,} pairs with {stats['oversized_blocks']} oversized blocks skipped. Pair flags {dict(stats['kinds']) or 'none'}. No confirmed duplicate admitted. Related or different orders remain separate. Quarantine reasons by batch are recorded in the handoff.

Pilot comparison used authorized identities and hashes only. Protected payloads were excluded from similarity checks. Unobserved near matches and legacy overlap remain possible. No merges or deletions.""")
    report('CITATION_REGISTRY_REPORT','Expansion citation registry',f"""The separate final/citations.json index contains {len(g):,} extracted neutral or reported keys across {refs}/{len(extra)} expansion documents. {amb} keys have multiple owners. Pilot identity records remain in the inventory only.

Of {len(links):,} non-current formal occurrences in final/citation_links.csv, {c['exact']:,} match a single other document by exact normalized key, including {c['cross']:,} across batches. {c['unresolved']:,} have no target, {c['ambiguous']} hit ambiguous keys and {c['self']} point back to source. All three groups remain unlinked. The derived counts include local matches. Do not add them to sealed counts. Names alone supply no targets. No legal treatment inferred. Rejoin by document and mention ID for source-page evidence.""")
    report('REGRESSION_TEST_REPORT','Offline verification',f"""Passed. {test}. Original 120 plus 15 Pass 2 tests covering limits, isolation, resume, failed gates, identities, manifest drift, lock and derived links.

`backend_fastapi/venv/Scripts/python.exe -B -m unittest discover -s evaluation/corpus -p "test_*.py"`

Batch 01 offline audit passed. Rechecked A2.7 handoff {first.PIN}, Batch 01 {PIN1}, their pinned artifacts and algorithm lock {first.LOCK}. Pilot checks rely on authorized handoff hashes. No protected evaluation payloads reopened.

Unchanged against pre-run fingerprints for the B0 checksum manifest, Phase I backup database and production database (SHA-256), application directories and model inventory (paths, lengths and modification times). These are scoped preservation checks, not a rehash of entire backup trees.""")
    report('REMAINING_LIMITATIONS','Review priorities',f"""1. Professional legal acceptance, independent evaluation and production eligibility all remain zero. A2(II) review is pending. All 1,000 require item-level rights, publication and privacy review, especially {sensitive} flagged expansion records. Pilot sensitivity is unassessed here.
2. Review {q} quarantines separately, {u['technical_review']} expansion technical flags and three pilot exceptions. Investigate conflicts and ambiguous provisions at source offsets. No OCR performed.
3. Sampling favours English Supreme Court decisions and recent descriptions. Group deficits include {gaps}. No inference about national prevalence, retrieval performance or extraction accuracy.
4. Pilot labels use historical aggregates. The corrected development release is linked separately. Restricted comparisons, unresolved citations, uncertain boundaries and noncanonical statute titles limit downstream use.""")
    labels=Counter()
    for key,count in s.items():
        labels[re.sub(r'[, ]+',' ',key.casefold()).strip()]+=count
    top='\n'.join(f'|{key}|{count}|' for key,count in labels.most_common(15))
    report('handoff','A2.9 input instructions only',f"""Verify evaluation/corpus/data/expansion/pass_02/final/handoff.json against seal.sha256 and the supplied digest. Use A2_8_CONSOLIDATED_CORPUS_INVENTORY.csv to locate authorized expansion records and mention evidence. Keep pilot inputs restricted to permitted identity records and aggregates. Preserve frozen evaluation partitions.

S01 Dattam Labs via eCourts, [AWS registry]({read(H)['source']['registry']}), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Retain source URL, timestamp, attribution and notice of extraction and normalization. Review the licence matrix and individual restrictions before reuse.

Expansion 2.7.11 has {u['statute']:,} instrument mentions ({u['statute_False']:,} open) and {u['provision']:,} provisions ({u['provision_False']:,} unlinked). final/statutes.json preserves candidate labels and unresolved frequencies. Top identified labels below fold case, commas and spacing. These are mention counts. Verify generic titles, aliases, jurisdictions and years before assigning authorities.

|Candidate label|Mentions|
|---|---:|
{top}

Pilot 2.6.1 separately has 6,204 instrument mentions (825 open) and 10,432 provisions (7,560 unlinked). Keep IPC and BNS, CrPC and BNSS, Evidence Act and BSA separate. Verify commencement, amendments, savings and applicable historical text against authorized sources in a later stage. Local proximity links cannot establish the applicable version. See A2_8_FINAL_STORAGE_REPORT.md before allocating space. No statutory acquisition authorized here.""")
    report('FINAL_CLOSURE','A2.8 technical closure',f"""CLOSED_TECHNICAL_ONLY. The provisional target of 1,000 unique records is met. 860 expansion admissions, 140 preserved pilot records, {t['proxy']} of those passing the comparable record checks. Full current-gate equivalence of pilot items remains pending. All four Pass 2 seals passed. {q} quarantines outside inventory. Zero professional approvals and zero production eligibility.

Verify with `backend_fastapi/venv/Scripts/python.exe -B evaluation/corpus/consolidate.py`. A2.9 inputs prepared only. Independent evaluation and professional review deferred to A2(II).""")


    stages={k:sum(files_under(folder(i)/k) for i in TARGETS) for k in
            ('raw','processed','enriched','validation','logs','registry','quarantine')}
    stages.update(metadata=files_under(BASE/'metadata'),derived=files_under(OUT))
    stages['manifests_ledgers_and_other']=size()-sum(stages.values())
    free=shutil.disk_usage(BASE).free
    external=sum(f.stat().st_size for f in files if f.parent==HERE or
                 (f.parent==REPORT and f.name.startswith(('A2_8_','A2_9_'))))
    used=size()+external
    check(used+MIB<LIMIT and free>8*1024*MIB+MIB,'final storage')
    details='\n'.join(f'|{stage}|{count:,}|{count/MIB:.2f}|' for stage,count in stages.items())
    report('FINAL_STORAGE_REPORT','Pass 2 storage and timing',f"""Pre-seal snapshot in logical bytes. Pass 2 data {size()/MIB:.2f} MiB plus {external/MIB:.2f} MiB of reports and utilities. Combined {used/MIB:.2f} MiB against 1,024 MiB, with under 1 MiB left to write for this report and final seal. Batch 01 and pilot storage excluded. {free/1024/MIB:.3f} GiB free against 8 GiB reserve. Initial projection 760 MiB plus 48 MiB buffer. Actual marginal cost {used/MIB/760:.3f} MiB per admission. Temporary writes included in workspace guards. Peak temporary usage was not sampled continuously. Raw storage includes retained quarantines.

|Stage|Bytes|MiB|
|---|---:|---:|
{details}

Pass 2 PDF acquisitions including processing {ac:.2f} s, of which technical processing {proc:.2f} s. Enrichment {en:.2f} s. Summed non-overlapping measured stages {ac+en:.2f} s, excluding preflights, audits, reporting and idle time. Batch 01 separately measured 108.00 s including processing plus 49.83 s enrichment.""")
    manifest=dict(stage='A2.8',status='CLOSED_TECHNICAL_ONLY',created=now(),provisional=len(rows),
        acquired=acquired,technical_admissions=len(extra),pilot_proxy=t['proxy'],pilot_equivalence='unconfirmed',
        professional_acceptance=0,production_eligible=0,source=read(H)['source'],batches=batches,
        pilot_processing=t,expansion_2711=u,algorithm_lock=first.LOCK,tests=test,
        storage=dict(preseal_bytes=used,free=free,stages=stages),duplicates=stats,
        registry=dict(keys=len(g),documents=refs,ambiguous_keys=amb,links=c),
        pass2=dict(attempts=attempts,charged=charged,received=received),
        references={rel(f):file_hash(f) for f in files})
    verify()
    guard()
    put(OUT/'handoff.json',manifest)
    publish(OUT/'seal.sha256',file_hash(OUT/'handoff.json'))
    verify_final()


def verify_final():
    h=load(OUT/'handoff.json',(OUT/'seal.sha256').read_text().strip())
    for name,sha in h['references'].items():
        check(file_hash(ROOT/name)==sha,name)
    prev=prior(6,verify())
    records=csvrows(REPORT/'A2_8_CONSOLIDATED_CORPUS_INVENTORY.csv')
    distinct(records)
    check(len(records)==1000 and {r['document_id'] for r in records}==set(prev['docs'])
          and all(r['production_eligible']=='False' for r in records),'final membership')
    guard()
    print('Verified',file_hash(OUT/'handoff.json'),len(h['references']),size(),shutil.disk_usage(DATA).free)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--close',action='store_true')
    args=parser.parse_args()
    if args.close and not (OUT/'seal.sha256').exists():
        with first.exclusive(BASE/'pass2'):
            close()
    else:
        verify_final()
