"""Backend checks that run against a local MongoDB instance."""
import io
import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch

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
    assert client.put(f"/api/admin/users/{owner_id}/role", json={"role": "tester"}, headers=owner_headers).status_code == 400
    assert client.put(f"/api/admin/users/{owner_id}/block", headers=owner_headers).status_code == 400
    assert client.delete(f"/api/admin/users/{owner_id}", headers=owner_headers).status_code == 400
    assert client.put(f"/api/admin/users/{admin_id}/role", json={"role": "tester"}, headers=admin_headers).status_code == 400
    assert client.put(f"/api/admin/users/{admin_id}/block", headers=admin_headers).status_code == 400
    assert client.delete(f"/api/admin/users/{admin_id}", headers=admin_headers).status_code == 400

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
    assert body["budget"] == 15
    assert body["fee"] == 2
    assert body["total_payable"] == 17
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


def test_payout_fee_and_transactions(client):
    user_res, _ = register_user(client, "payfee")
    user = user_res.json()
    owner = login_owner(client)
    owner_headers = auth_header(owner["session_token"])
    client.put(f"/api/admin/users/{user['user_id']}/points", json={"points": 20, "note": "seed"}, headers=owner_headers)
    headers = auth_header(user["session_token"])
    client.put("/api/auth/profile", json={"payout_method": "blik", "payout_details": "500600700"}, headers=headers)
    payout = client.post("/api/withdrawals", json={"amount": 20}, headers=headers)
    assert payout.status_code == 200
    body = payout.json()
    assert body["amount"] == 20
    assert body["fee"] == 1
    assert body["net_amount"] == 19
    history = client.get("/api/transactions/my", headers=headers)
    assert history.status_code == 200
    types = {row["type"] for row in history.json()}
    assert "payout_request" in types
    assert "admin_adjustment" in types


def test_blik_deposit_fee(client):
    user_res, _ = register_user(client, "fee")
    headers = auth_header(user_res.json()["session_token"])
    created = client.post("/api/my-tasks", json={
        "platform": "youtube",
        "action_type": "like",
        "task_link": "https://youtube.com/watch?v=fee",
        "description": "Like",
        "quantity": 10,
        "price_per_completion": 5,
        "payment_method": "blik",
    }, headers=headers)
    assert created.status_code == 200
    body = created.json()
    assert body["budget"] == 50
    assert body["fee"] == 2
    assert body["total_payable"] == 52


def test_daily_checkin_and_cooldown(client):
    user_res, _ = register_user(client, "chk")
    headers = auth_header(user_res.json()["session_token"])
    first = client.post("/api/checkin", headers=headers)
    assert first.status_code == 200
    assert first.json()["bonus"] == 0.5
    assert first.json()["user"]["points"] == 0.5
    second = client.post("/api/checkin", headers=headers)
    assert second.status_code == 400
    history = client.get("/api/transactions/my", headers=headers)
    assert any(row["type"] == "daily_checkin" for row in history.json())


def test_leaderboard_and_levels(client):
    user_res, _ = register_user(client, "lvl")
    headers = auth_header(user_res.json()["session_token"])
    me = client.get("/api/auth/me", headers=headers)
    assert me.json()["level"] == "newcomer"
    board = client.get("/api/leaderboard", headers=headers)
    assert board.status_code == 200
    assert isinstance(board.json(), list)


def test_notifications_reports_support_and_public_stats(client):
    user_res, _ = register_user(client, "ntf")
    headers = auth_header(user_res.json()["session_token"])
    owner = login_owner(client)
    owner_headers = auth_header(owner["session_token"])
    task = client.post("/api/admin/tasks", json={
        "title": "Report me",
        "description": "Broken",
        "platform": "youtube",
        "action_type": "like",
        "reward_points": 2,
        "quantity": 3,
        "task_link": "https://youtube.com/watch?v=dead",
    }, headers=owner_headers)
    report = client.post(
        f"/api/tasks/{task.json()['task_id']}/report",
        json={"reason": "Link returns 404"},
        headers=headers,
    )
    assert report.status_code == 200
    reports = client.get("/api/admin/link-reports", headers=owner_headers)
    assert reports.status_code == 200
    assert any(item["task_id"] == task.json()["task_id"] for item in reports.json())
    paused = client.put(f"/api/admin/tasks/{task.json()['task_id']}/pause", headers=owner_headers)
    assert paused.status_code == 200
    assert paused.json()["is_active"] is False

    ticket = client.post("/api/support/tickets", json={
        "subject": "BLIK question",
        "message": "Where is my payout?",
    }, headers=headers)
    assert ticket.status_code == 200
    reply = client.post(
        f"/api/support/tickets/{ticket.json()['ticket_id']}/reply",
        json={"message": "We are checking it"},
        headers=owner_headers,
    )
    assert reply.status_code == 200
    notes = client.get("/api/notifications", headers=headers)
    assert notes.status_code == 200
    assert notes.json()["unread"] >= 1
    assert client.post("/api/notifications/read", headers=headers).status_code == 200

    stats = client.get("/api/public/stats")
    assert stats.status_code == 200
    assert "approved_tasks" in stats.json()
    assert "registered_users" in stats.json()


