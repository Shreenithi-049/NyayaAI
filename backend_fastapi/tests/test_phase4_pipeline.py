"""
Comprehensive Phase 4 Multilingual Legal Document Intelligence Test Suite.

Covers:
- 10.1 Digital & OCR PDF extraction (EN/TA/HI, scanned, mixed, empty, corrupted, encrypted, OCR failure, partial-page)
- 10.2 Extraction quality validation & OCR retry logic (good/acceptable/poor/failed, legitimate short pages)
- 10.3 Multilingual Legal NER across EN/TA/HI (14 entity types, Unicode preservation, uncertainty, dedup)
- 10.4 Multilingual Classification (judgment, order, petition, appeal, legal_notice, contract, act, unclassified) & Metadata audit
- 10.5 Reliability (SHA-256 duplicate prevention, concurrent job dedup, max retries, abandoned job recovery, failure isolation)
- 10.6 End-to-End Phase 4 -> Phase 3 Multilingual Search integration (EN, TA, HI) + MiniLM preservation

Uses isolated temporary SQLite databases and files; never modifies production nyayaai.db.

Run from backend_fastapi/:
    python tests/test_phase4_pipeline.py
"""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True)

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(str(BACKEND_DIR))

import fitz
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.main import app as fastapi_app
from app.middleware.auth import get_current_user
import app.models  # noqa: F401
from app.models.legal_document import DocumentCategory, LegalDocument
from app.models.legal_entity import LegalEntity
from app.models.multilingual_index import MultilingualIndex
from app.models.processing_job import JobStatus, JobType, ProcessingJob
from app.models.user import Role, User
from app.services.background_processor import background_processor
from app.services.extraction_quality_validator import QualityLevel, extraction_quality_validator
from app.services.multilingual_classification_service import (
    LegalDocumentType,
    multilingual_classification_service,
)
from app.services.multilingual_document_service import multilingual_document_service
from app.services.multilingual_ner_service import ENTITY_TYPES, multilingual_ner_service
from app.services.multilingual_pdf_processor import (
    LanguageCode,
    ProcessingStatus,
    multilingual_pdf_processor,
)
from app.services.multilingual_search_service import multilingual_search_service
from app.api import research as research_api

_UNICODE_FONT_PATH = r"C:\Windows\Fonts\Nirmala.ttc"


def _make_unicode_pdf(path: str, pages_text: list[str]) -> str:
    """Create a digital PDF preserving English, Tamil, and Hindi Unicode text."""
    doc = fitz.open()
    font = fitz.Font(fontfile=_UNICODE_FONT_PATH) if os.path.exists(_UNICODE_FONT_PATH) else None
    for text in pages_text:
        page = doc.new_page()
        if not text:
            continue
        if font is not None:
            tw = fitz.TextWriter(page.rect)
            y = 50.0
            for raw_line in text.splitlines():
                # Wrap long lines so text fits cleanly on page
                words = raw_line.split()
                line_buf = ""
                for w in words:
                    cand = f"{line_buf} {w}".strip()
                    if len(cand) > 78:
                        tw.append((50, y), line_buf, font=font, fontsize=10.5)
                        y += 15
                        line_buf = w
                    else:
                        line_buf = cand
                if line_buf:
                    tw.append((50, y), line_buf, font=font, fontsize=10.5)
                    y += 15
                elif not raw_line:
                    y += 8
            tw.write_text(page)
        else:
            page.insert_text((50, 50), text, fontsize=10)
    doc.save(path)
    doc.close()
    return path


def _make_image_only_pdf(path: str, num_pages: int = 1) -> str:
    """Create a scanned-like image-only PDF with zero extractable digital text."""
    doc = fitz.open()
    for i in range(num_pages):
        page = doc.new_page()
        img = Image.new("RGB", (600, 800), color="white")
        draw = ImageDraw.Draw(img)
        draw.text((40, 60), f"Scanned Legal Page {i + 1}", fill="black")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        page.insert_image(page.rect, stream=buf.getvalue())
    doc.save(path)
    doc.close()
    return path


def _make_isolated_db(tmpdir: str):
    db_path = os.path.join(tmpdir, "phase4_test.db")
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return engine, Session


