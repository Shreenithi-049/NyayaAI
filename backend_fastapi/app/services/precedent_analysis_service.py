"""Precedent retrieval and explainable ranking over the existing repository."""

import re
from typing import Any

from sqlalchemy.orm import Session

from app.models.legal_document import LegalDocument
from app.services import hybrid_search


class PrecedentAnalysisService:
    def analyze(self, db: Session, issue: str, top_k: int = 10) -> dict[str, Any]:
        payload = hybrid_search.retrieve(db, issue, kind="judgment", limit=top_k)
        results = payload["results"][:top_k]
        precedents = []
        bodies = {}
        for result in results:
            document = hybrid_search.evidence_document(db, result)
            if not document:
                continue
            bodies[result["id"]] = document.judgment_text or ""
            precedents.append({
                **result,
                "external_id": document.external_id,
                "binding_strength": "related",
                "citation_relationship": "related",
                "ratio": self.extract_ratio(document),
                "important_observation": (document.court_reasoning or document.summary or "")[:500],
                "relevance_explanation": self.relevance_explanation(document, issue),
                "source_citation": {"case_name": document.case_name or document.title, "paragraph_number": None, "indian_kanoon_id": document.external_id, "link": document.document_url},
            })
        return {"warnings": payload["warnings"], "issue": issue, "precedents": precedents, "citation_graph": self.citation_graph(precedents, bodies)}

    def relevance_explanation(self, document, issue: str) -> list[str]:
        reasons = ["Retrieved by query similarity"]
        if document.acts_sections and any(token.lower() in document.acts_sections.lower() for token in re.findall(r"Article\s+\d+|Section\s+\d+", issue, re.I)):
            reasons.append("Same statutory provision")
        if "supreme court" in (document.court or "").lower(): reasons.append("Supreme Court authority")
        if "overruled" in (document.judgment_text or "").lower(): reasons.append("Warning: may no longer represent current law")
        return reasons

    @staticmethod
    def extract_ratio(document) -> str:
        return (document.court_reasoning or document.final_decision or document.summary or "No ratio available.")[:900]

    @staticmethod
    def citation_graph(precedents: list[dict], bodies=None) -> dict[str, list[dict]]:
        nodes = [{"id": p.get("external_id") or str(p["id"]), "label": p["title"]} for p in precedents]
        edges = []
        for p in precedents:
            source = p.get("external_id") or str(p["id"])
            for other in precedents:
                citation = (other.get("citation") or "").strip()
                if other is p or len(citation) < 8 or not re.search(r"\d{4}", citation):
                    continue
                text = (bodies or {}).get(p["id"], "")
                pattern = r"(?<!\w)" + r"\s+".join(map(re.escape, citation.split())) + r"(?!\w)"
                if re.search(pattern, text, re.I):
                    edges.append({"source": source, "target": other.get("external_id") or str(other["id"]), "label": "cited"})
        return {"nodes": nodes, "edges": edges[:30]}


precedent_analysis_service = PrecedentAnalysisService()
