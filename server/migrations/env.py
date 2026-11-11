import os

from alembic import context
from sqlalchemy import create_engine

from app import models  # noqa: F401  (register tables)
from app.db import Base

config = context.config
target_metadata = Base.metadata
URL = os.environ.get("OGK_DB_URL", "sqlite:///./ogk.db")


def run_migrations_offline() -> None:
    context.configure(url=URL, target_metadata=target_metadata, literal_binds=True,
                      render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(URL)
    with engine.connect() as conn:
        context.configure(connection=conn, target_metadata=target_metadata,
                          render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
