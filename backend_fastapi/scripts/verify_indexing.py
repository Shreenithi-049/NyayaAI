import sys, json
sys.path.insert(0, '.')
from app.core.database import SessionLocal
from app.models.legal_document import LegalDocument
from app.models.multilingual_index import MultilingualIndex

db = SessionLocal()

# Check a document that has both embeddings
doc = db.query(LegalDocument).filter(
    LegalDocument.embedding.isnot(None),
    LegalDocument.multilingual_embedding.isnot(None)
).first()

en_emb = json.loads(doc.embedding)
ml_emb = json.loads(doc.multilingual_embedding)

print("Document id           :", doc.id)
print("English embedding dim :", len(en_emb))
print("Multilingual emb dim  :", len(ml_emb))
print("Columns are separate  :", doc.embedding != doc.multilingual_embedding)

# Check multilingual_index rows
total_rows = db.query(MultilingualIndex).count()
distinct_docs = db.query(MultilingualIndex.document_id).distinct().count()
lang_counts = {}
for row in db.query(MultilingualIndex.document_language, ).distinct():
    lang = row[0]
    n = db.query(MultilingualIndex).filter(MultilingualIndex.document_language == lang).count()
    lang_counts[lang] = n

print()
print("multilingual_index rows     :", total_rows)
print("Distinct documents indexed  :", distinct_docs)
print("Rows by language            :", lang_counts)

# Verify a Hindi document
hi_row = db.query(MultilingualIndex).filter(MultilingualIndex.document_language == 'hi').first()
if hi_row:
    vec = json.loads(hi_row.embedding_vector)
    import numpy as np
    norm = float(np.linalg.norm(np.array(vec)))
    print()
    print("Hindi chunk sample:")
    print("  doc_id=%d  chunk=%d  dim=%d  norm=%.6f  model=%s" % (
        hi_row.document_id, hi_row.chunk_index, len(vec), norm, hi_row.model_name))

db.close()
