"""Advocate-facing research built exclusively from Indian Kanoon and repository judgments."""

import re
from typing import Any

from sqlalchemy.orm import Session

from app.models.legal_document import LegalDocument
from app.repositories.document_repository import provider_id
from app.services.ik_ingestion_service import ingest_ik_result
from app.services.indian_kanoon_service import search_judgments, SourceUnavailable
from app.services.precedent_analysis_service import precedent_analysis_service
from app.services import hybrid_search
from app.services.query_intelligence import evidence_terms, understand, references, words
from app.services.legal_document_presentation import document_text


class LegalResearchService:
    def research(self, db: Session, query: str, filters: dict[str, Any] | None = None) -> dict[str, Any]:
        filters = filters or {}
        extracted = self.extract_query_metadata(query)
        low, high = self._year_bounds(filters)
        qualifiers = " ".join(str(filters.get(k) or "").strip() for k in
                              ("legal_category", "act", "section")).strip()
        retrieval = hybrid_search.retrieve(db, query, kind="judgment", limit=50,
            accept=lambda row: bool(self._apply_filters(db, [row], filters)),
            qualifiers=qualifiers,
            court=filters.get("court") or "", start=int(low or 0) or None, end=int(high or 0) or None)
        warnings = retrieval["warnings"]
        candidates = retrieval["results"]
        extracted["concepts"].extend(item["term"] for item in evidence_terms(candidates))
        authorities = []
        for candidate in candidates[:10]:
            doc = hybrid_search.evidence_document(db, candidate)
            if not doc:
                continue
            paragraph = self._important_paragraph(doc, query)
            reasons = precedent_analysis_service.relevance_explanation(doc, query)
            principle = self._legal_principle(doc, paragraph)
            local = candidate.get("origin") == "local"
            text, kind = document_text(doc) if local else ("", "excerpt")
            authorities.append({
                "reader_id": doc.id if local and text else None,
                "has_full_text": bool(text and kind == "document"),
                "id": provider_id(doc) or str(doc.id), "case_name": doc.case_name or doc.title,
                "court": doc.court, "year": doc.year, "citation": doc.citation,
                "docsize": candidate.get("docsize"), "date": doc.judgment_date, "category": doc.case_type or filters.get("legal_category") or doc.document_type,
                "similarity_score": candidate["similarity"], "important_paragraph": paragraph,
                "origin": candidate.get("origin"), "legal_principle": "" if candidate.get("origin") == "live" else principle, "why_relevant": self._why_relevant(reasons, query),
                "source_citation": self._source(doc, paragraph["number"]), "why_this_result": reasons,
            })

        supporting = [item for item in authorities if item.get("origin") != "live" and not self._is_opposing(item)]
        opposing = [item for item in authorities if item.get("origin") != "live" and self._is_opposing(item)]

        return {
            "warnings": warnings,
            "cache_sufficient": retrieval.get("cache_sufficient", False),
            "status": retrieval["status"] if authorities or retrieval["status"] != "found" else "insufficient",
            "research_summary": {
                "legal_issue": extracted["legal_issue"],
                "legal_position": self._legal_position(authorities),
                "applicable_laws": extracted["acts_sections"],
                "related_concepts": extracted["concepts"],
            },
            "relevant_judgments": authorities,
            "supporting_authorities": [self._supporting_authority(item) for item in supporting[:5]],
            "opposing_authorities": [self._opposing_authority(item) for item in opposing[:5]],
            "recommended_citations": [self._recommended_citation(item) for item in supporting[:3]],
            "possible_legal_arguments": self._arguments(authorities),
            "confidence_score": self._confidence(authorities),
            "source_count": len(authorities),
        }

    @staticmethod
    def extract_query_metadata(query: str) -> dict[str, Any]:
        plan = understand(query)
        return {"legal_issue": query.strip(),
                "acts_sections": [f"{kind.title()} {number.upper()}" for kind, number in sorted(references(query))],
                "concepts": list(plan.parts)}

    def _apply_filters(self, db: Session, candidates: list[dict], filters: dict) -> list[dict]:
        min_year, max_year = self._year_bounds(filters)
        output = []
        for item in candidates:
            doc = hybrid_search.evidence_document(db, item)
            if not doc:
                continue
            if filters.get("court") and filters["court"].lower() not in (doc.court or "").lower():
                continue
            if filters.get("legal_category") and not self._matches_category(doc, filters["legal_category"]):
                continue
            if min_year and (not doc.year or doc.year < int(min_year)):
                continue
            if max_year and (not doc.year or doc.year > int(max_year)):
                continue
            if not (filters.get("act") or filters.get("section")):
                output.append(item)
                continue
            act_section = self._document_text(doc)
            if filters.get("act") and filters["act"].lower() not in act_section.lower():
                continue
            if filters.get("section") and not re.search(r"\b"+re.escape(str(filters["section"]).strip())+r"\b", act_section, re.I):
                continue
            output.append(item)
        return output

    @staticmethod
    def _year_bounds(filters: dict) -> tuple[int | None, int | None]:
        ranges = {"Before 2000": (None, 1999), "2000-2010": (2000, 2010),
                  "2010-2020": (2010, 2020), "2020-Present": (2020, None)}
        selected = filters.get("year")
        if selected in ranges:
            return ranges[selected]
        return filters.get("year_from"), filters.get("year_to")

    @classmethod
    def _matches_category(cls, doc: LegalDocument, category: str) -> bool:
        terms = words(category)
        content = words(cls._document_text(doc))
        related = {"criminal": {"bail", "criminal", "ipc", "crpc"},
                   "constitutional": {"constitution", "constitutional"},
                   "family": {"family", "maintenance", "marriage", "divorce"},
                   "property": {"property", "inheritance", "partition", "land"}}
        return bool(terms) and all(related.get(term, {term}) & content for term in terms)

    @staticmethod
    def _document_text(doc: LegalDocument) -> str:
        return " ".join(filter(None, [doc.title, doc.case_type, doc.description, doc.judgment_text, doc.extracted_text, doc.acts_sections, doc.acts, doc.sections, doc.tags, doc.summary, doc.legal_issues if hasattr(doc, "legal_issues") else None]))

    @staticmethod
    def _legal_principle(doc: LegalDocument, paragraph: dict[str, Any]) -> str:
        text = doc.court_reasoning or doc.final_decision or doc.summary or paragraph["text"]
        return text[:500] or "No legal principle was extracted from this judgment."

    @staticmethod
    def _why_relevant(reasons: list[str], query: str) -> str:
        return f"Matches the query on {', '.join(reasons).lower()} and provides a cited passage for: {query.strip()}."

    @staticmethod
    def _is_opposing(item: dict[str, Any]) -> bool:
        text = f"{item['legal_principle']} {' '.join(item['why_this_result'])}".lower()
        return any(term in text for term in ("overruled", "distinguished", "restrictive", "dismissed"))

    @staticmethod
    def _supporting_authority(item: dict[str, Any]) -> dict[str, Any]:
        return {"case_name": item["case_name"], "court": item["court"], "year": item["year"],
                "relevance_score": item["similarity_score"], "legal_principle": item["legal_principle"],
                "important_paragraph": item["important_paragraph"], "source_citation": item["source_citation"]}

    @staticmethod
    def _opposing_authority(item: dict[str, Any]) -> dict[str, Any]:
        return {"case_name": item["case_name"], "court": item["court"], "year": item["year"],
                "different_legal_position": item["legal_principle"],
                "reason_for_difference": "The judgment is flagged as restrictive, distinguished, or otherwise different in the retrieved text.",
                "source_citation": item["source_citation"]}

    @staticmethod
    def _recommended_citation(item: dict[str, Any]) -> dict[str, Any]:
        strength = "Strong" if "supreme court" in (item["court"] or "").lower() else "Persuasive"
        return {"case_name": item["case_name"], "court": item["court"], "year": item["year"],
                "citation_strength": strength, "reason": f"{strength} authority with {item['similarity_score']}% query relevance.",
                "legal_principle": item["legal_principle"], "source_citation": item["source_citation"]}

    @staticmethod
    def _important_paragraph(doc: LegalDocument, query: str) -> dict[str, Any]:
        text = doc.court_reasoning or doc.legal_issues or doc.summary or doc.judgment_text or doc.extracted_text or ""
        terms = words(query)
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n|\n(?=\d+[.)])", text) if p.strip()]
        best = max(paragraphs, key=lambda p: sum(t in p.lower() for t in terms), default=text)
        match = re.match(r"\s*(\d+)[.)]", best)
        return {"number": int(match.group(1)) if match else None, "text": best[:1000] or "No extracted paragraph is available."}

    @staticmethod
    def _source(doc: LegalDocument, paragraph_number: int | None) -> dict[str, Any]:
        tid = provider_id(doc)
        link = doc.document_url
        if tid and not link:
            link = doc.source if doc.source != "indian_kanoon" else f"https://indiankanoon.org/doc/{tid}/"
        return {"case_name": doc.case_name or doc.title, "court": doc.court, "year": doc.year,
                "paragraph_number": paragraph_number, "indian_kanoon_id": tid, "link": link}

    @staticmethod
    def _legal_position(authorities: list[dict]) -> str:
        if not authorities:
            return "No sufficiently relevant authority was retrieved from the configured legal sources. Refine the issue or filters."
        return "The retrieved authorities address the issue; review the cited paragraphs and the full judgments before relying on a proposition."

    @staticmethod
    def _arguments(authorities: list[dict]) -> list[dict]:
        return [{"point": f"Rely on {a['case_name']} for the overlapping legal issue.", "source_citation": a["source_citation"]} for a in authorities[:5]]

    @staticmethod
    def _confidence(authorities: list[dict]) -> float:
        return round(sum(a["similarity_score"] for a in authorities[:5]) / max(1, min(5, len(authorities))), 2)


legal_research_service = LegalResearchService()