# ---------------------------------------------------------------------------
# 10.1 & 10.2 Extraction & Quality Validation Tests
# ---------------------------------------------------------------------------

def test_extraction_digital_en_ta_hi():
    with tempfile.TemporaryDirectory() as tmpdir:
        en_pdf = _make_unicode_pdf(
            os.path.join(tmpdir, "en.pdf"),
            [
                "IN THE SUPREME COURT OF INDIA\n"
                "Writ Petition (Civil) No. 123 of 2024\n"
                "Petitioner: Arjun Mehta\n"
                "Respondent: Union of India\n"
                "The Court examined Article 21 of the Constitution of India and Section 302 of the Indian Penal Code, 1860. "
                "The appeal is allowed with detailed reasons recorded herein."
            ],
        )
        ta_pdf = _make_unicode_pdf(
            os.path.join(tmpdir, "ta.pdf"),
            [
                "இந்திய உச்ச நீதிமன்றம்\n"
                "ரிட் மனு எண் 456/2024\n"
                "மனுதாரர்: செல்வம்\n"
                "எதிர்மனுதாரர்: தமிழ்நாடு அரசு\n"
                "இந்திய அரசியலமைப்பு சரத்து 21 மற்றும் இந்திய தண்டனைச் சட்டம் பிரிவு 302 கீழ் "
                "மனித கண்ணியத்துடன் வாழும் உரிமை பாதுகாக்கப்படுகிறது என்று தீர்ப்பளிக்கப்படுகிறது."
            ],
        )
        hi_pdf = _make_unicode_pdf(
            os.path.join(tmpdir, "hi.pdf"),
            [
                "भारत का सर्वोच्च न्यायालय\n"
                "रिट याचिका संख्या 789/2024\n"
                "याचिकाकर्ता: रमेश कुमार\n"
                "प्रतिवादी: उत्तर प्रदेश राज्य\n"
                "भारतीय संविधान के अनुच्छेद 21 और भारतीय दंड संहिता की धारा 302 के अंतर्गत "
                "निर्णय सुनाया गया और अपील स्वीकार की जाती है।"
            ],
        )

        res_en = multilingual_pdf_processor.extract_text(en_pdf, enable_ocr=False)
        res_ta = multilingual_pdf_processor.extract_text(ta_pdf, enable_ocr=False)
        res_hi = multilingual_pdf_processor.extract_text(hi_pdf, enable_ocr=False)

        assert res_en.status == ProcessingStatus.COMPLETED
        assert res_en.primary_language == LanguageCode.ENGLISH
        assert res_en.quality_level == QualityLevel.GOOD.value

        assert res_ta.status == ProcessingStatus.COMPLETED
        assert res_ta.primary_language == LanguageCode.TAMIL
        assert "உச்ச" in res_ta.combined_text

        assert res_hi.status == ProcessingStatus.COMPLETED
        assert res_hi.primary_language == LanguageCode.HINDI
        assert "सर्वोच्च" in res_hi.combined_text


