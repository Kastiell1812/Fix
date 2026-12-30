"""Transactional email for new-task notifications.

The provider sits behind a small abstraction so Brevo can be swapped later.
Secrets are read from environment variables and never hardcoded.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import html
import logging
import os
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import quote

import requests
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from pymongo import ReturnDocument

logger = logging.getLogger(__name__)

DEFAULT_SITE_URL = "https://task-pay.eu"
DEFAULT_DAILY_LIMIT = 300
DEFAULT_BATCH_SIZE = 10
BREVO_SEND_URL = "https://api.brevo.com/v3/smtp/email"

PLATFORM_LABELS_PL = {
    "youtube": "YouTube",
    "tiktok": "TikTok",
    "instagram": "Instagram",
    "telegram": "Telegram",
    "facebook": "Facebook",
    "google_maps": "Google Maps",
    "znanylekarz": "ZnanyLekarz",
}

# In-memory outbox used when MAIL_PROVIDER=memory (tests / local dry-run).
MEMORY_OUTBOX: list[dict] = []


class MailConfigError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class MailSendError(Exception):
    def __init__(self, message: str, *, limit_hit: bool = False, status_code: Optional[int] = None):
        super().__init__(message)
        self.message = message
        self.limit_hit = limit_hit
        self.status_code = status_code


class NotifyTaskPayload(BaseModel):
    force: bool = False


def utc_today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def site_url() -> str:
    return (os.environ.get("SITE_URL") or os.environ.get("PUBLIC_SITE_URL") or DEFAULT_SITE_URL).rstrip("/")


def public_api_url() -> str:
    return (os.environ.get("PUBLIC_API_URL") or "").rstrip("/")


def mail_from_email() -> str:
    return (os.environ.get("MAIL_FROM_EMAIL") or "").strip()


def mail_from_name() -> str:
    return (os.environ.get("MAIL_FROM_NAME") or "TaskPay").strip() or "TaskPay"


def mail_provider_name() -> str:
    return (os.environ.get("MAIL_PROVIDER") or "brevo").strip().lower() or "brevo"


def daily_limit() -> int:
    raw = (os.environ.get("MAIL_DAILY_LIMIT") or str(DEFAULT_DAILY_LIMIT)).strip()
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_DAILY_LIMIT
    return max(1, value)


def batch_size() -> int:
    raw = (os.environ.get("MAIL_BATCH_SIZE") or str(DEFAULT_BATCH_SIZE)).strip()
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_BATCH_SIZE
    return max(1, min(value, 50))


def unsubscribe_secret() -> bytes:
    explicit = (os.environ.get("UNSUBSCRIBE_SECRET") or "").strip()
    if explicit:
        return explicit.encode("utf-8")
    mongo = os.environ.get("MONGO_URL") or "taskpay-dev"
    return hashlib.sha256(f"taskpay-unsub:{mongo}".encode("utf-8")).digest()


def make_unsubscribe_token(user_id: str) -> str:
    signature = hmac.new(
        unsubscribe_secret(),
        f"unsub:{user_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{user_id}.{signature}"


def parse_unsubscribe_token(token: str) -> Optional[str]:
    raw = (token or "").strip()
    if "." not in raw:
        return None
    user_id, signature = raw.rsplit(".", 1)
    if not user_id or not signature:
        return None
    expected = hmac.new(
        unsubscribe_secret(),
        f"unsub:{user_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return None
    return user_id


def unsubscribe_page_url(token: str) -> str:
    return f"{site_url()}/unsubscribe?token={quote(token, safe='.')}"


def unsubscribe_api_url(token: str) -> str:
    base = public_api_url()
    path = f"/api/email/unsubscribe?token={quote(token, safe='.')}"
    return f"{base}{path}" if base else path


def platform_label(platform: str) -> str:
    key = (platform or "").strip().lower()
    return PLATFORM_LABELS_PL.get(key, platform or "TaskPay")


def mail_config_error() -> Optional[str]:
    provider = mail_provider_name()
    from_email = mail_from_email()
    if provider == "memory":
        if not from_email:
            return (
                "Email is not configured. Set MAIL_FROM_EMAIL (and MAIL_FROM_NAME) "
                "in the Render environment."
            )
        return None
    if provider != "brevo":
        return f"Unknown MAIL_PROVIDER '{provider}'. Use brevo."
    api_key = (os.environ.get("BREVO_API_KEY") or "").strip()
    missing = []
    if not api_key:
        missing.append("BREVO_API_KEY")
    if not from_email:
        missing.append("MAIL_FROM_EMAIL")
    if missing:
        joined = ", ".join(missing)
        return (
            f"Email is not configured. Set {joined} (and MAIL_FROM_NAME) in the Render "
            "environment. Create a free Brevo API key at https://app.brevo.com/settings/keys/api."
        )
    return None


def mail_is_configured() -> bool:
    return mail_config_error() is None


class EmailProvider:
    name = "base"

    def send(
        self,
        *,
        to_email: str,
        to_name: str,
        subject: str,
        html_body: str,
        text_body: str,
        headers: Optional[dict] = None,
    ) -> None:
        raise NotImplementedError


class MemoryEmailProvider(EmailProvider):
    name = "memory"

    def send(
        self,
        *,
        to_email: str,
        to_name: str,
        subject: str,
        html_body: str,
        text_body: str,
        headers: Optional[dict] = None,
    ) -> None:
        MEMORY_OUTBOX.append({
            "to_email": to_email,
            "to_name": to_name,
            "subject": subject,
            "html": html_body,
            "text": text_body,
            "headers": headers or {},
        })


class BrevoEmailProvider(EmailProvider):
    name = "brevo"

    def send(
        self,
        *,
        to_email: str,
        to_name: str,
        subject: str,
        html_body: str,
        text_body: str,
        headers: Optional[dict] = None,
    ) -> None:
        api_key = (os.environ.get("BREVO_API_KEY") or "").strip()
        payload = {
            "sender": {"email": mail_from_email(), "name": mail_from_name()},
            "to": [{"email": to_email, "name": to_name or to_email}],
            "subject": subject,
            "htmlContent": html_body,
            "textContent": text_body,
        }
        if headers:
            payload["headers"] = headers
        try:
            response = requests.post(
                BREVO_SEND_URL,
                json=payload,
                headers={
                    "api-key": api_key,
                    "accept": "application/json",
                    "content-type": "application/json",
                },
                timeout=15,
            )
        except requests.RequestException as exc:
            raise MailSendError(f"Could not reach the email provider: {exc}") from exc

        if response.status_code in {200, 201, 202}:
            return

        body = (response.text or "")[:400]
        limit_hit = response.status_code in {402, 429} or "limit" in body.lower() or "quota" in body.lower()
        if response.status_code == 401:
            raise MailSendError("Brevo rejected the API key. Check BREVO_API_KEY.", status_code=401)
        raise MailSendError(
            f"Email provider error ({response.status_code}): {body or 'request failed'}",
            limit_hit=limit_hit,
            status_code=response.status_code,
        )


def get_email_provider() -> EmailProvider:
    name = mail_provider_name()
    if name == "memory":
        return MemoryEmailProvider()
    return BrevoEmailProvider()


def build_task_email(task: dict, user: dict) -> dict:
    token = make_unsubscribe_token(user["user_id"])
    unsub_url = unsubscribe_page_url(token)
    title = str(task.get("title") or "Nowe zadanie")
    reward = int(task.get("reward_points") or 0)
    platform = platform_label(str(task.get("platform") or ""))
    nickname = str(user.get("nickname") or user.get("name") or "")
    greeting = f"Cześć {nickname}!" if nickname else "Cześć!"
    site = site_url()
    safe_title = html.escape(title)
    safe_platform = html.escape(platform)
    safe_greeting = html.escape(greeting)
    safe_unsub = html.escape(unsub_url, quote=True)
    safe_site = html.escape(site, quote=True)

    subject = f"Nowe zadanie na TaskPay: {title}"
    text_body = (
        f"{greeting}\n\n"
        f"Na TaskPay pojawiło się nowe zadanie.\n\n"
        f"Tytuł: {title}\n"
        f"Nagroda: {reward} pkt (1 pkt = 1 zł)\n"
        f"Platforma: {platform}\n\n"
        f"Otwórz TaskPay: {site}\n\n"
        f"Jeśli nie chcesz dostawać takich e-maili, wypisz się tutaj:\n{unsub_url}\n"
    )
    html_body = f"""<!DOCTYPE html>
