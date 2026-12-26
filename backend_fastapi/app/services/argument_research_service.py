from sqlalchemy.orm import Session

from app.services.legal_research_service import legal_research_service


class ArgumentResearchService:
    def analyze(self, db: Session, argument: str | dict) -> dict:
        if isinstance(argument, dict):
            case_issue = (argument.get("case_issue") or "").strip()
            legal_argument = (argument.get("legal_argument") or "").strip()
            opposite_argument = (argument.get("opposite_argument") or "").strip()
            case_type = (argument.get("case_type") or "").strip()
            relevant_law = (argument.get("relevant_law") or "").strip()
            query = legal_argument or case_issue
        else:
            case_issue, legal_argument, opposite_argument, case_type, relevant_law = "", argument, "", "", ""
            query = argument
        filters = {"_source":"local"}
        research = legal_research_service.research(db, query, filters)
        opposing = legal_research_service.research(db, opposite_argument, filters) if opposite_argument else None
        cases = [a for a in research["relevant_judgments"] if a["relationship"]=="supporting"]
        support = [{"case": item["case_name"], "case_name": item["case_name"], "court": item["court"], "year": item["year"],
                    "relevant_paragraph": item["important_paragraph"],
                    "why_supports": item["why_relevant"],
                    "citation":item["citation"], "reason": item["important_paragraph"]["text"],
                    "source_citation": item["source_citation"]} for item in cases]
        weaknesses = ["No directly matching authority was retrieved."] if not cases else [
            "Verify that the factual record matches the cited authority.",
            "Check whether later decisions limit, distinguish, or overrule the authority.",
        ]
        counter_arguments = [opposite_argument] if opposite_argument else [
            "The opposing party may distinguish the cited authorities on facts, statute, or procedural posture.",
            "The opposing party may contend that the authorities do not establish the relief sought on the present record.",
        ]
        strong_points = [item["reason"] for item in support]
        adverse = (opposing or {}).get("supporting_authorities",[]) + research["opposing_authorities"]
        if opposite_argument:
            counter_arguments += [item.get("legal_principle","") for item in adverse]
        gaps = [part for part in research["propositions"] if not any(part.lower() in a["reason"].lower() for a in support)]
        weaknesses.extend("Identify record evidence for: " + part for part in gaps)
        rebuttal = []
        if opposite_argument:
            from app.services.query_intelligence import words
            disputed = sorted(words(opposite_argument) - words(query))
            if disputed:
                rebuttal.append("Request particulars and contemporaneous records for the opponent's additional assertions: " + ", ".join(disputed))
            if not adverse:
                rebuttal.append("Ask the opponent to identify a holding for: " + opposite_argument)
        rebuttal.extend("Connect the pleaded facts to documentary proof of: "+part for part in gaps)
        return {
            "warnings": research.get("warnings", []), "status": research.get("status"),
            "argument_summary": legal_argument or case_issue,
            "legal_classification": {"legal_principle": self._principle(support), "legal_area": case_type or "Indian legal proceedings", "applicable_provisions": relevant_law or legal_research_service.extract_query_metadata(query)["acts_sections"]},
            "supporting_authorities": support,
            "legal_reasoning": self._reasoning(support, case_issue or query),
            "counter_arguments": counter_arguments,
            "counter_strategy": rebuttal or ["Distinguish the opposing authority on its facts and procedural posture.", "Tie the requested relief to the applicable statutory provision and the cited paragraphs."],
            "weakness_detection": weaknesses,
            "argument_strength": {"strong_points": strong_points or ["The submission requires stronger source support."], "weak_points": weaknesses, "risk_factors": ["Outcome depends on factual fit and any later or contrary precedent."]},
            "court_submission_draft": self._submission(support),
            "your_argument": legal_argument or case_issue,
            "weakness_analysis": weaknesses, "suggested_responses": ["Address factual distinctions directly and anchor each submission to the cited paragraph."],
            "opposing_authorities": adverse,
        }

    @staticmethod
    def _principle(support: list[dict]) -> str:
        return support[0]["reason"] if support else "No legal principle could be reliably classified from the retrieved authorities."

    @staticmethod
    def _reasoning(support: list[dict], issue: str) -> str:
        if not support:
            return f"The retrieved record does not yet provide sufficient authority to strengthen the argument on: {issue}."
        return "\n".join(f"{item['case_name']} ({item['citation']}), ¶{item['relevant_paragraph']['number']} — {item['reason']}" for item in support[:3])

    @staticmethod
    def _submission(support: list[dict]) -> str:
        verified = []
        for item in support:
            paragraph = item["relevant_paragraph"]
            source = item["source_citation"]
            if (paragraph.get("relationship") != "supporting" or not source.get("reader_id")
                    or not paragraph.get("number") or not item.get("citation")
                    or source.get("paragraph_number") != paragraph["number"]
                    or source.get("case_name") != item["case_name"]
                    or paragraph.get("text") != item["reason"]):
                continue
            verified.append(f"{item['case_name']} ({item['citation']}), ¶{paragraph['number']} — {paragraph['text']}")
        if not verified:
            return "Insufficient case evidence for a source-backed submission."
        return "\n".join(["Draft for counsel review", "[Court, case number and parties]",
                          "Authorities and passages", *verified[:3],
                          "[Apply the quoted holding to facts proved by identified exhibits]",
                          "[Specify the relief sought and verify subsequent treatment]"])


argument_research_service = ArgumentResearchService()
