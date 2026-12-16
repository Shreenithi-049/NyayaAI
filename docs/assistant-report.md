# NyayaAI Intelligent Assistant

## Implementation and diagnosis

Citizen Ask Question previously sent four completed pairs to a FastAPI endpoint restricted to CIVILIAN. The existing Gemini / OpenAI adapter generated a structured plan and answered general questions directly. Its legal branch required an empty initial reply, ran one public search and returned an empty result if no passages or cited answers survived. The UI substituted a stock message and placed a legal disclaimer under every response. Module 2 separately used extractive passage selection, entities, rhetorical roles and limited simplification.

The shared chat now calls POST /api/citizen/assistant. The original /api/citizen/chat retains its citizen gate. Both use the authenticated role and existing per-user request limit. The planner gets a role-filtered availability flag for each public feature description. It returns relevant topics, follow-ups, a separate nonlegal reply for mixed turns, general legal orientation and two possible search queries. Only the server generates navigation paths. The editable catalog covers the SPA routes and dashboard actions, PDF workflow, supported languages, limitations and troubleshooting. It is maintained manually. English catalog lookup provides partial help during a provider outage.

The existing general model handles writing, explanation, programming, math and conversation. This installation used Gemini. There is no new provider, dependency, training, model download requirement or index rebuild. General generation still consumes existing provider quota. The existing timeout, overload retry, budget controls and provider error handling remain. Chat calls at most one planning generation and one evidence generation per turn, excluding existing transport retries.

Module 1 uses existing official-only BGE-M3 ranking and query intelligence, with a lexical relevance check for longer English searches. Public chunks are rechecked against uploader metadata. Live research is attempted only if there are no local candidates and allowance exists. An empty search can trigger one broader local query. Up to four excerpts of at most 6,000 characters go to the evidence generation step. A cited paragraph must match allowed IDs and contain a corresponding verbatim quote from each passage in its structured output. Source cards show those original quotes and open the reader with examination requested. Existing thresholds, MiniLM paths and indexing services remain intact. Chat does not independently run a second MiniLM search.

General orientation is labeled and screened for common unsupported authority and outcome patterns. An unmatched search reports the gap. Exact quote matching cannot prove that the model correctly interpreted the text. The orientation filter cannot detect all unsupported claims. Always review the linked passage. Model output can omit a subquestion or treat a research request as navigation.

The React page retains up to 40 visible messages and sends four completed pairs capped at 1,500 characters per message. New conversation clears the current thread. Separate tabs maintain independent in-memory conversations. Reloading or leaving a page loses chat history. The selector overrides automatic language choice. A local translation attempt handles English guidance returned under a Hindi or Tamil label. There is no persistent chat store added. General questions and chat history still reach the configured provider. Do not paste confidential text into general chat.

Inside examination, expand NyayaAI Intelligent Assistant. Document requests go directly to the existing authorized intelligence endpoint or private review endpoint. Uploaded text, extracted passages, entity inventory and previous passage IDs stay out of the general chat payload. Local matching uses the existing full available analysis and up to five preceding passage IDs. The original targeted Q&A remains available. The embedded context uses local heuristics for topic switches. Ambiguous and mixed document/general questions can be misrouted. A question recognized as external is itself sent to the provider. Private users should avoid including sensitive details in such questions. No automatic external research is performed using private document facts. Collapsing the chat unmounts it.

## Measured checks on this workspace

[38 development response excerpts](assistant-samples.md) cover all requested general, writing and app prompts, legal examples, follow-ups, Tamil, Hindi and mixed input except the overloaded Hindi-English turn, retried below. These runs used a real provider with empty retrieval deliberately substituted. The first 25 successful turns took 1.09–6.96 seconds, median 3.33. Temporary provider overload interrupted two turns. On one pass similar judgments retained vehicle theft, and on a repeat the model requested clarification. No matching authorities were available to translate in that sequence.

Separate service calls used Gemini and the existing SQLite repository opened read-only, with live legal search disabled. Times are individual wall-clock observations, including generation and retrieval. They are not throughput benchmarks.

