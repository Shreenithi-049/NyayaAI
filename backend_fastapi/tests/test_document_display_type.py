import unittest
from types import SimpleNamespace

from app.services.legal_document_presentation import clean_overview, document_text, fact_excerpt, legal_references

from app.services.document_display_type import display_document_type


class DocumentDisplayTypeTests(unittest.TestCase):
    def test_repeated_title_and_table_of_contents_do_not_become_analysis(self):
        self.assertIsNone(clean_overview("NyayaAI Legal Intelligence Platform\nCASE METADATA"))
        self.assertEqual(clean_overview("Title\n\nText", "Title"), "Text")
        toc = "A. Background ....... 2\nB. Review .......... 4"
        self.assertIsNone(fact_excerpt(toc, toc))
        self.assertEqual(fact_excerpt(toc, toc + "\nA. Background\n2. First paragraph.\n3. Second."),
                         "2. First paragraph.")
        refs = legal_references("Decision", "", "The Finance Act amended the RBI Act, Section 80GGC")
        self.assertEqual(refs, [{"reference": "Section 80GGC", "kind": "section", "number": "80GGC"}])

    def test_legacy_statutory_results(self):
        for title in (
            "Article 21 in Constitution of India",
            "Section 13 in The Hindu Marriage Act, 1955",
            "Section 12(3)(a) of the Test Act",
        ):
            with self.subTest(title=title):
                self.assertEqual(display_document_type(title, "JUDGMENT"), "statutory_provision")

    def test_provision_references_preserve_the_name_and_exclude_generic_phrases(self):
        title = "Section 18 in The Protection of Women from Domestic Violence Act, 2005"
        stored = "committing any act, committing any other act, 2005, Section 18"
        references = legal_references(title, "Text of the provision.", stored)
        self.assertEqual([item["reference"] for item in references],
                         ["Section 18", "The Protection of Women from Domestic Violence Act, 2005"])
        self.assertEqual(legal_references("Rao v Singh", "", stored)[0]["reference"], "Section 18")

    def test_prefers_source_and_labels_generated_fallback_as_excerpt(self):
        copy = "NyayaAI Legal Intelligence Platform\nCASE FACTS\nDuplicate text\nCOMPLETE JUDGMENT TEXT\nStored passage"
        doc = SimpleNamespace(judgment_text="Official source", extracted_text=copy, description=None)
        self.assertEqual(document_text(doc), ("Official source", "document"))
        doc.judgment_text = None
        self.assertEqual(document_text(doc), ("Stored passage", "excerpt"))

    def test_case_captions_and_refined_court_decisions_remain_judgments(self):
        self.assertEqual(display_document_type("Rao vs Singh on Section 13 of the Act", "JUDGMENT"), "judgment")
        self.assertEqual(display_document_type("Writ Petition No. 123", "JUDGMENT", "order"), "order")
        self.assertEqual(display_document_type("Rao vs Singh on The Test Act, 1955", "JUDGMENT"), "judgment")

    def test_other_headings_and_ambiguous_category(self):
        self.assertEqual(display_document_type("The Test Act, 2004", "JUDGMENT", "judgment"), "act")
        self.assertEqual(legal_references("Order", "", "Committing Any Other Act, 2005"), [])
        cases = {
            "Civil Appeal No. 14": "appeal",
            "Interim Order": "order",
            "Legal Notice": "legal_notice",
            "FIR No. 12 in Rao vs Singh": "fir",
            "Writ Petition No. 123": "petition",
            "Contract for Sale": "contract",
            "The Hindu Marriage Act, 1955": "act",
            "Untitled material": "unclassified",
        }
        for title, expected in cases.items():
            self.assertEqual(display_document_type(title, "JUDGMENT"), expected)
