"""Run the real API against a disposable public-only SQLite test database."""
import os, secrets, tempfile, subprocess, threading, time, sys
from pathlib import Path
import sqlite3
import uvicorn

def run():
    with tempfile.TemporaryDirectory() as tmp:
        test = Path(tmp)/"browser.db"
        original=Path("nyayaai.db").resolve()
        if not original.is_file():
            raise RuntimeError("Run in backend_fastapi")
        os.environ.setdefault("IK_INTERACTIVE_BUDGET_PAISE","0")
        os.environ.update(DATABASE_URL="sqlite:///"+test.as_posix(), JWT_SECRET=secrets.token_hex(32),
                          HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",OMP_NUM_THREADS="2",
                          OPENAI_API_KEY="",GEMINI_API_KEY="")
        from app.main import app
        from app.core.database import Base, engine, SessionLocal
        from app.core.security import hash_password
        from app.models.user import Role, User
        from app.repositories.document_repository import official_documents
        from app.models.legal_document import LegalDocument as Doc
        from sqlalchemy import create_engine
        from sqlalchemy.orm import Session
        assert Path(engine.url.database).resolve()==test
        Base.metadata.create_all(engine)
        source=create_engine("sqlite://",creator=lambda:sqlite3.connect(original.as_uri()+"?mode=ro",uri=True))
        with Session(source) as db:
            ids=[i for i, in official_documents(db).with_entities(Doc.id)]
        source.dispose()
        engine.dispose()
        from contextlib import closing
        with closing(sqlite3.connect(test.as_uri(),uri=True)) as db, db:
            db.execute("ATTACH DATABASE ? AS corpus",(original.as_uri()+"?mode=ro",))
            for table,key in [("legal_documents","id"),("multilingual_index","document_id")]:
                cols = ", ".join('"' + r[1] + '"' for r in db.execute("pragma table_info("+table+")"))
                db.execute(f"INSERT INTO {table} ({cols}) SELECT {cols} FROM corpus.{table} WHERE {key} IN ({','.join('?' for _ in ids)})",ids)
        db.close()
        password=secrets.token_urlsafe(20)
        with SessionLocal() as db:
            for role in (Role.CIVILIAN,Role.LAWYER,Role.JUDGE):
                db.add(User(full_name="Browser Test",email=role.value.lower()+"@example.com",password_hash=hash_password(password),role=role))
            db.commit()
        import asyncio
        if sys.platform == 'win32': asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        server=uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=8011,access_log=True))
        t=threading.Thread(target=server.run,daemon=True)
        t.start()
        try:
            for _ in range(100):
                if server.started:break
                time.sleep(.1)
            assert server.started
            env=dict(os.environ,TEST_PASSWORD=password)
            env.pop('JWT_SECRET')
            subprocess.run(["node","../.phase10-tools/browser.cjs"],env=env,check=True,timeout=950)
        finally:
            server.should_exit=True
            t.join(12)
            engine.dispose()

if __name__=="__main__":
    run()
