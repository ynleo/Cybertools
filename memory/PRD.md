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

## What's Been Implemented

### Phase 1 & 2 (DONE)
- JWT Auth System with brute-force protection, rate limiting
- Admin Dashboard with activity logging & security flags
- 35+ OSINT/Recon tools (username search, email lookup, DNS, WHOIS, port scan, etc.)
- 10+ Exploitation tools (simulated - SQLi, XSS, LFI, CORS, etc.)
- Deep Link Forensic Scanner with full URL analysis
- Phishing simulation tools (homoglyph, typosquat, email header)

### Phase 3 & 4 (Scaffolded, Needs Refinement)
- Vulnerability Simulator page
- Security AI Copilot page
- Live Threat Dashboard page
- Encryption Lab page
- Control Center page
- Fraud Detector page

### Bug Fix (2026-04-12)
- Fixed username-search OSINT tool: was incorrectly marking 301/302/403 as "not found"
- Implemented proper redirect following, content analysis, confidence scoring (0.0-1.0)
- Added soft-404 detection (HTTP 200 with "user not found" in body)
- Added 4 new platforms (GitLab, Twitch, Steam, Keybase) - total 12
- Built specialized OSINT-style frontend renderer with confidence bars, badges, reasons
- Output format: {platform, url, found, confidence, status, final_url, reason}

## Backlog
- P1: Integrate real LLM into Security AI Copilot (via Emergent Universal Key)
- P2: WebSocket-based real-time Live Threat Dashboard
- P2: Refine Phase 3/4 tool pages (animations, movie-level hacker design)
- P3: Behavior Analysis Engine enhancements

## Key Credentials
- Admin: admin@yntoolkit.com / admin123
