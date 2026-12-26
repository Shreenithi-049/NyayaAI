"""Bounded C5 discovery. Provider pages and user-bound continuations are separate."""
from collections import OrderedDict
from dataclasses import dataclass, field
from secrets import token_urlsafe
from threading import Lock
from time import monotonic
import re

from app.services.chat_model_service import ChatModelUnavailable
from app.services.query_intelligence import normalize, understand, words


class TimedCache:
    def __init__(self, capacity, ttl):
        self.entries = OrderedDict()
        self.capacity, self.ttl = capacity, ttl
        self.lock = Lock()

    def __len__(self):
        return len(self.entries)

    def get(self, key):
        with self.lock:
            item = self.entries.get(key)
            if item and item[0] > monotonic():
                return item[1]
            self.entries.pop(key, None)

    def __setitem__(self, key, value):
        with self.lock:
            self.entries[key] = (monotonic() + self.ttl, value)
            self.entries.move_to_end(key)
            while len(self.entries) > self.capacity:
                self.entries.popitem(last=False)


@dataclass
class Scan:
    query: str
    token: str = field(default_factory=lambda: token_urlsafe(24))
    previous: str = ""
    translated: str = ""
    depth: int = 0
    attempts: int = 0
    retrieved: int = 0
    page: int = 1
    total: int | None = None
    more: bool | None = None
    seen: set = field(default_factory=set)
    names: set = field(default_factory=set)
    profiles: dict = field(default_factory=dict)
    appearances: list = field(default_factory=list)
    related: list = field(default_factory=list)
    warning: str = ""
    budget: bool = False
    stopped: bool = False

    def count(self):
        return len(self.profiles) + len(self.appearances)


def setting(settings, key, default):
    value = getattr(settings, "ECOURTS_" + key, default)
    return value if type(value) is int else default


def intent(issue):
    text = re.sub(r"\b(?:lawyers?|advocates?|attorneys?)\b", " ", issue, flags=re.I)
    text = " ".join(text.split())
    # Generic retrieval instructions alone do not describe a practice area.
    generic = {"landmark", "important", "recent", "famous", "best", "top", "latest",
               "show", "search", "find", "near", "please", "want", "need", "looking",
               "good", "all", "list", "any", "leading", "india", "indian", "judgement",
               "judgements", "rulings", "ruling", "precedents", "precedent"}
    if not words(text) - generic:
        return ""
    return text


