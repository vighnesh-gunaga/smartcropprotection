import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context

# Add backend directory to sys.path so app modules can be resolved
backend_path = Path(__file__).resolve().parent.parent
if str(backend_path) not in sys.path:
    sys.path.insert(0, str(backend_path))

# Re-use existing SQLAlchemy engine, Base, and model registrations
from app.db.database import Base, engine
import app.models  # noqa: F401 - registers Zone, Device, Detection, Alert with Base.metadata

# Alembic Config object
config = context.config

# Interpret config file for Python logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Target metadata for autogenerate migrations
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.
    Emits raw SQL scripts without establishing a direct DBAPI connection.
    """
    url = engine.url.render_as_string(hide_password=False)
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def _do_run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode.
    Re-uses the existing application engine or a custom connection provided in config.
    """
    connectable = config.attributes.get("connection", None)

    if connectable is not None:
        if hasattr(connectable, "connect"):
            with connectable.connect() as connection:
                _do_run_migrations(connection)
        else:
            _do_run_migrations(connectable)
    else:
        with engine.connect() as connection:
            _do_run_migrations(connection)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
