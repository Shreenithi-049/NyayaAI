# Phase 7 search integration

The existing search APIs read the current database on each request. The local search paths keep BGE-M3 and English MiniLM scores separate until ranking. The official index includes only canonical records with completed status. The search service loads matching documents in groups of up to 400 IDs and checks completeness before choosing the best score and applying the result limit. This lets a valid lower-ranked record replace an incomplete one.

For provision queries, the search selects a chunk containing the requested section or article when available and shows the surrounding passage. It keeps the measured similarity score. Combined research results prefer local metadata for the same provider ID and preserve separate judgments that share a caption. Legacy source links and provider IDs remain available to Lawyer and Judge searches.

## Offline checks

- English Section 19 domestic violence returned Indian Kanoon record 1130386. Tamil பிரிவு 19 and Hindi धारा 19 each found two records including 1130386. The broader English domestic violence query produced five distinct IDs at a limit of five. All returned source links.
- The local Citizen evidence lookup returned one source. Lawyer and Judge searches each returned the indexed Kesavananda Bharati record with provider calls mocked. This record contains an excerpt only. A search hit does not guarantee that a full judgment is stored.
- Regression tests cover a section deep in a second chunk, replacement of an incomplete leader, duplicate provider IDs, distinct judgments with matching captions, newly indexed revisions and legacy links.

Checks exercised backend services and the Judge handler. Browser flows, authentication and live Indian Kanoon responses were outside these offline tests. The backend still uses the existing Indian Kanoon integration when configured for live research.
