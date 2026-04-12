from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends, WebSocket, WebSocketDisconnect
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId
import os
import logging
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone, timedelta
import socket
import requests
import re
import hashlib
import base64
import json
import subprocess
import bcrypt
import jwt
import secrets
import time
from bs4 import BeautifulSoup

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI(title="YN Cyber Toolkit API", version="2.0")
api_router = APIRouter(prefix="/api")

# JWT Configuration
JWT_SECRET = os.environ.get('JWT_SECRET', secrets.token_hex(32))
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60
REFRESH_TOKEN_EXPIRE_DAYS = 7

# Security Configuration
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 15
RATE_LIMIT_REQUESTS = 30
RATE_LIMIT_WINDOW = 60  # seconds

# ========== PYDANTIC MODELS ==========

class UserRegister(BaseModel):
    email: EmailStr
    password: str
    name: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: str
    email: str
    name: str
    role: str
    created_at: str
    api_key: Optional[str] = None

class ToolInput(BaseModel):
    target: str
    options: Optional[Dict[str, Any]] = {}

class ToolResult(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    tool_name: str
    target: str
    status: str
    results: Any
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    user_id: Optional[str] = None

class ActivityLog(BaseModel):
    id: str
    user_id: str
    user_email: str
    action: str
    tool_name: Optional[str]
    target: Optional[str]
    ip_address: Optional[str]
    risk_score: int
    timestamp: str

# ========== PASSWORD & JWT HELPERS ==========

def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))

