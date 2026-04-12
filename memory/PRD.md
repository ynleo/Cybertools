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

### OSINT Tools — ALL UPGRADED (2026-04-12)
1. Username Search (16 platforms, Sherlock-style, BeautifulSoup content validation)
2. Email Lookup (real MX records via dnspython, risk scoring, HIBP-ready)
3. Phone Lookup (phonenumbers lib, E.164, carrier/region detection)
4. IP Lookup (ip-api.com geolocation)
5. WHOIS Lookup (python-whois, no subprocess)
6. DNS Lookup (full dnspython — A/AAAA/MX/NS/TXT/CNAME/SOA)
7. Subdomain Enum (36-word wordlist, dns.resolver)
8. HTTP Headers (URL validation, security grading A-D)
9. Tech Detect (crash-proof, URL validation)
10. Port Scanner (input parsing fix, real socket checks)
11. Reverse DNS (GeoIP enrichment via ip-api.com)
12. MAC Lookup (real macvendors.com API)
13. Email Breach (HIBP-ready, graceful unknown)
14. Metadata Extractor (BeautifulSoup, URL validation)
15. SSL/TLS Info (validity analysis, security grading)
16. Wayback Machine (real archive.org API)
17. Robots & Sitemap (real HTTP checks)
18. Google Dorks (categorized safe output)
19. Link Extractor (BeautifulSoup, deduplication)
20. Traceroute, ASN Lookup (ipinfo.io), Hash ID (regex+bcrypt), CVE Search (NVD v2), Banner Grab (input parsing fix), Ping Sweep (TCP probe)

### Exploitation Tools → Defensive Analyzers (2026-04-12)
- SQLi Test → URL parameter risk analyzer
- XSS Scan → reflection point detector
- Dir Bruteforce → web path exposure analyzer (risk classification)
- CORS Scan → SSL-safe header analysis
- Open Redirect → redirect parameter analyzer
- LFI Test → path traversal pattern detector
- JWT Analyzer → security scoring engine (0-100)
- Payload Encoder → safe encoding utility (+HTML encoding)
- Reverse Shell → educational simulator (NO real commands)
- Clickjacking → header-based security report
- Stress Test → CPU/RAM simulation engine

### AI Copilot (DONE)
- GPT-5.2 via Emergent Universal Key
- MongoDB conversation history, session support

### Phase 3/4 Pages (Scaffolded)
- Vulnerability Simulator, Threat Dashboard, Encryption Lab, Control Center, Fraud Detector

## Backlog
- P1: Refine Phase 3/4 tool page animations
- P2: WebSocket real-time threat feed
- P3: HIBP API key integration for real breach data
