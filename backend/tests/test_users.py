import pytest

from tests.conftest import USER_DATA

OTHER = {"name": "ola", "email": "ola@example.com", "password": "innehaslo1"}


def assert_validation_error(resp, field):
    assert resp.status_code == 422
    assert any(err["loc"][-1] == field for err in resp.json()["detail"])


def test_list_users(client, user):
    resp = client.get("/users")
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert [u["email"] for u in items] == [USER_DATA["email"]]
    assert "password" not in items[0]


def test_get_user(client, user):
    resp = client.get(f"/users/{user['id']}")
    assert resp.status_code == 200
    body = resp.json()["items"]
    assert body["id"] == user["id"]
    assert body["name"] == "ala"
    assert body["email"] == "ala@example.com"
    assert "created_at" in body
    assert "password" not in body


def test_get_user_not_found(client):
    resp = client.get("/users/999")
    assert resp.status_code == 404
    assert resp.json() == {"detail": "Nie ma takiego uzytkownika"}


def test_create_user(client):
    resp = client.post("/users", json=USER_DATA)
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert isinstance(body["id"], int)
    assert client.get(f"/users/{body['id']}").json()["items"]["email"] == USER_DATA["email"]


def test_create_user_duplicate_email(client, user):
    resp = client.post("/users", json={**OTHER, "email": USER_DATA["email"]})
    assert resp.status_code == 400


def test_create_user_missing_field(client):
    data = {k: v for k, v in USER_DATA.items() if k != "password"}
    assert_validation_error(client.post("/users", json=data), "password")


@pytest.mark.parametrize(
    "field, value",
    [
        ("name", ""),
        ("email", "bez-malpy.pl"),
        ("password", "krotkie"),
    ],
)
def test_create_user_invalid_field(client, field, value):
    assert_validation_error(client.post("/users", json={**USER_DATA, field: value}), field)


def test_login(client, user):
    resp = client.post("/users/login", json={"email": user["email"], "password": user["password"]})
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["user"]["id"] == user["id"]
    assert "password" not in body["user"]


def test_login_wrong_password(client, user):
    resp = client.post("/users/login", json={"email": user["email"], "password": "zlehaslo123"})
    assert resp.status_code == 401
    assert resp.json() == {"detail": "Zly email albo haslo"}


def test_replace_user(client, user):
    resp = client.put(f"/users/{user['id']}", json=OTHER)
    assert resp.status_code == 200
    body = resp.json()["items"]
    assert body["name"] == OTHER["name"]
    assert body["email"] == OTHER["email"]
    login = client.post("/users/login", json={"email": OTHER["email"], "password": OTHER["password"]})
    assert login.status_code == 200


def test_replace_user_not_found(client):
    assert client.put("/users/999", json=OTHER).status_code == 404


def test_replace_user_duplicate(client, user):
    other_id = client.post("/users", json=OTHER).json()["id"]
    resp = client.put(f"/users/{other_id}", json={**OTHER, "email": USER_DATA["email"]})
    assert resp.status_code == 400


def test_replace_user_missing_field(client, user):
    resp = client.put(f"/users/{user['id']}", json={"name": "x", "email": "x@example.com"})
    assert_validation_error(resp, "password")


def test_patch_user(client, user):
    resp = client.patch(f"/users/{user['id']}", json={"email": "nowy@example.com"})
    assert resp.status_code == 200
    body = resp.json()["items"]
    assert body["email"] == "nowy@example.com"
    assert body["name"] == USER_DATA["name"]


def test_patch_user_empty_body(client, user):
    resp = client.patch(f"/users/{user['id']}", json={})
    assert resp.status_code == 400
    assert resp.json() == {"detail": "Brak pol do aktualizacji"}


def test_patch_user_not_found(client):
    assert client.patch("/users/999", json={"name": "x"}).status_code == 404


def test_patch_user_duplicate(client, user):
    other_id = client.post("/users", json=OTHER).json()["id"]
    resp = client.patch(f"/users/{other_id}", json={"name": USER_DATA["name"]})
    assert resp.status_code == 400


def test_patch_user_invalid(client, user):
    assert_validation_error(client.patch(f"/users/{user['id']}", json={"email": "zly"}), "email")
