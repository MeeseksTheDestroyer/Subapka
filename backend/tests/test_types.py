import pytest


def test_list(client):
    assert client.get("/types").json()["items"][0]["name"] == "monthly"


def test_get(client):
    assert client.get("/types/monthly").json()["items"]["label"] == "co miesiac"


def test_create(client):
    assert client.post("/types", json={"name": "daily", "label": "co dzien"}).status_code == 200


def test_put(client):
    assert client.put("/types/monthly", json={"label": "x"}).json()["items"]["label"] == "x"


def test_patch(client):
    assert client.patch("/types/monthly", json={"label": "x"}).json()["items"]["label"] == "x"


@pytest.mark.parametrize("method, path, body, status", [
    ("get", "/types/daily", None, 404),
    ("post", "/types", {"name": "monthly", "label": "x"}, 400),
    ("post", "/types", {}, 422),
    ("put", "/types/daily", {"label": "x"}, 404),
    ("put", "/types/monthly", {}, 422),
    ("patch", "/types/monthly", {}, 400),
    ("patch", "/types/daily", {"label": "x"}, 404),
    ("patch", "/types/monthly", {"label": ""}, 422),
])

def test_errors(client, method, path, body, status):
    assert client.request(method, path, json=body).status_code == status