<html lang="pl">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(subject)}</title>
</head>
<body style="margin:0;padding:0;background:#fffaf0;font-family:Nunito,Arial,sans-serif;color:#2e2e2e;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#fffaf0;padding:24px 12px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:560px;background:#ffffff;border:2px solid #111111;border-radius:20px;overflow:hidden;">
          <tr>
            <td style="background:#f4b4b4;border-bottom:2px solid #111111;padding:18px 24px;">
              <div style="font-size:22px;font-weight:700;letter-spacing:0.2px;">TaskPay</div>
              <div style="font-size:13px;margin-top:4px;">Nowe zadanie już czeka</div>
            </td>
          </tr>
          <tr>
            <td style="padding:24px;">
              <p style="margin:0 0 12px;font-size:16px;">{safe_greeting}</p>
              <p style="margin:0 0 18px;font-size:15px;line-height:1.5;">Na TaskPay pojawiło się nowe zadanie. Wejdź na stronę i zgarnij nagrodę.</p>
              <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#fff7f7;border:2px solid #111111;border-radius:16px;">
                <tr>
                  <td style="padding:16px 18px;">
                    <div style="font-size:18px;font-weight:700;margin-bottom:8px;">{safe_title}</div>
                    <div style="font-size:14px;margin-bottom:4px;"><strong>Nagroda:</strong> {reward} pkt (1 pkt = 1 zł)</div>
                    <div style="font-size:14px;"><strong>Platforma:</strong> {safe_platform}</div>
                  </td>
                </tr>
              </table>
              <p style="margin:22px 0 8px;text-align:center;">
                <a href="{safe_site}" style="display:inline-block;background:#f4b4b4;color:#111111;text-decoration:none;font-weight:700;border:2px solid #111111;border-radius:14px;padding:12px 22px;">Otwórz TaskPay</a>
              </p>
            </td>
          </tr>
          <tr>
            <td style="padding:0 24px 22px;font-size:12px;line-height:1.5;color:#555555;">
              Dostajesz tę wiadomość, bo włączyłeś powiadomienia e-mail o nowych zadaniach.
              <a href="{safe_unsub}" style="color:#111111;font-weight:700;">Wypisz się jednym kliknięciem</a>.
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""
    api_unsub = unsubscribe_api_url(token)
    headers = {
        "List-Unsubscribe": f"<{api_unsub}>",
        "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
    }
    return {
        "subject": subject,
        "html": html_body,
        "text": text_body,
        "headers": headers,
        "unsubscribe_url": unsub_url,
    }


