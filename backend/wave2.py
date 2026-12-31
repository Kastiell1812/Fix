"""Wave 2 helpers and routes: fees, ledger, check-in, notifications, support, Google auth."""
from __future__ import annotations

import asyncio
import html
import json
import logging
import os
import re
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr

logger = logging.getLogger(__name__)

PAYOUT_FEE = 1.0
BLIK_TASK_FEE = 2.0
DAILY_CHECKIN_BONUS = 0.50
STREAK_BONUS = 1.00
STREAK_BONUS_DAYS = 7
TRUSTED_MIN_APPROVED = 10
TRUSTED_MIN_RATE = 0.8


class GoogleAuthRequest(BaseModel):
    credential: str
    referral_code: Optional[str] = None
    accepted_terms: bool = False


class LinkReportCreate(BaseModel):
    reason: str


class SupportCreate(BaseModel):
    subject: str
    message: str


class SupportReply(BaseModel):
    message: str


class SupportStatusUpdate(BaseModel):
    status: str


class UsersImportPayload(BaseModel):
    users: list[dict]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso_now() -> str:
    return utcnow().isoformat()


def parse_dt(value) -> Optional[datetime]:
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    parsed = datetime.fromisoformat(str(value))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def compute_level(approved_tasks: int) -> str:
    if approved_tasks >= 100:
        return "diamond"
    if approved_tasks >= 50:
        return "legend"
    if approved_tasks >= 20:
        return "gold"
    if approved_tasks >= 10:
        return "active"
    return "newcomer"


DEFAULT_TELEGRAM_ADMIN_CHAT_ID = "8730244443"
TELEGRAM_SEND_TIMEOUT_SECONDS = 4
TELEGRAM_USER_AGENT = "TaskPay-Backend/1.0"
_telegram_missing_token_logged = False
_telegram_background_tasks: set[asyncio.Task] = set()


def telegram_admin_chat_id() -> str:
    return (os.environ.get("TELEGRAM_ADMIN_CHAT_ID") or "").strip() or DEFAULT_TELEGRAM_ADMIN_CHAT_ID


def telegram_relay_url() -> str:
    return (os.environ.get("TELEGRAM_RELAY_URL") or "").strip()


def telegram_relay_key() -> str:
    return (os.environ.get("TELEGRAM_RELAY_KEY") or "").strip()


URL_PATTERN = re.compile(r"(?:https?://|www\.)[^\s<>]+", re.IGNORECASE)


def strip_urls(value) -> str:
    text = "" if value is None else str(value)
    text = URL_PATTERN.sub("", text)
    return re.sub(r"\s+", " ", text).strip()


def escape_html(value) -> str:
    return html.escape("" if value is None else str(value), quote=False)


def clean_detail(value, fallback: str = "—") -> str:
    return escape_html(strip_urls(value) or fallback)


def format_zl(amount) -> str:
    try:
        return f"{float(amount):.2f} zł"
    except (TypeError, ValueError):
        return "— zł"


def user_identity(user: Optional[dict] = None, nickname=None, email=None) -> str:
    source = user or {}
    nick = nickname if nickname is not None else source.get("nickname") or source.get("user_nickname") or "—"
    mail = email if email is not None else source.get("email") or source.get("user_email") or "—"
    return f"{clean_detail(nick)} ({clean_detail(mail)})"


def build_admin_message(title: str, lines: list[str]) -> str:
    body = "\n".join(line for line in lines if line)
    return f"<b>{escape_html(title)}</b>\n{body}"


def notify_new_user(user: dict) -> None:
    notify_admin(build_admin_message(
        "Новий користувач",
        [
            f"Нік: {clean_detail(user.get('nickname'))}",
            f"Email: {clean_detail(user.get('email'))}",
        ],
    ))


def notify_new_submission(user: dict, task: dict, submission: dict) -> None:
    notify_admin(build_admin_message(
        "Нове виконання завдання",
        [
            f"Користувач: {user_identity(user)}",
            f"Завдання: {clean_detail(submission.get('task_title') or task.get('title'))}",
            f"Платформа: {clean_detail(submission.get('platform') or task.get('platform'))}",
        ],
    ))


