from fastapi import FastAPI, APIRouter, HTTPException, UploadFile, File, Request, Response
from fastapi.responses import Response as FastAPIResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from bson.binary import Binary
import os
import logging
from pathlib import Path
from pydantic import BaseModel, ConfigDict, EmailStr, field_validator
from typing import Optional
import uuid
import re
import mimetypes
from datetime import datetime, timezone, timedelta
import bcrypt
import certifi
import aiofiles
from wave3 import link_is_blacklisted, log_audit, register_wave3, seed_starter_promo
from mailer import maybe_auto_notify_task, register_mailer
from wave2 import (
    BLIK_TASK_FEE,
    PAYOUT_FEE,
    apply_rank_cosmetics,
    bump_streak,
    create_notification,
    enrich_user_stats,
    flag_duplicate_ip,
    leaderboard_rank_map,
    notify_new_submission,
    notify_new_user,
    notify_new_user_task,
    notify_new_withdrawal,
    normalize_custom_nick_style,
    record_transaction,
    register_wave2,
)
from pymongo.errors import DuplicateKeyError

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# MongoDB connection (local mongodb:// or Atlas mongodb+srv://)
mongo_url = os.environ.get("MONGO_URL")
db_name = os.environ.get("DB_NAME")
if not mongo_url or not db_name:
    raise RuntimeError("MONGO_URL and DB_NAME environment variables are required")

client_kwargs = {"serverSelectionTimeoutMS": 15000}
if mongo_url.startswith("mongodb+srv://") or "mongodb.net" in mongo_url:
    client_kwargs["tls"] = True
    client_kwargs["tlsCAFile"] = certifi.where()

client = AsyncIOMotorClient(mongo_url, **client_kwargs)
db = client[db_name]

app = FastAPI(title="TaskPay API", docs_url=None, redoc_url=None)

UPLOAD_DIR = ROOT_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/gif",
}

api_router = APIRouter(prefix="/api")

DEFAULT_CORS_ORIGINS = (
    "https://task-pay.eu,https://www.task-pay.eu,"
    "http://localhost:3000,http://127.0.0.1:3000"
)


def parse_cors_origins() -> list[str]:
    raw = os.environ.get("CORS_ORIGINS", DEFAULT_CORS_ORIGINS)
    origins = [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]
    # Credentials cannot be used with a wildcard origin.
    return [origin for origin in origins if origin != "*"] or [
        origin.strip() for origin in DEFAULT_CORS_ORIGINS.split(",")
    ]


def cookie_secure() -> bool:
    return os.environ.get("COOKIE_SECURE", "true").lower() in {"1", "true", "yes"}


def cookie_samesite() -> str:
    default = "none" if cookie_secure() else "lax"
    value = os.environ.get("COOKIE_SAMESITE", default).lower()
    if value not in {"lax", "strict", "none"}:
        return default
    return value


def set_session_cookie(response: Response, session_token: str) -> None:
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=cookie_secure(),
        samesite=cookie_samesite(),
        path="/",
        max_age=7 * 24 * 60 * 60,
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key="session_token",
        path="/",
        secure=cookie_secure(),
        samesite=cookie_samesite(),
        httponly=True,
    )


def public_user(user: dict) -> dict:
    cleaned = dict(user)
    cleaned.pop("password_hash", None)
    cleaned.pop("_id", None)
    cleaned.pop("session_token", None)
    # Existing accounts have no stored consent, so notifications stay off until the user opts in.
    cleaned["email_notifications"] = bool(cleaned.get("email_notifications"))
    return cleaned


async def present_user(user: dict, include_achievements: bool = False) -> dict:
    enriched = await enrich_user_stats(db, dict(user))
    ranks = await leaderboard_rank_map(db)
    apply_rank_cosmetics(enriched, ranks.get(enriched["user_id"]))
    if include_achievements:
        from wave3 import compute_achievements
        enriched["achievements"] = await compute_achievements(db, enriched)
    return public_user(enriched)


def auth_payload(user: dict, session_token: str) -> dict:
    payload = public_user(user)
    payload["session_token"] = session_token
    return payload


# ===================== MODELS =====================

