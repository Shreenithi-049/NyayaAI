# A0.3 | System architecture

2026-12-27 source snapshot. Paths below use F = frontend/src, B = backend_fastapi/app. See 02 for action traces, 03 for execution conditions and 04 for data.

## Runtime boundaries

F/index.js boots React via react-scripts. F/App.js selects layouts, guards and pages. F/context/{AuthContext,LanguageContext,ModeContext}.js and F/config/{roles,modes}.js separate UI choices from backend identity. F/components/{Navbar,ModeSwitcher,RoleRedirect,ProtectedRoute,CitizenRoute,LawyerRoute,JudgeRoute}.js support navigation. F/i18n/i18n.js declares en, hi, ta. DashboardPage.js renders client actions and separately retrieves server dashboard metadata. DocumentActions adds library and examine links. Alternate URLs and shared controls are counted in 02.

F/services/api.js sends localStorage token as Bearer to http://localhost:8000/api, normalizes responses via utils/legalText.js and clears session on 401. F/api/axios.js is a second localhost client used by RepositorySearch.jsx. frontend/package.json proxies relative requests to port 8000 in development. Hardcoded localhost requires environment review before deployment.

backend_fastapi/run_local.py launches Uvicorn app.main:app on loopback. B/main.py mounts the routers below under /api, configures CORS, creates tables on lifespan startup and schedules job recovery. B/core/config.py loads backend_fastapi/.env, B/core/database.py creates SQLAlchemy engine and request sessions via get_db. Configured SQLite path is relative to process working directory (04). No live server assumed. Startup, research with conditional retention (services/search_growth.py enabled and schedule), translation caches, analyses and acquisition can write. None invoked.

B/api/auth.py delegates register, verify_otp, resend_otp and login to services/auth_service.py. PendingRegistration stores verification state, email_service.py sends SMTP OTP. B/core/security.py and core/jwt.py cover password and token processing. B/middleware/auth.py get_current_user resolves account, require_role, require_admin and require_judge enforce database role. Authentication alone does not establish document ownership or professional status. See 05.

B/main.py validation_exception_handler, http_exception_handler and unhandled_exception_handler handle errors. The latter logs request URL and exception through logger and returns exception text. Individual routes also use success/data wrappers, HTTPException or status and warning fields. Search may partially succeed. DashboardPage catches metadata failure with a local empty feature list. Check body, origin and UI state alongside HTTP status.

## Frontend route map

Relative to F/pages unless a layout or guard. Derived from App.js.

|URL|Guard and component|
|---|---|
|/|HomePage|
|/login|LoginPage|
|/register|RegisterPage|
|/verify-otp|VerifyOtpPage|
|/judge/judgment-comparison|JudgeRoute > JudgeJudgmentComparisonPage|
|/judge/precedent-analysis|JudgeRoute > JudgePrecedentAnalysisPage|
|/judge/legal-reasoning|JudgeRoute > JudgeLegalReasoningPage|
|/judge/case-law-synthesis|JudgeRoute > JudgeCaseLawSynthesisPage|
|/lawyer/dashboard|LawyerRoute > DashboardPage|
|/lawyer/advanced-research|LawyerRoute > AdvancedResearch|
|/lawyer/argument-research|LawyerRoute > ArgumentResearch|
|/lawyer/citation-finder|LawyerRoute > CitationFinder|
|/lawyer/case-intelligence|LawyerRoute > CaseBriefGenerator|
|/lawyer/case-brief-generation|LawyerRoute > CaseBriefGenerator|
|/dashboard|ProtectedRoute > DashboardPage|
|/find-lawyer|ProtectedRoute > FindLawyerPage|
|/find-lawyer/:lawyerId|ProtectedRoute > LawyerProfilePage|
|/find-lawyer/case/:cnr|ProtectedRoute > LawyerCaseDetailPage|
|/select-mode|ModeSelectionPage|
|/repository|ProtectedRoute > RepositoryPage|
|/upload|ProtectedRoute > UploadPage|
|/case-research-upload|ProtectedRoute > CaseResearchUploadPage|
|/research|ProtectedRoute > ResearchPage|
|/research/case/:id|ProtectedRoute > CaseDetailPage|
|/documents/:id/read|ProtectedRoute > DocumentReaderPage|
|/compare-judgments|ProtectedRoute > JudgmentComparisonPage|
|/citizen/ask-question|ProtectedRoute > CitizenAskQuestionPage|
|/citizen/legal-research|ProtectedRoute > CitizenLegalResearchPage|
|/citizen/legal-repository|ProtectedRoute > CitizenLegalRepositoryPage|
|/examine-pdf|ProtectedRoute > CitizenCaseAnalysisPage|
|/citizen/case-analysis|ProtectedRoute > CitizenCaseAnalysisPage|
|/citizen/legal-draft-generator|CitizenRoute > LegalDraftGeneratorPage|
|*|NotFoundPage|

