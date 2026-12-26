import unittest
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import patch
from app.services.ecourts_service import ECourtsService, ECourtsSearchError


def case(number, advocate="Example Counsel", **fields):
    return dict(cnr=f"TEST{number:012}", petitionerAdvocates=[advocate] if advocate else [],
                caseCategory="Property partition", **fields)


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.api = ECourtsService()
        self.cfg = SimpleNamespace(ECOURTS_API_TOKEN="fixture", ECOURTS_PAGES_PER_SEARCH=4,
                                   ECOURTS_ADVOCATE_TARGET=2, ECOURTS_SESSION_PAGES=12)
        settings = patch("app.services.ecourts_service.get_settings",return_value=self.cfg)
        settings.start()
        self.addCleanup(settings.stop)
        pages = patch.object(self.api, "_request_page")
        self.fetch = pages.start()
        self.addCleanup(pages.stop)

    def search(self, **kwargs):
        return self.api.search_cases({"legal_issue":"property partition",**kwargs})

    def test_first_page_has_no_counsel_then_both_identity_levels(self):
        profile = dict(name="Registered",verified=True,barCouncil="Test",barId="X",phone="private")
        self.fetch.side_effect = [([case(i,None,judges=["Judge"],petitioners=["Party"],
                                        advocateRemarks="Other") for i in range(25)],60,True,200),
                                  ([case(26,profile,respondentAdvocates=["Counsel"])],60,True,200)]
        data = self.search()
        self.assertEqual(data["checkedCases"],26)
        self.assertEqual(data["appearances"][0]["name"],"Counsel")
        self.assertEqual(data["results"][0]["verification"],"professional")
        self.assertIsNone(data["results"][0]["phone"])
        self.assertTrue(data["hasMore"])
        self.assertFalse(data["budgetReached"])
        self.assertEqual([c.args[1]["page"] for c in self.fetch.call_args_list],[1,2])

    def test_budget_resume_replay_duplicates_and_same_names(self):
        self.cfg.ECOURTS_PAGES_PER_SEARCH = 1
        self.fetch.side_effect = [([case(1)],2,True,200),([case(1),case(2)],2,False,200)]
        first = self.search()
        self.assertTrue(first["budgetReached"])
        cursor = first["continuation"]
        self.assertEqual(self.search(state="Delhi",continuation=cursor)["status"],"expired")
        self.assertEqual(self.search(owner=2,continuation=cursor)["status"],"expired")
        with ThreadPoolExecutor(2) as pool:
            data, replay = list(pool.map(lambda _: self.search(continuation=cursor), range(2)))
        self.assertEqual(data,replay)
        self.assertEqual(self.fetch.call_count,2)
        self.assertEqual(data["distinctAdvocateNames"],1)
        self.assertEqual(data["appearanceCount"],2)
        self.assertEqual(data["retrievedCases"],3)
        self.assertEqual(data["checkedCases"],2)
        self.assertTrue(data["exhausted"])
        self.assertFalse(data["hasMore"])

    def test_overlap_only_page_does_not_hide_later_cases(self):
        self.fetch.side_effect = [([case(1)],3,True,200),([case(1)],3,True,200),
                                  ([case(2)],3,False,200)]
        data = self.search()
        self.assertEqual(data["checkedCases"],2)
        self.assertEqual(data["retrievedCases"],3)
        self.assertTrue(data["exhausted"])

    def test_repeated_name_does_not_fill_search_target(self):
        self.fetch.side_effect = [([case(1),case(2)],3,True,200),
                                  ([case(3,"Another Counsel")],3,False,200)]
        data = self.search()
        self.assertEqual(data["distinctAdvocateNames"],2)
        self.assertEqual(data["appearanceCount"],3)

    def test_merge_verified_across_pages(self):
        advocate = dict(name="A Counsel",barId="1",barCouncil="State",verified=True,
                        contactVerified=True,email="test@example.invalid")
        self.fetch.side_effect = [([case(i,advocate)],2,i==1,200) for i in (1,2)]
        data = self.search()
        self.assertEqual(data["uniqueVerifiedAdvocates"],1)
        self.assertEqual(data["results"][0]["relatedCaseCount"],2)
        self.assertEqual(data["results"][0]["verification"],"contact")

    def test_partial_failure_retries_failed_page_only(self):
        self.fetch.side_effect = [([case(1)],2,True,200),ECourtsSearchError("sourceUnavailable"),
                                  ([case(2)],2,False,200)]
        data = self.search()
        self.assertTrue(data["partial"])
        self.assertEqual(data["checkedCases"],1)
        self.assertEqual(data["warning"],"sourceUnavailable")
        self.assertEqual(self.search(continuation=data["continuation"])["checkedCases"],2)
        self.assertEqual([c.args[1]["page"] for c in self.fetch.call_args_list],[1,2,2])

    def test_ambiguous_name_filters_and_cache(self):
        for issue in ["landmark cases","latest judgments","lawyers"]:
            self.assertEqual(self.search(legal_issue=issue)["status"],"clarify")
        self.fetch.assert_not_called()
        self.fetch.return_value = ([case(1,state="Delhi"),case(2,state="Kerala")],2,False,200)
        args = dict(legal_issue="",advocate_name="example counsel",state="Delhi")
        self.assertEqual(self.search(**args)["checkedCases"],2)
        self.assertEqual(self.search(**args)["appearanceCount"],1)
        self.assertEqual(self.fetch.call_count,1)
        self.assertEqual(self.search(**dict(args,state="Punjab"))["appearanceCount"],0)

    def test_equivalent_intent_and_preserved_name(self):
        self.fetch.return_value = ([case(1,"அருண்")],1,False,200)
        with patch("app.services.hybrid_search.english_query",return_value="property partition"):
            for lang,issue in zip(["en","hi","ta"],["property partition","संपत्ति विभाजन","சொத்து பிரிவு"]):
                self.assertEqual(self.search(legal_issue=issue,locale=lang)["appearances"][0]["name"],"அருண்")
        self.assertEqual(self.fetch.call_count,1)

    def test_no_invented_totals(self):
        self.assertEqual(self.api._records({"data":{"results":[]}},25),([],None,False))
        self.assertIsNone(self.api._records([case(1)],1)[2])
        self.assertFalse(self.api._records({"results":[case(1)],"totalHits":26},25,2)[2])
        self.fetch.return_value = ([],None,False,200)
        with patch("app.services.ecourts_service.translate_issue",return_value=""):
            result = self.search()
        self.assertTrue(result["exhausted"])
        self.assertEqual(result["checkedCases"],0)

    def test_resolves_geography_to_codes(self):
        api = ECourtsService()
        responses = [
            {"groups":[{"field":"stateCode","options":[{"label":"Tamil Nadu","value":"TN"}]}]},
            {"groups":[{"field":"districtCode","options":[{"label":"Chennai","value":"13",
                         "parents":{"stateCode":"TN"}}]}]},
            {"data":{"results":[case(1,stateCode="TN",districtCode=13),
                                 case(2,stateCode="AP",districtCode=13)],"hasNextPage":False}}]
        with patch.object(api,"_get",side_effect=responses) as get:
            data = api.search_cases(dict(legal_issue="property partition",state="Tamil Nadu",district="Chennai"))
        query = get.call_args.args[2]
        self.assertEqual(query["stateCodes"],"TN")
        self.assertEqual(query["districtCodes"],"13")
        self.assertEqual(data["appearanceCount"],1)

    def test_credits_stop_and_throttle(self):
        self.cfg.ECOURTS_API_BASE_URL = "https://example.invalid"
        for code, warning in [(402,"credits"),(429,"rateLimited")]:
            api = ECourtsService()
            with patch("app.services.ecourts_service.httpx.Client") as client:
                fetch = client.return_value.__enter__.return_value.get
                fetch.return_value = SimpleNamespace(status_code=code,headers={"Retry-After":"30"})
                data = api.search_cases(dict(legal_issue="partition"))
                self.assertEqual(data["warning"],warning)
                if code == 402:
                    self.assertFalse(data["hasMore"])
                else:
                    api.search_cases(dict(legal_issue="partition",continuation=data["continuation"]))
                self.assertEqual(fetch.call_count,1)
