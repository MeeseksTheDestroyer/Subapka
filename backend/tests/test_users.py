import pytest

from tests.conftest import USER_DATA

OLA = {"name": "ola", "email": "ola@example.com", "password": "haslo1234"}


def test_list(client, user):
    assert client.get("/users").json()["items"][0]["id"] == user["id"]


def test_get(client, user):
    assert client.get(f"/users/{user['id']}").json()["items"]["name"] == "ala"


def test_create(client):
    assert client.post("/users", json=USER_DATA).json()["ok"] is True


def test_login(client, user):
    assert client.post("/users/login", json=USER_DATA).status_code == 200


def test_put(client, user):
    assert client.put(f"/users/{user['id']}", json=OLA).json()["items"]["name"] == "ola"


def test_patch(client, user):
    assert client.patch(f"/users/{user['id']}", json={"name": "ola"}).json()["items"]["name"] == "ola"


@pytest.mark.parametrize("method, path, body, status", [
    ("get", "/users/999", None, 404),
    ("post", "/users", USER_DATA, 400),
    ("post", "/users", {}, 422),
    ("post", "/users/login", {**USER_DATA, "password": "zlehaslo"}, 401),
    ("put", "/users/{id}", OLA, 400),
    ("put", "/users/999", OLA, 404),
    ("put", "/users/{id}", {}, 422),
    ("patch", "/users/{id}", {}, 400),
    ("patch", "/users/999", {"name": "x"}, 404),
    ("patch", "/users/{id}", {"email": "zly"}, 422),
])

def test_errors(client, user, method, path, body, status):
    client.post("/users", json=OLA)
    assert client.request(method, path.format(id=user["id"]), json=body).status_code == status
