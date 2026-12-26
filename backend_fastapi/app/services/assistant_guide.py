"""Public feature descriptions. Only server-selected routes are actionable."""
import re

FEATURES = {
    "overview": ("NyayaAI", "Search Indian legal materials, examine available text and ask questions. English, Tamil and Hindi are supported. Verify translations against originals.", "nyayaai|features|dashboard|what can you do|about yourself"),
    "search": ("Module 1 · Legal research", "Enter facts, a citation or legal concepts in English, Tamil or Hindi. Semantic search compares meaning across languages. Open a result in the reader. Live coverage depends on provider limits. Try fewer filters if nothing matches.", "module 1|research|search|semantic|tamil|hindi"),
    "reader": ("Module 2 · Document examination", "Open a judgment in the reader and start examination. Review extracted entities, facts, arguments, reasons, decision and original passages. Ask follow-ups there. Partial or scanned text can omit evidence. Check OCR against the PDF.", "module 2|examine|reader|analysis|examination"),
    "upload": ("Examine PDF", "Choose a PDF up to 50 MB, select the case type and start analysis. Use the private review for questions. For failed extraction try a clearer, text-searchable PDF.", "upload|private|pdf"),
    "repository": ("Legal Repository", "Browse available documents and open a record to read it.", "repository|browse"),
    "draft": ("Legal Draft Generator", "Open the drafting tool and verify any draft before using it.", "draft generator"),
    "lawyer": ("Find a Lawyer", "Search lawyer profiles.", "find a lawyer"),
    "advanced": ("Advanced Research", "Enter search terms and refine results by court or year.", "advanced research"),
    "argument": ("Argument Research", "Enter an argument to research related authorities and review the underlying judgments.", "argument research"),
    "citation": ("Citation Finder", "Enter a legal proposition to look for supporting authorities. Check the actual passages.", "citation finder"),
    "brief": ("Case Intelligence", "Use case facts and an issue for comparison. Open Professional Case Brief and enter the judgment ID to examine one decision.", "case brief|case intelligence|case comparison"),
    "compare": ("Judgment Comparison", "Select judgments to compare their analyses.", "compar"),
    "precedent": ("Precedent Analysis", "Research relevant judgments and inspect their reasoning.", "precedent analysis"),
    "reason": ("Legal Reasoning", "Select a judgment to examine its reasoning.", "legal reasoning"),
    "synthesis": ("Case-law Synthesis", "Review selected judgments together.", "synthesis"),
}
ROUTES = {
    "CIVILIAN": dict(search="/citizen/legal-research", repository="/citizen/legal-repository",
                     upload="/citizen/case-analysis", lawyer="/find-lawyer", draft="/citizen/legal-draft-generator"),
    "LAWYER": dict(advanced="/lawyer/advanced-research", argument="/lawyer/argument-research",
                   citation="/lawyer/citation-finder", brief="/lawyer/case-brief-generation", upload="/examine-pdf"),
    "JUDGE": dict(compare="/judge/judgment-comparison", precedent="/judge/precedent-analysis",
                  reason="/judge/legal-reasoning", synthesis="/judge/case-law-synthesis", upload="/examine-pdf"),
}


def guide(role):
    return {key: [title, description, key in ROUTES[role] or key in ("overview", "reader", "search")]
            for key, (title, description, _) in FEATURES.items()}


def links(role, topics):
    paths = ROUTES[role]
    keys = list(paths) if "overview" in topics else list(topics)
    if "reader" in keys or "search" in keys:
        keys.append({"JUDGE": "precedent", "LAWYER": "advanced", "CIVILIAN": "search"}[role])
    return {FEATURES[key][0]: paths[key] for key in keys if key in paths}


def lookup(question, role):
    topics = [key for key, (_, _, pattern) in FEATURES.items() if re.search(pattern, question, re.I)]
    if "overview" in topics:
        topics.extend(ROUTES[role])
    return list(dict.fromkeys(topics))
