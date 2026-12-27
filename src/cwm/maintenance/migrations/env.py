"""Run online upgrades on the connection owned by the maintenance queue."""

from alembic import context

from cwm.maintenance.models import Base

connection = context.config.attributes["connection"]
context.configure(connection=connection, transactional_ddl=True, target_metadata=Base.metadata)
with context.begin_transaction():
    context.run_migrations()
