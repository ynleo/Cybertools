# YN Cyber Toolkit (ARGUS Lite) - Product Requirements

## Original Problem Statement
Build a comprehensive, educational cybersecurity and OSINT lab platform with a cyberpunk/hacker/SOC dashboard aesthetic.

## Architecture
- Frontend: React + Tailwind CSS + shadcn/ui + React Router
- Backend: FastAPI + MongoDB (Motor)
- Auth: JWT-based with bcrypt
- AI: GPT-5.2 via Emergent Universal Key
- Dependencies: dnspython, python-whois, phonenumbers, beautifulsoup4, cryptography

## What's Been Implemented

### Auth & Admin (DONE)
- JWT Auth with brute-force protection, rate limiting
- Admin Dashboard with activity logging, security flags

### OSINT Tools — ALL UPGRADED
1-26: All OSINT tools (username search, email, phone, WHOIS, DNS, subdomain, HTTP headers, tech detect, port scan, reverse DNS, MAC, email breach, metadata, SSL/TLS, wayback, robots/sitemap, google dorks, link extractor, traceroute, ASN, hash ID, CVE, banner grab, ping sweep)

### Exploitation → Defensive Analyzers
SQLi, XSS, LFI, open redirect, dir bruteforce, CORS, JWT analyzer, payload encoder, reverse shell (edu), clickjacking, stress test

### Phishing Simulation — UPGRADED (2026-04-12)
- Homoglyph Generator: 12 Cyrillic substitutions, risk scoring, full lookalike + single-char variants
- Typosquatting Simulator: 6 generation types (missing char, repeated, transposition, substitution, wrong TLD, suffix), 28+ variants
- Email Header Analyzer: SPF/DKIM/DMARC parsing, From/Reply-To/Return-Path mismatch detection, risk scoring

### Phase 3/4 Tools — UPGRADED (2026-04-12)
- Encryption Lab: simultaneous MD5/SHA256/SHA512/Base64/Hex/ROT13/AES sim, comparison table
- File Scanner: enhanced heuristic engine (keywords, script injection, obfuscation, system commands)
- Identity Fraud Detector: urgency/payment/brand/info request detection
- AI Copilot: GPT-5.2 powered, session support
- Deep Link Scanner, Threat Dashboard, Behavior Analysis, Vuln Simulator, Control Center

## Backlog
- P1: WebSocket real-time threat feed
- P2: HIBP API key for real breach data
- P3: Phase 3/4 frontend page animations polish