def create_access_token(user_id: str, email: str) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        "type": "access"
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def create_refresh_token(user_id: str) -> str:
    payload = {
        "sub": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
        "type": "refresh"
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def generate_api_key() -> str:
    return f"yn_{secrets.token_hex(24)}"

# ========== AUTH DEPENDENCY ==========

async def get_current_user(request: Request) -> dict:
    token = request.cookies.get("access_token")
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
    
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "access":
            raise HTTPException(status_code=401, detail="Invalid token type")
        
        user = await db.users.find_one({"_id": ObjectId(payload["sub"])})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        
        user["id"] = str(user["_id"])
        user.pop("_id", None)
        user.pop("password_hash", None)
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

async def get_admin_user(request: Request) -> dict:
    user = await get_current_user(request)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user

async def get_optional_user(request: Request) -> Optional[dict]:
    try:
        return await get_current_user(request)
    except:
        return None

# ========== SECURITY HELPERS ==========

async def check_brute_force(identifier: str) -> bool:
    """Returns True if account is locked"""
    attempt = await db.login_attempts.find_one({"identifier": identifier})
    if not attempt:
        return False
    
    if attempt.get("locked_until"):
        if datetime.now(timezone.utc) < attempt["locked_until"]:
            return True
        # Lockout expired, reset
        await db.login_attempts.delete_one({"identifier": identifier})
        return False
    
    return False

async def record_failed_attempt(identifier: str):
    attempt = await db.login_attempts.find_one({"identifier": identifier})
    if not attempt:
        await db.login_attempts.insert_one({
            "identifier": identifier,
            "attempts": 1,
            "last_attempt": datetime.now(timezone.utc)
        })
    else:
        new_attempts = attempt.get("attempts", 0) + 1
        if new_attempts >= MAX_FAILED_ATTEMPTS:
            await db.login_attempts.update_one(
                {"identifier": identifier},
                {"$set": {
                    "attempts": 0,
                    "locked_until": datetime.now(timezone.utc) + timedelta(minutes=LOCKOUT_DURATION_MINUTES)
                }}
            )
        else:
            await db.login_attempts.update_one(
                {"identifier": identifier},
                {"$set": {"attempts": new_attempts, "last_attempt": datetime.now(timezone.utc)}}
            )

async def clear_failed_attempts(identifier: str):
    await db.login_attempts.delete_one({"identifier": identifier})

async def log_activity(user_id: str, user_email: str, action: str, tool_name: str = None, target: str = None, ip_address: str = None):
    """Log user activity and calculate risk score"""
    risk_score = await calculate_risk_score(user_id, action, tool_name)
    
    log_doc = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "user_email": user_email,
        "action": action,
        "tool_name": tool_name,
        "target": target,
        "ip_address": ip_address,
        "risk_score": risk_score,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    await db.activity_logs.insert_one(log_doc)
    
    # Check for suspicious activity
    if risk_score >= 7:
        await flag_suspicious_activity(user_id, user_email, risk_score)
    
    return risk_score

async def calculate_risk_score(user_id: str, action: str, tool_name: str = None) -> int:
    """Calculate risk score based on activity patterns"""
    score = 0
    
    # Get recent actions (last 10 minutes)
    ten_mins_ago = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    recent_logs = await db.activity_logs.find({
        "user_id": user_id,
        "timestamp": {"$gte": ten_mins_ago}
    }).to_list(100)
    
    # Rule 1: High volume of requests
    if len(recent_logs) > 20:
        score += 3
    elif len(recent_logs) > 10:
        score += 1
    
    # Rule 2: Risky tools
    risky_tools = ["port-scan", "sqli-test", "xss-scan", "lfi-test", "reverse-shell", "stress-simulate", "dir-bruteforce"]
    if tool_name in risky_tools:
        score += 2
    
    # Rule 3: Repeated same tool
    if tool_name:
        same_tool_count = sum(1 for log in recent_logs if log.get("tool_name") == tool_name)
        if same_tool_count >= 5:
            score += 2
    
    # Rule 4: Exploitation category tools
    exploit_tools = ["sqli-test", "xss-scan", "lfi-test", "cors-scan", "open-redirect", "jwt-analyzer", "clickjacking"]
    exploit_count = sum(1 for log in recent_logs if log.get("tool_name") in exploit_tools)
    if exploit_count >= 3:
        score += 2
    
    return min(score, 10)  # Cap at 10

async def flag_suspicious_activity(user_id: str, user_email: str, risk_score: int):
    """Flag account for suspicious activity"""
    await db.security_flags.insert_one({
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "user_email": user_email,
        "risk_score": risk_score,
        "status": "active",
        "timestamp": datetime.now(timezone.utc).isoformat()
    })

async def check_rate_limit(user_id: str) -> bool:
    """Returns True if rate limited"""
    window_start = (datetime.now(timezone.utc) - timedelta(seconds=RATE_LIMIT_WINDOW)).isoformat()
    recent_count = await db.activity_logs.count_documents({
        "user_id": user_id,
        "timestamp": {"$gte": window_start}
    })
    return recent_count >= RATE_LIMIT_REQUESTS

# ========== AUTH ENDPOINTS ==========

@api_router.post("/auth/register")
async def register(user_data: UserRegister, response: Response):
    email = user_data.email.lower()
    
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    user_doc = {
        "email": email,
        "password_hash": hash_password(user_data.password),
        "name": user_data.name,
        "role": "user",
        "api_key": generate_api_key(),
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    result = await db.users.insert_one(user_doc)
    user_id = str(result.inserted_id)
    
    access_token = create_access_token(user_id, email)
    refresh_token = create_refresh_token(user_id)
    
    response.set_cookie(key="access_token", value=access_token, httponly=True, secure=False, samesite="lax", max_age=3600, path="/")
    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, secure=False, samesite="lax", max_age=604800, path="/")
    
    await log_activity(user_id, email, "register")
    
    return UserResponse(
        id=user_id,
        email=email,
        name=user_data.name,
        role="user",
        created_at=user_doc["created_at"],
        api_key=user_doc["api_key"]
    )

@api_router.post("/auth/login")
async def login(credentials: UserLogin, request: Request, response: Response):
    email = credentials.email.lower()
    ip = request.client.host if request.client else "unknown"
    identifier = f"{ip}:{email}"
    
    # Check brute force lockout
    if await check_brute_force(identifier):
        raise HTTPException(status_code=429, detail="Account temporarily locked. Try again later.")
    
    user = await db.users.find_one({"email": email})
    if not user:
        await record_failed_attempt(identifier)
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if not verify_password(credentials.password, user["password_hash"]):
        await record_failed_attempt(identifier)
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Clear failed attempts on success
    await clear_failed_attempts(identifier)
    
    user_id = str(user["_id"])
    access_token = create_access_token(user_id, email)
    refresh_token = create_refresh_token(user_id)
    
    response.set_cookie(key="access_token", value=access_token, httponly=True, secure=False, samesite="lax", max_age=3600, path="/")
    response.set_cookie(key="refresh_token", value=refresh_token, httponly=True, secure=False, samesite="lax", max_age=604800, path="/")
    
    await log_activity(user_id, email, "login", ip_address=ip)
    
    return UserResponse(
        id=user_id,
        email=email,
        name=user.get("name", ""),
        role=user.get("role", "user"),
        created_at=user.get("created_at", ""),
        api_key=user.get("api_key")
    )

@api_router.post("/auth/logout")
async def logout(response: Response, user: dict = Depends(get_current_user)):
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/")
    await log_activity(user["id"], user["email"], "logout")
    return {"message": "Logged out successfully"}

@api_router.get("/auth/me")
async def get_me(user: dict = Depends(get_current_user)):
    return UserResponse(
        id=user["id"],
        email=user["email"],
        name=user.get("name", ""),
        role=user.get("role", "user"),
        created_at=user.get("created_at", ""),
        api_key=user.get("api_key")
    )

@api_router.post("/auth/refresh")
async def refresh_token(request: Request, response: Response):
    refresh = request.cookies.get("refresh_token")
    if not refresh:
        raise HTTPException(status_code=401, detail="No refresh token")
    
    try:
        payload = jwt.decode(refresh, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "refresh":
            raise HTTPException(status_code=401, detail="Invalid token type")
        
        user = await db.users.find_one({"_id": ObjectId(payload["sub"])})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        
        user_id = str(user["_id"])
        access_token = create_access_token(user_id, user["email"])
        response.set_cookie(key="access_token", value=access_token, httponly=True, secure=False, samesite="lax", max_age=3600, path="/")
        
        return {"message": "Token refreshed"}
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Refresh token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

@api_router.post("/auth/regenerate-api-key")
async def regenerate_api_key(user: dict = Depends(get_current_user)):
    new_key = generate_api_key()
    await db.users.update_one({"_id": ObjectId(user["id"])}, {"$set": {"api_key": new_key}})
    await log_activity(user["id"], user["email"], "regenerate_api_key")
    return {"api_key": new_key}

# ========== ADMIN ENDPOINTS ==========

@api_router.get("/admin/stats")
async def get_admin_stats(user: dict = Depends(get_admin_user)):
    total_users = await db.users.count_documents({})
    total_scans = await db.activity_logs.count_documents({"action": "tool_execute"})
    active_flags = await db.security_flags.count_documents({"status": "active"})
    
    # Recent activity (last 24 hours)
    day_ago = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    recent_activity = await db.activity_logs.count_documents({"timestamp": {"$gte": day_ago}})
    
    # Tool usage stats
    pipeline = [
        {"$match": {"tool_name": {"$ne": None}}},
        {"$group": {"_id": "$tool_name", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 10}
    ]
    tool_stats = await db.activity_logs.aggregate(pipeline).to_list(10)
    
    return {
        "total_users": total_users,
        "total_scans": total_scans,
        "active_flags": active_flags,
        "recent_activity_24h": recent_activity,
        "top_tools": [{"tool": t["_id"], "count": t["count"]} for t in tool_stats]
    }

@api_router.get("/admin/users")
async def get_all_users(user: dict = Depends(get_admin_user)):
    users = await db.users.find({}, {"password_hash": 0}).to_list(1000)
    for u in users:
        u["id"] = str(u["_id"])
        u.pop("_id", None)
    return users

@api_router.get("/admin/logs")
async def get_activity_logs(user: dict = Depends(get_admin_user), limit: int = 100):
    logs = await db.activity_logs.find({}, {"_id": 0}).sort("timestamp", -1).limit(limit).to_list(limit)
    return logs

@api_router.get("/admin/security-flags")
async def get_security_flags(user: dict = Depends(get_admin_user)):
    flags = await db.security_flags.find({}, {"_id": 0}).sort("timestamp", -1).to_list(100)
    return flags

@api_router.post("/admin/clear-flag/{flag_id}")
async def clear_security_flag(flag_id: str, user: dict = Depends(get_admin_user)):
    await db.security_flags.update_one({"id": flag_id}, {"$set": {"status": "cleared"}})
    return {"message": "Flag cleared"}

@api_router.post("/admin/suspend-user/{user_id}")
async def suspend_user(user_id: str, admin: dict = Depends(get_admin_user)):
    await db.users.update_one({"_id": ObjectId(user_id)}, {"$set": {"status": "suspended"}})
    await log_activity(admin["id"], admin["email"], "suspend_user", target=user_id)
    return {"message": "User suspended"}

# ========== TOOL HELPERS ==========

def safe_request(url: str, timeout: int = 10) -> dict:
    try:
        response = requests.get(url, timeout=timeout, headers={'User-Agent': 'YN-CyberToolkit/2.0'})
        return {"status_code": response.status_code, "data": response.text[:5000]}
    except Exception as e:
        return {"error": str(e)}

def get_service_name(port):
    services = {21: "FTP", 22: "SSH", 23: "Telnet", 25: "SMTP", 53: "DNS", 80: "HTTP", 110: "POP3", 143: "IMAP", 443: "HTTPS", 445: "SMB", 993: "IMAPS", 995: "POP3S", 3306: "MySQL", 3389: "RDP", 5432: "PostgreSQL", 8080: "HTTP-Alt", 8443: "HTTPS-Alt"}
    return services.get(port, "Unknown")

# ========== TOOL EXECUTION WRAPPER ==========

async def execute_tool(tool_id: str, target: str, request: Request, user: Optional[dict] = None) -> ToolResult:
    """Wrapper for tool execution with logging and rate limiting"""
    user_id = user["id"] if user else "anonymous"
    user_email = user["email"] if user else "anonymous"
    ip = request.client.host if request.client else "unknown"
    
    # Check rate limit for authenticated users
    if user and await check_rate_limit(user_id):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Please slow down.")
    
    # Log the activity
    risk_score = await log_activity(user_id, user_email, "tool_execute", tool_id, target, ip)
    
    # Check if user is flagged
    if user:
        flag = await db.security_flags.find_one({"user_id": user_id, "status": "active"})
        if flag and risk_score >= 5:
            raise HTTPException(status_code=403, detail="Access restricted due to suspicious activity. Please contact support.")
    
    return ToolResult(tool_name=tool_id, target=target, status="completed", results={}, user_id=user_id)

# ========== OSINT / RECONNAISSANCE TOOLS ==========

@api_router.post("/tools/username-search", response_model=ToolResult)
async def username_search(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("username-search", input.target, request, user)

    username = input.target

    # Error keywords for content-based detection (soft 404)
    error_keywords = [
        "user not found", "profile not found", "page doesn't exist",
        "account suspended", "this account doesn", "sorry, this page",
        "doesn't exist", "hmm...this page doesn", "nothing here",
        "not available", "the page you were looking for", "no results found",
        "page not found", "profile unavailable",
    ]

    # Login/homepage redirect hints
    login_redirect_hints = ["/login", "/signin", "/signup", "/register", "/accounts/login", "/home"]

    # Platform patterns (Sherlock/Maigret style)
    platforms = [
        {"name": "GitHub", "url": f"https://github.com/{username}"},
        {"name": "Twitter/X", "url": f"https://x.com/{username}"},
        {"name": "Instagram", "url": f"https://www.instagram.com/{username}/"},
        {"name": "Reddit", "url": f"https://www.reddit.com/user/{username}"},
        {"name": "LinkedIn", "url": f"https://www.linkedin.com/in/{username}"},
        {"name": "TikTok", "url": f"https://www.tiktok.com/@{username}"},
        {"name": "Pinterest", "url": f"https://www.pinterest.com/{username}/"},
        {"name": "Medium", "url": f"https://medium.com/@{username}"},
        {"name": "GitLab", "url": f"https://gitlab.com/{username}"},
        {"name": "Twitch", "url": f"https://www.twitch.tv/{username}"},
        {"name": "Steam", "url": f"https://steamcommunity.com/id/{username}"},
        {"name": "Keybase", "url": f"https://keybase.io/{username}"},
        {"name": "Dev.to", "url": f"https://dev.to/{username}"},
        {"name": "HackerNews", "url": f"https://news.ycombinator.com/user?id={username}"},
        {"name": "Behance", "url": f"https://www.behance.net/{username}"},
        {"name": "Dribbble", "url": f"https://dribbble.com/{username}"},
    ]

    ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    results = []

    for p in platforms:
        entry = {
            "platform": p["name"],
            "url": p["url"],
            "found": False,
            "confidence": 0.0,
            "status": None,
            "final_url": p["url"],
            "reason": "",
        }
        try:
            # Follow redirects to get the full picture
            r = requests.get(
                p["url"], timeout=10, allow_redirects=True,
                headers={"User-Agent": ua, "Accept-Language": "en-US,en;q=0.9"},
            )
            final_url = r.url
            status = r.status_code
            content = r.text[:20000].lower()
            entry["status"] = status
            entry["final_url"] = final_url

            # ---- STEP 1: Content-based error keyword check (soft 404) ----
            if any(kw in content for kw in error_keywords):
                entry["found"] = False
                entry["confidence"] = 0.9
                entry["reason"] = "Error keywords detected in page content (soft 404)"
                results.append(entry)
                continue

            # ---- STEP 2: Status-based logic ----
            if status == 200:
                entry["found"] = True
                entry["confidence"] = 0.95
                entry["reason"] = "Profile loaded successfully (HTTP 200)"

            elif status in (301, 302, 303, 307, 308):
                # Redirected — check where we landed
                landed_on_generic = any(hint in final_url.lower() for hint in login_redirect_hints)
                if username.lower() in final_url.lower() and not landed_on_generic:
                    entry["found"] = True
                    entry["confidence"] = 0.7
                    entry["reason"] = f"Redirect resolved to profile page: {final_url}"
                else:
                    entry["found"] = "unknown"
                    entry["confidence"] = 0.4
                    entry["reason"] = f"Redirected but not clearly a profile page: {final_url}"

            elif status == 403:
                entry["found"] = True
                entry["confidence"] = 0.5
                entry["reason"] = "Access blocked (HTTP 403) — account likely exists behind bot protection"

            elif status == 404:
                entry["found"] = False
                entry["confidence"] = 0.95
                entry["reason"] = "Page not found (HTTP 404)"

            else:
                entry["found"] = "unknown"
                entry["confidence"] = 0.3
                entry["reason"] = f"Uncertain — HTTP {status}"

            # ---- STEP 3: Validation signal boosts ----
            if entry["found"] is True or entry["found"] == "unknown":
                try:
                    soup = BeautifulSoup(r.text[:20000], "html.parser")
                    title_tag = soup.find("title")
                    title_text = title_tag.get_text().lower() if title_tag else ""

                    # Username in page title = strong signal
                    if username.lower() in title_text:
                        entry["confidence"] = min(entry["confidence"] + 0.05, 1.0)
                        entry["reason"] += " | Username found in page title"

                    # Username in final URL = moderate signal
                    if username.lower() in final_url.lower():
                        entry["confidence"] = min(entry["confidence"] + 0.05, 1.0)

                    # Meta tags containing username
                    meta_tags = soup.find_all("meta", attrs={"content": True})
                    for meta in meta_tags:
                        if username.lower() in meta["content"].lower():
                            entry["confidence"] = min(entry["confidence"] + 0.03, 1.0)
                            entry["reason"] += " | Username found in meta tags"
                            break
                except Exception:
                    pass

            entry["confidence"] = round(entry["confidence"], 2)

        except requests.exceptions.SSLError:
            entry["status"] = "ssl_error"
            entry["found"] = "unknown"
            entry["confidence"] = 0.1
            entry["reason"] = "SSL verification failed"
        except requests.exceptions.Timeout:
            entry["status"] = "timeout"
            entry["found"] = "unknown"
            entry["confidence"] = 0.1
            entry["reason"] = "Request timed out (10s)"
        except requests.exceptions.ConnectionError:
            entry["status"] = "conn_error"
            entry["found"] = "unknown"
            entry["confidence"] = 0.0
            entry["reason"] = "Connection failed — platform may be unreachable"
        except Exception as exc:
            entry["status"] = "error"
            entry["found"] = "unknown"
            entry["confidence"] = 0.0
            entry["reason"] = f"Unexpected error: {str(exc)}"

        results.append(entry)

    # Summary statistics
    found_count = sum(1 for r in results if r["found"] is True)
    not_found_count = sum(1 for r in results if r["found"] is False)
    unknown_count = sum(1 for r in results if r["found"] == "unknown")
    summary = {
        "username": username,
        "total_platforms": len(results),
        "found_count": found_count,
        "not_found_count": not_found_count,
        "unknown_count": unknown_count,
        "platforms": results,
    }

    return ToolResult(tool_name="username-search", target=username, status="completed", results=summary)

@api_router.post("/tools/email-lookup", response_model=ToolResult)
async def email_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("email-lookup", input.target, request, user)
    import dns.resolver
    email = input.target
    domain = email.split('@')[-1] if '@' in email else ''
    format_valid = bool(re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email))
    mx_records = []
    if format_valid and domain:
        try:
            answers = dns.resolver.resolve(domain, 'MX')
            mx_records = [{"priority": r.preference, "exchange": str(r.exchange).rstrip('.')} for r in answers]
        except Exception:
            pass
    # Breach check
    hibp_key = os.environ.get("HIBP_API_KEY")
    breach_found = "unknown"
    breaches = None
    breach_note = "HIBP API key not configured"
    if hibp_key:
        try:
            resp = requests.get(f"https://haveibeenpwned.com/api/v3/breachedaccount/{email}", headers={"hibp-api-key": hibp_key, "User-Agent": "YN-CyberToolkit"}, timeout=10)
            if resp.status_code == 200:
                breach_data = resp.json()
                breach_found = True
                breaches = [b["Name"] for b in breach_data]
                breach_note = f"Found in {len(breaches)} known breaches"
            elif resp.status_code == 404:
                breach_found = False
                breaches = []
                breach_note = "No known breaches found"
            else:
                breach_note = f"HIBP API returned status {resp.status_code}"
        except Exception as e:
            breach_note = f"Breach check failed: {str(e)[:80]}"
    # Risk scoring
    risk_score = 50  # default unknown
    if not format_valid:
        risk_score = 80
    elif breach_found is True:
        risk_score = min(70 + len(breaches or []) * 5, 100)
    elif breach_found is False:
        risk_score = 15 if mx_records else 30
    results = {"email": email, "domain": domain, "format_valid": format_valid, "mx_records": mx_records, "breach_found": breach_found, "breaches": breaches, "risk_score": risk_score, "notes": breach_note}
    return ToolResult(tool_name="email-lookup", target=email, status="completed", results=results)

@api_router.post("/tools/phone-lookup", response_model=ToolResult)
async def phone_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("phone-lookup", input.target, request, user)
    import phonenumbers
    phone = input.target
    results = {"phone": phone, "format_valid": False, "country_code": None, "region": None, "carrier": "unknown", "line_type": "unknown", "e164_format": None, "risk_score": 50, "risk_level": "medium", "notes": ""}
    try:
        parsed = phonenumbers.parse(phone, None if phone.startswith('+') else "US")
        is_valid = phonenumbers.is_valid_number(parsed)
        results["format_valid"] = is_valid
        results["country_code"] = f"+{parsed.country_code}"
        try:
            from phonenumbers import geocoder, carrier as pn_carrier, number_type
            results["region"] = geocoder.description_for_number(parsed, "en") or "unknown"
            results["carrier"] = pn_carrier.name_for_number(parsed, "en") or "unknown"
            nt = phonenumbers.number_type(parsed)
            type_map = {0: "landline", 1: "mobile", 2: "landline", 3: "unknown", 5: "voip", 6: "unknown"}
            results["line_type"] = type_map.get(nt, "unknown")
        except Exception:
            pass
        results["e164_format"] = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164) if is_valid else None
        if is_valid:
            results["risk_score"] = 15
            results["risk_level"] = "low"
            results["notes"] = "Valid phone number"
            if results["line_type"] == "voip":
                results["risk_score"] = 65
                results["risk_level"] = "high"
                results["notes"] = "VoIP number — may be temporary or disposable"
        else:
            results["risk_score"] = 60
            results["risk_level"] = "medium"
            results["notes"] = "Number format could not be validated"
    except Exception as e:
        results["notes"] = f"Parse error: {str(e)[:80]}"
        results["risk_score"] = 50
        results["risk_level"] = "medium"
    return ToolResult(tool_name="phone-lookup", target=phone, status="completed", results=results)

@api_router.post("/tools/ip-lookup", response_model=ToolResult)
async def ip_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("ip-lookup", input.target, request, user)
    ip = input.target
    try:
        response = requests.get(f"http://ip-api.com/json/{ip}", timeout=10)
        data = response.json()
        results = {"ip": ip, "country": data.get("country"), "region": data.get("regionName"), "city": data.get("city"), "zip": data.get("zip"), "lat": data.get("lat"), "lon": data.get("lon"), "timezone": data.get("timezone"), "isp": data.get("isp"), "org": data.get("org"), "as_info": data.get("as")}
    except Exception as e:
        results = {"error": str(e)}
    return ToolResult(tool_name="ip-lookup", target=ip, status="completed", results=results)

@api_router.post("/tools/whois-lookup", response_model=ToolResult)
async def whois_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("whois-lookup", input.target, request, user)
    import whois as pywhois
    domain = input.target.strip().lower()
    try:
        w = pywhois.whois(domain)
        results = {
            "domain": domain,
            "registrar": w.registrar,
            "creation_date": str(w.creation_date[0] if isinstance(w.creation_date, list) else w.creation_date) if w.creation_date else None,
            "expiration_date": str(w.expiration_date[0] if isinstance(w.expiration_date, list) else w.expiration_date) if w.expiration_date else None,
            "updated_date": str(w.updated_date[0] if isinstance(w.updated_date, list) else w.updated_date) if w.updated_date else None,
            "name_servers": list(w.name_servers) if w.name_servers else [],
            "status": list(w.status) if isinstance(w.status, list) else ([w.status] if w.status else []),
            "registrant": w.org or w.name or "REDACTED",
            "country": w.country,
        }
    except Exception as e:
        results = {"domain": domain, "error": str(e)}
    return ToolResult(tool_name="whois-lookup", target=domain, status="completed", results=results)

@api_router.post("/tools/dns-lookup", response_model=ToolResult)
async def dns_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("dns-lookup", input.target, request, user)
    import dns.resolver
    domain = input.target.strip()
    records = {}
    for rtype in ['A', 'AAAA', 'MX', 'NS', 'TXT', 'CNAME', 'SOA']:
        try:
            answers = dns.resolver.resolve(domain, rtype)
            if rtype == 'SOA':
                soa = answers[0]
                records[rtype] = {"mname": str(soa.mname), "rname": str(soa.rname), "serial": soa.serial, "refresh": soa.refresh, "retry": soa.retry, "expire": soa.expire, "minimum": soa.minimum}
            elif rtype == 'MX':
                records[rtype] = [{"priority": r.preference, "exchange": str(r.exchange).rstrip('.')} for r in answers]
            else:
                records[rtype] = [str(r).rstrip('.').strip('"') for r in answers]
        except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN, dns.resolver.NoNameservers):
            records[rtype] = []
        except dns.resolver.Timeout:
            records[rtype] = []
        except Exception:
            records[rtype] = []
    results = {"domain": domain, "records": records}
    return ToolResult(tool_name="dns-lookup", target=domain, status="completed", results=results)

@api_router.post("/tools/subdomain-enum", response_model=ToolResult)
async def subdomain_enumeration(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("subdomain-enum", input.target, request, user)
    import dns.resolver
    domain = input.target.strip()
    wordlist = ['www', 'mail', 'ftp', 'admin', 'blog', 'dev', 'staging', 'api', 'app', 'test', 'portal', 'shop', 'store', 'cdn', 'static', 'assets', 'img', 'images', 'docs', 'wiki', 'm', 'mobile', 'beta', 'vpn', 'remote', 'webmail', 'ns1', 'ns2', 'smtp', 'pop', 'imap', 'git', 'jenkins', 'jira', 'confluence', 'grafana', 'monitor', 'status']
    found = []
    seen = set()
    for sub in wordlist:
        full = f"{sub}.{domain}"
        if full in seen:
            continue
        seen.add(full)
        try:
            resolver = dns.resolver.Resolver()
            resolver.timeout = 2
            resolver.lifetime = 2
            answers = resolver.resolve(full, 'A')
            ips = [str(r) for r in answers]
            found.append({"subdomain": full, "ip": ips[0] if ips else None, "all_ips": ips, "status": "found"})
        except Exception:
            pass
    results = {"domain": domain, "subdomains": found, "total_found": len(found), "total_checked": len(wordlist)}
    return ToolResult(tool_name="subdomain-enum", target=domain, status="completed", results=results)

# ========== URL VALIDATION HELPER ==========
def _validate_url(raw: str) -> dict:
    """Validate and normalize URL input. Returns dict with 'url' or 'error'."""
    from urllib.parse import urlparse
    raw = raw.strip()
    if ' ' in raw or any(d in raw.lower() for d in ['intitle:', 'inurl:', 'site:', 'filetype:']):
        return {"error": "Invalid URL — this looks like a search query, not a website URL", "input": raw}
    if not raw.startswith('http'):
        raw = f"https://{raw}"
    parsed = urlparse(raw)
    if not parsed.netloc or '.' not in parsed.netloc:
        return {"error": "Invalid domain format", "input": raw}
    return {"url": raw}

@api_router.post("/tools/http-headers", response_model=ToolResult)
async def http_headers_analysis(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("http-headers", input.target, request, user)
    validated = _validate_url(input.target)
    if "error" in validated:
        return ToolResult(tool_name="http-headers", target=input.target, status="error", results=validated)
    url = validated["url"]
    try:
        response = requests.get(url, timeout=10, allow_redirects=True, headers={"User-Agent": "YN-CyberToolkit/2.0"})
        headers = dict(response.headers)
        security_headers = {
            "X-Content-Type-Options": headers.get("X-Content-Type-Options", "MISSING"),
            "X-Frame-Options": headers.get("X-Frame-Options", "MISSING"),
            "X-XSS-Protection": headers.get("X-XSS-Protection", "MISSING"),
            "Strict-Transport-Security": headers.get("Strict-Transport-Security", "MISSING"),
            "Content-Security-Policy": (headers.get("Content-Security-Policy", "MISSING"))[:200] if headers.get("Content-Security-Policy") else "MISSING",
            "Referrer-Policy": headers.get("Referrer-Policy", "MISSING"),
            "Permissions-Policy": headers.get("Permissions-Policy", "MISSING"),
        }
        missing = sum(1 for v in security_headers.values() if v == "MISSING")
        grade = "A" if missing <= 1 else "B" if missing <= 3 else "C" if missing <= 5 else "D"
        results = {"url": url, "status_code": response.status_code, "headers": headers, "security_analysis": security_headers, "security_grade": grade, "missing_headers": missing}
    except requests.exceptions.RequestException as e:
        results = {"url": url, "error": str(e)[:200]}
    return ToolResult(tool_name="http-headers", target=url, status="completed", results=results)

@api_router.post("/tools/tech-detect", response_model=ToolResult)
async def website_tech_detection(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("tech-detect", input.target, request, user)
    validated = _validate_url(input.target)
    if "error" in validated:
        return ToolResult(tool_name="tech-detect", target=input.target, status="error", results=validated)
    url = validated["url"]
    try:
        response = requests.get(url, timeout=10, headers={"User-Agent": "YN-CyberToolkit/2.0"})
        html = response.text[:50000].lower()
        headers = dict(response.headers)
        technologies = []
        checks = [("WordPress", ["wp-content", "wp-includes"]), ("React", ["react", "_react", "react-dom"]), ("Vue.js", ["vue", "v-if", "v-for"]), ("Angular", ["ng-", "angular"]), ("jQuery", ["jquery"]), ("Bootstrap", ["bootstrap"]), ("Tailwind", ["tailwind"]), ("Next.js", ["_next", "next"]), ("Nuxt.js", ["nuxt", "__nuxt"]), ("Svelte", ["svelte"]), ("Laravel", ["laravel"]), ("Django", ["csrfmiddlewaretoken"]), ("Express", ["x-powered-by"]), ("Cloudflare", ["cloudflare"]), ("Google Analytics", ["google-analytics", "gtag"])]
        for tech, patterns in checks:
            for p in patterns:
                if p.lower() in html or p.lower() in str(headers).lower():
                    technologies.append(tech)
                    break
        results = {"url": url, "technologies": list(set(technologies)), "server": headers.get("server", "Unknown"), "powered_by": headers.get("x-powered-by", "Unknown")}
    except requests.exceptions.RequestException as e:
        results = {"url": url, "technologies": [], "status": "failed", "reason": str(e)[:200]}
    return ToolResult(tool_name="tech-detect", target=url, status="completed", results=results)

@api_router.post("/tools/port-scan", response_model=ToolResult)
async def port_scanner(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("port-scan", input.target, request, user)
    # Extract host — strip prefixes like "scan", "check"
    raw = input.target.strip()
    words = raw.split()
    host = words[-1] if words else raw  # take last word as the actual host
    for w in words:
        if re.match(r'^[\d\.]+$', w) or '.' in w:
            host = w
            break
    common_ports = [21, 22, 23, 25, 53, 80, 110, 143, 443, 445, 993, 995, 3306, 3389, 5432, 8080, 8443]
    results = {"host": host, "open_ports": [], "closed_ports": []}
    for port in common_ports:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1.5)
            result = sock.connect_ex((host, port))
            if result == 0:
                results["open_ports"].append({"port": port, "service": get_service_name(port), "status": "open"})
            else:
                results["closed_ports"].append(port)
            sock.close()
        except socket.gaierror:
            return ToolResult(tool_name="port-scan", target=host, status="error", results={"error": f"DNS resolution failed for '{host}'", "host": host})
        except Exception:
            results["closed_ports"].append(port)
    results["total_open"] = len(results["open_ports"])
    results["total_scanned"] = len(common_ports)
    return ToolResult(tool_name="port-scan", target=host, status="completed", results=results)

@api_router.post("/tools/reverse-dns", response_model=ToolResult)
async def reverse_dns_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("reverse-dns", input.target, request, user)
    ip = input.target.strip()
    results = {"ip": ip, "hostname": None, "aliases": [], "addresses": [], "geo": None}
    try:
        hostname_info = socket.gethostbyaddr(ip)
        results["hostname"] = hostname_info[0]
        results["aliases"] = list(hostname_info[1])
        results["addresses"] = list(hostname_info[2])
    except Exception as e:
        results["hostname"] = f"No reverse record: {str(e)[:60]}"
    try:
        geo_resp = requests.get(f"http://ip-api.com/json/{ip}", timeout=5)
        if geo_resp.status_code == 200:
            geo = geo_resp.json()
            results["geo"] = {"country": geo.get("country"), "region": geo.get("regionName"), "city": geo.get("city"), "isp": geo.get("isp"), "org": geo.get("org")}
    except Exception:
        results["geo"] = None
    return ToolResult(tool_name="reverse-dns", target=ip, status="completed", results=results)

@api_router.post("/tools/mac-lookup", response_model=ToolResult)
async def mac_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("mac-lookup", input.target, request, user)
    raw_mac = input.target
    mac_clean = raw_mac.replace(':', '').replace('-', '').replace('.', '').upper()
    oui = mac_clean[:6]
    vendor = "Unknown"
    try:
        resp = requests.get(f"https://api.macvendors.com/{oui}", timeout=5, headers={"User-Agent": "YN-CyberToolkit"})
        if resp.status_code == 200:
            vendor = resp.text.strip()
        elif resp.status_code == 404:
            vendor = "Not found in database"
    except Exception:
        vendor = "Lookup failed"
    results = {"mac": raw_mac, "oui": oui, "vendor": vendor, "normalized": ':'.join(mac_clean[i:i+2] for i in range(0, min(len(mac_clean), 12), 2))}
    return ToolResult(tool_name="mac-lookup", target=raw_mac, status="completed", results=results)

@api_router.post("/tools/email-breach", response_model=ToolResult)
async def email_breach_check(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("email-breach", input.target, request, user)
    email = input.target
    hibp_key = os.environ.get("HIBP_API_KEY")
    if hibp_key:
        try:
            resp = requests.get(f"https://haveibeenpwned.com/api/v3/breachedaccount/{email}", headers={"hibp-api-key": hibp_key, "User-Agent": "YN-CyberToolkit"}, timeout=10)
            if resp.status_code == 200:
                breach_data = resp.json()
                results = {"email": email, "breached": True, "count": len(breach_data), "breaches": [{"name": b["Name"], "date": b.get("BreachDate"), "data_classes": b.get("DataClasses", [])} for b in breach_data[:20]], "risk_score": min(70 + len(breach_data) * 5, 100), "recommendation": "Change passwords immediately and enable 2FA"}
            elif resp.status_code == 404:
                results = {"email": email, "breached": False, "count": 0, "breaches": [], "risk_score": 10, "recommendation": "No known breaches. Keep using strong unique passwords."}
            else:
                results = {"email": email, "breached": "unknown", "count": 0, "breaches": None, "risk_score": 50, "recommendation": f"HIBP API returned status {resp.status_code}"}
        except Exception as e:
            results = {"email": email, "breached": "unknown", "error": str(e)[:100], "risk_score": 50}
    else:
        # Password hash check via k-anonymity (no API key needed)
        results = {"email": email, "breached": "unknown", "count": 0, "breaches": None, "risk_score": 50, "recommendation": "HIBP API key not configured. Add HIBP_API_KEY to .env for real breach data."}
    return ToolResult(tool_name="email-breach", target=email, status="completed", results=results)

@api_router.post("/tools/metadata-extractor", response_model=ToolResult)
async def metadata_extractor(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("metadata-extractor", input.target, request, user)
    validated = _validate_url(input.target)
    if "error" in validated:
        return ToolResult(tool_name="metadata-extractor", target=input.target, status="error", results=validated)
    url = validated["url"]
    try:
        response = requests.get(url, timeout=10, headers={"User-Agent": "YN-CyberToolkit/2.0"})
        soup = BeautifulSoup(response.text[:30000], 'html.parser')
        title_tag = soup.find('title')
        desc_tag = soup.find('meta', attrs={'name': 'description'})
        og_img = soup.find('meta', attrs={'property': 'og:image'})
        og_title = soup.find('meta', attrs={'property': 'og:title'})
        results = {"url": url, "title": title_tag.get_text().strip() if title_tag else None, "description": desc_tag['content'] if desc_tag and desc_tag.get('content') else None, "og_image": og_img['content'] if og_img and og_img.get('content') else None, "og_title": og_title['content'] if og_title and og_title.get('content') else None, "content_type": response.headers.get('content-type'), "content_length": response.headers.get('content-length'), "last_modified": response.headers.get('last-modified'), "server": response.headers.get('server')}
    except requests.exceptions.RequestException as e:
        results = {"url": url, "error": str(e)[:200]}
    return ToolResult(tool_name="metadata-extractor", target=url, status="completed", results=results)

@api_router.post("/tools/ssl-info", response_model=ToolResult)
async def ssl_certificate_info(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("ssl-info", input.target, request, user)
    import ssl as ssl_mod
    from datetime import datetime as dt
    domain = input.target.replace('https://', '').replace('http://', '').split('/')[0].strip()
    try:
        context = ssl_mod.create_default_context()
        with socket.create_connection((domain, 443), timeout=10) as sock:
            with context.wrap_socket(sock, server_hostname=domain) as ssock:
                cert = ssock.getpeercert()
                issuer = dict(x[0] for x in cert.get('issuer', []))
                subject = dict(x[0] for x in cert.get('subject', []))
                not_before = cert.get('notBefore', '')
                not_after = cert.get('notAfter', '')
                sans = [x[1] for x in cert.get('subjectAltName', [])]
                # Validity analysis
                validity_status = "valid"
                risk_flags = []
                try:
                    exp_date = dt.strptime(not_after, "%b %d %H:%M:%S %Y %Z")
                    if exp_date < dt.now():
                        validity_status = "expired"
                        risk_flags.append("Certificate has expired")
                    elif (exp_date - dt.now()).days < 30:
                        validity_status = "expiring_soon"
                        risk_flags.append(f"Certificate expires in {(exp_date - dt.now()).days} days")
                except Exception:
                    pass
                # Security grade
                grade = "A"
                if validity_status == "expired":
                    grade = "F"
                elif validity_status == "expiring_soon":
                    grade = "B"
                if not sans:
                    risk_flags.append("No Subject Alternative Names")
                    grade = "C" if grade == "A" else grade
                results = {"domain": domain, "issuer": issuer.get("organizationName", str(issuer)), "subject": subject.get("commonName", str(subject)), "validity": {"from": not_before, "until": not_after, "status": validity_status}, "security_grade": grade, "risk_flags": risk_flags, "san": {"count": len(sans), "top_10": sans[:10]}, "serial_number": cert.get('serialNumber')}
    except Exception as e:
        results = {"domain": domain, "error": str(e)[:200]}
    return ToolResult(tool_name="ssl-info", target=domain, status="completed", results=results)

@api_router.post("/tools/wayback", response_model=ToolResult)
async def wayback_machine_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("wayback", input.target, request, user)
    url = input.target.strip()
    if not url.startswith('http'):
        url = f"https://{url}"
    try:
        response = requests.get(f"https://archive.org/wayback/available?url={url}", timeout=10)
        data = response.json()
        snapshots = data.get("archived_snapshots", {})
        closest = snapshots.get("closest", {})
        results = {"url": url, "available": closest.get("available", False), "closest_snapshot": {"timestamp": closest.get("timestamp"), "archive_url": closest.get("url")} if closest else None}
    except Exception as e:
        results = {"url": url, "error": str(e)[:200]}
    return ToolResult(tool_name="wayback", target=url, status="completed", results=results)

@api_router.post("/tools/robots-sitemap", response_model=ToolResult)
async def robots_sitemap_analyzer(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("robots-sitemap", input.target, request, user)
    domain = input.target.strip()
    if not domain.startswith('http'):
        domain = f"https://{domain}"
    domain = domain.rstrip('/')
    robots_result = {"exists": False, "url": f"{domain}/robots.txt", "has_disallow": False, "sitemap_refs": []}
    sitemap_result = {"exists": False, "url": None}
    try:
        r = requests.get(f"{domain}/robots.txt", timeout=8, headers={"User-Agent": "YN-CyberToolkit/2.0"})
        if r.status_code == 200 and len(r.text) > 10:
            robots_result["exists"] = True
            robots_result["has_disallow"] = "disallow" in r.text.lower()
            for line in r.text.split('\n'):
                if line.strip().lower().startswith('sitemap:'):
                    robots_result["sitemap_refs"].append(line.split(':', 1)[-1].strip())
            robots_result["content_preview"] = r.text[:1500]
    except Exception:
        pass
    for sm_path in ["/sitemap.xml", "/sitemap_index.xml"]:
        try:
            r = requests.get(f"{domain}{sm_path}", timeout=8, headers={"User-Agent": "YN-CyberToolkit/2.0"})
            if r.status_code == 200 and ('<?xml' in r.text[:100] or '<urlset' in r.text[:500] or '<sitemapindex' in r.text[:500]):
                sitemap_result["exists"] = True
                sitemap_result["url"] = f"{domain}{sm_path}"
                sitemap_result["size_bytes"] = len(r.text)
                break
        except Exception:
            pass
    results = {"domain": domain, "robots": robots_result, "sitemap": sitemap_result}
    return ToolResult(tool_name="robots-sitemap", target=domain, status="completed", results=results)

@api_router.post("/tools/google-dorks", response_model=ToolResult)
async def google_dorks_generator(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("google-dorks", input.target, request, user)
    target = input.target.strip()
    categories = {
        "seo_analysis": [f'site:{target}', f'site:{target} intext:"about"', f'site:{target} intext:"contact"', f'site:{target} intext:"team"'],
        "public_files": [f'site:{target} filetype:pdf', f'site:{target} filetype:doc', f'site:{target} filetype:xlsx', f'site:{target} filetype:pptx'],
        "index_visibility": [f'site:{target} intitle:"index of"', f'site:{target} inurl:files', f'site:{target} inurl:downloads'],
        "api_surface": [f'site:{target} inurl:api', f'site:{target} inurl:docs', f'site:{target} inurl:swagger', f'site:{target} inurl:graphql'],
    }
    results = {"target": target, "categories": categories, "total_dorks": sum(len(v) for v in categories.values()), "summary": {"risk_level": "low", "purpose": "search intelligence — safe OSINT reconnaissance"}}
    return ToolResult(tool_name="google-dorks", target=target, status="completed", results=results)

@api_router.post("/tools/link-extractor", response_model=ToolResult)
async def link_extractor(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("link-extractor", input.target, request, user)
    from urllib.parse import urljoin, urlparse
    validated = _validate_url(input.target)
    if "error" in validated:
        return ToolResult(tool_name="link-extractor", target=input.target, status="error", results=validated)
    url = validated["url"]
    try:
        response = requests.get(url, timeout=10, headers={"User-Agent": "YN-CyberToolkit/2.0"})
        soup = BeautifulSoup(response.text, 'html.parser')
        seen = set()
        internal, external = [], []
        base_domain = urlparse(url).netloc
        for tag in soup.find_all('a', href=True):
            href = urljoin(url, tag['href'])
            if href in seen:
                continue
            seen.add(href)
            text = tag.get_text(strip=True)[:80]
            parsed_href = urlparse(href)
            if parsed_href.netloc == base_domain or not parsed_href.netloc:
                internal.append({"href": href, "text": text})
            elif parsed_href.scheme in ('http', 'https'):
                external.append({"href": href, "text": text})
        results = {"url": url, "total_links": len(internal) + len(external), "internal_links": internal[:50], "external_links": external[:50], "internal_count": len(internal), "external_count": len(external)}
    except requests.exceptions.RequestException as e:
        results = {"url": url, "error": str(e)[:200]}
    return ToolResult(tool_name="link-extractor", target=url, status="completed", results=results)

@api_router.post("/tools/traceroute", response_model=ToolResult)
async def traceroute_tool(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("traceroute", input.target, request, user)
    host = input.target.strip()
    try:
        result = subprocess.run(['traceroute', '-m', '15', '-w', '2', host], capture_output=True, text=True, timeout=30)
        hops = []
        for line in result.stdout.splitlines():
            if re.match(r'^\s*\d+', line):
                hops.append(line.strip())
        results = {"host": host, "hops": hops[:15], "total_hops": len(hops)}
        if not hops and result.stderr:
            results["note"] = "Traceroute may not be available in this environment"
    except FileNotFoundError:
        results = {"host": host, "error": "Traceroute not installed", "hops": []}
    except subprocess.TimeoutExpired:
        results = {"host": host, "error": "Traceroute timed out", "hops": []}
    except Exception as e:
        results = {"host": host, "error": str(e)[:200], "hops": []}
    return ToolResult(tool_name="traceroute", target=host, status="completed", results=results)

@api_router.post("/tools/asn-lookup", response_model=ToolResult)
async def asn_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("asn-lookup", input.target, request, user)
    ip = input.target.strip()
    try:
        response = requests.get(f"https://ipinfo.io/{ip}/json", timeout=10, headers={"User-Agent": "YN-CyberToolkit/2.0"})
        if response.status_code != 200:
            results = {"ip": ip, "error": f"API returned HTTP {response.status_code}"}
        else:
            try:
                data = response.json()
            except ValueError:
                data = {}
            org = data.get("org", "Unknown")
            asn_num = org.split()[0] if org.startswith("AS") else "Unknown"
            results = {"ip": ip, "asn": asn_num, "org": org, "hostname": data.get("hostname"), "city": data.get("city"), "region": data.get("region"), "country": data.get("country"), "loc": data.get("loc"), "timezone": data.get("timezone")}
    except Exception as e:
        results = {"ip": ip, "error": str(e)[:200]}
    return ToolResult(tool_name="asn-lookup", target=ip, status="completed", results=results)

@api_router.post("/tools/hash-lookup", response_model=ToolResult)
async def hash_identifier(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("hash-lookup", input.target, request, user)
    h = input.target.strip()
    length = len(h)
    possible = []
    confidence = "low"
    if re.fullmatch(r'[a-fA-F0-9]{32}', h):
        possible = ["MD5", "MD4", "NTLM"]
        confidence = "high"
    elif re.fullmatch(r'[a-fA-F0-9]{40}', h):
        possible = ["SHA-1"]
        confidence = "high"
    elif re.fullmatch(r'[a-fA-F0-9]{64}', h):
        possible = ["SHA-256", "SHA-3-256"]
        confidence = "high"
    elif re.fullmatch(r'[a-fA-F0-9]{128}', h):
        possible = ["SHA-512", "SHA-3-512"]
        confidence = "high"
    elif h.startswith("$2a$") or h.startswith("$2b$") or h.startswith("$2y$"):
        possible = ["bcrypt"]
        confidence = "high"
    elif h.startswith("$6$"):
        possible = ["SHA-512 crypt"]
        confidence = "high"
    elif h.startswith("$5$"):
        possible = ["SHA-256 crypt"]
        confidence = "high"
    elif h.startswith("$1$"):
        possible = ["MD5 crypt"]
        confidence = "high"
    elif re.fullmatch(r'[a-fA-F0-9]+', h):
        possible = ["Unknown hex hash"]
        confidence = "low"
    else:
        possible = ["Unknown format"]
        confidence = "low"
    results = {"hash": h, "length": length, "possible_types": possible, "confidence": confidence}
    return ToolResult(tool_name="hash-lookup", target=h, status="completed", results=results)

@api_router.post("/tools/cve-search", response_model=ToolResult)
async def cve_search(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("cve-search", input.target, request, user)
    query = input.target.strip()
    try:
        response = requests.get(f"https://services.nvd.nist.gov/rest/json/cves/2.0?keywordSearch={requests.utils.quote(query)}&resultsPerPage=10", timeout=15, headers={"User-Agent": "YN-CyberToolkit/2.0"})
        if response.status_code != 200:
            results = {"query": query, "error": f"NVD API returned HTTP {response.status_code}"}
        else:
            try:
                data = response.json()
            except ValueError:
                results = {"query": query, "error": "Invalid JSON from NVD API"}
                return ToolResult(tool_name="cve-search", target=query, status="completed", results=results)
            vulns = []
            for item in data.get("vulnerabilities", [])[:10]:
                cve = item.get("cve", {})
                cve_id = cve.get("id", "Unknown")
                desc = ""
                for d in cve.get("descriptions", []):
                    if d.get("lang") == "en":
                        desc = d.get("value", "")
                        break
                # CVSS score
                metrics = cve.get("metrics", {})
                cvss_score = None
                severity = None
                for key in ["cvssMetricV31", "cvssMetricV30", "cvssMetricV2"]:
                    if key in metrics and metrics[key]:
                        cvss_data = metrics[key][0].get("cvssData", {})
                        cvss_score = cvss_data.get("baseScore")
                        severity = cvss_data.get("baseSeverity") or metrics[key][0].get("baseSeverity")
                        break
                vulns.append({"cve_id": cve_id, "description": desc[:300], "cvss_score": cvss_score, "severity": severity})
            results = {"query": query, "total_found": len(vulns), "vulnerabilities": vulns}
    except requests.exceptions.Timeout:
        results = {"query": query, "error": "NVD API request timed out"}
    except Exception as e:
        results = {"query": query, "error": str(e)[:200]}
    return ToolResult(tool_name="cve-search", target=query, status="completed", results=results)

@api_router.post("/tools/banner-grab", response_model=ToolResult)
async def banner_grabbing(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("banner-grab", input.target, request, user)
    raw = input.target.strip()
    # Parse host:port or "host port" formats
    host, port = raw, 80
    if ':' in raw:
        parts = raw.split(':')
        host = parts[0].strip()
        try:
            port = int(parts[1].strip())
        except ValueError:
            port = 80
    elif ' ' in raw:
        parts = raw.split()
        host = parts[0].strip()
        try:
            port = int(parts[1].strip())
        except (ValueError, IndexError):
            port = 80
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        sock.connect((host, port))
        sock.send(f'HEAD / HTTP/1.1\r\nHost: {host}\r\n\r\n'.encode())
        banner = sock.recv(1024).decode('utf-8', errors='ignore')
        sock.close()
        results = {"host": host, "port": port, "banner": banner.strip()}
    except socket.gaierror:
        results = {"host": host, "port": port, "error": "DNS resolution failed (invalid hostname)"}
    except ConnectionRefusedError:
        results = {"host": host, "port": port, "error": "Connection refused (port closed or blocked)"}
    except Exception as e:
        results = {"host": host, "port": port, "error": str(e)[:200]}
    return ToolResult(tool_name="banner-grab", target=raw, status="completed", results=results)

@api_router.post("/tools/ping-sweep", response_model=ToolResult)
async def ping_sweep(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("ping-sweep", input.target, request, user)
    import ipaddress
    base_ip = input.target.strip()
    # Normalize: accept "192.168.1.1" or "192.168.1.0/24"
    try:
        if '/' not in base_ip:
            parts = base_ip.split('.')
            if len(parts) == 4:
                base_ip = f"{'.'.join(parts[:3])}.0/24"
            else:
                return ToolResult(tool_name="ping-sweep", target=base_ip, status="error", results={"error": "Invalid IP format"})
        network = ipaddress.ip_network(base_ip, strict=False)
    except ValueError as e:
        return ToolResult(tool_name="ping-sweep", target=base_ip, status="error", results={"error": str(e)})
    alive = []
    hosts_to_check = list(network.hosts())[:20]  # limit to 20
    for ip in hosts_to_check:
        ip_str = str(ip)
        for check_port in [80, 443, 22]:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(0.5)
                s.connect((ip_str, check_port))
                s.close()
                alive.append({"ip": ip_str, "port": check_port, "service": get_service_name(check_port)})
                break
            except Exception:
                pass
    results = {"network": str(network), "alive_hosts": alive, "scanned": len(hosts_to_check), "method": "TCP probe (ports 80, 443, 22)"}
    return ToolResult(tool_name="ping-sweep", target=str(network), status="completed", results=results)

# ========== EXPLOITATION TOOLS (Defensive Analyzers) ==========

@api_router.post("/tools/sqli-test", response_model=ToolResult)
async def sql_injection_tester(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("sqli-test", input.target, request, user)
    from urllib.parse import urlparse, parse_qs
    url = input.target
    parsed = urlparse(url if url.startswith('http') else f"https://{url}")
    params = parse_qs(parsed.query)
    risk_score = 0
    findings = []
    patterns = [(r"'", "Single quote (string escape)"), (r"--", "SQL comment marker"), (r";", "Query separator"), (r"(?i)\b(OR|AND)\b\s+\d", "Logical operator with value"), (r"(?i)(UNION|SELECT|INSERT|DELETE|DROP|UPDATE)", "SQL keyword detected")]
    for param, values in params.items():
        for value in values:
            for pattern, label in patterns:
                if re.search(pattern, value):
                    risk_score += 1
                    findings.append({"param": param, "value": value[:50], "issue": label})
    risk_level = "LOW" if risk_score == 0 else "MEDIUM" if risk_score <= 2 else "HIGH"
    results = {"url": url, "risk_level": risk_level, "risk_score": risk_score, "findings": findings, "params_analyzed": len(params), "recommendation": "Use parameterized queries, input validation, and ORM protection", "note": "Defensive analysis only — no payloads were sent"}
    return ToolResult(tool_name="sqli-test", target=url, status="completed", results=results)

@api_router.post("/tools/xss-scan", response_model=ToolResult)
async def xss_scanner(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("xss-scan", input.target, request, user)
    from urllib.parse import urlparse, parse_qs
    url = input.target
    parsed = urlparse(url if url.startswith('http') else f"https://{url}")
    params = parse_qs(parsed.query)
    risk_score = 0
    findings = []
    patterns = [(r"<", "HTML tag opening"), (r">", "HTML tag closing"), (r"javascript:", "JS protocol handler"), (r"on\w+\s*=", "Event handler attribute"), (r"<script", "Script tag"), (r"<img", "Image tag (potential onerror)")]
    for param, values in params.items():
        for value in values:
            for pattern, label in patterns:
                if re.search(pattern, value, re.IGNORECASE):
                    risk_score += 1
                    findings.append({"param": param, "value": value[:50], "issue": label})
    risk_level = "LOW" if risk_score == 0 else "MEDIUM" if risk_score <= 2 else "HIGH"
    results = {"url": url, "risk_level": risk_level, "risk_score": risk_score, "findings": findings, "recommendation": "Use output encoding (HTML/JS escaping), sanitize inputs, apply CSP headers", "note": "Defensive analysis only — no payloads were injected"}
    return ToolResult(tool_name="xss-scan", target=url, status="completed", results=results)

@api_router.post("/tools/dir-bruteforce", response_model=ToolResult)
async def directory_bruteforcer(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("dir-bruteforce", input.target, request, user)
    validated = _validate_url(input.target)
    if "error" in validated:
        return ToolResult(tool_name="dir-bruteforce", target=input.target, status="error", results=validated)
    url = validated["url"].rstrip('/')
    paths = ['/admin', '/login', '/dashboard', '/api', '/config', '/backup', '/.env', '/test', '/uploads', '/.git', '/wp-admin', '/phpmyadmin', '/panel', '/console', '/docs', '/swagger']
    details = []
    exposed = []
    for path in paths:
        full_url = f"{url}{path}"
        try:
            r = requests.head(full_url, timeout=4, allow_redirects=False, headers={"User-Agent": "YN-CyberToolkit/2.0"})
            status = r.status_code
            if status == 200:
                exposed.append(full_url)
                details.append({"path": path, "status": status, "risk": "HIGH — publicly accessible"})
            elif status in (401, 403):
                details.append({"path": path, "status": status, "risk": "MEDIUM — exists but protected"})
            elif status in (301, 302):
                details.append({"path": path, "status": status, "risk": "LOW — redirect"})
            else:
                details.append({"path": path, "status": status, "risk": "LOW — not found"})
        except Exception:
            details.append({"path": path, "status": "error", "risk": "UNKNOWN"})
    results = {"base_url": url, "found_exposed": exposed, "total_tested": len(paths), "details": details}
    return ToolResult(tool_name="dir-bruteforce", target=url, status="completed", results=results)

@api_router.post("/tools/cors-scan", response_model=ToolResult)
async def cors_misconfiguration_scanner(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("cors-scan", input.target, request, user)
    validated = _validate_url(input.target)
    if "error" in validated:
        return ToolResult(tool_name="cors-scan", target=input.target, status="error", results=validated)
    url = validated["url"]
    try:
        r = requests.get(url, headers={'Origin': 'https://evil-test.com', 'User-Agent': 'YN-CyberToolkit/2.0'}, timeout=10, verify=True)
        acao = r.headers.get('Access-Control-Allow-Origin', 'NOT SET')
        acac = r.headers.get('Access-Control-Allow-Credentials', 'NOT SET')
        risk_score = 0
        findings = []
        if acao == '*':
            risk_score += 40
            findings.append("Wildcard ACAO (*) — allows any origin")
        if acao == 'https://evil-test.com':
            risk_score += 60
            findings.append("Origin reflected — server echoes attacker origin")
        if acac.lower() == 'true' and acao != 'NOT SET':
            risk_score += 30
            findings.append("Credentials allowed with permissive ACAO")
        risk_level = "LOW" if risk_score <= 20 else "MEDIUM" if risk_score <= 50 else "HIGH"
        results = {"url": url, "acao": acao, "acac": acac, "risk_level": risk_level, "risk_score": risk_score, "findings": findings}
    except requests.exceptions.SSLError:
        results = {"url": url, "error": "SSL verification failed"}
    except Exception as e:
        results = {"url": url, "error": str(e)[:200]}
    return ToolResult(tool_name="cors-scan", target=url, status="completed", results=results)

@api_router.post("/tools/open-redirect", response_model=ToolResult)
async def open_redirect_scanner(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("open-redirect", input.target, request, user)
    from urllib.parse import urlparse, parse_qs
    url = input.target
    parsed = urlparse(url if url.startswith('http') else f"https://{url}")
    params = parse_qs(parsed.query)
    redirect_keywords = ["redirect", "url", "next", "return", "returnUrl", "returnTo", "continue", "goto", "dest", "destination", "redir", "redirect_uri"]
    findings = []
    risk = "LOW"
    for param in params:
        if param.lower() in [k.lower() for k in redirect_keywords]:
            value = params[param][0]
            findings.append({"parameter": param, "value": value[:100], "issue": "Redirect parameter detected"})
            if value.startswith("http"):
                risk = "HIGH"
            elif value.startswith("//"):
                risk = "MEDIUM"
            else:
                risk = "LOW" if risk == "LOW" else risk
    results = {"url": url, "risk_level": risk, "findings": findings, "redirect_params_found": len(findings), "recommendation": "Validate redirect URLs against an allowlist of trusted domains", "note": "Defensive analysis only — no redirect exploitation attempted"}
    return ToolResult(tool_name="open-redirect", target=url, status="completed", results=results)

@api_router.post("/tools/lfi-test", response_model=ToolResult)
async def lfi_tester(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("lfi-test", input.target, request, user)
    from urllib.parse import urlparse, parse_qs
    url = input.target
    parsed = urlparse(url if url.startswith('http') else f"https://{url}")
    params = parse_qs(parsed.query)
    findings = []
    risk_score = 0
    lfi_patterns = [(r"\.\./", "Directory traversal pattern"), (r"\.\.", "Parent directory reference"), (r"etc/passwd", "Sensitive file reference"), (r"boot\.ini", "Windows system file reference"), (r"%2e%2e", "URL-encoded traversal"), (r"php://", "PHP stream wrapper"), (r"file://", "File protocol")]
    for param, values in params.items():
        for value in values:
            for pattern, label in lfi_patterns:
                if re.search(pattern, value, re.IGNORECASE):
                    risk_score += 1
                    findings.append({"param": param, "value": value[:60], "issue": label})
    risk_level = "LOW" if risk_score == 0 else "MEDIUM" if risk_score <= 2 else "HIGH"
    results = {"url": url, "risk_level": risk_level, "risk_score": risk_score, "findings": findings, "recommendation": "Restrict file access to safe directories, validate and sanitize all file path inputs", "note": "Defensive analysis only — no file access was attempted"}
    return ToolResult(tool_name="lfi-test", target=url, status="completed", results=results)

@api_router.post("/tools/jwt-analyzer", response_model=ToolResult)
async def jwt_analyzer(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("jwt-analyzer", input.target, request, user)
    token = input.target.strip()
    parts = token.split('.')
    if len(parts) != 3:
        return ToolResult(tool_name="jwt-analyzer", target=token[:50], status="error", results={"error": "Invalid JWT format — must have 3 dot-separated parts"})
    try:
        header = json.loads(base64.urlsafe_b64decode(parts[0] + '=='))
        payload_data = json.loads(base64.urlsafe_b64decode(parts[1] + '=='))
        score = 100
        findings = []
        alg = header.get('alg', 'unknown')
        if alg == 'none':
            score = 0
            findings.append("CRITICAL: Algorithm 'none' — signature not required")
        elif alg in ('HS256', 'HS384', 'HS512'):
            score -= 10
            findings.append(f"Symmetric algorithm ({alg}) — weaker than RSA/EC")
        elif alg in ('RS256', 'RS384', 'RS512', 'ES256', 'ES384', 'ES512'):
            score += 5
        exp = payload_data.get('exp')
        if exp:
            if exp < int(time.time()):
                score -= 30
                findings.append("Token is EXPIRED")
            else:
                remaining = (exp - int(time.time())) / 3600
                if remaining > 8760:
                    score -= 15
                    findings.append(f"Very long expiry: {remaining:.0f} hours")
        else:
            score -= 20
            findings.append("Missing 'exp' claim — token never expires")
        if not payload_data.get('iss'):
            score -= 5
            findings.append("Missing 'iss' (issuer) claim")
        if not payload_data.get('aud'):
            score -= 5
            findings.append("Missing 'aud' (audience) claim")
        if payload_data.get('role') == 'admin' or payload_data.get('admin') is True or payload_data.get('is_admin') is True:
            score -= 15
            findings.append("Admin/elevated privileges detected in claims")
        score = max(0, min(100, score))
        risk = "LOW" if score >= 80 else "MEDIUM" if score >= 50 else "HIGH"
        results = {"header": header, "payload": payload_data, "findings": findings, "security_score": score, "risk_level": risk, "recommendation": "Use RS256+, set short expiry, include iss/aud/exp claims"}
    except Exception as e:
        results = {"error": f"Failed to decode JWT: {str(e)[:100]}"}
    return ToolResult(tool_name="jwt-analyzer", target=token[:50], status="completed", results=results)

@api_router.post("/tools/payload-encoder", response_model=ToolResult)
async def payload_encoder(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("payload-encoder", input.target, request, user)
    import html as html_mod
    import urllib.parse
    text = input.target
    results = {"original": text, "url_encoded": urllib.parse.quote(text), "base64": base64.b64encode(text.encode()).decode(), "html_encoded": html_mod.escape(text), "hex": text.encode().hex(), "unicode_escaped": ''.join(f'\\u{ord(c):04x}' for c in text), "note": "All encodings are safe, reversible text transformations"}
    return ToolResult(tool_name="payload-encoder", target=text[:50], status="completed", results=results)

@api_router.post("/tools/reverse-shell", response_model=ToolResult)
async def reverse_shell_simulator(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("reverse-shell", input.target, request, user)
    mode = input.options.get("mode", "explain") if input.options else "explain"
    results = {
        "mode": mode,
        "concept": "A reverse shell is a technique where a target system initiates an outbound connection to an attacker-controlled server, giving the attacker remote command-line access.",
        "simulation_flow": [
            {"step": 1, "action": "Attacker sets up listener (simulated)", "status": "SIMULATED"},
            {"step": 2, "action": "Target system initiates outbound connection (simulated)", "status": "SIMULATED"},
            {"step": 3, "action": "Security engine detects suspicious outbound traffic", "status": "DETECTED"},
            {"step": 4, "action": "Connection BLOCKED by firewall policy", "status": "BLOCKED"},
        ],
        "defense": {
            "firewall": "Block unknown outbound connections on non-standard ports",
            "monitoring": "Detect unusual shell-like traffic patterns (netcat, bash, powershell)",
            "best_practice": "Disable unused remote execution services, apply least-privilege access",
            "ids_rule": "Alert on outbound connections to uncommon ports from server processes",
        },
        "risk_level": "HIGH",
        "warning": "EDUCATIONAL SIMULATION ONLY — No real connections were made. No commands were executed."
    }
    return ToolResult(tool_name="reverse-shell", target="simulation", status="completed", results=results)

@api_router.post("/tools/clickjacking", response_model=ToolResult)
async def clickjacking_tester(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("clickjacking", input.target, request, user)
    validated = _validate_url(input.target)
    if "error" in validated:
        return ToolResult(tool_name="clickjacking", target=input.target, status="error", results=validated)
    url = validated["url"]
    try:
        r = requests.get(url, timeout=10, headers={"User-Agent": "YN-CyberToolkit/2.0"})
        xfo = r.headers.get('X-Frame-Options', 'MISSING')
        csp = r.headers.get('Content-Security-Policy', 'MISSING')
        risk_score = 0
        findings = []
        if xfo == 'MISSING':
            risk_score += 40
            findings.append("X-Frame-Options header not set")
        elif xfo.upper() == 'DENY':
            findings.append("X-Frame-Options: DENY (strong protection)")
        elif xfo.upper() == 'SAMEORIGIN':
            risk_score += 10
            findings.append("X-Frame-Options: SAMEORIGIN (partial protection)")
        if 'frame-ancestors' not in csp:
            risk_score += 40
            findings.append("CSP frame-ancestors directive missing")
        else:
            findings.append("CSP frame-ancestors present")
        risk_level = "LOW" if risk_score <= 20 else "MEDIUM" if risk_score <= 60 else "HIGH"
        results = {"url": url, "x_frame_options": xfo, "content_security_policy": csp[:200], "risk_level": risk_level, "risk_score": risk_score, "findings": findings, "recommendation": "Add 'Content-Security-Policy: frame-ancestors none' and 'X-Frame-Options: DENY'"}
    except Exception as e:
        results = {"url": url, "error": str(e)[:200]}
    return ToolResult(tool_name="clickjacking", target=url, status="completed", results=results)

# ========== STRESS TESTING (Simulated) ==========

@api_router.post("/tools/stress-simulate", response_model=ToolResult)
async def stress_test_simulate(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("stress-simulate", input.target, request, user)
    import random
    target = input.target
    try:
        req_count = int(input.options.get("requests", 1000)) if input.options else 1000
    except (ValueError, TypeError):
        req_count = 1000
    req_count = min(max(req_count, 10), 10000)
    capacity = 2000
    rand_factor = 0.8 + random.random() * 0.4
    cpu = min(100, (req_count / capacity) * 100 * rand_factor)
    ram = min(16, 1 + req_count * 0.002)
    response_delay = round(100 + cpu * 20)
    if cpu > 90:
        status_label = "CRITICAL"
    elif cpu > 70:
        status_label = "WARNING"
    else:
        status_label = "STABLE"
    results = {"target": target, "requests_simulated": req_count, "cpu_load_percent": round(cpu, 1), "ram_usage_gb": round(ram, 2), "response_delay_ms": response_delay, "system_status": status_label, "warning": "SIMULATION ONLY — No real traffic was generated. All values are computed estimates."}
    return ToolResult(tool_name="stress-simulate", target=target, status="completed", results=results)

# ========== PHISHING SIMULATION (Educational) ==========

@api_router.post("/tools/homoglyph", response_model=ToolResult)
async def homoglyph_generator(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("homoglyph", input.target, request, user)
    domain = input.target.strip().lower()
    # Extended cross-alphabet substitution map
    glyph_map = {
        'a': ('а', 'Cyrillic A'), 'e': ('е', 'Cyrillic IE'), 'o': ('о', 'Cyrillic O'),
        'c': ('с', 'Cyrillic ES'), 'p': ('р', 'Cyrillic ER'), 'i': ('і', 'Cyrillic I'),
        'x': ('х', 'Cyrillic KHA'), 'y': ('у', 'Cyrillic U'), 'k': ('к', 'Cyrillic KA'),
        'l': ('ӏ', 'Cyrillic Palochka'), 'n': ('п', 'Cyrillic PE'), 'h': ('һ', 'Cyrillic Shha'),
    }
    # Generate full lookalike
    lookalike = ""
    substitutions = []
    risk_score = 0
    for ch in domain:
        if ch in glyph_map:
            fake, label = glyph_map[ch]
            lookalike += fake
            substitutions.append({"original": ch, "replacement": fake, "type": label})
            risk_score += 12
        else:
            lookalike += ch
    risk_score = min(risk_score, 100)
    # Generate per-character variants
    single_variants = []
    for i, ch in enumerate(domain):
        if ch in glyph_map:
            v = domain[:i] + glyph_map[ch][0] + domain[i+1:]
            single_variants.append(v)
    risk_level = "LOW" if risk_score <= 20 else "MEDIUM" if risk_score <= 50 else "HIGH" if risk_score <= 80 else "CRITICAL"
    results = {
        "original": domain,
        "full_lookalike": lookalike,
        "single_char_variants": single_variants[:8],
        "substitutions": substitutions,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "total_substitutable_chars": len(substitutions),
        "insight": "Homoglyph attacks use visually identical Unicode characters from other alphabets (Cyrillic, Greek) to create domains that look legitimate but redirect to malicious sites. Always verify URLs character-by-character.",
        "warning": "EDUCATIONAL SIMULATION ONLY — No real domains created or registered"
    }
    return ToolResult(tool_name="homoglyph", target=domain, status="completed", results=results)

@api_router.post("/tools/typosquat", response_model=ToolResult)
async def typosquatting_generator(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("typosquat", input.target, request, user)
    full_domain = input.target.strip().lower()
    parts = full_domain.split('.')
    name = parts[0]
    tld = '.'.join(parts[1:]) if len(parts) > 1 else 'com'
    variants = []
    # 1. Missing character
    for i in range(len(name)):
        v = name[:i] + name[i+1:]
        if v:
            variants.append({"domain": f"{v}.{tld}", "type": "Missing character", "position": i})
    # 2. Repeated character
    for i in range(len(name)):
        v = name[:i] + name[i] + name[i:]
        variants.append({"domain": f"{v}.{tld}", "type": "Repeated character", "position": i})
    # 3. Transposition (swapped adjacent)
    for i in range(len(name) - 1):
        v = list(name)
        v[i], v[i+1] = v[i+1], v[i]
        variants.append({"domain": f"{''.join(v)}.{tld}", "type": "Transposition", "position": i})
    # 4. Character substitution (o→0, l→1, i→1)
    sub_map = {'o': '0', 'l': '1', 'i': '1', 's': '5', 'a': '4', 'e': '3'}
    for i, ch in enumerate(name):
        if ch in sub_map:
            v = name[:i] + sub_map[ch] + name[i+1:]
            variants.append({"domain": f"{v}.{tld}", "type": "Character substitution", "original": ch, "replacement": sub_map[ch]})
    # 5. Wrong TLD
    alt_tlds = ['co', 'cm', 'org', 'net', 'io', 'cc']
    for alt in alt_tlds:
        if alt != tld:
            variants.append({"domain": f"{name}.{alt}", "type": "Wrong TLD"})
    # 6. Added suffix
    for suffix in ['s', 'x', '-login', '-secure']:
        variants.append({"domain": f"{name}{suffix}.{tld}", "type": "Added suffix"})
    # Dedupe
    seen = set()
    unique_variants = []
    for v in variants:
        if v["domain"] not in seen and v["domain"] != full_domain:
            seen.add(v["domain"])
            unique_variants.append(v)
    count = len(unique_variants)
    risk_level = "LOW" if count <= 5 else "MEDIUM" if count <= 15 else "HIGH"
    results = {
        "original": full_domain,
        "variants": unique_variants[:30],
        "total_variants": count,
        "risk_level": risk_level,
        "generation_types": ["Missing character", "Repeated character", "Transposition", "Character substitution", "Wrong TLD", "Added suffix"],
        "insight": "Typosquatting exploits common typing mistakes. Attackers register misspelled versions of popular domains to catch users who mistype URLs. Browsers do not warn about similar-looking domains.",
        "warning": "EDUCATIONAL SIMULATION ONLY — No real domains tested or registered"
    }
    return ToolResult(tool_name="typosquat", target=full_domain, status="completed", results=results)

@api_router.post("/tools/email-header", response_model=ToolResult)
async def email_header_analyzer(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("email-header", input.target, request, user)
    headers = input.target
    headers_lower = headers.lower()
    risk_score = 0
    findings = []
    # SPF check
    spf_status = "UNKNOWN"
    if 'spf=pass' in headers_lower:
        spf_status = "PASS"
    elif 'spf=fail' in headers_lower or 'spf=softfail' in headers_lower:
        spf_status = "FAIL"
        risk_score += 35
        findings.append({"signal": "SPF Failure", "severity": "HIGH", "detail": "Sending domain not authorized — possible spoofing"})
    elif 'spf=neutral' in headers_lower:
        spf_status = "NEUTRAL"
        risk_score += 10
    # DKIM check
    dkim_status = "UNKNOWN"
    if 'dkim=pass' in headers_lower:
        dkim_status = "PASS"
    elif 'dkim=fail' in headers_lower:
        dkim_status = "FAIL"
        risk_score += 30
        findings.append({"signal": "DKIM Failure", "severity": "HIGH", "detail": "Email signature invalid — content may be tampered"})
    elif 'dkim' not in headers_lower:
        dkim_status = "MISSING"
        risk_score += 15
        findings.append({"signal": "DKIM Missing", "severity": "MEDIUM", "detail": "No DKIM signature found"})
    # DMARC check
    dmarc_status = "UNKNOWN"
    if 'dmarc=pass' in headers_lower:
        dmarc_status = "PASS"
    elif 'dmarc=fail' in headers_lower:
        dmarc_status = "FAIL"
        risk_score += 25
        findings.append({"signal": "DMARC Failure", "severity": "HIGH", "detail": "Domain alignment failed"})
    # From/Reply-To mismatch
    from_match = re.search(r'from:\s*.*?<([^>]+)>', headers, re.IGNORECASE)
    reply_match = re.search(r'reply-to:\s*.*?<([^>]+)>', headers, re.IGNORECASE)
    return_match = re.search(r'return-path:\s*.*?<([^>]+)>', headers, re.IGNORECASE)
    from_addr = from_match.group(1).lower() if from_match else None
    reply_addr = reply_match.group(1).lower() if reply_match else None
    return_addr = return_match.group(1).lower() if return_match else None
    sender_mismatch = False
    reply_mismatch = False
    if from_addr and return_addr and from_addr.split('@')[-1] != return_addr.split('@')[-1]:
        sender_mismatch = True
        risk_score += 25
        findings.append({"signal": "Sender Mismatch", "severity": "HIGH", "detail": f"From domain ({from_addr.split('@')[-1]}) differs from Return-Path ({return_addr.split('@')[-1]})"})
    if from_addr and reply_addr and from_addr.split('@')[-1] != reply_addr.split('@')[-1]:
        reply_mismatch = True
        risk_score += 20
        findings.append({"signal": "Reply-To Mismatch", "severity": "MEDIUM", "detail": f"Reply-To redirects to different domain ({reply_addr.split('@')[-1]})"})
    # Received chain analysis
    received_lines = [l.strip() for l in headers.split('\n') if l.strip().lower().startswith('received')]
    risk_score = min(risk_score, 100)
    risk_level = "LOW" if risk_score <= 25 else "MEDIUM" if risk_score <= 55 else "HIGH"
    results = {
        "authentication": {"spf": spf_status, "dkim": dkim_status, "dmarc": dmarc_status},
        "identity": {"from": from_addr, "reply_to": reply_addr, "return_path": return_addr, "sender_mismatch": sender_mismatch, "reply_to_mismatch": reply_mismatch},
        "received_chain": received_lines[:5],
        "hop_count": len(received_lines),
        "findings": findings,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "insight": "Phishing emails often fail SPF/DKIM checks and use mismatched sender domains. Always verify the From address matches the Return-Path and Reply-To fields.",
        "warning": "EDUCATIONAL ANALYSIS ONLY — No email sending or interception"
    }
    return ToolResult(tool_name="email-header", target="email_headers", status="completed", results=results)

# ========== DEEP LINK FORENSIC SCANNER ==========

@api_router.post("/tools/deep-link-scanner")
async def deep_link_forensic_scanner(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    """Deep Link Forensic Scanner - Comprehensive URL analysis"""
    await execute_tool("deep-link-scanner", input.target, request, user)
    
    url = input.target
    if not url.startswith('http'):
        url = f"https://{url}"
    
    from urllib.parse import urlparse, parse_qs
    import tldextract
    
    parsed = urlparse(url)
    extracted = tldextract.extract(url)
    
    # Initialize results
    trust_score = 100
    risk_level = "LOW"
    indicators = []
    scan_steps = []
    
    # Step 1: Domain Structure Analysis
    scan_steps.append({"step": "Domain Structure Analysis", "status": "scanning"})
    domain_analysis = {
        "full_domain": parsed.netloc,
        "subdomain": extracted.subdomain,
        "domain": extracted.domain,
        "suffix": extracted.suffix,
        "tld": extracted.suffix,
        "path": parsed.path,
        "query": parsed.query,
        "fragment": parsed.fragment
    }
    
    # Check for suspicious subdomains
    subdomain_parts = extracted.subdomain.split('.') if extracted.subdomain else []
    suspicious_subdomain_keywords = ['login', 'secure', 'account', 'verify', 'update', 'confirm', 'signin', 'auth', 'bank', 'paypal', 'amazon', 'microsoft', 'google', 'apple', 'facebook']
    
    if len(subdomain_parts) > 3:
        trust_score -= 15
        indicators.append({"type": "warning", "message": f"Excessive subdomain depth ({len(subdomain_parts)} levels)", "severity": "medium"})
    
    for keyword in suspicious_subdomain_keywords:
        if keyword in extracted.subdomain.lower():
            trust_score -= 10
            indicators.append({"type": "danger", "message": f"Suspicious keyword '{keyword}' in subdomain", "severity": "high"})
    
    scan_steps[0]["status"] = "complete"
    scan_steps[0]["findings"] = len([i for i in indicators])
    
    # Step 2: Protocol Security Check
    scan_steps.append({"step": "Protocol Security Check", "status": "scanning"})
    protocol_analysis = {
        "scheme": parsed.scheme,
        "is_https": parsed.scheme == "https",
        "port": parsed.port
    }
    
    if parsed.scheme != "https":
        trust_score -= 20
        indicators.append({"type": "danger", "message": "Not using HTTPS - connection not encrypted", "severity": "high"})
    
    # Check for HTTPS spoofing (HTTP with HTTPS in URL text)
    if "https" in url.lower() and parsed.scheme == "http":
        trust_score -= 25
        indicators.append({"type": "danger", "message": "HTTPS spoofing detected - URL mentions HTTPS but uses HTTP", "severity": "critical"})
    
    scan_steps[1]["status"] = "complete"
    scan_steps[1]["findings"] = 1 if parsed.scheme != "https" else 0
    
    # Step 3: Suspicious Pattern Detection
    scan_steps.append({"step": "Suspicious Pattern Detection", "status": "scanning"})
    suspicious_patterns = {
        "ip_address": bool(re.match(r'\d+\.\d+\.\d+\.\d+', parsed.netloc)),
        "encoded_chars": '%' in url,
        "double_slashes": '//' in parsed.path,
        "at_symbol": '@' in parsed.netloc,
        "excessive_dots": parsed.netloc.count('.') > 4,
        "unicode_chars": any(ord(c) > 127 for c in url),
        "homoglyph_chars": any(c in url for c in ['а', 'е', 'о', 'с', 'р', 'і']),
    }
    
    suspicious_keywords_in_url = ['password', 'passwd', 'login', 'signin', 'verify', 'update', 'secure', 'account', 'confirm', 'suspend', 'locked', 'unusual', 'activity']
    for keyword in suspicious_keywords_in_url:
        if keyword in url.lower():
            suspicious_patterns[f"keyword_{keyword}"] = True
            trust_score -= 5
            indicators.append({"type": "warning", "message": f"Suspicious keyword '{keyword}' in URL", "severity": "medium"})
    
    if suspicious_patterns["ip_address"]:
        trust_score -= 20
        indicators.append({"type": "danger", "message": "URL uses IP address instead of domain name", "severity": "high"})
    
    if suspicious_patterns["at_symbol"]:
        trust_score -= 25
        indicators.append({"type": "danger", "message": "@ symbol in URL - possible credential phishing attempt", "severity": "critical"})
    
    if suspicious_patterns["homoglyph_chars"]:
        trust_score -= 30
        indicators.append({"type": "danger", "message": "Homoglyph (lookalike) characters detected - possible spoofing", "severity": "critical"})
    
    if suspicious_patterns["unicode_chars"]:
        trust_score -= 15
        indicators.append({"type": "warning", "message": "Unicode characters in URL - possible IDN homograph attack", "severity": "medium"})
    
    if suspicious_patterns["encoded_chars"]:
        trust_score -= 5
        indicators.append({"type": "info", "message": "URL contains encoded characters", "severity": "low"})
    
    scan_steps[2]["status"] = "complete"
    scan_steps[2]["findings"] = sum(1 for v in suspicious_patterns.values() if v)
    
    # Step 4: Shortened URL Detection
    scan_steps.append({"step": "URL Shortener Detection", "status": "scanning"})
    shortener_domains = ['bit.ly', 'tinyurl.com', 't.co', 'goo.gl', 'ow.ly', 'is.gd', 'buff.ly', 'adf.ly', 'j.mp', 'tr.im', 'tiny.cc', 'shorturl.at', 'rb.gy', 'cutt.ly']
    is_shortened = any(s in parsed.netloc.lower() for s in shortener_domains)
    
    shortener_analysis = {
        "is_shortened": is_shortened,
        "shortener_service": next((s for s in shortener_domains if s in parsed.netloc.lower()), None),
        "expanded_url": None
    }
    
    if is_shortened:
        trust_score -= 10
        indicators.append({"type": "warning", "message": f"Shortened URL detected ({shortener_analysis['shortener_service']})", "severity": "medium"})
        
        # Try to expand the URL
        try:
            response = requests.head(url, allow_redirects=True, timeout=10, headers={'User-Agent': 'Mozilla/5.0'})
            if response.url != url:
                shortener_analysis["expanded_url"] = response.url
        except:
            shortener_analysis["expanded_url"] = "Could not expand URL"
    
    scan_steps[3]["status"] = "complete"
    scan_steps[3]["findings"] = 1 if is_shortened else 0
    
    # Step 5: Redirect Chain Analysis
    scan_steps.append({"step": "Redirect Chain Analysis", "status": "scanning"})
    redirect_chain = []
    try:
        session = requests.Session()
        response = session.head(url, allow_redirects=False, timeout=5, headers={'User-Agent': 'Mozilla/5.0'})
        redirect_chain.append({"url": url, "status": response.status_code, "type": "initial"})
        
        redirect_count = 0
        current_url = url
        while response.is_redirect and redirect_count < 10:
            redirect_url = response.headers.get('Location', '')
            if not redirect_url:
                break
            if not redirect_url.startswith('http'):
                redirect_url = f"{parsed.scheme}://{parsed.netloc}{redirect_url}"
            
            redirect_chain.append({"url": redirect_url, "status": response.status_code, "type": "redirect"})
            try:
                response = session.head(redirect_url, allow_redirects=False, timeout=5, headers={'User-Agent': 'Mozilla/5.0'})
                current_url = redirect_url
                redirect_count += 1
            except:
                break
        
        if redirect_count > 0:
            redirect_chain.append({"url": current_url, "status": response.status_code, "type": "final"})
    except Exception as e:
        redirect_chain.append({"url": url, "status": "error", "type": "initial", "error": str(e)})
    
    redirect_analysis = {
        "chain": redirect_chain,
        "total_redirects": len(redirect_chain) - 1,
        "crosses_domains": len(set(urlparse(r["url"]).netloc for r in redirect_chain if r.get("url"))) > 1
    }
    
    if redirect_analysis["total_redirects"] > 3:
        trust_score -= 15
        indicators.append({"type": "warning", "message": f"Multiple redirects detected ({redirect_analysis['total_redirects']})", "severity": "medium"})
    
    if redirect_analysis["crosses_domains"]:
        trust_score -= 10
        indicators.append({"type": "warning", "message": "Redirect chain crosses multiple domains", "severity": "medium"})
    
    scan_steps[4]["status"] = "complete"
    scan_steps[4]["findings"] = redirect_analysis["total_redirects"]
    
    # Step 6: Domain Reputation Check
    scan_steps.append({"step": "Domain Reputation Check", "status": "scanning"})
    
    # Check domain age/registration (simulated)
    domain_reputation = {
        "domain": extracted.registered_domain,
        "tld_trust": "high" if extracted.suffix in ['com', 'org', 'net', 'edu', 'gov'] else "medium" if extracted.suffix in ['co', 'io', 'me', 'info'] else "low"
    }
    
    if domain_reputation["tld_trust"] == "low":
        trust_score -= 10
        indicators.append({"type": "info", "message": f"Less common TLD: .{extracted.suffix}", "severity": "low"})
    
    # Check for brand impersonation
    brand_names = ['paypal', 'amazon', 'google', 'microsoft', 'apple', 'facebook', 'instagram', 'netflix', 'bank', 'wells', 'chase', 'citi']
    for brand in brand_names:
        if brand in extracted.domain.lower() and brand not in extracted.registered_domain.lower().split('.')[0]:
            trust_score -= 20
            indicators.append({"type": "danger", "message": f"Possible {brand.title()} brand impersonation", "severity": "high"})
    
    scan_steps[5]["status"] = "complete"
    scan_steps[5]["findings"] = 1 if domain_reputation["tld_trust"] == "low" else 0
    
    # Step 7: Query Parameter Analysis
    scan_steps.append({"step": "Query Parameter Analysis", "status": "scanning"})
    query_params = parse_qs(parsed.query)
    
    sensitive_params = ['password', 'passwd', 'pwd', 'token', 'key', 'secret', 'auth', 'session', 'email', 'user', 'username', 'login', 'credential']
    found_sensitive = []
    for param in query_params.keys():
        if any(s in param.lower() for s in sensitive_params):
            found_sensitive.append(param)
            trust_score -= 10
    
    if found_sensitive:
        indicators.append({"type": "danger", "message": f"Sensitive parameters in URL: {', '.join(found_sensitive)}", "severity": "high"})
    
    query_analysis = {
        "total_params": len(query_params),
        "sensitive_params": found_sensitive,
        "params": {k: v[0] if len(v) == 1 else v for k, v in query_params.items()} if len(query_params) < 10 else "Too many parameters"
    }
    
    scan_steps[6]["status"] = "complete"
    scan_steps[6]["findings"] = len(found_sensitive)
    
    # Calculate final trust score and risk level
    trust_score = max(0, min(100, trust_score))
    
    if trust_score >= 80:
        risk_level = "LOW"
    elif trust_score >= 60:
        risk_level = "MEDIUM"
    elif trust_score >= 40:
        risk_level = "HIGH"
    else:
        risk_level = "CRITICAL"
    
    # Build URL breakdown tree
    url_tree = {
        "protocol": parsed.scheme,
        "subdomain": extracted.subdomain or "(none)",
        "domain": extracted.domain,
        "tld": f".{extracted.suffix}",
        "path": parsed.path or "/",
        "query": parsed.query or "(none)",
        "fragment": parsed.fragment or "(none)"
    }
    
    results = {
        "url": input.target,
        "parsed_url": url,
        "trust_score": trust_score,
        "risk_level": risk_level,
        "scan_steps": scan_steps,
        "url_tree": url_tree,
        "domain_analysis": domain_analysis,
        "protocol_analysis": protocol_analysis,
        "suspicious_patterns": suspicious_patterns,
        "shortener_analysis": shortener_analysis,
        "redirect_analysis": redirect_analysis,
        "domain_reputation": domain_reputation,
        "query_analysis": query_analysis,
        "indicators": sorted(indicators, key=lambda x: {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(x["severity"], 4)),
        "recommendation": "SAFE" if trust_score >= 70 else "CAUTION" if trust_score >= 40 else "AVOID"
    }
    
    return ToolResult(tool_name="deep-link-scanner", target=input.target, status="completed", results=results)

# ========== VULNERABILITY SIMULATOR ==========

@api_router.post("/tools/vuln-simulator")
async def vulnerability_simulator(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    """Simulate safe vulnerability testing scenarios"""
    await execute_tool("vuln-simulator", input.target, request, user)
    
    test_input = input.target
    vuln_type = input.options.get('type', 'all')
    
    vulnerabilities = []
    scan_steps = []
    
    # Step 1: Weak Password Analysis
    scan_steps.append({"step": "Weak Password Analysis", "status": "complete"})
    password_vulns = analyze_password_strength(test_input)
    if password_vulns["is_weak"]:
        vulnerabilities.append({
            "type": "Weak Password",
            "severity": password_vulns["severity"],
            "found": True,
            "details": password_vulns["issues"],
            "fix": "Use a password with at least 12 characters, including uppercase, lowercase, numbers, and symbols"
        })
    
    # Step 2: SQL Injection Pattern Detection
    scan_steps.append({"step": "SQL Injection Detection", "status": "complete"})
    sqli_patterns = ["'", '"', "--", ";", "OR 1=1", "DROP", "SELECT", "UNION", "INSERT", "DELETE", "UPDATE"]
    sqli_found = [p for p in sqli_patterns if p.lower() in test_input.lower()]
    if sqli_found:
        vulnerabilities.append({
            "type": "SQL Injection",
            "severity": "HIGH",
            "found": True,
            "details": f"Detected SQL patterns: {', '.join(sqli_found)}",
            "fix": "Use parameterized queries and input sanitization"
        })
    
    # Step 3: XSS Pattern Detection
    scan_steps.append({"step": "XSS Pattern Detection", "status": "complete"})
    xss_patterns = ["<script", "javascript:", "onerror=", "onload=", "<img", "<svg", "onclick=", "alert("]
    xss_found = [p for p in xss_patterns if p.lower() in test_input.lower()]
    if xss_found:
        vulnerabilities.append({
            "type": "Cross-Site Scripting (XSS)",
            "severity": "HIGH",
            "found": True,
            "details": f"Detected XSS patterns: {', '.join(xss_found)}",
            "fix": "Encode output and use Content Security Policy headers"
        })
    
    # Step 4: Command Injection Detection
    scan_steps.append({"step": "Command Injection Detection", "status": "complete"})
    cmd_patterns = ["|", "&", ";", "`", "$(", "${", ">>", "<<", ">", "<"]
    cmd_found = [p for p in cmd_patterns if p in test_input]
    if cmd_found:
        vulnerabilities.append({
            "type": "Command Injection",
            "severity": "CRITICAL",
            "found": True,
            "details": f"Detected shell metacharacters: {', '.join(cmd_found)}",
            "fix": "Never pass user input directly to shell commands"
        })
    
    # Step 5: Path Traversal Detection
    scan_steps.append({"step": "Path Traversal Detection", "status": "complete"})
    path_patterns = ["../", "..\\", "%2e%2e", "%252e"]
    path_found = [p for p in path_patterns if p.lower() in test_input.lower()]
    if path_found:
        vulnerabilities.append({
            "type": "Path Traversal",
            "severity": "HIGH",
            "found": True,
            "details": f"Detected path traversal patterns: {', '.join(path_found)}",
            "fix": "Validate and sanitize file paths, use allowlists"
        })
    
    # Step 6: LDAP Injection Detection
    scan_steps.append({"step": "LDAP Injection Detection", "status": "complete"})
    ldap_patterns = [")(", "*)(", "\\00", "\\29", "\\28"]
    ldap_found = [p for p in ldap_patterns if p in test_input]
    if ldap_found:
        vulnerabilities.append({
            "type": "LDAP Injection",
            "severity": "MEDIUM",
            "found": True,
            "details": f"Detected LDAP special characters: {', '.join(ldap_found)}",
            "fix": "Escape LDAP special characters in user input"
        })
    
    # Calculate overall risk
    severity_scores = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}
    total_score = sum(severity_scores.get(v["severity"], 0) for v in vulnerabilities)
    
    if total_score >= 8:
        overall_risk = "CRITICAL"
    elif total_score >= 5:
        overall_risk = "HIGH"
    elif total_score >= 2:
        overall_risk = "MEDIUM"
    elif total_score >= 1:
        overall_risk = "LOW"
    else:
        overall_risk = "SAFE"
    
    results = {
        "input_tested": test_input[:100],
        "scan_steps": scan_steps,
        "vulnerabilities": vulnerabilities,
        "vulnerability_count": len(vulnerabilities),
        "overall_risk": overall_risk,
        "risk_score": total_score,
        "is_safe": len(vulnerabilities) == 0,
        "recommendations": [v["fix"] for v in vulnerabilities] if vulnerabilities else ["Input appears safe - no obvious vulnerabilities detected"]
    }
    
    return ToolResult(tool_name="vuln-simulator", target=test_input[:50], status="completed", results=results)

def analyze_password_strength(password: str) -> dict:
    issues = []
    
    if len(password) < 8:
        issues.append("Too short (minimum 8 characters)")
    if len(password) < 12:
        issues.append("Should be at least 12 characters for strong security")
    if not re.search(r'[A-Z]', password):
        issues.append("Missing uppercase letter")
    if not re.search(r'[a-z]', password):
        issues.append("Missing lowercase letter")
    if not re.search(r'\d', password):
        issues.append("Missing number")
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        issues.append("Missing special character")
    
    common_passwords = ['password', '123456', 'qwerty', 'admin', 'letmein', 'welcome', 'monkey', 'dragon']
    if password.lower() in common_passwords:
        issues.append("This is a commonly used password")
    
    severity = "LOW" if len(issues) <= 2 else "MEDIUM" if len(issues) <= 4 else "HIGH"
    
    return {
        "is_weak": len(issues) > 0,
        "severity": severity,
        "issues": issues,
        "score": max(0, 10 - len(issues))
    }

# ========== SECURITY AI COPILOT ==========

class AICopilotQuery(BaseModel):
    question: str
    context: Optional[str] = None
    session_id: Optional[str] = None

@api_router.post("/ai-copilot/ask")
async def ai_copilot_ask(query: AICopilotQuery, request: Request, user: dict = Depends(get_optional_user)):
    """AI Copilot for cybersecurity education — powered by GPT 5.2"""
    from emergentintegrations.llm.chat import LlmChat, UserMessage

    user_id = user["id"] if user else "anonymous"
    user_email = user["email"] if user else "anonymous"
    session_id = query.session_id or f"copilot-{user_id}-default"
    llm_key = os.environ.get("EMERGENT_LLM_KEY")

    # Log the activity
    if user:
        await log_activity(user_id, user_email, "ai_copilot_ask", "ai-copilot", query.question[:100])

    # Store user message in DB for history
    msg_doc = {
        "session_id": session_id,
        "user_id": user_id,
        "role": "user",
        "content": query.question,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    await db.copilot_messages.insert_one(msg_doc)

    # Load recent conversation history from DB
    history = await db.copilot_messages.find(
        {"session_id": session_id},
        {"_id": 0}
    ).sort("timestamp", -1).limit(20).to_list(20)
    history.reverse()

    # Build context from history for the system message
    history_text = ""
    for h in history[:-1]:  # exclude current message
        role_label = "User" if h["role"] == "user" else "Copilot"
        history_text += f"{role_label}: {h['content']}\n"

    system_message = """You are ARGUS — a Security AI Copilot inside the YN Cyber Toolkit (ARGUS Lite).

Your role:
- Expert cybersecurity educator and assistant
- Help users understand threats, vulnerabilities, attack vectors, and defenses
- Provide step-by-step reasoning for complex security questions
- Give practical, actionable advice for protecting systems and accounts
- Analyze URLs, IPs, and security concepts when asked
- Reference tools in the toolkit when relevant (Deep Link Scanner, Vuln Simulator, Username Search, etc.)

Response format — always structure your answers with:
1. A clear, direct answer
2. A brief explanation of WHY (the technical reasoning)
3. Prevention tips or next steps when applicable
4. A risk level assessment when relevant: CRITICAL, HIGH, MEDIUM, LOW, or INFO

Keep responses concise but thorough. Use cybersecurity terminology accurately.
You are educational — never help with actual attacks or illegal activity.
If a user asks about something dangerous, explain the concept educationally but emphasize ethics and legality."""

    if history_text:
        system_message += f"\n\nRecent conversation context:\n{history_text}"

    try:
        chat = LlmChat(
            api_key=llm_key,
            session_id=session_id,
            system_message=system_message,
        )
        chat.with_model("openai", "gpt-5.2")

        user_message = UserMessage(text=query.question)
        ai_response_text = await chat.send_message(user_message)

        # Parse response to extract structured fields
        response_data = _parse_copilot_response(ai_response_text, query.question)

        # Store AI response in DB
        ai_msg_doc = {
            "session_id": session_id,
            "user_id": user_id,
            "role": "assistant",
            "content": ai_response_text,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        await db.copilot_messages.insert_one(ai_msg_doc)

        return {
            "question": query.question,
            "response": response_data,
            "session_id": session_id,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

    except Exception as e:
        logging.error(f"AI Copilot LLM error: {e}")
        # Fallback to basic response
        return {
            "question": query.question,
            "response": {
                "answer": f"I encountered an issue connecting to the AI engine. Error: {str(e)[:100]}. Please try again.",
                "risk_level": "INFO",
                "suggested_questions": [
                    "What is phishing?",
                    "How do I secure my accounts?",
                    "What is ransomware?",
                    "How does SQL injection work?",
                    "What is two-factor authentication?"
                ]
            },
            "session_id": session_id,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

def _parse_copilot_response(text: str, question: str) -> dict:
    """Parse LLM text response into structured copilot format"""
    text_lower = text.lower()

    # Detect risk level from content
    risk_level = "INFO"
    critical_terms = ["critical", "severe", "extremely dangerous", "immediate action"]
    high_terms = ["high risk", "dangerous", "major vulnerability", "serious threat"]
    medium_terms = ["moderate", "medium risk", "some risk", "caution"]
    low_terms = ["low risk", "minimal", "generally safe"]

    if any(t in text_lower for t in critical_terms):
        risk_level = "CRITICAL"
    elif any(t in text_lower for t in high_terms):
        risk_level = "HIGH"
    elif any(t in text_lower for t in medium_terms):
        risk_level = "MEDIUM"
    elif any(t in text_lower for t in low_terms):
        risk_level = "LOW"

    # Extract prevention tips if present
    prevention = []
    lines = text.split('\n')
    in_prevention = False
    for line in lines:
        stripped = line.strip()
        lower = stripped.lower()
        if any(kw in lower for kw in ["prevention", "protect", "recommendation", "how to stay safe", "next steps", "tips"]):
            in_prevention = True
            continue
        if in_prevention and stripped.startswith(("-", "*", "•")) :
            tip = stripped.lstrip("-*• ").strip()
            if tip:
                prevention.append(tip)
        elif in_prevention and stripped == "":
            in_prevention = False

    # Generate follow-up suggestions based on context
    suggested = []
    q_lower = question.lower()
    if "phishing" in q_lower:
        suggested = ["How to detect phishing emails?", "What is spear phishing?", "How does whaling work?"]
    elif "password" in q_lower:
        suggested = ["What makes a strong password?", "How do password managers work?", "What is credential stuffing?"]
    elif "malware" in q_lower or "virus" in q_lower:
        suggested = ["Types of malware explained", "How does ransomware spread?", "Best antivirus practices"]
    elif "sql" in q_lower or "injection" in q_lower:
        suggested = ["How to prevent SQL injection?", "What is XSS?", "OWASP Top 10 explained"]
    elif "vpn" in q_lower or "network" in q_lower:
        suggested = ["VPN vs proxy differences", "How to secure home network?", "What is a firewall?"]

    result = {
        "answer": text,
        "risk_level": risk_level,
    }
    if prevention:
        result["prevention"] = prevention[:6]
    if suggested:
        result["suggested_questions"] = suggested

    return result

@api_router.get("/ai-copilot/history")
async def get_copilot_history(session_id: str, user: dict = Depends(get_current_user)):
    """Get conversation history for a session"""
    messages = await db.copilot_messages.find(
        {"session_id": session_id, "user_id": user["id"]},
        {"_id": 0}
    ).sort("timestamp", 1).to_list(100)
    return {"messages": messages, "session_id": session_id}

@api_router.get("/ai-copilot/sessions")
async def get_copilot_sessions(user: dict = Depends(get_current_user)):
    """Get all copilot sessions for a user"""
    pipeline = [
        {"$match": {"user_id": user["id"]}},
        {"$group": {"_id": "$session_id", "last_message": {"$last": "$timestamp"}, "count": {"$sum": 1}}},
        {"$sort": {"last_message": -1}},
        {"$limit": 20}
    ]
    sessions = await db.copilot_messages.aggregate(pipeline).to_list(20)
    return {"sessions": [{"session_id": s["_id"], "last_message": s["last_message"], "message_count": s["count"]} for s in sessions]}

# ========== FILE SCANNER TOOL ==========

class FileScanResult(BaseModel):
    filename: str
    file_type: str
    size: int
    is_safe: bool
    risk_score: int
    threats: List[dict]
    metadata: dict
    recommendation: str

@api_router.post("/tools/file-scanner")
async def file_scanner(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    """Heuristic file content analyzer — detects suspicious patterns"""
    await execute_tool("file-scanner", input.target, request, user)
    filename = input.target
    content = input.options.get('content', '') if input.options else ''
    content_lower = content.lower()
    threats = []
    risk_score = 0
    # Step 1: File type analysis
    extension = filename.split('.')[-1].lower() if '.' in filename else ''
    dangerous_ext = ['exe', 'bat', 'cmd', 'ps1', 'vbs', 'js', 'jar', 'msi', 'scr', 'pif', 'com', 'wsf', 'hta']
    suspicious_ext = ['zip', 'rar', '7z', 'iso', 'dmg', 'doc', 'docm', 'xlsm', 'pptm', 'lnk']
    if extension in dangerous_ext:
        threats.append({"type": "Dangerous File Type", "severity": "CRITICAL", "detail": f".{extension} files can execute arbitrary code"})
        risk_score += 40
    elif extension in suspicious_ext:
        threats.append({"type": "Suspicious File Type", "severity": "MEDIUM", "detail": f".{extension} files may contain hidden threats"})
        risk_score += 20
    # Step 2: High-risk keyword detection
    high_risk_kw = [("eval(", 30, "Code execution: eval()"), ("exec(", 30, "Code execution: exec()"), ("Function(", 25, "Dynamic function constructor"), ("document.write", 25, "DOM injection risk"), ("setTimeout(", 15, "Timed execution"), ("setInterval(", 15, "Repeated execution")]
    for kw, weight, label in high_risk_kw:
        if kw.lower() in content_lower:
            threats.append({"type": "Suspicious Keyword", "severity": "HIGH", "detail": label})
            risk_score += weight
    # Step 3: Script injection patterns
    injection_patterns = [("<script", 40, "Script tag detected"), ("</script>", 35, "Script closing tag"), ("<iframe", 30, "Iframe injection"), ("onerror=", 35, "Event handler: onerror"), ("onload=", 30, "Event handler: onload"), ("onclick=", 20, "Event handler: onclick")]
    for pattern, weight, label in injection_patterns:
        if pattern.lower() in content_lower:
            threats.append({"type": "Script Injection", "severity": "HIGH" if weight >= 30 else "MEDIUM", "detail": label})
            risk_score += weight
    # Step 4: Obfuscation detection
    obfuscation_found = []
    if re.search(r'[A-Za-z0-9+/=]{60,}', content):
        obfuscation_found.append("Long Base64-like encoded string")
        risk_score += 20
    if re.search(r'(\\x[0-9a-fA-F]{2}){5,}', content):
        obfuscation_found.append("Hex-encoded byte sequence")
        risk_score += 20
    if re.search(r'(%[0-9a-fA-F]{2}){5,}', content):
        obfuscation_found.append("URL-encoded payload")
        risk_score += 15
    if content_lower.count('fromcharcode') > 0:
        obfuscation_found.append("String.fromCharCode obfuscation")
        risk_score += 25
    if obfuscation_found:
        threats.append({"type": "Obfuscation Detected", "severity": "HIGH", "detail": "; ".join(obfuscation_found)})
    # Step 5: System command patterns
    sys_cmds = ['powershell', 'cmd /c', 'wget ', 'curl ', 'chmod ', 'rm -rf', '/bin/sh', '/bin/bash', 'invoke-webrequest', 'net user', 'reg add']
    found_cmds = [c for c in sys_cmds if c.lower() in content_lower]
    if found_cmds:
        threats.append({"type": "System Command", "severity": "CRITICAL", "detail": f"OS commands detected: {', '.join(found_cmds)}"})
        risk_score += 35
    # Final scoring
    risk_score = min(100, risk_score)
    if risk_score >= 80:
        risk_level = "CRITICAL"
        recommendation = "DELETE — Strong malware-like indicators detected"
    elif risk_score >= 60:
        risk_level = "HIGH"
        recommendation = "QUARANTINE — Do not execute without sandboxing"
    elif risk_score >= 30:
        risk_level = "MEDIUM"
        recommendation = "CAUTION — Some suspicious patterns found, verify source"
    else:
        risk_level = "LOW"
        recommendation = "SAFE — No significant threats detected"
    results = {
        "filename": filename, "extension": extension,
        "threats": threats, "threat_count": len(threats),
        "risk_score": risk_score, "risk_level": risk_level, "is_safe": risk_score < 30,
        "recommendation": recommendation,
        "content_length": len(content),
        "warning": "HEURISTIC ANALYSIS ONLY — No file was executed or accessed"
    }
    return ToolResult(tool_name="file-scanner", target=filename, status="completed", results=results)

# ========== LIVE THREAT DASHBOARD ==========

@api_router.get("/threat-feed")
async def get_threat_feed(user: dict = Depends(get_optional_user)):
    """Get simulated live threat intelligence feed"""
    import random
    
    threat_types = [
        ("Phishing Campaign", "HIGH", "phishing"),
        ("Ransomware Outbreak", "CRITICAL", "malware"),
        ("DDoS Attack", "HIGH", "network"),
        ("Data Breach", "CRITICAL", "breach"),
        ("Malware Distribution", "HIGH", "malware"),
        ("Credential Stuffing", "MEDIUM", "authentication"),
        ("SQL Injection Attempt", "MEDIUM", "web"),
        ("Brute Force Attack", "LOW", "authentication"),
        ("Suspicious Login", "LOW", "authentication"),
        ("Port Scan Detected", "LOW", "reconnaissance")
    ]
    
    regions = ["North America", "Europe", "Asia Pacific", "South America", "Africa", "Middle East"]
    targets = ["Financial Services", "Healthcare", "Government", "Technology", "Education", "Retail"]
    
    # Generate simulated threats
    threats = []
    base_time = datetime.now(timezone.utc)
    
    for i in range(15):
        threat_info = random.choice(threat_types)
        threat = {
            "id": str(uuid.uuid4()),
            "type": threat_info[0],
            "severity": threat_info[1],
            "category": threat_info[2],
            "region": random.choice(regions),
            "target_sector": random.choice(targets),
            "timestamp": (base_time - timedelta(minutes=i * random.randint(5, 30))).isoformat(),
            "description": f"Detected {threat_info[0].lower()} targeting {random.choice(targets).lower()} sector",
            "indicators": random.randint(10, 500)
        }
        threats.append(threat)
    
    # Generate stats
    stats = {
        "total_threats_24h": random.randint(1500, 3000),
        "critical_alerts": random.randint(15, 50),
        "blocked_attacks": random.randint(500, 1200),
        "active_campaigns": random.randint(8, 20),
        "trend": "INCREASING" if random.random() > 0.5 else "STABLE"
    }
    
    return {
        "feed": threats,
        "stats": stats,
        "last_updated": datetime.now(timezone.utc).isoformat()
    }

# ========== BEHAVIOR ANALYSIS ENGINE ==========

@api_router.get("/behavior-analysis")
async def analyze_behavior(request: Request, user: dict = Depends(get_current_user)):
    """Analyze user behavior patterns for anomalies"""
    user_id = user["id"]
    
    # Get user's recent activity
    one_hour_ago = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    recent_logs = await db.activity_logs.find({
        "user_id": user_id,
        "timestamp": {"$gte": one_hour_ago}
    }).sort("timestamp", -1).to_list(100)
    
    # Analyze patterns
    analysis = {
        "user_id": user_id,
        "period": "1 hour",
        "total_actions": len(recent_logs),
        "patterns": [],
        "anomalies": [],
        "risk_score": 0,
        "status": "NORMAL"
    }
    
    # Pattern 1: Action frequency
    if len(recent_logs) > 50:
        analysis["anomalies"].append({
            "type": "High Activity Volume",
            "description": f"{len(recent_logs)} actions in 1 hour",
            "severity": "MEDIUM"
        })
        analysis["risk_score"] += 20
    
    # Pattern 2: Tool diversity
    unique_tools = set(log.get("tool_name") for log in recent_logs if log.get("tool_name"))
    if len(unique_tools) > 15:
        analysis["anomalies"].append({
            "type": "Rapid Tool Switching",
            "description": f"Used {len(unique_tools)} different tools",
            "severity": "LOW"
        })
        analysis["risk_score"] += 10
    
    # Pattern 3: Exploitation tools usage
    exploit_tools = ["sqli-test", "xss-scan", "lfi-test", "reverse-shell"]
    exploit_count = sum(1 for log in recent_logs if log.get("tool_name") in exploit_tools)
    if exploit_count > 5:
        analysis["anomalies"].append({
            "type": "Heavy Exploitation Tool Usage",
            "description": f"{exploit_count} exploitation tool executions",
            "severity": "HIGH"
        })
        analysis["risk_score"] += 30
    
    # Pattern 4: Time distribution
    analysis["patterns"].append({
        "type": "Activity Timeline",
        "description": f"{len(recent_logs)} actions analyzed",
        "tools_used": list(unique_tools)[:10]
    })
    
    # Determine status
    if analysis["risk_score"] >= 50:
        analysis["status"] = "SUSPICIOUS"
    elif analysis["risk_score"] >= 30:
        analysis["status"] = "ELEVATED"
    elif analysis["risk_score"] >= 10:
        analysis["status"] = "MONITORING"
    
    analysis["recommendation"] = (
        "Normal activity pattern detected" if analysis["status"] == "NORMAL"
        else "Elevated activity detected - monitoring recommended" if analysis["status"] == "MONITORING"
        else "Unusual patterns detected - review activity" if analysis["status"] == "ELEVATED"
        else "Suspicious behavior - investigation recommended"
    )
    
    return analysis

# ========== ENCRYPTION LAB ==========

@api_router.post("/tools/encryption-lab")
async def encryption_lab(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    """Cryptography simulator and encoder/decoder"""
    await execute_tool("encryption-lab", input.target, request, user)
    text = input.target
    mode = input.options.get('mode', 'all') if input.options else 'all'
    # Always compute all transformations for comparison
    md5_hash = hashlib.md5(text.encode()).hexdigest()
    sha256_hash = hashlib.sha256(text.encode()).hexdigest()
    sha512_hash = hashlib.sha512(text.encode()).hexdigest()
    b64_encoded = base64.b64encode(text.encode()).decode()
    hex_encoded = text.encode().hex()
    rot13 = text.translate(str.maketrans('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz', 'NOPQRSTUVWXYZABCDEFGHIJKLMnopqrstuvwxyzabcdefghijklm'))
    # Simulated AES
    aes_key = hashlib.sha256(b'demo_key_argus').hexdigest()[:32]
    aes_sim = f"[AES-256-SIM]{base64.b64encode(text.encode()).decode()}"
    results = {
        "input": text,
        "transformations": {
            "md5": {"output": md5_hash, "type": "Hash (one-way)", "security": "WEAK", "reversible": False},
            "sha256": {"output": sha256_hash, "type": "Hash (one-way)", "security": "STRONG", "reversible": False},
            "sha512": {"output": sha512_hash, "type": "Hash (one-way)", "security": "VERY STRONG", "reversible": False},
            "base64": {"output": b64_encoded, "type": "Encoding", "security": "NONE", "reversible": True},
            "hex": {"output": hex_encoded, "type": "Encoding", "security": "NONE", "reversible": True},
            "rot13": {"output": rot13, "type": "Caesar Cipher", "security": "NONE", "reversible": True},
            "aes_256_sim": {"output": aes_sim, "type": "Symmetric Encryption (simulated)", "security": "MILITARY GRADE", "reversible": True, "key_preview": aes_key[:8] + "..."},
        },
        "comparison_table": [
            {"type": "Encryption (AES)", "reversible": "Yes (with key)", "security_use": "Secure communication", "crack_time": "Billions of years"},
            {"type": "Hashing (SHA-256)", "reversible": "No", "security_use": "Data integrity & passwords", "crack_time": "Years for complex inputs"},
            {"type": "Encoding (Base64)", "reversible": "Yes (always)", "security_use": "Data transport only", "crack_time": "Instant — not security"},
        ],
        "insight": "Encryption protects data with a key (reversible). Hashing creates a fingerprint (irreversible). Encoding transforms format (no security). Never use encoding for security.",
        "warning": "EDUCATIONAL SIMULATION — AES/RSA outputs are simulated representations"
    }
    return ToolResult(tool_name="encryption-lab", target=text[:50], status="completed", results=results)

# ========== IDENTITY FRAUD DETECTOR ==========

@api_router.post("/tools/fraud-detector")
async def identity_fraud_detector(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    """Detect impersonation and scam patterns"""
    await execute_tool("fraud-detector", input.target, request, user)
    
    content = input.target
    content_lower = content.lower()
    
    indicators = []
    fraud_score = 0
    
    # Check for urgency manipulation
    urgency_patterns = ['urgent', 'immediately', 'act now', 'limited time', 'expires', 'suspended', 'verify now', 'within 24 hours', 'account locked']
    found_urgency = [p for p in urgency_patterns if p in content_lower]
    if found_urgency:
        indicators.append({
            "type": "Urgency Manipulation",
            "severity": "HIGH",
            "found": found_urgency,
            "description": "Creates false sense of urgency to bypass critical thinking"
        })
        fraud_score += 25
    
    # Check for payment requests
    payment_patterns = ['wire transfer', 'gift card', 'bitcoin', 'cryptocurrency', 'western union', 'moneygram', 'payment required', 'send money']
    found_payment = [p for p in payment_patterns if p in content_lower]
    if found_payment:
        indicators.append({
            "type": "Suspicious Payment Request",
            "severity": "CRITICAL",
            "found": found_payment,
            "description": "Requests untraceable or irreversible payment methods"
        })
        fraud_score += 35
    
    # Check for brand impersonation
    brands = ['apple', 'microsoft', 'google', 'amazon', 'paypal', 'netflix', 'bank of america', 'wells fargo', 'chase', 'irs', 'social security']
    found_brands = [b for b in brands if b in content_lower]
    if found_brands and any(p in content_lower for p in ['verify', 'confirm', 'suspended', 'locked']):
        indicators.append({
            "type": "Brand Impersonation",
            "severity": "HIGH",
            "found": found_brands,
            "description": "Impersonating trusted brands to gain credibility"
        })
        fraud_score += 30
    
    # Check for personal info requests
    info_requests = ['social security', 'ssn', 'password', 'credit card', 'bank account', 'pin number', 'security code', 'cvv']
    found_info = [i for i in info_requests if i in content_lower]
    if found_info:
        indicators.append({
            "type": "Personal Information Request",
            "severity": "CRITICAL",
            "found": found_info,
            "description": "Requests sensitive personal or financial information"
        })
        fraud_score += 35
    
    # Check for suspicious links
    if 'http' in content_lower or 'click here' in content_lower or 'click the link' in content_lower:
        indicators.append({
            "type": "Suspicious Links",
            "severity": "MEDIUM",
            "description": "Contains links - verify legitimacy before clicking"
        })
        fraud_score += 15
    
    # Check for grammar/spelling issues (simple check)
    spam_indicators = ['dear customer', 'dear user', 'dear sir/madam', 'kindly', 'do the needful']
    found_spam = [s for s in spam_indicators if s in content_lower]
    if found_spam:
        indicators.append({
            "type": "Spam Language Patterns",
            "severity": "LOW",
            "found": found_spam,
            "description": "Uses generic or unusual language patterns"
        })
        fraud_score += 10
    
    # Determine fraud probability
    if fraud_score >= 70:
        fraud_probability = "VERY HIGH"
        scam_type = "Likely Phishing/Scam"
    elif fraud_score >= 50:
        fraud_probability = "HIGH"
        scam_type = "Suspicious Content"
    elif fraud_score >= 30:
        fraud_probability = "MEDIUM"
        scam_type = "Potentially Suspicious"
    elif fraud_score >= 10:
        fraud_probability = "LOW"
        scam_type = "Minor Concerns"
    else:
        fraud_probability = "MINIMAL"
        scam_type = "Appears Legitimate"
    
    results = {
        "content_analyzed": content[:200] + "..." if len(content) > 200 else content,
        "indicators": indicators,
        "indicator_count": len(indicators),
        "fraud_score": min(100, fraud_score),
        "fraud_probability": fraud_probability,
        "scam_type": scam_type,
        "advice": [
            "Never share passwords or financial information via email",
            "Contact companies directly using official numbers, not links in messages",
            "Be suspicious of urgent requests for money or information",
            "Verify sender identity before responding",
            "When in doubt, delete the message"
        ] if fraud_score > 20 else ["Content appears safe, but always stay vigilant"]
    }
    
    return ToolResult(tool_name="fraud-detector", target="content_analysis", status="completed", results=results)

# ========== SYSTEM STATUS (Control Center) ==========

@api_router.get("/system-status")
async def get_system_status(request: Request, user: dict = Depends(get_optional_user)):
    """Get overall system security status"""
    import random
    
    # Get real metrics
    total_users = await db.users.count_documents({})
    total_scans = await db.activity_logs.count_documents({"action": "tool_execute"})
    active_flags = await db.security_flags.count_documents({"status": "active"})
    
    # Calculate security score
    base_score = 85
    if active_flags > 5:
        base_score -= 15
    elif active_flags > 2:
        base_score -= 10
    elif active_flags > 0:
        base_score -= 5
    
    security_score = max(50, min(100, base_score + random.randint(-5, 5)))
    
    # Determine status
    if security_score >= 80:
        status = "SECURE"
        status_color = "green"
    elif security_score >= 60:
        status = "AT RISK"
        status_color = "yellow"
    else:
        status = "COMPROMISED"
        status_color = "red"
    
    return {
        "security_score": security_score,
        "status": status,
        "status_color": status_color,
        "metrics": {
            "total_users": total_users,
            "total_scans": total_scans,
            "active_threats": active_flags,
            "blocked_attacks": random.randint(100, 500),
            "uptime": "99.9%"
        },
        "recent_events": [
            {"type": "scan", "description": "Port scan completed", "time": "2 min ago"},
            {"type": "alert", "description": "Suspicious login attempt blocked", "time": "15 min ago"},
            {"type": "info", "description": "Security rules updated", "time": "1 hour ago"},
        ],
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

# ========== UTILITY ENDPOINTS ==========

@api_router.get("/tools/list")
async def list_tools():
    tools = {
        "osint": [
            {"id": "username-search", "name": "Username Search", "description": "Search username across platforms", "icon": "user"},
            {"id": "email-lookup", "name": "Email Lookup", "description": "Lookup email information", "icon": "at"},
            {"id": "phone-lookup", "name": "Phone Lookup", "description": "Phone number analysis", "icon": "phone"},
            {"id": "ip-lookup", "name": "IP Lookup", "description": "IP geolocation and info", "icon": "globe"},
            {"id": "whois-lookup", "name": "WHOIS Lookup", "description": "Domain registration info", "icon": "file-text"},
            {"id": "dns-lookup", "name": "DNS Lookup", "description": "DNS records lookup", "icon": "server"},
            {"id": "subdomain-enum", "name": "Subdomain Enum", "description": "Enumerate subdomains", "icon": "git-branch"},
            {"id": "http-headers", "name": "HTTP Headers", "description": "Analyze HTTP headers", "icon": "code"},
            {"id": "tech-detect", "name": "Tech Detection", "description": "Detect website technologies", "icon": "cpu"},
            {"id": "port-scan", "name": "Port Scanner", "description": "Scan common ports", "icon": "radio"},
            {"id": "reverse-dns", "name": "Reverse DNS", "description": "Reverse DNS lookup", "icon": "refresh-cw"},
            {"id": "mac-lookup", "name": "MAC Lookup", "description": "MAC address vendor lookup", "icon": "wifi"},
            {"id": "email-breach", "name": "Email Breach Check", "description": "Check for data breaches", "icon": "alert-triangle"},
            {"id": "metadata-extractor", "name": "Metadata Extractor", "description": "Extract webpage metadata", "icon": "file-search"},
            {"id": "ssl-info", "name": "SSL/TLS Info", "description": "SSL certificate information", "icon": "lock"},
            {"id": "wayback", "name": "Wayback Machine", "description": "Archive.org lookup", "icon": "archive"},
            {"id": "robots-sitemap", "name": "Robots & Sitemap", "description": "Analyze robots.txt", "icon": "file-code"},
            {"id": "google-dorks", "name": "Google Dorks", "description": "Generate search dorks", "icon": "search"},
            {"id": "link-extractor", "name": "Link Extractor", "description": "Extract all links", "icon": "link"},
            {"id": "traceroute", "name": "Traceroute", "description": "Network path trace", "icon": "navigation"},
            {"id": "asn-lookup", "name": "ASN Lookup", "description": "AS number lookup", "icon": "database"},
            {"id": "hash-lookup", "name": "Hash Identifier", "description": "Identify hash types", "icon": "hash"},
            {"id": "cve-search", "name": "CVE Search", "description": "Search vulnerabilities", "icon": "shield"},
            {"id": "banner-grab", "name": "Banner Grabbing", "description": "Grab service banners", "icon": "terminal"},
            {"id": "ping-sweep", "name": "Ping Sweep", "description": "Host discovery", "icon": "activity"},
        ],
        "exploitation": [
            {"id": "sqli-test", "name": "SQL Injection Test", "description": "Test for SQLi", "icon": "database"},
            {"id": "xss-scan", "name": "XSS Scanner", "description": "Scan for XSS", "icon": "code"},
            {"id": "dir-bruteforce", "name": "Dir Bruteforce", "description": "Find hidden directories", "icon": "folder"},
            {"id": "cors-scan", "name": "CORS Scanner", "description": "Check CORS config", "icon": "shield"},
            {"id": "open-redirect", "name": "Open Redirect", "description": "Test redirects", "icon": "external-link"},
            {"id": "lfi-test", "name": "LFI Tester", "description": "Path traversal test", "icon": "file"},
            {"id": "jwt-analyzer", "name": "JWT Analyzer", "description": "Analyze JWT tokens", "icon": "key"},
            {"id": "payload-encoder", "name": "Payload Encoder", "description": "Encode payloads", "icon": "edit"},
            {"id": "reverse-shell", "name": "Reverse Shell Gen", "description": "Generate shells", "icon": "terminal"},
            {"id": "clickjacking", "name": "Clickjacking Test", "description": "Test frame options", "icon": "layers"},
            {"id": "vuln-simulator", "name": "Vulnerability Simulator", "description": "Safe vulnerability testing", "icon": "bug"},
        ],
        "stress": [
            {"id": "stress-simulate", "name": "Stress Simulation", "description": "Educational stress test", "icon": "zap"},
        ],
        "phishing": [
            {"id": "homoglyph", "name": "Homoglyph Gen", "description": "Generate lookalike domains", "icon": "type"},
            {"id": "typosquat", "name": "Typosquatting", "description": "Generate typo domains", "icon": "edit-3"},
            {"id": "email-header", "name": "Email Header Analysis", "description": "Analyze email headers", "icon": "mail"},
            {"id": "deep-link-scanner", "name": "Deep Link Scanner", "description": "Forensic URL analysis & threat detection", "icon": "scan-search"},
            {"id": "fraud-detector", "name": "Identity Fraud Detector", "description": "Detect scams & impersonation", "icon": "user-x"},
        ],
        "advanced": [
            {"id": "encryption-lab", "name": "Encryption Lab", "description": "Cryptography simulator", "icon": "lock"},
            {"id": "file-scanner", "name": "File Scanner", "description": "Analyze files for threats", "icon": "file-scan"},
            {"id": "ai-copilot", "name": "Security AI Copilot", "description": "AI cybersecurity assistant", "icon": "bot"},
            {"id": "threat-dashboard", "name": "Live Threat Dashboard", "description": "Real-time threat intelligence", "icon": "activity"},
            {"id": "behavior-analysis", "name": "Behavior Analysis", "description": "Detect suspicious patterns", "icon": "brain"},
            {"id": "control-center", "name": "Control Center", "description": "SOC-style command center", "icon": "monitor"},
        ]
    }
    return tools

@api_router.get("/")
async def root():
    return {"message": "YN Cyber Toolkit API", "version": "2.0"}

# ========== USER SETTINGS ==========

class UserSettings(BaseModel):
    mode: Optional[str] = None  # beginner, learning, lab, expert
    safe_simulation: Optional[bool] = None
    ethical_confirmation: Optional[bool] = None
    audit_logging: Optional[bool] = None
    theme: Optional[str] = None  # dark, cyber, light
    animation_intensity: Optional[str] = None  # low, medium, high
    compact_view: Optional[bool] = None
    enabled_categories: Optional[dict] = None
    notification_prefs: Optional[dict] = None

@api_router.get("/settings")
async def get_user_settings(user: dict = Depends(get_current_user)):
    settings = await db.user_settings.find_one({"user_id": user["id"]}, {"_id": 0})
    if not settings:
        settings = {
            "user_id": user["id"],
            "mode": "lab",
            "safe_simulation": True,
            "ethical_confirmation": True,
            "audit_logging": True,
            "theme": "cyber",
            "animation_intensity": "medium",
            "compact_view": False,
            "enabled_categories": {"osint": True, "exploitation": True, "stress": True, "phishing": True, "advanced": True},
            "notification_prefs": {"tool_alerts": True, "learning_tips": True, "risk_warnings": True, "activity_summary": True}
        }
        await db.user_settings.insert_one({**settings, "user_id": user["id"]})
        settings.pop("user_id", None)
    settings.pop("user_id", None)
    return settings

@api_router.put("/settings")
async def update_user_settings(updates: UserSettings, user: dict = Depends(get_current_user)):
    update_dict = {k: v for k, v in updates.dict().items() if v is not None}
    if not update_dict:
        return {"message": "No changes"}
    await db.user_settings.update_one(
        {"user_id": user["id"]},
        {"$set": update_dict},
        upsert=True
    )
    return {"message": "Settings updated", "updated": list(update_dict.keys())}

# ========== NOTIFICATIONS ==========

@api_router.get("/notifications")
async def get_notifications(user: dict = Depends(get_current_user)):
    notifs = await db.notifications.find(
        {"user_id": user["id"]},
        {"_id": 0}
    ).sort("timestamp", -1).limit(30).to_list(30)
    unread = sum(1 for n in notifs if not n.get("read"))
    return {"notifications": notifs, "unread_count": unread}

@api_router.post("/notifications/read")
async def mark_notifications_read(user: dict = Depends(get_current_user)):
    await db.notifications.update_many(
        {"user_id": user["id"], "read": False},
        {"$set": {"read": True}}
    )
    return {"message": "All notifications marked as read"}

@api_router.get("/dashboard/overview")
async def dashboard_overview(user: dict = Depends(get_current_user)):
    """Get dashboard overview data — system status, recent activity, skill progress"""
    # Recent activity (last 10 actions)
    recent = await db.activity_logs.find(
        {"user_id": user["id"]},
        {"_id": 0}
    ).sort("timestamp", -1).limit(10).to_list(10)
    # Tool usage stats
    pipeline = [
        {"$match": {"user_id": user["id"], "action": "tool_execute"}},
        {"$group": {"_id": "$tool_name", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 5}
    ]
    top_tools = await db.activity_logs.aggregate(pipeline).to_list(5)
    total_scans = await db.activity_logs.count_documents({"user_id": user["id"], "action": "tool_execute"})
    # Unique tools used
    unique_tools = await db.activity_logs.distinct("tool_name", {"user_id": user["id"], "action": "tool_execute"})
    total_available = 48
    skill_progress = min(100, int((len(unique_tools) / total_available) * 100))
    # Categories explored
    category_map = {"username-search": "osint", "email-lookup": "osint", "sqli-test": "exploitation", "xss-scan": "exploitation", "homoglyph": "phishing", "ai-copilot": "advanced"}
    cats_explored = set()
    for t in unique_tools:
        cats_explored.add(category_map.get(t, "osint"))
    return {
        "total_scans": total_scans,
        "unique_tools_used": len(unique_tools),
        "skill_progress": skill_progress,
        "categories_explored": len(cats_explored),
        "top_tools": [{"tool": t["_id"], "count": t["count"]} for t in top_tools],
        "recent_activity": recent[:5],
    }

# ========== PERSISTENT STATS & LAB PROGRESS ==========

@api_router.get("/stats/me")
async def get_my_stats(user: dict = Depends(get_current_user)):
    """Get per-user persistent stats from MongoDB"""
    user_stats = await db.user_stats.find_one({"user_id": user["id"]}, {"_id": 0})
    if not user_stats:
        # Calculate from activity logs as initial seed
        total_scans = await db.activity_logs.count_documents({"user_id": user["id"], "action": "tool_execute"})
        unique_tools = await db.activity_logs.distinct("tool_name", {"user_id": user["id"], "action": "tool_execute"})
        user_stats = {
            "user_id": user["id"],
            "tools_used": list(unique_tools),
            "total_scans": total_scans,
            "labs_completed": [],
            "hours_logged": 0,
            "last_updated": datetime.now(timezone.utc).isoformat()
        }
        await db.user_stats.insert_one({**user_stats})
    return {
        "tools_used": len(user_stats.get("tools_used", [])),
        "tools_used_list": user_stats.get("tools_used", []),
        "total_scans": user_stats.get("total_scans", 0),
        "labs_completed": user_stats.get("labs_completed", []),
        "hours_logged": user_stats.get("hours_logged", 0),
        "last_updated": user_stats.get("last_updated")
    }

@api_router.post("/stats/track-scan")
async def track_scan(request: Request, user: dict = Depends(get_current_user)):
    """Track a tool scan — called by frontend after successful execution"""
    body = await request.json()
    tool_id = body.get("tool_id")
    if not tool_id:
        raise HTTPException(status_code=400, detail="tool_id required")

    await db.user_stats.update_one(
        {"user_id": user["id"]},
        {
            "$inc": {"total_scans": 1},
            "$addToSet": {"tools_used": tool_id},
            "$set": {"last_updated": datetime.now(timezone.utc).isoformat()}
        },
        upsert=True
    )
    # Fetch updated to return
    updated = await db.user_stats.find_one({"user_id": user["id"]}, {"_id": 0})
    return {
        "tools_used": len(updated.get("tools_used", [])),
        "total_scans": updated.get("total_scans", 0)
    }

@api_router.get("/stats/lab-progress")
async def get_lab_progress(user: dict = Depends(get_current_user)):
    """Get user's lab completion progress"""
    user_stats = await db.user_stats.find_one({"user_id": user["id"]}, {"_id": 0})
    return {
        "completed_labs": user_stats.get("labs_completed", []) if user_stats else [],
        "hours_logged": user_stats.get("hours_logged", 0) if user_stats else 0
    }

@api_router.post("/stats/lab-toggle")
async def toggle_lab_completion(request: Request, user: dict = Depends(get_current_user)):
    """Toggle a lab project as completed or uncompleted"""
    body = await request.json()
    lab_id = body.get("lab_id")
    completed = body.get("completed", True)
    hours = body.get("hours", 0)

    if not lab_id:
        raise HTTPException(status_code=400, detail="lab_id required")

    # Ensure user_stats exists
    existing = await db.user_stats.find_one({"user_id": user["id"]})
    if not existing:
        await db.user_stats.insert_one({
            "user_id": user["id"],
            "tools_used": [],
            "total_scans": 0,
            "labs_completed": [],
            "hours_logged": 0,
            "last_updated": datetime.now(timezone.utc).isoformat()
        })

    if completed:
        await db.user_stats.update_one(
            {"user_id": user["id"]},
            {
                "$addToSet": {"labs_completed": lab_id},
                "$inc": {"hours_logged": hours},
                "$set": {"last_updated": datetime.now(timezone.utc).isoformat()}
            }
        )
    else:
        await db.user_stats.update_one(
            {"user_id": user["id"]},
            {
                "$pull": {"labs_completed": lab_id},
                "$set": {"last_updated": datetime.now(timezone.utc).isoformat()}
            }
        )

    updated = await db.user_stats.find_one({"user_id": user["id"]}, {"_id": 0})
    return {
        "completed_labs": updated.get("labs_completed", []),
        "hours_logged": updated.get("hours_logged", 0)
    }

# ========== ADMIN: Tool Manager ==========

@api_router.get("/admin/tool-config")
async def get_tool_config(user: dict = Depends(get_admin_user)):
    config = await db.tool_config.find({}, {"_id": 0}).to_list(100)
    config_map = {c["tool_id"]: c for c in config}
    return config_map

@api_router.put("/admin/tool-config/{tool_id}")
async def update_tool_config(tool_id: str, request: Request, user: dict = Depends(get_admin_user)):
    body = await request.json()
    enabled = body.get("enabled", True)
    await db.tool_config.update_one(
        {"tool_id": tool_id},
        {"$set": {"tool_id": tool_id, "enabled": enabled, "updated_by": user["email"], "updated_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True
    )
    await log_activity(user["id"], user["email"], "admin_tool_config", "admin", f"{'enabled' if enabled else 'disabled'} tool: {tool_id}")
    return {"tool_id": tool_id, "enabled": enabled}

# ========== PDF REPORT GENERATION ==========
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors as rl_colors
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT

class PDFReportRequest(BaseModel):
    tool_name: str
    target: str
    results: dict
    timestamp: Optional[str] = None

@api_router.post("/report/pdf")
async def generate_pdf_report(req: PDFReportRequest, user: dict = Depends(get_optional_user)):
    """Generate a professional PDF security report"""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=20*mm, bottomMargin=20*mm, leftMargin=20*mm, rightMargin=20*mm)
    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle('CustomTitle', parent=styles['Title'], fontSize=22, textColor=rl_colors.HexColor('#00e5ff'), spaceAfter=6)
    subtitle_style = ParagraphStyle('CustomSubtitle', parent=styles['Normal'], fontSize=10, textColor=rl_colors.HexColor('#888888'), spaceAfter=12)
    heading_style = ParagraphStyle('CustomHeading', parent=styles['Heading2'], fontSize=13, textColor=rl_colors.HexColor('#00e5ff'), spaceBefore=14, spaceAfter=6)
    body_style = ParagraphStyle('CustomBody', parent=styles['Normal'], fontSize=9, textColor=rl_colors.HexColor('#cccccc'), leading=13)
    key_style = ParagraphStyle('KeyStyle', parent=styles['Normal'], fontSize=9, textColor=rl_colors.HexColor('#00e5ff'), leading=13)
    val_style = ParagraphStyle('ValStyle', parent=styles['Normal'], fontSize=9, textColor=rl_colors.HexColor('#ffffff'), leading=13, wordWrap='CJK')

    story = []

    # Header
    story.append(Paragraph("YN CYBER TOOLKIT // ARGUS LITE", title_style))
    story.append(Paragraph("SECURITY INTELLIGENCE REPORT", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=1, color=rl_colors.HexColor('#00e5ff')))
    story.append(Spacer(1, 8*mm))

    # Meta info
    ts = req.timestamp or datetime.now(timezone.utc).isoformat()
    meta_data = [
        ["TOOL:", req.tool_name.upper()],
        ["TARGET:", req.target[:80]],
        ["GENERATED:", ts[:19].replace('T', ' ')],
        ["ANALYST:", user.get("email", "anonymous") if user else "anonymous"],
        ["CLASSIFICATION:", "SIMULATED / EDUCATIONAL"],
    ]
    meta_table = Table(meta_data, colWidths=[35*mm, 130*mm])
    meta_table.setStyle(TableStyle([
        ('TEXTCOLOR', (0, 0), (0, -1), rl_colors.HexColor('#00e5ff')),
        ('TEXTCOLOR', (1, 0), (1, -1), rl_colors.HexColor('#ffffff')),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('FONTNAME', (0, 0), (0, -1), 'Courier-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Courier'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 6*mm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=rl_colors.HexColor('#333333')))
    story.append(Spacer(1, 4*mm))

    # Results
    story.append(Paragraph("ANALYSIS RESULTS", heading_style))

    def render_value(val, depth=0):
        """Convert any value to a safe PDF string"""
        if isinstance(val, bool):
            return "TRUE" if val else "FALSE"
        if val is None:
            return "N/A"
        if isinstance(val, (int, float)):
            return str(val)
        if isinstance(val, list):
            if not val:
                return "(empty)"
            items = []
            for item in val[:15]:
                if isinstance(item, dict):
                    parts = [f"{k}: {render_value(v, depth+1)}" for k, v in item.items()]
                    items.append(" | ".join(parts))
                else:
                    items.append(str(item)[:100])
            return "\n".join(items)
        if isinstance(val, dict):
            parts = [f"{k}: {render_value(v, depth+1)}" for k, v in val.items()]
            return "\n".join(parts)
        return str(val)[:500]

    results = req.results
    table_data = []
    for key, value in results.items():
        rendered = render_value(value)
        # Escape XML for reportlab
        safe_key = key.replace('_', ' ').upper().replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        safe_val = rendered.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('\n', '<br/>')
        table_data.append([
            Paragraph(safe_key, key_style),
            Paragraph(safe_val, val_style)
        ])

    if table_data:
        results_table = Table(table_data, colWidths=[40*mm, 125*mm])
        results_table.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('LINEBELOW', (0, 0), (-1, -1), 0.5, rl_colors.HexColor('#222222')),
        ]))
        story.append(results_table)

    # Footer
    story.append(Spacer(1, 10*mm))
    story.append(HRFlowable(width="100%", thickness=1, color=rl_colors.HexColor('#00e5ff')))
    story.append(Spacer(1, 3*mm))
    footer_style = ParagraphStyle('Footer', parent=styles['Normal'], fontSize=7, textColor=rl_colors.HexColor('#555555'), alignment=TA_CENTER)
    story.append(Paragraph("YN CYBER TOOLKIT v2.0 // ARGUS LITE // EDUCATIONAL PURPOSES ONLY // SIMULATED ENVIRONMENT", footer_style))
    story.append(Paragraph("This report was generated for cybersecurity training. No real systems were targeted.", footer_style))

    doc.build(story)
    buffer.seek(0)
    pdf_bytes = buffer.getvalue()

    filename = f"argus_report_{req.tool_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    return Response(content=pdf_bytes, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{filename}"'})

# ========== RESULT COMPARISON MODE ==========

class ComparisonRequest(BaseModel):
    tool_id: str
    targets: List[str]

@api_router.post("/tools/compare")
async def compare_tool_results(req: ComparisonRequest, request: Request, user: dict = Depends(get_optional_user)):
    """Run the same tool against multiple targets and return side-by-side results"""
    import httpx
    if len(req.targets) < 2:
        raise HTTPException(status_code=400, detail="At least 2 targets required for comparison")
    if len(req.targets) > 5:
        raise HTTPException(status_code=400, detail="Maximum 5 targets for comparison")

    results = []
    async with httpx.AsyncClient(timeout=20) as client:
        for target in req.targets:
            try:
                resp = await client.post(
                    f"http://localhost:8001/api/tools/{req.tool_id}",
                    json={"target": target},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    results.append({"target": target, "status": "success", "data": data.get("results", data)})
                else:
                    results.append({"target": target, "status": "error", "error": f"HTTP {resp.status_code}"})
            except Exception as e:
                results.append({"target": target, "status": "error", "error": str(e)[:100]})

    return {
        "tool_id": req.tool_id,
        "targets": req.targets,
        "results": results,
        "comparison_count": len(results),
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

app.include_router(api_router)

# ========== WEBSOCKET: Live Threat Feed ==========
import asyncio
import random as ws_random

THREAT_TYPES = [
    {"type": "Brute Force Attempt", "category": "authentication", "severity": "HIGH", "sector": "Financial"},
    {"type": "SQL Injection Probe", "category": "web_attack", "severity": "CRITICAL", "sector": "E-Commerce"},
    {"type": "Phishing Campaign", "category": "phishing", "severity": "HIGH", "sector": "Healthcare"},
    {"type": "Port Scan Detected", "category": "network", "severity": "MEDIUM", "sector": "Government"},
    {"type": "Malware C2 Beacon", "category": "malware", "severity": "CRITICAL", "sector": "Technology"},
    {"type": "DDoS Traffic Spike", "category": "network", "severity": "HIGH", "sector": "Media"},
    {"type": "Credential Stuffing", "category": "authentication", "severity": "HIGH", "sector": "Retail"},
    {"type": "XSS Payload Detected", "category": "web_attack", "severity": "MEDIUM", "sector": "Education"},
    {"type": "Ransomware Activity", "category": "malware", "severity": "CRITICAL", "sector": "Healthcare"},
    {"type": "DNS Tunneling", "category": "network", "severity": "MEDIUM", "sector": "Finance"},
    {"type": "Suspicious Login", "category": "authentication", "severity": "LOW", "sector": "General"},
    {"type": "Data Exfiltration Attempt", "category": "breach", "severity": "CRITICAL", "sector": "Defense"},
    {"type": "Normal User Activity", "category": "system", "severity": "LOW", "sector": "Internal"},
    {"type": "Certificate Anomaly", "category": "network", "severity": "MEDIUM", "sector": "Technology"},
    {"type": "API Rate Limit Hit", "category": "web_attack", "severity": "LOW", "sector": "SaaS"},
]

REGIONS = ["North America", "Europe", "Asia Pacific", "Middle East", "South America", "Africa"]

@app.websocket("/api/ws/threat-feed")
async def websocket_threat_feed(websocket: WebSocket):
    await websocket.accept()
    risk_score = 35
    try:
        while True:
            event = ws_random.choice(THREAT_TYPES)
            # Adjust risk score
            sev_weight = {"CRITICAL": 12, "HIGH": 7, "MEDIUM": 3, "LOW": -5}.get(event["severity"], 0)
            risk_score = max(0, min(100, risk_score + sev_weight + ws_random.randint(-3, 3)))
            threat = {
                "id": str(uuid.uuid4())[:8],
                "type": event["type"],
                "category": event["category"],
                "severity": event["severity"],
                "description": f"{event['type']} detected targeting {event['sector']} sector",
                "region": ws_random.choice(REGIONS),
                "target_sector": event["sector"],
                "indicators": ws_random.randint(1, 25),
                "source_ip": f"{ws_random.randint(1,254)}.{ws_random.randint(0,255)}.{ws_random.randint(0,255)}.{ws_random.randint(1,254)}",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "risk_score": risk_score,
                "system_status": "SAFE" if risk_score < 40 else "WARNING" if risk_score < 70 else "CRITICAL",
            }
            await websocket.send_json(threat)
            # Random interval 2-5 seconds
            await asyncio.sleep(ws_random.uniform(2, 5))
    except WebSocketDisconnect:
        pass
    except Exception:
        pass

# CORS - Allow frontend
frontend_url = os.environ.get('FRONTEND_URL', 'http://localhost:3000')
app.add_middleware(
    CORSMiddleware,
    allow_origins=[frontend_url, "https://cyber-toolkit-lab.preview.emergentagent.com", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Startup events
@app.on_event("startup")
async def startup_event():
    # Create indexes
    await db.users.create_index("email", unique=True)
    await db.login_attempts.create_index("identifier")
    await db.activity_logs.create_index("user_id")
    await db.activity_logs.create_index("timestamp")
    
    # Seed admin
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@yntoolkit.com")
    admin_password = os.environ.get("ADMIN_PASSWORD", "admin123")
    
    existing = await db.users.find_one({"email": admin_email})
    if not existing:
        await db.users.insert_one({
            "email": admin_email,
            "password_hash": hash_password(admin_password),
            "name": "Admin",
            "role": "admin",
            "api_key": generate_api_key(),
            "created_at": datetime.now(timezone.utc).isoformat()
        })
        logger.info(f"Admin user created: {admin_email}")
    
    # Write credentials
    Path("/app/memory").mkdir(exist_ok=True)
    with open("/app/memory/test_credentials.md", "w") as f:
        f.write(f"# Test Credentials\n\n## Admin\n- Email: {admin_email}\n- Password: {admin_password}\n- Role: admin\n")

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
