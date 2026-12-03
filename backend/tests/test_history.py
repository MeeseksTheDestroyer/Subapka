import pytest


def test_client_change_creates_history_entry(client, user, sub):
    client.patch(f"/subscriptions/{sub}", json={"price": 10}, headers={"X-User-Id": str(user["id"])})
    entry = client.get(f"/subscriptions/{sub}/history").json()["items"][-1]
    assert entry["action"] == "patch"
    assert entry["changes"] == {"price": {"old": 43.0, "new": 10.0}}
    assert entry["changed_by"] == user["id"]


@pytest.mark.parametrize("path", ["/users/{user}", "/types/monthly", "/subscriptions/{sub}"])
def test_history(client, user, sub, path):
    client.patch("/types/monthly", json={"label": "x"})
    resp = client.get(path.format(user=user["id"], sub=sub) + "/history")
    assert resp.json()["items"][0]["action"] in ("create", "patch")


@pytest.mark.parametrize("path", ["/users/999", "/types/daily", "/subscriptions/999"])
def test_history_not_found(client, path):
    assert client.get(f"{path}/history").status_code == 404


def test_unknown_user_header(client, sub):
    resp = client.patch(f"/subscriptions/{sub}", json={"price": 10}, headers={"X-User-Id": "999"})
    assert resp.status_code == 400
