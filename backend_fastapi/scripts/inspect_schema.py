import sys, sqlite3
sys.path.insert(0, '.')
from app.core.config import get_settings

db_url  = get_settings().DATABASE_URL
db_path = db_url.replace("sqlite:///", "").lstrip("./")
if not db_path:
    db_path = "nyayaai.db"

conn = sqlite3.connect(db_path)
cur  = conn.cursor()

cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
print("Tables:", [r[0] for r in cur.fetchall()])

cur.execute("PRAGMA table_info(multilingual_index)")
print("\nmultilingual_index columns:")
for row in cur.fetchall():
    print(" ", row)

cur.execute("SELECT COUNT(*) FROM multilingual_index")
print("\nRows in multilingual_index:", cur.fetchone()[0])

cur.execute("SELECT COUNT(*) FROM legal_documents WHERE multilingual_embedding IS NOT NULL")
print("legal_documents with multilingual_embedding:", cur.fetchone()[0])

conn.close()
