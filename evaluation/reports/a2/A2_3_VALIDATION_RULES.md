# Proposed acceptance rules

Only selection and transport are implemented. The following lifecycle governs later decisions.

    CANDIDATE → ACQUIRED → EXTRACTED → VALIDATED → ACCEPTED

FAILED records unsuccessful operations. DUPLICATE points to an existing representation or decision. QUARANTINED holds ambiguous material. REJECTED requires an explicit reason. FETCHING, RETRY, STAGED, DEFERRED and BLOCKED belong to transport only. ACQUIRED means a file passed transport checks. A signature and EOF marker cannot certify structural readability or legal completeness. Invalid response bytes are discarded and logged. No review artifact is implied by a quarantine transport status.

## Required checks before acceptance

1. Resolve source metadata and publisher, public URL, capture time, input hash, original PDF hash, licence link, credit, change disclosure and permissions. Exclude known publication restrictions, sealed material and unresolved privacy risks. Check withdrawal information at review and release.
2. Verify readable, accessible PDF, page sequence, issuing court, decision identity, caption, date and document type. Distinguish judgments from orders, legislative provisions, headnotes, digests, translations and procedural listings. Record missing optional fields explicitly. Missing citations alone are warnings.
3. Store meaningful original and cleaned text references, extraction method, versions, checksums and paragraph provenance. Review encoding errors, repeated headers, abrupt endings, missing pages, unusual language and low text yield. Short but complete judgments remain eligible.
4. Compare provider aliases, CNR, date, docket, neutral citation, file and normalized-text hashes. Review near matches manually. Preserve legitimate separate decisions and link representations to one canonical ID. Hold ambiguous identities.
5. Require evidence of the actual commercial issue with paragraph references. Record one reviewed primary domain and secondary domains. Require an independent completeness decision and relevant reviewer details. A keyword association cannot establish the issue.
6. Technical validation requires readable provenance, metadata availability flags, content quality and identity checks. Acceptance additionally requires confirmed relevance, completeness, rights and uniqueness. Record legal_review_status independently. Acceptance alone never establishes current authority, subsequent treatment or correctness of legal propositions.

Log outcomes, evidence, reviewer, UTC timestamp and reasons under the versioned manifests. Corrective processing creates a traceable revision. Recheck failed conditions before release. Count one accepted canonical ID once across languages and versions.
