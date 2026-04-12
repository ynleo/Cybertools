# YN Cyber Toolkit (ARGUS Lite) - Product Requirements

## Original Problem Statement
Build a comprehensive, educational cybersecurity and OSINT lab platform with a cyberpunk/hacker/SOC dashboard aesthetic.

## Architecture
- Frontend: React + Tailwind CSS + shadcn/ui + React Router
- Backend: FastAPI + MongoDB (Motor)
- Auth: JWT-based with bcrypt
- AI: GPT-5.2 via Emergent Universal Key

## What's Been Implemented

### Auth & Admin (DONE)
- JWT Auth, brute-force protection, rate limiting
- Admin Dashboard with activity logging, security flags

### Dashboard UX Overhaul (2026-04-12) - DONE
- Overview panel: System Mode, Tools Used, Total Scans, Skill Progress
- Settings panel: Mode Control (Beginner/Learning/Lab/Expert), Safety & Ethics toggles, Tool Category toggles, UI Preferences (compact view, animation intensity)
- Notifications panel: Intelligence Feed with system/learning/risk/tool alerts
- Mode-based tool filtering (Beginner=OSINT only, Learning=3 categories, Lab/Expert=all)
- Renamed categories: Security Testing Lab, Threat Awareness Lab, Network Stress Simulation
- Collapsible tool category sections
- Safety banner: "SIMULATED ENVIRONMENT ONLY"
- Tool cards: Risk Level labels (Low/Medium/High), "RUN IN SANDBOX" label
- Mode badge + SAFE indicator in header
- Settings stored per-user in MongoDB

### 48 OSINT & Security Tools (ALL UPGRADED)
- 25+ OSINT tools with real APIs (dnspython, python-whois, phonenumbers, BeautifulSoup, NVD, macvendors, ipinfo, archive.org)
- 11 defensive security analyzers (SQLi, XSS, LFI, CORS, open redirect, clickjacking, JWT, etc.)
- 5 phishing simulation tools (homoglyph, typosquat, email header, deep link, fraud detector)
- 6 advanced tools (encryption lab, file scanner, AI copilot, threat dashboard, behavior analysis, control center)

### AI Copilot (DONE)
- GPT-5.2 via Emergent Universal Key, MongoDB conversation history, session support

## Backlog
- P1: WebSocket real-time threat feed for Live Threat Dashboard
- P2: HIBP API key for real breach data
- P3: Admin tool manager (enable/disable individual tools from admin panel)