## HTTP map

Paths include /api. Dependencies shown at handler signature level. A dash means no authentication dependency seen there. Source relative to B/api.

|Method and URL|File and handler|Access dependency|
|---|---|---|
|POST /api/auth/register|auth.py:19 register|-|
|POST /api/auth/verify-otp|auth.py:38 verify_otp|-|
|POST /api/auth/resend-otp|auth.py:44 resend_otp|-|
|POST /api/auth/login|auth.py:52 login|-|
|POST /api/citizen/chat|citizen_chat.py:36 citizen_chat|_require_citizen|
|POST /api/citizen/assistant|citizen_chat.py:45 assistant|require_role(Role.CIVILIAN, Role.LAWYER, Role.JUDGE)|
|GET /api/citizen/lawyers/search|citizen_lawyers.py:16 search_lawyers|require_role(Role.CIVILIAN)|
|GET /api/citizen/lawyers/case/{cnr}|citizen_lawyers.py:33 get_case|require_role(Role.CIVILIAN)|
|GET /api/citizen/lawyers/profile/{lawyer_identifier}|citizen_lawyers.py:42 get_lawyer_profile|require_role(Role.CIVILIAN)|
|GET /api/citizen/lawyers/{lawyer_id}|citizen_lawyers.py:51 get_lawyer|require_role(Role.CIVILIAN)|
|POST /api/citizen/legal-drafts/generate|citizen_legal_drafts.py:15 generate_draft|require_role(Role.CIVILIAN)|
|POST /api/citizen/legal-drafts/pdf|citizen_legal_drafts.py:23 download_pdf|require_role(Role.CIVILIAN)|
|GET /api/dashboard/me|dashboard.py:95 get_dashboard|get_current_user|
|GET /api/documents/{document_id}/reader|document_reader.py:110 read_document|get_current_user|
|GET /api/documents|documents.py:43 get_all|-|
|GET /api/documents/category/{category}|documents.py:60 get_by_category|-|
|GET /api/documents/count|documents.py:81 count|-|
|GET /api/documents/stats|documents.py:96 stats|get_current_user|
|GET /api/documents/{doc_id}/download|documents.py:102 download_pdf|get_current_user|
|GET /api/documents/{doc_id}|documents.py:132 get_by_id|-|
|POST /api/documents/upload|documents.py:153 upload|get_current_user|
|DELETE /api/documents/{doc_id}|documents.py:229 delete|require_admin|
|GET /api/health|health.py:8 health|-|
|GET /api/judge/judgments|judge.py:47 list_judgments|require_judge|
|POST /api/judge/judgment-comparison|judge.py:78 compare|require_judge|
|POST /api/judge/precedent-analysis|judge.py:90 precedent_analysis|require_judge|
|GET /api/judge/legal-reasoning/{case_id}|judge.py:100 legal_reasoning|require_judge|
|POST /api/judge/case-law-synthesis|judge.py:107 case_law_synthesis|require_judge|
|GET /api/judgments/semantic-search|judgment_comparison.py:27 semantic_search_judgments|get_current_user|
|POST /api/judgments/compare|judgment_comparison.py:70 compare_judgments|get_current_user|
|GET /api/judgments/{judgment_id}/chunks|judgment_comparison.py:155 get_judgment_chunks|get_current_user|
|GET /api/lawyer/recent|lawyer.py:31 recent|require_role(Role.LAWYER)|
|POST /api/lawyer/advanced-research|lawyer.py:39 advanced_research|require_role(Role.LAWYER)|
|POST /api/lawyer/argument-research|lawyer.py:59 argument_research|require_role(Role.LAWYER)|
|POST /api/lawyer/citation-finder|lawyer.py:72 citation_finder|require_role(Role.LAWYER)|
|GET /api/lawyer/case-brief/{case_id}|lawyer.py:85 case_brief|require_role(Role.LAWYER)|
|POST /api/lawyer/case-similarity|lawyer.py:94 case_similarity|require_role(Role.LAWYER)|
|GET /api/documents/{document_id}/intelligence|module2.py:68 status|get_current_user|
|POST /api/documents/{document_id}/intelligence|module2.py:74 examine|get_current_user|
|POST /api/documents/{document_id}/reader-intelligence|module2.py:80 reader_review|get_current_user|
|POST /api/documents/intelligence/private|module2.py:102 private_review|get_current_user|
|POST /api/multilingual-documents/upload|multilingual_documents.py:49 upload_multilingual|get_current_user|
|GET /api/multilingual-documents/jobs/{job_id}|multilingual_documents.py:93 get_job_status|get_current_user|
|POST /api/multilingual-documents/jobs/{job_id}/retry|multilingual_documents.py:112 retry_job|require_role(Role.ADMIN, Role.LAWYER, Role.JUDGE)|
|POST /api/multilingual-documents/{doc_id}/reprocess|multilingual_documents.py:133 reprocess_document|require_role(Role.ADMIN, Role.LAWYER, Role.JUDGE)|
|GET /api/multilingual-documents/{doc_id}/status|multilingual_documents.py:165 get_document_processing_status|get_current_user|
|GET /api/multilingual-documents/{doc_id}/entities|multilingual_documents.py:180 get_document_entities|get_current_user|
|PATCH /api/multilingual-documents/{doc_id}/entities/{entity_id}|multilingual_documents.py:200 verify_document_entity|require_role(Role.ADMIN, Role.LAWYER, Role.JUDGE)|
|GET /api/multilingual-documents/{doc_id}/metadata|multilingual_documents.py:223 get_document_metadata|get_current_user|
|PATCH /api/multilingual-documents/{doc_id}/metadata|multilingual_documents.py:238 correct_document_metadata|require_role(Role.ADMIN, Role.LAWYER, Role.JUDGE)|
|POST /api/research/multilingual-search|multilingual_search.py:99 multilingual_search_post|-|
|GET /api/research/multilingual-search|multilingual_search.py:132 multilingual_search_get|-|
|GET /api/research/search|research.py:53 search_cases|get_current_user|
|GET /api/research/case/{external_id}|research.py:76 get_case_detail|get_current_user|
|GET /api/research/case/{external_id}/download|research.py:114 download_case_pdf|get_current_user|
|POST /api/research/case/{external_id}/add-to-repository|research.py:228 add_to_repository|get_current_user|
|POST /api/translation|translation.py:30 translate|get_current_user|
|POST /api/transliterate|transliteration.py:10 transliterate|-|
|GET /api/user/me|users.py:14 me|get_current_user|

