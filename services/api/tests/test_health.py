from fastapi.testclient import TestClient

from railsahiyog_api import __version__
from railsahiyog_api.main import app


def test_health_reports_ok() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == __version__
