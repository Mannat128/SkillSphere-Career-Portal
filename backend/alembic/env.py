
import sys
import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config, Text
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy import pool

from alembic import context

# Ensure app is discoverable in PYTHONPATH
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import settings
from app.database.tls import database_engine_options
from app.models import Base

config = context.config

# Set sqlalchemy.url from our settings dynamically
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def compare_type(
    context,
    inspected_column,
    metadata_column,
    inspected_type,
    metadata_type,
):
    """
    Treat MySQL MEDIUMTEXT and ORM Text(100000) as equivalent
    only for resume_ocr_results.raw_text.

    All other type comparisons use Alembic's default behavior.
    """

    if (
        inspected_column.name == "raw_text"
        and inspected_column.table.name == "resume_ocr_results"
        and isinstance(inspected_type, MEDIUMTEXT)
        and isinstance(metadata_type, Text)
        and metadata_type.length == 100000
    ):
        return False

    return None


def run_migrations_offline() -> None:
    """Run migrations in offline mode."""

    url = config.get_main_option("sqlalchemy.url")

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=compare_type,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in online mode."""

    configuration = config.get_section(config.config_ini_section)

    if configuration is None:
        configuration = {}

    configuration["sqlalchemy.url"] = settings.DATABASE_URL

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        **database_engine_options(settings.DATABASE_SSL_CA),
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=compare_type,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
