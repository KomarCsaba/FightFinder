"""Fresh database for end-to-end tests: `FF_DATABASE_URL=sqlite:///... python -m app.e2e_db`.

Drops and recreates every table, so it refuses anything but SQLite unless FF_E2E=1."""

import os
import sys

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

import app.database.models  # noqa: F401
from app import seed
from app.core.config import get_settings
from app.database.base import Base


def main() -> None:
    url = get_settings().database_url
    if not url.startswith("sqlite") and os.environ.get("FF_E2E") != "1":
        sys.exit("Refusing to reset a non-SQLite database without FF_E2E=1")
    engine = create_engine(url)
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _fk(conn, _):
            conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        seed.run(db)
    print(f"E2E database ready: {url.split('@')[-1]}")


if __name__ == "__main__":
    main()
