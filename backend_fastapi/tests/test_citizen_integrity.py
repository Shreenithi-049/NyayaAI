import unittest
from unittest.mock import patch

from app.services import hybrid_search as hybrid, module2
from app.services.ecourts_service import ECourtsService
from app.services.query_intelligence import compact, normalize


class CitizenIntegrity(unittest.TestCase):
    def test_scoring(self):
        from evaluation.citizen import evaluate
        row = dict(reviewed=True, language="hi", ranked=["a", "a"], relevant=["a", "b"],
                   gold=[["ORG", 1, 2]], predicted=[["ORG", 1, 3]])
        scores = evaluate([row])
        self.assertEqual(scores["hi.R10"]["mean"], .5)
        self.assertEqual(scores["hi.micro"]["f1"], 0)
        with self.assertRaises(ValueError):
            evaluate([dict(row, reviewed=False)])

    def test_script(self):
        self.assertEqual(normalize("७ ௮ 9"), "7 8 9")
        self.assertNotEqual(compact("कल"), compact("काल"))
        self.assertNotEqual(compact("கல"), compact("கால்"))

    def test_constraint_before_fallback(self):
        query = "compensation supreme court in 2017"
        rows = [dict(doc_id=str(n), title=query, court=court, year=year, document_url="")
                for n, (court, year) in enumerate([("High Court", 2017), ("Supreme Court", 2016),
                                                    ("Supreme Court", "unknown")])]
        with patch.object(hybrid.ik, "search_judgments", return_value=rows):
            self.assertFalse(hybrid.retrieve(None, query, source="live")["results"])

    def test_named_act(self):
        rows = [dict(id=i, title=t, retrieval_score=1) for i,t in enumerate(
            ["Indian Evidence Act, 1872", "The Indian <b>Contract</b> Act, 1872"])]
        result = hybrid.retrieve(None, "Indian Contract Act", local_rows=rows, source="local")
        self.assertEqual([r["id"] for r in result["results"]], [1])

    def test_document_offsets(self):
        def predictor(inputs, **kwargs):
            return {i: {"entities": [dict(start=j, end=5, entity_group="ORG")
                                     for j in (-1, 0, 5)]} for i, _ in inputs}
        text = "--- Page 6 ---\nAlpha issued notice."
        result = module2.analyze(text, "notice", predictor=predictor)
        self.assertEqual(len(result["sources"]), 1)
        self.assertEqual([e["text"] for e in result["entities"] if e["method"] == "model"], ["Alpha"])
        self.assertEqual(next(iter(result["sources"].values()))["page_marker"], "6")

    def test_profile(self):
        check = ECourtsService._is_official_ecourts_url
        self.assertTrue(check("https://ecourtsindia.com/profile"))
        for bad in ["https://x@ecourtsindia.com", "https://[", "https://ecourtsindia.com:123/",
                    "https://ecourtsindia.com.invalid/"]:
            self.assertFalse(check(bad))