def notify_new_withdrawal(user: dict, withdrawal: dict) -> None:
    notify_admin(build_admin_message(
        "Запит на вивід грошей",
        [
            f"Користувач: {user_identity(user)}",
            f"Сума: {format_zl(withdrawal.get('amount'))}",
            f"До виплати: {format_zl(withdrawal.get('net_amount'))}",
            f"BLIK: {clean_detail(withdrawal.get('payout_details') or user.get('payout_details'))}",
        ],
    ))


def notify_new_user_task(user: dict, task: dict) -> None:
    payment_method = (task.get("payment_method") or "").strip().lower()
    payment_label = "BLIK" if payment_method == "blik" else "бали"
    amount = task.get("total_payable") if payment_method == "blik" else task.get("budget") or task.get("total_cost")
    lines = [
        f"Автор: {user_identity(user)}",
        f"Назва: {clean_detail(task.get('title'))}",
        f"Платформа: {clean_detail(task.get('platform'))}",
        f"Оплата: {clean_detail(payment_label)}",
        f"Сума: {format_zl(amount)}",
    ]
    if task.get("payment_comment"):
        lines.append(f"Коментар BLIK: {clean_detail(task.get('payment_comment'))}")
    notify_admin(build_admin_message(
        "Нове завдання від користувача",
        lines,
    ))


def notify_new_support_ticket(user: dict, ticket: dict) -> None:
    preview = (ticket.get("messages") or [{}])[0].get("text") or ticket.get("message") or ""
    if len(preview) > 240:
        preview = preview[:237] + "..."
    notify_admin(build_admin_message(
        "Питання в підтримці",
        [
            f"Користувач: {user_identity(user, nickname=ticket.get('user_nickname'), email=ticket.get('user_email'))}",
            f"Тема: {clean_detail(ticket.get('subject'))}",
            f"Повідомлення: {clean_detail(preview)}",
        ],
    ))


def notify_support_reply(user: dict, ticket: dict) -> None:
    notify_admin(build_admin_message(
        "Нова відповідь у підтримці",
        [
            f"Користувач: {user_identity(user, email=ticket.get('user_email'))}",
            f"Тема: {clean_detail(ticket.get('subject'))}",
        ],
    ))


def notify_duplicate_ip(user: dict, ip: str, event: str) -> None:
    notify_admin(build_admin_message(
        "Дублікат IP",
        [
            f"Подія: {clean_detail(event)}",
            f"Користувач: {user_identity(user)}",
            f"IP: {clean_detail(ip)}",
        ],
    ))


def notify_broken_link(task: dict, reason: str) -> None:
    notify_admin(build_admin_message(
        "Скарга на посилання завдання",
        [
            f"Завдання: {clean_detail(task.get('title'))}",
            f"Причина: {clean_detail(reason)}",
        ],
    ))


async def send_admin_telegram(message: str) -> None:
    global _telegram_missing_token_logged
    relay_url = telegram_relay_url()
    token = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    if not relay_url and not token:
        if not _telegram_missing_token_logged:
            logger.warning("Telegram admin notifications skipped: TELEGRAM_BOT_TOKEN is not set")
            _telegram_missing_token_logged = True
        return

    chat_id = telegram_admin_chat_id()
    relay_key = telegram_relay_key() if relay_url else ""

    def _send() -> None:
        if relay_url:
            payload = json.dumps({
                "text": message,
                "parse_mode": "HTML",
                "chat_id": chat_id,
            }).encode()
            request = urllib.request.Request(
                relay_url,
                data=payload,
                headers={
                    "Content-Type": "application/json",
                    "X-Relay-Key": relay_key,
                    "User-Agent": TELEGRAM_USER_AGENT,
                },
                method="POST",
            )
        else:
            payload = json.dumps({
                "chat_id": chat_id,
                "text": message,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            }).encode()
            request = urllib.request.Request(
                f"https://api.telegram.org/bot{token}/sendMessage",
                data=payload,
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": TELEGRAM_USER_AGENT,
                },
                method="POST",
            )
        with urllib.request.urlopen(request, timeout=TELEGRAM_SEND_TIMEOUT_SECONDS) as response:
            response.read()

    try:
        await asyncio.to_thread(_send)
    except urllib.error.HTTPError as exc:
        logger.warning("Failed to send Telegram admin notification (HTTPError %s)", exc.code)
    except Exception as exc:
        logger.warning("Failed to send Telegram admin notification (%s)", type(exc).__name__)