| Question | Seconds | Observed result |
| --- | ---: | --- |
| Complete neighbour tree scenario | 33.60 | Two queries, no verified precedent. The response identified a potential civil claim, negligence, disease versus severe weather, insurance, repair costs, photographs and discussion with the neighbour. |
| Anticipatory bail definition | 15.22 | General explanation only. No validated authority was displayed. |
| Module 2 plus property compensation | 18.52 | Separate reader instructions and general guidance. No verified authority. |
| Named P. Chidambaram judgment | 29.77 | Supported output with a quote match on local record 36, linked to /documents/36/read?examine=1. |
| Mixed Hindi-English car theft documents | 9.17 | Hindi response after an earlier English body under a Hindi label. Translation fallback separately unit tested with a mock. |

The full tree response included “Responsibility may depend on whether the tree was visibly diseased or if the fall was due to an act of God such as a severe storm.” It ended with “I couldn’t verify a matching authority. Which jurisdiction and facts should I narrow the search to?” This illustrates model behavior, without confirming a legal conclusion.

Module 2 rules-mode analysis of existing judgment 55, Aparna Bhat vs The State Of Madhya Pradesh, took 0.263 seconds excluding startup. The disposition at S51292 read “The appeal is disposed of in the above terms; there shall be no order on costs.” Reasoning matched S41673, arguments included S6842, and provisions included S2895. The support follow-up returned the same provision IDs. “Zanzibar spacecraft?” returned no match. Record 74 returned no extractable decision in the same path. Short or split excerpts can be incomplete. These checks used actual stored judgment text, without exercising trained checkpoint inference or a browser session.

## Startup and manual checks

Use two PowerShell terminals from the repository root with the existing environment and credentials.

~~~powershell
Set-Location .\backend_fastapi
.\venv\Scripts\Activate.ps1
python run_local.py
~~~

~~~powershell
Set-Location .\frontend
npm.cmd start
~~~

1. Check http://127.0.0.1:8000/api/health and open http://localhost:3000. Use a different signed-in session for each role.
2. Citizen — Open Ask Question. Try Hi, the complete tree question, then clear. Ask about a stolen car, documents, insurance, similar judgments and a Tamil explanation. Check that general chat has no legal disclaimer. Open Case Analysis with a non-sensitive PDF, select its type and run examination.
3. Lawyer — Open Ask Question from navigation. Ask for Citation Finder, Argument Research and brief generation instructions. Check that links open the lawyer routes. Search for P. Chidambaram and open a cited record.
4. Judicial — Open Ask Question. Ask about judgment comparison, reasoning and precedents. Check links against the judicial dashboard and confirm that lawyer-only actions are absent.
5. In a full-text reader choose Examine document, expand the assistant and ask for the decision, reasons, arguments, provisions, supporting passages and absent facts. Try changing language, an unrelated topic, copy and reset. For a private test verify in network tools that document text only goes to private examination and the next general chat payload excludes local turns.

## Verification scope

Targeted unit and component tests cover provider adapters, role restrictions, history, quote validation, empty retrieval, translation fallback, reader output and private topic switching. Live legal provider access, interactive dashboard navigation, full OCR-to-chat execution, multilingual translation quality and the full repository suite were not verified. No changes to databases, checkpoints, embeddings, OCR, retention controls or login settings were requested or made by the implementation.

~~~powershell
Set-Location .\backend_fastapi
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
python -m unittest discover -s tests -p test_citizen_chat.py
python -m unittest discover -s tests -p 'test_module2*.py'
python -m unittest discover -s tests -p test_query_intelligence.py
Set-Location ..\frontend
npm.cmd test -- --watchAll=false --runInBand CitizenAskQuestionPage DocumentIntelligence DashboardOutput
~~~

The optional command `python -m scripts.assistant_smoke` from backend_fastapi consumes provider quota for synthetic turns with retrieval stubbed empty. The sample transcript predates the final prompt, quote display and language fixes.

## Files

- Backend under backend_fastapi — app/api/citizen_chat.py, app/schemas/citizen_chat.py, app/services/{assistant_guide,citizen_chat_service,module2_reading}.py, tests/test_citizen_chat.py, scripts/assistant_smoke.py.
- Frontend under frontend/src — components/DocumentIntelligence.jsx, config/roles.js, i18n/translations/{en,hi,ta}.json, pages/citizen/CitizenAskQuestionPage.jsx and its test, services/{assistantDocument,citizenChatService}.js.
- Documentation — docs/assistant-report.md and docs/assistant-samples.md.
