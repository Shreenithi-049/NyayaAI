
import sqlite3

conn = sqlite3.connect("nyayaai.db")
cursor = conn.cursor()

# List all tables
print("\n=== DATABASE TABLES ===")

cursor.execute("""
    SELECT name
    FROM sqlite_master
    WHERE type = 'table';
""")

tables = cursor.fetchall()

for table in tables:
    print(table[0])

# Check Alembic migration version
print("\n=== ALEMBIC VERSION ===")

try:
    cursor.execute("SELECT * FROM alembic_version")
    print(cursor.fetchall())
except sqlite3.OperationalError as e:
    print("Migration history:", e)

conn.close()
