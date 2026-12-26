# Lawyer architecture

The React LawyerRoute and FastAPI require_role(LAWYER) protect the research pages. DashboardPage reads five recent event types and dates scoped to the authenticated user. Queries and stored reports are excluded from this list. Comparisons use the existing CASE_BRIEF storage category. The original case-brief-generation URL and case-intelligence alias serve the same tabs.

L1 uses hybrid_search for local and provider candidates. L2 searches locally for each submitted position. L3 runs bounded local clause retrieval for compound statements without treating individual clauses as proof of the whole. L4 uses semantic search locally and the existing official repository and process_judgment for single-document briefs. L5 uses the shared assistant route and chat history. Document and private PDF actions retain their existing authorization boundaries.

judicial_evidence.py evaluates sentence text, paragraph numbering, explicit provision references and statute aliases separately from retrieval scores. Related passages remain research leads. Automatic support requires a numbered express judicial statement, exact normalized proposition, repository body, court, year and citation present near the start. A narrow explicit denial pattern identifies limiting passages. This is textual corroboration only. It cannot certify good law, context, reporter authenticity or binding force. Unverified or excerpt-only results stay out of draft citations. Original document links are available to check translations.

No schema or model checkpoint change. The legacy non-null confidence column retains its default and is not a legal metric. Future Judge integration should consume the passage provenance and uncertainty fields after independent review, with separate neutral role prompts and access tests. No Judge workflow was added.

### L4 identity check

Bare numeric IDs remain compatible for unique results. When the provider and repository IDs point to different documents, the API returns HTTP 409. Select the source to send local- or ik- followed by the number. The API regression resolved two different synthetic orders for 1234. The React test recovered from 409, submitted local-1234 and rendered the disposition and uncertain entity label. This change was tested in Jest and FastAPI following the authenticated browser run.