def test_users_export_import_and_owner_protection(client):
    owner = login_owner(client)
    owner_headers = auth_header(owner["session_token"])
    exported = client.get("/api/admin/export-users", headers=owner_headers)
    assert exported.status_code == 200
    assert "users" in exported.json()
    assert all("password_hash" not in user for user in exported.json()["users"])

    admin_res, _ = register_user(client, "adm2")
    admin_user = admin_res.json()
    client.put(f"/api/admin/users/{admin_user['user_id']}/role", json={"role": "admin"}, headers=owner_headers)
    admin_login = client.post("/api/auth/login", json={"email": admin_user["email"], "password": "secret12"})
    admin_headers = auth_header(admin_login.json()["session_token"])

    blocked = client.post("/api/admin/import-users", json={"users": [{
        "email": "new-owner@example.com",
        "name": "Nope",
        "nickname": "nopeowner",
        "role": "owner",
    }]}, headers=admin_headers)
    assert blocked.status_code == 200
    assert blocked.json()["skipped"] >= 1

    imported = client.post("/api/admin/import-users", json={"users": [{
        "email": f"imported{uuid.uuid4().hex[:6]}@example.com",
        "name": "Imported",
        "nickname": f"imp{uuid.uuid4().hex[:6]}",
        "role": "user",
        "points": 3,
    }]}, headers=owner_headers)
    assert imported.status_code == 200
    assert imported.json()["created"] == 1


def test_google_auth_config_and_errors(client):
    config = client.get("/api/auth/config")
    assert config.status_code == 200
    assert "google_client_id" in config.json()

    missing = client.post("/api/auth/google", json={"credential": "bad", "accepted_terms": True})
    assert missing.status_code in {401, 503}

    with patch("wave2.verify_google_credential", return_value={
        "email": f"google{uuid.uuid4().hex[:6]}@example.com",
        "email_verified": True,
        "name": "Google User",
        "sub": "google-sub-1",
        "picture": None,
    }):
        created = client.post("/api/auth/google", json={
            "credential": "good-token",
            "accepted_terms": True,
        })
    assert created.status_code == 200
    assert created.json()["session_token"]
    assert created.json()["role"] == "user"


def test_wave3_promo_diamond_avatar_privacy_blacklist(client):
    user_res, payload = register_user(client, "w3")
    user = user_res.json()
    headers = auth_header(user["session_token"])
    owner = login_owner(client)
    owner_headers = auth_header(owner["session_token"])

    redeem = client.post("/api/promo/redeem", json={"code": "TaskPayPromo"}, headers=headers)
    assert redeem.status_code == 200
    assert redeem.json()["reward"] == 2
    again = client.post("/api/promo/redeem", json={"code": "TaskPayPromo"}, headers=headers)
    assert again.status_code == 400

    from wave2 import compute_level
    assert compute_level(100) == "diamond"
    assert compute_level(99) == "legend"

    avatar = client.post(
        "/api/profile/avatar",
        files={"avatar": ("face.png", io.BytesIO(b"\x89PNG\r\n\x1a\nfake"), "image/png")},
        headers=headers,
    )
    assert avatar.status_code == 200
    assert avatar.json()["picture"]
    deleted = client.delete("/api/profile/avatar", headers=headers)
    assert deleted.status_code == 200
    assert not deleted.json().get("picture")

    public = client.get(f"/api/public/users/{user['user_id']}")
    assert public.status_code == 200
    body = public.json()
    assert "email" not in body
    assert "last_ip" not in body
    assert "registration_ip" not in body
    assert "points" not in body

    created_bl = client.post("/api/admin/blacklist", json={"pattern": "blocked.example"}, headers=owner_headers)
    assert created_bl.status_code == 200
    blocked_task = client.post("/api/my-tasks", json={
        "platform": "youtube",
        "action_type": "like",
        "task_link": "https://blocked.example/video",
        "description": "Nope",
        "quantity": 1,
        "price_per_completion": 2,
        "payment_method": "blik",
    }, headers=headers)
    assert blocked_task.status_code == 400


