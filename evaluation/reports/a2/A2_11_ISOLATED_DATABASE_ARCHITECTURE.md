# Isolated SQLite schema

Only evaluation/corpus/data/retrieval/b1/database/b1.sqlite is accepted. Application ID 21101. Initial schema fingerprint 4e5780c6472778e29188ccffbb5f513e1609643e7bcab92429fbfd5143545f9d. Reject alternate paths, linked database files and wrong application IDs. Explicit read-only connections for retrieval. No production ORM engine. Empty integrity check passed. Synthetic tests use temporary DBs.

legal_documents stores source metadata, canonical ID, provenance, rights, content/config fingerprints and document vectors. multilingual_index uses document FK, ordinal, SHA-256 chunk and embedding identities, cleaned offsets, original physical-page references, language, dimension and JSON. Partial rows allow null vectors and remain non-searchable. Unique keys prevent duplicate PDF, body, URL, ordinal and vector identity. This schema is a pilot subset, not a drop-in B0 clone. The mutable DB initial digest is recorded separately from immutable handoff references.
