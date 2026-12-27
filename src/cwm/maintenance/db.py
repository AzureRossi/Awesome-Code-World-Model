"""One caller-owned SQLAlchemy session per locked maintenance run or read-only inspection."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import URL, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from cwm.maintenance.migration import migrate


@contextmanager
def connect(path: Path | str, *, readonly: bool = False) -> Iterator[Session]:
    if readonly:
        url = URL.create(
            "sqlite", database=Path(path).resolve().as_uri(), query={"mode": "ro", "uri": "true"}
        )
    else:
        url = URL.create("sqlite", database=str(path))
    engine = create_engine(url, poolclass=NullPool, connect_args={"timeout": 10})
    with engine.connect() as connection:
        if not readonly:
            migrate(connection)
        # Workers never receive this session. Keep queued rows loaded across per-batch commits.
        with Session(connection, expire_on_commit=False) as session:
            yield session


@contextmanager
def checkpoint(session: Session):
    """Commit the current unit of work, including any transaction autobegun by a lookup."""
    try:
        yield
        session.commit()
    except BaseException:
        session.rollback()
        raise
