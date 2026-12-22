from fastapi.testclient import TestClient

from conftest import ROOT
from onceops.api.app import app
from onceops.api.export import documents

client = TestClient(app)


def test_health_is_public_and_the_rest_needs_a_token():
    assert client.get("/healthz").status_code == 200
    assert client.get("/v1/incidents").status_code in (401, 403)
    headers = {"Authorization": "Bearer t"}
    assert client.get("/v1/incidents", headers=headers).status_code == 501


def test_errors_use_one_format():
    response = client.get("/v1/incidents?limit=0", headers={"Authorization": "Bearer t"})
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["status"] == 422


def test_openapi_files_are_up_to_date():
    for name, text in documents().items():
        assert (ROOT / "docs" / name).read_text(encoding="utf-8") == text, "make openapi 실행 필요"
