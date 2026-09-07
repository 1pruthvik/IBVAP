"""Database configuration and session management."""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://ibvap_user:ibvap_secure_password@localhost:5432/ibvap_db")

# Fallback to SQLite in local development if postgres is unavailable
try:
    engine = create_engine(DATABASE_URL, echo=False)
except Exception:
    engine = create_engine("sqlite:///./ibvap.db", echo=False)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """Dependency for obtaining DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
