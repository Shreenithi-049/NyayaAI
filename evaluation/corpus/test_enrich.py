"""Synthetic A2.6 examples. Names and citations are test strings only."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from common import HERE, read, file_hash, atomic
from legal_rules import (Page,metadata,entities,statutes,citations,source_pages,canonical)
from domains import classify
from dedup import profile,compare
from enrich import enrich,validate,process_one,write_checked,relations,checked

TAX=read(HERE/"taxonomy.json")
TEXT="""[2025] 1 S.C.R. 10 : 2025 INSC 123
Example Limited v. Example Board
(Civil Appeal No. 12 of 2025)
02 May 2025
[A. Example and B. Sample, JJ.]
Issue for Consideration
Whether child custody follows divorce under the Hindu Marriage Act.
Headnotes
Child custody and divorce. Under Section 9 of the Hindu Marriage Act.
See Test v. Other (2020) 1 SCC 11.
"""


def fixture(text=TEXT):
    return dict(document_id="synthetic",source_id="sample",source_url="synthetic/english/1",
                original_metadata={"title":"Example Limited versus Example Board","decision_date":"02-05-2025",
                                   "petitioner":"Example Limited","respondent":"Example Board"},
                historical_screening={"outcome":"rejected"},technical_review=["sample"],ocr_review=[],
                paragraphs=[dict(method="block",confidence="uncertain",refs=[[1,1,3]])],
                pages=[dict(page=1,text=text)])


def extract(text=TEXT):
    return enrich(fixture(text),{},[],TAX,"0"*64)


class EnrichmentTests(unittest.TestCase):
    def test_caption_date_roles(self):
        rec=extract()
        m=rec["metadata"]
        self.assertEqual(m["normalized"]["decision_date"],"2025-05-02")
        self.assertEqual(m["normalized"]["case_title"],"example limited v. example board")
        self.assertEqual(len([e for e in rec["mentions"] if e["type"]=="judge"]),2)
        self.assertEqual([x["role"] for x in rec["mentions"] if x["type"]=="party"],
                         ["petitioner","respondent"])
        self.assertFalse(m["conflicts"])

    def test_disagreement(self):
        m=metadata(Page("s",1,TEXT),{"decision_date":"01-05-2025"},fixture())
        self.assertIn("decision_date",m["conflicts"])
        self.assertIsNone(m["normalized"]["decision_date"])

    def test_no_borrowed_date_or_title(self):
        m=metadata(Page("s",1,"On 1 May 2020 the court cited Alpha v. Beta."),{},fixture())
        for k in ("case_title","decision_date","cnr","appellant"):
            self.assertIsNone(m["normalized"][k])

    def test_unresolved(self):
        self.assertFalse(list(statutes(Page("s",1,"Section 34 alone.")))[0]["resolved"])
        self.assertEqual(list(statutes(Page("s",1,"Scheduled Castes. S.C.R."))),[])

    def test_author_note_and_partial_bench(self):
        text="* Author\n"+TEXT.replace("Example and","Example* and")
        pg=Page("s",1,text)
        m=metadata(pg,{"judge":"A. Example"},fixture())
        self.assertIn("case_title",m["extracted"])
        self.assertEqual(m["partial_source"],["judges"])
        self.assertTrue(any(r["method"]=="bench_author_note" for r in entities([pg],m,{})))

    def test_linked(self):
        for text in ("Section 73 of the Indian Contract Act", "Article 226 of the Constitution of India",
                     "Order XXXIX Rules 1 and 2 CPC", "Section 34 of the Arbitration and Conciliation Act"):
            with self.subTest(text=text):
                refs=[m for m in statutes(Page("s",1,text)) if m["type"]=="provision"]
                self.assertTrue(refs and all(x["resolved"] for x in refs))

    def test_statutory_forms(self):
        rows=list(statutes(Page("d",1,"Regulation 3; Third Schedule; Notification No. 32; Ordinance 7; Section 4(2)(a)")))
        self.assertEqual(len(rows),5)

    def test_no_automatic_substitution(self):
        refs=list(statutes(Page("s",1,"IPC; BNS; CrPC; BNSS; Indian Evidence Act; BSA")))
        self.assertEqual(len(set(x["normalized"] for x in refs)),6)
        self.assertFalse(refs[0]["resolved"])

    def test_citations(self):
        pg=Page("s",2,"AIR 1991 SC 34; [2000] 1 SCR 44; (2010) 2 SCC 4; 2024 INSC 20; 2024 INSC 20")
        rows=list(citations(pg,{"extracted":{}},{"2024insc20":{"other"}},{}))
        self.assertEqual(len(rows),5)
        self.assertEqual(rows[-1]["target"],"other")
        self.assertEqual(rows[-1]["duplicate_of"],rows[-2]["id"])
        self.assertIsNone(rows[0]["target"])

    def test_current_cite(self):
        rec=extract()
        self.assertEqual(sum(x.get("role")=="current" for x in rec["mentions"]),2)
        self.assertTrue(any(x["type"]=="precedent" for x in rec["mentions"]))

    def test_domains(self):
        domain=extract()["domains"]
        self.assertEqual(domain["primary"],"family")
        text="Child custody divorce child custody. Arbitration agreement arbitral award arbitration."
        self.assertTrue(classify([Page("s",1,text)],TAX)["secondary"])
        self.assertEqual(classify([Page("s",1,"Section 7. Arbitration.")],TAX)["primary"],"unknown")

    def test_coverage(self):
        self.assertGreaterEqual(len({x["id"] for x in TAX["nodes"]}),33)
        self.assertTrue(all(x["parent"] in TAX["parents"] for x in TAX["nodes"]))

    def test_evidence(self):
        rec=extract()
        validate(rec,fixture())
        self.assertEqual(rec["historical_screening"]["outcome"],"rejected")
        self.assertEqual(rec["legal_status"],"unreviewed")
        self.assertFalse(rec["retrieval_eligible"] or rec["accepted"])
        rec["mentions"][0]["evidence"]["start"]+=1
        with self.assertRaises(ValueError):
            validate(rec,fixture())

    def test_suspect_header(self):
        obj=fixture()
        obj["paragraphs"][0]["method"]="running_header"
        pages,warning=source_pages(obj)
        self.assertTrue(warning)
        self.assertEqual(pages[0].text,TEXT)

    def test_unicode(self):
        self.assertEqual(canonical("person","  தமிழ்  राज  "),"தமிழ் राज")

    def pair(self, changes):
        body=" ".join("fixture"+str(i) for i in range(160))
        a=profile("a","p","t","url",dict(case_title="title",court="court",case_number="1",
                   decision_date="2025-05-02"),body,"en")
        b={**a,"id":"b","pdf":"q","text":"u","source":"other",**changes}
        return compare([a,b])[0]["a"][0]["kind"]

    def test_duplicates(self):
        self.assertEqual(self.pair(dict(pdf="p")),"exact_file")
        self.assertEqual(self.pair(dict(text="t")),"duplicate_content")
        self.assertEqual(self.pair({}),"same_identity_or_format")

    def test_near(self):
        self.assertEqual(self.pair(dict(number="2",title="different")),"near_duplicate")

    def test_orders(self):
        self.assertEqual(self.pair(dict(date="2025-05-04")),"different_dates_or_orders")

    def test_language(self):
        self.assertEqual(self.pair(dict(language="hi")),"possible_translation")

    def test_resume(self):
        with TemporaryDirectory() as td:
            folder=Path(td)
            src=folder/"synthetic.json"
            atomic(src,fixture())
            args=(folder,"s",src,dict(output_sha256=file_hash(src),warnings=[],technical_review=[],ocr_review=[]),{},[],TAX)
            a=process_one(*args)
            with patch("enrich.enrich",side_effect=AssertionError("repeat")):
                self.assertEqual(a,process_one(*args,previous=a))
            (folder/"s.json").write_text("changed")
            with self.assertRaises(ValueError):
                process_one(*args,previous=a)

    def test_reserve(self):
        with TemporaryDirectory() as td, patch("common.shutil.disk_usage") as disk:
            disk.return_value.free=8*1024**3
            with self.assertRaises(ValueError):
                write_checked(Path(td)/"x",{})
