
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db
from app.models import Parlour, User, Complaint
from app.security import hash_password
import mock_desk_ai

from datetime import date
import json


@pytest.fixture
def test_db():
    # Create a separate in-memory SQLite database.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()

    # Create two parlours.
    parlour1 = Parlour(id=1, name="Amul Parlour One", city="Bokaro")
    parlour2 = Parlour(id=2, name="Amul Parlour Two", city="Ranchi")

    db.add_all([parlour1, parlour2])
    db.flush()

    # Create test users.
    password = hash_password("TestPassword123")

    customer = User(
        id=1,
        full_name="Test Customer",
        email="customer@test.com",
        role="customer",
        parlour_id=None,
        hashed_password=password,
    )

    manager1 = User(
        id=2,
        full_name="Manager One",
        email="manager1@test.com",
        role="parlour_manager",
        parlour_id=1,
        hashed_password=password,
    )

    manager2 = User(
        id=3,
        full_name="Manager Two",
        email="manager2@test.com",
        role="parlour_manager",
        parlour_id=2,
        hashed_password=password,
    )

    admin = User(
        id=4,
        full_name="Test Admin",
        email="admin@test.com",
        role="admin",
        parlour_id=None,
        hashed_password=password,
    )

    db.add_all([customer, manager1, manager2, admin])
    db.flush()

    # Create sample complaints with stored embeddings.
    for complaint_id, parlour_id, text_value in [
        (1, 1, "The ice cream quality was very poor."),
        (2, 1, "The order was delayed at the counter."),
        (3, 2, "I was charged twice for my order."),
    ]:
        embedding = mock_desk_ai.mock_embed(text_value)

        complaint = Complaint(
            id=complaint_id,
            customer_id=1,
            parlour_id=parlour_id,
            text=text_value,
            true_category=None,
            true_priority=None,
            created_on=date.today(),
            category="quality",
            priority="P2",
            sentiment="negative",
            summary=text_value,
            needs_review=False,
            embedding=json.dumps(embedding),
        )

        db.add(complaint)

    db.commit()

    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def client(test_db):
    # Override the application's database dependency.
    def override_get_db():
        try:
            yield test_db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture
def login(client):
    # Return a function that logs in a test user.
    def do_login(email):
        response = client.post(
            "/auth/login",
            data={
                "username": email,
                "password": "TestPassword123",
            },
        )

        assert response.status_code == 200
        token = response.json()["access_token"]

        return {
            "Authorization": f"Bearer {token}"
        }

    return do_login
