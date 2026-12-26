import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api import citizen_chat
from app.middleware.auth import get_current_user
from app.models.legal_document import DocumentCategory, LegalDocument
from app.models.multilingual_index import MultilingualIndex
from app.models.user import Role
from app.schemas.citizen_chat import CitizenChatRequest
from app.services import citizen_chat_service as service
from app.services.chat_model_service import ChatModelOverloaded, ChatModelQuotaExceeded, ChatModelThrottled, ChatModelUnavailable, generate_chat_output


class CitizenChatTests(unittest.TestCase):
    def test_guidance_survives_bounded_empty_search_and_filters_links(self):
        plan = service.AssistantPlan(
            intent="legal", language="en", mixed=True, topics=["reader", "citation"],
            reply="Open the reader.", guidance="Check the condition of the tree.",
            suggestions=[], query="falling tree", related_query="property damage",
        )
        with patch.object(service, "generate_chat_output", return_value=plan), patch.object(
            service, "_retrieve_sources", return_value=[]
        ) as search:
            response = service.answer_turn(None, CitizenChatRequest(question="Tree damage and Module 2"))
        self.assertEqual(search.call_count, 2)
        self.assertTrue(search.call_args.kwargs["local_only"])
        self.assertEqual(response.status, "limited")
        self.assertIn("tree", response.paragraphs[1].text)
        self.assertNotIn("/lawyer/citation-finder", response.links.values())
        self.assertFalse(response.sources)

    def test_real_id_with_fabricated_quote_is_rejected(self):
        plan = service.TurnPlan(intent="legal", language="en", query="appeal", reply="")
        source = service.ChatSource(id="S1", title="Record", court=None, citation=None, url=None,
                                    excerpt="The appeal was dismissed.")
        answer = service.LegalAnswer(paragraphs=[
            dict(text="Allowed", source_ids=["S1"], quotes=["The appeal was allowed."]),
            dict(text="Dismissed", source_ids=["S1"], quotes=[source.excerpt]),
        ])
        with patch.object(service, "generate_chat_output", side_effect=[plan, answer]), patch.object(
            service, "_retrieve_sources", return_value=[source]
        ):
            response = service.answer_turn(None, CitizenChatRequest(question="Outcome?"))
        self.assertEqual([p.text for p in response.paragraphs], ["Dismissed"])
        self.assertEqual(response.sources[0].quotes, [source.excerpt])

    def test_mixed_language_guidance_uses_local_translation(self):
        with patch("app.services.cached_translation_service.translation_service.translate_batch",
                   return_value=["सामान्य जानकारी"]) as translate:
            self.assertEqual(service._localize_guidance("General information", "hi"), "सामान्य जानकारी")
            self.assertEqual(service._localize_guidance("தமிழ்", "ta"), "தமிழ்")
            translate.assert_called_once()

    def test_assistant_role_from_auth_only(self):
        app = FastAPI()
        app.include_router(citizen_chat.router)
        app.dependency_overrides[citizen_chat.get_db] = lambda: None
        client = TestClient(app)
        with patch.object(service, "generate_chat_output", side_effect=ChatModelUnavailable):
            for role, path in [(Role.CIVILIAN, "/citizen/legal-research"), (Role.LAWYER, "/lawyer/citation-finder"),
                               (Role.JUDGE, "/judge/judgment-comparison"), (Role.POLICE, None)]:
                app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=99, role=role)
                res = client.post("/citizen/assistant", json={"question": "My dashboard features", "role": "LAWYER"})
                if path:
                    self.assertIn(path, res.json()["links"].values())
                else:
                    self.assertEqual(res.status_code, 403)

    def test_general_questions_bypass_retrieval(self):
        with patch.object(service, "generate_chat_output", side_effect=[
            service.TurnPlan(intent="general", language="en", query="", reply="An explanation of AI."),
            service.TurnPlan(intent="general", language="en", query="", reply="An explanation of tides."),
        ]), patch.object(service, "_retrieve_sources") as retrieve:
            first = service.answer_turn(None, CitizenChatRequest(question="What is AI?"))
            second = service.answer_turn(None, CitizenChatRequest(question="Why do tides occur?"))
        retrieve.assert_not_called()
        self.assertEqual(first.status, "general")
        self.assertNotEqual(first.paragraphs[0].text, second.paragraphs[0].text)

    def test_follow_up_uses_history_and_passes_only_known_citations(self):
        request = CitizenChatRequest(question="What remedies are available?", history=[
            {"role": "user", "content": "What is encroachment?"},
            {"role": "assistant", "content": "We are discussing a property boundary."},
        ])
        source = service.ChatSource(
            id="S1", title="Example A v B", court="Example Court", citation="Example 1",
            url=None, excerpt="A passage supplied to the model.",
        )
        outputs = [
            service.TurnPlan(intent="legal", language="ta", query="property encroachment remedies", reply=""),
            service.LegalAnswer(paragraphs=[
                {"text": "Supported text", "source_ids": ["S1"], "quotes": [source.excerpt]},
                {"text": "Invented citation", "source_ids": ["S2"], "quotes": [source.excerpt]},
                {"text": "Unsupported claim", "source_ids": [], "quotes": []},
            ]),
        ]
        with patch.object(service, "generate_chat_output", side_effect=outputs) as model, patch.object(
            service, "_retrieve_sources", return_value=[source],
        ) as retrieve, patch("app.services.cached_translation_service.translation_service.translate_batch",
                             return_value=["ஆதாரமுள்ள உரை"]):
            response = service.answer_turn(None, request)
        self.assertEqual(model.call_args_list[0].args[1]["history"][0]["content"], "What is encroachment?")
        retrieve.assert_called_once_with(None, "property encroachment remedies")
        self.assertEqual(model.call_args_list[1].args[1]["evidence"][0]["excerpt"], source.excerpt)
        self.assertEqual(response.language, "ta")
        self.assertEqual(response.paragraphs[0].text, "ஆதாரமுள்ள உரை")
        self.assertEqual(len(response.paragraphs), 1)
        self.assertEqual(response.sources[0].citation, "Example 1")

    def test_weak_evidence_and_retrieval_failure(self):
        plan = service.TurnPlan(intent="legal", language="hi", query="property law", reply="")
        request = CitizenChatRequest(question="संपत्ति कानून क्या है?")
        with patch.object(service, "generate_chat_output", return_value=plan) as model, patch.object(
            service, "_retrieve_sources", side_effect=[[], RuntimeError()],
        ):
            limited = service.answer_turn(None, request)
            unavailable = service.answer_turn(None, request)
        self.assertEqual((limited.status, limited.language), ("limited", "hi"))
        self.assertEqual(unavailable.status, "unavailable")
        self.assertEqual(model.call_count, 2)

    def test_chat_evidence_excludes_uploads_and_low_scores(self):
        engine = create_engine("sqlite:///:memory:")
        LegalDocument.__table__.create(engine)
        MultilingualIndex.__table__.create(engine)
        with Session(engine) as db:
            docs = [
                LegalDocument(title=title, source_file=title, file_path=title,
                              category=DocumentCategory.JUDGMENT, uploaded_by=uploader)
                for title, uploader in [("Public", None), ("Upload", "someone@example.test"), ("Weak", None)]
            ]
            db.add_all(docs)
            db.flush()
            db.add_all([
                MultilingualIndex(document_id=doc.id, chunk_index=0, model_name="test-model",
                                  document_language="en", embedding_vector="[]", content_hash="hash",
                                  chunk_text="An actual passage. More relevant evidence beyond the snippet.")
                for doc in docs
            ])
            hits = [
                {"document_id": doc.id, "title": doc.title, "similarity_score": score,
                 "matched_chunk_index": 0, "model_name": "test-model", "matched_snippet": "An actual passage."}
                for doc, score in zip(docs, [0.98, 0.98, 0.01])
            ]
            with patch.object(service.multilingual_search_service, "search", return_value={"results": hits}):
                sources = service._retrieve_sources(db, "legal question")
        self.assertEqual([source.title for source in sources], ["Public"])
        self.assertIn("More relevant evidence", sources[0].excerpt)

    def test_provider_adapter_validates_structured_output(self):
        result = httpx.Response(200, json={
            "status": "completed",
            "output": [{"type": "message", "content": [{
                "type": "output_text",
                "text": '{"intent":"general","language":"en","query":"","reply":"Example"}',
            }]}],
        }, request=httpx.Request("POST", "https://api.openai.com/v1/responses"))
        with patch("app.services.chat_model_service.get_settings") as settings, patch(
            "app.services.chat_model_service.httpx.post", return_value=result,
        ) as post:
            settings.return_value.OPENAI_API_KEY.get_secret_value.return_value = "test-key"
            settings.return_value.CITIZEN_CHAT_MODEL = "test-model"
            settings.return_value.CITIZEN_CHAT_TIMEOUT_SECONDS = 20
            plan = generate_chat_output("instructions", {"question": "Hello"}, service.TurnPlan, 400)
        self.assertEqual(plan.reply, "Example")
        payload = post.call_args.kwargs["json"]
        self.assertFalse(payload["store"])
        self.assertTrue(payload["text"]["format"]["strict"])
        self.assertEqual(payload["max_output_tokens"], 400)

    def test_gemini_adapter_validates_structured_output(self):
        result = httpx.Response(200, json={"candidates": [{
            "finishReason": "STOP",
            "content": {"parts": [
                {"thought": True, "text": "Ignore this part."},
                {"text": '{"intent":"general","language":"en","query":"","reply":"Example"}'},
            ]},
        }]}, request=httpx.Request("POST", "https://generativelanguage.googleapis.com/"))
        with patch("app.services.chat_model_service.get_settings") as settings, patch(
            "app.services.chat_model_service.httpx.post", return_value=result,
        ) as post:
            settings.return_value.CITIZEN_CHAT_PROVIDER = "gemini"
            settings.return_value.GEMINI_API_KEY.get_secret_value.return_value = "test-key"
            settings.return_value.CITIZEN_CHAT_MODEL = ""
            settings.return_value.CITIZEN_CHAT_TIMEOUT_SECONDS = 20
            plan = generate_chat_output("instructions", {"question": "Hello"}, service.TurnPlan, 400)
        self.assertEqual(plan.reply, "Example")
        self.assertIn("/gemini-3.8-flash:generateContent", post.call_args.args[0])
        self.assertEqual(post.call_args.kwargs["headers"], {"x-goog-api-key": "test-key"})
        self.assertEqual(post.call_args.kwargs["json"]["generationConfig"]["responseMimeType"], "application/json")

    def test_gemini_retries_unavailable_once(self):
        unavailable = httpx.Response(503)
        ok = httpx.Response(200, json={"candidates": [{
            "finishReason": "STOP",
            "content": {"parts": [
                {"text": '{"intent":"general","language":"en","query":"","reply":"Example"}'},
            ]},
        }]}, request=httpx.Request("POST", "https://generativelanguage.googleapis.com/"))
        with patch("app.services.chat_model_service.get_settings") as settings, patch(
            "app.services.chat_model_service.httpx.post", side_effect=[unavailable, ok, unavailable, unavailable],
        ) as post, patch("app.services.chat_model_service.sleep") as delay:
            settings.return_value.CITIZEN_CHAT_PROVIDER = "gemini"
            settings.return_value.CITIZEN_CHAT_TIMEOUT_SECONDS = 20
            plan = generate_chat_output("instructions", {}, service.TurnPlan, 400)
            self.assertEqual(plan.reply, "Example")
            with self.assertRaises(ChatModelOverloaded):
                generate_chat_output("instructions", {}, service.TurnPlan, 400)
        self.assertEqual(post.call_count, 4)
        self.assertEqual(delay.call_count, 2)

    def test_provider_distinguishes_quota_from_transient_throttling(self):
        with patch("app.services.chat_model_service.get_settings") as settings, patch(
            "app.services.chat_model_service.httpx.post",
        ) as post:
            settings.return_value.CITIZEN_CHAT_TIMEOUT_SECONDS = 20
            for code, expected in [
                ("insufficient_quota", ChatModelQuotaExceeded),
                ("project_spend_limit_exceeded", ChatModelQuotaExceeded),
                ("rate_limit_exceeded", ChatModelThrottled),
            ]:
                post.return_value = httpx.Response(429, json={"error": {"code": code}})
                with self.subTest(code=code), self.assertRaises(expected):
                    generate_chat_output("instructions", {}, service.TurnPlan, 400)

    def test_route_authentication_validation_and_provider_errors(self):
        app = FastAPI()
        app.include_router(citizen_chat.router, prefix="/api")
        app.dependency_overrides[citizen_chat.get_db] = lambda: None
        client = TestClient(app)
        path = "/api/citizen/chat"
        self.assertEqual(client.post(path, json={"question": "Hello"}).status_code, 403)
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=1, role=Role.LAWYER)
        self.assertEqual(client.post(path, json={"question": "Hello"}).status_code, 403)
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=2, role=Role.CIVILIAN)
        bad = {"question": "Hello", "history": [{"role": "assistant", "content": "Oops"}]}
        self.assertEqual(client.post(path, json=bad).status_code, 422)
        with patch.object(citizen_chat, "_check_rate_limit", Mock()), patch.object(
            citizen_chat, "answer_turn", side_effect=[ChatModelThrottled(), ChatModelUnavailable()],
        ):
            self.assertEqual(client.post(path, json={"question": "Hello"}).status_code, 429)
            self.assertEqual(client.post(path, json={"question": "Hello"}).status_code, 503)


if __name__ == "__main__":
    unittest.main()
