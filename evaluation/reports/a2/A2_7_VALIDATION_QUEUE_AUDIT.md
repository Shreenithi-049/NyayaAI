# A2.7.1 • Validation queue audit

The [original queue](A2_6_MANUAL_VALIDATION_QUEUE.csv) remains intact. All R001–R073 IDs are reused. Handoff SHA256 787f4f986143b4417e7224fd9e003bb06b1c2b1b6ab219f54ec73232c530a2e6 matched. The preparer pins five report inputs including the closure and test report, configuration including taxonomy, upstream manifests, 140 enriched records, 140 A2.5 outputs and 140 PDF hashes. All 41,083 mention surfaces matched their text offsets. These checks establish source integrity only.

|Component|Original|Added|Final|
|---|---:|---:|---:|
|Metadata controls|6|0|6|
|Metadata conflicts|3|33|36|
|Domain|25|16|41|
|Targeted mentions|21|0|21|
|Relationship types|8|0|8|
|Full blind pages|6|0|6|
|Same-docket pair|1|0|1|
|Technical documents|3|0|3|
|Total|73|49|122|

Original primary task IDs refer to 57 distinct documents (24 in 2024, 33 in 2025), with 30 and 43 tasks respectively. Historical commercial categories comprise 37 provisional, 11 uncertain and nine rejected documents. The six blind pages span six documents, three per year and two per historical category. Primary domains there are arbitration twice, motor insurance, land, substantive criminal law and insolvency once each.

Original document primary distribution by A2.6 label

- Arbitration 11, insolvency 6, civil procedure 5.
- Banking, contract and motor insurance 3 each.
- Administrative, commercial injunction, commercial procedure, commercial recovery, damages, intellectual property and property/land 2 each.
- Civil, consumer, corporate, criminal procedure, substantive criminal, evidence, family, human rights, labour, securities, taxation and unknown 1 each.

The three original conflicts covered one title, date and judge list. The final set covers both titles, 18 dates and 16 judge lists on 34 documents. Only five of 21 uncertain domain decisions had dedicated tasks. Completing them also covers constitutional, environmental, service and succession law as secondary predictions. No additional rare-domain prompts were needed. All 16 mention types and eight observed relation types have targeted examples. Formal citation roles, cited and quoted names and linked and unresolved statutory examples are included. No positive translation or duplicate edges exist to sample.

Four technical reasons on three documents collapse to three inspections. Page 4 with both embedded controls and a replacement character includes the OCR assessment. The other pages are 8 and 6. One pair task links both PDFs. Document counts use the task owner, with the counterpart referenced separately. Final owners number 81 (33 in 2024, 48 in 2025). The separate acceptance roster covers 140.

Absent predicted domains, sparse types and six selected pages leave coverage gaps. The pilot cannot establish overall Indian legal-domain accuracy. See [sampling](A2_7_SAMPLING_PLAN.md).

## January 1 V4 integrity check

Rechecked the pinned A2.6 handoff, five report inputs, taxonomy, A2.5 manifest, all 140 PDF and processing file pairs, and every selected page against its source text. The original 73 tasks plus the existing 49 supplements are sufficient. No new tasks were added in this revision. The 61 priority references are a subset of the 122. All six blind assignments retain their original page hashes. The new V4 forms total 264,215 bytes. No independent answers, legal approvals or production releases are recorded.
