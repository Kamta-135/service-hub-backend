"""
Database setup.

Local dev: uses a SQLite file (service_hub.db) — zero config.
Production (Turso): set DATABASE_URL in .env to your Turso connection string
and install sqlalchemy-libsql + libsql-client (see requirements.txt).

Example Turso URL (via sqlalchemy-libsql dialect):
    DATABASE_URL=sqlite+libsql://<db-name>-<org>.turso.io/?authToken=<token>
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./service_hub.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


async def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
