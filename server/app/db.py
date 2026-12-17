from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    pass


def make_sessionmaker(db_url: str) -> sessionmaker:
    if db_url in ("sqlite://", "sqlite:///:memory:"):
        engine = create_engine(
            db_url, connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
    else:
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
    if engine.dialect.name == "sqlite":
        file_db = db_url not in ("sqlite://", "sqlite:///:memory:")

        @event.listens_for(engine, "connect")
        def _pragmas(dbapi_conn, _):
            cur = dbapi_conn.cursor()
            if file_db:
                cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

    return sessionmaker(engine, expire_on_commit=False)


def get_db(request: Request) -> Iterator[Session]:
    with request.app.state.SessionLocal() as session:
        yield session
