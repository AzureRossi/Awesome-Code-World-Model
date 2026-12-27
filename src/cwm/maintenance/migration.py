"""Apply packaged Alembic revisions on the queue's SQLite connection."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.util import CommandError
from sqlalchemy import Connection

from cwm.errors import CwmError


def migrate(connection: Connection):
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).with_name("migrations")))
    config.attributes["connection"] = connection
    try:
        with connection.begin():
            # sqlite3's legacy transaction mode otherwise auto-commits DDL.
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            command.upgrade(config, "head")
    except CommandError as exc:
        raise CwmError("Cannot upgrade maintenance checkpoint") from exc
