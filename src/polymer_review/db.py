from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from polymer_review.config import get_settings


class Base(DeclarativeBase):
    pass


settings = get_settings()
connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from polymer_review import models

    models.Base.metadata.create_all(bind=engine)
    _run_lightweight_migrations()


def _run_lightweight_migrations() -> None:
    inspector = inspect(engine)
    if "papers" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("papers")}
        with engine.begin() as connection:
            if "local_pdf_path" not in columns:
                connection.execute(text("ALTER TABLE papers ADD COLUMN local_pdf_path TEXT"))
            if "full_text_status" not in columns:
                connection.execute(text("ALTER TABLE papers ADD COLUMN full_text_status VARCHAR(50) DEFAULT 'not_available'"))
