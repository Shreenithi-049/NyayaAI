# A1.5 research collection

Run from the project root with Python 3.10+, requests and PyMuPDF. The utility reads the backend SQLite file through a read-only immutable connection. Use a quiescent snapshot. Live WAL changes may be missing. The default output is the external directory configured in legal_source_config.json. The [repository report](../reports/A1_5/A1_5_SOURCE_COLLECTION_REPORT.md) is a dated snapshot. Only external outputs change on subsequent runs.

~~~powershell
python -B evaluation/scripts/collect_authoritative_sources.py --dry-run
python -B evaluation/scripts/collect_authoritative_sources.py --download
python -B evaluation/scripts/collect_authoritative_sources.py --verify
python -B evaluation/scripts/test_authoritative_sources.py
~~~

Review PROPOSED_MANIFEST.csv between the first two commands. Dry run is offline. Each transfer requires the matching JSON proposal, approved government host, configured policy, reviewed access and acceptable crawler rules. The initial proposal predates the checksum pins. Refresh the proposal before a new run. Existing matching files are reused. Changed hashes, untracked files and redirects require review. A retry restarts the failed document from byte zero. After throttling, wait out the indicated interval before a new run. Preserve prior manifests before changing editions. Use a new ID for each edition. Never point --output at an application, training or backup directory.

## Discovery and scope

~~~powershell
python -B evaluation/scripts/collect_authoritative_sources.py --discover
python -B evaluation/scripts/collect_authoritative_sources.py --query "Satender"
~~~

Discovery reads only configured public HTML catalogues. It matches anchor text locally against title tokens, resolves direct links and writes candidate JSON. It cannot search dynamic or CAPTCHA-gated portals. The judgment example uses one [New Delhi court listing](https://newdelhi.dcourts.gov.in/document-category/important-judgments/page/4/) under its [reference terms](https://newdelhi.dcourts.gov.in/website-policies/). It returned one candidate on 29 December 2026. An order or circular can match. No judgment was downloaded.

For new sources, independently check terms, issuer, permitted access and rate limits first. Supply --config with a reviewed JSON copy. Limit judgment_catalogues to three public pages and documents to 30 requested items. Use interval_seconds to slow requests. Never add credentials, private queries or expiring links. Candidate results default to hold. Confirm the actual case title, citation, year, date, bench, document type and provenance before appending a candidate to documents and setting access to reference. An optional match string should identify the source in its first six pages. For a changed URL or edition, review the source again and use a fresh checksum pin once independently validated. Scan-only files require manual review.

## Evidence separation

Keep candidate sources outside production. Freeze the query list before judging. Independent reviewers should check the controlling edition and record provision or paragraph, effective dates, amendments, commencement, repeal, savings and conflicts. Cross-check court-hosted statutes against [India Code](https://indiacode.gov.in/) and the [Gazette](https://egazette.gov.in/). Verify decisions through the issuing court, [Supreme Court](https://www.sci.gov.in/) or [eCourts](https://judgments.ecourts.gov.in/) when permitted. A reference copy alone cannot establish the law applicable on a particular date.

Use the external review/ directory for independent labels and adjudication. Suggested CSV headers follow. Keep reviewers blind to production answers and model rankings. Freeze approved labels separately from retrieval and training inputs. The collector never reads those labels.

~~~csv
query_id,language,as_of_date,document_id,sha256,edition_evidence,pinpoint,relevance,reviewer_code,judgment_status,adjudication,approved_answer
~~~

## Initial access decisions

The [Pathanamthitta catalogue](https://pathanamthitta.dcourts.gov.in/document-category/rules-and-regulations/) and [Nalanda catalogue](https://nalanda.dcourts.gov.in/documents/page/2/) linked the nine retained files. The court hosts permitted the catalogue paths. The attachment host returned 404 for robots.txt. Both court policies require attribution and exclude third-party rights. These are reference copies only. India Code's canonical crawler endpoint returned HTTP 500. The NIC address redirected to the canonical portal. No blocked route was bypassed.

The [Social Justice policy](https://socialjustice.gov.in/common/1381) permits attributed reproduction subject to conditions, but the crawler check returned 503. Delhi Transport returned 403 for its crawler endpoint. The [Consumer Affairs policy](https://consumeraffairs.gov.in/pages/website-policies) requires reproduction permission. These three titles remain on hold. No inference of automated access permission should be drawn from a search result or a working browser link alone.
