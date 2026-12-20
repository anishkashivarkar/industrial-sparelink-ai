import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Database configuration

DATABASE_URL = os.getenv("DATABASE_URL")

# Local development fallback
if not DATABASE_URL:

    DB_PATH = Path(__file__).resolve().parent.parent / "sparelink.db"

    DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"


# Supabase PostgreSQL compatibility
if DATABASE_URL.startswith("postgres://"):

    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)

elif DATABASE_URL.startswith("postgresql://"):

    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)


# Engine configuration

if DATABASE_URL.startswith("sqlite"):

    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

else:

    engine = create_engine(DATABASE_URL, pool_pre_ping=True)


# Database sessions

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


Base = declarative_base()


def get_db():

    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()
