"""Shared pytest fixtures for the TaskPay backend."""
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
os.environ.setdefault("SITE_URL", "https://task-pay.eu")

from server import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client
