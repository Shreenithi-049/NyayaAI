"""Federated public legal search. Provider snippets never become local judgments."""
import re
from app.services.query_intelligence import research_intent, relevant, diversify, statute_title_matches, topical_evidence
from time import monotonic

from app.models.legal_document import LegalDocument, DocumentCategory
from app.repositories import document_repository as repo
from app.repositories.document_repository import searchable_source
from app.services import indian_kanoon_service as ik
from app.services.document_display_type import display_document_type
from app.services.legal_document_presentation import COURT_TYPES, STATUTORY_TYPES
from app.services.multilingual_embedding_service import multilingual_embedding_service as encoder
from app.services.query_intelligence import understand, normalize, score, merge_research, evidence_terms, words
from app.services.semantic_search_service import semantic_search_service as local
from app.services.ik_transport import allowance, free_account, SourceUnavailable

# Preserve case numbers, party names and qualifiers outside translated expressions.
TERMS = {
    "car theft": ("கார் திருட்டு", "कार चोरी", "कार की चोरी"),
    "vehicle theft": ("வாகன திருட்டு", "वाहन चोरी"),
    "deepfake": ("deep fake", "deep-fake", "डीपफेक", "டீப்ஃபேக்"),
    "land fraud": ("நில மோசடி","நிலமோசடி","nila mosadi","nilam mosadi","zameen fraud","zameen ki dhokhadhadi","जमीन धोखाधड़ी","जमीन की धोखाधड़ी"),
    "property dispute": ("சொத்து தகராறு","சொத்து பிரச்சனை","sothu prachanai","sothu thagararu","sampatti vivad","zameen ka vivad","संपत्ति विवाद"),
    "domestic violence": ("குடும்ப வன்முறை","kutumba vanmurai","kudumba vanmurai","gharelu hinsa","घरेलू हिंसा"),
    "anticipatory bail": ("முன்ஜாமீன்","முன் ஜாமீன்","mun jameen","अग्रिम जमानत","agrim jamanat"),
    "bail": ("ஜாமீன்","ஜாமின்","जमानत","ज़मानत","jamanat","zamanat","jaameen"),
    "divorce": ("விவாகரத்து","தலாக்","vivagarathu","talak","talaq","तलाक"),
    "right to information": ("தகவல் அறியும் உரிமை","सूचना का अधिकार","suchna ka adhikar"),
    "section": ("பிரிவு","धारा","dhara","pirivu"),
    "article": ("உறுப்புரை","சரத்து","अनुच्छेद","anuched","anuchhed"),
    "constitution": ("அரசியலமைப்பு","संविधान","samvidhan","arasiyalamaippu"),
    "judgments": ("தீர்ப்புகள்","தீர்ப்பு","फैसले","निर्णय","faisle","theerpu"),
}


# Consonant classes approximate unvoiced/voiced and aspirated spellings.
# Only resolve a unique sequence of multiple adjacent title words.
_SOUND = {c: code for code, group in {
    "k":"कखगघகkgq", "s":"चछशषसசஷஸs", "j":"जझஜj", "t":"टठडढतथदधடதtd",
    "p":"पफबभபpbf", "n":"नणञङंனநணஞஙn", "m":"मமm", "y":"यயy",
    "r":"रறரr", "l":"लळலளழl", "v":"वவvw", "h":"हஹh",
}.items() for c in group}


def _sounds(token):
    token = re.sub(r"([bcdgjkpst])h", r"\1", token.lower()).replace("c", "s")
    return re.sub(r"(.)\1+", r"\1", "".join(_SOUND.get(c, "") for c in token))


def title_alias(db, query):
    tokens = normalize(query).split()
    if not db or not 2 <= len(tokens) <= 6 or not all(
            re.fullmatch(r"[\u0900-\u097f\u0b80-\u0bff]+", word) for word in tokens):
        return None
    target = [_sounds(t) for t in tokens]
    if min(map(len, target)) < 2 or sum(map(len, target)) < 7:
        return None
    matches = set()
    for title, in db.query(LegalDocument.title).filter(searchable_source()).yield_per(128):
        names = re.findall("[a-z]+", normalize(title))
        sounds = [_sounds(t) for t in names]
        for i in range(len(names)-len(tokens)+1):
            if sounds[i:i+len(tokens)] == target:
                matches.add(" ".join(names[i:i+len(tokens)]))
                if len(matches) > 1:
                    return None
    return next(iter(matches), None)


