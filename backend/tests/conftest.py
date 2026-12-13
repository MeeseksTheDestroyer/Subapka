import os

for key in ["DB_USER", "DB_PASSWORD", "DB_HOST", "DB_NAME"]:
    os.environ.setdefault(key, "test")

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

USER_DATA = {"name": "ala", "email": "ala@example.com", "password": "tajnehaslo"}


@pytest.fixture
def redis_client():
    return fakeredis.FakeRedis(server=fakeredis.FakeServer(), decode_responses=True)


@pytest.fixture(autouse=True)
def sent_tasks(monkeypatch):
    tasks = []
    monkeypatch.setattr("subs.send_task", tasks.append)
    return tasks


@pytest.fixture
def client(redis_client):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as s:
        s.add(SubscriptionType(name="monthly", label="co miesiac"))
        s.commit()

    def get_test_db():
        with Session() as s:
            yield s

    app.dependency_overrides[get_db] = get_test_db
    app.dependency_overrides[get_redis] = lambda: redis_client
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def user(client):
    return {**USER_DATA, "id": client.post("/users", json=USER_DATA).json()["id"]}


@pytest.fixture
def sub_payload(user):
    return {"name": "Netflix", "price": 43, "currency": "PLN", "type": "monthly", "renewal_date": "2026-12-01", "user_id": user["id"]}


@pytest.fixture
def sub(client, sub_payload):
    return client.post("/subscriptions", json=sub_payload).json()["id"]
