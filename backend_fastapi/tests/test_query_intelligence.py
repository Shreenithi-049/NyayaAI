import unittest
from unittest.mock import patch

import numpy as np

from app.services.ecourts_service import ECourtsService
from app.services.query_intelligence import evidence_terms, expansions, rank, score, understand


class RetrievalTests(unittest.TestCase):
    def test_graph_needs_citation_in_source(self):
        from app.services.precedent_analysis_service import PrecedentAnalysisService
        docs = [dict(id=1, title="A"), dict(id=2, title="B", citation="2024 INSC 113")]
        graph = PrecedentAnalysisService.citation_graph
        self.assertFalse(graph(docs, {1: "2024 INSC 1134"})["edges"])
        self.assertEqual(graph(docs, {1: "See 2024 INSC 113."})["edges"],
                         [dict(source="1", target="2", label="cited")])

    def test_reference_requires_correct_number(self):
        for label in ["Section", "பிரிவு", "धारा"]:
            plan = understand(label + " 85")
            self.assertIsNone(score(plan, {"title": "Section 850"}, 1))
            self.assertEqual(score(plan, {"title": "Section 85"}, .1)[1], "provision")

    def test_authority_identifiers(self):
        for q, header in [("2024 INSC 113", "2024 INSC 113"),
                          ("Appeal No. 873 of 2003", "Appeal Number 873/2003")]:
            self.assertIsNone(score(understand(q), {"title": "Related decision"}, .98))
            self.assertTrue(score(understand(q), {"header": header}, .1))

    def test_hard_filters(self):
        p = understand("Madras High Court judgments after 2018", ["Madras High Court"])
        row = dict(court="Madras High Court", year=2019, display_document_type="order")
        self.assertTrue(score(p, row, .8))
        for change in (dict(year=2018), dict(year=None), dict(court="Other"), dict(display_document_type="act")):
            self.assertIsNone(score(p, {**row, **change}, .99))

    def test_duplicate_and_weak_candidates(self):
        rows = [dict(doc_id=i, title="Interim relief", source_url="https://indiankanoon.org/doc/42/")
                for i in (1, 2)] + [dict(doc_id=3, title="Unrelated")]
        self.assertEqual(len(rank(understand("interim relief"), rows, 50)), 1)
        self.assertFalse(rank(understand("help"), rows, 50))
        self.assertEqual(evidence_terms([dict(doc_id=i, description="arbitrary terminology") for i in (4,5)])[0]["sources"], [4,5])

    def test_expansion(self):
        self.assertEqual(expansions(understand("relieff"), {"relief"}), ["relief"])
        self.assertEqual(understand("interim relief and disputed contract").strategy, "multiple")
        self.assertEqual(understand("Alpha vs Omega").strategy, "caption")


class DiscoveryTests(unittest.TestCase):
    @patch("app.services.ecourts_service.get_settings")
    @patch("app.services.ecourts_service.generate_chat_output")
    @patch("app.services.ecourts_service.multilingual_embedding_service.embed_batch")
    def test_retried_issue_shows_case_without_inventing_profile(self, embed, translate, settings):
        translate.return_value.english = "land fraud"
        row = dict(cnr="TEST000000000001", petitionerAdvocates=["Example"],
                   aiKeywords=["land fraud"], caseType="CIVIL")
        unrelated = dict(row, cnr="TEST000000000002", aiKeywords=["other topic"])
        embed.return_value = np.array([[1.,0.],[0.,1.]])
        with patch.object(self.service, "_request_page", side_effect=[
            ([], 0, False, 200), ([row, unrelated], 2, False, 200)
        ]) as fetch:
            result = self.service.search_cases(dict(legal_issue="nila mosadi", locale="ta"))
        self.assertEqual(fetch.call_args_list[0].args[1]["legal_issue"], "nila mosadi")
        self.assertEqual(fetch.call_args_list[1].args[1]["legal_issue"], "land fraud")
        self.assertEqual(result["results"], [])
        self.assertEqual(result["searchTranslation"], "land fraud")
        self.assertEqual([case["cnr"] for case in result["relatedCases"]], [row["cnr"]])
        self.assertEqual(result["relatedCases"][0]["advocates"], ["Example"])
        self.assertFalse(self.service._lawyer_cache)
        self.assertEqual(result["appearanceCount"], 1)
        appearance = result["appearances"][0]
        self.assertEqual(appearance["verification"], "court_record")
        self.assertFalse(appearance["verified"] or appearance["contactVerified"])

    @patch("app.services.ecourts_service.get_settings")
    @patch("app.services.ecourts_service.multilingual_embedding_service.embed_batch")
    def test_service_title_removed_for_ranking(self, embed, settings):
        row = dict(cnr="TEST000000000001", respondentAdvocates=["Example"],
                   caseCategory="Criminal Procedure", caseType="CRL_MA")
        embed.return_value = np.array([[1.,0.],[0.,1.]])
        with patch.object(self.service, "_request_page", return_value=([row], 100, True, 200)):
            result = self.service.search_cases(dict(legal_issue="criminal lawyer"))
        self.assertEqual(len(result["relatedCases"]), 1)
        self.assertFalse(result["lawyerAggregationComplete"])
        self.assertEqual(result["total"], 0)

    def setUp(self):
        self.service = ECourtsService()
        self.profile = dict(name="Test Counsel", verified=True, barId="example", barCouncil="Fixture")
        self.record = dict(cnr="TEST000000000001", advocates=[self.profile], title="Interim relief")

    def test_no_implicit_verification(self):
        for data in [dict(advocates=["Test Counsel"]), dict(cnr="missing"),
                     dict(advocates=[dict(self.profile, verified=False)]),
                     dict(advocates=[dict(self.profile, barId=None)])]:
            self.assertFalse(self.service.aggregate_advocates([{**self.record, **data}], {"advocate_name":"Test Counsel"}))
        self.assertEqual(self.service.search_cases({})["status"], "clarify")
        self.assertEqual(self.service._normalize_name("மணி"), "மணி")

    @patch("app.services.ecourts_service.multilingual_embedding_service.embed_batch")
    def test_supported_associations_only(self, embed):
        embed.return_value = np.array([[1.,0.],[0.,1.]])
        other = dict(self.record, cnr="TEST000000000002", title="Other matter")
        matches = self.service.aggregate_advocates([self.record, self.record, other], {"legal_issue":"interim relief"})
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["relatedCaseCount"], 1)
        self.assertEqual(matches[0]["cases"][0]["cnr"], self.record["cnr"])
        self.assertIsNone(matches[0]["phone"])

class SearchMergeTests(unittest.TestCase):
    def test_distinct_ids_with_same_title_and_duplicate_remote(self):
        from app.services.query_intelligence import merge_research
        indexed = dict(title="Shared caption", source_url="https://indiankanoon.org/doc/42/", retrieval_score=1)
        duplicate = dict(title="Another spelling", doc_id="0042", retrieval_score=3)
        distinct = dict(title="Shared caption", doc_id="43", retrieval_score=2)
        self.assertEqual(merge_research([indexed], [duplicate, distinct], 5), [distinct, indexed])

    def test_unready_leader_cannot_suppress_valid_result(self):
        rows = [dict(doc_id="1", title="Interim relief"),
                dict(doc_id="2", title="Relief in interim proceedings", similarity_score=.8)]
        hits = rank(understand("interim relief"), rows, 1, eligible=lambda row: row["doc_id"] == "2")
        self.assertEqual([hit["doc_id"] for hit in hits], ["2"])
