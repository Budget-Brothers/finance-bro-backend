from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.db.base import Base

url = get_settings().database_url
# hosted postgres usually gives "postgres://..." urls, sqlalchemy needs the driver in there
url = url.replace("postgres://", "postgresql+psycopg://", 1).replace("postgresql://", "postgresql+psycopg://", 1)

# https://docs.sqlalchemy.org/en/20/dialects/sqlite.html
# https://docs.sqlalchemy.org/en/20/dialects/postgresql.html
if url.startswith("sqlite"):
    engine = create_engine(url, connect_args={"check_same_thread": False})

    # sqlite ignores foreign keys (so ON DELETE CASCADE does nothing) unless you turn them on per connection
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(conn, _record):
        conn.execute("PRAGMA foreign_keys=ON")
else:
    # free postgres hosts drop idle connections, pre_ping checks before using one
    engine = create_engine(url, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables():
    from app import models  # noqa: F401  importing registers the tables
    Base.metadata.create_all(engine)
