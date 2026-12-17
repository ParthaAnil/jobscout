from fastapi.testclient import TestClient

from app import __version__
from tests.helpers import TEST_API_KEY


def test_protected_route_rejects_missing_key(client: TestClient) -> None:
    response = client.get("/v1/version")
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "APIKey"


def test_protected_route_rejects_wrong_key(client: TestClient) -> None:
    response = client.get("/v1/version", headers={"X-API-Key": "wrong-" + "y" * 40})
    assert response.status_code == 401


def test_missing_and_wrong_key_get_identical_responses(client: TestClient) -> None:
    missing = client.get("/v1/version")
    wrong = client.get("/v1/version", headers={"X-API-Key": "wrong"})
    assert missing.json() == wrong.json()


def test_protected_route_accepts_correct_key(client: TestClient) -> None:
    response = client.get("/v1/version", headers={"X-API-Key": TEST_API_KEY})
    assert response.status_code == 200
    assert response.json() == {"name": "jobscout", "version": __version__}


def test_liveness_needs_no_key(client: TestClient) -> None:
    assert client.get("/health/live").status_code == 200