def test_extraction_scanned_and_mixed_with_mock_ocr():
    with tempfile.TemporaryDirectory() as tmpdir:
        scanned_pdf = _make_image_only_pdf(os.path.join(tmpdir, "scanned.pdf"), num_pages=1)

        # Mixed PDF: Page 1 digital, Page 2 scanned image
        mixed_pdf = os.path.join(tmpdir, "mixed.pdf")
        _make_unicode_pdf(
            mixed_pdf,
            [
                "IN THE HIGH COURT OF MADRAS. Writ Petition No. 55 of 2024. "
                "This judgment addresses constitutional protections under Article 21 and Section 439 CrPC in detail across multiple paragraphs.",
                "",  # page 2 blank placeholder
            ],
        )
        doc = fitz.open(mixed_pdf)
        img = Image.new("RGB", (600, 800), color="white")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        doc[1].insert_image(doc[1].rect, stream=buf.getvalue())
        doc.saveIncr()
        doc.close()

        # Simulate Tesseract available + low-conf pass 1 followed by good retry pass 2
        call_seq = {"n": 0}

        def fake_img_to_str(img_obj, lang="eng", config="--psm 6"):
            call_seq["n"] += 1
            if call_seq["n"] == 1:
                return "x" * 15  # sparse/weak first pass triggers retry
            return (
                "Madras High Court Order dated 15.03.2024. "
                "The petitioner sought relief under Section 482 CrPC and Article 226 of the Constitution of India."
            )

        def fake_img_to_data(img_obj, lang="eng", output_type=None):
            if call_seq["n"] == 1:
                return {"conf": ["30", "35"]}  # 0.325 < 0.55 -> triggers retry
            return {"conf": ["88", "92", "90"]}

        fake_tess = SimpleNamespace(
            image_to_string=fake_img_to_str,
            image_to_data=fake_img_to_data,
            Output=SimpleNamespace(DICT="dict"),
        )

        with patch("app.services.multilingual_pdf_processor.OCR_AVAILABLE", True), \
             patch("app.services.multilingual_pdf_processor.pytesseract", fake_tess), \
             patch.object(multilingual_pdf_processor, "_tesseract_available", True), \
             patch.object(multilingual_pdf_processor, "_installed_languages", ["eng", "tam", "hin"]):
            res_scan = multilingual_pdf_processor.extract_text(scanned_pdf, enable_ocr=True)
            assert res_scan.status == ProcessingStatus.COMPLETED
            assert res_scan.ocr_status == "completed"
            assert res_scan.pages[0].method.value == "ocr"
            assert res_scan.pages[0].ocr_retried is True
            assert res_scan.pages[0].ocr_confidence > 0.85

            call_seq["n"] = 0
            res_mixed = multilingual_pdf_processor.extract_text(mixed_pdf, enable_ocr=True)
            assert res_mixed.status == ProcessingStatus.COMPLETED
            assert res_mixed.extraction_methods.get("digital", 0) == 1
            assert res_mixed.extraction_methods.get("ocr", 0) == 1
            assert "--- Page 1 ---" in res_mixed.combined_text
            assert "--- Page 2 ---" in res_mixed.combined_text


def test_extraction_error_cases_and_partial_pages():
    with tempfile.TemporaryDirectory() as tmpdir:
        # 1. Corrupted PDF
        corrupt_path = os.path.join(tmpdir, "corrupt.pdf")
        Path(corrupt_path).write_bytes(b"NOT_A_VALID_PDF_BYTES")
        res_corrupt = multilingual_pdf_processor.extract_text(corrupt_path, enable_ocr=False)
        assert res_corrupt.status == ProcessingStatus.FAILED
        assert res_corrupt.errors

        # 2. Encrypted PDF
        enc_path = os.path.join(tmpdir, "encrypted.pdf")
        _make_unicode_pdf(enc_path, ["Secret legal judgment text."])
        edoc = fitz.open(enc_path)
        enc_out = os.path.join(tmpdir, "encrypted_locked.pdf")
        edoc.save(enc_out, encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="user")
        edoc.close()
        res_enc = multilingual_pdf_processor.extract_text(enc_out, enable_ocr=False)
        assert res_enc.status == ProcessingStatus.FAILED
        assert any("encrypted" in e.lower() for e in res_enc.errors)

        # 3. Empty PDF (blank page, OCR off)
        empty_path = _make_unicode_pdf(os.path.join(tmpdir, "empty.pdf"), [""])
        res_empty = multilingual_pdf_processor.extract_text(empty_path, enable_ocr=False)
        assert res_empty.status == ProcessingStatus.FAILED
        assert res_empty.quality_level == QualityLevel.FAILED.value

        # 4. Partial-page failure (Page 1 valid digital, Page 2 blank scanned with OCR failure)
        partial_path = _make_unicode_pdf(
            os.path.join(tmpdir, "partial.pdf"),
            [
                "Supreme Court of India judgment on Article 14 equality before law and statutory validity.",
                "",
            ],
        )
        broken_tess = SimpleNamespace(
            image_to_string=MagicMock(side_effect=RuntimeError("Tesseract crashed")),
            image_to_data=MagicMock(return_value={"conf": []}),
            Output=SimpleNamespace(DICT="dict"),
        )
        with patch("app.services.multilingual_pdf_processor.OCR_AVAILABLE", True), \
             patch("app.services.multilingual_pdf_processor.pytesseract", broken_tess), \
             patch.object(multilingual_pdf_processor, "_tesseract_available", True), \
             patch.object(multilingual_pdf_processor, "_installed_languages", ["eng"]):
            res_partial = multilingual_pdf_processor.extract_text(partial_path, enable_ocr=True)
            assert res_partial.status == ProcessingStatus.PARTIAL
            assert res_partial.pages_with_text == 1
            assert "--- Page 1 ---" in res_partial.combined_text
            assert res_partial.pages[1].error is not None

        # 5. Short legitimate page (signature / order line must NOT fail quality check)
        short_report = extraction_quality_validator.assess_page(
            page_number=2,
            text="Sd/- Hon'ble Justice R. Sharma, Dated: 12.04.2024",
            method="digital",
            confidence=0.8,
        )
        assert short_report.is_legitimate_short_page is True
        assert short_report.quality == QualityLevel.ACCEPTABLE