def test_wave3_passwords_payouts_hide_audit_maintenance(client):
    user_res, payload = register_user(client, "pw")
    user = user_res.json()
    headers = auth_header(user["session_token"])
    changed = client.post("/api/auth/change-password", json={
        "current_password": "secret12",
        "new_password": "secret99",
    }, headers=headers)
    assert changed.status_code == 200
    login = client.post("/api/auth/login", json={"email": payload["email"], "password": "secret99"})
    assert login.status_code == 200

    owner = login_owner(client)
    owner_headers = auth_header(owner["session_token"])
    admin_res, _ = register_user(client, "adm3")
    admin_user = admin_res.json()
    client.put(f"/api/admin/users/{admin_user['user_id']}/role", json={"role": "admin"}, headers=owner_headers)
    admin_login = client.post("/api/auth/login", json={"email": admin_user["email"], "password": "secret12"})
    admin_headers = auth_header(admin_login.json()["session_token"])

    reset = client.post(f"/api/admin/users/{user['user_id']}/reset-password", headers=owner_headers)
    assert reset.status_code == 200
    assert reset.json()["temporary_password"]
    blocked = client.post(f"/api/admin/users/{owner['user_id']}/reset-password", headers=admin_headers)
    assert blocked.status_code == 403

    payouts = client.get("/api/public/recent-payouts")
    assert payouts.status_code == 200
    for row in payouts.json():
        assert "***" in row["username"]
        assert "email" not in row

    task = client.post("/api/admin/tasks", json={
        "title": "Hide me",
        "description": "Hide",
        "platform": "youtube",
        "action_type": "like",
        "reward_points": 2,
        "quantity": 3,
        "task_link": "https://youtube.com/watch?v=hide",
    }, headers=owner_headers)
    task_id = task.json()["task_id"]
    hide = client.post(f"/api/tasks/{task_id}/hide", json={"hidden": True}, headers=headers)
    assert hide.status_code == 200
    feed = client.get("/api/tasks", headers=headers)
    assert all(item["task_id"] != task_id for item in feed.json())
    shown = client.get("/api/tasks?include_hidden=true", headers=headers)
    assert any(item["task_id"] == task_id for item in shown.json())

    audit_admin = client.get("/api/admin/audit-logs", headers=admin_headers)
    assert audit_admin.status_code == 403
    audit_owner = client.get("/api/admin/audit-logs", headers=owner_headers)
    assert audit_owner.status_code == 200

    maint_admin = client.put("/api/admin/settings", json={"maintenance_mode": True}, headers=admin_headers)
    assert maint_admin.status_code == 403
    maint_owner = client.put("/api/admin/maintenance", json={
        "maintenance_mode": True,
        "maintenance_message": "Back soon",
    }, headers=owner_headers)
    assert maint_owner.status_code == 200
    config = client.get("/api/public/config")
    assert config.json()["maintenance_mode"] is True
    client.put("/api/admin/maintenance", json={"maintenance_mode": False, "maintenance_message": ""}, headers=owner_headers)


