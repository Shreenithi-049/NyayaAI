# A1.5 source verification · 29 December 2026

Verification only. No utility entry point was executed, no acquisition initiated and no PDF downloaded. Existing files under C:/Users/hp/Project_separate/NyayaAI_Datasets/Authoritative_Legal_Sources were read in place. Six [A1_5 report files](A1_5/A1_5_SOURCE_COLLECTION_REPORT.md) matched the external copies byte for byte. The existing [CSV](A1_5/AUTHORITATIVE_SOURCE_MANIFEST.csv) and [JSON](A1_5/AUTHORITATIVE_SOURCE_MANIFEST.json) agree. They remain the record for exact title, number, enactment date, URL, download timestamp, usage, size, SHA-256 and path. See also [availability](A1_5/SOURCE_AVAILABILITY_REPORT.md), [restrictions](A1_5/SOURCE_USAGE_AND_LICENCE_REPORT.md) and [three holds](A1_5/DOWNLOAD_FAILURE_REPORT.csv).

|Source|Existing collection status|Documents available|Documents verified|Remaining issues|A1.5 readiness|
|---|---|---:|---|---|---|
|[India Code](https://www.indiacode.gov.in/)|12 candidate URLs on canonical host|0 direct|0|Earlier www TLS and canonical robots failure. Recheck manually.|Pending|
|[Legacy India Code](https://www.indiacode.nic.in/)|Previous redirect|0|0|No independent legacy edition|Pending|
|[Supreme Court](https://www.sci.gov.in/)|Reference only|0|0|No official judgment or citation set|Pending|
|[eCourts judgments](https://judgments.ecourts.gov.in/)|No portal acquisition|0|0|Separate district catalogue candidate is not a verified judgment|Pending|
|[eGazette](https://egazette.gov.in/)|No direct acquisition|0|0|Commencement, amendments and savings|Pending|
|[Nalanda](https://nalanda.dcourts.gov.in/documents/page/2/)|Court references|6|6 file checks|Version review|Partial|
|[Pathanamthitta](https://pathanamthitta.dcourts.gov.in/document-category/rules-and-regulations/)|Court references|3|3 file checks|Version review|Partial|

Both court catalogue HEAD requests returned HTTP 200 without following redirects. No content fetched from attachment URLs. This confirms page availability only. No repeat checks of blocked or gated endpoints. The nine PDF paths were under the external root. Each matched both manifest and configuration pins, byte count and page count. PyMuPDF opened each without password or repair, extracted page text, and normalized title and Act number matched in the opening text. All nine carry 2026-12-29 UTC download dates. The collection has no PDF duplicate under evaluation. No digital signature authenticity claim.

## Legal coverage and dates

Dates below are initial commencement pointers, subject to provision, territory, amendments, exceptions and saved proceedings. Current candidate is provisional. No edition has been cleared for a particular legal answer.

|Document and existing ID|Classification|Status and date evidence|
|---|---|---|
|Constitution / constitution|Manual access required|Adopted 26 Nov 1949. Local third-party copy lacks edition verification.|
|IPC 45/1860 / ipc|Available but version uncertain|Historical, [1 Jan 1862](https://mcrhrdi.gov.in/2024/splfc2024/material/Handbook%20Law%202024%20FC.pdf#page=133). Check BNS savings.|
|BNS 45/2023 / bns|Available but version uncertain|Current candidate, 1 Jul 2024 with exception below|
|CrPC 2/1974 / crpc|Available but version uncertain|Historical, section 1 gives 1 Apr 1974. Check BNSS savings.|
|BNSS 46/2023 / bnss|Available but version uncertain|Current candidate, 1 Jul 2024 with schedule exception below|
|Evidence Act 1/1872 / iea|Available but verification incomplete|Historical, 1 Sep 1872 in section 1. Copy marked updated 13 Mar 2020. Check later changes and BSA savings.|
|BSA 47/2023 / bsa|Available but version uncertain|Current candidate, 1 Jul 2024|
|Contract Act 9/1872 / contract|Available but version uncertain|Current candidate, 1 Sep 1872 in section 1|
|Motor Vehicles Act / mva|Manual access required|Previous fallback denied. Mention in another record is insufficient.|
|IT Act 21/2000 / it|Available but version uncertain|Current candidate, [17 Oct 2000 notification note](https://indiacode.gov.in/server/api/core/bitstreams/770a7d02-48f2-4274-bab9-10d0f48ee264/content#page=7)|
|CPC 5/1908 / cpc|Available but version uncertain|Current candidate, 1 Jan 1909 in section 1|
|Consumer Protection Act 2019 / consumer|Manual access required|Prior reproduction permission hold|
|Companies Act 2013|Missing|Needed for D07 company matters|
|Arbitration and Conciliation Act 1996|Missing|Needed for arbitral procedure and remedies|
|Insolvency and Bankruptcy Code 2016|Missing|Needed for insolvency and liquidation|
|Commercial Courts Act 2015|Missing|Needed for commercial forum and procedure|

[Home Ministry parliamentary response](https://www.mha.gov.in/MHA1/Par2017/pdfs/par2024-pdfs/LS30072024/1377.pdf#page=1) identifies the initial BNS section 106(2) exception and corresponding BNSS First Schedule entry. Check subsequent notifications for the relevant date. Repeal does not resolve pending proceedings automatically. Four additions were assessed against the existing collection only.

## Utility and handoff

[Collector](../scripts/collect_authoritative_sources.py), [config](../scripts/legal_source_config.json), [offline tests](../scripts/test_authoritative_sources.py) and [instructions](../scripts/A1_5_COLLECTION.md) exist. prepare and host validate HTTPS government domains and policy/attachment relationships. Client.request checks robots, bounds requests and retries, pauses restricted hosts and rejects redirects. inspect_pdf checks structure and title. collect enforces size, 4 GiB reserve, hashes, no overwrite and file-level resume. reports separates plans, provenance and unresolved outcomes. Prior run reported seven offline tests passing. No new test run of that utility. Access classification still relies on human policy review. Domain checks alone do not verify legal accuracy.

The external review area separates answer work from training. Limited discovery helps locate candidates. The present set cannot support final statutory, case citation or multilingual gold labels. Obtain dated official versions, decisions and pinpoint citations, verify treatment and language equivalence, then require independent adjudication. No case or answer certified.
