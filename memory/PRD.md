# YN Cyber Toolkit (ARGUS Lite) - Product Requirements

## Original Problem Statement
Build a comprehensive, educational cybersecurity and OSINT lab platform with a cyberpunk/hacker/SOC dashboard aesthetic.

## Architecture
- Frontend: React + Tailwind CSS + shadcn/ui + React Router
- Backend: FastAPI + MongoDB (Motor) + WebSocket
- Auth: JWT-based with bcrypt, cookie-based sessions
- AI: GPT-5.2 via Emergent Universal Key
- PDF: reportlab for security report generation
- Stats: MongoDB `user_stats` collection for per-user persistent tracking

## DB Schema
- `users`: {email, name, password_hash, is_admin, api_key, role}
- `activity_logs`: {user_id, user_email, action, tool_name, target, risk_score, timestamp}
- `user_stats`: {user_id, tools_used[], total_scans, labs_completed[], hours_logged, last_updated}
- `tool_config`: {tool_id, enabled, updated_by, updated_at}
- `login_attempts`: {identifier, attempts, last_attempt}
- `security_flags`: {user_id, status, risk_score}

## What's Been Implemented

### Auth & Admin (DONE)
- JWT Auth, brute-force protection, rate limiting
- Admin Dashboard with activity logging, security flags
- Admin Tool Manager: enable/disable individual tools
- **RBAC enforcement**: All `/api/admin/*` routes use `get_admin_user` Depends — non-admin gets 403

### Dashboard UX (DONE)
- Overview panel with 3-layer merged stats (localStorage + backend activity_logs + MongoDB user_stats)
- Settings panel (Mode Control, Safety, Categories, UI Prefs)
- Notifications panel, Mode-based filtering, Collapsible categories
- SOC-style structured result cards

### Tool Usage Tracking — MongoDB Persistent (DONE - 2026-04-12)
- `POST /api/stats/track-scan` — increments total_scans, adds tool_id to tools_used set
- `GET /api/stats/me` — returns per-user persistent stats from MongoDB
- Frontend `statsTracker.js` writes to both localStorage (instant) and MongoDB (persistent)
- Dashboard `getMergedStats()` merges 3 sources using `Math.max()`

### Learning Labs — 25 Cybersecurity Projects (DONE - 2026-04-12)
- Responsive grid layout: `auto-fill, minmax(min(100%, 340px), 1fr)` — no overflow
- SOC-style cards: icon + title → short description → meta tags (category, difficulty, hours)
- Text wrapping: `overflow-wrap: anywhere`, `word-break: break-word`
- Categories: Network Security, Penetration Testing, Cryptography, Web Security, SOC Operations, Threat Intelligence, Malware Analysis, DevSecOps, Human Security, Digital Forensics, GRC
- Search, category filter, difficulty filter
- MongoDB-backed completion tracking: `POST /api/stats/lab-toggle`, `GET /api/stats/lab-progress`
- Progress overview: Total Projects, Completed, Hours Logged, Lab Progress %

### WebSocket Live Threat Dashboard (DONE)
- Real WebSocket at /api/ws/threat-feed, 15 threat types, dynamic risk meter

### PDF Security Report Export (DONE)
- POST /api/report/pdf generates professional PDF with ARGUS branding

### Result Comparison Mode (DONE)
- /compare page with tool selector, 2-5 target inputs, side-by-side comparison, diff highlighting

### 48 OSINT & Security Tools (ALL UPGRADED)
- 25+ real OSINT tools, 11 defensive analyzers, 5 phishing tools, 6+ advanced tools
- AI Copilot powered by GPT-5.2

## API Routes
- `POST /api/stats/track-scan` — Track tool execution (per-user MongoDB)
- `GET /api/stats/me` — Get user's persistent stats
- `GET /api/stats/lab-progress` — Get lab completion progress
- `POST /api/stats/lab-toggle` — Toggle lab completion
- `GET /api/dashboard/overview` — Dashboard overview from activity_logs
- `POST /api/tools/{tool_id}` — Execute tool
- `GET /api/admin/tool-config` — Admin tool toggles (RBAC protected)
- `PUT /api/admin/tool-config/{tool_id}` — Update tool toggle (RBAC protected)

## Backlog
- P2: HIBP API key for real breach data (needs user API key)
- P2: Connect Tools ↔ Labs (suggest relevant labs after tool execution)
- P2: Scheduled/recurring OSINT scans with change-detection alerts
- P3: Refactor server.py (3400+ lines) into modular routers/
