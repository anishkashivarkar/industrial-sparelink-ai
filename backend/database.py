import logging
import os

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, sessionmaker

logger = logging.getLogger("sparelink.database")


def _clean_env(value: str | None) -> str:
    if not value:
        return ""
    cleaned = value.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ("'", '"'):
        cleaned = cleaned[1:-1].strip()
    return cleaned


def is_production_env() -> bool:
    """Detect Render or explicit production deployment."""
    env_name = _clean_env(os.getenv("ENVIRONMENT")).lower()
    return bool(
        _clean_env(os.getenv("RENDER"))
        or _clean_env(os.getenv("RENDER_SERVICE_ID"))
        or env_name in ("production", "prod")
    )


def normalize_database_url(raw_url: str) -> str:
    """Ensure PostgreSQL URLs always use SQLAlchemy's psycopg 3 driver."""
    url = _clean_env(raw_url)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql+psycopg2://"):
        return url.replace("postgresql+psycopg2://", "postgresql+psycopg://", 1)
    return url


def _build_database_config() -> tuple[str, dict, str]:
    raw_url = _clean_env(os.getenv("DATABASE_URL"))
    production = is_production_env()

    if not raw_url:
        if production:
            raise RuntimeError(
                "DATABASE_URL is not set on Render/production. "
                "Refusing to fall back to SQLite. Set DATABASE_URL to your "
                "Supabase PostgreSQL connection string."
            )
        logger.warning(
            "DATABASE_URL is not set; using local SQLite database 'sparelink.db' "
            "for development only."
        )
        return "sqlite:///./sparelink.db", {"check_same_thread": False}, "sqlite"

    database_url = normalize_database_url(raw_url)

    if database_url.startswith("sqlite"):
        if production:
            raise RuntimeError(
                "SQLite is not allowed on Render/production. "
                "Set DATABASE_URL to your Supabase PostgreSQL connection string."
            )
        logger.warning("Using local SQLite database for development only.")
        return database_url, {"check_same_thread": False}, "sqlite"

    parsed = make_url(database_url)
    if parsed.get_backend_name() != "postgresql":
        raise RuntimeError(
            f"Unsupported database backend '{parsed.get_backend_name()}'. "
            "Expected PostgreSQL (Supabase)."
        )

    connect_args: dict = {"connect_timeout": 10}

    # psycopg 3 uses server-side prepared statements by default, which break
    # behind Supabase's PgBouncer Transaction Pooler (port 6543).
    if parsed.get_driver_name() == "psycopg":
        connect_args["prepare_threshold"] = None

    is_local_host = parsed.host in (None, "localhost", "127.0.0.1", "::1")
    sslmode = parsed.query.get("sslmode")
    if not sslmode and not is_local_host:
        connect_args["sslmode"] = "require"
        sslmode = "require"

    logger.info(
        "Database configured: backend=%s driver=%s host=%s port=%s database=%s sslmode=%s",
        parsed.get_backend_name(),
        parsed.get_driver_name(),
        parsed.host or "unknown",
        parsed.port or "default",
        parsed.database or "unknown",
        sslmode or "default",
    )

    return database_url, connect_args, "postgresql"


DATABASE_URL, _connect_args, DATABASE_BACKEND = _build_database_config()

# Create database engine
engine_kwargs = {
    "connect_args": _connect_args,
    "pool_pre_ping": True,
}
if DATABASE_BACKEND == "postgresql":
    engine_kwargs["pool_recycle"] = 300

engine = create_engine(DATABASE_URL, **engine_kwargs)

# Create database sessions
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for database models
Base = declarative_base()


# Database connection dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
