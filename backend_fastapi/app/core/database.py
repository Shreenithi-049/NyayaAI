from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from app.core.config import get_settings

settings = get_settings()

def _sqlite_connect_args() -> dict:
    """Extra connect_args for SQLite only — WAL mode + 30 s busy timeout."""
    if settings.DATABASE_URL.startswith("sqlite"):
        return {
            "check_same_thread": False,
            "timeout": 30,           # wait up to 30 s for a write lock
        }
    return {}


def _engine_kwargs() -> dict:
    """Pool settings differ between SQLite (StaticPool) and other DBs."""
    if settings.DATABASE_URL.startswith("sqlite"):
        # SQLite does not support multiple pool connections in WAL mode well;
        # use a single shared connection with StaticPool for scripts.
        return {"connect_args": _sqlite_connect_args()}
    return {
        "pool_pre_ping": True,
        "pool_size": 10,
        "max_overflow": 20,
        "connect_args": {},
    }


engine = create_engine(settings.DATABASE_URL, **_engine_kwargs())


def _enable_wal(connection, _record):
    """Switch SQLite to WAL journal mode on every new connection."""
    if settings.DATABASE_URL.startswith("sqlite"):
        try:
            # connection here is a raw sqlite3.Connection object
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("PRAGMA busy_timeout=30000")
        except Exception:
            # DB may already be in WAL mode or locked during startup — non-fatal
            pass


from sqlalchemy import event
event.listen(engine, "connect", _enable_wal)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
