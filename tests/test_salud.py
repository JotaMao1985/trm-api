def test_health(cliente):
    r = cliente.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}
