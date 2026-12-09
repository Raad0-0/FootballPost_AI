"""SQLAlchemy engine, session, and Base setup for SQLite."""

from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.core.config import settings

# ---------------------------------------------------------------------------
# Engine & session factory
# ---------------------------------------------------------------------------

db_url = settings.DATABASE_URL
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)

connect_args = {}
if "sqlite" in db_url:
    connect_args["check_same_thread"] = False

engine = create_engine(
    db_url,
    connect_args=connect_args,
    pool_pre_ping=True,
)

SessionLocal: sessionmaker[Session] = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()

# ---------------------------------------------------------------------------
# FastAPI dependency
# ---------------------------------------------------------------------------


def get_db() -> Generator[Session, None, None]:
    """Yield a database session and ensure it is closed after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Initialization helper
# ---------------------------------------------------------------------------


def init_db() -> None:
    """Create all tables that don't already exist.

    Models are imported here so that ``Base.metadata`` knows about every
    table before ``create_all`` is called.
    """
    import app.db.models  # noqa: F401 — register all models with Base.metadata

    Base.metadata.create_all(bind=engine)
    # Lightweight schema migration for sqlite columns added in updates
    with engine.connect() as conn:
        for stmt in [
            "ALTER TABLE club_workspaces ADD COLUMN last_deep_scout_at DATETIME",
            "ALTER TABLE club_workspaces ADD COLUMN football_api_key VARCHAR(255)",
            "ALTER TABLE club_workspaces ADD COLUMN football_provider VARCHAR(50) DEFAULT 'auto'",
            "ALTER TABLE users ADD COLUMN sportapi_key VARCHAR(255)",
            "ALTER TABLE users ADD COLUMN football_data_key VARCHAR(255)",
            "ALTER TABLE users ADD COLUMN api_sports_key VARCHAR(255)",
            "ALTER TABLE users ADD COLUMN gemini_api_key VARCHAR(255)",
            "ALTER TABLE tracked_teams ADD COLUMN fd_team_id VARCHAR(100)",
            "ALTER TABLE tracked_teams ADD COLUMN sportapi_team_id VARCHAR(100)",
            "ALTER TABLE matches ADD COLUMN minute INTEGER",
            "ALTER TABLE matches ADD COLUMN league_name VARCHAR(100)",
            "ALTER TABLE matches ADD COLUMN venue VARCHAR(150)",
        ]:

            try:
                conn.execute(text(stmt))
                conn.commit()
            except Exception:
                pass
