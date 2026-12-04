"""Admin JWT gate on mutating SE routes; public draft GET stays open."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient

from source_extract.api.app import create_app


@pytest.fixture()
def jwt_secret(monkeypatch: pytest.MonkeyPatch) -> str:
    secret = "test-se-jwt-secret"
    monkeypatch.setenv("JWT_SECRET", secret)
    return secret


@pytest.fixture()
def client(jwt_secret: str) -> TestClient:
    _ = jwt_secret
    return TestClient(create_app())


def _admin_token(secret: str) -> str:
    payload = {
        "sub": "admin-user-id",
        "role": "admin",
        "exp": datetime.now(timezone.utc) + timedelta(hours=1),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def test_health_public(client: TestClient) -> None:
    assert client.get("/api/v1/health").status_code == 200


def test_create_session_requires_admin(client: TestClient) -> None:
    res = client.post("/api/v1/review/sessions", json={"systemId": "Al2O3-CaO-SiO2"})
    assert res.status_code == 401


def test_analyze_requires_admin(client: TestClient) -> None:
    res = client.post(
        "/api/v1/review/analyze",
        json={
            "systemId": "Al2O3-CaO-SiO2",
            "adapterId": "phase-diagrams",
            "sessionId": "x",
        },
    )
    assert res.status_code == 401


def test_jobs_require_admin(client: TestClient) -> None:
    res = client.post("/api/v1/jobs", json={"commandId": "extract", "params": {}})
    assert res.status_code == 401


def test_ocr_requires_admin(client: TestClient) -> None:
    res = client.post(
        "/api/v1/models/ocr-region",
        json={"image_path": "/tmp/missing.png", "box": [0, 0, 1, 1]},
    )
    assert res.status_code == 401


def test_admin_token_accepted_for_jobs_unknown_command(
    client: TestClient,
    jwt_secret: str,
) -> None:
    token = _admin_token(jwt_secret)
    res = client.post(
        "/api/v1/jobs",
        json={"commandId": "__no_such_command__", "params": {}},
        headers={"Authorization": f"Bearer {token}"},
    )
    # Auth passed; command validation may 4xx/5xx depending on catalog.
    assert res.status_code != 401
    assert res.status_code != 403


def test_non_admin_role_forbidden(client: TestClient, jwt_secret: str) -> None:
    token = jwt.encode(
        {
            "sub": "u",
            "role": "user",
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        },
        jwt_secret,
        algorithm="HS256",
    )
    res = client.post(
        "/api/v1/review/sessions",
        json={"systemId": "Al2O3-CaO-SiO2"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 403


def test_missing_jwt_secret_returns_503(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET", raising=False)
    # Ensure empty
    os.environ.pop("JWT_SECRET", None)
    client = TestClient(create_app())
    res = client.post("/api/v1/review/sessions", json={"systemId": "x"})
    assert res.status_code == 503


def test_readonly_draft_route_exists(client: TestClient) -> None:
    """Public path is registered; 404/400 without dataset is fine."""
    res = client.get("/api/v1/review/drafts/__no_such_system__")
    assert res.status_code in {400, 404}
