def test_metrics(client):
    client.get("/health")
    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert "subapka_http_requests_total" in resp.text
