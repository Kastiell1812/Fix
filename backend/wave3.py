"""Wave 3 polish: promos, avatars, blacklist, passwords, audit, maintenance."""
from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone
from typing import Optional

from bson.binary import Binary
from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from pydantic import BaseModel

from wave2 import compute_level, enrich_user_stats, iso_now, parse_dt, record_transaction, utcnow

ALLOWED_AVATAR_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp", "image/gif"}
MAX_AVATAR_BYTES = 2 * 1024 * 1024


class PromoRedeem(BaseModel):
    code: str


class PromoCreate(BaseModel):
    code: str
    reward_amount: float
    max_uses: int = 100
    expires_at: Optional[str] = None
    active: bool = True


class PromoUpdate(BaseModel):
    active: Optional[bool] = None
    reward_amount: Optional[float] = None
    max_uses: Optional[int] = None
    expires_at: Optional[str] = None


class BlacklistCreate(BaseModel):
    pattern: str


class PasswordChange(BaseModel):
    current_password: str
    new_password: str


class HideTaskPayload(BaseModel):
    hidden: bool = True


def mask_username(value: str) -> str:
    text = (value or "user").strip() or "user"
    if len(text) == 1:
        return f"{text}***"
    return f"{text[0]}***{text[-1]}"


def relative_time(value: str) -> str:
    created = parse_dt(value)
    if not created:
        return ""
    delta = utcnow() - created
    minutes = int(delta.total_seconds() // 60)
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{minutes}m"
    hours = minutes // 60
    if hours < 24:
        return f"{hours}h"
    return f"{hours // 24}d"


async def log_audit(db, actor: dict, action: str, details: Optional[dict] = None) -> None:
    await db.audit_logs.insert_one({
        "audit_id": f"aud_{uuid.uuid4().hex[:12]}",
        "actor_id": actor.get("user_id"),
        "actor_email": actor.get("email"),
        "actor_role": actor.get("role"),
        "action": action,
        "details": details or {},
        "created_at": iso_now(),
    })


async def seed_starter_promo(db) -> None:
    existing = await db.promo_codes.find_one({"code": "TaskPayPromo"}, {"_id": 0})
    if existing:
        return
    await db.promo_codes.insert_one({
        "code": "TaskPayPromo",
        "reward_amount": 2.0,
        "max_uses": 100,
        "uses": 0,
        "active": True,
        "expires_at": None,
        "created_at": iso_now(),
    })


async def link_is_blacklisted(db, url: str) -> Optional[str]:
    link = (url or "").strip().lower()
    if not link:
        return None
    entries = await db.blacklist.find({}, {"_id": 0}).to_list(500)
    for entry in entries:
        pattern = (entry.get("pattern") or "").strip().lower()
        if pattern and pattern in link:
            return pattern
    return None


async def compute_achievements(db, user: dict) -> list[str]:
    badges = []
    approved = int(user.get("approved_tasks") or 0)
    rejected = await db.submissions.count_documents({"user_id": user["user_id"], "status": "rejected"})
    payouts = await db.withdrawals.count_documents({"user_id": user["user_id"], "status": "completed"})
    invited = await db.users.count_documents({"referred_by": user["user_id"], "referral_status": "awarded"})
    if payouts:
        badges.append("first_payout")
    if invited >= 5:
        badges.append("five_invites")
    if approved >= 20 and rejected == 0:
        badges.append("clean_approvals")
    if user.get("trusted_worker"):
        badges.append("trusted_worker")
    if approved >= 20:
        badges.append("gold")
    if approved >= 50:
        badges.append("legend")
    if approved >= 100:
        badges.append("diamond")
    return badges


def public_profile_payload(user: dict, achievements: list[str]) -> dict:
    return {
        "user_id": user.get("user_id"),
        "name": user.get("name"),
        "nickname": user.get("nickname"),
        "picture": user.get("picture"),
        "role": user.get("role") or "user",
        "level": user.get("level") or compute_level(int(user.get("approved_tasks") or 0)),
        "approved_tasks": user.get("approved_tasks") or 0,
        "gold_nickname": bool(user.get("gold_nickname")),
        "legend": bool(user.get("legend")),
        "diamond": bool(user.get("diamond")),
        "trusted_worker": bool(user.get("trusted_worker")),
        "nick_style": user.get("nick_style") or "none",
        "has_crown": bool(user.get("has_crown")),
        "crown": bool(user.get("crown") or user.get("has_crown")),
        "custom_nick_style": user.get("custom_nick_style") or "auto",
        "leaderboard_rank": user.get("leaderboard_rank"),
        "achievements": achievements,
        "created_at": user.get("created_at"),
    }


def register_wave3(api_router: APIRouter, ctx: dict) -> None:
    db = ctx["db"]
    get_current_user = ctx["get_current_user"]
    get_admin_user = ctx["get_admin_user"]
    public_user = ctx["public_user"]
    hash_password = ctx["hash_password"]
    verify_password = ctx["verify_password"]
    user_role = ctx["user_role"]
    get_site_settings = ctx["get_site_settings"]

    async def get_owner_user(request: Request) -> dict:
        user = await get_current_user(request)
        if user_role(user) != "owner":
            raise HTTPException(status_code=403, detail="Owner access required")
        return user

    @api_router.get("/public/config")
    async def public_config():
        settings = await get_site_settings()
        return {
            "announcement_enabled": bool(settings.get("announcement_enabled")),
            "announcement_text": settings.get("announcement_text") or "",
            "maintenance_mode": bool(settings.get("maintenance_mode")),
            "maintenance_message": settings.get("maintenance_message") or "",
            "enabled_platforms": settings.get("enabled_platforms") or [],
            "show_mascot": bool(settings.get("show_mascot", True)),
            "show_hero_art": bool(settings.get("show_hero_art", True)),
            "social_links": settings.get("social_links") or [],
            "show_socials_in_footer": bool(settings.get("show_socials_in_footer", True)),
            "show_socials_in_profile_header": bool(settings.get("show_socials_in_profile_header", True)),
        }

    @api_router.get("/public/recent-payouts")
    async def recent_payouts():
        rows = await db.withdrawals.find({"status": "completed"}, {"_id": 0}).sort("completed_at", -1).to_list(12)
        result = []
        for row in rows:
            result.append({
                "username": mask_username(row.get("user_nickname") or "user"),
                "net_amount": float(row.get("net_amount") if row.get("net_amount") is not None else max(0, float(row.get("amount") or 0) - 1)),
                "method": "BLIK",
                "relative_time": relative_time(row.get("completed_at") or row.get("created_at")),
            })
        return result

    @api_router.get("/public/profile/{user_id}")
    @api_router.get("/public/users/{user_id}")
    async def public_user_profile(user_id: str):
        user = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        user = await enrich_user_stats(db, user)
        from wave2 import apply_rank_cosmetics, leaderboard_rank_map
        ranks = await leaderboard_rank_map(db)
        apply_rank_cosmetics(user, ranks.get(user["user_id"]))
        achievements = await compute_achievements(db, user)
        return public_profile_payload(user, achievements)

    @api_router.post("/promo/redeem")
    async def redeem_promo(data: PromoRedeem, request: Request):
        user = await get_current_user(request)
        code = (data.code or "").strip()
        promo = await db.promo_codes.find_one({"code": code}, {"_id": 0})
        if not promo or not promo.get("active"):
            raise HTTPException(status_code=400, detail="Invalid or inactive promo code")
        expires = parse_dt(promo.get("expires_at"))
        if expires and expires < utcnow():
            raise HTTPException(status_code=400, detail="Promo code has expired")
        if int(promo.get("uses") or 0) >= int(promo.get("max_uses") or 0):
            raise HTTPException(status_code=400, detail="Promo code has no uses left")
        already = await db.promo_redemptions.find_one({"code": code, "user_id": user["user_id"]}, {"_id": 0})
        if already:
            raise HTTPException(status_code=400, detail="Promo code already redeemed")
        reward = float(promo.get("reward_amount") or 0)
        await db.users.update_one({"user_id": user["user_id"]}, {"$inc": {"points": reward}})
        await db.promo_codes.update_one({"code": code}, {"$inc": {"uses": 1}})
        await db.promo_redemptions.insert_one({
            "redemption_id": f"prd_{uuid.uuid4().hex[:12]}",
            "code": code,
            "user_id": user["user_id"],
            "reward_amount": reward,
            "created_at": iso_now(),
        })
        await record_transaction(db, user["user_id"], "promo_redeem", reward, f"Promo code {code}")
        updated = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
        updated = await enrich_user_stats(db, updated)
        from wave2 import stamp_leaderboard_rank
        updated = await stamp_leaderboard_rank(db, updated)
        return {"reward": reward, "user": public_user(updated)}

    @api_router.get("/admin/promo-codes")
    async def list_promos(request: Request):
        await get_admin_user(request)
        return await db.promo_codes.find({}, {"_id": 0}).sort("created_at", -1).to_list(500)

    @api_router.post("/admin/promo-codes")
    async def create_promo(data: PromoCreate, request: Request):
        actor = await get_admin_user(request)
        code = (data.code or "").strip()
        if not code:
            raise HTTPException(status_code=400, detail="Code is required")
        if await db.promo_codes.find_one({"code": code}, {"_id": 0}):
            raise HTTPException(status_code=400, detail="Promo code already exists")
        doc = {
            "code": code,
            "reward_amount": float(data.reward_amount),
            "max_uses": int(data.max_uses),
            "uses": 0,
            "active": bool(data.active),
            "expires_at": data.expires_at,
            "created_at": iso_now(),
        }
        await db.promo_codes.insert_one(doc)
        await log_audit(db, actor, "promo_create", {"code": code})
        doc.pop("_id", None)
        return doc

    @api_router.put("/admin/promo-codes/{code}")
    async def update_promo(code: str, data: PromoUpdate, request: Request):
        actor = await get_admin_user(request)
        update = {k: v for k, v in data.model_dump().items() if v is not None}
        result = await db.promo_codes.update_one({"code": code}, {"$set": update})
        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Promo code not found")
        await log_audit(db, actor, "promo_update", {"code": code, **update})
        return await db.promo_codes.find_one({"code": code}, {"_id": 0})

    @api_router.delete("/admin/promo-codes/{code}")
    async def delete_promo(code: str, request: Request):
        actor = await get_admin_user(request)
        await db.promo_codes.delete_one({"code": code})
        await log_audit(db, actor, "promo_delete", {"code": code})
        return {"message": "deleted"}

    @api_router.post("/profile/avatar")
    async def upload_avatar(request: Request, avatar: UploadFile = File(...)):
        user = await get_current_user(request)
        content = await avatar.read()
        if not content:
            raise HTTPException(status_code=400, detail="Avatar file is empty")
        if len(content) > MAX_AVATAR_BYTES:
            raise HTTPException(status_code=400, detail="Avatar must be 2 MB or smaller")
        content_type = (avatar.content_type or "").lower()
        if content_type not in ALLOWED_AVATAR_TYPES:
            raise HTTPException(status_code=400, detail="Only image avatars are allowed")
        filename = f"avatar_{user['user_id']}_{uuid.uuid4().hex[:8]}"
        await db.uploads.update_one(
            {"filename": filename},
            {"$set": {
                "filename": filename,
                "content_type": content_type,
                "data": Binary(content),
                "created_at": iso_now(),
                "user_id": user["user_id"],
            }},
            upsert=True,
        )
        picture = f"/api/uploads/{filename}"
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"picture": picture}})
        updated = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
        updated = await enrich_user_stats(db, updated)
        from wave2 import apply_rank_cosmetics, leaderboard_rank_map
        ranks = await leaderboard_rank_map(db)
        apply_rank_cosmetics(updated, ranks.get(updated["user_id"]))
        return public_user(updated)

    @api_router.delete("/profile/avatar")
    async def delete_avatar(request: Request):
        user = await get_current_user(request)
        picture = user.get("picture") or ""
        if picture.startswith("/api/uploads/"):
            await db.uploads.delete_one({"filename": picture.rsplit("/", 1)[-1]})
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"picture": None}})
        updated = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
        updated = await enrich_user_stats(db, updated)
        from wave2 import stamp_leaderboard_rank
        updated = await stamp_leaderboard_rank(db, updated)
        return public_user(updated)

    @api_router.get("/admin/blacklist")
    async def list_blacklist(request: Request):
        await get_admin_user(request)
        return await db.blacklist.find({}, {"_id": 0}).sort("created_at", -1).to_list(500)

    @api_router.post("/admin/blacklist")
    async def add_blacklist(data: BlacklistCreate, request: Request):
        actor = await get_admin_user(request)
        pattern = (data.pattern or "").strip().lower()
        if not pattern:
            raise HTTPException(status_code=400, detail="Pattern is required")
        doc = {"entry_id": f"bl_{uuid.uuid4().hex[:10]}", "pattern": pattern, "created_at": iso_now()}
        await db.blacklist.insert_one(doc)
        await log_audit(db, actor, "blacklist_add", {"pattern": pattern})
        doc.pop("_id", None)
        return doc

    @api_router.delete("/admin/blacklist/{entry_id}")
    async def delete_blacklist(entry_id: str, request: Request):
        actor = await get_admin_user(request)
        await db.blacklist.delete_one({"entry_id": entry_id})
        await log_audit(db, actor, "blacklist_delete", {"entry_id": entry_id})
        return {"message": "deleted"}

    @api_router.post("/auth/change-password")
    async def change_password(data: PasswordChange, request: Request):
        user = await get_current_user(request)
        if not verify_password(data.current_password, user.get("password_hash", "")):
            raise HTTPException(status_code=400, detail="Current password is incorrect")
        if len(data.new_password or "") < 6:
            raise HTTPException(status_code=400, detail="Password must be at least 6 characters")
        await db.users.update_one(
            {"user_id": user["user_id"]},
            {"$set": {"password_hash": hash_password(data.new_password)}},
        )
        return {"message": "Password updated"}

    @api_router.post("/admin/users/{user_id}/reset-password")
    async def reset_password(user_id: str, request: Request):
        actor = await get_admin_user(request)
        target = await db.users.find_one({"user_id": user_id}, {"_id": 0})
        if not target:
            raise HTTPException(status_code=404, detail="User not found")
        if user_role(actor) != "owner" and user_role(target) == "owner":
            raise HTTPException(status_code=403, detail="Admins cannot reset the owner password")
        temp = secrets.token_urlsafe(8)
        await db.users.update_one({"user_id": user_id}, {"$set": {"password_hash": hash_password(temp)}})
        await log_audit(db, actor, "password_reset", {"user_id": user_id})
        return {"temporary_password": temp}

    @api_router.post("/tasks/{task_id}/hide")
    async def hide_task(task_id: str, data: HideTaskPayload, request: Request):
        user = await get_current_user(request)
        hidden = list(user.get("hidden_task_ids") or [])
        if data.hidden and task_id not in hidden:
            hidden.append(task_id)
        if not data.hidden:
            hidden = [item for item in hidden if item != task_id]
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"hidden_task_ids": hidden}})
        return {"hidden_task_ids": hidden}

    @api_router.get("/admin/audit-logs")
    async def audit_logs(request: Request):
        await get_owner_user(request)
        return await db.audit_logs.find({}, {"_id": 0}).sort("created_at", -1).to_list(500)

    @api_router.put("/admin/maintenance")
    async def update_maintenance(request: Request):
        actor = await get_owner_user(request)
        payload = await request.json()
        update = {
            "maintenance_mode": bool(payload.get("maintenance_mode")),
            "maintenance_message": str(payload.get("maintenance_message") or ""),
        }
        await db.settings.update_one({"key": "site"}, {"$set": {"key": "site", **update}}, upsert=True)
        await log_audit(db, actor, "maintenance_update", update)
        return await get_site_settings()
