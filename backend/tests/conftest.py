"""Refuse integration runs against application data or live communications."""

import pytest
from lubriflow.config import settings
from sqlalchemy.engine import make_url


def pytest_configure(config):
    cfg = settings()
    url = make_url(cfg.database_url)
    if (
        cfg.environment != "test"
        or url.database != "lubriflow_test"
        or url.drivername != "postgresql+psycopg"
        or cfg.messaging_live
        or cfg.quote_mail_monitor
        or set(url.query) - {"host", "port", "sslmode"}
    ):
        raise pytest.UsageError(
            "Use scripts/check.sh or set ENVIRONMENT=test with a dedicated lubriflow_test "
            "database and disable live messaging and mailbox polling."
        )