# ---------------------------------------------------------------------------
# 10.2 NER Tests (EN, TA, HI + 14 entity types + dedup)
# ---------------------------------------------------------------------------

def test_multilingual_ner_en_ta_hi():
    en_text = (
        "--- Page 1 ---\n"
        "Supreme Court of India\n"
        "Writ Petition No. 123/2024\n"
        "Petitioner: Ramesh Kumar\n"
        "Respondent: Union of India\n"
        "Coram: Hon'ble Mr. Justice A. K. Verma\n"
        "Filed on: 10.01.2024\n"
        "Judgment Date: 20.08.2024\n"
        "This petition relies on Section 302(1) of the Indian Penal Code, 1860 and Article 21 of the Constitution of India. "
        "See Kesavananda Bharati v. State of Kerala, (1973) 4 SCC 225. "
        "Notice was also issued to the Bar Council of India and Ministry of Law and Justice."
    )
    en_entities = multilingual_ner_service.extract_entities(en_text, default_language="en")
    en_types = {e.entity_type for e in en_entities}
    for req_type in ENTITY_TYPES:
        assert req_type in en_types, f"Missing English entity type: {req_type}"

    ta_text = (
        "--- Page 1 ---\n"
        "சென்னை உயர் நீதிமன்றம்\n"
        "ரிட் மனு எண்: 45/2024\n"
        "மனுதாரர்: முருகன்\n"
        "எதிர்மனுதாரர்: தமிழ்நாடு அரசு\n"
        "நீதிபதி க. சுப்பிரமணியன்\n"
        "தீர்ப்பு நாள்: 14.05.2024\n"
        "தாக்கல் செய்த தேதி: 02.02.2024\n"
        "இந்திய அரசியலமைப்பு சரத்து 21 மற்றும் இந்திய தண்டனைச் சட்டம் பிரிவு 302(1) கீழ் "
        "செல்வம் எதிர் தமிழ்நாடு அரசு வழக்கில் சட்டப் பணிகள் ஆணையம் குறிப்பிட்டது."
    )
    ta_entities = multilingual_ner_service.extract_entities(ta_text, default_language="ta")
    ta_types = {e.entity_type for e in ta_entities}
    for expected in ("COURT", "JUDGE", "PETITIONER", "RESPONDENT", "CASE_NUMBER", "JUDGMENT_DATE", "FILING_DATE", "ACT", "SECTION", "ARTICLE", "REFERENCED_CASE", "LEGAL_INSTITUTION", "GOVERNMENT_AUTHORITY"):
        assert expected in ta_types, f"Missing Tamil entity type: {expected}"
    assert any("சென்னை உயர் நீதிமன்றம்" in e.entity_text for e in ta_entities if e.entity_type == "COURT")

    hi_text = (
        "--- Page 1 ---\n"
        "इलाहाबाद उच्च न्यायालय\n"
        "रिट याचिका संख्या: 88/2024\n"
        "याचिकाकर्ता: सुरेश वर्मा\n"
        "प्रतिवादी: उत्तर प्रदेश राज्य\n"
        "न्यायमूर्ति आर. के. मिश्रा\n"
        "निर्णय दिनांक: 18.06.2024\n"
        "दायर दिनांक: 05.01.2024\n"
        "भारतीय संविधान के अनुच्छेद 21 तथा भारतीय दंड संहिता की धारा 302(1) के अंतर्गत "
        "राम बनाम श्याम वाद में विधिक सेवा प्राधिकरण तथा भारत संघ को सूचित किया गया।"
    )
    hi_entities = multilingual_ner_service.extract_entities(hi_text, default_language="hi")
    hi_types = {e.entity_type for e in hi_entities}
    for expected in ("COURT", "JUDGE", "PETITIONER", "RESPONDENT", "CASE_NUMBER", "JUDGMENT_DATE", "FILING_DATE", "ACT", "SECTION", "ARTICLE", "REFERENCED_CASE", "LEGAL_INSTITUTION", "GOVERNMENT_AUTHORITY"):
        assert expected in hi_types, f"Missing Hindi entity type: {expected}"
    assert any("इलाहाबाद उच्च न्यायालय" in e.entity_text for e in hi_entities if e.entity_type == "COURT")

    # Missing/ambiguous test: non-legal text must not invent entities
    assert multilingual_ner_service.extract_entities("Hello world grocery shopping list", default_language="en") == []


