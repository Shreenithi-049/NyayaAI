from unittest import TestCase
from unittest.mock import patch
from app.services import judicial_evidence as ev, hybrid_search
from app.services.argument_research_service import argument_research_service
from app.services.citation_service import citation_service
from app.models.legal_document import LegalDocument

class EvidenceTests(TestCase):
    def test_statutes(self):
        for text in ("Section 420 IPC","धारा ४२० IPC","பிரிவு 420 IPC"):
            self.assertEqual(ev.identities(text),["Indian Penal Code","Section 420"])
        self.assertIsNone(ev.passage("Section 34 IPC","Section 34 Arbitration Act"))
        self.assertIsNone(ev.passage("Section 34(2)","Section 34(3)"))
        self.assertIsNone(ev.passage("Section 34 IPC","Section 34 CPC. IPC governs another issue."))
        self.assertIsNone(ev.passage("Section 34 IPC","Section 34 BNS"))
        self.assertIsNone(ev.passage("Section 34","Section 34 CPC"))
        self.assertEqual(ev.provisions("CPC Order XXXIX Rules 1 and 2"),{("order","xxxix"),("rule","1"),("rule","2")})
        self.assertEqual(ev.identities("भारतीय संविदा अधिनियम धारा ७३"),["Indian Contract Act","Section 73"])

    def test_no_draft_from_retrieval_rank(self):
        q="written consent was required"
        for body,expected in [
            ("2. Bail is granted.",False),
            ("2. Counsel argued that written consent was required.",False),
            ("2. We hold that written consent was required only for this amendment.",False),
            ("2. We hold that written consent was not required.",False),
            ("We hold that written consent was required.",False),
            ("2. We hold that written consent was required.",True)]:
            doc=LegalDocument(id=1,title="Synthetic matter",court="Fixture",year=2020,
                citation="TEST 99",judgment_text="TEST 99\n\n"+body)
            result=dict(results=[dict(origin="local",id=1,similarity=100)]*2,warnings=[],status="found")
            with patch.object(hybrid_search,"retrieve",return_value=result),patch.object(hybrid_search,"evidence_document",return_value=doc):
                arg=argument_research_service.analyze(None,q)
                cite=citation_service.find(None,q)
                self.assertEqual(len(arg["supporting_authorities"]),int(expected),body)
                self.assertEqual(bool(cite["primary_authority"]),expected)
                self.assertEqual("TEST 99" in arg["court_submission_draft"],expected)
                if expected:
                    self.assertEqual(cite["primary_authority"]["relevant_paragraph"],2)
                    doc.citation="MISSING"
                    self.assertIsNone(citation_service.find(None,q)["primary_authority"])

    def test_order(self):
        self.assertEqual(ev.disposition("Counsel submitted bail is granted. The appeal is partly allowed."),"The appeal is partly allowed.")
        self.assertFalse(ev.disposition("The petition was dismissed by the court below."))
        self.assertFalse(ev.disposition("Counsel submitted that the petition is allowed."))

    def test_draft_rechecks_source(self):
        item = dict(relevant_paragraph=dict(number=5,text="Text",relationship="supporting"),
                    source_citation=dict(case_name="Unrelated",reader_id=1,paragraph_number=5),
                    case_name="Original",citation="TEST 22",reason="Text")
        self.assertNotIn("TEST 22",argument_research_service._submission([item]))

    def test_brief_and_account_boundaries(self):
        from types import SimpleNamespace
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from sqlalchemy import create_engine
        from sqlalchemy.orm import Session
        from sqlalchemy.pool import StaticPool
        from app.api import lawyer
        from app.middleware.auth import get_current_user
        from app.models.legal_entity import LegalEntity
        from app.models.legal_document import DocumentCategory
        engine = create_engine("sqlite://",connect_args={"check_same_thread":False},poolclass=StaticPool)
        self.addCleanup(engine.dispose)
        for model in (LegalDocument, LegalEntity, lawyer.LawyerAnalysisResult):
            model.__table__.create(engine)
        with Session(engine) as db:
            db.add_all([LegalDocument(id=1,title="Private",uploaded_by="other@example.test",
                source_file="private.pdf",category=DocumentCategory.JUDGMENT,judgment_text="Restricted text"),
                LegalDocument(id=2,title="Synthetic order",source_file="fixture",
                source="indian_kanoon",external_id="1234",category=DocumentCategory.JUDGMENT,
                judgment_text="Fixture Court. The appeal is dismissed.")])
            db.flush()
            db.add_all([LegalEntity(document_id=2,entity_type="COURT",entity_text="Fixture Court"),
                        LegalEntity(document_id=1,entity_type="PARTY",entity_text="Restricted")])
            db.commit()
        app = FastAPI()
        app.include_router(lawyer.router)
        def sessions():
            with Session(engine) as db:
                yield db
        app.dependency_overrides[lawyer.get_db] = sessions
        user = SimpleNamespace(id=11,role=lawyer.Role.CIVILIAN)
        app.dependency_overrides[get_current_user] = lambda: user
        with TestClient(app) as client:
            for role in [lawyer.Role.CIVILIAN,lawyer.Role.JUDGE]:
                user.role=role
                self.assertEqual(client.get("/lawyer/recent").status_code,403)
                self.assertEqual(client.get("/lawyer/case-brief/1234").status_code,403)
            user.role=lawyer.Role.LAWYER
            self.assertEqual(client.get("/lawyer/case-brief/1").status_code,404)
            brief=client.get("/lawyer/case-brief/1234").json()["data"]
            self.assertEqual([e["value"] for e in brief["entities"]],["Fixture Court"])
            self.assertEqual(brief["final_decision"],"The appeal is dismissed.")
            recent=client.get("/lawyer/recent").json()
            self.assertEqual(len(recent),1)
            self.assertEqual(set(recent[0]),{"created","type"})
            with Session(engine) as db:
                db.add(LegalDocument(id=1234,title="Different order",source_file="fixture2",
                    source="indian_kanoon",external_id="5678",category=DocumentCategory.JUDGMENT,
                    judgment_text="The appeal is allowed."))
                db.commit()
            self.assertEqual(client.get("/lawyer/case-brief/1234").status_code,409)
            for prefix,expected in [("local","Different order"),("ik","Synthetic order")]:
                data=client.get("/lawyer/case-brief/"+prefix+"-1234").json()["data"]
                self.assertEqual(data["case_information"]["case_name"],expected)
            user.id=12
            self.assertEqual(client.get("/lawyer/recent").json(),[])

    def test_lawyer_follow_up_filters_unsupported_sources(self):
        from app.services import citizen_chat_service as chat
        request=chat.CitizenChatRequest(question="Which evidence?",history=[
            dict(role="user",content="Dispute about written consent"),
            dict(role="assistant",content="What did the record show?")])
        plan=chat.AssistantPlan(intent="legal",language="en",query="written consent",reply="",
                                mixed=False,topics=[],related_query="",guidance="",suggestions=[])
        sources=[chat.ChatSource(id=key,title="Fixture",court=None,citation=None,url=None,excerpt=body)
                 for key,body in [("S1","The record shows written consent."),("S2","Bail was granted.")]]
        answer=chat.LegalAnswer(paragraphs=[
            dict(text="Check the written consent.",source_ids=["S1"],quotes=[sources[0].excerpt]),
            dict(text="Unrelated.",source_ids=["S2"],quotes=[sources[1].excerpt])])
        with patch.object(chat,"_retrieve_sources",return_value=sources), patch.object(
                chat,"generate_chat_output",side_effect=[plan,answer]) as generate:
            response=chat.answer_turn(None,request,"LAWYER")
            sent=generate.call_args_list[1].args[1]
            self.assertEqual(sent["history"][0]["content"],request.history[0].content)
            self.assertIn("professional_instructions",sent)
            self.assertEqual([s["id"] for s in sent["evidence"]],["S1"])
            self.assertEqual([p.text for p in response.paragraphs],["Check the written consent."])
