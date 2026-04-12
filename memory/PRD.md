# YN Cyber Toolkit (ARGUS Lite) - Product Requirements

## Original Problem Statement
Build a comprehensive, educational cybersecurity and OSINT lab platform with a cyberpunk/hacker/SOC dashboard aesthetic.

## Architecture
- Frontend: React + Tailwind CSS + shadcn/ui + React Router
- Backend: FastAPI + MongoDB (Motor) + WebSocket
- Auth: JWT-based with bcrypt, cookie-based sessions
- AI: GPT-5.2 via Emergent Universal Key
- PDF: reportlab for security report generation

## What's Been Implemented

### Auth & Admin (DONE)
- JWT Auth, brute-force protection, rate limiting
- Admin Dashboard with activity logging, security flags
- Admin Tool Manager: enable/disable individual tools

### Dashboard UX (DONE)
- Overview panel, Settings panel (Mode Control, Safety, Categories, UI Prefs)
- Notifications panel, Mode-based filtering, Collapsible categories
- SOC-style structured result cards

### WebSocket Live Threat Dashboard (DONE)
- Real WebSocket at /api/ws/threat-feed, 15 threat types, dynamic risk meter

### PDF Security Report Export (DONE - 2026-04-12)
- POST /api/report/pdf generates professional PDF with ARGUS branding
- Tool name, target, results, timestamp, analyst email
- Download button on every tool result page

### Result Comparison Mode (DONE - 2026-04-12)
- /compare page with tool selector (10 supported tools)
- 2-5 target inputs with side-by-side comparison table
- Differences automatically highlighted (yellow background)
- PDF export per target from comparison view
- Backend uses httpx AsyncClient for parallel tool execution

### Tool Usage Tracking (DONE - 2026-04-12)
- localStorage-based stats tracking via shared `statsTracker.js` utility
- Dashboard overview panel shows: Tools Used (X/48), Total Scans, Skill Progress %
- Merges localStorage data with backend `/api/dashboard/overview` for hybrid approach
- Tracking integrated into ToolPage.jsx + all 6 specialized tool pages
- Stats persist across sessions via `yn_stats` localStorage key

### Learning Labs - 25 Cybersecurity Projects (DONE - 2026-04-12)
- Dedicated /learning-labs page with 25 intermediate-level project prompts
- Categories: Network Security, Penetration Testing, Cryptography, Web Security, SOC Operations, Threat Intelligence, Malware Analysis, DevSecOps, Human Security, Digital Forensics, GRC
- Search, category filter, difficulty filter (Beginner/Intermediate/Advanced)
- Expandable cards with learning objectives, tools/concepts, estimated hours
- Completion tracking with Mark Complete toggle (persisted to localStorage)
- Progress overview: Total Projects, Completed, Hours Logged, Lab Progress %
- Accessible from Dashboard via LEARNING LABS button in safety banner

### 48 OSINT & Security Tools (ALL UPGRADED)
- 25+ real OSINT tools, 11 defensive analyzers, 5 phishing tools, 6+ advanced tools
- AI Copilot powered by GPT-5.2

## Backlog
- P1: Upgrade localStorage stats to persistent MongoDB storage (per-user)
- P1: Backend RBAC enforcement on /api/admin routes
- P2: HIBP API key for real breach data (needs user API key)
- P2: Scheduled/recurring OSINT scans with change-detection alerts
- P3: Refactor server.py (3300+ lines) into modular routers/
