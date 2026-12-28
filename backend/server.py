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
import mimetypes
from datetime import datetime, timezone, timedelta
import bcrypt
import certifi
import aiofiles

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
    return cleaned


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
    payout_method: Optional[str] = None  # blik, paypal, revolut
    payout_details: Optional[str] = None
    role: str = "user"  # user or admin
    created_at: datetime


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    name: str
    nickname: str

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


class TaskBase(BaseModel):
    model_config = ConfigDict(extra="ignore")
    task_id: str
    title: str
    description: str
    platform: str  # youtube, tiktok, instagram, telegram, google_maps
    reward_points: int
    task_link: str
    is_active: bool = True
    created_at: datetime


class TaskCreate(BaseModel):
    title: str
    description: str
    platform: str
    reward_points: int
    task_link: str


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    platform: Optional[str] = None
    reward_points: Optional[int] = None
    task_link: Optional[str] = None
    is_active: Optional[bool] = None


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
    payment_amount: int  # How much user wants to pay (min 10 PLN)


class TaskRequestUpdate(BaseModel):
    status: str  # approved or rejected
    admin_note: Optional[str] = None


class AdminAddPoints(BaseModel):
    points: int
    note: Optional[str] = None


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
    """Get current user and verify admin role"""
    user = await get_current_user(request)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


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


def client_ip_from_request(request: Request) -> str:
    client_ip = request.headers.get("X-Forwarded-For", request.client.host if request.client else "unknown")
    if "," in client_ip:
        client_ip = client_ip.split(",")[0].strip()
    return client_ip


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
    existing = await db.users.find_one({"email": data.email.lower()}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    existing_nick = await db.users.find_one({"nickname": data.nickname}, {"_id": 0})
    if existing_nick:
        raise HTTPException(status_code=400, detail="Nickname already taken")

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
        "last_ip": client_ip,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.users.insert_one(user)

    session_token = await create_session(user_id)
    set_session_cookie(response, session_token)
    return auth_payload(user, session_token)


@api_router.post("/auth/login")
async def login(data: UserLogin, response: Response, request: Request):
    user = await db.users.find_one({"email": data.email.lower()}, {"_id": 0})
    if not user or not verify_password(data.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if user.get("is_blocked"):
        raise HTTPException(status_code=403, detail="Twoje konto zostało zablokowane")

    client_ip = client_ip_from_request(request)
    await db.users.update_one(
        {"user_id": user["user_id"]},
        {"$set": {"last_ip": client_ip, "last_login": datetime.now(timezone.utc).isoformat()}},
    )

    session_token = await create_session(user["user_id"])
    set_session_cookie(response, session_token)
    return auth_payload(user, session_token)


@api_router.get("/auth/me")
async def get_me(request: Request):
    user = await get_current_user(request)
    return public_user(user)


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
        existing = await db.users.find_one(
            {"nickname": update_data["nickname"], "user_id": {"$ne": user["user_id"]}},
            {"_id": 0},
        )
        if existing:
            raise HTTPException(status_code=400, detail="Nickname already taken")

    if update_data:
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": update_data})

    updated = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0, "password_hash": 0})
    return updated


# ===================== TASK ENDPOINTS =====================

@api_router.get("/tasks")
async def get_tasks(request: Request):
    await get_current_user(request)
    tasks = await db.tasks.find({"is_active": True}, {"_id": 0}).to_list(1000)
    return tasks


