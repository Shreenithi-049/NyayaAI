"""Two provider pages at most. Retain only aggregate metadata."""
from time import perf_counter
from app.services.ecourts_service import ECourtsService, get_settings

if __name__ == "__main__":
    settings = get_settings()
    settings.ECOURTS_PAGES_PER_SEARCH = 1
    api = ECourtsService()
    search = dict(legal_issue="property partition", locale="en")
    for attempt in range(2):
        start = perf_counter()
        result = api.search_cases(search)
        fields = ("checkedCases","retrievedCases","caseTotal","searchDepth","uniqueVerifiedAdvocates",
                  "distinctAdvocateNames","appearanceCount","budgetReached","moreAvailable","warning")
        print("METRICS", {k:result.get(k) for k in fields},round(perf_counter()-start,2),flush=True)
        if not result.get("continuation") or result.get("warning"):
            break
        search["continuation"] = result["continuation"]
        if attempt == 0:
            page = next(iter(api.discovery.pages.entries.values()))[1][0]
            if page:
                row = page[0]
                print("LOCATION",str(row.get("courtLocationFacetPath"))[:100],
                      row.get("stateCode"),row.get("districtCode"),row.get("caseTypeRaw"),flush=True)