async def sent_today_count(db) -> int:
    row = await db.email_daily_stats.find_one({"date": utc_today()}, {"_id": 0, "sent": 1})
    return int((row or {}).get("sent") or 0)


async def remaining_quota(db) -> int:
    return max(0, daily_limit() - await sent_today_count(db))


async def reserve_send_slot(db) -> bool:
    today = utc_today()
    limit = daily_limit()
    row = await db.email_daily_stats.find_one_and_update(
        {"date": today},
        {"$inc": {"sent": 1}, "$setOnInsert": {"date": today}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    if int((row or {}).get("sent") or 0) > limit:
        await db.email_daily_stats.update_one({"date": today}, {"$inc": {"sent": -1}})
        return False
    return True


async def release_send_slot(db) -> None:
    await db.email_daily_stats.update_one(
        {"date": utc_today(), "sent": {"$gt": 0}},
        {"$inc": {"sent": -1}},
    )


async def opted_in_recipients(db) -> list[dict]:
    cursor = db.users.find(
        {
            "email_notifications": True,
            "email": {"$exists": True, "$nin": [None, ""]},
            "is_blocked": {"$ne": True},
        },
        {"_id": 0, "user_id": 1, "email": 1, "name": 1, "nickname": 1},
    )
    users = await cursor.to_list(5000)
    recipients = []
    seen = set()
    for user in users:
        email = str(user.get("email") or "").strip().lower()
        if not email or "@" not in email or email in seen:
            continue
        seen.add(email)
        recipients.append({**user, "email": email})
    return recipients


def _send_one(provider: EmailProvider, task: dict, user: dict) -> None:
    content = build_task_email(task, user)
    provider.send(
        to_email=user["email"],
        to_name=str(user.get("nickname") or user.get("name") or ""),
        subject=content["subject"],
        html_body=content["html"],
        text_body=content["text"],
        headers=content["headers"],
    )


async def notify_users_about_task(db, task: dict, *, force: bool = False) -> dict:
    config_error = mail_config_error()
    if config_error:
        raise MailConfigError(config_error)

    if not task or not task.get("task_id"):
        raise HTTPException(status_code=404, detail="Task not found")
    if task.get("status") in {"pending_payment", "cancelled"} or task.get("is_active") is False:
        raise HTTPException(status_code=400, detail="This task is not available yet")

    previous = task.get("notified_at")
    if previous and not force:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "already_notified",
                "message": "Users were already notified about this task. Confirm to send again.",
                "notified_at": previous,
                "last_notification": task.get("last_notification") or {},
            },
        )

    recipients = await opted_in_recipients(db)
    provider = get_email_provider()
    sent = 0
    failed = 0
    skipped = 0
    limit_hit = False
    errors: list[str] = []
    size = batch_size()

    for index in range(0, len(recipients), size):
        batch = recipients[index:index + size]
        if limit_hit:
            skipped += len(batch)
            continue
        for user in batch:
            if limit_hit:
                skipped += 1
                continue
            reserved = await reserve_send_slot(db)
            if not reserved:
                limit_hit = True
                skipped += 1
                continue
            try:
                await asyncio.to_thread(_send_one, provider, task, user)
                sent += 1
            except MailSendError as exc:
                await release_send_slot(db)
                failed += 1
                if exc.message not in errors:
                    errors.append(exc.message)
                if exc.limit_hit:
                    limit_hit = True
                    logger.warning("Email daily limit hit while notifying task %s", task.get("task_id"))
            except Exception as exc:
                await release_send_slot(db)
                failed += 1
                message = str(exc) or "send failed"
                if message not in errors:
                    errors.append(message)
                logger.warning("Failed to email %s about task %s", user.get("email"), task.get("task_id"), exc_info=True)

    notified_at = iso_now()
    summary = {
        "sent": sent,
        "failed": failed,
        "skipped": skipped,
        "recipients": len(recipients),
        "limit_hit": limit_hit,
        "daily_limit": daily_limit(),
        "remaining_today": await remaining_quota(db),
        "notified_at": notified_at,
        "errors": errors[:5],
        "forced": bool(force and previous),
    }
    await db.tasks.update_one(
        {"task_id": task["task_id"]},
        {"$set": {"notified_at": notified_at, "last_notification": summary}},
    )
    return summary


