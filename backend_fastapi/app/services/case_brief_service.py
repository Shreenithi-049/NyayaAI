import html
import re
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.repositories.document_repository import official_documents, get_by_external_id, get_official_by_id
from app.models.legal_document import LegalDocument
from app.models.legal_entity import LegalEntity
from app.services.case_processing_service import process_judgment
from app.services.query_intelligence import words, references
from app.services import judicial_evidence as evidence, hybrid_search
from app.services.legal_research_service import legal_research_service
from app.services.semantic_search_service import semantic_search_service


class CaseBriefService:
    INSUFFICIENT = "Insufficient source data to determine this."

    def compare(self, db: Session, payload: dict[str, Any]) -> dict[str, Any]:
        facts = self._clean(payload.get("case_facts"))
        issue = self._clean(payload.get("legal_issue"))
        if not facts or not issue:
            raise ValueError("Case facts and legal issue are required.")
        law = self._clean(payload.get("relevant_law"))
        case_type = self._clean(payload.get("case_type"))
        preferred_court = self._clean(payload.get("preferred_court"))
        start_year = self._year(payload.get("start_year"))
        end_year = self._year(payload.get("end_year"))
        if start_year and end_year and start_year > end_year:
            raise ValueError("Start year exceeds end year.")
        extracted = self._extract_input(facts, issue, law)
        issue = hybrid_search.english_query(issue)
        query = "\n".join(filter(None, [issue, facts, law]))

        # Keep submitted case facts local. Public issue discovery uses advanced research.
        candidates = semantic_search_service.search(db, query, top_k=30, decisions=True,
            court=preferred_court if preferred_court and preferred_court != "All Courts" else "",
            start=start_year or 0, end=end_year or 9999)
        cases = []
        seen = set()
        for candidate in candidates:
            doc = db.get(LegalDocument, candidate["id"])
            if not doc or not self._within_years(doc.year, start_year, end_year):
                continue
            if preferred_court and preferred_court != "All Courts" and preferred_court.lower() not in (doc.court or "").lower():
                continue
            if case_type and case_type != "Other" and not legal_research_service._matches_category(doc,case_type):
                continue
            identity = doc.external_id or doc.id
            if identity in seen:
                continue
            paragraph = evidence.passage(f"{issue} {law}",doc.judgment_text or doc.extracted_text or "")
            if not paragraph:
                continue
            seen.add(identity)
            cases.append(self._case_result(doc, paragraph, facts, issue, law))
        # Prefer factual overlap only among decisions with issue evidence.
        cases.sort(key=lambda row: len(words(facts) & words(" ".join(
            line for line in row["similar_facts"] if line != self.INSUFFICIENT))), reverse=True)
        cases = cases[:10]
        favorable = sum(item["favorability"] == "Favorable" for item in cases)
        unfavorable = sum(item["favorability"] == "Unfavorable" for item in cases)
        return {"case_understanding": extracted, "legal_issue_identified": issue,
                "relevant_laws": extracted["relevant_statutes"], "similar_cases": cases,
                "overall_research_insight": self._insight(cases, favorable, unfavorable),
                "research_note": "Research analysis only. It is not a prediction of the outcome in the current case."}

    def _case_result(self, doc: LegalDocument, paragraph: dict, facts: str, issue: str, law: str) -> dict[str, Any]:
        text = self._clean(doc.judgment_text or doc.extracted_text or "")
        reasoning = self._clean(doc.court_reasoning or "") or self._extract_sentences(text, r"reason|therefore|held|conclude")
        outcome = self._outcome(doc.judgment_text or doc.extracted_text or "")
        similar, different = self._fact_comparison(facts, self._clean(doc.case_facts or ""))
        favorability = self._favorability(outcome, facts)
        source = legal_research_service._source(doc, paragraph["number"])
        return {"case_name": doc.case_name or doc.title, "court": doc.court or self.INSUFFICIENT, "year": doc.year,
                "judges": doc.judges, "citation": doc.citation, "indian_kanoon_id": doc.external_id,
                "similarity_explanation": ", ".join(paragraph["terms"] + evidence.identities(issue+" "+law)),
                "outcome": outcome, "court_reasoning": reasoning or self.INSUFFICIENT,
                "relevant_paragraphs": [paragraph] if paragraph["text"] else [], "similar_facts": similar,
                "distinguishing_facts": different, "favorability": favorability,
                "favorability_reason": self._favorability_reason(favorability, outcome), "source_citation": source}

    @classmethod
    def _extract_input(cls, facts: str, issue: str, law: str) -> dict[str, Any]:
        stage = cls._extract_phrase(facts, r"(?:at the stage of|during|after|before)\s+([^.;,]+)")
        relief = cls._extract_phrase(facts, r"(?:seeking|seeks|prays for|relief sought)\s+([^.;]+)")
        roles = re.findall(r"\b(accused|appellant|respondent|petitioner|plaintiff|defendant|complainant|prosecution)\b", facts, re.I)
        statutes = [f"{kind.title()} {number.upper()}" for kind, number in
                    sorted(references(f"{facts} {issue} {law}"))]
        if law and law not in statutes:
            statutes.append(law)
        return {"parties_or_roles": list(dict.fromkeys(role.lower() for role in roles)), "material_facts": facts,
                "procedural_stage": stage or cls.INSUFFICIENT, "legal_issue": issue, "relevant_statutes": statutes,
                "important_factual_circumstances": sorted(cls._terms(facts))[:12], "relief_sought": relief or cls.INSUFFICIENT,
                "positions": cls.INSUFFICIENT}

    @staticmethod
    def _outcome(text):
        return evidence.disposition(text) or "Outcome could not be reliably extracted."

    @classmethod
    def _fact_comparison(cls, current, judgment):
        shared, different = [], []
        for line in evidence.propositions(judgment):
            overlap = words(line) & words(current)
            if len(overlap) >= 2:
                shared.append(line)
            elif len(words(line)) >= 3:
                different.append(line)
        return shared[:3] or [cls.INSUFFICIENT], different[:3] or [cls.INSUFFICIENT]

    @staticmethod
    def _favorability(outcome, facts):
        sought = re.search(r"\b(?:seek(?:s|ing)?|prays for) (?:the )?(bail|dismissal of (?:the )?(?:appeal|petition))", facts,re.I)
        if not sought or "part" in outcome.lower():
            return "Neutral"
        if sought[1].lower()=="bail" and "bail" in outcome.lower():
            return "Favorable" if "granted" in outcome.lower() else "Unfavorable" if re.search("denied|rejected",outcome,re.I) else "Neutral"
        if sought[1].split()[-1].lower() in outcome.lower():
            return "Favorable" if "dismissed" in outcome.lower() else "Unfavorable" if "allowed" in outcome.lower() else "Neutral"
        return "Neutral"

    @staticmethod
    def _favorability_reason(status: str, outcome: str) -> str:
        if status == "Neutral":
            return "The available order and requested relief do not establish a clear comparison."
        comparison = "aligns with" if status=="Favorable" else "conflicts with"
        return f"The recorded disposition {comparison} the requested relief. Order excerpt: {outcome}"

    @staticmethod
    def _insight(cases: list[dict], favorable: int, unfavorable: int) -> dict[str, Any]:
        favorable_terms = sorted({term for item in cases if item["favorability"] == "Favorable" for term in item["similar_facts"]})
        unfavorable_terms = sorted({term for item in cases if item["favorability"] == "Unfavorable" for term in item["similar_facts"]})
        return {"highly_similar_cases": None, "favorable_cases": favorable,
            "unfavorable_cases": unfavorable, "common_factors_favorable": " ".join(favorable_terms) or CaseBriefService.INSUFFICIENT,
            "common_factors_unfavorable": " ".join(unfavorable_terms) or CaseBriefService.INSUFFICIENT,
            "important_factual_distinctions": " ".join(sorted({term for item in cases for term in item["distinguishing_facts"]})) or CaseBriefService.INSUFFICIENT,
            "important_legal_distinctions": "; ".join(sorted({item["court_reasoning"][:180] for item in cases})) or CaseBriefService.INSUFFICIENT}

    @staticmethod
    def _terms(text: str) -> set[str]: return words(text)
    @staticmethod
    def _clean(text: Any) -> str: return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(text or "")))).strip()
    @staticmethod
    def _year(value: Any) -> int | None:
        try: return int(value) if value not in (None, "") else None
        except (TypeError, ValueError): return None
    @staticmethod
    def _within_years(year: int | None, start: int | None, end: int | None) -> bool: return (not start or (year and year >= start)) and (not end or (year and year <= end))
    @staticmethod
    def _extract_phrase(text: str, pattern: str) -> str: 
        match = re.search(pattern, text, re.I)
        return match.group(1).strip() if match else ""
    @staticmethod
    def _extract_sentences(text: str, pattern: str) -> str:
        return " ".join(sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", text) if re.search(pattern, sentence, re.I))[:1500]

    def generate(self, db: Session, case_id: str) -> dict:
        match = re.fullmatch(r"(?:(ik|local)-)?([1-9][0-9]{0,17})", str(case_id))
        if not match:
            return {"error": "Invalid judgment identifier."}
        namespace, number = match.groups()
        external = get_by_external_id(db, number) if namespace != "local" else None
        local = get_official_by_id(db, int(number)) if namespace != "ik" else None
        if external and local and external.id != local.id:
            return {"error":"Choose the repository or provider identifier.", "ambiguous":True}
        doc = external or local
        if not doc:
            return {"error": "Judgment not found in the repository."}
        body = doc.judgment_text or doc.extracted_text or ""
        parts = process_judgment(body)
        rows = (db.query(LegalEntity).filter(LegalEntity.document_id==doc.id)
                .order_by(LegalEntity.start_offset,LegalEntity.id).limit(250).all())
        entities = [dict(value=e.entity_text,kind=e.entity_type,page=e.page_number,
                         offset=e.start_offset,language=e.source_language,
                         method=e.extraction_method,uncertain=e.is_uncertain,
                         verification=e.verification_status) for e in rows if e.entity_text in body]
        source = legal_research_service._source(doc, None)
        return {"entities":entities, "ner_status":doc.ner_status, "case_information": {"case_name": doc.case_name or doc.title, "court": doc.court, "year": doc.year,
                                     "citation": doc.citation, "indian_kanoon_id": doc.external_id},
                "facts": parts["case_facts"] or doc.case_facts or "Not identified.",
                "legal_issues": parts["legal_issues"] or doc.legal_issues or "Not identified.",
                "arguments": parts["arguments"] or doc.arguments or "Not identified.",
                "law_applied": parts["acts_sections"] or doc.acts_sections or doc.acts or "Not identified.",
                "precedents": {"followed": [], "distinguished": []},
                "court_reasoning": parts["court_reasoning"] or doc.court_reasoning or "Not identified.",
                "ratio_decidendi": "Requires review of the reasoning and material facts.",
                "obiter_dicta": "Not identified from the extracted judgment text.",
                "final_decision": self._outcome(doc.judgment_text or doc.extracted_text or ""),
                "source_citation": source}


case_brief_service = CaseBriefService()
