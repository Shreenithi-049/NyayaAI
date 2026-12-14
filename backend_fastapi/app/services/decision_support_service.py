"""Only surface analysis fields supported by stored source excerpts."""
from app.services.legal_document_presentation import is_generated_copy


class DecisionSupportService:
    def analyze(self, doc, query):
        issue = getattr(doc, "legal_issues", None)
        if issue and not is_generated_copy(issue):
            return {"legal_issue": issue}
        return None


decision_support_service = DecisionSupportService()