async def maybe_auto_notify_task(db, task: dict, get_site_settings) -> Optional[dict]:
    settings = await get_site_settings()
    if not settings.get("auto_notify_new_tasks"):
        return None
    if not task or task.get("status") in {"pending_payment", "cancelled"} or task.get("is_active") is False:
        return None
    try:
        return await notify_users_about_task(db, task, force=False)
    except MailConfigError as exc:
        logger.warning("Auto-notify skipped: %s", exc.message)
        return {"sent": 0, "failed": 0, "skipped": 0, "error": exc.message, "configured": False}
    except HTTPException as exc:
        logger.warning("Auto-notify skipped for task %s: %s", task.get("task_id"), exc.detail)
        return {"sent": 0, "failed": 0, "skipped": 0, "error": str(exc.detail)}
    except Exception:
        logger.exception("Auto-notify failed for task %s", task.get("task_id"))
        return {"sent": 0, "failed": 0, "skipped": 0, "error": "Auto notification failed"}


def unsubscribe_confirmation_html(*, ok: bool, already: bool = False, invalid: bool = False) -> str:
    if invalid:
        title = "Link jest nieprawidłowy"
        body = "Ten link wypisu jest nieprawidłowy albo wygasł. Zaloguj się na TaskPay i wyłącz powiadomienia w profilu."
    elif already:
        title = "Powiadomienia są już wyłączone"
        body = "Nie będziesz dostawać e-maili o nowych zadaniach. Możesz włączyć je ponownie w profilu na TaskPay."
    elif ok:
        title = "Wypisano z powiadomień"
        body = "Powiadomienia e-mail o nowych zadaniach zostały wyłączone. Możesz włączyć je ponownie w profilu na TaskPay."
    else:
        title = "Nie udało się wypisać"
        body = "Spróbuj ponownie albo wyłącz powiadomienia w profilu na TaskPay."
    site = html.escape(site_url(), quote=True)
    return f"""<!DOCTYPE html>
<html lang="pl">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title)} · TaskPay</title>
</head>
<body style="margin:0;background:#fffaf0;font-family:Nunito,Arial,sans-serif;color:#2e2e2e;">
  <main style="max-width:480px;margin:48px auto;padding:24px;background:#fff;border:2px solid #111;border-radius:20px;">
    <h1 style="font-size:24px;margin:0 0 12px;">{html.escape(title)}</h1>
    <p style="line-height:1.5;">{html.escape(body)}</p>
    <p><a href="{site}" style="color:#111;font-weight:700;">Wróć na TaskPay</a></p>
  </main>
</body>
</html>
"""


