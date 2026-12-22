"""Pytest fixtures for CareerLens AI backend tests."""

from collections.abc import Generator

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.core.rate_limit import ai_rate_limiter, auth_rate_limiter
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
import app.models  # noqa: F401


@pytest.fixture()
def test_settings() -> Settings:
    """Isolated settings for test execution."""
    return Settings(
        app_name="CareerLens AI API",
        app_version="0.2.0",
        environment="test",
        debug=False,
        log_level="INFO",
        cors_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        database_url="sqlite:///:memory:",
        jwt_secret_key="test-jwt-secret-key-with-at-least-thirty-two-bytes!",
        access_token_expire_minutes=15,
        refresh_token_expire_days=7,
        auth_rate_limit_per_minute=20,
        ai_rate_limit_per_hour=30,
        rate_limit_enabled=True,
    )


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """In-memory SQLite session with foreign-key cascade enforcement."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(test_settings: Settings, db_session: Session) -> Generator[TestClient, None, None]:
    """HTTPX-backed FastAPI TestClient wired to an isolated test database."""
    auth_rate_limiter.reset()
    ai_rate_limiter.reset()
    app = create_app(test_settings)

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    auth_rate_limiter.reset()
    ai_rate_limiter.reset()
