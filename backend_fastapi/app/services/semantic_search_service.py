import json
import numpy as np

from sqlalchemy.orm import Session

from app.models.legal_document import LegalDocument
from app.repositories.document_repository import searchable_source
from app.services.multilingual_indexing_service import multilingual_indexing_service as bge_index
from app.services.query_intelligence import understand, rank
from app.services.multilingual_search_service import multilingual_search_service
from app.services.legal_document_presentation import clean_overview
from app.services.document_display_type import display_document_type

from app.services.embedding_service import EmbeddingService

from app.services.decision_support_service import decision_support_service



class SemanticSearchService:


    def __init__(self):

        self.embedding_service = EmbeddingService()



    def cosine_similarity(
        self,
        vec1,
        vec2
    ):

        vec1 = np.array(vec1)
        vec2 = np.array(vec2)


        if (
            np.linalg.norm(vec1) == 0
            or np.linalg.norm(vec2) == 0
        ):

            return 0



        similarity = (

            np.dot(vec1, vec2)

            /

            (
                np.linalg.norm(vec1)
                *
                np.linalg.norm(vec2)
            )

        )


        return float(similarity)





    # ==========================================
    # LEGAL RESEARCH SEARCH
    # Used by ResearchPage
    # ==========================================

    def search(self, db: Session, query: str, top_k: int = 5, **filters):
        return self.retrieve(db, query, top_k, **filters)["results"]

    def retrieve(self, db, query, top_k=10, **filters):
        courts = [c for c, in db.query(LegalDocument.court).filter(searchable_source()).distinct()]
        plan = understand(query, courts, **filters)
        if plan.ambiguous:
            return {"results": [], "status": "clarify", "strategy": plan.strategy}
        mini = {}
        if plan.query.isascii():
            try:
                vector = self.embedding_service.embed(plan.query)
            except (RuntimeError, ValueError, OSError):
                vector = []
            if vector:
                for doc_id, embedding in db.query(LegalDocument.id, LegalDocument.embedding).filter(
                    searchable_source(), LegalDocument.embedding.isnot(None)
                ).yield_per(128):
                    try:
                        value = self.cosine_similarity(vector, json.loads(embedding))
                        if np.isfinite(value):
                            mini[doc_id] = float(value)
                    except (ValueError, TypeError):
                        continue
        try:
            payload = multilingual_search_service.search(db, query, top_k=top_k, official_only=True,
                                                         plan=plan, mini=mini)
        except (RuntimeError, OSError):
            if not mini:
                raise
            payload = {"results": [], "strategy": plan.strategy, "status": "modelUnavailable"}
        rows = payload["results"]
        # Exact identifier fallback still requires a complete stored index.
        if not rows:
            candidates = list(rows)
            seen = {r["document_id"] for r in rows}
            for doc in db.query(LegalDocument).filter(searchable_source()).yield_per(64):
                if doc.id in seen:
                    continue
                cat = doc.category.value if doc.category else None
                candidates.append({
                    "document_id": doc.id, "doc_id": doc.external_id or f"local-{doc.id}",
                    "external_id": doc.external_id, "title": doc.title, "category": cat,
                    "court": doc.court, "year": doc.year, "citation": doc.citation,
                    "source_url": doc.document_url or doc.source, "source": doc.source,
                    "header": (doc.judgment_text or doc.extracted_text or "")[:1400],
                    "display_document_type": display_document_type(doc.title, cat, doc.document_type, doc.court),
                    "description": clean_overview(doc.description, doc.title),
                    "summary": clean_overview(doc.summary, doc.title),
                })
            rows = rank(plan, candidates, top_k, mini,
                        eligible=lambda r: bge_index.is_indexed(db, r["document_id"]))
        for row in rows:
            row.pop("header", None)
            row["id"] = row["document_id"]
            row["similarity"] = row.get("similarity_percent", round(mini.get(row["id"], 0) * 100, 2))
            row["description"] = row.get("matched_snippet") or row.get("description")
        payload["results"] = rows
        if payload["status"] != "modelUnavailable":
            payload["status"] = "found" if rows else "insufficient"
        return payload

    def search_similar_documents(
        self,
        db: Session,
        embedding,
        current_document_id: int,
        top_k: int = 5
    ):



        documents = db.query(

            LegalDocument

        ).filter(

            searchable_source(),
            LegalDocument.embedding.isnot(None),

            LegalDocument.id != current_document_id

        ).all()




        results = []



        for doc in documents:


            try:


                stored_embedding = json.loads(

                    doc.embedding

                )


                similarity = self.cosine_similarity(

                    embedding,

                    stored_embedding

                )


            except Exception:

                continue




            if not np.isfinite(similarity) or similarity < .40:
                continue
            if not bge_index.is_indexed(db, doc.id):
                continue
            decision = decision_support_service.analyze(

                doc,

                doc.title

            )




            results.append(

                {

                    "id": doc.id,

                    "title": doc.title,


                    "category":

                        doc.category.value
                        if doc.category
                        else None,


                    "year": doc.year,


                    "court": doc.court,


                    "citation": doc.citation,


                    "summary": doc.summary,


                    "similarity":

                        round(

                            similarity * 100,

                            2

                        ),



                    "match_reason":

                        self.generate_reason(

                            similarity,

                            doc

                        ),



                    "decision_support":

                        decision

                }

            )




        results.sort(

            key=lambda x:x["similarity"],

            reverse=True

        )



        return results[:top_k]







    def generate_reason(

        self,

        score,

        doc=None

    ):


        if score >= 0.85:

            return (

                "Highly similar legal matter based on "
                "facts, legal principles and judicial reasoning."

            )


        elif score >= 0.70:

            return (

                "Related legal issue found with similar "
                "arguments and statutory interpretation."

            )


        elif score >= 0.50:

            return (

                "Moderately related case based on "
                "legal context and concepts."

            )


        else:

            return (

                "Contains some related legal concepts "
                "but limited similarity."

            )





semantic_search_service = SemanticSearchService()
