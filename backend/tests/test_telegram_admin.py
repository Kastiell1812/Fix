"""Telegram admin notification checks with the Telegram HTTP call mocked."""
import asyncio
import io
import json
import logging
import os
import urllib.error
import uuid
from unittest.mock import patch

import pytest

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ.setdefault("DB_NAME", f"taskpay_tg_{uuid.uuid4().hex[:8]}")
os.environ.setdefault("CORS_ORIGINS", "https://task-pay.eu,https://www.task-pay.eu,http://localhost:3000")
os.environ.setdefault("COOKIE_SECURE", "false")
os.environ.setdefault("COOKIE_SAMESITE", "lax")
os.environ.setdefault("ALLOW_SEED", "true")
os.environ.setdefault("ADMIN_EMAIL", "admin@task-pay.eu")
os.environ.setdefault("ADMIN_PASSWORD", "admin-test-pass")
os.environ.setdefault("SITE_URL", "https://task-pay.eu")

import wave2  # noqa: E402


@pytest.fixture
def captured_alerts(monkeypatch):
    messages = []

    def fake_notify(message: str) -> None:
        messages.append(message)

    monkeypatch.setattr(wave2, "notify_admin", fake_notify)
    return messages


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def register_user(client, prefix="tg"):
    suffix = uuid.uuid4().hex[:8]
    payload = {
        "email": f"{prefix}{suffix}@example.com",
        "password": "secret12",
        "name": "Telegram User",
        "nickname": f"{prefix}{suffix}",
        "accepted_terms": True,
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 200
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


def find_alert(messages, title: str) -> str:
    matches = [item for item in messages if title in item]
    assert matches, f"Missing Telegram alert {title!r} in {messages!r}"
    message = matches[-1]
    assert_no_links(message)
    return message


def assert_no_links(message: str) -> None:
    lowered = message.lower()
    assert "http://" not in lowered
    assert "https://" not in lowered
    assert "www." not in lowered
    assert "<a " not in lowered
    assert "href=" not in lowered
    assert "/admin/" not in message


class FakeTelegramResponse:
    def read(self):
        return b'{"ok":true}'

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_missing_token_logs_once_and_skips(monkeypatch, caplog):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_RELAY_URL", raising=False)
    monkeypatch.delenv("TELEGRAM_RELAY_KEY", raising=False)
    wave2._telegram_missing_token_logged = False
    caplog.set_level(logging.WARNING)

    asyncio.run(wave2.send_admin_telegram("hello"))
    asyncio.run(wave2.send_admin_telegram("hello again"))

    warnings = [record.message for record in caplog.records if "TELEGRAM_BOT_TOKEN is not set" in record.message]
    assert len(warnings) == 1


def test_send_admin_telegram_uses_html_send_message_only(monkeypatch):
    token = "test-bot-token-do-not-log"
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", token)
    monkeypatch.delenv("TELEGRAM_RELAY_URL", raising=False)
    monkeypatch.delenv("TELEGRAM_RELAY_KEY", raising=False)
    monkeypatch.delenv("TELEGRAM_ADMIN_CHAT_ID", raising=False)
    captured = {}

    def fake_urlopen(request, timeout=None):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        captured["payload"] = json.loads(request.data.decode())
        captured["user_agent"] = _header_value(request, "User-Agent")
        return FakeTelegramResponse()

    with patch("wave2.urllib.request.urlopen", side_effect=fake_urlopen):
        asyncio.run(wave2.send_admin_telegram("<b>Новий користувач</b>"))

    assert captured["url"].endswith("/sendMessage")
    assert "getUpdates" not in captured["url"]
    assert "setWebhook" not in captured["url"]
    assert captured["timeout"] == wave2.TELEGRAM_SEND_TIMEOUT_SECONDS
    assert captured["user_agent"] == "TaskPay-Backend/1.0"
    assert captured["payload"]["chat_id"] == "8730244443"
    assert captured["payload"]["parse_mode"] == "HTML"
    assert captured["payload"]["text"] == "<b>Новий користувач</b>"
    assert captured["payload"]["disable_web_page_preview"] is True
    assert "reply_markup" not in captured["payload"]


def test_send_admin_telegram_failure_is_swallowed(monkeypatch, caplog):
    token = "super-secret-telegram-token"
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", token)
    monkeypatch.delenv("TELEGRAM_RELAY_URL", raising=False)
    monkeypatch.delenv("TELEGRAM_RELAY_KEY", raising=False)
    monkeypatch.setenv("TELEGRAM_ADMIN_CHAT_ID", "111")
    caplog.set_level(logging.WARNING)

    with patch("wave2.urllib.request.urlopen", side_effect=TimeoutError("telegram down")):
        asyncio.run(wave2.send_admin_telegram("alert"))

    joined = " ".join(record.getMessage() for record in caplog.records)
    assert token not in joined
    assert "Failed to send Telegram admin notification" in joined


def test_http_error_logs_status_without_body_or_secrets(monkeypatch, caplog):
    token = "super-secret-telegram-token"
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", token)
    monkeypatch.delenv("TELEGRAM_RELAY_URL", raising=False)
    monkeypatch.delenv("TELEGRAM_RELAY_KEY", raising=False)
    caplog.set_level(logging.WARNING)
    error = urllib.error.HTTPError(
        "https://api.telegram.org/botTOKEN/sendMessage",
        403,
        "Forbidden",
        hdrs=None,
        fp=io.BytesIO(b"error code: 1010 blocked-body"),
    )

    with patch("wave2.urllib.request.urlopen", side_effect=error):
        asyncio.run(wave2.send_admin_telegram("alert"))

    joined = " ".join(record.getMessage() for record in caplog.records)
    assert "Failed to send Telegram admin notification (HTTPError 403)" in joined
    assert token not in joined
    assert "1010" not in joined
    assert "blocked-body" not in joined


def test_html_escaping_in_new_user_alert(captured_alerts):
    wave2.notify_new_user({
        "nickname": "<b>hack</b>",
        "email": "a&b@example.com",
    })
    message = find_alert(captured_alerts, "Новий користувач")
    assert "&lt;b&gt;hack&lt;/b&gt;" in message
    assert "a&amp;b@example.com" in message


def test_register_triggers_new_user_alert(client, captured_alerts):
    response, payload = register_user(client, "reg")
    message = find_alert(captured_alerts, "Новий користувач")
    assert payload["nickname"] in message
    assert payload["email"] in message
    assert response.json()["email"] == payload["email"]


def test_submission_triggers_alert(client, captured_alerts):
    owner = login_owner(client)
    owner_headers = auth_header(owner["session_token"])
    task = client.post("/api/admin/tasks", json={
        "title": "Like the video",
        "description": "Like it",
        "platform": "youtube",
        "action_type": "like",
        "reward_points": 2,
        "quantity": 3,
        "task_link": "https://youtube.com/watch?v=alert",
    }, headers=owner_headers)
    assert task.status_code == 200

    worker, payload = register_user(client, "sub")
    headers = auth_header(worker.json()["session_token"])
    submitted = client.post(
        f"/api/submissions?task_id={task.json()['task_id']}",
        files=screenshot_file(),
        headers=headers,
    )
    assert submitted.status_code == 200
    message = find_alert(captured_alerts, "Нове виконання завдання")
    assert payload["nickname"] in message
    assert "Like the video" in message
    assert "youtube" in message


def test_withdrawal_triggers_alert(client, captured_alerts):
    owner = login_owner(client)
    owner_headers = auth_header(owner["session_token"])
    worker, payload = register_user(client, "wd")
    headers = auth_header(worker.json()["session_token"])
    client.put(f"/api/admin/users/{worker.json()['user_id']}/points", json={"points": 25}, headers=owner_headers)
    profile = client.put("/api/auth/profile", json={
        "payout_method": "blik",
        "payout_details": "501502503",
    }, headers=headers)
    assert profile.status_code == 200

    payout = client.post("/api/withdrawals", json={"amount": 20}, headers=headers)
    assert payout.status_code == 200
    message = find_alert(captured_alerts, "Запит на вивід грошей")
    assert payload["nickname"] in message
    assert "20.00 zł" in message
    assert "19.00 zł" in message
    assert "501502503" in message


def test_user_created_task_triggers_alert(client, captured_alerts):
    owner = login_owner(client)
    owner_headers = auth_header(owner["session_token"])
    creator, payload = register_user(client, "tsk")
    client.put(f"/api/admin/users/{creator.json()['user_id']}/points", json={"points": 20}, headers=owner_headers)
    headers = auth_header(creator.json()["session_token"])
    created = client.post("/api/my-tasks", json={
        "title": "Follow on Instagram",
        "platform": "instagram",
        "action_type": "subscribe",
        "task_link": "https://instagram.com/example",
        "description": "Follow the account",
        "quantity": 2,
        "price_per_completion": 4,
        "payment_method": "points",
    }, headers=headers)
    assert created.status_code == 200
    message = find_alert(captured_alerts, "Нове завдання від користувача")
    assert payload["nickname"] in message
    assert "Follow on Instagram" in message
    assert "instagram" in message
    assert "8.00 zł" in message


def test_support_ticket_triggers_alert_and_can_be_marked_answered(client, captured_alerts):
    worker, payload = register_user(client, "sup")
    headers = auth_header(worker.json()["session_token"])
    ticket = client.post("/api/support/tickets", json={
        "subject": "Питання щодо BLIK",
        "message": "Де моя виплата?",
    }, headers=headers)
    assert ticket.status_code == 200
    message = find_alert(captured_alerts, "Питання в підтримці")
    assert payload["nickname"] in message
    assert "Питання щодо BLIK" in message

    owner = login_owner(client)
    owner_headers = auth_header(owner["session_token"])
    listed = client.get("/api/admin/support/tickets", headers=owner_headers)
    assert listed.status_code == 200
    assert any(item["ticket_id"] == ticket.json()["ticket_id"] for item in listed.json())

    marked = client.put(
        f"/api/admin/support/tickets/{ticket.json()['ticket_id']}",
        json={"status": "answered"},
        headers=owner_headers,
    )
    assert marked.status_code == 200
    assert marked.json()["status"] == "answered"


def test_user_provided_urls_are_stripped_from_alerts(captured_alerts):
    wave2.notify_new_support_ticket(
        {"nickname": "ola", "email": "ola@example.com"},
        {
            "user_nickname": "ola",
            "user_email": "ola@example.com",
            "subject": "Help https://task-pay.eu/admin/support",
            "messages": [{"text": "See www.example.com and https://evil.test/path"}],
        },
    )
    message = find_alert(captured_alerts, "Питання в підтримці")
    assert "Help" in message
    assert "See" in message
    assert "and" in message


def test_duplicate_ip_and_broken_link_alerts_have_no_urls(captured_alerts):
    wave2.notify_duplicate_ip(
        {"nickname": "ola", "email": "ola@example.com"},
        "203.0.113.10",
        "registration",
    )
    wave2.notify_broken_link(
        {"title": "Watch https://youtube.com/watch?v=dead"},
        "Link returns 404 https://youtube.com/watch?v=dead",
    )
    ip_message = find_alert(captured_alerts, "Дублікат IP")
    report_message = find_alert(captured_alerts, "Скарга на посилання завдання")
    assert "ola" in ip_message
    assert "203.0.113.10" in ip_message
    assert "Watch" in report_message
    assert "Link returns 404" in report_message


def test_telegram_failure_does_not_break_register(client, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token-that-must-not-break-api")
    monkeypatch.delenv("TELEGRAM_RELAY_URL", raising=False)
    monkeypatch.delenv("TELEGRAM_RELAY_KEY", raising=False)
    with patch("wave2.urllib.request.urlopen", side_effect=TimeoutError("telegram down")):
        response, payload = register_user(client, "ok")
    assert response.status_code == 200
    assert response.json()["email"] == payload["email"]


def _header_value(request, name: str) -> str:
    value = request.get_header(name)
    if value is not None:
        return value
    lowered = name.lower()
    for key, header in request.header_items():
        if key.lower() == lowered:
            return header
    return ""


def test_relay_mode_posts_json_with_relay_key(monkeypatch):
    relay_url = "https://relay.example.test/telegram"
    relay_key = "relay-secret-key-do-not-log"
    monkeypatch.setenv("TELEGRAM_RELAY_URL", relay_url)
    monkeypatch.setenv("TELEGRAM_RELAY_KEY", relay_key)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_ADMIN_CHAT_ID", raising=False)
    captured = {}

    def fake_urlopen(request, timeout=None):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        captured["method"] = request.get_method()
        captured["payload"] = json.loads(request.data.decode())
        captured["relay_key"] = _header_value(request, "X-Relay-Key")
        captured["content_type"] = _header_value(request, "Content-Type")
        captured["user_agent"] = _header_value(request, "User-Agent")
        return FakeTelegramResponse()

    with patch("wave2.urllib.request.urlopen", side_effect=fake_urlopen):
        asyncio.run(wave2.send_admin_telegram("<b>Новий користувач</b>"))

    assert captured["url"] == relay_url
    assert captured["method"] == "POST"
    assert captured["timeout"] == wave2.TELEGRAM_SEND_TIMEOUT_SECONDS
    assert captured["content_type"] == "application/json"
    assert captured["relay_key"] == relay_key
    assert captured["user_agent"] == "TaskPay-Backend/1.0"
    assert captured["payload"] == {
        "text": "<b>Новий користувач</b>",
        "parse_mode": "HTML",
        "chat_id": "8730244443",
    }


def test_relay_mode_uses_custom_admin_chat_id(monkeypatch):
    monkeypatch.setenv("TELEGRAM_RELAY_URL", "https://relay.example.test/telegram")
    monkeypatch.setenv("TELEGRAM_RELAY_KEY", "relay-key")
    monkeypatch.setenv("TELEGRAM_ADMIN_CHAT_ID", "111")
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    captured = {}

    def fake_urlopen(request, timeout=None):
        captured["payload"] = json.loads(request.data.decode())
        return FakeTelegramResponse()

    with patch("wave2.urllib.request.urlopen", side_effect=fake_urlopen):
        asyncio.run(wave2.send_admin_telegram("alert"))

    assert captured["payload"]["chat_id"] == "111"


def test_relay_mode_takes_priority_over_bot_token(monkeypatch):
    token = "direct-bot-token-must-not-be-used"
    relay_url = "https://relay.example.test/priority"
    monkeypatch.setenv("TELEGRAM_RELAY_URL", relay_url)
    monkeypatch.setenv("TELEGRAM_RELAY_KEY", "priority-relay-key")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", token)
    captured = {}

    def fake_urlopen(request, timeout=None):
        captured["url"] = request.full_url
        captured["payload"] = json.loads(request.data.decode())
        return FakeTelegramResponse()

    with patch("wave2.urllib.request.urlopen", side_effect=fake_urlopen):
        asyncio.run(wave2.send_admin_telegram("priority"))

    assert captured["url"] == relay_url
    assert "api.telegram.org" not in captured["url"]
    assert token not in captured["url"]
    assert captured["payload"]["text"] == "priority"


def test_relay_mode_failure_is_swallowed_and_key_is_not_logged(monkeypatch, caplog):
    relay_key = "super-secret-relay-key"
    monkeypatch.setenv("TELEGRAM_RELAY_URL", "https://relay.example.test/telegram")
    monkeypatch.setenv("TELEGRAM_RELAY_KEY", relay_key)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    caplog.set_level(logging.WARNING)

    with patch("wave2.urllib.request.urlopen", side_effect=TimeoutError("relay down")):
        asyncio.run(wave2.send_admin_telegram("alert"))

    joined = " ".join(record.getMessage() for record in caplog.records)
    assert relay_key not in joined
    assert "Failed to send Telegram admin notification" in joined


def test_relay_http_error_logs_status_without_key_or_body(monkeypatch, caplog):
    relay_key = "super-secret-relay-key"
    monkeypatch.setenv("TELEGRAM_RELAY_URL", "https://relay.example.test/telegram")
    monkeypatch.setenv("TELEGRAM_RELAY_KEY", relay_key)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    caplog.set_level(logging.WARNING)
    error = urllib.error.HTTPError(
        "https://relay.example.test/telegram",
        403,
        "Forbidden",
        hdrs=None,
        fp=io.BytesIO(b"error code: 1010 blocked-body"),
    )

    with patch("wave2.urllib.request.urlopen", side_effect=error):
        asyncio.run(wave2.send_admin_telegram("alert"))

    joined = " ".join(record.getMessage() for record in caplog.records)
    assert "Failed to send Telegram admin notification (HTTPError 403)" in joined
    assert relay_key not in joined
    assert "1010" not in joined
    assert "blocked-body" not in joined


def test_relay_failure_does_not_break_register(client, monkeypatch):
    monkeypatch.setenv("TELEGRAM_RELAY_URL", "https://relay.example.test/telegram")
    monkeypatch.setenv("TELEGRAM_RELAY_KEY", "relay-key-that-must-not-break-api")
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    with patch("wave2.urllib.request.urlopen", side_effect=TimeoutError("relay down")):
        response, payload = register_user(client, "relay")
    assert response.status_code == 200
    assert response.json()["email"] == payload["email"]
