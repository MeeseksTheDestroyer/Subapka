from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from db import get_db
from main import app


def test_health(client):
    assert client.get("/health").json() == {"status": "up"}


def test_health_down(client):
    app.dependency_overrides[get_db] = lambda: Session(create_engine("sqlite:////brak/brak.db"))
    assert client.get("/health").status_code == 503
