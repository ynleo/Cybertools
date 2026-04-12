# YN Cyber Toolkit (ARGUS Lite) - Product Requirements

## Original Problem Statement
Build a comprehensive, educational cybersecurity and OSINT lab platform with a cyberpunk/hacker/SOC dashboard aesthetic.

## Architecture
- Frontend: React + Tailwind CSS + shadcn/ui + React Router
- Backend: FastAPI + MongoDB (Motor) + WebSocket
- Auth: JWT-based with bcrypt, cookie-based sessions
- AI: GPT-5.2 via Emergent Universal Key

## What's Been Implemented

### Auth & Admin (DONE)
- JWT Auth, brute-force protection, rate limiting
- Admin Dashboard with activity logging, security flags
- Admin Tool Manager: enable/disable individual tools via toggle switches

### Dashboard UX (DONE)
- Overview panel: System Mode, Tools Used, Total Scans, Skill Progress
- Settings panel: Mode Control (Beginner/Learning/Lab/Expert), Safety & Ethics, Tool Categories, UI Prefs
- Notifications panel: Intelligence Feed
- Mode-based tool filtering, collapsible categories, safety banner
- Structured SOC-style result cards (no raw JSON)

### WebSocket Live Threat Dashboard (DONE - 2026-04-12)
- Real WebSocket at /api/ws/threat-feed
- Events every 2-5 seconds with 15 threat types
- Dynamic risk score meter (0-100) with SAFE/WARNING/CRITICAL states
- LIVE/OFFLINE indicator, PAUSE/RESUME control
- Color-coded severity (CRITICAL/HIGH/MEDIUM/LOW)
- Source IP, region, sector, IOC count per event

### 48 OSINT & Security Tools (ALL UPGRADED)
- 25+ real OSINT tools, 11 defensive analyzers, 5 phishing tools, 6+ advanced tools
- AI Copilot powered by GPT-5.2

## Backlog
- P1: HIBP API key for real breach data
- P2: Learning Path system with progress tracking
- P3: PDF security report export
- P3: Result Comparison Mode
