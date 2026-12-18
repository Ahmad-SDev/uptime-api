import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from uptime_api.api import create_app
from uptime_api.db import make_engine, migrate


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        pytest.skip("DATABASE_URL is not set; these tests need PostgreSQL")
    engine = make_engine(database_url)
    migrate(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def clean_engine(engine: Engine) -> Engine:
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE check_results, targets RESTART IDENTITY CASCADE"))
    return engine


@pytest.fixture
def client(clean_engine: Engine) -> Iterator[TestClient]:
    with TestClient(create_app(clean_engine)) as client:
        yield client