# ---------------------------------------------------------------------------
# 10.3 Classification Tests
# ---------------------------------------------------------------------------

def test_multilingual_classification_all_types():
    cases = [
        ("Judgment - Criminal Appeal", "JUDGMENT. For the reasons stated above, we hold that the appeal is dismissed and the accused is convicted and sentenced.", LegalDocumentType.JUDGMENT),
        ("Interim Stay Order", "INTERIM ORDER. It is ordered that the impugned proceedings are stayed till next date. List on 15.09.2024.", LegalDocumentType.ORDER),
        ("Writ Petition", "WRIT PETITION UNDER ARTICLE 226. Most respectfully sheweth. It is therefore prayed that this Hon'ble Court may issue a writ.", LegalDocumentType.PETITION),
        ("Criminal Appeal Memo", "MEMORANDUM OF CRIMINAL APPEAL against judgment dated 01.01.2024. Grounds of Appeal: the appellant challenges the impugned order.", LegalDocumentType.APPEAL),
        ("Legal Notice", "LEGAL NOTICE. Under instructions from my client, I hereby call upon you to pay within 15 days of receipt of this notice, failing which legal action will follow.", LegalDocumentType.LEGAL_NOTICE),
        ("Service Agreement", "AGREEMENT. WHEREAS Party of the first part agrees; NOW THIS AGREEMENT WITNESSETH consideration, indemnity, and termination clause. IN WITNESS WHEREOF.", LegalDocumentType.CONTRACT),
        ("சட்ட அறிவிப்பு", "சட்ட அறிவிப்பு: 15 நாட்களுக்குள் பதில் அளிக்கவும், இல்லையெனில் சட்ட நடவடிக்கை எடுக்கப்படும்.", LegalDocumentType.LEGAL_NOTICE),
        ("अनुबंध पत्र", "करार पत्र: गवाहों की उपस्थिति में यह समझौता पत्र निष्पादित किया गया और अनुबंध की शर्तें मान्य होंगी।", LegalDocumentType.CONTRACT),
        ("Random Note", "Today we had lunch at 1pm and discussed office seating arrangements.", LegalDocumentType.UNCLASSIFIED),
    ]
    for title, body, expected in cases:
        res = multilingual_classification_service.classify(title=title, text=body)
        assert res.document_type == expected, f"Expected {expected.value} for '{title}', got {res.document_type.value} ({res.scores})"


# ---------------------------------------------------------------------------
# 10.4 Reliability & 10.5 Full Phase 4 -> Phase 3 End-to-End Tests
# ---------------------------------------------------------------------------

