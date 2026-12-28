"""Backend checks that run against a local MongoDB instance."""
import io
import os
import uuid
from datetime import datetime, timedelta, timezone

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

from server import app, db  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def register_user(client, prefix="user", ip=None, referral_code=None, accepted_terms=True):
    suffix = uuid.uuid4().hex[:8]
    headers = {"X-Forwarded-For": ip} if ip else {}
    payload = {
        "email": f"{prefix}{suffix}@example.com",
        "password": "secret12",
        "name": "Test User",
        "nickname": f"{prefix}{suffix}",
        "accepted_terms": accepted_terms,
    }
    if referral_code:
        payload["referral_code"] = referral_code
    response = client.post("/api/auth/register", json=payload, headers=headers)
    return response, payload


def login_owner(client):
    response = client.post("/api/auth/login", json={
        "email": "admin@task-pay.eu",
        "password": "admin-test-pass",
    })
    assert response.status_code == 200
    return response.json()


def screenshot_file():
    return {"screenshot": ("proof.png", io.BytesIO(b"\x89PNG\r\n\x1a\nfake"), "image/png")}


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

    api_health = client.get("/api/health")
    assert api_health.status_code == 200


def test_cors_allows_production_domain(client):
    for origin in ("https://task-pay.eu", "https://www.task-pay.eu"):
        response = client.options(
            "/api/auth/me",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        assert response.status_code in {200, 204}
        assert response.headers.get("access-control-allow-origin") == origin
        assert response.headers.get("access-control-allow-credentials") == "true"
        allowed_headers = response.headers.get("access-control-allow-headers", "").lower()
        assert "authorization" in allowed_headers


def test_register_requires_terms_and_login_and_tasks(client):
    seed = client.post("/api/seed")
    assert seed.status_code == 200

    rejected, _ = register_user(client, "noterms", accepted_terms=False)
    assert rejected.status_code == 400

    register, payload = register_user(client, "user", ip="203.0.113.10")
    assert register.status_code == 200
    body = register.json()
    assert "password_hash" not in body
    assert body["role"] == "user"
    assert body["referral_code"]
    assert body["registration_ip"] == "203.0.113.10"

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["nickname"] == payload["nickname"]

    tasks = client.get("/api/tasks")
    assert tasks.status_code == 200
    assert isinstance(tasks.json(), list)

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_bearer_auth_without_cookies(client):
    register, payload = register_user(client, "bearer")
    assert register.status_code == 200
    token = register.json().get("session_token")
    assert token
    assert "password_hash" not in register.json()

    client.cookies.clear()
    unauthenticated = client.get("/api/auth/me")
    assert unauthenticated.status_code == 401

    headers = auth_header(token)
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["nickname"] == payload["nickname"]
    assert "session_token" not in me.json()

    tasks = client.get("/api/tasks", headers=headers)
    assert tasks.status_code == 200
    assert isinstance(tasks.json(), list)

    login = client.post("/api/auth/login", json={
        "email": payload["email"],
        "password": "secret12",
    })
    assert login.status_code == 200
    login_token = login.json().get("session_token")
    assert login_token

    client.cookies.clear()
    login_headers = auth_header(login_token)
    assert client.get("/api/auth/me", headers=login_headers).status_code == 200
    assert client.get("/api/tasks", headers=login_headers).status_code == 200

    logout = client.post("/api/auth/logout", headers=login_headers)
    assert logout.status_code == 200
    client.cookies.clear()
    assert client.get("/api/auth/me", headers=login_headers).status_code == 401
    assert client.get("/api/tasks", headers=login_headers).status_code == 401


def test_owner_login_from_env(client):
    owner = login_owner(client)
    assert owner["role"] == "owner"
    stats = client.get("/api/admin/stats")
    assert stats.status_code == 200


def test_role_permissions_and_owner_protection(client):
    owner = login_owner(client)
    owner_headers = auth_header(owner["session_token"])
    client.cookies.clear()

    admin_reg, _ = register_user(client, "adm")
    tester_reg, _ = register_user(client, "tst")
    influencer_reg, _ = register_user(client, "inf")
    worker_reg, _ = register_user(client, "wrk")
    assert all(item.status_code == 200 for item in (admin_reg, tester_reg, influencer_reg, worker_reg))

    admin_id = admin_reg.json()["user_id"]
    tester_id = tester_reg.json()["user_id"]
    influencer_id = influencer_reg.json()["user_id"]
    worker_id = worker_reg.json()["user_id"]

    assert client.put(f"/api/admin/users/{admin_id}/role", json={"role": "admin"}, headers=owner_headers).status_code == 200
    assert client.put(f"/api/admin/users/{tester_id}/role", json={"role": "tester"}, headers=owner_headers).status_code == 200
    assert client.put(f"/api/admin/users/{influencer_id}/role", json={"role": "influencer"}, headers=owner_headers).status_code == 200

    admin_login = client.post("/api/auth/login", json={"email": admin_reg.json()["email"], "password": "secret12"})
    tester_login = client.post("/api/auth/login", json={"email": tester_reg.json()["email"], "password": "secret12"})
    influencer_login = client.post("/api/auth/login", json={"email": influencer_reg.json()["email"], "password": "secret12"})
    worker_login = client.post("/api/auth/login", json={"email": worker_reg.json()["email"], "password": "secret12"})
    admin_headers = auth_header(admin_login.json()["session_token"])
    tester_headers = auth_header(tester_login.json()["session_token"])
    influencer_headers = auth_header(influencer_login.json()["session_token"])
    worker_headers = auth_header(worker_login.json()["session_token"])

    owner_id = owner["user_id"]
    assert client.put(f"/api/admin/users/{owner_id}/block", headers=admin_headers).status_code == 403
    assert client.delete(f"/api/admin/users/{owner_id}", headers=admin_headers).status_code == 403
    assert client.put(f"/api/admin/users/{owner_id}/role", json={"role": "admin"}, headers=admin_headers).status_code == 403
    assert client.put(f"/api/admin/users/{worker_id}/role", json={"role": "owner"}, headers=admin_headers).status_code == 403

    created = client.post("/api/admin/tasks", json={
        "title": "Like a video",
        "description": "Like the video",
        "platform": "youtube",
        "action_type": "like",
        "reward_points": 3,
        "quantity": 10,
        "task_link": "https://youtube.com/watch?v=abc",
    }, headers=owner_headers)
    assert created.status_code == 200
    task_id = created.json()["task_id"]

    submit = client.post(
        f"/api/submissions?task_id={task_id}",
        files=screenshot_file(),
        headers=worker_headers,
    )
    assert submit.status_code == 200
    submission_id = submit.json()["submission_id"]

    duplicate = client.post(
        f"/api/submissions?task_id={task_id}",
        files=screenshot_file(),
        headers=worker_headers,
    )
    assert duplicate.status_code == 400

    tester_list = client.get("/api/admin/submissions", headers=tester_headers)
    assert tester_list.status_code == 200
    assert any(item["submission_id"] == submission_id for item in tester_list.json())
    assert client.put(
        f"/api/admin/submissions/{submission_id}",
        json={"status": "approved"},
        headers=tester_headers,
    ).status_code == 403

    influencer_task = client.post("/api/my-tasks", json={
        "platform": "instagram",
        "action_type": "like",
        "task_link": "https://instagram.com/p/abc",
        "description": "Like this post",
        "quantity": 2,
        "price_per_completion": 2,
        "payment_method": "blik",
    }, headers=influencer_headers)
    assert influencer_task.status_code == 200
    other_submit = client.post(
        f"/api/submissions?task_id={task_id}",
        files=screenshot_file(),
        headers=auth_header(register_user(client, "oth")[0].json()["session_token"]),
    )
    assert other_submit.status_code == 200

    influencer_list = client.get("/api/admin/submissions", headers=influencer_headers)
    assert influencer_list.status_code == 200
    influencer_ids = {item["task_id"] for item in influencer_list.json()}
    assert task_id not in influencer_ids
    assert client.put(
        f"/api/admin/submissions/{submission_id}",
        json={"status": "rejected", "admin_note": "no"},
        headers=influencer_headers,
    ).status_code == 403

    reject = client.put(
        f"/api/admin/submissions/{submission_id}",
        json={"status": "rejected", "admin_note": "Screenshot is unclear"},
        headers=admin_headers,
    )
    assert reject.status_code == 200
    assert reject.json()["admin_note"] == "Screenshot is unclear"


def test_blik_only_payout_and_revolut_removed(client):
    register, _ = register_user(client, "pay")
    headers = auth_header(register.json()["session_token"])
    client.cookies.clear()

    paypal = client.put("/api/auth/profile", json={
        "payout_method": "paypal",
        "payout_details": "user@example.com",
    }, headers=headers)
    assert paypal.status_code == 422

    revolut = client.put("/api/auth/profile", json={
        "payout_method": "revolut",
        "payout_details": "tag",
    }, headers=headers)
    assert revolut.status_code == 422

    blik = client.put("/api/auth/profile", json={
        "payout_method": "blik",
        "payout_details": "500600700",
    }, headers=headers)
    assert blik.status_code == 200
    assert blik.json()["payout_method"] == "blik"

    too_small = client.post("/api/withdrawals", json={"amount": 19}, headers=headers)
    assert too_small.status_code == 400

    source = open(os.path.join(os.path.dirname(__file__), "..", "server.py"), encoding="utf-8").read().lower()
    assert "revolut" not in source
    assert "paypal" not in source


def test_referral_bonus_and_duplicate_ip_block(client):
    referrer, _ = register_user(client, "ref", ip="198.51.100.10")
    referrer_code = referrer.json()["referral_code"]
    referrer_id = referrer.json()["user_id"]

    invited, _ = register_user(client, "inv", ip="198.51.100.20", referral_code=referrer_code)
    invited_headers = auth_header(invited.json()["session_token"])
    assert invited.json()["referral_status"] == "pending"

    owner = login_owner(client)
    owner_headers = auth_header(owner["session_token"])
    task = client.post("/api/admin/tasks", json={
        "title": "Subscribe",
        "description": "Subscribe",
        "platform": "telegram",
        "action_type": "subscribe",
        "reward_points": 4,
        "quantity": 5,
        "task_link": "https://t.me/example",
    }, headers=owner_headers)
    task_id = task.json()["task_id"]
    submit = client.post(f"/api/submissions?task_id={task_id}", files=screenshot_file(), headers=invited_headers)
    assert submit.status_code == 200
    approve = client.put(
        f"/api/admin/submissions/{submit.json()['submission_id']}",
        json={"status": "approved"},
        headers=owner_headers,
    )
    assert approve.status_code == 200

    client.cookies.clear()
    referrer_me = client.get("/api/auth/me", headers=auth_header(referrer.json()["session_token"]))
    invited_me = client.get("/api/auth/me", headers=invited_headers)
    assert invited_me.json()["referral_status"] == "awarded"
    assert referrer_me.json()["points"] >= 2

    same_ip_invited, _ = register_user(client, "dup", ip="198.51.100.10", referral_code=referrer_code)
    dup_headers = auth_header(same_ip_invited.json()["session_token"])
    submit_dup = client.post(f"/api/submissions?task_id={task_id}", files=screenshot_file(), headers=dup_headers)
    assert submit_dup.status_code == 200
    approve_dup = client.put(
        f"/api/admin/submissions/{submit_dup.json()['submission_id']}",
        json={"status": "approved"},
        headers=owner_headers,
    )
    assert approve_dup.status_code == 200
    dup_me = client.get("/api/auth/me", headers=dup_headers)
    assert dup_me.json()["referral_status"] == "blocked_duplicate_ip"
    referrer_after = client.get("/api/admin/users/{0}".format(referrer_id), headers=owner_headers)
    assert referrer_after.status_code == 200


def test_blik_task_payment_and_admin_confirmation(client):
    creator, _ = register_user(client, "crt")
    creator_headers = auth_header(creator.json()["session_token"])
    client.cookies.clear()

    settings = client.put("/api/admin/settings", json={"blik_phone": "501502503"}, headers=auth_header(login_owner(client)["session_token"]))
    assert settings.status_code == 200

    created = client.post("/api/my-tasks", json={
        "platform": "facebook",
        "action_type": "comment",
        "task_link": "https://facebook.com/example",
        "description": "Leave a comment",
        "quantity": 3,
        "price_per_completion": 5,
        "payment_method": "blik",
    }, headers=creator_headers)
    assert created.status_code == 200
    body = created.json()
    assert body["status"] == "pending_payment"
    assert body["is_active"] is False
    assert body["payment_comment"].startswith("TP-")
    assert body["total_cost"] == 15
    assert body["blik_phone"] == "501502503"

    public_tasks = client.get("/api/tasks", headers=creator_headers)
    assert all(task["task_id"] != body["task_id"] for task in public_tasks.json())

    owner_headers = auth_header(login_owner(client)["session_token"])
    pending = client.get("/api/admin/blik-payments", headers=owner_headers)
    assert pending.status_code == 200
    assert any(item["task_id"] == body["task_id"] for item in pending.json())

    confirmed = client.put(f"/api/admin/blik-payments/{body['task_id']}/confirm", headers=owner_headers)
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "active"
    assert confirmed.json()["is_active"] is True

    visible = client.get("/api/tasks", headers=creator_headers)
    assert any(task["task_id"] == body["task_id"] for task in visible.json())


def test_points_task_payment_deducts_balance(client):
    creator, _ = register_user(client, "pts")
    owner_headers = auth_header(login_owner(client)["session_token"])
    client.put(f"/api/admin/users/{creator.json()['user_id']}/points", json={"points": 20}, headers=owner_headers)
    headers = auth_header(creator.json()["session_token"])
    created = client.post("/api/my-tasks", json={
        "platform": "youtube",
        "action_type": "subscribe",
        "task_link": "https://youtube.com/@example",
        "description": "Subscribe",
        "quantity": 2,
        "price_per_completion": 4,
        "payment_method": "points",
    }, headers=headers)
    assert created.status_code == 200
    assert created.json()["status"] == "active"
    me = client.get("/api/auth/me", headers=headers)
    assert me.json()["points"] == 12


def test_google_maps_hold_timer(client):
    owner_headers = auth_header(login_owner(client)["session_token"])
    worker, _ = register_user(client, "map")
    worker_headers = auth_header(worker.json()["session_token"])
    task = client.post("/api/admin/tasks", json={
        "title": "Google review",
        "description": "Leave a review",
        "platform": "google_maps",
        "action_type": "review",
        "reward_points": 8,
        "quantity": 4,
        "task_link": "https://maps.google.com/example",
    }, headers=owner_headers)
    submit = client.post(
        f"/api/submissions?task_id={task.json()['task_id']}",
        files=screenshot_file(),
        headers=worker_headers,
    )
    assert submit.status_code == 200
    eligible = submit.json()["eligible_for_review_at"]
    assert eligible
    eligible_dt = datetime.fromisoformat(eligible)
    created_dt = datetime.fromisoformat(submit.json()["created_at"])
    assert eligible_dt - created_dt >= timedelta(hours=47)

    blocked = client.put(
        f"/api/admin/submissions/{submit.json()['submission_id']}",
        json={"status": "approved"},
        headers=owner_headers,
    )
    assert blocked.status_code == 400


def test_duplicate_ip_detection(client):
    first, _ = register_user(client, "ipa", ip="192.0.2.55")
    second, _ = register_user(client, "ipb", ip="192.0.2.55")
    owner_headers = auth_header(login_owner(client)["session_token"])
    users = client.get("/api/admin/users", headers=owner_headers)
    assert users.status_code == 200
    flagged = {user["user_id"]: user for user in users.json()}
    assert flagged[first.json()["user_id"]]["duplicate_ip"] is True
    assert flagged[second.json()["user_id"]]["duplicate_ip"] is True
    assert flagged[first.json()["user_id"]]["registration_ip"] == "192.0.2.55"
    assert flagged[first.json()["user_id"]]["last_ip"] == "192.0.2.55"

    filtered = client.get("/api/admin/users?duplicates_only=true", headers=owner_headers)
    assert filtered.status_code == 200
    assert all(user["duplicate_ip"] for user in filtered.json())