def notify_admin(message: str) -> None:
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        logger.warning("Could not schedule Telegram admin notification")
        return
    task = loop.create_task(send_admin_telegram(message))
    _telegram_background_tasks.add(task)
    task.add_done_callback(_telegram_background_tasks.discard)


async def record_transaction(db, user_id: str, tx_type: str, amount: float, description: str) -> dict:
    user = await db.users.find_one({"user_id": user_id}, {"_id": 0, "points": 1})
    balance_after = float((user or {}).get("points") or 0)
    entry = {
        "transaction_id": f"tx_{uuid.uuid4().hex[:12]}",
        "user_id": user_id,
        "type": tx_type,
        "amount": float(amount),
        "balance_after": balance_after,
        "description": description,
        "created_at": iso_now(),
    }
    await db.transactions.insert_one(entry)
    entry.pop("_id", None)
    return entry


async def create_notification(db, user_id: str, kind: str, title: str, body: str) -> dict:
    entry = {
        "notification_id": f"ntf_{uuid.uuid4().hex[:12]}",
        "user_id": user_id,
        "type": kind,
        "title": title,
        "body": body,
        "read": False,
        "created_at": iso_now(),
    }
    await db.notifications.insert_one(entry)
    entry.pop("_id", None)
    return entry


async def enrich_user_stats(db, user: dict) -> dict:
    approved = await db.submissions.count_documents({"user_id": user["user_id"], "status": "approved"})
    reviewed = await db.submissions.count_documents({
        "user_id": user["user_id"],
        "status": {"$in": ["approved", "rejected"]},
    })
    rate = (approved / reviewed) if reviewed else 0
    user["approved_tasks"] = approved
    user["level"] = compute_level(approved)
    user["gold_nickname"] = approved >= 20
    user["legend"] = approved >= 50
    user["diamond"] = approved >= 100
    user["trusted_worker"] = approved >= TRUSTED_MIN_APPROVED and rate >= TRUSTED_MIN_RATE
    last_checkin = parse_dt(user.get("last_checkin_at"))
    next_checkin = (last_checkin + timedelta(hours=24)).isoformat() if last_checkin else None
    user["next_checkin_at"] = next_checkin
    user["can_checkin"] = not last_checkin or last_checkin + timedelta(hours=24) <= utcnow()
    user["streak_days"] = int(user.get("streak_days") or 0)
    apply_rank_cosmetics(user)
    return user


NICK_STYLE_VALUES = {"auto", "none", "gold", "legend", "crown", "diamond", "crown_diamond"}


def normalize_custom_nick_style(value) -> Optional[str]:
    if value is None:
        return "auto"
    text = str(value).strip().lower()
    if text in {"", "auto"}:
        return "auto"
    if text == "crown":
        return "legend"
    if text in NICK_STYLE_VALUES:
        return text
    return None


