"""Backend checks that run against a local MongoDB instance."""
import os
import uuid

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ.setdefault("DB_NAME", f"taskpay_test_{uuid.uuid4().hex[:8]}")
os.environ.setdefault("CORS_ORIGINS", "https://task-pay.eu,https://www.task-pay.eu,http://localhost:3000")
os.environ.setdefault("COOKIE_SECURE", "false")
os.environ.setdefault("COOKIE_SAMESITE", "lax")
os.environ.setdefault("ALLOW_SEED", "true")
os.environ.setdefault("ADMIN_EMAIL", "admin@task-pay.eu")
os.environ.setdefault("ADMIN_PASSWORD", "admin-test-pass")

from server import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

    api_health = client.get("/api/health")
    assert api_health.status_code == 200


def test_cors_allows_production_domain(client):
    response = client.options(
        "/api/health",
        headers={
            "Origin": "https://task-pay.eu",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code in {200, 204}
    assert response.headers.get("access-control-allow-origin") == "https://task-pay.eu"
    assert response.headers.get("access-control-allow-credentials") == "true"


def test_register_login_and_tasks(client):
    seed = client.post("/api/seed")
    assert seed.status_code == 200

    suffix = uuid.uuid4().hex[:8]
    register = client.post("/api/auth/register", json={
        "email": f"user{suffix}@example.com",
        "password": "secret12",
        "name": "Test User",
        "nickname": f"nick{suffix}",
    })
    assert register.status_code == 200
    assert "password_hash" not in register.json()

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["nickname"] == f"nick{suffix}"

    tasks = client.get("/api/tasks")
    assert tasks.status_code == 200
    assert isinstance(tasks.json(), list)

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_admin_login_from_env(client):
    response = client.post("/api/auth/login", json={
        "email": "admin@task-pay.eu",
        "password": "admin-test-pass",
    })
    assert response.status_code == 200
    assert response.json()["role"] == "admin"
    stats = client.get("/api/admin/stats")
    assert stats.status_code == 200
