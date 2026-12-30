from alembic import context

from app.config import Settings
from app.database import create_db
from app.models import Base

url = context.config.attributes.get("database_url") or Settings().database_url

if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_db(url)
    with engine.connect() as connection:
        # SQLite batch migrations rebuild parent tables. With foreign keys enabled,
        # dropping the old table would cascade into all dependent citations.
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        connection.commit()
        try:
            with connection.begin():
                connection.exec_driver_sql("BEGIN IMMEDIATE")
                context.configure(
                    connection=connection, target_metadata=Base.metadata, render_as_batch=True
                )
                with context.begin_transaction():
                    context.run_migrations()
                if connection.exec_driver_sql("PRAGMA foreign_key_check").first():
                    raise RuntimeError("Migration would leave dangling foreign keys")
        finally:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
    engine.dispose()