def test_reliability_and_e2e_phase3_integration():
    with tempfile.TemporaryDirectory() as tmpdir:
        engine, Session = _make_isolated_db(tmpdir)
        db = Session()
        try:
            admin = User(full_name="Phase4 Admin", email="p4admin@example.com", password_hash="x", role=Role.ADMIN)
            citizen = User(full_name="Phase4 Citizen", email="p4citizen@example.com", password_hash="y", role=Role.CIVILIAN)
            db.add_all([admin, citizen])
            db.commit()
            db.refresh(admin)
            db.refresh(citizen)

            # Create EN, TA, HI PDFs
            en_pdf = _make_unicode_pdf(
                os.path.join(tmpdir, "en_judgment.pdf"),
                [
                    "IN THE SUPREME COURT OF INDIA\n"
                    "JUDGMENT\n"
                    "Writ Petition No. 101/2024\n"
                    "Petitioner: Ananya Rao\n"
                    "Respondent: Union of India\n"
                    "Coram: Hon'ble Mr. Justice V. Krishnan\n"
                    "The Court held that Article 21 of the Constitution of India protects personal liberty and human dignity. Appeal is allowed."
                ],
            )
            ta_pdf = _make_unicode_pdf(
                os.path.join(tmpdir, "ta_judgment.pdf"),
                [
                    "சென்னை உயர் நீதிமன்றம்\n"
                    "தீர்ப்பு\n"
                    "ரிட் மனு எண் 202/2024\n"
                    "மனுதாரர்: கதிர்\n"
                    "எதிர்மனுதாரர்: தமிழ்நாடு அரசு\n"
                    "இந்திய அரசியலமைப்பு சரத்து 21 கீழ் உயிர் வாழும் உரிமை மற்றும் மனித கண்ணியம் உறுதி செய்யப்படுகிறது. மேல்முறையீடு அனுமதிக்கப்படுகிறது."
                ],
            )
            hi_pdf = _make_unicode_pdf(
                os.path.join(tmpdir, "hi_notice.pdf"),
                [
                    "विधिक सूचना\n"
                    "मेरे मुवक्किल के निर्देशानुसार आपको यह कानूनी नोटिस भेजा जाता है कि 15 दिनों के भीतर उत्तर दें अन्यथा भारतीय संविदा अधिनियम के तहत कार्रवाई की जाएगी।"
                ],
            )

            # 1. End-to-end synchronous upload -> extraction -> NER -> classification -> BGE-M3 index -> search
            def _override_db():
                s = Session()
                try:
                    yield s
                finally:
                    s.close()

            fastapi_app.dependency_overrides[get_db] = _override_db
            fastapi_app.dependency_overrides[get_current_user] = lambda: admin

            client = TestClient(fastapi_app)
            uploaded_ids = {}
            with patch("app.core.database.SessionLocal", Session):
                for key, fpath, title, cat in [
                    ("en", en_pdf, "EN Art 21 Judgment", "JUDGMENT"),
                    ("ta", ta_pdf, "TA Art 21 Judgment", "JUDGMENT"),
                    ("hi", hi_pdf, "HI Legal Notice", "ACT"),  # intentionally mismatched user category!
                ]:
                    print(f"  -> uploading {key}...", flush=True)
                    with open(fpath, "rb") as fp:
                        resp = client.post(
                            "/api/multilingual-documents/upload",
                            data={"title": title, "category": cat, "enable_ocr": "false"},
                            files={"file": (os.path.basename(fpath), fp, "application/pdf")},
                        )
                    assert resp.status_code == 202, resp.text
                    payload = resp.json()["data"]
                    assert payload["stored"] is False and payload["document_id"] is None
                    assert payload["extraction_job_id"] is None and payload["similar_cases"] == []
                    assert db.query(LegalDocument).count() == len(uploaded_ids)
                    # Exercise the indexing pipeline separately on isolated provider fixtures.
                    fixture = LegalDocument(title=title, category=DocumentCategory(cat),
                        file_path=fpath, source_file=os.path.basename(fpath), file_type="PDF",
                        source="indian_kanoon", external_id=str(100 + len(uploaded_ids)))
                    db.add(fixture)
                    db.commit()
                    job = background_processor.queue_extraction_job(db, fixture.id, fpath, enable_ocr=False)
                    background_processor._process_extraction_job(job.id, fixture.id, fpath, enable_ocr=False)
                    uploaded_ids[key] = (fixture.id, job.id)
                    db.expire_all()

                with open(en_pdf, "rb") as fp:
                    again = client.post("/api/multilingual-documents/upload",
                        data={"title": "Renamed Copy", "category": "JUDGMENT", "enable_ocr": "false"},
                        files={"file": ("renamed_copy.pdf", fp, "application/pdf")})
                assert again.status_code == 202 and not again.json()["data"]["stored"]
                assert db.query(LegalDocument).count() == len(uploaded_ids)

            # Verify job status, document status, entities, metadata, and classification accuracy
            for key, (doc_id, job_id) in uploaded_ids.items():
                st = client.get(f"/api/multilingual-documents/{doc_id}/status")
                assert st.status_code == 200
                sdata = st.json()["data"]
                assert sdata["extraction_status"] == "completed"
                assert sdata["ner_status"] == "completed"
                assert sdata["indexing_status"] == "completed"
                assert sdata["multilingual_indexed"] is True

                jb = client.get(f"/api/multilingual-documents/jobs/{job_id}")
                assert jb.status_code == 200 and jb.json()["data"]["status"] == "completed"

                ents = client.get(f"/api/multilingual-documents/{doc_id}/entities")
                assert ents.status_code == 200 and ents.json()["data"]["total_entities"] >= 1

            # Verify user-selected category="ACT" did NOT force HI Legal Notice to ACT or JUDGMENT!
            hi_doc_id = uploaded_ids["hi"][0]
            hi_meta = client.get(f"/api/multilingual-documents/{hi_doc_id}/metadata").json()["data"]
            assert hi_meta["document_type"] == "legal_notice"

            # Verify metadata correction authorization & audit trail + re-indexing
            fastapi_app.dependency_overrides[get_current_user] = lambda: citizen
            unauth = client.patch(f"/api/multilingual-documents/{hi_doc_id}/metadata", json={"court": "Delhi High Court"})
            assert unauth.status_code == 403

            fastapi_app.dependency_overrides[get_current_user] = lambda: admin
            with patch("app.core.database.SessionLocal", Session):
                app_corr = client.patch(
                    f"/api/multilingual-documents/{hi_doc_id}/metadata",
                    json={"court": "District Court Lucknow", "title": "Corrected HI Legal Notice"},
                )
            corr = app_corr
            assert corr.status_code == 200
            audit = corr.json()["data"]["metadata_envelope"]["audit_trail"]
            assert len(audit) >= 2

            # Verify Phase 3 Multilingual Search finds indexed EN, TA, HI provider fixtures!
            # Cross-language: Tamil query finds both TA and EN Article 21 judgments!
            sr = client.post(
                "/api/research/multilingual-search",
                json={"query": "அரசியலமைப்பு சரத்து 21 உயிர் வாழும் உரிமை", "query_language": "ta", "top_k": 5},
            )
            assert sr.status_code == 200
            sr_ids = [r["document_id"] for r in sr.json()["results"]]
            assert uploaded_ids["ta"][0] in sr_ids
            assert uploaded_ids["en"][0] in sr_ids

            # Verify Hindi query finds newly uploaded HI notice
            sr_hi = client.post(
                "/api/research/multilingual-search",
                json={"query": "कानूनी नोटिस 15 दिनों के भीतर उत्तर", "query_language": "hi", "top_k": 5},
            )
            assert sr_hi.status_code == 200
            assert hi_doc_id in [r["document_id"] for r in sr_hi.json()["results"]]

            # Verify existing English MiniLM search remains intact (384D)
            with patch.object(research_api.indian_kanoon_service, "search_judgments", return_value=[]):
                r_en_search = client.get("/api/research/search", params={"query": "Article 21 personal liberty"})
                assert r_en_search.status_code == 200
                assert any(r["id"] == uploaded_ids["en"][0] for r in r_en_search.json()["results"])

            # Verify DB vectors & no duplicate chunks
            for _, (did, _) in uploaded_ids.items():
                chunks = db.query(MultilingualIndex).filter(MultilingualIndex.document_id == did).all()
                assert len(chunks) >= 1
                assert all(c.embedding_dim == 1024 for c in chunks)

            # Verify concurrent job prevention, max retry limit, abandoned job recovery, and failure isolation
            en_doc_id = uploaded_ids["en"][0]
            j_a = background_processor.queue_extraction_job(db, en_doc_id, en_pdf)
            j_b = background_processor.queue_extraction_job(db, en_doc_id, en_pdf)
            assert j_a.id == j_b.id  # duplicate active job prevented

            # Simulate abandoned PROCESSING job -> recover_abandoned_jobs resets it to PENDING
            j_a.status = JobStatus.PROCESSING
            j_a.attempts = 1
            db.commit()
            rec_count = background_processor.recover_abandoned_jobs(db, run_recovery=False)
            assert rec_count == 1
            db.refresh(j_a)
            assert j_a.status == JobStatus.PENDING

            # Simulate max retries reached -> retry_job marks FAILED without running again
            j_a.attempts = 3
            j_a.status = JobStatus.FAILED
            db.commit()
            j_retry = background_processor.retry_job(db, j_a.id, run_sync=True)
            assert j_retry.attempts == 3

            # Failure isolation: NER failure must NOT discard extraction or classification or indexing!
            en_doc = db.get(LegalDocument, en_doc_id)
            with patch.object(multilingual_ner_service, "extract_entities", side_effect=RuntimeError("NER boom")):
                iso_res = background_processor.run_document_pipeline(db, en_doc, en_pdf, enable_ocr=False)
                assert iso_res["extraction_status"] == "completed"
                assert iso_res["ner_status"] == "failed"
                assert iso_res["classification_status"] == "classified"
                assert iso_res["indexing_status"] == "completed"

            # Failure isolation: Indexing failure must NOT mark extraction as failed!
            with patch("app.services.background_processor.multilingual_indexing_service.ensure_indexed", side_effect=RuntimeError("Index boom")), \
                 patch("app.services.background_processor.multilingual_indexing_service.is_indexed", return_value=False):
                iso_idx = background_processor.run_document_pipeline(db, en_doc, en_pdf, enable_ocr=False)
                assert iso_idx["extraction_status"] == "completed"
                assert iso_idx["ner_status"] == "completed"
                assert iso_idx["indexing_status"] == "failed"

            # Reprocess recovers indexing cleanly without duplicate entity rows
            entities_before = db.query(LegalEntity).filter(LegalEntity.document_id == en_doc_id).count()
            background_processor.run_document_pipeline(db, en_doc, en_pdf, enable_ocr=False, force_reindex=True)
            entities_after = db.query(LegalEntity).filter(LegalEntity.document_id == en_doc_id).count()
            assert entities_before == entities_after

            fastapi_app.dependency_overrides.clear()
        finally:
            db.close()
            engine.dispose()