def english_query(query):
    text = normalize(query)
    for phrase, aliases in TERMS.items():
        for alias in aliases:
            text = re.sub(r"(?<![\w\u0900-\u0963\u0b80-\u0be5])" + re.escape(alias) + r"(?![\w\u0900-\u0963\u0b80-\u0be5])", phrase, text)
    if re.search(r"[\u0900-\u097f\u0b80-\u0bff]", text):
        try:
            from app.services.cached_translation_service import translation_service
            result = translation_service.translate_batch([text], "en", "auto", deadline=monotonic()+40, search_query=True)[0]
            if isinstance(result, str) and result.strip() and re.findall(r"\d+", result) == re.findall(r"\d+", text):
                return result.strip()
        except (RuntimeError, ValueError, OSError, TimeoutError, IndexError):
            pass
    return text


def kind_of(item):
    court = item.get("court") or ""
    kind = display_document_type(item.get("title") or "", "judgment", court=court)
    if court.lower().endswith(" - section"):
        return "statutory_provision"
    if court.lower().endswith(" - act"):
        return "act"
    return kind


def remote_row(item):
    kind = kind_of(item)
    tid = item["doc_id"]
    return dict(item, id="ik-"+tid, external_id=tid, source="indian_kanoon", origin="live",
                source_url=item["document_url"], description=item.get("snippet"), matched_snippet=item.get("snippet"),
                category="ACT" if kind in STATUTORY_TYPES else "JUDGMENT", display_document_type=kind,
                reader_id="ik-"+tid, summary=None, decision_support=None)


def _matches(row, kind, start, end, court):
    display = row.get("display_document_type")
    if kind == "judgment" and display not in COURT_TYPES:
        return False
    if kind not in ("all","judgment") and display != kind:
        return False
    if court and normalize(court) not in normalize(row.get("court")):
        return False
    year = row.get("year")
    if not (start or end):
        return True
    return bool(re.fullmatch(r"[0-9]{4}", str(year)) and (start or 1) <= int(year) <= (end or 9999))


def sufficient(rows, plan, page, limit):
    """Require several independent strong matches, or an exact identifier."""
    if page or not rows:
        return False
    if any(r.get("match_kind") in {"citation", "case_number", "caption"}
           or (r.get("match_kind") == "title" and normalize(r.get("title")) == plan.query)
           for r in rows):
        return True
    terms = words(plan.query) - {"under", "against", "rights"}
    strong = set()
    for row in rows:
        text = words(" ".join(str(row.get(k) or "") for k in ("title", "matched_snippet", "description")))
        overlap = len(terms & text)
        sim = row.get("similarity_score") or 0
        if (row.get("match_kind") == "provision" or sim >= .72
                or (sim >= .55 and overlap >= min(2, max(1, len(terms))))):
            strong.add(row.get("external_id") or row.get("id"))
    return len(strong) >= min(5, limit)


