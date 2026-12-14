# Phase 10 verification on 14 December 2026

**Open.** NyayaAI has a hybrid search path. The running server has a zero interactive budget. It can currently answer from its local index only. This correction made zero authenticated Indian Kanoon requests and incurred ₹0 in provider charges. Public documentation was read without credentials. No bulk acquisition was attempted.

## Scope and provenance

The restarted service on port 8000 returned 183 for both the public count and list. The [local audit](ACQUISITION_PHASE10.md) recorded 151 Indian Kanoon documents, 4 retained Dattam Supreme Court records, 28 retained Dattam High Court records and 1,383 indexed chunks. Six legacy aliases and an invalid fixture are excluded. No private uploads are in the public count. Private case analysis uses a separate path. No database reset or private-file deletion was performed. The additional public dataset worker was stopped. Its earlier run instructions are historical. Do not use it to expand this repository.

A configured token was detected without displaying it. Its current validity, permissions, remaining balance, free credits, rate quota, redistribution rights and searchable collection size have not been established. No account balance endpoint or complete export was found in the [public API documentation](https://api.indiankanoon.org/documentation/). A private bulk agreement would need provider confirmation. Search returns query-specific pages, with zero-based numbering, up to 50 pages per request and a 1,000-page ceiling. A returned range describes that query only. No provider uptime or completeness guarantee has been verified.

## Retrieval and safeguards

Authenticated research and repository search accept local, live or combined scope, page number, court, year bounds and document type. One provider page is requested at a time. Local semantic retrieval considers up to 50 ranked candidates. Type and court filtering can leave sparse pages. Deduplication by provider identity and reranking apply within a merged page. Paging two independent indexes may repeat a result across pages. No global ranking guarantee is implied.

Citizen research, chat evidence, Lawyer research, Judge precedent search and comparison have retrieval paths. The repository can open an external result using an ik- prefixed reader key. The reader uses provider text and existing translation controls. A PDF generated from the text is a convenience copy. It has no certified status. Snippets alone are insufficient to establish a holding. Check the linked original, dates, court and citations before relying on a result.

The interactive client reserves published costs before calls in backend_fastapi/ik-interactive.db. IK_INTERACTIVE_BUDGET_PAISE is a cumulative server process environment ceiling against that ledger, default 0. It does not reset daily. Failed calls can consume the local reservation. Do not clear the ledger to reset usage. Separate acquisition scripts have their own controls and are outside this ceiling. Use a single API worker for the process-local throttle. The client spaces calls by two seconds, observes Retry-After, and returns a warning on provider failure. Search and document responses can be reused in memory for 120 and 600 seconds respectively, up to 30 entries. Search snippets can be embedded transiently. Persistent import requires IK_ALLOW_DOCUMENT_RETENTION=1 and a free-space check of 4 GiB. Keep retention off pending rights confirmation. Review provider [attribution terms](https://api.indiankanoon.org/terms/) and any account-specific permissions before enabling use. The shared layout no longer displays the provider logo. Confirm permission for logo-free attribution before publishing provider results.

## Costs and capacity

[Published prices](https://api.indiankanoon.org/pricing/) in INR are ₹0.50 per search page, ₹0.20 per full text, ₹0.50 per original, ₹0.05 per fragment and ₹0.02 per metadata request. A page plus one text costs ₹0.70 before any applicable credits or taxes. The advertised ₹500 development allowance and ₹10,000 monthly allowance for verified qualifying noncommercial use have not been confirmed for this account.

For illustration, one million distinct texts at ten new IDs per page would cost ₹250,000 for discovery and text, plus ₹500,000 for one million originals. This idealized calculation ignores overlaps, restricted results and page ceilings. It is neither a bulk quotation nor evidence that such enumeration is possible. Linear extrapolation from a roughly 70 MB application database with 183 public records suggests about 380 GB per million records before PDFs, working space and backups. Actual text lengths, embedding sizes and unrelated application data affect this estimate. One million 1 MB PDFs would add about 1 TB. A full estimate requires a licensed inventory and representative sizes. Free space fell below the 4 GiB floor during testing and recovered to 5.27 GiB after Chrome and the test server closed. No extra storage, paid access or bulk download is authorized.

## Verification

- 88 backend tests and 31 frontend tests passed. The production build compiled. A later generated-PDF label change was covered by the frontend test rerun. Provider contract fixtures test duplicate suppression, ranking, year filters, ID mismatch, transient text, PDF generation and budget exhaustion. Those fixtures provide no live evidence.
- Authenticated headless Chrome used the React app on port 3000 and FastAPI on 8011 with a disposable database seeded only from canonical public records and indexes. Each role signed in with a temporary account. The browser routed requests to that server without fabricating responses. The main service was checked separately.
- Citizen research returned 1130386 for Section 19 domestic violence. Tamil repository search for பிரிவு 19 returned two records and opened /documents/133/read. Anuradha Bhasin vs Union of India had no local title match and returned zero hits with liveDisabled. This is an unresolved coverage test.
- Citizen, Lawyer and Judge each returned 257876 for Kesavananda Bharati followed by constitution, அரசியலமைப்பு, संविधान, arasiyalamaippu or samvidhan. These are mixed-script and romanized topic checks for one named case. Broader multilingual accuracy is unmeasured. One translation request failed during the Lawyer browser run. Translated output, chatbot generation, external comparison, external downloads and discovery of new provider-only cases remain unverified.
- To reproduce the browser run, start the React dev server and install the locked Playwright Core dependency in .phase10-tools using npm ci. From backend_fastapi run the following with local model files and Chrome available.

```powershell
$env:IK_INTERACTIVE_BUDGET_PAISE = '0'
venv\Scripts\python.exe -X utf8 -m scripts.verify_hybrid_browser
```

## Remaining acceptance gate

Obtain a spending ceiling and confirm account permissions. For a case absent locally, capture the genuine provider ID, source link, citation, date, court and query range. Open the full text through the authenticated reader, verify translation and authorized download, compare the local and combined ranking and confirm private records stay excluded. Reconcile ledger reservations with actual provider charges. No claim of complete collection access or continuous availability is warranted.