async def apply_unsubscribe(db, token: str) -> dict:
    user_id = parse_unsubscribe_token(token)
    if not user_id:
        raise HTTPException(status_code=400, detail="Invalid unsubscribe link")
    user = await db.users.find_one({"user_id": user_id}, {"_id": 0, "user_id": 1, "email_notifications": 1})
    if not user:
        raise HTTPException(status_code=400, detail="Invalid unsubscribe link")
    already = not bool(user.get("email_notifications"))
    if not already:
        await db.users.update_one(
            {"user_id": user_id},
            {"$set": {"email_notifications": False, "email_unsubscribed_at": iso_now()}},
        )
    return {"ok": True, "unsubscribed": True, "already": already}


def register_mailer(api_router: APIRouter, ctx: dict) -> None:
    db = ctx["db"]
    get_admin_user = ctx["get_admin_user"]
    log_audit = ctx.get("log_audit")

    @api_router.get("/admin/mail/status")
    async def admin_mail_status(request: Request):
        await get_admin_user(request)
        error = mail_config_error()
        return {
            "configured": error is None,
            "provider": mail_provider_name(),
            "error": error,
            "daily_limit": daily_limit(),
            "sent_today": await sent_today_count(db),
            "remaining_today": await remaining_quota(db),
            "from_email": mail_from_email(),
            "from_name": mail_from_name(),
        }

    @api_router.post("/admin/tasks/{task_id}/notify")
    async def admin_notify_task(task_id: str, request: Request, data: Optional[NotifyTaskPayload] = None):
        actor = await get_admin_user(request)
        payload = data or NotifyTaskPayload()
        task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        try:
            result = await notify_users_about_task(db, task, force=bool(payload.force))
        except MailConfigError as exc:
            raise HTTPException(status_code=503, detail=exc.message) from exc
        if log_audit:
            await log_audit(db, actor, "task_notify", {"task_id": task_id, **{k: result[k] for k in ("sent", "failed", "skipped", "limit_hit")}})
        return result

    async def _unsubscribe_from_request(request: Request, token: Optional[str] = None) -> dict:
        incoming = (token or request.query_params.get("token") or "").strip()
        if not incoming:
            try:
                form = await request.form()
                incoming = str(form.get("token") or "").strip()
            except Exception:
                incoming = ""
        if not incoming:
            try:
                body = await request.json()
                if isinstance(body, dict):
                    incoming = str(body.get("token") or "").strip()
            except Exception:
                incoming = ""
        return await apply_unsubscribe(db, incoming)

    @api_router.get("/email/unsubscribe")
    async def unsubscribe_get(request: Request, token: Optional[str] = None):
        accept = (request.headers.get("accept") or "").lower()
        wants_html = "text/html" in accept and "application/json" not in accept
        try:
            result = await _unsubscribe_from_request(request, token)
        except HTTPException as exc:
            if wants_html:
                return HTMLResponse(unsubscribe_confirmation_html(ok=False, invalid=True), status_code=exc.status_code)
            raise
        if wants_html:
            return HTMLResponse(unsubscribe_confirmation_html(ok=True, already=bool(result.get("already"))))
        return result

    @api_router.post("/email/unsubscribe")
    async def unsubscribe_post(request: Request, token: Optional[str] = None):
        # RFC 8058 one-click clients POST to the List-Unsubscribe URL.
        result = await _unsubscribe_from_request(request, token)
        accept = (request.headers.get("accept") or "").lower()
        if "text/html" in accept and "application/json" not in accept:
            return HTMLResponse(unsubscribe_confirmation_html(ok=True, already=bool(result.get("already"))))
        return JSONResponse(result)
