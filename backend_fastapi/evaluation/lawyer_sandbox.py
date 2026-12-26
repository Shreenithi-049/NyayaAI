"""Run only on loopback with synthetic users in an isolated database."""
if __name__ == "__main__":
    import os, secrets, tempfile
    from pathlib import Path
    import uvicorn
    import asyncio
    if os.name=="nt":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    from sqlalchemy.orm import Session
    db_path = Path(tempfile.mkdtemp(prefix="nyaya-lawyer-")) / "fixture.db"
    os.environ.update(DATABASE_URL="sqlite:///"+db_path.as_posix(),JWT_SECRET=secrets.token_urlsafe(48),
                      HF_HUB_OFFLINE="1",OMP_NUM_THREADS="2",GEMINI_API_KEY="",OPENAI_API_KEY="",
                      INDIAN_KANOON_API_TOKEN="",ECOURTS_API_TOKEN="")
    from app.main import app
    from app.core.database import Base, engine
    from app.core.security import hash_password
    from app.models.user import User, Role
    from app.models.legal_document import LegalDocument, DocumentCategory
    if Path(engine.url.database).resolve()!=db_path.resolve():
        raise RuntimeError("Expected temporary database")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        for role in (Role.LAWYER,Role.JUDGE,Role.CIVILIAN):
            db.add(User(email=role.value.lower()+"@example.com",role=role,
                        full_name="Synthetic reviewer",password_hash=hash_password(os.environ["LAW_TEST_PASSWORD"])))
        db.add(LegalDocument(title="Synthetic order",source_file="test",category=DocumentCategory.JUDGMENT,
            court="Fixture",year=2022,source="indian_kanoon",external_id="999",citation="TEST 99",
            judgment_text="TEST 99\n\n2. We hold that written consent was required.\n\n3. The appeal is dismissed."))
        db.commit()
    uvicorn.run(app,host="127.0.0.1",port=8021,access_log=False)
