"""Offline API characterization with synthetic candidates, never real client files."""
from unittest.mock import Mock, patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api import lawyer
from app.models.legal_document import LegalDocument, DocumentCategory
from app.services import hybrid_search, case_brief_service as briefs

def probe():
    app = FastAPI()
    app.include_router(lawyer.router)
    db = Mock()
    doc = LegalDocument(id=99, title="Synthetic unrelated matter", court="Test Court",
        category=DocumentCategory.JUDGMENT, year=2021, source="indian_kanoon", external_id="999",
        judgment_text="1. Counsel submitted that bail is granted.\n\n8. The petition is dismissed.")
    db.get.return_value = doc
    db.query.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = []
    for route in lawyer.router.routes:
        for dep in route.dependant.dependencies:
            app.dependency_overrides[dep.call] = (lambda: db) if dep.name=="db" else (lambda: Mock(id=1))
    client = TestClient(app)
    q="Commercial arbitration requires written consent"
    row=dict(id=99,doc_id="999",origin="local",similarity=98)
    with patch.object(hybrid_search,"retrieve",return_value=dict(results=[row],warnings=[],status="found")), \
         patch.object(hybrid_search,"evidence_document",return_value=doc), \
         patch.object(briefs,"get_by_external_id",return_value=doc), \
         patch.object(briefs.semantic_search_service,"search",return_value=[row]), \
         patch.object(lawyer.search_growth,"schedule"):
        for path,body,key in [("advanced-research",dict(query=q),"supporting_authorities"),
            ("argument-research",dict(argument=q),"court_submission_draft"),
            ("citation-finder",dict(proposition=q),"primary_authority"),
            ("case-similarity",dict(legal_issue=q,case_facts="Supplier denies consent"),"similar_cases"),
            ("case-brief/ik-999",None,"final_decision")]:
            resp=client.post("/lawyer/"+path,json=body) if body else client.get("/lawyer/"+path)
            print(path,resp.status_code,str(resp.json()["data"][key])[:155])

if __name__=="__main__":
    probe()