@api_router.get("/tasks/{task_id}")
async def get_task(task_id: str, request: Request):
    await get_current_user(request)
    task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
    if not task:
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
    if not task.get("is_active", True):
        raise HTTPException(status_code=400, detail="This task is paused")

    existing = await db.submissions.find_one({
        "user_id": user["user_id"],
        "task_id": task_id,
        "status": {"$in": ["pending", "approved"]},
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
    submission = {
        "submission_id": submission_id,
        "user_id": user["user_id"],
        "user_nickname": user.get("nickname", "Unknown"),
        "task_id": task_id,
        "task_title": task["title"],
        "screenshot_url": f"/api/uploads/{filename}",
        "status": "pending",
        "admin_note": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "reviewed_at": None,
    }
    await db.submissions.insert_one(submission)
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

    if data.amount < 20:
        raise HTTPException(status_code=400, detail="Minimum withdrawal is 20 points")

    if not user.get("payout_method") or not user.get("payout_details"):
        raise HTTPException(status_code=400, detail="Please set payout method in profile first")

    pending = await db.withdrawals.find_one({
        "user_id": user["user_id"],
        "status": "pending",
    }, {"_id": 0})
    if pending:
        raise HTTPException(status_code=400, detail="You already have a pending withdrawal")

    withdrawal_id = f"wd_{uuid.uuid4().hex[:12]}"
    withdrawal = {
        "withdrawal_id": withdrawal_id,
        "user_id": user["user_id"],
        "user_nickname": user.get("nickname", "Unknown"),
        "amount": data.amount,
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

    task_id = f"task_{uuid.uuid4().hex[:12]}"
    task = {
        "task_id": task_id,
        "title": data.title,
        "description": data.description,
        "platform": data.platform,
        "reward_points": data.reward_points,
        "task_link": data.task_link,
        "is_active": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.tasks.insert_one(task)
    task.pop("_id", None)
    return task


@api_router.put("/admin/tasks/{task_id}")
async def admin_update_task(task_id: str, data: TaskUpdate, request: Request):
    await get_admin_user(request)

    update_data = {k: v for k, v in data.model_dump().items() if v is not None}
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


@api_router.get("/admin/submissions")
async def admin_get_submissions(request: Request, status: Optional[str] = None):
    await get_admin_user(request)
    query = {}
    if status:
        query["status"] = status
    submissions = await db.submissions.find(query, {"_id": 0}).sort("created_at", -1).to_list(1000)
    return submissions


@api_router.put("/admin/submissions/{submission_id}")
async def admin_review_submission(submission_id: str, data: SubmissionReview, request: Request):
    await get_admin_user(request)

    submission = await db.submissions.find_one({"submission_id": submission_id}, {"_id": 0})
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")

    if submission["status"] != "pending":
        raise HTTPException(status_code=400, detail="Submission already reviewed")

    if data.status not in {"approved", "rejected"}:
        raise HTTPException(status_code=400, detail="Status must be approved or rejected")

    update_data = {
        "status": data.status,
        "admin_note": data.admin_note,
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.submissions.update_one({"submission_id": submission_id}, {"$set": update_data})

    if data.status == "approved":
        task = await db.tasks.find_one({"task_id": submission["task_id"]}, {"_id": 0})
        if task:
            await db.users.update_one(
                {"user_id": submission["user_id"]},
                {"$inc": {"points": task["reward_points"]}},
            )

    updated = await db.submissions.find_one({"submission_id": submission_id}, {"_id": 0})
    return updated


@api_router.get("/admin/users")
async def admin_get_users(request: Request):
    await get_admin_user(request)
    users = await db.users.find({}, {"_id": 0, "password_hash": 0}).sort("created_at", -1).to_list(1000)
    return users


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
    """User submits a task request - needs to pay via Revolut"""
    user = await get_current_user(request)

    if data.payment_amount < 10:
        raise HTTPException(status_code=400, detail="Minimalna kwota to 10 PLN")

    if data.reward_points < 1:
        raise HTTPException(status_code=400, detail="Minimalna nagroda to 1 punkt")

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
    """Admin blocks/unblocks a user"""
    await get_admin_user(request)

    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.get("role") == "admin":
        raise HTTPException(status_code=400, detail="Nie można zablokować administratora")

    new_status = not user.get("is_blocked", False)
    await db.users.update_one(
        {"user_id": user_id},
        {"$set": {"is_blocked": new_status}},
    )

    if new_status:
        await db.user_sessions.delete_many({"user_id": user_id})

    updated_user = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
    return updated_user


@api_router.put("/admin/users/{user_id}/points")
async def admin_add_points(user_id: str, data: AdminAddPoints, request: Request):
    """Admin adds/removes points from user"""
    await get_admin_user(request)

    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    await db.users.update_one(
        {"user_id": user_id},
        {"$inc": {"points": data.points}},
    )

    await db.points_history.insert_one({
        "history_id": f"ph_{uuid.uuid4().hex[:12]}",
        "user_id": user_id,
        "user_nickname": user.get("nickname"),
        "points_change": data.points,
        "note": data.note,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })

    updated_user = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
    return updated_user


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
        "reward_points": 5,
        "task_link": "https://youtube.com/watch?v=example",
    },
    {
        "title": "Obserwuj konto na TikTok",
        "description": "Zaobserwuj nasze konto na TikTok i zrób screenshot potwierdzający obserwację.",
        "platform": "tiktok",
        "reward_points": 10,
        "task_link": "https://tiktok.com/@example",
    },
    {
        "title": "Obserwuj profil na Instagram",
        "description": "Zaobserwuj profil na Instagramie i prześlij screenshot jako dowód.",
        "platform": "instagram",
        "reward_points": 8,
        "task_link": "https://instagram.com/example",
    },
    {
        "title": "Dołącz do kanału Telegram",
        "description": "Dołącz do naszego kanału na Telegramie i prześlij screenshot.",
        "platform": "telegram",
        "reward_points": 7,
        "task_link": "https://t.me/example",
    },
    {
        "title": "Zostaw opinię w Google Maps",
        "description": "Zostaw pozytywną opinię (min. 4 gwiazdki) na Google Maps dla naszej lokalizacji.",
        "platform": "google_maps",
        "reward_points": 15,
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


async def ensure_admin_from_env() -> None:
    admin_email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "")
    if not admin_email or not admin_password:
        return

    existing = await db.users.find_one({"email": admin_email}, {"_id": 0})
    if existing:
        if existing.get("role") != "admin":
            await db.users.update_one({"email": admin_email}, {"$set": {"role": "admin"}})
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
        "role": "admin",
        "is_blocked": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    logger.info("Admin user created from ADMIN_EMAIL")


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
                "is_active": True,
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
        await db.tasks.insert_many(sample_tasks)
        created = len(sample_tasks)

    await ensure_admin_from_env()
    return {"message": "Seed data created", "tasks_created": created}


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
