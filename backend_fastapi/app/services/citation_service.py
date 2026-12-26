from sqlalchemy.orm import Session

from app.services.legal_research_service import legal_research_service


class CitationService:
    def find(self, db: Session, proposition: str | dict) -> dict:
        if isinstance(proposition, dict):
            legal_statement = (proposition.get("legal_statement") or "").strip()
            legal_area = (proposition.get("legal_area") or "").strip()
            preferred_court = (proposition.get("preferred_court") or "").strip()
            research_purpose = (proposition.get("research_purpose") or "").strip()
            query = legal_statement
        else:
            legal_statement, legal_area, preferred_court, research_purpose, query = proposition, "", "", "", proposition
        research = legal_research_service.research(db, query, {"court": preferred_court})
        # Decomposed leads never establish the combined statement.
        rows = list(research["relevant_judgments"])
        seen = {r["id"] for r in rows}
        parts = research["propositions"]
        if len(parts)>1 and not research["supporting_authorities"]:
            for part in parts[:3]:
                extra = legal_research_service.research(db, part, {"court":preferred_court,"_source":"local"})
                for row in extra["relevant_judgments"]:
                    if row["id"] not in seen:
                        rows.append(dict(row,relationship="related",why_relevant=part))
                        seen.add(row["id"])
        citations = []
        for item in rows:
            if not item.get("citation_located") or not item.get("has_full_text") or not item["important_paragraph"]["text"]:
                continue
            citations.append({"citation": item["citation"], "case_name": item["case_name"], "court": item["court"], "year": item["year"], "bench": item.get("bench"),
                              "relevant_paragraph": item["important_paragraph"]["number"], "paragraph_text": item["important_paragraph"]["text"],
                              "paragraph_explanation": item["why_relevant"],
                              "legal_principle": item["legal_principle"],
                              "source_citation": item["source_citation"], "why_this_result": item["why_this_result"],
                              "citation_relationship": item["relationship"],
                              "strength_analysis": {}})
        primary = next((c for c in citations if c["citation_relationship"]=="supporting"),None)
        supporting = [item for item in citations[1:] if item["citation_relationship"] == "supporting"]
        limiting = [item for item in citations if item["citation_relationship"] == "limiting"]
        return {"warnings": research.get("warnings", []), "status": research.get("status"), "proposition": legal_statement or query, "legal_principle_extraction": self._extract_principle(query, legal_area, research),
                "primary_authority": primary, "relevant_paragraph": primary, "supporting_citations": supporting,
                "citation_relationship": self._relationships(citations), "limiting_authorities": limiting,
                "citations": citations, "propositions": research["propositions"], "research_purpose": research_purpose}

    @staticmethod
    def _extract_principle(query: str, legal_area: str, research: dict) -> dict:
        summary = research["research_summary"]
        return {"legal_issue": summary["legal_issue"], "legal_principle": summary["legal_position"],
                "applicable_provisions": summary["applicable_laws"], "legal_area": legal_area or "Indian legal research"}

    @staticmethod
    def _relationships(citations: list[dict]) -> list[dict]:
        return [{"case_name": item["case_name"], "year": item["year"], "relationship": item["citation_relationship"],
                 "description": item["paragraph_explanation"]} for item in citations]


citation_service = CitationService()
