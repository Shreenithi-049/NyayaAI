"""Isolated browser check. Run with python -m scripts.module2_browser."""
import asyncio
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import threading
import time

import uvicorn


class Spa(SimpleHTTPRequestHandler):
    def do_GET(self):
        if not Path(self.translate_path(self.path)).is_file():
            self.path = "/index.html"
        super().do_GET()

    def log_message(self,*args):
        pass


def run(live=False):
    web = Path(os.getenv("MODULE2_WEB_BUILD","module2_local/web-verification")).resolve()
    if not (web/"index.html").is_file():
        raise RuntimeError("Build the isolated frontend first")
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)/"check.db"
        os.environ.update(DATABASE_URL="sqlite:///"+path.as_posix(),JWT_SECRET=secrets.token_hex(32),
                          INDIAN_KANOON_API_TOKEN="",IK_INTERACTIVE_BUDGET_PAISE="0",IK_ALLOW_DOCUMENT_RETENTION="0",
                          HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",OMP_NUM_THREADS="2",
                          MKL_NUM_THREADS="2",OPENAI_API_KEY="",GEMINI_API_KEY="")
        if live:
            # Never point a verification run at the configured application database.
            os.environ.pop("INDIAN_KANOON_API_TOKEN")
            from app.services.ik_transport import free_account
            if not free_account():
                raise RuntimeError("Expected the confirmed free-only account")
        from app.main import app
        from app.core.database import Base,engine,SessionLocal
        from app.core.security import hash_password
        from app.models.user import Role,User
        from app.models.legal_document import LegalDocument,DocumentCategory
        if Path(engine.url.database).resolve()!=path:
            raise RuntimeError("Expected isolated database")
        Base.metadata.create_all(engine)
        password = secrets.token_urlsafe(24)
        if not live:
            prepare_local(temp, SessionLocal, LegalDocument, DocumentCategory)
        with SessionLocal() as db:
            for role in (Role.CIVILIAN,Role.LAWYER,Role.JUDGE):
                db.add(User(full_name="Browser Test",email=role.value.lower()+"@example.com",
                            password_hash=hash_password(password),role=role))
            db.commit()
        serve(app, web, engine, password, temp, live)
        if live:
            with SessionLocal() as db:
                assert db.query(LegalDocument).count() == 0
            engine.dispose()
            verify_in_memory()
            from scripts.module2_benchmark import peak_mib
            print("Peak backend MiB", peak_mib())


def verify_in_memory():
    """Exercise the real embedding pipeline without committing or retaining a body."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from app.core.database import Base
    from app.services import hybrid_search as search, ik_transport
    from app.services.acquisition_repository import Repository
    from app.models.multilingual_index import MultilingualIndex
    from app.api.document_reader import read_document
    from app.services.query_intelligence import merge_research
    from types import SimpleNamespace

    cache = ik_transport._recent
    tid, body = next((key[1].split("/")[1], value[1]) for key,value in cache.items()
                     if key[1].startswith("doc/"))
    hits = next(value[1]["docs"] for key,value in cache.items() if key[1]=="search/")
    hit = next(h for h in hits if str(h["tid"])==tid)
    ram = create_engine("sqlite://")
    try:
        Base.metadata.create_all(ram)
        with Session(ram) as db:
            state, doc = Repository.publish(db, tid, hit, body)
            assert state=="inserted" and doc.indexing_status=="completed"
            print("RAM index chunks",db.query(MultilingualIndex).count(), flush=True)
            user = SimpleNamespace(email="test@example.com", role="LAWYER")
            assert read_document("ik-"+tid,db,user)["id"] == doc.id
            for query in ("consumer rights against defective products",
                          "consumer protection against defective goods", doc.title):
                rows = search.retrieve(db, query, source="local")["results"]
                print("Local matches",len(rows),flush=True)
            assert rows and rows[0]["id"]==doc.id
            remote = [dict(doc_id=str(h["tid"]), retrieval_score=0) for h in hits]
            assert len(merge_research(rows,remote,50))==len({r["doc_id"] for r in remote})
            print("Duplicate collapsed, transient reader resolved local key")
            db.rollback()
    finally:
        ram.dispose()


def prepare_local(temp, SessionLocal, LegalDocument, DocumentCategory):
        case = json.loads(Path("module2_local/InRhetoricalRoles/test.json").read_bytes())[5]
        raw = case["data"]["text"]
        import fitz
        with fitz.open() as digital, fitz.open() as scan:
            page = digital.new_page(width=420,height=180)
            page.insert_text((30,50),"JUDGMENT",fontsize=18)
            page.insert_text((30,100),case["annotations"][0]["result"][-2]["value"]["text"].strip(),fontsize=16)
            picture = page.get_pixmap(dpi=200)
            image = scan.new_page(width=420,height=180)
            image.insert_image(image.rect,pixmap=picture)
            scan.save(str(Path(temp)/"scan.pdf"),deflate=True)
        with SessionLocal() as db:
            # Synthetic provider identity deliberately differs from the reader primary key.
            from app.services.multilingual_indexing_service import multilingual_indexing_service
            document = LegalDocument(id=1,title="Petition for relief",category=DocumentCategory.JUDGMENT,
                   file_type="JSON",source_file="test.json",document_type="judgment",judgment_text=raw,
                   source="indian_kanoon",external_id="987654321",court="High Court",year=2020)
            db.add(document)
            db.flush()
            stats = multilingual_indexing_service.index_document(db, document)
            if document.indexing_status != "completed":
                raise RuntimeError(f"Temporary search indexing failed {stats}")
            db.commit()


def serve(app, web, engine, password, temp, live):
        if sys.platform=="win32":
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        backend = uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=0,access_log=False))
        server = ThreadingHTTPServer(("127.0.0.1",0),partial(Spa,directory=str(web)))
        worker = threading.Thread(target=backend.run,daemon=True)
        worker.start()
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            for _ in range(100):
                if backend.started:
                    break
                time.sleep(.1)
            port = backend.servers[0].sockets[0].getsockname()[1]
            env = dict(os.environ,TEST_PASSWORD=password,TEST_SCAN=str(Path(temp)/"scan.pdf"),WEB_URL=f"http://127.0.0.1:{server.server_port}",
                       API_URL=f"http://127.0.0.1:{port}")
            env.pop("JWT_SECRET",None)
            env.pop("INDIAN_KANOON_API_TOKEN",None)
            env["CHECK_LIVE"] = "1" if live else "0"
            subprocess.run(["node","../.phase10-tools/module2.cjs"],env=env,timeout=480,check=True)
        finally:
            server.shutdown()
            server.server_close()
            backend.should_exit=True
            worker.join(15)
            engine.dispose()


if __name__=="__main__":
    run("--live" in sys.argv)
