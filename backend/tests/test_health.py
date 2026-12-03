from sqlalchemy.exc import OperationalError

from db import get_db
from main import app


def test_health_up(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "up"}


def test_health_down_when_db_fails(client):
    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise OperationalError("SELECT 1", {}, Exception("baza nie dziala"))

    app.dependency_overrides[get_db] = lambda: BrokenSession()
    resp = client.get("/health")
    assert resp.status_code == 503
    assert resp.json() == {"status": "down"}
