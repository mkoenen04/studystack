# *** NEW ***
# Shared test setup: every test gets a fresh, empty in-memory SQLite database,
# so tests never touch the real Postgres database (local or Cloud SQL).
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

TEST_DATABASE_URL = "sqlite://"  # in-memory, thrown away after each test


@pytest.fixture()
def client():
    # StaticPool keeps one connection open so every request sees the same in-memory database
    engine = create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    # Swap the real database for the test one in every endpoint
    app.dependency_overrides[get_db] = override_get_db
    # Not using "with TestClient(...)" on purpose: that would run the startup code,
    # which tries to connect to the real Postgres database
    yield TestClient(app)
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def auth_headers(client):
    # Registers and logs in a test user, then returns the header that authenticated requests need
    client.post("/auth/register", json={"email": "test@example.com", "password": "password123"})
    response = client.post("/auth/login", json={"email": "test@example.com", "password": "password123"})
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}