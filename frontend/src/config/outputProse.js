export const DOCUMENT_PROSE = [
  "description", "summary", "case_facts", "legal_issues", "arguments", "court_reasoning",
  "final_decision", "legal_issue", "principle_established", "applicability", "recommendation",
  "match_reason",
];

export const DOCUMENT_DISPLAY_PROSE = [...DOCUMENT_PROSE, "display_title", "display_court"];

export const CASE_DETAIL_PROSE = [...DOCUMENT_DISPLAY_PROSE, "reference_label", "statutory_text"];

export const LAWYER_REPORT_PROSE = [
  ...DOCUMENT_DISPLAY_PROSE, "facts", "legal_position", "legal_issue_identified", "legal_reasoning",
  "argument_summary", "counter_arguments", "counter_strategy", "weakness_analysis", "weakness_detection",
  "court_submission_draft", "research_note", "overall_research_insight", "legal_principle",
  "case_summary", "factual_summary", "legal_strength", "weakness", "risk", "note",
  "material_facts", "procedural_stage", "relief_sought", "issue_explanation", "position_summary",
  "common_factors_favorable", "common_factors_unfavorable", "important_factual_distinctions",
  "important_legal_distinctions", "legal_area",
  "citation_relevance", "relevant_paragraph", "relevant_paragraphs", "paragraph_text", "text",
  "paragraph_explanation", "important_paragraph", "strength_analysis", "main_principle",
  "obiter_dicta", "ratio_decidendi", "outcome", "reason", "reason_for_difference",
  "different_legal_position", "distinguishing_facts", "similar_facts", "similarity_explanation",
  "why_relevant", "why_supports", "why_this_result", "favorability_reason", "strong_points",
  "weak_points", "risk_factors", "legal_principle_extraction", "factual_background",
  "related_concepts", "key_issues", "recommended_strategy", "explanation",
];

export const JUDICIAL_REPORT_PROSE = [
  ...DOCUMENT_DISPLAY_PROSE, "facts", "facts_summary", "arguments_summary", "judgment_a_text", "judgment_b_text",
  "reasoning", "outcome", "common_points", "differences", "common_issues", "common_arguments",
  "similarities", "difference", "summary_a", "summary_b", "text", "content", "finding",
  "legal_principle", "key_principle", "ratio_decidendi", "obiter_dicta", "relevance_reason",
  "principle", "significance", "impact", "common_legal_principles", "conflicting_views",
  "current_legal_position", "explanation", "comparison", "important_paragraph",
  "judgment_a", "judgment_b", "common_elements", "ratio", "event", "chunk_a", "chunk_b", "relationship",
];

export const DRAFT_PROSE = ["heading", "content", "prayer", "verification", "signature_fields", "disclaimer", "summary"];
export const DISCOVERY_PROSE = ["display_title", "display_court", "courts", "evidence", "description", "about", "bio", "summary", "remarks", "practiceAreas", "caseType", "status", "category"];