def apply_rank_cosmetics(user: dict, leaderboard_rank: Optional[int] = None) -> dict:
    approved = int(user.get("approved_tasks") or 0)
    custom = normalize_custom_nick_style(user.get("custom_nick_style")) or "auto"
    user["custom_nick_style"] = custom

    if custom == "auto":
        if approved >= 100:
            style = "diamond"
        elif approved >= 50:
            style = "legend"
        elif approved >= 20:
            style = "gold"
        else:
            style = "none"
        user["gold_nickname"] = approved >= 20
        user["legend"] = approved >= 50
        user["diamond"] = approved >= 100
    elif custom == "none":
        style = "none"
        user["gold_nickname"] = False
        user["legend"] = False
        user["diamond"] = False
    elif custom == "gold":
        style = "gold"
        user["gold_nickname"] = True
        user["legend"] = False
        user["diamond"] = False
    elif custom == "legend":
        style = "legend"
        user["gold_nickname"] = True
        user["legend"] = True
        user["diamond"] = False
    elif custom == "diamond":
        style = "diamond"
        user["gold_nickname"] = False
        user["legend"] = False
        user["diamond"] = True
    else:
        style = "crown_diamond"
        user["gold_nickname"] = False
        user["legend"] = True
        user["diamond"] = True

    rank = leaderboard_rank if leaderboard_rank is not None else user.get("leaderboard_rank")
    try:
        rank = int(rank) if rank is not None else None
    except (TypeError, ValueError):
        rank = None

    has_crown = (
        style in {"legend", "crown_diamond"}
        or (custom == "auto" and approved >= 50)
        or rank == 1
    )
    user["nick_style"] = style
    user["has_crown"] = bool(has_crown)
    user["crown"] = bool(has_crown)
    user["leaderboard_rank"] = rank
    pin = user.get("leaderboard_pin_rank")
    try:
        pin = int(pin) if pin not in (None, "", False) else None
    except (TypeError, ValueError):
        pin = None
    user["leaderboard_pin_rank"] = pin if pin and 1 <= pin <= 10 else None
    user["leaderboard_hidden"] = bool(user.get("leaderboard_hidden"))
    user["leaderboard_bonus_tasks"] = int(user.get("leaderboard_bonus_tasks") or 0)
    return user


async def _approved_count_maps(db) -> tuple[dict, dict]:
    now = utcnow()
    start = datetime(now.year, now.month, 1, tzinfo=timezone.utc).isoformat()
    monthly_rows = await db.submissions.aggregate([
        {"$match": {"status": "approved", "reviewed_at": {"$gte": start}}},
        {"$group": {"_id": "$user_id", "approved_tasks": {"$sum": 1}}},
    ]).to_list(5000)
    total_rows = await db.submissions.aggregate([
        {"$match": {"status": "approved"}},
        {"$group": {"_id": "$user_id", "approved_tasks": {"$sum": 1}}},
    ]).to_list(5000)
    monthly = {row["_id"]: int(row["approved_tasks"] or 0) for row in monthly_rows}
    total = {row["_id"]: int(row["approved_tasks"] or 0) for row in total_rows}
    return monthly, total


async def build_leaderboard(db) -> list[dict]:
    monthly, total = await _approved_count_maps(db)
    users = await db.users.find({"is_blocked": {"$ne": True}}, {"_id": 0, "password_hash": 0}).to_list(5000)

    pinned_slots: dict[int, dict] = {}
    auto_candidates = []
    for user in users:
        if user.get("leaderboard_hidden"):
            continue
        bonus = int(user.get("leaderboard_bonus_tasks") or 0)
        month_score = int(monthly.get(user["user_id"], 0)) + bonus
        total_score = int(total.get(user["user_id"], 0)) + bonus
        pin = user.get("leaderboard_pin_rank")
        try:
            pin = int(pin) if pin not in (None, "", False) else None
        except (TypeError, ValueError):
            pin = None
        entry = {
            "user": user,
            "month_score": month_score,
            "total_score": total_score,
        }
        if pin and 1 <= pin <= 10 and pin not in pinned_slots:
            pinned_slots[pin] = entry
        else:
            auto_candidates.append(entry)

    auto_candidates.sort(key=lambda item: (-item["month_score"], -item["total_score"], item["user"].get("nickname") or ""))
    auto_candidates = [
        item for item in auto_candidates
        if item["month_score"] > 0 or item["total_score"] > 0
    ]

    ordered = []
    auto_index = 0
    for rank in range(1, 11):
        chosen = pinned_slots.get(rank)
        if not chosen:
            while auto_index < len(auto_candidates):
                candidate = auto_candidates[auto_index]
                auto_index += 1
                if candidate["user"]["user_id"] not in {item["user"]["user_id"] for item in pinned_slots.values()}:
                    chosen = candidate
                    break
        if not chosen:
            continue
        user = await enrich_user_stats(db, dict(chosen["user"]))
        apply_rank_cosmetics(user, rank)
        ordered.append({
            "rank": rank,
            "user_id": user["user_id"],
            "name": user.get("name"),
            "nickname": user.get("nickname"),
            "approved_tasks": chosen["month_score"] or chosen["total_score"],
            "level": user["level"],
            "gold_nickname": user["gold_nickname"],
            "legend": user["legend"],
            "diamond": user.get("diamond"),
            "trusted_worker": user["trusted_worker"],
            "role": user.get("role") or "user",
            "picture": user.get("picture"),
            "crown": user["has_crown"] or rank <= 3 or user["legend"],
            "nick_style": user["nick_style"],
            "has_crown": user["has_crown"] or rank <= 3,
            "custom_nick_style": user.get("custom_nick_style") or "auto",
            "leaderboard_pin_rank": user.get("leaderboard_pin_rank"),
        })
    return ordered


