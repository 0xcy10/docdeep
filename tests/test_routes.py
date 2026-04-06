def test_index_route(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"DocDeep" in resp.data


def test_history_route(client):
    resp = client.get("/history")
    assert resp.status_code == 200


def test_histroy_alias_route_redirects(client):
    resp = client.get("/histroy")
    assert resp.status_code in {301, 302, 308}


def test_lite_route(client):
    resp = client.get("/lite")
    assert resp.status_code == 200
    assert b"DocDeep Lite" in resp.data


def test_settings_route(client):
    resp = client.get("/settings")
    assert resp.status_code == 200


def test_result_route(client, seeded_scan):
    resp = client.get(f"/results/{seeded_scan}")
    assert resp.status_code == 200
    assert b"Threat Analysis Result" in resp.data


def test_api_scan_requires_file(client):
    resp = client.post("/api/scan", data={})
    assert resp.status_code == 400


def test_api_scan_start_and_status(client, sample_pdf_file):
    resp = client.post(
        "/api/scan",
        data={"file": (sample_pdf_file, "sample.pdf")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 200
    payload = resp.get_json()
    status = client.get(payload["status_url"])
    assert status.status_code == 200
