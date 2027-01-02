"""Synthetic digital fixtures only. None of the strings are legal authorities."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import fitz
from common import digest, file_hash, read
from process import checked, process_one, validate, trace, verify
from structure import clean, extract, structure


def page(n, text, edges=None):
    return dict(page=n, text=text, edges=edges or {}, blocks=[], warnings=[], removed=[])


class Processing(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.pdf = self.folder / "synthetic.pdf"
        self.content = ["1. Synthetic criminal appeal. Bail must not be denied.",
                        "2. Maintenance Rs 2500 per month unless varied."]
        self.create(self.content)

    def create(self, content, **options):
        with fitz.open() as pdf:
            for text in content:
                pg = pdf.new_page()
                if text:
                    pg.insert_text((72, 100), text)
            pdf.save(self.pdf, **options)

    def entry(self, outcome="rejected"):
        d = dict(document_id="test", source_id="fixture", source_url="synthetic", acquired_at=None,
                 pdf=self.pdf.name, pdf_sha256=file_hash(self.pdf), metadata_sha256="synthetic",
                 pages=2, text_sha256=digest(" ".join(self.content)), outcome=outcome, primary=None,
                 screen_domains=[], evidence_pointer=None, legal_status="unreviewed")
        return d, {}, {}

    def process(self, previous=None, force=False):
        return process_one(self.folder, self.entry(), dict(provider="fixture", source="test", license="test"),
                           previous, force, self.pdf)

    def test_identity_and_checksum(self):
        with self.assertRaises(ValueError):
            checked(self.pdf, "wrong")
        with self.assertRaises(ValueError):
            verify(self.pdf)

    def test_physical_pages(self):
        pages, alerts = extract(self.pdf)
        self.assertEqual([r["page"] for r in pages], [1, 2])
        self.assertFalse(alerts)
        self.assertIn(self.content[1], pages[1]["text"])

    def test_blank(self):
        self.create(["", "Second"])
        self.assertEqual(self.process()["status"], "partial")
        self.assertEqual(read(self.folder/"test.json")["pages"][0]["status"], "blank")

    def test_failed_page_kept(self):
        import structure as module
        original = module.extract_page
        def fake(pg):
            if pg.number == 1:
                raise RuntimeError("synthetic failure")
            return original(pg)
        with patch("structure.extract_page", fake):
            result = self.process()
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["ocr_review"], [2])
        self.assertEqual(result["metrics"]["physical_pages"], 2)

    def test_corrupt(self):
        self.pdf.write_bytes(b"synthetic broken PDF")
        self.assertEqual(self.process()["status"], "failed")

    def test_encrypted(self):
        self.create(["secret"], encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="synthetic")
        self.assertIn("encrypted", extract(self.pdf)[1])

    def test_indic_and_controls(self):
        self.assertEqual(clean("  अनुच्छेद १४\x00 न्याय தமிழ் বাংলা ₹500  "), "अनुच्छेद १४ न्याय தமிழ் বাংলা ₹500")
        self.assertEqual(clean("e\u0301"), "\u00e9")

    def test_legal_literals(self):
        for text in ["Article 21; Section 4(1)(a); (2020) 1 SCC 99",
                     "Case No. 17/2020, 31-12-2020, Rs. 12,34,500.00",
                     "Offence under s. 302 IPC: imprisonment for life, not less than 7 years",
                     "No bail unless surety is given. Maintenance ₹4,000 monthly",
                     "Survey No. 22-B, Plot 4/3, 1.25 acres",
                     "GST 18%, consumer refund plus 9% interest",
                     "Provided that no exception shall apply to the petitioner.",
                     "A\tB\t3", "well-\nknown", "1. footnote [23]"]:
            with self.subTest(text=text):
                groups, _ = structure("d", [page(1, text)])
                self.assertEqual("\n".join(g["cleaned_text"] for g in groups), text)

    def test_margins(self):
        pages = [page(i, f"COURT\n[1] footnote\nPage {i} of 3", {1:"header", 3:"footer"})
                 for i in range(1, 4)]
        groups, diag = structure("d", pages)
        self.assertEqual(diag["folios_removed"], 3)
        self.assertEqual(sum("footnote" in g["cleaned_text"] for g in groups), 3)
        self.assertIn("retained_repeated_header", pages[0]["warnings"])
        self.assertEqual(structure("d", [page(1, "Page 1 of 1", {1:"footer"})])[1]["folios_removed"], 0)

    def test_cross_page_source(self):
        groups, diag = structure("d", [page(1,"2. There shall be no"),page(2,"exception.\n3. Interim order")])
        self.assertEqual(groups[0]["refs"], [[1,1,1],[2,1,1]])
        self.assertEqual(groups[0]["cleaned_text"], "2. There shall be no exception.")
        self.assertEqual(diag["mapped_lines"], 3)

    def test_reporter_interruption(self):
        pages = [page(1, "1. No party may")]
        for n in range(2, 5):
            pages.append(page(n, f"{200+n}\x08\n[2024] 1 S.C.R.\nSupreme Court Reports\nproceed alone"))
        groups, stats = structure("case", pages)
        self.assertEqual(pages[1]["printed_folio"], "202")
        self.assertEqual(groups[4]["continuation_of"], groups[0]["paragraph_id"])
        self.assertEqual(stats["unusual_control_lines"], 0)
        self.assertEqual(clean("not\x08allowed"), "not allowed")

    def test_opinions_and_repeated_numbers(self):
        def sample():
            return structure("d", [page(1, "ORDER\n1. Same\na point\nDissenting opinion\n1. Same\na point\n(i) sub\n“Quote”")])[0]
        a = sample()
        self.assertEqual(a, sample())
        self.assertEqual(len(a), len({g["paragraph_id"] for g in a}))
        self.assertEqual([x["method"] for x in a], ["order_heading","numbered","opinion_heading",
                                                       "numbered","subparagraph","quotation_start"])

    def test_resume_preserves_bytes(self):
        first = self.process()
        with patch("process.extract", side_effect=AssertionError("duplicate extraction")):
            self.assertEqual(first, self.process(first))
        (self.folder/"test.json").write_text("changed")
        with self.assertRaises(ValueError):
            self.process(first)

    def test_disk_floor(self):
        with patch("common.shutil.disk_usage") as disk:
            disk.return_value.free = 8 * 1024**3
            with self.assertRaises(ValueError):
                self.process()
        self.assertFalse((self.folder/"test.json").exists())

    def test_rejected_is_processed_and_taxonomy_is_open(self):
        self.assertEqual(self.process()["status"], "processed")
        rec = read(self.folder / "test.json")
        self.assertEqual(rec["historical_screening"]["outcome"], "rejected")
        self.assertEqual(rec["legal_review_status"], "unreviewed")
        self.assertFalse(rec["retrieval_eligible"] or rec["accepted"])
        self.assertEqual(rec["legal_domains"], {"status":"pending", "labels":[]})
        rec["legal_domains"] = dict(status="unknown", labels=[dict(domain="new-area", subdomains=["one"]),
                                                            dict(domain="future", evidence=[1])])
        validate(rec)

    def test_bad_reference(self):
        with self.assertRaises(ValueError):
            trace([page(1, "text")], {"signal":{"word":{"page":1, "normalized_passage":"word"}}})