async def leaderboard_rank_map(db) -> dict:
    rows = await build_leaderboard(db)
    return {row["user_id"]: row["rank"] for row in rows}


async def stamp_leaderboard_rank(db, user: dict) -> dict:
    ranks = await leaderboard_rank_map(db)
    return apply_rank_cosmetics(user, ranks.get(user["user_id"]))


async def flag_duplicate_ip(db, user: dict, ip: str, event: str) -> None:
    if not ip or ip == "unknown":
        return
    others = await db.users.count_documents({
        "user_id": {"$ne": user["user_id"]},
        "$or": [
            {"registration_ip": ip},
            {"last_ip": ip},
            {"ip_address": ip},
        ],
    })
    if others:
        notify_duplicate_ip(user, ip, event)


async def bump_streak(db, user_id: str) -> None:
    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not user:
        return
    today = utcnow().date()
    last = parse_dt(user.get("last_streak_date"))
    last_day = last.date() if last else None
    streak = int(user.get("streak_days") or 0)
    if last_day == today:
        return
    if last_day == today - timedelta(days=1):
        streak += 1
    else:
        streak = 1
    await db.users.update_one(
        {"user_id": user_id},
        {"$set": {"streak_days": streak, "last_streak_date": iso_now()}},
    )
    if streak > 0 and streak % STREAK_BONUS_DAYS == 0:
        await db.users.update_one({"user_id": user_id}, {"$inc": {"points": STREAK_BONUS}})
        await record_transaction(db, user_id, "streak_bonus", STREAK_BONUS, f"{streak}-day streak bonus")
        await create_notification(
            db,
            user_id,
            "streak_bonus",
            "Streak bonus",
            f"+{STREAK_BONUS:.2f} zł for a {streak}-day streak",
        )


def verify_google_credential(credential: str) -> dict:
    client_id = (os.environ.get("GOOGLE_CLIENT_ID") or "").strip()
    if not client_id:
        raise HTTPException(status_code=503, detail="Google sign-in is not configured")
    try:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token
        return id_token.verify_oauth2_token(credential, google_requests.Request(), client_id)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid Google credential")


