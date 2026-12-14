import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services import hybrid_search as hybrid, ik_transport as transport


class HybridTests(unittest.TestCase):
    def test_languages(self):
        for q in ("domestic violence", "குடும்ப வன்முறை", "घरेलू हिंसा", "kudumba vanmurai", "gharelu hinsa"):
            self.assertEqual(hybrid.english_query(q), "domestic violence")

    def test_no_spend_fallback(self):
        row = dict(id="local", title="Land fraud", retrieval_score=1)
        with patch.dict(os.environ, IK_INTERACTIVE_BUDGET_PAISE="0"), patch.object(transport.httpx,"post") as post:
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
