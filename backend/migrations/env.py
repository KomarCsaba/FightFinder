from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

import app.database.models  # noqa: F401
from app.core.config import get_settings
from app.database.base import Base

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata
URL = get_settings().database_url


def include_object(obj, name, type_, reflected, compare_to):
    # Tables that exist in the database but were never part of this app (e.g. the
    # PostGIS image's TIGER geocoder and topology tables) are not ours to manage.
    if type_ == "table" and reflected and compare_to is None:
        return False
    # Hand-written PostgreSQL-only indexes (pg_trgm) are not in the ORM metadata.
    return not (type_ == "index" and name and name.endswith("_trgm"))


def run_offline() -> None:
    context.configure(
        url=URL,
        target_metadata=target_metadata,
        literal_binds=True,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_online() -> None:
    engine = create_engine(URL)
    with engine.connect() as conn:
        context.configure(
            connection=conn,
            target_metadata=target_metadata,
            compare_type=True,
            include_object=include_object,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_offline()
else:
    run_online()
