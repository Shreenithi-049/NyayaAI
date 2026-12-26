# Citizen architecture

React ProtectedRoute and CitizenRoute wrap the citizen pages. Shared localized output sits above FastAPI. hybrid_search combines semantic_search_service and Indian Kanoon through query_intelligence. citizen_chat_service uses a plan, retrieval and quote checks. module2 maps reader offsets to evidence, module2_cpu runs separate BIO and rhetorical heads. Private review accepts text and sets no-store. eCourtsService separates case mentions from verified profiles. Reuse these services behind authenticated role adapters, keeping private context scoped to the owner.

## Continuation data flow

Both in-memory upload and stored extraction share clean_digital_text and the bounded page OCR implementation. Public review cache version 12 separates document and user IDs. Private review receives text per call, uses no persistent review key and returns no-store. Role labels come from authentication. Evidence IDs are offsets local to the submitted document. They are not access tokens.

The assistant calls Gemini for intent, conversation and general guidance. Its second generation step receives candidate passages. The server checks source IDs and literal quotes. Entailment still requires human review. The offline path only handles limited English application guidance. Windows serializes translation requests on one worker pipe. The shorter CPU decoder is limited to retrieval.

Hybrid search uses public title aliases only for unique consecutive phonetic matches. This is a spelling heuristic, not an identity assertion. The repository keeps original case titles and exposes a reader and allowlisted source link. Research adds source term evidence. Court appearances are separate from verified profiles. CNR and role-specific provider fields remain the evidence of association. Reuse behind role adapters with the same permission checks.
