"""Create the queue or adopt a checkpoint from before Alembic."""

import sqlalchemy as sa
from alembic import op

from cwm.errors import CwmError

revision = "0001_queue"
down_revision = None


def upgrade():
    connection = op.get_bind()
    legacy = connection.exec_driver_sql("PRAGMA user_version").scalar_one()
    if legacy not in (0, 1, 2):
        raise CwmError("Unsupported newer checkpoint version")

    inspector = sa.inspect(connection)
    tables = inspector.get_table_names()
    if legacy and not {"state", "work"}.issubset(tables):
        raise CwmError("Incomplete maintenance checkpoint")
    if "state" not in tables:
        op.create_table(
            "state",
            sa.Column("key", sa.Text, primary_key=True),
            sa.Column("value", sa.Text, nullable=False),
        )
    if "work" not in tables:
        op.create_table(
            "work",
            sa.Column("id", sa.Text, primary_key=True),
            sa.Column("fingerprint", sa.Text, nullable=False),
            sa.Column("source", sa.Text, nullable=False),
            sa.Column("stage", sa.Text, nullable=False),
            sa.Column("reason", sa.Text, nullable=False, server_default=""),
            sa.Column("received", sa.Text, nullable=False),
            sa.Column("result", sa.Text),
            sa.Column("pr", sa.Text),
            sa.Column("resume_stage", sa.Text),
        )
    elif legacy == 0:
        if "resume_stage" not in {column["name"] for column in inspector.get_columns("work")}:
            op.add_column("work", sa.Column("resume_stage", sa.Text))
        op.execute("""UPDATE work SET resume_stage=reason, reason='Interrupted or failed'
                      WHERE stage IN ('waiting','retry') AND reason IN ('initial','research')""")
        op.execute("""UPDATE work SET stage='deferred' WHERE stage='research'
                      AND reason='uncertain' AND json_extract(source,'$.paper') IS NULL""")


def downgrade():
    raise NotImplementedError("Restore the original checkpoint to undo adoption")