class UserBase(BaseModel):
    model_config = ConfigDict(extra="ignore")
    user_id: str
    email: str
    name: str
    nickname: str
    picture: Optional[str] = None
    points: int = 0
    payout_method: Optional[str] = None  # blik only
    payout_details: Optional[str] = None
    role: str = "user"  # user, tester, influencer, admin, owner
    referral_code: Optional[str] = None
    created_at: datetime


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    name: str
    nickname: str
    referral_code: Optional[str] = None
    accepted_terms: bool = False

    @field_validator("password")
    @classmethod
    def password_min_length(cls, value: str) -> str:
        if len(value) < 6:
            raise ValueError("Password must be at least 6 characters")
        return value

    @field_validator("name", "nickname")
    @classmethod
    def not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field is required")
        return cleaned


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserUpdate(BaseModel):
    name: Optional[str] = None
    nickname: Optional[str] = None
    payout_method: Optional[str] = None
    payout_details: Optional[str] = None
    email_notifications: Optional[bool] = None

    @field_validator("name", "nickname")
    @classmethod
    def strip_optional_text(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field is required")
        return cleaned

    @field_validator("payout_method")
    @classmethod
    def blik_only_payout(cls, value: Optional[str]) -> Optional[str]:
        if value is None or value == "":
            return None
        if value.lower() != "blik":
            raise ValueError("Only BLIK payouts are supported")
        return "blik"

    @field_validator("payout_details")
    @classmethod
    def strip_payout_details(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return value.strip()


class RankStyleUpdate(BaseModel):
    custom_nick_style: Optional[str] = None
    leaderboard_pin_rank: Optional[int] = None
    leaderboard_hidden: Optional[bool] = None
    leaderboard_bonus_tasks: Optional[int] = None


class TaskBase(BaseModel):
    model_config = ConfigDict(extra="ignore")
    task_id: str
    title: str
    description: str
    platform: str
    action_type: Optional[str] = None
    reward_points: int
    quantity: int = 1
    task_link: str
    is_active: bool = True
    created_at: datetime


class TaskCreate(BaseModel):
    title: str
    description: str
    platform: str
    action_type: Optional[str] = None
    reward_points: int
    quantity: int = 1
    task_link: str


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    platform: Optional[str] = None
    action_type: Optional[str] = None
    reward_points: Optional[int] = None
    quantity: Optional[int] = None
    task_link: Optional[str] = None
    is_active: Optional[bool] = None


class UserTaskCreate(BaseModel):
    platform: str
    action_type: str
    task_link: str
    description: str
    quantity: int
    price_per_completion: int
    payment_method: str  # points or blik
    title: Optional[str] = None


class SubmissionBase(BaseModel):
    model_config = ConfigDict(extra="ignore")
    submission_id: str
    user_id: str
    user_nickname: str
    task_id: str
    task_title: str
    screenshot_url: str
    status: str = "pending"  # pending, approved, rejected
    admin_note: Optional[str] = None
    created_at: datetime
    reviewed_at: Optional[datetime] = None


class SubmissionReview(BaseModel):
    status: str  # approved or rejected
    admin_note: Optional[str] = None


class WithdrawalBase(BaseModel):
    model_config = ConfigDict(extra="ignore")
    withdrawal_id: str
    user_id: str
    user_nickname: str
    amount: int
    payout_method: str
    payout_details: str
    status: str = "pending"  # pending, completed, rejected
    admin_note: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


class WithdrawalCreate(BaseModel):
    amount: int


class WithdrawalUpdate(BaseModel):
    status: str  # completed or rejected
    admin_note: Optional[str] = None


class TaskRequestCreate(BaseModel):
    title: str
    description: str
    platform: str
    reward_points: int
    task_link: str
    payment_amount: int


class TaskRequestUpdate(BaseModel):
    status: str  # approved or rejected
    admin_note: Optional[str] = None


class AdminAddPoints(BaseModel):
    points: int
    note: Optional[str] = None


class RoleUpdate(BaseModel):
    role: str


class SiteSettingsUpdate(BaseModel):
    blik_phone: Optional[str] = None
    blik_instructions: Optional[str] = None
    announcement_enabled: Optional[bool] = None
    announcement_text: Optional[str] = None
    maintenance_mode: Optional[bool] = None
    maintenance_message: Optional[str] = None
    enabled_platforms: Optional[list[str]] = None
    show_mascot: Optional[bool] = None
    show_hero_art: Optional[bool] = None
    social_links: Optional[list[dict]] = None
    show_socials_in_footer: Optional[bool] = None
    show_socials_in_profile_header: Optional[bool] = None
    auto_notify_new_tasks: Optional[bool] = None


# ===================== AUTH HELPERS =====================

def extract_bearer_token(request: Request) -> Optional[str]:
    auth_header = request.headers.get("Authorization") or ""
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        return token or None
    return None


def extract_session_token(request: Request) -> Optional[str]:
    """Prefer Authorization Bearer so cross-site mobile browsers can authenticate."""
    return extract_bearer_token(request) or request.cookies.get("session_token")


async def get_current_user(request: Request) -> dict:
    """Get current user from session token (Bearer header or cookie)."""
    session_token = extract_session_token(request)

    if not session_token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    session = await db.user_sessions.find_one({"session_token": session_token}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=401, detail="Invalid session")

    expires_at = session["expires_at"]
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Session expired")

    user = await db.users.find_one({"user_id": session["user_id"]}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    if user.get("is_blocked"):
        raise HTTPException(status_code=403, detail="Twoje konto zostało zablokowane")

    return user


async def get_admin_user(request: Request) -> dict:
    """Admin or owner — full management access."""
    user = await get_current_user(request)
    if user_role(user) not in MANAGER_ROLES:
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


async def get_staff_user(request: Request) -> dict:
    """Tester, influencer, admin, or owner."""
    user = await get_current_user(request)
    if user_role(user) not in STAFF_ROLES:
        raise HTTPException(status_code=403, detail="Staff access required")
    return user


async def get_reviewer_user(request: Request) -> dict:
    """Only admin and owner can approve or reject submissions."""
    user = await get_current_user(request)
    if user_role(user) not in REVIEW_ROLES:
        raise HTTPException(status_code=403, detail="Only admin or owner can review submissions")
    return user


def assert_not_self_target(actor: dict, target_user_id: str, action: str) -> None:
    if target_user_id == actor["user_id"]:
        raise HTTPException(status_code=400, detail=f"You cannot {action} your own account")


def assert_can_manage_target(actor: dict, target: dict) -> None:
    if actor["user_id"] == target["user_id"]:
        raise HTTPException(status_code=400, detail="You cannot manage your own account")
    actor_role = user_role(actor)
    target_role = user_role(target)
    if actor_role == "owner":
        return
    if actor_role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    if target_role == "owner":
        raise HTTPException(status_code=403, detail="Admins cannot manage the owner")
    if target_role not in ADMIN_MANAGED_ROLES:
        raise HTTPException(status_code=403, detail="Admins cannot manage this account")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


async def create_session(user_id: str) -> str:
    session_token = f"sess_{uuid.uuid4().hex}"
    await db.user_sessions.insert_one({
        "user_id": user_id,
        "session_token": session_token,
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    return session_token


VALID_ROLES = ("user", "tester", "influencer", "admin", "owner")
MANAGER_ROLES = {"admin", "owner"}
STAFF_ROLES = {"tester", "influencer", "admin", "owner"}
REVIEW_ROLES = {"admin", "owner"}
ADMIN_MANAGED_ROLES = {"user", "tester", "influencer"}
ADMIN_ASSIGNABLE_ROLES = {"user", "tester", "influencer", "admin"}
PLATFORM_ACTIONS = {
    "youtube": {"like", "comment", "subscribe"},
    "telegram": {"subscribe", "like", "comment"},
    "instagram": {"subscribe", "like", "comment"},
    "tiktok": {"subscribe", "like", "comment"},
    "facebook": {"subscribe", "like", "comment"},
    "znanylekarz": {"review"},
    "google_maps": {"review"},
}
DEFAULT_ENABLED_PLATFORMS = list(PLATFORM_ACTIONS.keys())
SOCIAL_PLATFORMS = {"telegram", "instagram", "tiktok", "youtube", "facebook", "x", "website"}
DEFAULT_SOCIAL_LINKS = [
    {
        "id": "soc_instagram",
        "platform": "instagram",
        "label": "Instagram",
        "url": "https://instagram.com/stroibat_channel",
        "enabled": True,
        "show_in_footer": True,
        "show_in_profile_header": True,
    },
    {
        "id": "soc_telegram",
        "platform": "telegram",
        "label": "Telegram",
        "url": "https://t.me/stroibat_channel",
        "enabled": True,
        "show_in_footer": True,
        "show_in_profile_header": True,
    },
]
MIN_PAYOUT_POINTS = 20
REFERRAL_BONUS_POINTS = 2
GOOGLE_MAPS_HOLD_HOURS = 48


def client_ip_from_request(request: Request) -> str:
    forwarded = (request.headers.get("X-Forwarded-For") or "").strip()
    if forwarded:
        return forwarded.split(",")[0].strip() or "unknown"
    real_ip = (request.headers.get("X-Real-IP") or "").strip()
    if real_ip:
        return real_ip
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def generate_referral_code() -> str:
    return f"TP{uuid.uuid4().hex[:8].upper()}"


def generate_payment_comment() -> str:
    return f"TP-{uuid.uuid4().hex[:6].upper()}"


def normalize_social_links(values) -> list[dict]:
    if values is None:
        return [dict(item) for item in DEFAULT_SOCIAL_LINKS]
    cleaned = []
    for raw in values:
        if not isinstance(raw, dict):
            continue
        platform = str(raw.get("platform") or "").strip().lower()
        url = str(raw.get("url") or "").strip()
        if platform not in SOCIAL_PLATFORMS:
            continue
        if not (url.startswith("http://") or url.startswith("https://")):
            continue
        cleaned.append({
            "id": str(raw.get("id") or f"soc_{uuid.uuid4().hex[:10]}"),
            "platform": platform,
            "label": str(raw.get("label") or platform).strip() or platform,
            "url": url,
            "enabled": bool(raw.get("enabled", True)),
            "show_in_footer": bool(raw.get("show_in_footer", True)),
            "show_in_profile_header": bool(raw.get("show_in_profile_header", True)),
        })
    return cleaned


def validate_social_links_payload(values) -> list[dict]:
    if not isinstance(values, list):
        raise HTTPException(status_code=400, detail="Social links must be a list")
    cleaned = []
    for raw in values:
        if not isinstance(raw, dict):
            raise HTTPException(status_code=400, detail="Each social link must be an object")
        platform = str(raw.get("platform") or "").strip().lower()
        url = str(raw.get("url") or "").strip()
        if platform not in SOCIAL_PLATFORMS:
            raise HTTPException(status_code=400, detail="Unsupported social platform")
        if not (url.startswith("http://") or url.startswith("https://")):
            raise HTTPException(status_code=400, detail="Social link URL must start with http:// or https://")
        cleaned.append({
            "id": str(raw.get("id") or f"soc_{uuid.uuid4().hex[:10]}"),
            "platform": platform,
            "label": str(raw.get("label") or platform).strip() or platform,
            "url": url,
            "enabled": bool(raw.get("enabled", True)),
            "show_in_footer": bool(raw.get("show_in_footer", True)),
            "show_in_profile_header": bool(raw.get("show_in_profile_header", True)),
        })
    return cleaned


def normalize_enabled_platforms(values) -> list[str]:
    if not values:
        return list(DEFAULT_ENABLED_PLATFORMS)
    cleaned = []
    for item in values:
        key = str(item or "").strip().lower()
        if key in PLATFORM_ACTIONS and key not in cleaned:
            cleaned.append(key)
    return cleaned or list(DEFAULT_ENABLED_PLATFORMS)


async def assert_platform_enabled(platform: str) -> None:
    settings = await get_site_settings()
    if platform not in settings["enabled_platforms"]:
        raise HTTPException(status_code=400, detail="This service is currently disabled")


def normalize_platform_action(platform: str, action_type: Optional[str]) -> tuple[str, str]:
    platform_key = (platform or "").strip().lower()
    if platform_key not in PLATFORM_ACTIONS:
        raise HTTPException(status_code=400, detail="Unsupported service")
    allowed = PLATFORM_ACTIONS[platform_key]
    action_key = (action_type or "").strip().lower()
    if not action_key:
        action_key = "review" if allowed == {"review"} else "like"
    if action_key not in allowed:
        # Review-only services (Google Maps, ZnanyLekarz) have a single valid action.
        # The admin task form has no action selector and keeps the default "like",
        # so coerce instead of rejecting the task with 400.
        if allowed == {"review"}:
            action_key = "review"
        else:
            raise HTTPException(status_code=400, detail="Unsupported action for this service")
    return platform_key, action_key


def user_role(user: dict) -> str:
    role = user.get("role") or "user"
    return role if role in VALID_ROLES else "user"


async def ensure_user_referral_code(user: dict) -> dict:
    if user.get("referral_code"):
        return user
    for _ in range(8):
        code = generate_referral_code()
        existing = await db.users.find_one({"referral_code": code}, {"_id": 0})
        if not existing:
            await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"referral_code": code}})
            user["referral_code"] = code
            return user
    raise HTTPException(status_code=500, detail="Could not allocate referral code")


# ===================== HEALTH =====================

@app.get("/health")
@api_router.get("/health")
async def health():
    """Lightweight health check for Render and similar hosts. Keep this cheap."""
    return {"status": "ok"}


@api_router.get("/health/ready")
async def health_ready():
    """Optional readiness probe that pings MongoDB."""
    try:
        await client.admin.command("ping")
        return {"status": "ok", "database": True}
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")


# ===================== AUTH ENDPOINTS =====================

@api_router.post("/auth/register")
async def register(data: UserCreate, response: Response, request: Request):
    if not data.accepted_terms:
        raise HTTPException(status_code=400, detail="You must accept the Terms of Service")

    existing = await db.users.find_one({"email": data.email.lower()}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    existing_nick = await db.users.find_one({"nickname": data.nickname}, {"_id": 0})
    if existing_nick:
        raise HTTPException(status_code=400, detail="Nickname already taken")

    referred_by = None
    referral_status = None
    incoming_code = (data.referral_code or "").strip().upper()
    if incoming_code:
        referrer = await db.users.find_one({"referral_code": incoming_code}, {"_id": 0})
        if not referrer:
            raise HTTPException(status_code=400, detail="Invalid referral code")
        referred_by = referrer["user_id"]
        referral_status = "pending"

    client_ip = client_ip_from_request(request)
    user_id = f"user_{uuid.uuid4().hex[:12]}"
    user = {
        "user_id": user_id,
        "email": data.email.lower(),
        "password_hash": hash_password(data.password),
        "name": data.name,
        "nickname": data.nickname,
        "picture": None,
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
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.users.insert_one(user)
    notify_new_user(user)
    await flag_duplicate_ip(db, user, client_ip, "registration")

    session_token = await create_session(user_id)
    set_session_cookie(response, session_token)
    user = await present_user(user, include_achievements=True)
    return auth_payload(user, session_token)


@api_router.post("/auth/login")
async def login(data: UserLogin, response: Response, request: Request):
    user = await db.users.find_one({"email": data.email.lower()}, {"_id": 0})
    if not user or not verify_password(data.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if user.get("is_blocked"):
        raise HTTPException(status_code=403, detail="Twoje konto zostało zablokowane")

    client_ip = client_ip_from_request(request)
    updates = {"last_ip": client_ip, "last_login": datetime.now(timezone.utc).isoformat()}
    if not user.get("registration_ip"):
        updates["registration_ip"] = user.get("ip_address") or client_ip
    await db.users.update_one({"user_id": user["user_id"]}, {"$set": updates})
    user = await ensure_user_referral_code({**user, **updates})
    await flag_duplicate_ip(db, user, client_ip, "login")

    session_token = await create_session(user["user_id"])
    set_session_cookie(response, session_token)
    user = await present_user(user, include_achievements=True)
    return auth_payload(user, session_token)


@api_router.get("/auth/me")
async def get_me(request: Request):
    user = await get_current_user(request)
    user = await ensure_user_referral_code(user)
    return await present_user(user, include_achievements=True)


@api_router.post("/auth/logout")
async def logout(request: Request, response: Response):
    tokens = {
        token
        for token in (extract_bearer_token(request), request.cookies.get("session_token"))
        if token
    }
    if tokens:
        await db.user_sessions.delete_many({"session_token": {"$in": list(tokens)}})
    clear_session_cookie(response)
    return {"message": "Logged out"}


@api_router.put("/auth/profile")
async def update_profile(data: UserUpdate, request: Request):
    user = await get_current_user(request)
    update_data = {k: v for k, v in data.model_dump().items() if v is not None}

    if "nickname" in update_data:
        nickname = update_data["nickname"]
        existing = await db.users.find_one(
            {
                "nickname": {"$regex": f"^{re.escape(nickname)}$", "$options": "i"},
                "user_id": {"$ne": user["user_id"]},
            },
            {"_id": 0},
        )
        if existing:
            raise HTTPException(status_code=400, detail="Nickname already taken")
        # Keeping the same nickname, including a case-only change, must succeed.
        if nickname.lower() == str(user.get("nickname") or "").lower():
            update_data["nickname"] = nickname

    if update_data.get("payout_details"):
        update_data["payout_method"] = "blik"
    elif update_data.get("payout_method") == "blik" and not (user.get("payout_details") or update_data.get("payout_details")):
        update_data["payout_method"] = "blik"

    if update_data:
        try:
            await db.users.update_one({"user_id": user["user_id"]}, {"$set": update_data})
        except DuplicateKeyError:
            raise HTTPException(status_code=400, detail="Nickname already taken")

    updated = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "password_hash": 0})
    return await present_user(updated, include_achievements=True)


# ===================== TASK ENDPOINTS =====================

@api_router.get("/tasks")
async def get_tasks(request: Request, include_hidden: bool = False):
    user = await get_current_user(request)
    tasks = await db.tasks.find(
        {
            "is_active": True,
            "status": {"$nin": ["pending_payment", "cancelled"]},
        },
        {"_id": 0},
    ).to_list(1000)
    hidden = set(user.get("hidden_task_ids") or [])
    settings = await get_site_settings()
    visible = []
    for task in tasks:
        quantity = int(task.get("quantity") or 0)
        approved = int(task.get("approved_count") or 0)
        if quantity and approved >= quantity:
            continue
        if not include_hidden and task["task_id"] in hidden:
            continue
        if task.get("platform") not in settings["enabled_platforms"]:
            continue
        task["hidden"] = task["task_id"] in hidden
        visible.append(task)
    return visible


@api_router.get("/tasks/{task_id}")
async def get_task(task_id: str, request: Request):
    await get_current_user(request)
    task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    settings = await get_site_settings()
    if task.get("platform") not in settings["enabled_platforms"]:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


# ===================== UPLOADS =====================

@api_router.get("/uploads/{filename}")
async def get_upload(filename: str):
    """Serve screenshots stored in MongoDB, with a disk fallback for older files."""
    stored = await db.uploads.find_one({"filename": filename}, {"_id": 0})
    if stored and stored.get("data") is not None:
        content = stored["data"]
        if isinstance(content, Binary):
            content = bytes(content)
        media_type = stored.get("content_type") or mimetypes.guess_type(filename)[0] or "application/octet-stream"
        return FastAPIResponse(content=content, media_type=media_type)

    filepath = UPLOAD_DIR / filename
    if filepath.is_file() and filepath.resolve().parent == UPLOAD_DIR.resolve():
        content = filepath.read_bytes()
        media_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        return FastAPIResponse(content=content, media_type=media_type)

    raise HTTPException(status_code=404, detail="File not found")


# ===================== SUBMISSION ENDPOINTS =====================

@api_router.post("/submissions")
async def create_submission(
    task_id: str,
    screenshot: UploadFile = File(...),
    request: Request = None,
):
    user = await get_current_user(request)

    task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.get("status") in {"pending_payment", "cancelled"} or not task.get("is_active", True):
        raise HTTPException(status_code=400, detail="This task is paused")

    existing = await db.submissions.find_one({
        "user_id": user["user_id"],
        "task_id": task_id,
    }, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Already submitted for this task")

    content = await screenshot.read()
    if not content:
        raise HTTPException(status_code=400, detail="Screenshot file is empty")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="Screenshot must be 5 MB or smaller")

    content_type = (screenshot.content_type or "").lower()
    original_name = screenshot.filename or "screenshot.png"
    file_ext = original_name.split(".")[-1].lower() if "." in original_name else "png"
    if file_ext == "jpg":
        file_ext = "jpeg"
    guessed = f"image/{file_ext}" if file_ext != "jpeg" else "image/jpeg"
    if content_type not in ALLOWED_IMAGE_TYPES and guessed not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=400, detail="Only image screenshots are allowed")

    filename = f"{uuid.uuid4().hex}.{file_ext if file_ext != 'jpeg' else 'jpg'}"
    stored_type = content_type if content_type in ALLOWED_IMAGE_TYPES else guessed

    await db.uploads.insert_one({
        "filename": filename,
        "content_type": stored_type,
        "data": Binary(content),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "user_id": user["user_id"],
    })

    # Keep a local copy for development convenience; MongoDB is the source of truth.
    try:
        filepath = UPLOAD_DIR / filename
        async with aiofiles.open(filepath, "wb") as f:
            await f.write(content)
    except OSError:
        logger.warning("Could not write local upload copy for %s", filename)

    submission_id = f"sub_{uuid.uuid4().hex[:12]}"
    submitted_at = datetime.now(timezone.utc)
    submission = {
        "submission_id": submission_id,
        "user_id": user["user_id"],
        "user_nickname": user.get("nickname", "Unknown"),
        "task_id": task_id,
        "task_title": task["title"],
        "platform": task.get("platform"),
        "action_type": task.get("action_type"),
        "screenshot_url": f"/api/uploads/{filename}",
        "status": "pending",
        "admin_note": None,
        "created_at": submitted_at.isoformat(),
        "reviewed_at": None,
        "eligible_for_review_at": None,
    }
    if task.get("platform") == "google_maps":
        submission["eligible_for_review_at"] = (
            submitted_at + timedelta(hours=GOOGLE_MAPS_HOLD_HOURS)
        ).isoformat()
    await db.submissions.insert_one(submission)
    notify_new_submission(user, task, submission)
    submission.pop("_id", None)
    return submission


@api_router.get("/submissions/my")
async def get_my_submissions(request: Request):
    user = await get_current_user(request)
    submissions = await db.submissions.find(
        {"user_id": user["user_id"]},
        {"_id": 0},
    ).sort("created_at", -1).to_list(1000)
    return submissions


# ===================== WITHDRAWAL ENDPOINTS =====================

@api_router.post("/withdrawals")
async def create_withdrawal(data: WithdrawalCreate, request: Request):
    user = await get_current_user(request)

    if user["points"] < data.amount:
        raise HTTPException(status_code=400, detail="Insufficient points")

    if data.amount < MIN_PAYOUT_POINTS:
        raise HTTPException(status_code=400, detail="Minimum withdrawal is 20 points")

    if (user.get("payout_method") or "").lower() != "blik" or not user.get("payout_details"):
        raise HTTPException(status_code=400, detail="Please set a BLIK phone number in profile first")

    pending = await db.withdrawals.find_one({
        "user_id": user["user_id"],
        "status": "pending",
    }, {"_id": 0})
    if pending:
        raise HTTPException(status_code=400, detail="You already have a pending withdrawal")

    withdrawal_id = f"wd_{uuid.uuid4().hex[:12]}"
    fee = PAYOUT_FEE
    net_amount = round(float(data.amount) - fee, 2)
    withdrawal = {
        "withdrawal_id": withdrawal_id,
        "user_id": user["user_id"],
        "user_email": user.get("email"),
        "user_nickname": user.get("nickname", "Unknown"),
        "amount": data.amount,
        "fee": fee,
        "net_amount": net_amount,
        "payout_method": user["payout_method"],
        "payout_details": user["payout_details"],
        "status": "pending",
        "admin_note": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "completed_at": None,
    }
    await db.withdrawals.insert_one(withdrawal)

    await db.users.update_one(
        {"user_id": user["user_id"]},
        {"$inc": {"points": -data.amount}},
    )
    await record_transaction(db, user["user_id"], "payout_request", -float(data.amount), f"Payout request {data.amount} zł")
    notify_new_withdrawal(user, withdrawal)

    withdrawal.pop("_id", None)
    return withdrawal


@api_router.get("/withdrawals/my")
async def get_my_withdrawals(request: Request):
    user = await get_current_user(request)
    withdrawals = await db.withdrawals.find(
        {"user_id": user["user_id"]},
        {"_id": 0},
    ).sort("created_at", -1).to_list(1000)
    return withdrawals


# ===================== ADMIN ENDPOINTS =====================

@api_router.get("/admin/tasks")
async def admin_get_tasks(request: Request):
    await get_admin_user(request)
    tasks = await db.tasks.find({}, {"_id": 0}).sort("created_at", -1).to_list(1000)
    return tasks


@api_router.post("/admin/tasks")
async def admin_create_task(data: TaskCreate, request: Request):
    await get_admin_user(request)

    blocked = await link_is_blacklisted(db, data.task_link)
    if blocked:
        raise HTTPException(status_code=400, detail="This task link is blacklisted / Ten link zadania jest zablokowany")
    platform, action_type = normalize_platform_action(data.platform, data.action_type)
    await assert_platform_enabled(platform)
    if data.reward_points < 1:
        raise HTTPException(status_code=400, detail="Price per completion must be at least 1")
    if data.quantity < 1:
        raise HTTPException(status_code=400, detail="Quantity must be at least 1")

    task_id = f"task_{uuid.uuid4().hex[:12]}"
    task = {
        "task_id": task_id,
        "title": data.title,
        "description": data.description,
        "platform": platform,
        "action_type": action_type,
        "reward_points": data.reward_points,
        "quantity": data.quantity,
        "approved_count": 0,
        "task_link": data.task_link,
        "is_active": True,
        "status": "active",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.tasks.insert_one(task)
    task.pop("_id", None)
    notification = await maybe_auto_notify_task(db, task, get_site_settings)
    if notification is not None:
        task["notification"] = notification
        refreshed = await db.tasks.find_one({"task_id": task_id}, {"_id": 0, "notified_at": 1, "last_notification": 1})
        if refreshed:
            task["notified_at"] = refreshed.get("notified_at")
            task["last_notification"] = refreshed.get("last_notification")
    return task


@api_router.put("/admin/tasks/{task_id}")
async def admin_update_task(task_id: str, data: TaskUpdate, request: Request):
    await get_admin_user(request)

    update_data = {k: v for k, v in data.model_dump().items() if v is not None}
    if "platform" in update_data or "action_type" in update_data:
        existing = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
        if not existing:
            raise HTTPException(status_code=404, detail="Task not found")
        platform, action_type = normalize_platform_action(
            update_data.get("platform", existing.get("platform")),
            update_data.get("action_type", existing.get("action_type")),
        )
        update_data["platform"] = platform
        update_data["action_type"] = action_type
    if update_data:
        await db.tasks.update_one({"task_id": task_id}, {"$set": update_data})

    task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@api_router.delete("/admin/tasks/{task_id}")
async def admin_delete_task(task_id: str, request: Request):
    await get_admin_user(request)
    await db.tasks.delete_one({"task_id": task_id})
    return {"message": "Task deleted"}


async def maybe_award_referral(invited_user_id: str) -> None:
    invited = await db.users.find_one({"user_id": invited_user_id}, {"_id": 0})
    if not invited or not invited.get("referred_by"):
        return
    if invited.get("referral_status") in {"awarded", "blocked_duplicate_ip"}:
        return

    approved_count = await db.submissions.count_documents({
        "user_id": invited_user_id,
        "status": "approved",
    })
    if approved_count < 1:
        return

    referrer = await db.users.find_one({"user_id": invited["referred_by"]}, {"_id": 0})
    if not referrer:
        await db.users.update_one(
            {"user_id": invited_user_id},
            {"$set": {"referral_status": "blocked_duplicate_ip"}},
        )
        return

    invited_ips = {
        ip for ip in (invited.get("registration_ip"), invited.get("last_ip"), invited.get("ip_address")) if ip
    }
    referrer_ips = {
        ip for ip in (referrer.get("registration_ip"), referrer.get("last_ip"), referrer.get("ip_address")) if ip
    }
    if invited_ips & referrer_ips:
        await db.users.update_one(
            {"user_id": invited_user_id},
            {"$set": {"referral_status": "blocked_duplicate_ip"}},
        )
        return

    await db.users.update_one(
        {"user_id": referrer["user_id"]},
        {"$inc": {"points": REFERRAL_BONUS_POINTS}},
    )
    await record_transaction(
        db,
        referrer["user_id"],
        "referral_bonus",
        float(REFERRAL_BONUS_POINTS),
        f"Referral bonus for {invited.get('nickname')}",
    )
    await create_notification(
        db,
        referrer["user_id"],
        "referral_bonus",
        "Referral bonus",
        "+2.00 zł",
    )
    await db.users.update_one(
        {"user_id": invited_user_id},
        {"$set": {"referral_status": "awarded"}},
    )
    await db.points_history.insert_one({
        "history_id": f"ph_{uuid.uuid4().hex[:12]}",
        "user_id": referrer["user_id"],
        "user_nickname": referrer.get("nickname"),
        "points_change": REFERRAL_BONUS_POINTS,
        "note": f"Referral bonus for {invited.get('nickname')}",
        "created_at": datetime.now(timezone.utc).isoformat(),
    })


@api_router.get("/admin/submissions")
async def admin_get_submissions(request: Request, status: Optional[str] = None):
    actor = await get_staff_user(request)
    query = {}
    if status:
        query["status"] = status
    if user_role(actor) == "influencer":
        own_tasks = await db.tasks.find(
            {"created_by_user": actor["user_id"]},
            {"_id": 0, "task_id": 1},
        ).to_list(1000)
        query["task_id"] = {"$in": [task["task_id"] for task in own_tasks]}
    submissions = await db.submissions.find(query, {"_id": 0}).sort("created_at", -1).to_list(1000)
    return submissions


@api_router.put("/admin/submissions/{submission_id}")
async def admin_review_submission(submission_id: str, data: SubmissionReview, request: Request):
    await get_reviewer_user(request)

    submission = await db.submissions.find_one({"submission_id": submission_id}, {"_id": 0})
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")

    if submission["status"] != "pending":
        raise HTTPException(status_code=400, detail="Submission already reviewed")

    if data.status not in {"approved", "rejected"}:
        raise HTTPException(status_code=400, detail="Status must be approved or rejected")

    if data.status == "rejected" and not (data.admin_note or "").strip():
        raise HTTPException(status_code=400, detail="Rejection reason is required")

    eligible_at = submission.get("eligible_for_review_at")
    if data.status == "approved" and eligible_at:
        eligible_dt = datetime.fromisoformat(eligible_at)
        if eligible_dt.tzinfo is None:
            eligible_dt = eligible_dt.replace(tzinfo=timezone.utc)
        if eligible_dt > datetime.now(timezone.utc):
            raise HTTPException(
                status_code=400,
                detail="Google Maps reviews can be verified after the 48-hour hold",
            )

    update_data = {
        "status": data.status,
        "admin_note": data.admin_note,
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.submissions.update_one({"submission_id": submission_id}, {"$set": update_data})

    if data.status == "approved":
        task = await db.tasks.find_one({"task_id": submission["task_id"]}, {"_id": 0})
        if task:
            reward = float(task["reward_points"])
            await db.users.update_one(
                {"user_id": submission["user_id"]},
                {"$inc": {"points": reward}},
            )
            await record_transaction(
                db,
                submission["user_id"],
                "task_reward",
                reward,
                f"Approved task: {task.get('title')}",
            )
            await create_notification(
                db,
                submission["user_id"],
                "submission_approved",
                "Submission approved",
                f"+{reward:.2f} zł",
            )
            await bump_streak(db, submission["user_id"])
            approved_count = int(task.get("approved_count") or 0) + 1
            task_update = {"approved_count": approved_count}
            quantity = int(task.get("quantity") or 0)
            if quantity and approved_count >= quantity:
                task_update["is_active"] = False
            await db.tasks.update_one({"task_id": task["task_id"]}, {"$set": task_update})
        await maybe_award_referral(submission["user_id"])
    else:
        await create_notification(
            db,
            submission["user_id"],
            "submission_rejected",
            "Submission rejected",
            data.admin_note or "",
        )

    actor = await get_current_user(request)
    await log_audit(db, actor, f"submission_{data.status}", {"submission_id": submission_id})
    updated = await db.submissions.find_one({"submission_id": submission_id}, {"_id": 0})
    return updated


@api_router.get("/admin/users")
async def admin_get_users(request: Request, duplicates_only: bool = False):
    await get_admin_user(request)
    users = await db.users.find({}, {"_id": 0, "password_hash": 0}).sort("created_at", -1).to_list(1000)
    ip_counts: dict[str, int] = {}
    for user in users:
        ips = {
            ip for ip in (user.get("registration_ip"), user.get("last_ip"), user.get("ip_address")) if ip
        }
        for ip in ips:
            ip_counts[ip] = ip_counts.get(ip, 0) + 1
    ranks = await leaderboard_rank_map(db)
    enriched = []
    for user in users:
        ips = {
            ip for ip in (user.get("registration_ip"), user.get("last_ip"), user.get("ip_address")) if ip
        }
        duplicate = any(ip_counts.get(ip, 0) > 1 for ip in ips)
        user["duplicate_ip"] = duplicate
        user["registration_ip"] = user.get("registration_ip") or user.get("ip_address")
        if duplicates_only and not duplicate:
            continue
        user = await enrich_user_stats(db, user)
        apply_rank_cosmetics(user, ranks.get(user["user_id"]))
        enriched.append(user)
    return enriched


@api_router.get("/admin/withdrawals")
async def admin_get_withdrawals(request: Request, status: Optional[str] = None):
    await get_admin_user(request)
    query = {}
    if status:
        query["status"] = status
    withdrawals = await db.withdrawals.find(query, {"_id": 0}).sort("created_at", -1).to_list(1000)
    return withdrawals


@api_router.put("/admin/withdrawals/{withdrawal_id}")
async def admin_update_withdrawal(withdrawal_id: str, data: WithdrawalUpdate, request: Request):
    await get_admin_user(request)

    withdrawal = await db.withdrawals.find_one({"withdrawal_id": withdrawal_id}, {"_id": 0})
    if not withdrawal:
        raise HTTPException(status_code=404, detail="Withdrawal not found")

    if withdrawal["status"] != "pending":
        raise HTTPException(status_code=400, detail="Withdrawal already processed")

    if data.status not in {"completed", "rejected"}:
        raise HTTPException(status_code=400, detail="Status must be completed or rejected")

    update_data = {
        "status": data.status,
        "admin_note": data.admin_note,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.withdrawals.update_one({"withdrawal_id": withdrawal_id}, {"$set": update_data})

    if data.status == "rejected":
        await db.users.update_one(
            {"user_id": withdrawal["user_id"]},
            {"$inc": {"points": withdrawal["amount"]}},
        )
        await record_transaction(
            db,
            withdrawal["user_id"],
            "payout_refund",
            float(withdrawal["amount"]),
            "Payout rejected, balance restored",
        )
    elif data.status == "completed":
        await create_notification(
            db,
            withdrawal["user_id"],
            "payout_completed",
            "Payout completed",
            f"{withdrawal.get('net_amount', withdrawal['amount'])} zł sent via BLIK",
        )

    actor = await get_current_user(request)
    await log_audit(db, actor, f"payout_{data.status}", {"withdrawal_id": withdrawal_id})
    updated = await db.withdrawals.find_one({"withdrawal_id": withdrawal_id}, {"_id": 0})
    return updated


@api_router.get("/admin/stats")
async def admin_get_stats(request: Request):
    await get_admin_user(request)

    total_users = await db.users.count_documents({})
    total_tasks = await db.tasks.count_documents({"is_active": True})
    pending_submissions = await db.submissions.count_documents({"status": "pending"})
    pending_withdrawals = await db.withdrawals.count_documents({"status": "pending"})
    pending_task_requests = await db.task_requests.count_documents({"status": "pending"})

    return {
        "total_users": total_users,
        "total_tasks": total_tasks,
        "pending_submissions": pending_submissions,
        "pending_withdrawals": pending_withdrawals,
        "pending_task_requests": pending_task_requests,
    }


# ===================== TASK REQUEST ENDPOINTS (User submits task) =====================

@api_router.post("/task-requests")
async def create_task_request(data: TaskRequestCreate, request: Request):
    """Legacy task request endpoint kept for compatibility. New tasks use POST /my-tasks."""
    user = await get_current_user(request)

    if data.payment_amount < 10:
        raise HTTPException(status_code=400, detail="Minimalna kwota to 10 PLN")

    if data.reward_points < 1:
        raise HTTPException(status_code=400, detail="Minimalna nagroda to 1 punkt")

    platform, _action = normalize_platform_action(data.platform, getattr(data, "action_type", None))
    await assert_platform_enabled(platform)

    commission = 1
    net_amount = data.payment_amount - commission

    request_id = f"req_{uuid.uuid4().hex[:12]}"
    task_request = {
        "request_id": request_id,
        "user_id": user["user_id"],
        "user_nickname": user.get("nickname", "Unknown"),
        "title": data.title,
        "description": data.description,
        "platform": data.platform,
        "reward_points": data.reward_points,
        "task_link": data.task_link,
        "payment_amount": data.payment_amount,
        "commission": commission,
        "net_amount": net_amount,
        "status": "pending",
        "admin_note": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "reviewed_at": None,
    }
    await db.task_requests.insert_one(task_request)
    notify_new_user_task(user, {
        "title": task_request.get("title"),
        "platform": task_request.get("platform"),
        "payment_method": "blik",
        "budget": task_request.get("payment_amount"),
        "total_payable": task_request.get("payment_amount"),
        "status": "pending",
    })
    task_request.pop("_id", None)
    return task_request


@api_router.get("/task-requests/my")
async def get_my_task_requests(request: Request):
    """Get user's own task requests"""
    user = await get_current_user(request)
    requests = await db.task_requests.find(
        {"user_id": user["user_id"]},
        {"_id": 0},
    ).sort("created_at", -1).to_list(1000)
    return requests


async def get_site_settings() -> dict:
    stored = await db.settings.find_one({"key": "site"}, {"_id": 0})
    return {
        "blik_phone": (stored or {}).get("blik_phone") or "",
        "blik_instructions": (stored or {}).get("blik_instructions") or "",
        "announcement_enabled": bool((stored or {}).get("announcement_enabled")),
        "announcement_text": (stored or {}).get("announcement_text") or "",
        "maintenance_mode": bool((stored or {}).get("maintenance_mode")),
        "maintenance_message": (stored or {}).get("maintenance_message") or "",
        "enabled_platforms": normalize_enabled_platforms((stored or {}).get("enabled_platforms")),
        "show_mascot": True if stored is None or stored.get("show_mascot") is None else bool(stored.get("show_mascot")),
        "show_hero_art": True if stored is None or stored.get("show_hero_art") is None else bool(stored.get("show_hero_art")),
        "social_links": normalize_social_links(None if stored is None or "social_links" not in stored else stored.get("social_links")),
        "show_socials_in_footer": True if stored is None or stored.get("show_socials_in_footer") is None else bool(stored.get("show_socials_in_footer")),
        "show_socials_in_profile_header": True if stored is None or stored.get("show_socials_in_profile_header") is None else bool(stored.get("show_socials_in_profile_header")),
        "auto_notify_new_tasks": bool((stored or {}).get("auto_notify_new_tasks")),
    }


@api_router.get("/settings")
async def public_settings(request: Request):
    await get_current_user(request)
    return await get_site_settings()


@api_router.get("/settings/public")
async def public_settings_open():
    settings = await get_site_settings()
    return {
        "enabled_platforms": settings["enabled_platforms"],
        "show_mascot": settings["show_mascot"],
        "show_hero_art": settings["show_hero_art"],
        "social_links": settings["social_links"],
        "show_socials_in_footer": settings["show_socials_in_footer"],
        "show_socials_in_profile_header": settings["show_socials_in_profile_header"],
        "announcement_enabled": settings["announcement_enabled"],
        "announcement_text": settings["announcement_text"],
        "maintenance_mode": settings["maintenance_mode"],
        "maintenance_message": settings["maintenance_message"],
    }


@api_router.put("/admin/settings")
async def update_settings(data: SiteSettingsUpdate, request: Request):
    actor = await get_admin_user(request)
    update = {k: v for k, v in data.model_dump().items() if v is not None}
    if ("maintenance_mode" in update or "maintenance_message" in update) and user_role(actor) != "owner":
        raise HTTPException(status_code=403, detail="Only the owner can change maintenance mode")
    if "enabled_platforms" in update:
        cleaned = []
        for item in update["enabled_platforms"]:
            key = str(item or "").strip().lower()
            if key in PLATFORM_ACTIONS and key not in cleaned:
                cleaned.append(key)
        if not cleaned:
            raise HTTPException(status_code=400, detail="At least one platform must stay enabled")
        update["enabled_platforms"] = cleaned
    if "social_links" in update:
        update["social_links"] = validate_social_links_payload(update["social_links"])
    await db.settings.update_one(
        {"key": "site"},
        {"$set": {"key": "site", **update}},
        upsert=True,
    )
    await log_audit(db, actor, "settings_update", update)
    return await get_site_settings()


@api_router.post("/my-tasks")
async def create_user_task(data: UserTaskCreate, request: Request):
    user = await get_current_user(request)
    blocked = await link_is_blacklisted(db, data.task_link)
    if blocked:
        raise HTTPException(status_code=400, detail="This task link is blacklisted / Ten link zadania jest zablokowany")
    platform, action_type = normalize_platform_action(data.platform, data.action_type)
    await assert_platform_enabled(platform)
    if data.quantity < 1:
        raise HTTPException(status_code=400, detail="Quantity must be at least 1")
    if data.price_per_completion < 1:
        raise HTTPException(status_code=400, detail="Price per completion must be at least 1")
    if not (data.task_link or "").strip() or not (data.description or "").strip():
        raise HTTPException(status_code=400, detail="Link and description are required")

    payment_method = (data.payment_method or "").strip().lower()
    if payment_method not in {"points", "blik"}:
        raise HTTPException(status_code=400, detail="Payment method must be points or BLIK")

    budget = data.quantity * data.price_per_completion
    fee = 0.0 if payment_method == "points" else BLIK_TASK_FEE
    total_payable = round(float(budget) + fee, 2)
    title = (data.title or "").strip() or f"{platform} {action_type}"
    task_id = f"task_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc).isoformat()
    task = {
        "task_id": task_id,
        "title": title,
        "description": data.description.strip(),
        "platform": platform,
        "action_type": action_type,
        "reward_points": data.price_per_completion,
        "quantity": data.quantity,
        "approved_count": 0,
        "task_link": data.task_link.strip(),
        "budget": budget,
        "fee": fee,
        "total_cost": budget,
        "total_payable": total_payable,
        "payment_method": payment_method,
        "created_by_user": user["user_id"],
        "created_by_email": user.get("email"),
        "created_by_nickname": user.get("nickname"),
        "created_at": now,
        "is_active": False,
        "status": "pending_payment",
        "report_count": 0,
    }

    if payment_method == "points":
        if user.get("points", 0) < budget:
            raise HTTPException(status_code=400, detail="Insufficient points")
        await db.users.update_one({"user_id": user["user_id"]}, {"$inc": {"points": -budget}})
        await record_transaction(db, user["user_id"], "task_payment_points", -float(budget), f"Task payment: {title}")
        task["is_active"] = True
        task["status"] = "active"
        task["paid_at"] = now
    else:
        task["payment_comment"] = generate_payment_comment()

    await db.tasks.insert_one(task)
    notify_new_user_task(user, task)
    task.pop("_id", None)
    if task.get("status") == "active":
        notification = await maybe_auto_notify_task(db, task, get_site_settings)
        if notification is not None:
            task["notification"] = notification
    settings = await get_site_settings()
    task["blik_phone"] = settings.get("blik_phone") or ""
    task["blik_instructions"] = settings.get("blik_instructions") or ""
    return task


@api_router.get("/admin/blik-payments")
async def admin_blik_payments(request: Request, status: Optional[str] = "pending_payment"):
    await get_admin_user(request)
    query = {"payment_method": "blik"}
    if status:
        query["status"] = status
    tasks = await db.tasks.find(query, {"_id": 0}).sort("created_at", -1).to_list(1000)
    return tasks


@api_router.put("/admin/blik-payments/{task_id}/confirm")
async def admin_confirm_blik_payment(task_id: str, request: Request):
    actor = await get_admin_user(request)
    await log_audit(db, actor, "blik_confirm", {"task_id": task_id})
    task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.get("status") != "pending_payment":
        raise HTTPException(status_code=400, detail="Task is not awaiting BLIK payment")
    await db.tasks.update_one(
        {"task_id": task_id},
        {"$set": {
            "status": "active",
            "is_active": True,
            "paid_at": datetime.now(timezone.utc).isoformat(),
        }},
    )
    updated = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
    notification = await maybe_auto_notify_task(db, updated, get_site_settings)
    if notification is not None and updated is not None:
        updated["notification"] = notification
        refreshed = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
        if refreshed:
            refreshed["notification"] = notification
            return refreshed
    return updated


@api_router.put("/admin/blik-payments/{task_id}/reject")
async def admin_reject_blik_payment(task_id: str, request: Request):
    actor = await get_admin_user(request)
    await log_audit(db, actor, "blik_reject", {"task_id": task_id})
    task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.get("status") != "pending_payment":
        raise HTTPException(status_code=400, detail="Task is not awaiting BLIK payment")
    await db.tasks.update_one(
        {"task_id": task_id},
        {"$set": {"status": "cancelled", "is_active": False}},
    )
    updated = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
    return updated


@api_router.get("/my-tasks")
async def get_my_created_tasks(request: Request):
    """Get tasks created by the current user (approved task requests)"""
    user = await get_current_user(request)
    tasks = await db.tasks.find(
        {"created_by_user": user["user_id"]},
        {"_id": 0},
    ).sort("created_at", -1).to_list(1000)

    for task in tasks:
        completion_count = await db.submissions.count_documents({
            "task_id": task["task_id"],
            "status": "approved",
        })
        pending_count = await db.submissions.count_documents({
            "task_id": task["task_id"],
            "status": "pending",
        })
        task["completions"] = completion_count
        task["pending_submissions"] = pending_count

    return tasks


@api_router.put("/my-tasks/{task_id}/pause")
async def pause_my_task(task_id: str, request: Request):
    """Pause/unpause a task created by the current user"""
    user = await get_current_user(request)

    task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Zadanie nie znalezione")

    if task.get("created_by_user") != user["user_id"]:
        raise HTTPException(status_code=403, detail="To nie jest Twoje zadanie")

    new_status = not task.get("is_active", True)
    await db.tasks.update_one(
        {"task_id": task_id},
        {"$set": {"is_active": new_status}},
    )

    updated_task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
    return updated_task


@api_router.delete("/my-tasks/{task_id}")
async def delete_my_task(task_id: str, request: Request):
    """Delete a task created by the current user"""
    user = await get_current_user(request)

    task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Zadanie nie znalezione")

    if task.get("created_by_user") != user["user_id"]:
        raise HTTPException(status_code=403, detail="To nie jest Twoje zadanie")

    await db.tasks.delete_one({"task_id": task_id})
    return {"message": "Zadanie usunięte"}


@api_router.get("/admin/task-requests")
async def admin_get_task_requests(request: Request, status: Optional[str] = None):
    """Admin gets all task requests"""
    await get_admin_user(request)
    query = {}
    if status:
        query["status"] = status
    requests = await db.task_requests.find(query, {"_id": 0}).sort("created_at", -1).to_list(1000)
    return requests


@api_router.put("/admin/task-requests/{request_id}")
async def admin_review_task_request(request_id: str, data: TaskRequestUpdate, request: Request):
    """Admin approves/rejects task request - if approved, creates actual task"""
    await get_admin_user(request)

    task_request = await db.task_requests.find_one({"request_id": request_id}, {"_id": 0})
    if not task_request:
        raise HTTPException(status_code=404, detail="Task request not found")

    if task_request["status"] != "pending":
        raise HTTPException(status_code=400, detail="Request already reviewed")

    if data.status not in {"approved", "rejected"}:
        raise HTTPException(status_code=400, detail="Status must be approved or rejected")

    update_data = {
        "status": data.status,
        "admin_note": data.admin_note,
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.task_requests.update_one({"request_id": request_id}, {"$set": update_data})

    if data.status == "approved":
        task_id = f"task_{uuid.uuid4().hex[:12]}"
        task = {
            "task_id": task_id,
            "title": task_request["title"],
            "description": task_request["description"],
            "platform": task_request["platform"],
            "reward_points": task_request["reward_points"],
            "task_link": task_request["task_link"],
            "is_active": True,
            "created_by_user": task_request["user_id"],
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.tasks.insert_one(task)

    updated = await db.task_requests.find_one({"request_id": request_id}, {"_id": 0})
    return updated


# ===================== ADMIN USER POINTS MANAGEMENT =====================

@api_router.put("/admin/users/{user_id}/block")
async def admin_block_user(user_id: str, request: Request):
    """Admin or owner blocks/unblocks a user"""
    actor = await get_admin_user(request)
    assert_not_self_target(actor, user_id, "block")

    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    assert_can_manage_target(actor, user)

    new_status = not user.get("is_blocked", False)
    await db.users.update_one(
        {"user_id": user_id},
        {"$set": {"is_blocked": new_status}},
    )

    if new_status:
        await db.user_sessions.delete_many({"user_id": user_id})

    await log_audit(db, actor, "user_block", {"user_id": user_id, "blocked": new_status})
    updated_user = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
    return updated_user


@api_router.put("/admin/users/{user_id}/role")
async def admin_update_user_role(user_id: str, data: RoleUpdate, request: Request):
    actor = await get_admin_user(request)
    assert_not_self_target(actor, user_id, "change the role of")
    target = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not target:
        raise HTTPException(status_code=404, detail="User not found")

    assert_can_manage_target(actor, target)
    new_role = (data.role or "").strip().lower()
    if new_role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="Invalid role")

    actor_role = user_role(actor)
    if actor_role != "owner" and new_role == "owner":
        raise HTTPException(status_code=403, detail="Only the owner can promote a user to owner")
    if actor_role != "owner" and new_role not in ADMIN_ASSIGNABLE_ROLES:
        raise HTTPException(status_code=403, detail="Admins cannot assign this role")

    await db.users.update_one({"user_id": user_id}, {"$set": {"role": new_role}})
    await log_audit(db, actor, "user_role", {"user_id": user_id, "role": new_role})
    updated = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
    return updated


@api_router.delete("/admin/users/{user_id}")
async def admin_delete_user(user_id: str, request: Request):
    actor = await get_admin_user(request)
    assert_not_self_target(actor, user_id, "delete")
    target = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not target:
        raise HTTPException(status_code=404, detail="User not found")

    assert_can_manage_target(actor, target)
    await db.users.delete_one({"user_id": user_id})
    await db.user_sessions.delete_many({"user_id": user_id})
    await log_audit(db, actor, "user_delete", {"user_id": user_id})
    return {"message": "User deleted"}


@api_router.put("/admin/users/{user_id}/points")
async def admin_add_points(user_id: str, data: AdminAddPoints, request: Request):
    """Admin adds/removes points from user"""
    actor = await get_admin_user(request)

    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    await db.users.update_one(
        {"user_id": user_id},
        {"$inc": {"points": data.points}},
    )
    await record_transaction(db, user_id, "admin_adjustment", float(data.points), data.note or "Admin adjustment")

    await db.points_history.insert_one({
        "history_id": f"ph_{uuid.uuid4().hex[:12]}",
        "user_id": user_id,
        "user_nickname": user.get("nickname"),
        "points_change": data.points,
        "note": data.note,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    await log_audit(db, actor, "points_adjusted", {"user_id": user_id, "points": data.points})

    updated_user = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
    return updated_user


def assert_can_set_rank_style(actor: dict, target: dict) -> None:
    actor_role = user_role(actor)
    if actor_role == "owner":
        return
    if actor_role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    if actor["user_id"] == target["user_id"]:
        raise HTTPException(status_code=403, detail="Admins cannot change their own rank style")
    if user_role(target) not in ADMIN_MANAGED_ROLES:
        raise HTTPException(status_code=403, detail="Admins cannot manage this account")


@api_router.put("/admin/users/{user_id}/rank-style")
async def admin_update_rank_style(user_id: str, data: RankStyleUpdate, request: Request):
    actor = await get_admin_user(request)
    target = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    assert_can_set_rank_style(actor, target)

    update = {}
    if data.custom_nick_style is not None:
        style = normalize_custom_nick_style(data.custom_nick_style)
        if style is None:
            raise HTTPException(status_code=400, detail="Invalid nickname style")
        update["custom_nick_style"] = style
    if data.leaderboard_hidden is not None:
        update["leaderboard_hidden"] = bool(data.leaderboard_hidden)
    if data.leaderboard_bonus_tasks is not None:
        update["leaderboard_bonus_tasks"] = int(data.leaderboard_bonus_tasks)
    if "leaderboard_pin_rank" in data.model_fields_set:
        pin = data.leaderboard_pin_rank
        if pin in (None, 0):
            update["leaderboard_pin_rank"] = None
        elif 1 <= int(pin) <= 10:
            pin = int(pin)
            await db.users.update_many(
                {"leaderboard_pin_rank": pin, "user_id": {"$ne": user_id}},
                {"$set": {"leaderboard_pin_rank": None}},
            )
            update["leaderboard_pin_rank"] = pin
        else:
            raise HTTPException(status_code=400, detail="Leaderboard pin must be between 1 and 10")

    if update:
        await db.users.update_one({"user_id": user_id}, {"$set": update})
    await log_audit(db, actor, "rank_updated", {"user_id": user_id, **update})
    updated = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
    return await present_user(updated)


@api_router.get("/admin/users/{user_id}")
async def admin_get_user(user_id: str, request: Request):
    """Admin gets single user details"""
    await get_admin_user(request)
    user = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@api_router.get("/admin/users/{user_id}/history")
async def admin_get_user_points_history(user_id: str, request: Request):
    """Admin gets user's points history"""
    await get_admin_user(request)
    history = await db.points_history.find(
        {"user_id": user_id},
        {"_id": 0},
    ).sort("created_at", -1).to_list(100)
    return history


# ===================== SEED DATA =====================

SAMPLE_TASKS = [
    {
        "title": "Polub film na YouTube",
        "description": "Obejrzyj krótki film i zostaw polubienie. Upewnij się, że jesteś zalogowany na swoim koncie YouTube.",
        "platform": "youtube",
        "action_type": "like",
        "reward_points": 5,
        "quantity": 50,
        "task_link": "https://youtube.com/watch?v=example",
    },
    {
        "title": "Obserwuj konto na TikTok",
        "description": "Zaobserwuj nasze konto na TikTok i zrób screenshot potwierdzający obserwację.",
        "platform": "tiktok",
        "action_type": "subscribe",
        "reward_points": 10,
        "quantity": 50,
        "task_link": "https://tiktok.com/@example",
    },
    {
        "title": "Obserwuj profil na Instagram",
        "description": "Zaobserwuj profil na Instagramie i prześlij screenshot jako dowód.",
        "platform": "instagram",
        "action_type": "subscribe",
        "reward_points": 8,
        "quantity": 50,
        "task_link": "https://instagram.com/example",
    },
    {
        "title": "Dołącz do kanału Telegram",
        "description": "Dołącz do naszego kanału na Telegramie i prześlij screenshot.",
        "platform": "telegram",
        "action_type": "subscribe",
        "reward_points": 7,
        "quantity": 50,
        "task_link": "https://t.me/example",
    },
    {
        "title": "Zostaw opinię w Google Maps",
        "description": "Zostaw pozytywną opinię (min. 4 gwiazdki) na Google Maps dla naszej lokalizacji.",
        "platform": "google_maps",
        "action_type": "review",
        "reward_points": 15,
        "quantity": 50,
        "task_link": "https://maps.google.com/example",
    },
]


async def ensure_indexes() -> None:
    await db.users.create_index("email", unique=True)
    await db.users.create_index("nickname", unique=True)
    await db.users.create_index("user_id", unique=True)
    await db.user_sessions.create_index("session_token", unique=True)
    await db.user_sessions.create_index("user_id")
    await db.tasks.create_index("task_id", unique=True)
    await db.submissions.create_index("submission_id", unique=True)
    await db.withdrawals.create_index("withdrawal_id", unique=True)
    await db.task_requests.create_index("request_id", unique=True)
    await db.uploads.create_index("filename", unique=True)
    await db.users.create_index("referral_code", unique=True, sparse=True)
    await db.tasks.create_index("payment_comment", unique=True, sparse=True)
    await db.settings.create_index("key", unique=True)
    await db.transactions.create_index("transaction_id", unique=True)
    await db.transactions.create_index("user_id")
    await db.notifications.create_index("notification_id", unique=True)
    await db.notifications.create_index("user_id")
    await db.promo_codes.create_index("code", unique=True)
    await db.promo_redemptions.create_index([("code", 1), ("user_id", 1)], unique=True)
    await db.blacklist.create_index("entry_id", unique=True)
    await db.audit_logs.create_index("audit_id", unique=True)
    await db.support_tickets.create_index("ticket_id", unique=True)
    await db.link_reports.create_index("report_id", unique=True)
    await db.email_daily_stats.create_index("date", unique=True)
    await db.users.create_index("email_notifications")


async def ensure_admin_from_env() -> None:
    admin_email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "")
    if not admin_email or not admin_password:
        return

    existing = await db.users.find_one({"email": admin_email}, {"_id": 0})
    if existing:
        updates = {}
        if existing.get("role") != "owner":
            updates["role"] = "owner"
        if not existing.get("referral_code"):
            updates["referral_code"] = generate_referral_code()
        if updates:
            await db.users.update_one({"email": admin_email}, {"$set": updates})
        return

    nickname = os.environ.get("ADMIN_NICKNAME", "admin").strip() or "admin"
    nick_taken = await db.users.find_one({"nickname": nickname}, {"_id": 0})
    if nick_taken:
        nickname = f"{nickname}_{uuid.uuid4().hex[:4]}"

    await db.users.insert_one({
        "user_id": f"user_{uuid.uuid4().hex[:12]}",
        "email": admin_email,
        "password_hash": hash_password(admin_password),
        "name": os.environ.get("ADMIN_NAME", "Administrator"),
        "nickname": nickname,
        "picture": None,
        "points": 0,
        "payout_method": None,
        "payout_details": None,
        "role": "owner",
        "is_blocked": False,
        "email_notifications": False,
        "referral_code": generate_referral_code(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    logger.info("Owner user created from ADMIN_EMAIL")


@api_router.post("/seed")
async def seed_data():
    """Seed sample tasks. Disabled unless ALLOW_SEED=true."""
    if os.environ.get("ALLOW_SEED", "false").lower() not in {"1", "true", "yes"}:
        raise HTTPException(status_code=404, detail="Not found")

    existing_tasks = await db.tasks.count_documents({})
    created = 0
    if existing_tasks == 0:
        sample_tasks = []
        for item in SAMPLE_TASKS:
            sample_tasks.append({
                "task_id": f"task_{uuid.uuid4().hex[:12]}",
                **item,
                "approved_count": 0,
                "is_active": True,
                "status": "active",
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
        await db.tasks.insert_many(sample_tasks)
        created = len(sample_tasks)

    await ensure_admin_from_env()
    return {"message": "Seed data created", "tasks_created": created}


wave_ctx = {
    "db": db,
    "get_current_user": get_current_user,
    "get_admin_user": get_admin_user,
    "public_user": public_user,
    "auth_payload": auth_payload,
    "create_session": create_session,
    "set_session_cookie": set_session_cookie,
    "client_ip_from_request": client_ip_from_request,
    "generate_referral_code": generate_referral_code,
    "ensure_user_referral_code": ensure_user_referral_code,
    "hash_password": hash_password,
    "verify_password": verify_password,
    "user_role": user_role,
    "get_site_settings": get_site_settings,
}
register_wave2(api_router, {
    "db": db,
    "get_current_user": get_current_user,
    "get_admin_user": get_admin_user,
    "public_user": public_user,
    "auth_payload": auth_payload,
    "create_session": create_session,
    "set_session_cookie": set_session_cookie,
    "client_ip_from_request": client_ip_from_request,
    "generate_referral_code": generate_referral_code,
    "ensure_user_referral_code": ensure_user_referral_code,
    "hash_password": hash_password,
    "user_role": user_role,
})
register_wave3(api_router, wave_ctx)
register_mailer(api_router, {
    "db": db,
    "get_admin_user": get_admin_user,
    "log_audit": log_audit,
})

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=parse_cors_origins(),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_db():
    try:
        await client.admin.command("ping")
        await ensure_indexes()
        await ensure_admin_from_env()
        await seed_starter_promo(db)
        async for user in db.users.find(
            {"$or": [{"referral_code": {"$exists": False}}, {"referral_code": None}, {"referral_code": ""}]},
            {"_id": 0, "user_id": 1, "referral_code": 1},
        ):
            await ensure_user_referral_code(user)
        logger.info("Connected to MongoDB database '%s'", db_name)
    except Exception:
        logger.exception("MongoDB startup check failed")
        raise


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("server:app", host="0.0.0.0", port=port)