class Discovery:
    def __init__(self, service):
        self.service = service
        self.scans = TimedCache(64, 600)
        self.pages = TimedCache(192, 180)
        self.locks = [Lock() for _ in range(32)]
        self.page_locks = [Lock() for _ in range(32)]

    def _page(self, settings, params):
        key = tuple(sorted(self.service._query_params(params).items()))
        with self.page_locks[hash(key) % len(self.page_locks)]:
            cached = self.pages.get(key)
            if cached is None:
                cached = self.service._request_page(settings, params)
                self.pages[key] = cached
            return cached

    def search(self, request, settings, translate, error):
        params = self.service._normalize_params(request)
        phrase = " ".join(dict.fromkeys(filter(None, (params["legal_issue"],params["practice_area"]))))
        issue = intent(phrase or params["case_type"])
        name = self.service._normalize_name(params["advocate_name"])
        if not name and (not issue or understand(issue).ambiguous):
            return dict(status="clarify", results=[], total=0, checkedCases=0, hasMore=False)
        if not settings.ECOURTS_API_TOKEN.strip():
            raise error("sourceUnavailable")
        params["legal_issue"] = issue
        requested_page = params.pop("page")
        size = params.pop("page_size")
        cursor = request.get("continuation", "")
        key = (request.get("owner"), tuple(sorted(params.items())))
        with self.locks[hash(key) % len(self.locks)]:
            scan = self.scans.get(key)
            if cursor and (not scan or cursor not in (scan.token, scan.previous)):
                return dict(status="expired", results=[], total=0, hasMore=False)
            if scan is None:
                scan = Scan(issue)
                if re.search(r"[\u0900-\u097f\u0b80-\u0bff]", issue):
                    from app.services.hybrid_search import english_query
                    pivot = english_query(issue)
                    if pivot.isascii() and pivot.strip():
                        clean = intent(pivot)
                        if not clean and not name:
                            return dict(status="clarify", results=[], total=0, hasMore=False)
                        scan.query = scan.translated = clean
                self.scans[key] = scan
            elif not cursor or cursor == scan.previous:
                return self._result(scan, params, requested_page, size)
            scan.previous, scan.token = scan.token, token_urlsafe(24)
            page_size = setting(settings, "PAGE_SIZE", self.service.max_page_size)
            budget = setting(settings, "PAGES_PER_SEARCH", self.service.max_aggregation_pages)
            cap = setting(settings, "SESSION_PAGES", 40)
            def list_size():
                return len(scan.profiles) + len({a["name"].strip().lower() for a in scan.appearances})

            target = list_size() + setting(settings, "ADVOCATE_TARGET", 10)
            scan.warning = ""
            scan.budget = False
            began = monotonic()
            for _ in range(budget):
                if scan.stopped or scan.more is False or list_size() >= target:
                    break
                if scan.attempts >= cap or monotonic() - began > 65:
                    break
                query = dict(params, page=scan.page, page_size=page_size, legal_issue=scan.query)
                scan.attempts += 1
                try:
                    records, total, more, _ = self._page(settings, query)
                    # Rank only cases not already consumed by this search.
                    unique = {}
                    for record in records:
                        cnr = str(record.get("cnr") or record.get("cnrNumber") or "").strip().upper()
                        if cnr and cnr not in scan.seen:
                            unique.setdefault(cnr, record)
                    related = []
                    profiles = self.service.aggregate_advocates(list(unique.values()), query, related)
                except error as exc:
                    scan.warning = str(exc) if str(exc) in ("credits", "rateLimited") else "sourceUnavailable"
                    if scan.warning == "credits":
                        scan.stopped = True
                    break
                except (RuntimeError, ValueError, OSError):
                    scan.warning = "modelUnavailable"
                    break
                scan.depth += 1
                scan.retrieved += len(records)
                scan.total, scan.more = total, more
                scan.seen.update(unique)
                self._merge(scan, unique, profiles, related)
                if not records and scan.page == 1 and not scan.translated and issue:
                    try:
                        pivot = translate(issue, params["locale"])
                    except ChatModelUnavailable:
                        pivot = ""
                    if pivot and normalize(pivot) != normalize(issue):
                        scan.translated = scan.query = pivot
                        scan.more, scan.total = None, None
                        continue
                scan.page += 1
                if not records and more is not False:
                    scan.warning = "noProgress"
                    scan.stopped = True
                    break
            if scan.attempts >= cap and scan.more is not False:
                scan.stopped = True
            scan.budget = scan.more is not False and not scan.warning and (
                scan.stopped or list_size() < target)
            self.scans[key] = scan
            return self._result(scan, params, requested_page, size)

    def _merge(self, scan, unique, profiles, related):
        for record in unique.values():
            scan.names.update(self.service.extract_advocates(record))
        for item in profiles:
            previous = scan.profiles.get(item["id"])
            if previous:
                cases = previous["cases"] + item["cases"]
                item["cases"] = sorted(cases, key=lambda c: -c["matchScore"])
                item["relatedCaseCount"] = len(cases)
                for field_name in ("locations", "courts"):
                    item[field_name] = sorted(set(previous[field_name] + item[field_name]))
                item["courtActivity"] = {k: n + previous["courtActivity"][k]
                                         for k,n in item["courtActivity"].items()}
            scan.profiles[item["id"]] = item
            self.service._lawyer_cache[item["id"]] = item
        for case in related:
            scan.related.append(case)
            for name in case["advocates"]:
                scan.appearances.append(dict(case, name=name, verification="court_record",
                                             verified=False, contactVerified=False))

    def _result(self, scan, params, page, size):
        results = list(scan.profiles.values())
        appearances = list(scan.appearances)
        def order(item):
            cases = item.get("cases") or [item]
            if params["sort"] == "name":
                return item["name"].casefold()
            if params["sort"] == "recent":
                return max(str(c.get("decisionDate") or c.get("filingDate") or "") for c in cases)
            if params["sort"] == "related":
                return -len(cases)
            return -cases[0]["matchScore"]
        for rows in (results, appearances):
            rows.sort(key=order, reverse=params["sort"] == "recent")
        more = scan.more is not False and not scan.stopped
        start = (page-1)*size
        return dict(results=results[start:start+size], page=page, pageSize=size, total=len(results),
                    lawyerTotal=len(results), caseTotal=scan.total, hasNextPage=start+size<len(results),
                    lawyerAggregationComplete=scan.more is False, appearances=appearances,
                    appearanceCount=len(appearances), relatedCases=scan.related[:10],
                    checkedCases=len(scan.seen), retrievedCases=scan.retrieved, searchDepth=scan.depth,
                    distinctAdvocateNames=len(scan.names), uniqueVerifiedAdvocates=len(results),
                    relevantAdvocates=scan.count(), exhausted=scan.more is False,
                    moreAvailable=scan.more, hasMore=more, continuation=scan.token if more else None,
                    budgetReached=scan.budget, partial=scan.more is not False or bool(scan.warning),
                    warning=scan.warning, searchTranslation=scan.translated,
                    status="found" if scan.count() else "unavailable" if scan.warning else "insufficient")
