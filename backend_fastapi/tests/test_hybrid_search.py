import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services import hybrid_search as hybrid, ik_transport as transport


class HybridTests(unittest.TestCase):
    def test_related_cache_and_partial_fallback(self):
        rows = [dict(id=i, external_id=str(i), title="Consumer rights against defective products",
                     retrieval_score=.71, similarity_score=.65, match_kind="hybrid") for i in range(1,6)]
        with patch.object(hybrid.ik, "search_judgments", side_effect=transport.SourceUnavailable("sourceUnavailable")) as search:
            data = hybrid.retrieve(None, "  Consumer PROTECTION against defective goods  ", local_rows=rows)
            self.assertTrue(data["cache_sufficient"])
            search.assert_not_called()
            partial = hybrid.retrieve(None, "consumer protection against defective goods", local_rows=rows[:2])
            self.assertEqual(len(partial["results"]),2)
            self.assertIn("sourceUnavailable",partial["warnings"])
            search.assert_called_once()
            hybrid.retrieve(None, "consumer protection against defective goods", local_rows=rows, source="live")
            self.assertEqual(search.call_count,2)

    def test_filters_apply_before_cache_sufficiency(self):
        from app.services.legal_research_service import legal_research_service as service
        row = dict(origin="live",doc_id="4",title="Criminal appeal",court="Delhi High Court",
                   description="Bail petition under Section 420 IPC",source_url="",year=2021)
        good = dict(legal_category="Criminal Law",act="IPC",section="420",court="High Court",year="2020-Present")
        self.assertEqual(service._apply_filters(None,[row],good),[row])
        for key,value in dict(year="Before 2000",court="Supreme Court",act="NDPS",section="451",legal_category="Family Law").items():
            self.assertEqual(service._apply_filters(None,[row],{**good,key:value}),[])

    def test_free_only_account(self):
        import hashlib
        with patch.object(transport, "get_settings") as settings, \
             patch.dict(os.environ, IK_INTERACTIVE_BUDGET_PAISE="0"), \
             patch.object(transport, "_recent", {}), patch.object(transport, "_next", 0), \
             patch.object(transport.time, "sleep"), patch.object(transport, "reserve") as reserve, \
             patch.object(transport.httpx, "post") as post:
            settings.return_value.INDIAN_KANOON_API_TOKEN = "fixture"
            settings.return_value.IK_FREE_ONLY_TOKEN_SHA256 = hashlib.sha256(b"fixture").hexdigest()
            post.return_value.status_code = 200
            post.return_value.headers = {}
            post.return_value.json.return_value = {"docs": []}
            transport.request("search/", {"formInput":"example"})
            transport.request("doc/21/")
            for endpoint in ("origdoc/21/", "docmeta/21/"):
                with self.assertRaises(transport.SourceUnavailable):
                    transport.request(endpoint)
            settings.return_value.INDIAN_KANOON_API_TOKEN = "replacement"
            with self.assertRaises(transport.SourceUnavailable):
                transport.request("search/")
            self.assertEqual(post.call_count, 2)
            reserve.assert_not_called()

    def test_lawyer_reader_identity_and_text_availability(self):
        from app.models.legal_document import LegalDocument
        from app.services.legal_research_service import legal_research_service

        for origin, body, description, expected in [
            ("local", "The petition is allowed.", "", (42, True)),
            ("local", "", "Summary only", (42, False)),
            ("local", "", "", (None, False)),
            ("live", "Provider snippet", "", (None, False)),
        ]:
            with self.subTest(origin=origin, body=body):
                doc = LegalDocument(id=42, title="Petition", source="indian_kanoon",
                    external_id="987654321", extracted_text=body, description=description)
                row = dict(origin=origin, title=doc.title, similarity=80, id=42)
                payload = dict(warnings=[], status="found", results=[row])
                with patch.object(hybrid, "retrieve", return_value=payload), \
                     patch.object(hybrid, "evidence_document", return_value=doc):
                    result = legal_research_service.research(None, "petition for relief")
                item = result["relevant_judgments"][0]
                self.assertEqual(item["id"], "987654321")
                self.assertEqual((item["reader_id"], item["has_full_text"]), expected)

    def test_discovery(self):
        rows = [dict(id=i,title=t,retrieval_score=.8,match_kind="hybrid")
                for i,t in enumerate(["Car theft", "Vehicle accident", "Stolen vehicle", "Phone theft"],1)]
        for q in ["Car theft","கார் திருட்டு","कार चोरी"]:
            payload = hybrid.retrieve(None,q,source="local",local_rows=rows)
            self.assertEqual([r["id"] for r in payload["results"]],[1,3])
        broad = hybrid.retrieve(None,"Car related cases",source="local",local_rows=rows)
        self.assertEqual([r["id"] for r in broad["results"]],[1,2,3])
        for q,phrase in [("My neighbour's tree fell on my car and damaged it.", "tree negligence"),
                         ("Someone created a deepfake video of me.", "deepfake"),
                         ("Section 420 IPC", "section 420 ipc")]:
            result = hybrid.retrieve(None,q,source="local",local_rows=[])
            self.assertEqual(result["provider_query"],phrase)

    def test_languages(self):
        for q in ("domestic violence", "குடும்ப வன்முறை", "घरेलू हिंसा", "kudumba vanmurai", "gharelu hinsa"):
            self.assertEqual(hybrid.english_query(q), "domestic violence")

    def test_no_spend_fallback(self):
        row = dict(id="local", title="Land fraud", retrieval_score=1)
        with patch.dict(os.environ, IK_INTERACTIVE_BUDGET_PAISE="0"), patch.object(transport.httpx,"post") as post, patch.object(transport.get_settings(), "IK_FREE_ONLY_TOKEN_SHA256", ""):
            result = hybrid.retrieve(None,"nila mosadi",local_rows=[row])
            post.assert_not_called()
            self.assertEqual(result["warnings"], ["liveDisabled"])
            self.assertEqual(result["results"][0]["origin"],"local")

    def test_budget(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(transport,"ledger_path",return_value=Path(tmp)/"charges.db"), patch.dict(os.environ,IK_INTERACTIVE_BUDGET_PAISE="70"):
            transport.reserve("search")
            transport.reserve("doc")
            with self.assertRaisesRegex(transport.SourceUnavailable,"budgetReached"):
                transport.reserve("doc")

    def test_external_and_duplicate(self):
        rows = [dict(tid=i,title="Land fraud",docsource="Supreme Court",publishdate="2021-01-02",headline="Land fraud case") for i in (21,22)]
        local = dict(id="local",external_id="21",title="Land fraud", retrieval_score=4,year=2021)
        with patch.object(hybrid.ik,"request",return_value={"docs":rows}), patch.object(hybrid.encoder,"embed_batch",side_effect=RuntimeError):
            data = hybrid.retrieve(None,"land fraud",local_rows=[local],start=2020)
            self.assertEqual([r["reader_id"] for r in data["results"]],["local","ik-22"])
            self.assertEqual(hybrid.retrieve(None,"land fraud",local_rows=[local],start=2022)["results"],[])

    def test_document_identity(self):
        with patch.object(hybrid.ik,"request",return_value={"tid":21,"doc":"<p>Example</p>","title":"Test"}):
            self.assertEqual(hybrid.full_document("21").judgment_text,"Example")
            with self.assertRaises(transport.SourceUnavailable):
                hybrid.full_document("22")

    def test_transient_reader(self):
        from app.api.document_reader import read_document
        from app.api.research import _doc_to_detail
        from app.services.pdf_download_service import _generate_pdf
        from io import BytesIO
        payload = {"tid": 21, "doc":"<p>Example court record with evidence.</p>", "title":"Test court record", "publishdate":"2024-02-01"}
        with patch.object(hybrid.ik, "request", return_value=payload):
            reader = read_document("ik-21", db=None, user=None)
            self.assertIn("Example court record", reader["text"])
            self.assertTrue(reader["generated_pdf"])
            self.assertEqual(_doc_to_detail(hybrid.full_document("21"))["date"], "2024-02-01")
            stream = BytesIO()
            self.assertTrue(_generate_pdf(stream, reader["title"], reader["text"]))
            self.assertTrue(stream.getvalue().startswith(b"%PDF"))
