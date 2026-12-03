import pytest


def assert_validation_error(resp, field):
    assert resp.status_code == 422
    assert any(err["loc"][-1] == field for err in resp.json()["detail"])


def make_sub(client, payload, **changes):
    resp = client.post("/subscriptions", json={**payload, **changes})
    assert resp.status_code == 200, resp.text
    return resp.json()["id"]


def test_list_subs_sorted_by_renewal_date_then_id(client, sub_payload):
    late = make_sub(client, sub_payload, renewal_date="2027-01-01")
    early = make_sub(client, sub_payload, renewal_date="2026-11-01")
    same_day = make_sub(client, sub_payload, renewal_date="2026-11-01")
    ids = [s["id"] for s in client.get("/subscriptions").json()["items"]]
    assert ids == [early, same_day, late]


def test_list_subs_filter_by_user(client, sub_payload):
    mine = make_sub(client, sub_payload)
    other_user = client.post(
        "/users", json={"name": "ola", "email": "ola@example.com", "password": "haslo1234"}
    ).json()["id"]
    make_sub(client, sub_payload, user_id=other_user)

    resp = client.get("/subscriptions", params={"user_id": sub_payload["user_id"]})
    assert resp.status_code == 200
    assert [s["id"] for s in resp.json()["items"]] == [mine]


def test_list_subs_filter_by_status(client, sub_payload):
    make_sub(client, sub_payload)
    cancelled = make_sub(client, sub_payload, status="cancelled")
    resp = client.get("/subscriptions", params={"status": "cancelled"})
    assert [s["id"] for s in resp.json()["items"]] == [cancelled]


def test_list_subs_invalid_status_filter(client):
    assert_validation_error(client.get("/subscriptions", params={"status": "paused"}), "status")


def test_get_sub(client, sub, sub_payload):
    resp = client.get(f"/subscriptions/{sub}")
    assert resp.status_code == 200
    body = resp.json()["items"]
    assert body["id"] == sub
    assert body["name"] == "Netflix"
    assert body["price"] == 43.0
    assert body["currency"] == "PLN"
    assert body["type"] == "monthly"
    assert body["renewal_date"] == "2026-12-01"
    assert body["user_id"] == sub_payload["user_id"]
    assert body["status"] == "active"
    assert "created_at" in body


def test_get_sub_not_found(client):
    resp = client.get("/subscriptions/999")
    assert resp.status_code == 404
    assert resp.json() == {"detail": "Nie ma takiej subskrypcji"}


def test_create_sub_default_status_active(client, sub_payload):
    resp = client.post("/subscriptions", json=sub_payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert client.get(f"/subscriptions/{body['id']}").json()["items"]["status"] == "active"


def test_create_sub_unknown_type(client, sub_payload):
    resp = client.post("/subscriptions", json={**sub_payload, "type": "daily"})
    assert resp.status_code == 400


def test_create_sub_unknown_user(client, sub_payload):
    resp = client.post("/subscriptions", json={**sub_payload, "user_id": 999})
    assert resp.status_code == 400


def test_create_sub_missing_field(client, sub_payload):
    data = {k: v for k, v in sub_payload.items() if k != "price"}
    assert_validation_error(client.post("/subscriptions", json=data), "price")


@pytest.mark.parametrize(
    "field, value",
    [
        ("price", 0),
        ("currency", "PL"),
        ("renewal_date", "01-12-2026"),
        ("status", "paused"),
    ],
)
def test_create_sub_invalid_field(client, sub_payload, field, value):
    assert_validation_error(client.post("/subscriptions", json={**sub_payload, field: value}), field)


def test_replace_sub(client, sub, sub_payload):
    new = {**sub_payload, "name": "Spotify", "price": 23.99, "renewal_date": "2026-12-05", "status": "cancelled"}
    resp = client.put(f"/subscriptions/{sub}", json=new)
    assert resp.status_code == 200
    body = resp.json()["items"]
    assert body["id"] == sub
    assert body["name"] == "Spotify"
    assert body["price"] == 23.99
    assert body["renewal_date"] == "2026-12-05"
    assert body["status"] == "cancelled"


def test_replace_sub_requires_status(client, sub, sub_payload):
    assert_validation_error(client.put(f"/subscriptions/{sub}", json=sub_payload), "status")


def test_replace_sub_not_found(client, sub_payload):
    resp = client.put("/subscriptions/999", json={**sub_payload, "status": "active"})
    assert resp.status_code == 404


def test_replace_sub_unknown_type(client, sub, sub_payload):
    resp = client.put(f"/subscriptions/{sub}", json={**sub_payload, "status": "active", "type": "daily"})
    assert resp.status_code == 400


def test_patch_sub_status(client, sub):
    resp = client.patch(f"/subscriptions/{sub}", json={"status": "cancelled"})
    assert resp.status_code == 200
    body = resp.json()["items"]
    assert body["status"] == "cancelled"
    assert body["name"] == "Netflix"
    assert client.get(f"/subscriptions/{sub}").json()["items"]["status"] == "cancelled"


def test_patch_sub_empty_body(client, sub):
    resp = client.patch(f"/subscriptions/{sub}", json={})
    assert resp.status_code == 400


def test_patch_sub_not_found(client):
    assert client.patch("/subscriptions/999", json={"name": "x"}).status_code == 404


def test_patch_sub_invalid(client, sub):
    assert_validation_error(client.patch(f"/subscriptions/{sub}", json={"price": 0}), "price")


def test_delete_sub(client, sub):
    resp = client.delete(f"/subscriptions/{sub}")
    assert resp.status_code == 200
    assert client.get(f"/subscriptions/{sub}").status_code == 404


def test_delete_sub_not_found(client):
    assert client.delete("/subscriptions/999").status_code == 404
