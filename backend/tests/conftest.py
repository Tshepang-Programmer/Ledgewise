# backend/tests/conftest.py
from collections.abc import Iterator
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.db import Base, get_db
from app.dependencies import get_today
from app.main import app
from app.models.category import Category  # noqa: F401
from app.models.payment_plan import PaymentPlan, PlanPayment  # noqa: F401
from app.models.transaction import Transaction  # noqa: F401
from app.models.user import User  # noqa: F401  (registers the table on Base)


@pytest.fixture
def today(client: TestClient) -> date:
    fixed = date(2026, 12, 15)
    app.dependency_overrides[get_today] = lambda: fixed
    return fixed


if settings.test_database_url is None:
    raise RuntimeError("TEST_DATABASE_URL is not set in .env")
if settings.test_database_url == settings.database_url:
    raise RuntimeError("TEST_DATABASE_URL must not point at the dev database")

test_engine = create_engine(settings.test_database_url)
TestSession = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)


@pytest.fixture(scope="session", autouse=True)
def create_tables() -> Iterator[None]:
    Base.metadata.create_all(test_engine)
    yield
    Base.metadata.drop_all(test_engine)


@pytest.fixture(autouse=True)
def clean_tables() -> Iterator[None]:
    yield
    with test_engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())


@pytest.fixture
def client() -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        with TestSession() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def db_session() -> Iterator[Session]:
    with TestSession() as session:
        yield session