def test_profile_update_keeps_own_nickname_and_avatar(client):
    user_res, payload = register_user(client, "prof")
    headers = auth_header(user_res.json()["session_token"])
    other_res, other_payload = register_user(client, "other")
    other_headers = auth_header(other_res.json()["session_token"])

    keep = client.put("/api/auth/profile", json={
        "name": "Kept Name",
        "nickname": payload["nickname"],
        "payout_method": "blik",
        "payout_details": "500600700",
    }, headers=headers)
    assert keep.status_code == 200
    body = keep.json()
    assert body["nickname"] == payload["nickname"]
    assert body["name"] == "Kept Name"
    assert body["payout_details"] == "500600700"
    assert "nick_style" in body
    assert "password_hash" not in body

    renamed = client.put("/api/auth/profile", json={
        "name": "Newest Name",
        "nickname": f"{payload['nickname']}x",
    }, headers=headers)
    assert renamed.status_code == 200
    assert renamed.json()["nickname"] == f"{payload['nickname']}x"

    taken = client.put("/api/auth/profile", json={
        "nickname": other_payload["nickname"],
    }, headers=headers)
    assert taken.status_code == 400
    assert taken.json()["detail"] == "Nickname already taken"

    blank = client.put("/api/auth/profile", json={"nickname": "   "}, headers=headers)
    assert blank.status_code == 422

    avatar = client.post(
        "/api/profile/avatar",
        files={"avatar": ("face.png", io.BytesIO(b"\x89PNG\r\n\x1a\nfake"), "image/png")},
        headers=headers,
    )
    assert avatar.status_code == 200
    assert avatar.json()["picture"]

    owner = login_owner(client)
    owner_headers = auth_header(owner["session_token"])
    owner_me = client.get("/api/auth/me", headers=owner_headers).json()
    owner_save = client.put("/api/auth/profile", json={
        "name": owner_me["name"],
        "nickname": owner_me["nickname"],
        "payout_details": "501502503",
    }, headers=owner_headers)
    assert owner_save.status_code == 200
    assert owner_save.json()["nickname"] == owner_me["nickname"]
    assert other_headers


def test_manual_rank_style_crown_and_hybrid_leaderboard(client):
    owner = login_owner(client)
    owner_headers = auth_header(owner["session_token"])
    user_res, _ = register_user(client, "rank")
    user = user_res.json()
    headers = auth_header(user["session_token"])
    admin_res, _ = register_user(client, "rankadm")
    admin_user = admin_res.json()
    client.put(f"/api/admin/users/{admin_user['user_id']}/role", json={"role": "admin"}, headers=owner_headers)
    admin_login = client.post("/api/auth/login", json={"email": admin_user["email"], "password": "secret12"})
    admin_headers = auth_header(admin_login.json()["session_token"])

    me = client.get("/api/auth/me", headers=headers).json()
    assert me["nick_style"] == "none"
    assert me["has_crown"] is False

    granted = client.put(
        f"/api/admin/users/{user['user_id']}/rank-style",
        json={"custom_nick_style": "legend", "leaderboard_pin_rank": 1},
        headers=owner_headers,
    )
    assert granted.status_code == 200
    assert granted.json()["nick_style"] == "legend"
    assert granted.json()["has_crown"] is True
    assert granted.json()["leaderboard_pin_rank"] == 1

    me_after = client.get("/api/auth/me", headers=headers).json()
    assert me_after["has_crown"] is True
    assert me_after["nick_style"] == "legend"

    public = client.get(f"/api/public/profile/{user['user_id']}")
    assert public.status_code == 200
    assert public.json()["has_crown"] is True

    board = client.get("/api/leaderboard", headers=headers)
    assert board.status_code == 200
    rows = board.json()
    assert rows
    assert rows[0]["user_id"] == user["user_id"]
    assert rows[0]["rank"] == 1
    assert rows[0]["has_crown"] is True

    owner_self = client.put(
        f"/api/admin/users/{owner['user_id']}/rank-style",
        json={"custom_nick_style": "crown_diamond"},
        headers=owner_headers,
    )
    assert owner_self.status_code == 200
    assert owner_self.json()["nick_style"] == "crown_diamond"
    assert owner_self.json()["has_crown"] is True

    admin_blocked = client.put(
        f"/api/admin/users/{owner['user_id']}/rank-style",
        json={"custom_nick_style": "gold"},
        headers=admin_headers,
    )
    assert admin_blocked.status_code == 403

    hidden = client.put(
        f"/api/admin/users/{user['user_id']}/rank-style",
        json={"leaderboard_hidden": True, "leaderboard_pin_rank": None},
        headers=owner_headers,
    )
    assert hidden.status_code == 200
    board_hidden = client.get("/api/leaderboard", headers=headers).json()
    assert all(row["user_id"] != user["user_id"] for row in board_hidden)

    audit = client.get("/api/admin/audit-logs", headers=owner_headers)
    assert audit.status_code == 200
    assert any(row["action"] == "rank_updated" for row in audit.json())


