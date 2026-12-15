"""Real held-out judgments and rasterized PDF through the local application. No raw outputs saved."""
import json
import os
import tempfile
from pathlib import Path
from time import perf_counter


def run():
    import fitz
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from types import SimpleNamespace
    from app.api import documents, module2
    from app.core.database import get_db, Base
    from app.middleware.auth import get_current_user
    from app.models.legal_document import LegalDocument, DocumentCategory
    from app.models.user import Role
    from app.services.multilingual_pdf_processor import multilingual_pdf_processor

    items = json.loads(Path("module2_local/InRhetoricalRoles/test.json").read_bytes())
    report = {}
    with tempfile.TemporaryDirectory() as temp:
        from sqlalchemy.pool import StaticPool
        db = create_engine("sqlite://",poolclass=StaticPool,connect_args={"check_same_thread":False})
        Base.metadata.create_all(db)
        sessions = sessionmaker(bind=db)
        def session():
            with sessions() as s:
                yield s
        clientapp = FastAPI()
        for router in (documents.router,module2.router):
            clientapp.include_router(router,prefix="/api")
        clientapp.dependency_overrides[get_db]=session
        clientapp.dependency_overrides[get_current_user]=lambda:SimpleNamespace(
            id=7,email="review@example.com",role=Role.LAWYER)
        cases = {5:"petition is allowed",44:"petition is rejected",34:"appeals are accordingly dismissed"}
        with sessions() as s:
            for n in cases:
                s.add(LegalDocument(id=n,title="Judgment",source_file=f"test-{n}.json",document_type="judgment",
                    category=DocumentCategory.JUDGMENT,file_type="JSON",judgment_text=items[n]["data"]["text"]))
            s.commit()
        try:
            with TestClient(clientapp) as client:
                for n,target in cases.items():
                    raw = items[n]["data"]["text"].strip()
                    endpoint = f"/api/documents/{n}/intelligence"
                    start = perf_counter()
                    response = client.post(endpoint,json={})
                    response.raise_for_status()
                    result = response.json()
                    elapsed = perf_counter()-start
                    assert result["mode"]=="hybrid"
                    assert all(raw[r["start"]:r["end"]]==r["text"] for r in result["sources"].values())
                    assert all(raw[e["start"]:e["end"]]==e["text"] for e in result["entities"])
                    question = client.post(endpoint,json={"question":"What was the final decision?"}).json()
                    decision_hit = any(target in r["text"].lower() for r in question["matches"].values())
                    references = [v["value"] for v in items[n]["annotations"][0]["result"] if "RPC" in v["value"]["labels"]]
                    report[n] = dict(seconds=round(elapsed,2),characters=len(raw),entities=len(result["entities"]),
                        sections={key:len(value) for key,value in result["sections"].items()},
                        role_predictions=sum("predicted_role" in r for r in result["sources"].values()),
                        explanation_items=len(result["explanation"]),decision_hit=decision_hit,
                        target_in_rpc=any(target in v["text"].lower() for v in references),
                        offsets_verified=True)
                    print(n,report[n],flush=True)
                target = cases[5]
                sentence = next(v["value"]["text"].strip() for v in items[5]["annotations"][0]["result"]
                                if target in v["value"]["text"].lower())
                with fitz.open() as textpdf,fitz.open() as scan:
                    source = textpdf.new_page(width=450,height=200)
                    source.insert_text((30,50),"JUDGMENT",fontsize=18)
                    source.insert_text((30,110),sentence,fontsize=16)
                    raster = source.get_pixmap(dpi=200)
                    page = scan.new_page(width=450,height=200)
                    page.insert_image(page.rect,pixmap=raster)
                    assert not page.get_text().strip()
                    pdf = scan.tobytes(deflate=True)
                scanpath = Path(temp)/"scan.pdf"
                scanpath.write_bytes(pdf)
                extracted = multilingual_pdf_processor.extract_text(str(scanpath))
                assert extracted.ocr_status=="completed" and target in extracted.combined_text.lower()
                upload = client.post("/api/documents/upload",files={"file":("scan.pdf",pdf,"application/pdf")},
                                     data={"category":"JUDGMENT","title":"Judgment"})
                upload.raise_for_status()
                body = upload.json()["data"]
                assert body["ocr_pages"]==[1] and target in body["review_text"].lower()
                assert not body["stored"]
                with sessions() as s:
                    before = s.query(module2.Analysis).count()
                private = client.post("/api/documents/intelligence/private",
                    json={"text":body["review_text"],"title":"Judgment","category":"JUDGMENT","ocr":True})
                private.raise_for_status()
                data = private.json()
                assert private.headers["cache-control"]=="no-store"
                assert data["method"]=="ocr" and data["mode"]=="hybrid"
                assert any(target in data["sources"][k]["text"].lower() for k in data["sections"]["decision"])
                with sessions() as s:
                    assert s.query(module2.Analysis).count()==before and s.query(LegalDocument).count()==len(cases)
                report["scan"] = {"input":"rasterized English ruling excerpt from test index 5",
                    "status":extracted.ocr_status,"original_page":1,"decision_recovered":True,
                    "new_private_records":0}
        finally:
            db.dispose()
    Path("../docs/module2/results/document-review.json").write_text(json.dumps(report,indent=2))
    print("English scan and no-store review passed")
    assert all(report[n]["decision_hit"] for n in cases)


if __name__=="__main__":
    os.environ.update(HF_HUB_OFFLINE="1",OMP_NUM_THREADS="2",MKL_NUM_THREADS="2",IK_INTERACTIVE_BUDGET_PAISE="0")
    run()
