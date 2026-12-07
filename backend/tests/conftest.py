import os

for key, value in {
    "DB_USER": "test",
    "DB_PASSWORD": "test",
    "DB_HOST": "localhost",
    "DB_NAME": "test",
}.items():
    os.environ.setdefault(key, value)

import fakeredis
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from cache import get_redis
from db import get_db
from main import app
from models import Base, SubscriptionType

DEFAULT_TYPES = [
    ("weekly", "co tydzien"),
    ("monthly", "co miesiac"),
    ("yearly", "co rok"),
]


@pytest.fixture
def engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _record):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def session_factory(engine):
    factory = sessionmaker(bind=engine)
    with factory() as session:
        session.add_all(SubscriptionType(name=n, label=l) for n, l in DEFAULT_TYPES)
        session.commit()
    return factory


@pytest.fixture
def redis_client():
    return fakeredis.FakeRedis(server=fakeredis.FakeServer(), decode_responses=True)


@pytest.fixture
def client(session_factory, redis_client):
    def _get_test_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _get_test_db
    app.dependency_overrides[get_redis] = lambda: redis_client
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


USER_DATA = {"name": "ala", "email": "ala@example.com", "password": "tajnehaslo"}


@pytest.fixture
def user(client):
    resp = client.post("/users", json=USER_DATA)
    assert resp.status_code == 200, resp.text
    return {**USER_DATA, "id": resp.json()["id"]}


@pytest.fixture
def sub_payload(user):
    return {
        "name": "Netflix",
        "price": 43.00,
        "currency": "PLN",
        "type": "monthly",
        "renewal_date": "2026-12-01",
        "user_id": user["id"],
    }


@pytest.fixture
def sub(client, sub_payload):
    resp = client.post("/subscriptions", json=sub_payload)
    assert resp.status_code == 200, resp.text
    return resp.json()["id"]
