import sys
sys.path.insert(0, '.')
from app.core.database import SessionLocal
from app.models.legal_document import LegalDocument

db = SessionLocal()
docs = db.query(LegalDocument).all()

no_ml   = [d for d in docs if not d.multilingual_embedding]
has_ml  = [d for d in docs if d.multilingual_embedding]
no_text = [d for d in no_ml if not (d.judgment_text or d.extracted_text or d.description or '').strip()]

print("total=%d  has_ml=%d  needs_ml=%d  no_text=%d" % (len(docs), len(has_ml), len(no_ml), len(no_text)))
print()
print("Sample rows (first 10):")
for d in docs[:10]:
    t = (d.judgment_text or d.extracted_text or d.description or '')
    src   = str(d.source or 'none')[:14]
    title = d.title[:45].encode('ascii', 'replace').decode()
    has_e = bool(d.embedding)
    has_m = bool(d.multilingual_embedding)
    print("  id=%-3d  en_emb=%-5s  ml_emb=%-5s  chars=%-6d  src=%-14s  %s" % (
        d.id, has_e, has_m, len(t), src, title))

db.close()
