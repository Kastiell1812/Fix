from fastapi import FastAPI, APIRouter, HTTPException, Depends, UploadFile, File, Request, Response
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
import bcrypt
import httpx
import aiofiles

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app
app = FastAPI()

# Create uploads directory
UPLOAD_DIR = ROOT_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

# Mount static files for uploads under /api/uploads (so it goes through ingress correctly)
app.mount("/api/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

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

# Task Request Model (user submits task for approval)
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

# Admin add points to user
class AdminAddPoints(BaseModel):
    points: int
    note: Optional[str] = None

# ===================== AUTH HELPERS =====================

async def get_current_user(request: Request) -> dict:
    """Get current user from session token (cookie or header)"""
    session_token = request.cookies.get("session_token")
    if not session_token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            session_token = auth_header.split(" ")[1]
    
    if not session_token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    session = await db.user_sessions.find_one({"session_token": session_token}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=401, detail="Invalid session")
    
    # Check expiry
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
    return bcrypt.checkpw(password.encode(), hashed.encode())

# ===================== AUTH ENDPOINTS =====================

@api_router.post("/auth/register")
async def register(data: UserCreate, response: Response, request: Request):
    # Check if email exists
    existing = await db.users.find_one({"email": data.email}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Check if nickname exists
    existing_nick = await db.users.find_one({"nickname": data.nickname}, {"_id": 0})
    if existing_nick:
        raise HTTPException(status_code=400, detail="Nickname already taken")
    
    # Get client IP
    client_ip = request.headers.get("X-Forwarded-For", request.client.host if request.client else "unknown")
    if "," in client_ip:
        client_ip = client_ip.split(",")[0].strip()
    
    user_id = f"user_{uuid.uuid4().hex[:12]}"
    user = {
        "user_id": user_id,
        "email": data.email,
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
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    await db.users.insert_one(user)
    
    # Create session
    session_token = f"sess_{uuid.uuid4().hex}"
    await db.user_sessions.insert_one({
        "user_id": user_id,
        "session_token": session_token,
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat()
    })
    
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
        max_age=7*24*60*60
    )
    
    user.pop("password_hash", None)
    user.pop("_id", None)
    return user

@api_router.post("/auth/login")
async def login(data: UserLogin, response: Response, request: Request):
    user = await db.users.find_one({"email": data.email}, {"_id": 0})
    if not user or not verify_password(data.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    # Check if blocked
    if user.get("is_blocked"):
        raise HTTPException(status_code=403, detail="Twoje konto zostało zablokowane")
    
    # Get client IP and update
    client_ip = request.headers.get("X-Forwarded-For", request.client.host if request.client else "unknown")
    if "," in client_ip:
        client_ip = client_ip.split(",")[0].strip()
    
    await db.users.update_one(
        {"user_id": user["user_id"]},
        {"$set": {"last_ip": client_ip, "last_login": datetime.now(timezone.utc).isoformat()}}
    )
    
    # Create session
    session_token = f"sess_{uuid.uuid4().hex}"
    
    # Create session
    session_token = f"sess_{uuid.uuid4().hex}"
    await db.user_sessions.insert_one({
        "user_id": user["user_id"],
        "session_token": session_token,
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat()
    })
    
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
        max_age=7*24*60*60
    )
    
    user.pop("password_hash", None)
    return user

@api_router.post("/auth/session")
async def process_session(request: Request, response: Response):
    """Process Google OAuth session_id and create local session"""
    body = await request.json()
    session_id = body.get("session_id")
    
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id required")
    
    # Fetch user data from Emergent Auth
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
            headers={"X-Session-ID": session_id}
        )
        if resp.status_code != 200:
            raise HTTPException(status_code=401, detail="Invalid session_id")
        oauth_data = resp.json()
    
    # Check if user exists
    existing = await db.users.find_one({"email": oauth_data["email"]}, {"_id": 0})
    
    if existing:
        user_id = existing["user_id"]
        # Update user info
        await db.users.update_one(
            {"user_id": user_id},
            {"$set": {
                "name": oauth_data.get("name", existing.get("name")),
                "picture": oauth_data.get("picture")
            }}
        )
    else:
        # Create new user
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        base_nickname = oauth_data.get("name", "User").replace(" ", "").lower()[:10]
        nickname = f"{base_nickname}_{uuid.uuid4().hex[:4]}"
        
        user = {
            "user_id": user_id,
            "email": oauth_data["email"],
            "name": oauth_data.get("name", "User"),
            "nickname": nickname,
            "picture": oauth_data.get("picture"),
            "points": 0,
            "payout_method": None,
            "payout_details": None,
            "role": "user",
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        await db.users.insert_one(user)
    
    # Create session
    session_token = f"sess_{uuid.uuid4().hex}"
    await db.user_sessions.insert_one({
        "user_id": user_id,
        "session_token": session_token,
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat()
    })
    
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
        max_age=7*24*60*60
    )
    
    user = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
    return user

@api_router.get("/auth/me")
async def get_me(request: Request):
    user = await get_current_user(request)
    user.pop("password_hash", None)
    return user

@api_router.post("/auth/logout")
async def logout(request: Request, response: Response):
    session_token = request.cookies.get("session_token")
    if session_token:
        await db.user_sessions.delete_one({"session_token": session_token})
    response.delete_cookie("session_token", path="/")
    return {"message": "Logged out"}

@api_router.put("/auth/profile")
async def update_profile(data: UserUpdate, request: Request):
    user = await get_current_user(request)
    update_data = {k: v for k, v in data.model_dump().items() if v is not None}
    
    if "nickname" in update_data:
        existing = await db.users.find_one(
            {"nickname": update_data["nickname"], "user_id": {"$ne": user["user_id"]}},
            {"_id": 0}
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
    await get_current_user(request)  # Ensure authenticated
    tasks = await db.tasks.find({"is_active": True}, {"_id": 0}).to_list(1000)
    return tasks

@api_router.get("/tasks/{task_id}")
async def get_task(task_id: str, request: Request):
    await get_current_user(request)
    task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task

# ===================== SUBMISSION ENDPOINTS =====================

@api_router.post("/submissions")
async def create_submission(
    task_id: str,
    screenshot: UploadFile = File(...),
    request: Request = None
):
    user = await get_current_user(request)
    
    # Check task exists
    task = await db.tasks.find_one({"task_id": task_id}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # Check if already submitted
    existing = await db.submissions.find_one({
        "user_id": user["user_id"],
        "task_id": task_id,
        "status": {"$in": ["pending", "approved"]}
    }, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Already submitted for this task")
    
    # Save screenshot
    file_ext = screenshot.filename.split(".")[-1] if "." in screenshot.filename else "png"
    filename = f"{uuid.uuid4().hex}.{file_ext}"
    filepath = UPLOAD_DIR / filename
    
    async with aiofiles.open(filepath, 'wb') as f:
        content = await screenshot.read()
        await f.write(content)
    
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
        "reviewed_at": None
    }
    await db.submissions.insert_one(submission)
    submission.pop("_id", None)
    return submission

@api_router.get("/submissions/my")
async def get_my_submissions(request: Request):
    user = await get_current_user(request)
    submissions = await db.submissions.find(
        {"user_id": user["user_id"]},
        {"_id": 0}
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
    
    # Check pending withdrawal
    pending = await db.withdrawals.find_one({
        "user_id": user["user_id"],
        "status": "pending"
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
        "completed_at": None
    }
    await db.withdrawals.insert_one(withdrawal)
    
    # Deduct points
    await db.users.update_one(
        {"user_id": user["user_id"]},
        {"$inc": {"points": -data.amount}}
    )
    
    withdrawal.pop("_id", None)
    return withdrawal

@api_router.get("/withdrawals/my")
async def get_my_withdrawals(request: Request):
    user = await get_current_user(request)
    withdrawals = await db.withdrawals.find(
        {"user_id": user["user_id"]},
        {"_id": 0}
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
        "created_at": datetime.now(timezone.utc).isoformat()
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
    
    update_data = {
        "status": data.status,
        "admin_note": data.admin_note,
        "reviewed_at": datetime.now(timezone.utc).isoformat()
    }
    await db.submissions.update_one({"submission_id": submission_id}, {"$set": update_data})
    
    # If approved, add points to user
    if data.status == "approved":
        task = await db.tasks.find_one({"task_id": submission["task_id"]}, {"_id": 0})
        if task:
            await db.users.update_one(
                {"user_id": submission["user_id"]},
                {"$inc": {"points": task["reward_points"]}}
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
    
    update_data = {
        "status": data.status,
        "admin_note": data.admin_note,
        "completed_at": datetime.now(timezone.utc).isoformat()
    }
    await db.withdrawals.update_one({"withdrawal_id": withdrawal_id}, {"$set": update_data})
    
    # If rejected, refund points
    if data.status == "rejected":
        await db.users.update_one(
            {"user_id": withdrawal["user_id"]},
            {"$inc": {"points": withdrawal["amount"]}}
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
        "pending_task_requests": pending_task_requests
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
    
    # Calculate net amount after 1 PLN commission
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
        "payment_amount": data.payment_amount,  # Gross amount (what user pays)
        "commission": commission,  # Commission amount
        "net_amount": net_amount,  # Net amount after commission (what admin sees)
        "status": "pending",  # pending, approved, rejected
        "admin_note": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "reviewed_at": None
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
        {"_id": 0}
    ).sort("created_at", -1).to_list(1000)
    return requests

@api_router.get("/my-tasks")
async def get_my_created_tasks(request: Request):
    """Get tasks created by the current user (approved task requests)"""
    user = await get_current_user(request)
    tasks = await db.tasks.find(
        {"created_by_user": user["user_id"]},
        {"_id": 0}
    ).sort("created_at", -1).to_list(1000)
    
    # Add completion count for each task
    for task in tasks:
        completion_count = await db.submissions.count_documents({
            "task_id": task["task_id"],
            "status": "approved"
        })
        pending_count = await db.submissions.count_documents({
            "task_id": task["task_id"],
            "status": "pending"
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
    
    # Toggle is_active
    new_status = not task.get("is_active", True)
    await db.tasks.update_one(
        {"task_id": task_id},
        {"$set": {"is_active": new_status}}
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
    
    update_data = {
        "status": data.status,
        "admin_note": data.admin_note,
        "reviewed_at": datetime.now(timezone.utc).isoformat()
    }
    await db.task_requests.update_one({"request_id": request_id}, {"$set": update_data})
    
    # If approved, create actual task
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
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        await db.tasks.insert_one(task)
    
    updated = await db.task_requests.find_one({"request_id": request_id}, {"_id": 0})
    return updated

# ===================== ADMIN USER POINTS MANAGEMENT =====================

@api_router.put("/admin/users/{user_id}/points")
async def admin_add_points(user_id: str, data: AdminAddPoints, request: Request):
    """Admin adds/removes points from user"""
    await get_admin_user(request)
    
    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

@api_router.put("/admin/users/{user_id}/block")
async def admin_block_user(user_id: str, request: Request):
    """Admin blocks/unblocks a user"""
    await get_admin_user(request)
    
    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if user.get("role") == "admin":
        raise HTTPException(status_code=400, detail="Nie można zablokować administratora")
    
    # Toggle block status
    new_status = not user.get("is_blocked", False)
    await db.users.update_one(
        {"user_id": user_id},
        {"$set": {"is_blocked": new_status}}
    )
    
    # If blocking, delete all sessions
    if new_status:
        await db.user_sessions.delete_many({"user_id": user_id})
    
    updated_user = await db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})
    return updated_user

@api_router.put("/admin/users/{user_id}/points")
async def admin_add_points_endpoint(user_id: str, data: AdminAddPoints, request: Request):
    """Admin adds/removes points from user"""
    await get_admin_user(request)
    
    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Update points
    await db.users.update_one(
        {"user_id": user_id},
        {"$inc": {"points": data.points}}
    )
    
    # Log the action
    await db.points_history.insert_one({
        "history_id": f"ph_{uuid.uuid4().hex[:12]}",
        "user_id": user_id,
        "user_nickname": user.get("nickname"),
        "points_change": data.points,
        "note": data.note,
        "created_at": datetime.now(timezone.utc).isoformat()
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
        {"_id": 0}
    ).sort("created_at", -1).to_list(100)
    return history

# ===================== SEED DATA =====================

@api_router.post("/seed")
async def seed_data():
    """Seed initial data for testing"""
    # Create admin user
    admin = await db.users.find_one({"email": "admin@taskpay.pl"}, {"_id": 0})
    if not admin:
        admin_id = f"user_{uuid.uuid4().hex[:12]}"
        await db.users.insert_one({
            "user_id": admin_id,
            "email": "admin@taskpay.pl",
            "password_hash": hash_password("admin123"),
            "name": "Administrator",
            "nickname": "admin",
            "picture": None,
            "points": 0,
            "payout_method": None,
            "payout_details": None,
            "role": "admin",
            "created_at": datetime.now(timezone.utc).isoformat()
        })
    
    # Create sample tasks
    existing_tasks = await db.tasks.count_documents({})
    if existing_tasks == 0:
        sample_tasks = [
            {
                "task_id": f"task_{uuid.uuid4().hex[:12]}",
                "title": "Polub film na YouTube",
                "description": "Obejrzyj krótki film i zostaw polubienie. Upewnij się, że jesteś zalogowany na swoim koncie YouTube.",
                "platform": "youtube",
                "reward_points": 5,
                "task_link": "https://youtube.com/watch?v=example",
                "is_active": True,
                "created_at": datetime.now(timezone.utc).isoformat()
            },
            {
                "task_id": f"task_{uuid.uuid4().hex[:12]}",
                "title": "Obserwuj konto na TikTok",
                "description": "Zaobserwuj nasze konto na TikTok i zrób screenshot potwierdzający obserwację.",
                "platform": "tiktok",
                "reward_points": 10,
                "task_link": "https://tiktok.com/@example",
                "is_active": True,
                "created_at": datetime.now(timezone.utc).isoformat()
            },
            {
                "task_id": f"task_{uuid.uuid4().hex[:12]}",
                "title": "Obserwuj profil na Instagram",
                "description": "Zaobserwuj profil na Instagramie i prześlij screenshot jako dowód.",
                "platform": "instagram",
                "reward_points": 8,
                "task_link": "https://instagram.com/example",
                "is_active": True,
                "created_at": datetime.now(timezone.utc).isoformat()
            },
            {
                "task_id": f"task_{uuid.uuid4().hex[:12]}",
                "title": "Dołącz do kanału Telegram",
                "description": "Dołącz do naszego kanału na Telegramie i prześlij screenshot.",
                "platform": "telegram",
                "reward_points": 7,
                "task_link": "https://t.me/example",
                "is_active": True,
                "created_at": datetime.now(timezone.utc).isoformat()
            },
            {
                "task_id": f"task_{uuid.uuid4().hex[:12]}",
                "title": "Zostaw opinię w Google Maps",
                "description": "Zostaw pozytywną opinię (min. 4 gwiazdki) na Google Maps dla naszej lokalizacji.",
                "platform": "google_maps",
                "reward_points": 15,
                "task_link": "https://maps.google.com/example",
                "is_active": True,
                "created_at": datetime.now(timezone.utc).isoformat()
            }
        ]
        await db.tasks.insert_many(sample_tasks)
    
    return {"message": "Seed data created", "admin_email": "admin@taskpay.pl", "admin_password": "admin123"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