def test_platform_visibility_and_social_links(client):
    owner = login_owner(client)
    owner_headers = auth_header(owner["session_token"])
    public = client.get("/api/settings/public")
    assert public.status_code == 200
    assert "youtube" in public.json()["enabled_platforms"]
    assert public.json()["show_socials_in_footer"] is True
    assert public.json()["social_links"]

    updated = client.put("/api/admin/settings", json={
        "enabled_platforms": ["youtube", "telegram"],
        "show_mascot": False,
        "show_hero_art": False,
        "show_socials_in_footer": True,
        "show_socials_in_profile_header": True,
        "social_links": [
            {
                "id": "soc_yt",
                "platform": "youtube",
                "label": "YouTube",
                "url": "https://youtube.com/@taskpay",
                "enabled": True,
                "show_in_footer": True,
                "show_in_profile_header": False,
            }
        ],
    }, headers=owner_headers)
    assert updated.status_code == 200
    assert updated.json()["enabled_platforms"] == ["youtube", "telegram"]
    assert updated.json()["show_mascot"] is False
    assert updated.json()["social_links"][0]["url"] == "https://youtube.com/@taskpay"

    empty = client.put("/api/admin/settings", json={"enabled_platforms": []}, headers=owner_headers)
    assert empty.status_code == 400

    bad_url = client.put("/api/admin/settings", json={
        "social_links": [{"platform": "instagram", "url": "instagram.com/x", "enabled": True}],
    }, headers=owner_headers)
    assert bad_url.status_code == 400

    user_res, _ = register_user(client, "plat")
    headers = auth_header(user_res.json()["session_token"])
    blocked = client.post("/api/my-tasks", json={
        "platform": "instagram",
        "action_type": "like",
        "task_link": "https://instagram.com/p/abc",
        "description": "Like this",
        "quantity": 1,
        "price_per_completion": 2,
        "payment_method": "points",
    }, headers=headers)
    assert blocked.status_code == 400

    public_after = client.get("/api/public/config")
    assert public_after.json()["enabled_platforms"] == ["youtube", "telegram"]
    assert public_after.json()["social_links"][0]["platform"] == "youtube"

    client.put("/api/admin/settings", json={
        "enabled_platforms": ["youtube", "telegram", "instagram", "tiktok", "facebook", "znanylekarz", "google_maps"],
        "show_mascot": True,
        "show_hero_art": True,
    }, headers=owner_headers)


def test_email_notifications_opt_in_notify_and_unsubscribe(client, monkeypatch):
    from mailer import MEMORY_OUTBOX, make_unsubscribe_token, parse_unsubscribe_token

    monkeypatch.setenv("MAIL_PROVIDER", "memory")
    monkeypatch.setenv("MAIL_FROM_EMAIL", "noreply@task-pay.eu")
    monkeypatch.setenv("MAIL_FROM_NAME", "TaskPay")
    monkeypatch.setenv("SITE_URL", "https://task-pay.eu")
    monkeypatch.setenv("UNSUBSCRIBE_SECRET", "test-unsub-secret")
    monkeypatch.setenv("MAIL_DAILY_LIMIT", "300")
    MEMORY_OUTBOX.clear()

    owner = login_owner(client)
    owner_headers = auth_header(owner["session_token"])

    opted_res, opted_payload = register_user(client, "mailon")
    opted = opted_res.json()
    opted_headers = auth_header(opted["session_token"])
    assert opted.get("email_notifications") is False

    silent_res, _ = register_user(client, "mailoff")
    silent_headers = auth_header(silent_res.json()["session_token"])

    enabled = client.put("/api/auth/profile", json={"email_notifications": True}, headers=opted_headers)
    assert enabled.status_code == 200
    assert enabled.json()["email_notifications"] is True

    still_off = client.get("/api/auth/me", headers=silent_headers)
    assert still_off.json()["email_notifications"] is False

    created = client.post("/api/admin/tasks", json={
        "title": "Polub film TaskPay",
        "description": "Like the video",
        "platform": "youtube",
        "action_type": "like",
        "reward_points": 7,
        "quantity": 3,
        "task_link": "https://youtube.com/watch?v=taskpay",
    }, headers=owner_headers)
    assert created.status_code == 200
    task_id = created.json()["task_id"]
    assert created.json().get("notification") is None

    missing_force = client.post(f"/api/admin/tasks/{task_id}/notify", json={}, headers=owner_headers)
    assert missing_force.status_code == 200
    result = missing_force.json()
    assert result["sent"] == 1
    assert result["failed"] == 0
    assert len(MEMORY_OUTBOX) == 1
    message = MEMORY_OUTBOX[0]
    assert message["to_email"] == opted_payload["email"]
    assert "Polub film TaskPay" in message["subject"]
    assert "7 pkt" in message["html"]
    assert "YouTube" in message["html"]
    assert "https://task-pay.eu" in message["html"]
    assert "/unsubscribe?token=" in message["html"]
    assert "Wypisz się" in message["html"]
    assert "Nowe zadanie czeka na Ciebie!" in message["html"]
    assert "Wykonaj zadanie" in message["html"]
    assert "pixel-hero.jpg" in message["html"]
    assert "RODO" in message["html"]
    assert "https://task-pay.eu" in message["text"]
    assert "Wykonaj zadanie" in message["text"]
    assert "/unsubscribe?token=" in message["text"]

    again = client.post(f"/api/admin/tasks/{task_id}/notify", json={}, headers=owner_headers)
    assert again.status_code == 409

    forced = client.post(f"/api/admin/tasks/{task_id}/notify", json={"force": True}, headers=owner_headers)
    assert forced.status_code == 200
    assert forced.json()["sent"] == 1

    token = make_unsubscribe_token(opted["user_id"])
    assert parse_unsubscribe_token(token) == opted["user_id"]
    assert parse_unsubscribe_token("bad.token") is None

    unsub = client.get("/api/email/unsubscribe", params={"token": token})
    assert unsub.status_code == 200
    assert unsub.json()["ok"] is True
    me = client.get("/api/auth/me", headers=opted_headers)
    assert me.json()["email_notifications"] is False

    html_page = client.get(
        "/api/email/unsubscribe",
        params={"token": token},
        headers={"Accept": "text/html"},
    )
    assert html_page.status_code == 200
    assert "Powiadomienia" in html_page.text or "wyłączone" in html_page.text

    bad = client.get("/api/email/unsubscribe", params={"token": "nope"})
    assert bad.status_code == 400

    user_forbidden = client.post(f"/api/admin/tasks/{task_id}/notify", json={}, headers=opted_headers)
    assert user_forbidden.status_code == 403


