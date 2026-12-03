import pytest


def test_list(client, sub, user):
    resp = client.get("/subscriptions", params={"user_id": user["id"], "status": "active"})
    assert [s["id"] for s in resp.json()["items"]] == [sub]


def test_get(client, sub):
    assert client.get(f"/subscriptions/{sub}").json()["items"]["name"] == "Netflix"


def test_create(client, sub_payload):
    assert client.post("/subscriptions", json=sub_payload).json()["ok"] is True


def test_put(client, sub, sub_payload):
    resp = client.put(f"/subscriptions/{sub}", json={**sub_payload, "status": "cancelled"})
    assert resp.json()["items"]["status"] == "cancelled"


def test_patch(client, sub):
    assert client.patch(f"/subscriptions/{sub}", json={"price": 10}).json()["items"]["price"] == 10


def test_delete(client, sub):
    assert client.delete(f"/subscriptions/{sub}").status_code == 200
    assert client.get(f"/subscriptions/{sub}").status_code == 404


@pytest.mark.parametrize("method, path, body, status", [
    ("get", "/subscriptions?status=paused", None, 422),
    ("get", "/subscriptions/999", None, 404),
    ("post", "/subscriptions", {"type": "daily"}, 400),
    ("post", "/subscriptions", {"price": 0}, 422),
    ("put", "/subscriptions/{id}", {"type": "daily", "status": "active"}, 400),
    ("put", "/subscriptions/999", {"status": "active"}, 404),
    ("put", "/subscriptions/{id}", {}, 422),
    ("patch", "/subscriptions/{id}", None, 400),
    ("patch", "/subscriptions/999", {"name": "x"}, 404),
    ("patch", "/subscriptions/{id}", {"price": 0}, 422),
    ("delete", "/subscriptions/999", None, 404),
])

def test_errors(client, sub, sub_payload, method, path, body, status):
    if body is not None and method != "patch":
        body = {**sub_payload, **body}
    if body is None and method == "patch":
        body = {}
    assert client.request(method, path.format(id=sub), json=body).status_code == status
