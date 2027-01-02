# A2.5 source-linked structure

**32,606 non-header structural units** and 11,723 preserved running-header units make 44,329 records in the paragraphs arrays. These are automated segments. Multiple units can belong to one judicial paragraph. Headnotes, reporter content, quoted judgments and footnotes remain available.

|Boundary method|Count|
|---|---:|
|Numbered marker|9,381|
|Subparagraph|1,979|
|Text block|14,371|
|Page start|45|
|Possible heading|4,559|
|Heading|117|
|Order or directions heading|35|
|Possible opinion heading|10|
|Quotation start|2,109|
|Retained running header|11,723|

9,213 numbered records contain word characters after their marker. The remainder may be standalone markers or fragments. Neither figure is a human-confirmed count of judicial paragraphs. Numbers in cited material can also trigger a boundary. Only observed markers populate original_number. No missing numbers are generated.

32,817 of 44,329 boundaries are uncertain, including all retained header units. Excluding those leaves 21,094 uncertain boundaries among 32,606 non-header units. Confidence describes a marker or heuristic. It does not assess the legal function of the passage. In particular a potential dissent heading does not establish authorship, and an order heading does not identify all operative reasoning.

The structure engine can join a plausible lower-case continuation directly across adjacent pages with no intervening heading. Zero direct joins occurred in this collection. For 1,354 possible continuations interrupted by retained headers, continuation_of points to the preceding segment. Read the connected page spans together subject to review. Preserve each segment and its original sequence. This avoids moving court-report material across the body.

Paragraph IDs combine document identity, SHA256 of whitespace-normalized cleaned text and occurrence number within the representation. Identical language and restarted numbering in different opinions receive distinct IDs. IDs remain stable for identical inputs, parser version and sequence. A changed segmentation or inserted equal passage can alter IDs. Keep versioned crosswalks in future revisions.

All 44,329 IDs were unique. All 44,329 units mapped to verified one-based source line ranges. The [document metrics](A2_5_DOCUMENT_PROCESSING_METRICS.csv) count all units under paragraphs, separate header_units and nonheader_units, and distinguish cross_page joins from linked continuations.
