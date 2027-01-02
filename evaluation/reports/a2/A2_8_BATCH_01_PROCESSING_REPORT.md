# A2.8 • Batch 01 processing

PyMuPDF extracted digital text from all 102 retrieved files. Two failed first-page identity gates before structured processing. All 100 eligible records passed the unchanged A2.5 processor and locked 2.7.11 enrichment. This gives 100/102 (98.04%) end-to-end technical admission and 100/100 successful processing among admitted cases.

- 2,330 physical pages with zero sparse pages or OCR referrals in the admitted set.
- 5,011,215 raw characters and 4,931,732 cleaned characters (98.41% retention).
- 95,394/95,394 eligible lines and 26,325/26,325 structural units mapped. Of these units 19,391 have uncertain boundaries. Use physical pages and offsets, without assuming official judicial paragraph numbering.
- 92 documents retained repeated reporter text as a warning. No admitted records have additional technical-review flags.
- 25,684 mentions including 713 monetary amounts. 16,172 evidence-linked relationship candidates.
- 1,271/1,700 normalized metadata slots populated (74.76%). The 26 conflicts across 24 records comprise 16 dates, six judge lists and four case titles. Preserve raw dates and caption dates. A single judge field cannot establish bench or authorship.
- Acquisition with inline processing took 108.0 s, including 47.163 s of technical processing. Enrichment took 49.828 s. The dry run, reporting and verification are separate.

The isolated adapter retained source URLs, checksum pointers, original metadata, technical flags, provisional labels and review gates. No original commercial-screen labels were assigned to expansion documents.