def register_wave2(api_router: APIRouter, ctx: dict) -> None:
    db = ctx["db"]
    get_current_user = ctx["get_current_user"]
    get_admin_user = ctx["get_admin_user"]
    public_user = ctx["public_user"]
    auth_payload = ctx["auth_payload"]
    create_session = ctx["create_session"]
    set_session_cookie = ctx["set_session_cookie"]
    client_ip_from_request = ctx["client_ip_from_request"]
    generate_referral_code = ctx["generate_referral_code"]
    ensure_user_referral_code = ctx["ensure_user_referral_code"]
    hash_password = ctx["hash_password"]
    user_role = ctx["user_role"]

    @api_router.get("/auth/config")
    async def auth_config():
        return {"google_client_id": (os.environ.get("GOOGLE_CLIENT_ID") or "").strip()}

    @api_router.post("/auth/google")
    async def google_login(data: GoogleAuthRequest, response: Response, request: Request):
        info = verify_google_credential(data.credential)
        email = (info.get("email") or "").strip().lower()
        if not email or not info.get("email_verified", True):
            raise HTTPException(status_code=401, detail="Google account email is missing")

        client_ip = client_ip_from_request(request)
        user = await db.users.find_one({"email": email}, {"_id": 0})
        if user:
            if user.get("is_blocked"):
                raise HTTPException(status_code=403, detail="Twoje konto zostało zablokowane")
            updates = {"last_ip": client_ip, "last_login": iso_now()}
            if info.get("picture") and not user.get("picture"):
                updates["picture"] = info.get("picture")
            await db.users.update_one({"user_id": user["user_id"]}, {"$set": updates})
            user = await ensure_user_referral_code({**user, **updates})
            await flag_duplicate_ip(db, user, client_ip, "login")
        else:
            if not data.accepted_terms:
                raise HTTPException(status_code=400, detail="You must accept the Terms of Service")
            referred_by = None
            referral_status = None
            incoming_code = (data.referral_code or "").strip().upper()
            if incoming_code:
                referrer = await db.users.find_one({"referral_code": incoming_code}, {"_id": 0})
                if not referrer:
                    raise HTTPException(status_code=400, detail="Invalid referral code")
                referred_by = referrer["user_id"]
                referral_status = "pending"
            nickname_base = (info.get("name") or email.split("@")[0] or "user").replace(" ", "")[:18] or "user"
            nickname = nickname_base
            if await db.users.find_one({"nickname": nickname}, {"_id": 0}):
                nickname = f"{nickname_base}{uuid.uuid4().hex[:4]}"
            user = {
                "user_id": f"user_{uuid.uuid4().hex[:12]}",
                "email": email,
                "password_hash": hash_password(uuid.uuid4().hex),
                "name": info.get("name") or nickname,
                "nickname": nickname,
                "picture": info.get("picture"),
                "points": 0,
                "payout_method": None,
                "payout_details": None,
                "role": "user",
                "is_blocked": False,
                "ip_address": client_ip,
                "registration_ip": client_ip,
                "last_ip": client_ip,
                "referral_code": generate_referral_code(),
                "referred_by": referred_by,
                "referral_status": referral_status,
                "accepted_terms": True,
                "email_notifications": False,
                "google_sub": info.get("sub"),
                "created_at": iso_now(),
            }
            await db.users.insert_one(user)
            notify_new_user(user)
            await flag_duplicate_ip(db, user, client_ip, "registration")

        session_token = await create_session(user["user_id"])
        set_session_cookie(response, session_token)
        user = await enrich_user_stats(db, user)
        user = await stamp_leaderboard_rank(db, user)
        return auth_payload(user, session_token)

    @api_router.get("/public/stats")
    async def public_stats():
        approved = await db.submissions.count_documents({"status": "approved"})
        paid_cursor = db.withdrawals.aggregate([
            {"$match": {"status": "completed"}},
            {"$group": {"_id": None, "total": {"$sum": {"$ifNull": ["$net_amount", "$amount"]}}}},
        ])
        paid_rows = await paid_cursor.to_list(1)
        users = await db.users.count_documents({})
        return {
            "approved_tasks": approved,
            "total_paid_out": float((paid_rows[0]["total"] if paid_rows else 0) or 0),
            "registered_users": users,
        }

    @api_router.get("/transactions/my")
    async def my_transactions(request: Request):
        user = await get_current_user(request)
        rows = await db.transactions.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", -1).to_list(500)
        return rows

    @api_router.get("/admin/transactions")
    async def admin_transactions(request: Request, user_id: Optional[str] = None):
        await get_admin_user(request)
        query = {"user_id": user_id} if user_id else {}
        rows = await db.transactions.find(query, {"_id": 0}).sort("created_at", -1).to_list(1000)
        return rows

    @api_router.post("/checkin")
    async def daily_checkin(request: Request):
        user = await get_current_user(request)
        last = parse_dt(user.get("last_checkin_at"))
        if last and last + timedelta(hours=24) > utcnow():
            raise HTTPException(status_code=400, detail="Daily bonus already claimed")
        await db.users.update_one(
            {"user_id": user["user_id"]},
            {"$inc": {"points": DAILY_CHECKIN_BONUS}, "$set": {"last_checkin_at": iso_now()}},
        )
        await record_transaction(db, user["user_id"], "daily_checkin", DAILY_CHECKIN_BONUS, "Daily check-in bonus")
        await bump_streak(db, user["user_id"])
        updated = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
        updated = await enrich_user_stats(db, updated)
        updated = await stamp_leaderboard_rank(db, updated)
        return {"bonus": DAILY_CHECKIN_BONUS, "user": public_user(updated)}

    @api_router.get("/leaderboard")
    async def leaderboard(request: Request):
        await get_current_user(request)
        return await build_leaderboard(db)

    @api_router.get("/notifications")
    async def list_notifications(request: Request):
        user = await get_current_user(request)
        rows = await db.notifications.find({"user_id": user["user_id"]}, {"_id": 0}).sort("created_at", -1).to_list(100)
        unread = await db.notifications.count_documents({"user_id": user["user_id"], "read": False})
        return {"items": rows, "unread": unread}

    @api_router.post("/notifications/read")
    async def mark_notifications_read(request: Request):
        user = await get_current_user(request)
        await db.notifications.update_many({"user_id": user["user_id"], "read": False}, {"$set": {"read": True}})
        return {"message": "ok"}

    @api_router.post("/tasks/{task_id}/report")
    async def report_task_link(task_id: str, data: LinkReportCreate, request: Request):
        user = await get_current_user(request)
        task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        reason = (data.reason or "").strip()
        if not reason:
            raise HTTPException(status_code=400, detail="Reason is required")
        report = {
            "report_id": f"rpt_{uuid.uuid4().hex[:12]}",
            "task_id": task_id,
            "task_title": task.get("title"),
            "user_id": user["user_id"],
            "user_email": user.get("email"),
            "reason": reason,
            "created_at": iso_now(),
        }
        await db.link_reports.insert_one(report)
        await db.tasks.update_one({"task_id": task_id}, {"$inc": {"report_count": 1}})
        notify_broken_link(task, reason)
        report.pop("_id", None)
        return report

    @api_router.get("/admin/link-reports")
    async def admin_link_reports(request: Request):
        await get_admin_user(request)
        reports = await db.link_reports.find({}, {"_id": 0}).sort("created_at", -1).to_list(1000)
        grouped = {}
        for report in reports:
            bucket = grouped.setdefault(report["task_id"], {
                "task_id": report["task_id"],
                "task_title": report.get("task_title"),
                "report_count": 0,
                "reasons": [],
            })
            bucket["report_count"] += 1
            bucket["reasons"].append(report.get("reason"))
        tasks = []
        for task_id, item in grouped.items():
            task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
            item["is_active"] = bool(task and task.get("is_active"))
            item["task_link"] = (task or {}).get("task_link")
            tasks.append(item)
        return tasks

    @api_router.put("/admin/tasks/{task_id}/pause")
    async def admin_pause_task(task_id: str, request: Request):
        await get_admin_user(request)
        task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        new_status = not task.get("is_active", True)
        await db.tasks.update_one({"task_id": task_id}, {"$set": {"is_active": new_status}})
        updated = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
        return updated

    @api_router.post("/support/tickets")
    async def create_ticket(data: SupportCreate, request: Request):
        user = await get_current_user(request)
        subject = (data.subject or "").strip()
        message = (data.message or "").strip()
        if not subject or not message:
            raise HTTPException(status_code=400, detail="Subject and message are required")
        ticket = {
            "ticket_id": f"tkt_{uuid.uuid4().hex[:12]}",
            "user_id": user["user_id"],
            "user_email": user.get("email"),
            "user_nickname": user.get("nickname"),
            "subject": subject,
            "status": "open",
            "messages": [{"from": "user", "text": message, "created_at": iso_now()}],
            "created_at": iso_now(),
            "updated_at": iso_now(),
        }
        await db.support_tickets.insert_one(ticket)
        notify_new_support_ticket(user, ticket)
        ticket.pop("_id", None)
        return ticket

    @api_router.get("/support/tickets")
    async def my_tickets(request: Request):
        user = await get_current_user(request)
        rows = await db.support_tickets.find({"user_id": user["user_id"]}, {"_id": 0}).sort("updated_at", -1).to_list(200)
        return rows

    @api_router.post("/support/tickets/{ticket_id}/reply")
    async def reply_ticket(ticket_id: str, data: SupportReply, request: Request):
        user = await get_current_user(request)
        ticket = await db.support_tickets.find_one({"ticket_id": ticket_id}, {"_id": 0})
        if not ticket:
            raise HTTPException(status_code=404, detail="Ticket not found")
        is_staff = user_role(user) in {"admin", "owner"}
        if ticket["user_id"] != user["user_id"] and not is_staff:
            raise HTTPException(status_code=403, detail="Access denied")
        message = (data.message or "").strip()
        if not message:
            raise HTTPException(status_code=400, detail="Message is required")
        sender = "admin" if is_staff and ticket["user_id"] != user["user_id"] else "user"
        next_status = "answered" if sender == "admin" else "open"
        await db.support_tickets.update_one(
            {"ticket_id": ticket_id},
            {
                "$push": {"messages": {"from": sender, "text": message, "created_at": iso_now()}},
                "$set": {"updated_at": iso_now(), "status": next_status},
            },
        )
        if sender == "admin":
            await create_notification(db, ticket["user_id"], "support_reply", "Admin reply", message)
        else:
            notify_support_reply(user, ticket)
        updated = await db.support_tickets.find_one({"ticket_id": ticket_id}, {"_id": 0})
        return updated

    @api_router.get("/admin/support/tickets")
    async def admin_tickets(request: Request):
        await get_admin_user(request)
        rows = await db.support_tickets.find({}, {"_id": 0}).sort("updated_at", -1).to_list(500)
        return rows

    @api_router.put("/admin/support/tickets/{ticket_id}")
    async def admin_update_ticket(ticket_id: str, data: SupportStatusUpdate, request: Request):
        await get_admin_user(request)
        ticket = await db.support_tickets.find_one({"ticket_id": ticket_id}, {"_id": 0})
        if not ticket:
            raise HTTPException(status_code=404, detail="Ticket not found")
        status = (data.status or "").strip().lower()
        if status not in {"open", "answered"}:
            raise HTTPException(status_code=400, detail="Status must be open or answered")
        await db.support_tickets.update_one(
            {"ticket_id": ticket_id},
            {"$set": {"status": status, "updated_at": iso_now()}},
        )
        updated = await db.support_tickets.find_one({"ticket_id": ticket_id}, {"_id": 0})
        return updated

    @api_router.get("/admin/export-users")
    async def export_users(request: Request):
        await get_admin_user(request)
        users = await db.users.find({}, {"_id": 0, "password_hash": 0}).to_list(5000)
        return {"exported_at": iso_now(), "users": users}

    @api_router.post("/admin/import-users")
    async def import_users(data: UsersImportPayload, request: Request):
        actor = await get_admin_user(request)
        created = updated = skipped = 0
        for raw in data.users:
            email = str(raw.get("email") or "").strip().lower()
            if not email:
                skipped += 1
                continue
            incoming_role = str(raw.get("role") or "user")
            existing = await db.users.find_one({"email": email}, {"_id": 0})
            if user_role(actor) != "owner":
                if incoming_role == "owner" or (existing and existing.get("role") == "owner"):
                    skipped += 1
                    continue
            safe = {
                "email": email,
                "name": raw.get("name") or email.split("@")[0],
                "nickname": raw.get("nickname") or email.split("@")[0],
                "points": float(raw.get("points") or 0),
                "role": incoming_role if incoming_role in {"user", "tester", "influencer", "admin", "owner"} else "user",
                "payout_method": raw.get("payout_method"),
                "payout_details": raw.get("payout_details"),
                "is_blocked": bool(raw.get("is_blocked")),
            }
            if existing:
                if user_role(actor) != "owner" and existing.get("role") == "owner":
                    skipped += 1
                    continue
                await db.users.update_one({"user_id": existing["user_id"]}, {"$set": safe})
                updated += 1
            else:
                nickname = safe["nickname"]
                if await db.users.find_one({"nickname": nickname}, {"_id": 0}):
                    nickname = f"{nickname}_{uuid.uuid4().hex[:4]}"
                await db.users.insert_one({
                    "user_id": raw.get("user_id") or f"user_{uuid.uuid4().hex[:12]}",
                    **safe,
                    "nickname": nickname,
                    "password_hash": hash_password(uuid.uuid4().hex),
                    "referral_code": generate_referral_code(),
                    "email_notifications": False,
                    "created_at": iso_now(),
                })
                created += 1
        return {"created": created, "updated": updated, "skipped": skipped}
