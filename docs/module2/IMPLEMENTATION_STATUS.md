# Module 2 verification on 15 December 2026

**Partial acceptance.** Both user-trained English checkpoints are installed and independently evaluated on CPU. Their ZIP matches the supplied Colab SHA256 `760ae7d19326c10228f0681bcee0ec01b024ac00f9aaf2d42a97b8f4d7df2f89`. The installation lives under backend_fastapi/module2_local/opennyai-760ae7d1. Keep that directory and the original archive private.

- [Model validation](results/colab-validation.json) covers tokenizers, weights, mappings and metrics. [Evaluation](EVALUATION_REPORT.md) includes held-out replay, performance and output review.
- Stored and private examination share a CPU pipeline. Only entity and rhetorical role predictions use these trained heads. Evidence links, explanations and follow-up retrieval can be wrong even when predictions are correct.
- [Verification commands](TESTING_GUIDE.md) use isolated test stores for document and browser checks. Production records, embeddings and schemas were left alone. No paid service, local full training or driver installation was used.
- [Live search and temporary examination](LIVE_RESEARCH.md) passed. Permanent growth and restart verification await confirmation of provider retention rights. Existing local data remains searchable.

## Dashboard accessibility

Verified login through search, reader, examination, questions and private PDF review in Chrome for all three roles. Advanced Research now distinguishes provider citations from stored reader IDs. English, Tamil and Hindi include the missing match label and use the existing all-years translation. See the [navigation walkthrough](TESTING_GUIDE.md#test-the-complete-navigation-flow) and [test scope](EVALUATION_REPORT.md#application-regression-checks). The browser run used English with an isolated index and accounts.

## Remaining acceptance work

Tamil OCR made character substitutions. Check scans against their images. Evaluate natural scans and multilingual documents with fluent reviewers. Obtain independent legal review for evidence links, explanations and contextual answers. Improve rare role recall and assess a fresh holdout before relying on role classifications. Measure memory under concurrent search and translation, and check site-specific database and origin settings before deployment.
