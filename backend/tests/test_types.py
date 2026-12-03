def assert_validation_error(resp, field):
    assert resp.status_code == 422
    assert any(err["loc"][-1] == field for err in resp.json()["detail"])


def test_list_types_has_defaults(client):
    resp = client.get("/types")
    assert resp.status_code == 200
    assert [t["name"] for t in resp.json()["items"]] == ["monthly", "weekly", "yearly"]


def test_get_type(client):
    resp = client.get("/types/monthly")
    assert resp.status_code == 200
    assert resp.json() == {"items": {"name": "monthly", "label": "co miesiac"}}


def test_get_type_not_found(client):
    resp = client.get("/types/daily")
    assert resp.status_code == 404
    assert resp.json() == {"detail": "Nie ma takiego typu"}


def test_create_type(client):
    resp = client.post("/types", json={"name": "daily", "label": "codziennie"})
    assert resp.status_code == 200
    assert resp.json() == {"items": {"name": "daily", "label": "codziennie"}}
    assert client.get("/types/daily").status_code == 200


def test_create_type_duplicate(client):
    resp = client.post("/types", json={"name": "monthly", "label": "znowu"})
    assert resp.status_code == 400
    assert resp.json() == {"detail": "Taki typ juz istnieje"}


def test_create_type_missing_label(client):
    assert_validation_error(client.post("/types", json={"name": "daily"}), "label")


def test_create_type_empty_name(client):
    assert_validation_error(client.post("/types", json={"name": "", "label": "x"}), "name")


def test_replace_type(client):
    resp = client.put("/types/monthly", json={"label": "miesięcznie"})
    assert resp.status_code == 200
    assert resp.json() == {"items": {"name": "monthly", "label": "miesięcznie"}}


def test_replace_type_not_found(client):
    assert client.put("/types/daily", json={"label": "x"}).status_code == 404


def test_replace_type_missing_label(client):
    assert_validation_error(client.put("/types/monthly", json={}), "label")


def test_patch_type(client):
    resp = client.patch("/types/weekly", json={"label": "tygodniowo"})
    assert resp.status_code == 200
    assert resp.json()["items"]["label"] == "tygodniowo"


def test_patch_type_empty_body(client):
    resp = client.patch("/types/weekly", json={})
    assert resp.status_code == 400
    assert resp.json() == {"detail": "Brak pol do aktualizacji"}


def test_patch_type_not_found(client):
    assert client.patch("/types/daily", json={"label": "x"}).status_code == 404


def test_patch_type_invalid(client):
    assert_validation_error(client.patch("/types/weekly", json={"label": "x" * 101}), "label")