def retrieve(db, query, *, source="all", page=0, limit=10, court="", start=None, end=None,
             kind="all", local_rows=None, accept=None, qualifiers=""):
    alias = title_alias(db, query) if local_rows is None and source != "live" else None
    q = alias or english_query(query)
    plan = understand(q, court=court, start=start or 0, end=end or 9999, decisions=kind=="judgment")
    # Keep the original constraints even when discovery rewrites the query.
    court = plan.court or court
    start = plan.start or None
    end = plan.end if plan.end != 9999 else end
    intent = research_intent(plan)
    provider = intent["provider"]
    if intent["hints"]:
        q = provider
        plan = understand(q, court=court, start=start or 0, end=end or 9999, decisions=kind=="judgment")
    warnings, saved, external = [], [], []
    provider_range, more = None, False
    if source != "live":
        try:
            if local_rows is None:
                local_rows = local.retrieve(db, (q+" "+intent["hints"]).strip(), top_k=50, court=court, start=start or 0,
                                            end=end or 9999, decisions=kind=="judgment")["results"]
            for row in local_rows:
                if _matches(row,kind,start,end,court) and relevant(intent,row) and statute_title_matches(plan, row):
                    entry = dict(row, origin="local", reader_id=row["id"])
                    legacy = re.fullmatch(r"https://(?:www\.)?indiankanoon\.org/doc/([1-9][0-9]*)/?", row.get("source") or row.get("source_url") or "")
                    if legacy:
                        entry.update(doc_id=legacy[1], external_id=legacy[1], source_url=legacy[0])
                    if accept is None or accept(entry):
                        saved.append(entry)
        except (RuntimeError, OSError, MemoryError):
            warnings.append("modelUnavailable")
    cache_hit = source == "all" and sufficient(saved, plan, page, limit)
    if source != "local" and not plan.ambiguous and not cache_hit:
        filters = [qualifiers] if qualifiers else []
        if start:
            filters.append(f"fromdate:01-01-{start}")
        if end:
            filters.append(f"todate:31-12-{end}")
        if kind == "judgment":
            filters.append("doctypes:judgments")
        if court:
            filters.append(court)
        try:
            hits = ik.search_judgments(" ".join([q,*filters]),page,report_failure=True)
        except ValueError:
            hits = []
            warnings.append("sourceUnavailable")
        except SourceUnavailable as exc:
            hits = []
            warnings.append(str(exc) or "sourceUnavailable")
        if hits:
            provider_range = str(hits[0].get("provider_range") or "")
            numbers = re.findall(r"\d+",provider_range.replace(",",""))
            more = int(numbers[1]) < int(numbers[2]) if len(numbers)==3 else len(hits)>=10
            candidates = [remote_row(h) for h in hits]
            candidates = [r for r in candidates if _matches(r,kind,start,end,court) and relevant(intent,r)
                          and statute_title_matches(plan, r) and topical_evidence(plan, r)]
            sims = [0.] * len(candidates)
            if candidates:
                try:
                    vectors = encoder.embed_batch([q] + [(r["title"]+" "+(r["description"] or ""))[:360] for r in candidates])
                    sims = vectors[1:] @ vectors[0]
                except (ValueError, RuntimeError, MemoryError, OSError):
                    warnings.append("modelUnavailable")
            for pos,(row, sim) in enumerate(zip(candidates,sims)):
                match = score(plan, row, float(sim))
                if not match:
                    if (plan.citation or plan.provisions or plan.caption or plan.number
                            or (plan.decisions and row["display_document_type"] not in COURT_TYPES)):
                        continue
                    terms = words(q) - {"against", "under"}
                    overlap = terms & words(row["title"]+" "+(row["description"] or ""))
                    if not overlap or (len(terms) >= 3 and len(overlap) < 2 and sim < .50):
                        continue
                    match = (.25 + max(0,float(sim))*.4, "provider")
                row.update(retrieval_score=match[0]+.025/(pos+1), match_kind=match[1],
                           similarity=round(float(sim)*100,2), similarity_score=float(sim))
                if accept is None or accept(row):
                    external.append(row)
    saved = merge_research(saved, [], len(saved))
    offset = page*limit
    page_local = saved[offset:offset+limit]
    if page:
        from app.services.query_intelligence import result_identity
        earlier = {result_identity(row) for row in saved[:offset]}
        external = [row for row in external if result_identity(row) not in earlier]
    results = merge_research(page_local, external, limit+len(external))
    if provider == "motor vehicle":
        results = diversify(results)
    # Link each explanation to observable words in the source, never to model confidence.
    for row in results:
        terms = words(q)
        for field in ("title", "matched_snippet", "description"):
            value = row.get(field) or ""
            overlap = sorted(terms & words(value), key=lambda term: (-len(term), term))
            if overlap:
                row["matched_terms"] = overlap[:6]
                row["matched_field"] = field
                break
    return dict(success=True, query=query, resolved_title=alias, topics=intent["topics"], cache_sufficient=cache_hit, provider_query=q, results=results, page=page,
                provider_range=provider_range, has_next=page<999 and (more or len(saved)>offset+limit),
                warnings=sorted(set(warnings)), strategy=plan.strategy, issues=list(plan.parts),
                concepts=evidence_terms(results), status="found" if results else "clarify" if plan.ambiguous
                else warnings[0] if warnings else "insufficient")


def evidence_document(db, row):
    if row.get("origin") != "live":
        return repo.get_official_by_id(db, row["id"])
    return LegalDocument(title=row["title"], case_name=row["title"], court=row["court"],
        source="indian_kanoon", external_id=row["doc_id"], year=row.get("year"), citation=row.get("citation"),
        judgment_date=row.get("date"), document_type=row.get("display_document_type"),
        document_url=row["source_url"], judgment_text=row.get("description") or "",
        category=DocumentCategory.JUDGMENT)


def full_document(tid):
    tid = repo.normalize_tid(tid)
    if not tid:
        return None
    data = ik.fetch_document_metadata(tid, report_failure=True)
    if not data or not data["judgment_text"]:
        return None
    kind = kind_of(data)
    return LegalDocument(id="ik-"+tid, title=data["title"], case_name=data["title"],
        source="indian_kanoon", external_id=tid, document_url=data["document_url"], court=data["court"],
        year=data["year"], citation=data["citation"], judgment_date=data["date"], judges=data["judges"],
        document_type=kind, judgment_text=data["judgment_text"], description=data["snippet"],
        category=DocumentCategory.ACT if kind in STATUTORY_TYPES else DocumentCategory.JUDGMENT)