## Connection checks

Direct client strings in F/services, components and pages show /citizen/assistant for shared chat. /citizen/chat is the civilian-only variant. /research/multilingual-search exposes the underlying model separately. RepositorySearch calls /research/search. /judgments/compare and /judge/judgment-comparison are distinct. Upload and case-research-upload pages both call uploadDocument. No inference of dead code from absence of a dashboard link.

### Client imports by page

Relative to F. Static import evidence includes reusable controls whose own API calls are traced in 02.

- components/DocumentIntelligence.jsx -> ../api/axios
- components/MultilingualDocumentReader.jsx -> ../services/documentReaderService, ../services/researchService
- components/RepositorySearch.jsx -> ../api/axios
- components/RepositoryStats.jsx -> ../api/axios
- components/TransliterationBar.jsx -> ../services/transliterationService
- context/AuthContext.js -> ../services/authService, ../services/userService
- hooks/useLocalizedOutput.js -> ../services/researchService
- hooks/useSearchResultTranslation.js -> ../services/researchService
- pages/CaseDetailPage.jsx -> ../services/researchService, ../api/axios
- pages/CaseResearchUploadPage.js -> ../services/documentService
- pages/citizen/CitizenAskQuestionPage.jsx -> ../../services/assistantDocument, ../../services/citizenChatService
- pages/citizen/CitizenCaseAnalysisPage.jsx -> ../../services/documentService
- pages/citizen/CitizenLegalRepositoryPage.jsx -> ../../services/documentService
- pages/citizen/CitizenLegalResearchPage.jsx -> ../../services/researchService
- pages/citizen/FindLawyerPage.jsx -> ../../services/citizenLawyerService
- pages/citizen/LegalDraftGeneratorPage.jsx -> ../../services/legalDraftService
- pages/DashboardPage.js -> ../services/lawyerService, ../services/dashboardService
- pages/judge/JudicialIntelligencePages.jsx -> ../../services/judgeService
- pages/JudgmentComparisonPage.jsx -> ../services/researchService
- pages/lawyer/LawyerResearchShared.jsx -> ../../services/lawyerService
- pages/RepositoryPage.js -> ../services/documentService
- pages/ResearchPage.jsx -> ../services/researchService
- pages/UploadPage.js -> ../services/documentService
- pages/VerifyOtpPage.js -> ../services/authService
- services/assistantDocument.js -> ../api/axios
- services/citizenChatService.js -> ../api/axios
- services/citizenLawyerService.js -> ../api/axios
- services/documentReaderService.js -> ../api/axios
- services/judgeService.js -> ../api/axios
- services/lawyerService.js -> ../api/axios
- services/legalDraftService.js -> ../api/axios
- services/researchService.js -> ../api/axios
- services/transliterationService.js -> ../api/axios

### No other production JS module references by basename

Candidates for cleanup only. Entry files, aliases and dynamic imports require separate checking.

- components/ModeSwitcher.js
- components/RoleRedirect.js
