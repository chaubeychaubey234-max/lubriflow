"""Exercise the schema installed by Alembic, never ORM create_all."""

import os

import pytest
from sqlalchemy import inspect, select

from lubriflow.db import engine
from lubriflow.models import Base


@pytest.mark.skipif(
    "lubriflow_test" not in os.getenv("DATABASE_URL", ""),
    reason="Dedicated migrated PostgreSQL test database required",
)
def test_every_mapped_table_can_be_queried_after_migrations():
    with engine.connect() as connection:
        inspector = inspect(connection)
        for table in Base.metadata.sorted_tables:
            actual = {column["name"] for column in inspector.get_columns(table.name)}
            expected = set(table.columns.keys())
            assert expected <= actual, f"{table.name}: missing columns {expected - actual}"
            connection.execute(select(table).limit(0))