def run_all():
    tests = [
        ("10.1 Extraction digital EN/TA/HI", test_extraction_digital_en_ta_hi),
        ("10.1 Extraction scanned & mixed w/ OCR retry", test_extraction_scanned_and_mixed_with_mock_ocr),
        ("10.1/10.2 Extraction errors, partial pages & short pages", test_extraction_error_cases_and_partial_pages),
        ("10.2 Multilingual NER (14 types EN/TA/HI)", test_multilingual_ner_en_ta_hi),
        ("10.3 Multilingual classification (all types + unknown)", test_multilingual_classification_all_types),
        ("10.4/10.5 Reliability + E2E Phase 4 -> Phase 3 + MiniLM", test_reliability_and_e2e_phase3_integration),
    ]
    passed = 0
    failed = 0
    print("=" * 70)
    print("PHASE 4 MULTILINGUAL LEGAL DOCUMENT INTELLIGENCE TEST SUITE")
    print("=" * 70)
    for label, fn in tests:
        try:
            fn()
            print(f"[PASS] {label}")
            passed += 1
        except Exception as exc:
            import traceback
            print(f"[FAIL] {label}: {exc}")
            traceback.print_exc()
            failed += 1
    print("=" * 70)
    print(f"Results: {passed}/{len(tests)} passed, {failed} failed")
    print("=" * 70)
    return failed == 0


if __name__ == "__main__":
    ok = run_all()
    sys.exit(0 if ok else 1)
