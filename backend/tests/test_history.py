def history(client, path):
    resp = client.get(f"{path}/history")
    assert resp.status_code == 200, resp.text
    return resp.json()["items"]


def test_client_change_creates_history_entry(client, user, sub):
    resp = client.patch(
        f"/subscriptions/{sub}",
        json={"price": 25.99},
        headers={"X-User-Id": str(user["id"])},
    )
    assert resp.status_code == 200

    entries = history(client, f"/subscriptions/{sub}")
    assert [e["action"] for e in entries] == ["create", "patch"]
    last = entries[-1]
    assert last["resource"] == "subscriptions"
    assert last["record_id"] == str(sub)
    assert last["changes"] == {"price": {"old": 43.0, "new": 25.99}}
    assert last["changed_by"] == user["id"]
    assert last["changed_by_name"] == user["name"]
    assert last["changed_at"].endswith("Z")


def test_history_create_entry(client, sub, sub_payload):
    entry = history(client, f"/subscriptions/{sub}")[0]
    assert entry["action"] == "create"
    assert entry["changes"]["name"] == {"old": None, "new": "Netflix"}
    assert entry["changes"]["status"] == {"old": None, "new": "active"}
    assert entry["changed_by"] is None
    assert entry["changed_by_name"] is None


def test_history_cancel_and_restore(client, sub):
    client.patch(f"/subscriptions/{sub}", json={"status": "cancelled"})
    client.patch(f"/subscriptions/{sub}", json={"status": "active"})
    actions = [e["action"] for e in history(client, f"/subscriptions/{sub}")]
    assert actions == ["create", "cancel", "restore"]


def test_history_put_with_status_and_other_fields_is_update(client, sub, sub_payload):
    client.put(f"/subscriptions/{sub}", json={**sub_payload, "name": "Spotify", "status": "cancelled"})
    last = history(client, f"/subscriptions/{sub}")[-1]
    assert last["action"] == "update"
    assert last["changes"] == {
        "name": {"old": "Netflix", "new": "Spotify"},
        "status": {"old": "active", "new": "cancelled"},
    }


def test_history_survives_delete(client, sub):
    assert client.delete(f"/subscriptions/{sub}").status_code == 200
    entries = history(client, f"/subscriptions/{sub}")
    assert [e["action"] for e in entries] == ["create", "delete"]
    assert entries[-1]["changes"]["name"] == {"old": "Netflix", "new": None}


def test_history_not_written_when_change_fails(client, sub):
    assert client.patch(f"/subscriptions/{sub}", json={"type": "daily"}).status_code == 400
    assert [e["action"] for e in history(client, f"/subscriptions/{sub}")] == ["create"]


def test_history_unknown_actor_header(client, sub):
    resp = client.patch(f"/subscriptions/{sub}", json={"price": 10}, headers={"X-User-Id": "999"})
    assert resp.status_code == 400
    assert resp.json() == {"detail": "Nieznany uzytkownik w naglowku X-User-Id"}
    assert [e["action"] for e in history(client, f"/subscriptions/{sub}")] == ["create"]


def test_sub_history_not_found(client):
    resp = client.get("/subscriptions/999/history")
    assert resp.status_code == 404
    assert resp.json() == {"detail": "Brak historii dla tego rekordu"}


def test_user_history_hides_password(client, user):
    client.patch(f"/users/{user['id']}", json={"password": "zupelnienowe"})
    entries = history(client, f"/users/{user['id']}")
    assert [e["action"] for e in entries] == ["create", "patch"]
    assert entries[0]["changed_by"] == user["id"]
    assert entries[0]["changes"]["password"] == {"old": None, "new": "***"}
    assert entries[1]["changes"] == {"password": {"old": "***", "new": "***"}}
    assert user["password"] not in str(entries)


def test_user_history_not_found(client):
    assert client.get("/users/999/history").status_code == 404


def test_type_history(client, user):
    client.post("/types", json={"name": "daily", "label": "codziennie"})
    client.put("/types/daily", json={"label": "co dzien"}, headers={"X-User-Id": str(user["id"])})
    entries = history(client, "/types/daily")
    assert [e["action"] for e in entries] == ["create", "update"]
    assert entries[1]["changes"] == {"label": {"old": "codziennie", "new": "co dzien"}}
    assert entries[1]["changed_by_name"] == user["name"]


def test_type_history_not_found(client):
    assert client.get("/types/daily/history").status_code == 404


def test_type_history_empty_for_existing_record(client):
    assert history(client, "/types/monthly") == []