def test_email_notify_missing_key_and_daily_limit(client, monkeypatch):
    from mailer import MEMORY_OUTBOX

    owner = login_owner(client)
    owner_headers = auth_header(owner["session_token"])
    user_res, _ = register_user(client, "limitmail")
    headers = auth_header(user_res.json()["session_token"])
    client.put("/api/auth/profile", json={"email_notifications": True}, headers=headers)

    created = client.post("/api/admin/tasks", json={
        "title": "Limit task",
        "description": "Watch",
        "platform": "youtube",
        "reward_points": 4,
        "quantity": 2,
        "task_link": "https://youtube.com/watch?v=limit",
    }, headers=owner_headers)
    task_id = created.json()["task_id"]

    monkeypatch.setenv("MAIL_PROVIDER", "brevo")
    monkeypatch.delenv("BREVO_API_KEY", raising=False)
    monkeypatch.setenv("MAIL_FROM_EMAIL", "noreply@task-pay.eu")
    missing = client.post(f"/api/admin/tasks/{task_id}/notify", json={}, headers=owner_headers)
    assert missing.status_code == 503
    assert "BREVO_API_KEY" in missing.json()["detail"]

    monkeypatch.setenv("MAIL_PROVIDER", "memory")
    monkeypatch.setenv("MAIL_FROM_EMAIL", "noreply@task-pay.eu")
    monkeypatch.setenv("MAIL_DAILY_LIMIT", "1")
    MEMORY_OUTBOX.clear()
    from pymongo import MongoClient
    MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]].email_daily_stats.delete_many({})

    other_res, _ = register_user(client, "limitmail2")
    other_headers = auth_header(other_res.json()["session_token"])
    client.put("/api/auth/profile", json={"email_notifications": True}, headers=other_headers)

    limited = client.post(f"/api/admin/tasks/{task_id}/notify", json={"force": True}, headers=owner_headers)
    assert limited.status_code == 200
    body = limited.json()
    assert body["sent"] == 1
    assert body["limit_hit"] is True
    assert body["skipped"] >= 1

    settings = client.put("/api/admin/settings", json={"auto_notify_new_tasks": True}, headers=owner_headers)
    assert settings.status_code == 200
    assert settings.json()["auto_notify_new_tasks"] is True
    client.put("/api/admin/settings", json={"auto_notify_new_tasks": False}, headers=owner_headers)

    status = client.get("/api/admin/mail/status", headers=owner_headers)
    assert status.status_code == 200
    assert "configured" in status.json()
