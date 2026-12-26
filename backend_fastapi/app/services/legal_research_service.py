"""Advocate-facing research built exclusively from Indian Kanoon and repository judgments."""

import re
from typing import Any

from sqlalchemy.orm import Session

from app.models.legal_document import LegalDocument
from app.repositories.document_repository import provider_id
from app.services import hybrid_search, judicial_evidence as evidence
from app.services.query_intelligence import understand, references, words
from app.services.legal_document_presentation import document_text


class LegalResearchService:
    def research(self, db: Session, query: str, filters: dict[str, Any] | None = None) -> dict[str, Any]:
        filters = filters or {}
        original = query
        query = hybrid_search.english_query(query)
        extracted = self.extract_query_metadata(query)
        if filters.get("section"):
            section = str(filters["section"]).strip()
            if section[0:1].isdigit():
                section = "Section " + section
            filters = dict(filters, section=section)
        focus = " ".join(filter(None,[original if evidence.acts(original) else query, filters.get("act"),filters.get("section")]))
        extracted["acts_sections"] = evidence.identities(focus)
        low, high = self._year_bounds(filters)
        qualifiers = " ".join(str(filters.get(k) or "").strip() for k in
                              ("legal_category", "act", "section")).strip()
        retrieval = hybrid_search.retrieve(db, query, kind="judgment", limit=50, source=filters.get("_source","all"),
            accept=lambda row: bool(self._apply_filters(db, [row], filters)),
            qualifiers=qualifiers,
            court=filters.get("court") or "", start=int(low or 0) or None, end=int(high or 0) or None)
        warnings = retrieval["warnings"]
        candidates = retrieval["results"]
        authorities, seen = [], set()
        for candidate in candidates:
            doc = hybrid_search.evidence_document(db, candidate)
            if not doc:
                continue
            local = candidate.get("origin") == "local"
            text, kind = document_text(doc) if local else (doc.judgment_text or "", "excerpt")
            identity = ("provider", provider_id(doc)) if provider_id(doc) else ("local", doc.id)
            if identity in seen:
                continue
            verified = bool(local and len(doc.citation or "") >= 5 and re.search(r"\d",doc.citation or "") and kind == "document" and doc.court and doc.year and doc.citation
                            and doc.id and (doc.case_name or doc.title)
                            and doc.citation.strip() and doc.citation.strip() in text[:1800])
            paragraph = evidence.passage(focus, text, full=verified)
            if not paragraph:
                title_terms = words(doc.title or "")
                if not title_terms or not title_terms.issubset(words(focus)) or evidence.identities(focus):
                    continue
                paragraph = dict(number=None,text="",relationship="related",terms=sorted(title_terms))
            seen.add(identity)
            reasons = paragraph["terms"] + evidence.identities(focus)
            principle = paragraph["text"] if paragraph["relationship"] != "related" else ""
            authorities.append({
                "reader_id": doc.id if local and text else None,
                "has_full_text": bool(local and text and kind == "document"),
                "id": provider_id(doc) or str(doc.id), "case_name": doc.case_name or doc.title,
                "court": doc.court, "year": doc.year, "citation": doc.citation,
                "docsize": candidate.get("docsize"), "date": doc.judgment_date, "category": doc.case_type or filters.get("legal_category") or doc.document_type,
                "citation_located": verified, "relationship": paragraph["relationship"], "bench": doc.bench, "important_paragraph": paragraph,
                "origin": candidate.get("origin"), "legal_principle": "" if candidate.get("origin") == "live" else principle, "why_relevant": ", ".join(reasons),
                "source_citation": self._source(doc, paragraph["number"]), "why_this_result": reasons,
            })

        supporting = [a for a in authorities if a["relationship"] == "supporting"]
        opposing = [a for a in authorities if a["relationship"] == "limiting"]
        authorities.sort(key=lambda a: a["relationship"] == "related")
        authorities = authorities[:10]
        return {
            "warnings": warnings,
            "cache_sufficient": retrieval.get("cache_sufficient", False),
            "status": retrieval["status"] if authorities or retrieval["status"] != "found" else "insufficient",
            "research_summary": {
                "legal_issue": extracted["legal_issue"],
                "legal_position": "\n".join(a["case_name"] + " — " + a["legal_principle"] for a in supporting + opposing) or "No express holding verified for this proposition.",
                "applicable_laws": extracted["acts_sections"],
                "related_concepts": extracted["concepts"],
            },
            "relevant_judgments": authorities,
            "supporting_authorities": [self._supporting_authority(item) for item in supporting[:5]],
            "opposing_authorities": [self._opposing_authority(item) for item in opposing[:5]],
            "recommended_citations": [self._recommended_citation(item) for item in supporting[:3]],
            "possible_legal_arguments": [{"point":a["legal_principle"],"source_citation":a["source_citation"]} for a in supporting],
            "propositions": evidence.propositions(query),
            "source_count": len(authorities),
        }

    @staticmethod
    def extract_query_metadata(query: str) -> dict[str, Any]:
        plan = understand(query)
        return {"legal_issue": query.strip(),
                "acts_sections": evidence.identities(query),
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
            if filters.get("act") and not (evidence.acts(filters["act"]) & evidence.acts(act_section) or filters["act"].lower() in act_section.lower()):
                continue
            section = str(filters.get("section") or "").strip()
            if section and not references(("Section " if section[0].isdigit() else "")+section).issubset(references(act_section)):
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
    def _supporting_authority(item: dict[str, Any]) -> dict[str, Any]:
        return {"case_name": item["case_name"], "court": item["court"], "year": item["year"],
                "legal_principle": item["legal_principle"],
                "important_paragraph": item["important_paragraph"], "source_citation": item["source_citation"]}

    @staticmethod
    def _opposing_authority(item: dict[str, Any]) -> dict[str, Any]:
        return {"case_name": item["case_name"], "court": item["court"], "year": item["year"],
                "different_legal_position": item["legal_principle"],
                "reason_for_difference": "The quoted holding expressly negates the submitted proposition.",
                "source_citation": item["source_citation"]}

    @staticmethod
    def _recommended_citation(item: dict[str, Any]) -> dict[str, Any]:
        return {**item, "reason":item["legal_principle"], "citation_strength":""}

    @staticmethod
    def _source(doc: LegalDocument, paragraph_number: int | None) -> dict[str, Any]:
        tid = provider_id(doc)
        link = doc.document_url
        if tid and not link:
            link = doc.source if doc.source != "indian_kanoon" else f"https://indiankanoon.org/doc/{tid}/"
        return {"case_name": doc.case_name or doc.title, "court": doc.court, "year": doc.year,
                "reader_id": doc.id, "paragraph_number": paragraph_number, "indian_kanoon_id": tid, "link": link}


legal_research_service = LegalResearchService()
