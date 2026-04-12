# YN Cyber Toolkit (ARGUS Lite) - Product Requirements

## Original Problem Statement
Build a comprehensive, educational cybersecurity and OSINT lab platform with a cyberpunk/hacker/SOC dashboard aesthetic. Structured across multiple phases with tools for reconnaissance, exploitation (simulated), phishing analysis, and advanced security operations.

## Core Requirements
- Robust login/auth system with admin logging, rate limiting, suspicious activity detection
- All attack tools MUST be sandboxed/simulated (educational only)
- Cyberpunk dark mode UI (neon green/cyan, terminal aesthetics)

## Architecture
- Frontend: React + Tailwind CSS + shadcn/ui + React Router
- Backend: FastAPI + MongoDB (Motor)
- Auth: JWT-based with bcrypt password hashing
- AI: GPT-5.2 via Emergent Universal Key (emergentintegrations library)

## What's Been Implemented

### Phase 1 & 2 (DONE)
- JWT Auth System with brute-force protection, rate limiting
- Admin Dashboard with activity logging & security flags
- 35+ OSINT/Recon tools (username search, email lookup, DNS, WHOIS, port scan, etc.)
- 10+ Exploitation tools (simulated - SQLi, XSS, LFI, CORS, etc.)
- Deep Link Forensic Scanner with full URL analysis
- Phishing simulation tools (homoglyph, typosquat, email header)

### Phase 3 & 4 (Scaffolded)
- Vulnerability Simulator page (working)
- Security AI Copilot page (working - GPT-5.2 powered)
- Live Threat Dashboard page (working - simulated feed)
- Encryption Lab page (working)
- Control Center page (working)
- Fraud Detector page (working)
- Behavior Analysis Engine (working)
- File Scanner (working)

### Username Lookup OSINT Upgrade (2026-04-12)
- Sherlock/Maigret-style intelligence engine with BeautifulSoup content validation
- 16 platforms: GitHub, Twitter/X, Instagram, Reddit, LinkedIn, TikTok, Pinterest, Medium, GitLab, Twitch, Steam, Keybase, Dev.to, HackerNews, Behance, Dribbble
- Smart detection: always follows redirects, checks page content for soft-404
- Validation signals: username in page title, URL, meta tags boost confidence
- Three-state results: found (true), not found (false), uncertain ("unknown")
- Confidence scoring 0.0-1.0 with reason field explaining each result
- Proper error handling: SSL, DNS, timeout, connection errors

### AI Copilot LLM Integration (2026-04-12)
- Real GPT-5.2 integration via Emergent Universal Key (emergentintegrations library)
- System prompt as ARGUS cybersecurity expert
- Conversation history stored in MongoDB (copilot_messages collection)
- Session support with unique session IDs
- Structured response parsing: risk level, prevention tips, suggested questions
- Multi-turn conversation with context awareness
- New Chat button for fresh sessions

## Backlog
- P1: Refine Phase 3/4 tool pages (animations, movie-level hacker design polish)
- P2: WebSocket-based real-time Live Threat Dashboard
- P3: Behavior Analysis Engine enhancements

## Key Credentials
- Admin: admin@yntoolkit.com / admin123

## Key API Endpoints
- POST /api/auth/login, /api/auth/register, /api/auth/logout
- GET /api/auth/me
- POST /api/tools/username-search (OSINT intelligence engine)
- POST /api/ai-copilot/ask (GPT-5.2 powered)
- GET /api/ai-copilot/history, /api/ai-copilot/sessions
- POST /api/tools/vuln-simulator, /api/tools/encryption-lab, /api/tools/fraud-detector, /api/tools/file-scanner
- GET /api/threat-feed, /api/behavior-analysis
- GET /api/admin/stats, /api/admin/logs, /api/admin/security-flags
