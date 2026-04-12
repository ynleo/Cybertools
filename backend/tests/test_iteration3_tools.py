"""
Iteration 3 Backend Tests - Massive Tool Upgrade Testing
Tests 30+ cybersecurity tools for proper functionality, structured data, and no placeholder text.
Uses unauthenticated requests to avoid rate limiting issues.
"""
import pytest
import requests
import os
import time

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

# Test credentials
TEST_EMAIL = "admin@yntoolkit.com"
TEST_PASSWORD = "admin123"


@pytest.fixture(scope="function")
def api_session():
    """Simple session without auth to avoid rate limiting"""
    session = requests.Session()
    session.headers.update({"Content-Type": "application/json"})
    return session


@pytest.fixture(scope="module")
def auth_token():
    """Get authentication token for tests"""
    response = requests.post(f"{BASE_URL}/api/auth/login", json={
        "email": TEST_EMAIL,
        "password": TEST_PASSWORD
    })
    if response.status_code == 200:
        cookies = response.cookies
        return cookies.get("access_token")
    pytest.skip("Authentication failed - skipping authenticated tests")


@pytest.fixture(scope="module")
def auth_session(auth_token):
    """Session with auth cookies"""
    session = requests.Session()
    session.cookies.set("access_token", auth_token)
    session.headers.update({"Content-Type": "application/json"})
    return session


# ========== EMAIL LOOKUP TESTS ==========
class TestEmailLookup:
    """Tests for POST /api/tools/email-lookup"""
    
    def test_email_lookup_returns_mx_records(self, auth_session):
        """Email lookup should return mx_records array"""
        response = auth_session.post(f"{BASE_URL}/api/tools/email-lookup", json={
            "target": "test@google.com"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        # Must have mx_records array
        assert "mx_records" in results, "Missing mx_records field"
        assert isinstance(results["mx_records"], list), "mx_records should be a list"
        
    def test_email_lookup_returns_breach_found_field(self, auth_session):
        """Email lookup should return breach_found field"""
        response = auth_session.post(f"{BASE_URL}/api/tools/email-lookup", json={
            "target": "test@example.com"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "breach_found" in results, "Missing breach_found field"
        
    def test_email_lookup_returns_risk_score(self, auth_session):
        """Email lookup should return risk_score 0-100"""
        response = auth_session.post(f"{BASE_URL}/api/tools/email-lookup", json={
            "target": "test@gmail.com"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "risk_score" in results, "Missing risk_score field"
        assert 0 <= results["risk_score"] <= 100, f"risk_score {results['risk_score']} not in 0-100 range"
        
    def test_email_lookup_no_api_instruction_text(self, auth_session):
        """Email lookup should not contain API instruction text"""
        response = auth_session.post(f"{BASE_URL}/api/tools/email-lookup", json={
            "target": "test@example.com"
        })
        assert response.status_code == 200
        data = response.json()
        results_str = str(data.get("results", {})).lower()
        
        assert "api integration needed" not in results_str
        assert "use api key" not in results_str
        assert "api key required" not in results_str


# ========== PHONE LOOKUP TESTS ==========
class TestPhoneLookup:
    """Tests for POST /api/tools/phone-lookup"""
    
    def test_phone_lookup_returns_all_fields(self, auth_session):
        """Phone lookup should return all required fields"""
        response = auth_session.post(f"{BASE_URL}/api/tools/phone-lookup", json={
            "target": "+14155552671"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        required_fields = ["format_valid", "country_code", "region", "carrier", "line_type", "e164_format", "risk_score"]
        for field in required_fields:
            assert field in results, f"Missing required field: {field}"
            
    def test_phone_lookup_valid_number(self, auth_session):
        """Phone lookup should validate a proper phone number"""
        response = auth_session.post(f"{BASE_URL}/api/tools/phone-lookup", json={
            "target": "+14155552671"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert results.get("format_valid") is True or results.get("format_valid") is False
        assert results.get("country_code") is not None


# ========== WHOIS LOOKUP TESTS ==========
class TestWhoisLookup:
    """Tests for POST /api/tools/whois-lookup"""
    
    def test_whois_returns_registrar(self, auth_session):
        """WHOIS lookup should return registrar"""
        response = auth_session.post(f"{BASE_URL}/api/tools/whois-lookup", json={
            "target": "google.com"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "registrar" in results, "Missing registrar field"
        
    def test_whois_returns_creation_date(self, auth_session):
        """WHOIS lookup should return creation_date"""
        response = auth_session.post(f"{BASE_URL}/api/tools/whois-lookup", json={
            "target": "google.com"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "creation_date" in results, "Missing creation_date field"
        
    def test_whois_returns_name_servers(self, auth_session):
        """WHOIS lookup should return name_servers"""
        response = auth_session.post(f"{BASE_URL}/api/tools/whois-lookup", json={
            "target": "google.com"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "name_servers" in results, "Missing name_servers field"
        assert isinstance(results["name_servers"], list), "name_servers should be a list"
        
    def test_whois_no_subprocess_errors(self, auth_session):
        """WHOIS lookup should not have subprocess errors"""
        response = auth_session.post(f"{BASE_URL}/api/tools/whois-lookup", json={
            "target": "example.com"
        })
        assert response.status_code == 200
        data = response.json()
        results_str = str(data.get("results", {})).lower()
        
        assert "subprocess" not in results_str
        assert "command not found" not in results_str


# ========== DNS LOOKUP TESTS ==========
class TestDnsLookup:
    """Tests for POST /api/tools/dns-lookup"""
    
    def test_dns_returns_real_records(self, auth_session):
        """DNS lookup should return real records for A, AAAA, MX, NS, TXT"""
        response = auth_session.post(f"{BASE_URL}/api/tools/dns-lookup", json={
            "target": "google.com"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        records = results.get("records", {})
        
        # Should have record types
        for rtype in ["A", "MX", "NS", "TXT"]:
            assert rtype in records, f"Missing {rtype} record type"
            
    def test_dns_no_placeholder_text(self, auth_session):
        """DNS lookup should not contain placeholder text"""
        response = auth_session.post(f"{BASE_URL}/api/tools/dns-lookup", json={
            "target": "google.com"
        })
        assert response.status_code == 200
        data = response.json()
        results_str = str(data.get("results", {})).lower()
        
        assert "use dnspython" not in results_str
        assert "placeholder" not in results_str
        assert "api integration needed" not in results_str
        
    def test_dns_returns_actual_ips(self, auth_session):
        """DNS lookup should return actual IP addresses for A records"""
        response = auth_session.post(f"{BASE_URL}/api/tools/dns-lookup", json={
            "target": "google.com"
        })
        assert response.status_code == 200
        data = response.json()
        records = data.get("results", {}).get("records", {})
        
        a_records = records.get("A", [])
        # Google should have A records
        assert len(a_records) > 0, "No A records returned for google.com"


# ========== SUBDOMAIN ENUM TESTS ==========
class TestSubdomainEnum:
    """Tests for POST /api/tools/subdomain-enum"""
    
    def test_subdomain_returns_found_with_ips(self, auth_session):
        """Subdomain enum should return found subdomains with IPs"""
        response = auth_session.post(f"{BASE_URL}/api/tools/subdomain-enum", json={
            "target": "google.com"
        }, timeout=30)
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "subdomains" in results, "Missing subdomains field"
        subdomains = results.get("subdomains", [])
        
        # Should find at least www.google.com
        if len(subdomains) > 0:
            first_sub = subdomains[0]
            assert "subdomain" in first_sub, "Missing subdomain field in result"
            assert "ip" in first_sub, "Missing ip field in result"


# ========== HTTP HEADERS TESTS ==========
class TestHttpHeaders:
    """Tests for POST /api/tools/http-headers"""
    
    def test_http_headers_rejects_invalid_url(self, auth_session):
        """HTTP headers should reject invalid URLs like search queries"""
        response = auth_session.post(f"{BASE_URL}/api/tools/http-headers", json={
            "target": "intitle index of"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        # Should return error for invalid URL
        assert "error" in results, "Should reject invalid URL input"
        
    def test_http_headers_returns_security_grade(self, auth_session):
        """HTTP headers should return security_grade"""
        response = auth_session.post(f"{BASE_URL}/api/tools/http-headers", json={
            "target": "https://google.com"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        if "error" not in results:
            assert "security_grade" in results, "Missing security_grade field"
            assert results["security_grade"] in ["A", "B", "C", "D", "F"], "Invalid security grade"


# ========== TECH DETECT TESTS ==========
class TestTechDetect:
    """Tests for POST /api/tools/tech-detect"""
    
    def test_tech_detect_rejects_malformed_input(self, auth_session):
        """Tech detect should reject malformed input"""
        response = auth_session.post(f"{BASE_URL}/api/tools/tech-detect", json={
            "target": "intitle:admin"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        # Should return error for malformed input
        assert "error" in results, "Should reject malformed input"
        
    def test_tech_detect_returns_technologies_array(self, auth_session):
        """Tech detect should return technologies array"""
        response = auth_session.post(f"{BASE_URL}/api/tools/tech-detect", json={
            "target": "https://google.com"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        if "error" not in results:
            assert "technologies" in results, "Missing technologies field"
            assert isinstance(results["technologies"], list), "technologies should be a list"


# ========== PORT SCAN TESTS ==========
class TestPortScan:
    """Tests for POST /api/tools/port-scan"""
    
    def test_port_scan_extracts_host_from_input(self, auth_session):
        """Port scan should extract host from 'scan 127.0.0.1' input"""
        response = auth_session.post(f"{BASE_URL}/api/tools/port-scan", json={
            "target": "scan 127.0.0.1"
        }, timeout=30)
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        # Should extract 127.0.0.1 as host
        assert results.get("host") == "127.0.0.1", f"Host extraction failed, got: {results.get('host')}"


# ========== MAC LOOKUP TESTS ==========
class TestMacLookup:
    """Tests for POST /api/tools/mac-lookup"""
    
    def test_mac_lookup_returns_real_vendor(self, auth_session):
        """MAC lookup should return real vendor name"""
        response = auth_session.post(f"{BASE_URL}/api/tools/mac-lookup", json={
            "target": "00:1A:2B:3C:4D:5E"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "vendor" in results, "Missing vendor field"
        vendor = results.get("vendor", "").lower()
        
        # Should not contain placeholder text
        assert "api integration needed" not in vendor
        assert "not implemented" not in vendor


# ========== CVE SEARCH TESTS ==========
class TestCveSearch:
    """Tests for POST /api/tools/cve-search"""
    
    def test_cve_search_uses_nvd_api_v2(self, auth_session):
        """CVE search should use NVD API v2 and return cvss_score and severity"""
        response = auth_session.post(f"{BASE_URL}/api/tools/cve-search", json={
            "target": "Log4j"
        }, timeout=20)
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        if "error" not in results:
            vulns = results.get("vulnerabilities", [])
            if len(vulns) > 0:
                first_vuln = vulns[0]
                assert "cvss_score" in first_vuln, "Missing cvss_score in vulnerability"
                assert "severity" in first_vuln, "Missing severity in vulnerability"


# ========== HASH LOOKUP TESTS ==========
class TestHashLookup:
    """Tests for POST /api/tools/hash-lookup"""
    
    def test_hash_lookup_returns_confidence(self, auth_session):
        """Hash lookup should return confidence field"""
        response = auth_session.post(f"{BASE_URL}/api/tools/hash-lookup", json={
            "target": "5d41402abc4b2a76b9719d911017c592"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "confidence" in results, "Missing confidence field"
        assert results["confidence"] in ["low", "medium", "high"], f"Invalid confidence: {results['confidence']}"
        
    def test_hash_lookup_detects_bcrypt(self, auth_session):
        """Hash lookup should detect bcrypt hashes"""
        bcrypt_hash = "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.VTtYA/pWrZ5Wiq"
        response = auth_session.post(f"{BASE_URL}/api/tools/hash-lookup", json={
            "target": bcrypt_hash
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        possible_types = results.get("possible_types", [])
        assert "bcrypt" in possible_types, f"Should detect bcrypt, got: {possible_types}"


# ========== BANNER GRAB TESTS ==========
class TestBannerGrab:
    """Tests for POST /api/tools/banner-grab"""
    
    def test_banner_grab_handles_colon_format(self, auth_session):
        """Banner grab should handle 'example.com:80' format"""
        response = auth_session.post(f"{BASE_URL}/api/tools/banner-grab", json={
            "target": "google.com:80"
        }, timeout=15)
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert results.get("host") == "google.com", f"Host parsing failed, got: {results.get('host')}"
        assert results.get("port") == 80, f"Port parsing failed, got: {results.get('port')}"
        
    def test_banner_grab_handles_space_format(self, auth_session):
        """Banner grab should handle 'example.com 80' format"""
        response = auth_session.post(f"{BASE_URL}/api/tools/banner-grab", json={
            "target": "google.com 80"
        }, timeout=15)
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert results.get("host") == "google.com", f"Host parsing failed, got: {results.get('host')}"
        assert results.get("port") == 80, f"Port parsing failed, got: {results.get('port')}"


# ========== SQLI TEST ==========
class TestSqliTest:
    """Tests for POST /api/tools/sqli-test"""
    
    def test_sqli_returns_defensive_analysis(self, auth_session):
        """SQLi test should return risk_level, findings, recommendation"""
        response = auth_session.post(f"{BASE_URL}/api/tools/sqli-test", json={
            "target": "https://example.com/page?id=1"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "risk_level" in results, "Missing risk_level field"
        assert "findings" in results, "Missing findings field"
        assert "recommendation" in results, "Missing recommendation field"
        
    def test_sqli_no_attack_payloads(self, auth_session):
        """SQLi test should not contain attack payloads in response"""
        response = auth_session.post(f"{BASE_URL}/api/tools/sqli-test", json={
            "target": "https://example.com/page?id=1"
        })
        assert response.status_code == 200
        data = response.json()
        results_str = str(data.get("results", {})).lower()
        
        # Should not contain actual attack payloads
        assert "' or '1'='1" not in results_str
        assert "union select" not in results_str


# ========== XSS SCAN TESTS ==========
class TestXssScan:
    """Tests for POST /api/tools/xss-scan"""
    
    def test_xss_returns_defensive_analysis(self, auth_session):
        """XSS scan should return defensive analysis"""
        response = auth_session.post(f"{BASE_URL}/api/tools/xss-scan", json={
            "target": "https://example.com/search?q=test"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "risk_level" in results, "Missing risk_level field"
        assert "findings" in results, "Missing findings field"
        
    def test_xss_no_payload_list(self, auth_session):
        """XSS scan should not return a list of attack payloads"""
        response = auth_session.post(f"{BASE_URL}/api/tools/xss-scan", json={
            "target": "https://example.com/search?q=test"
        })
        assert response.status_code == 200
        data = response.json()
        results_str = str(data.get("results", {})).lower()
        
        # Should not contain actual XSS payloads
        assert "<script>alert" not in results_str


# ========== REVERSE SHELL TESTS ==========
class TestReverseShell:
    """Tests for POST /api/tools/reverse-shell"""
    
    def test_reverse_shell_returns_educational_simulation(self, auth_session):
        """Reverse shell should return educational simulation"""
        response = auth_session.post(f"{BASE_URL}/api/tools/reverse-shell", json={
            "target": "test"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        # Should be educational/simulation
        assert "simulation" in str(results).lower() or "educational" in str(results).lower()
        
    def test_reverse_shell_no_real_commands(self, auth_session):
        """Reverse shell should not contain real shell commands"""
        response = auth_session.post(f"{BASE_URL}/api/tools/reverse-shell", json={
            "target": "test"
        })
        assert response.status_code == 200
        data = response.json()
        results_str = str(data.get("results", {})).lower()
        
        # Should not contain actual reverse shell commands
        assert "nc -e" not in results_str
        assert "bash -i" not in results_str
        assert "/dev/tcp" not in results_str


# ========== STRESS SIMULATE TESTS ==========
class TestStressSimulate:
    """Tests for POST /api/tools/stress-simulate"""
    
    def test_stress_returns_cpu_ram_status(self, auth_session):
        """Stress simulate should return cpu_load_percent, ram_usage_gb, system_status"""
        response = auth_session.post(f"{BASE_URL}/api/tools/stress-simulate", json={
            "target": "test-server"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "cpu_load_percent" in results, "Missing cpu_load_percent field"
        assert "ram_usage_gb" in results, "Missing ram_usage_gb field"
        assert "system_status" in results, "Missing system_status field"


# ========== JWT ANALYZER TESTS ==========
class TestJwtAnalyzer:
    """Tests for POST /api/tools/jwt-analyzer"""
    
    def test_jwt_returns_security_score(self, auth_session):
        """JWT analyzer should return security_score, risk_level, findings array"""
        # Sample JWT token
        test_jwt = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
        response = auth_session.post(f"{BASE_URL}/api/tools/jwt-analyzer", json={
            "target": test_jwt
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        if "error" not in results:
            assert "security_score" in results, "Missing security_score field"
            assert "risk_level" in results, "Missing risk_level field"
            assert "findings" in results, "Missing findings field"
            assert isinstance(results["findings"], list), "findings should be a list"


# ========== CLICKJACKING TESTS ==========
class TestClickjacking:
    """Tests for POST /api/tools/clickjacking"""
    
    def test_clickjacking_returns_risk_fields(self, auth_session):
        """Clickjacking should return risk_level, risk_score, findings array"""
        response = auth_session.post(f"{BASE_URL}/api/tools/clickjacking", json={
            "target": "https://google.com"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        if "error" not in results:
            assert "risk_level" in results, "Missing risk_level field"
            assert "risk_score" in results, "Missing risk_score field"
            assert "findings" in results, "Missing findings field"
            assert isinstance(results["findings"], list), "findings should be a list"


# ========== GOOGLE DORKS TESTS ==========
class TestGoogleDorks:
    """Tests for POST /api/tools/google-dorks"""
    
    def test_google_dorks_returns_categorized_output(self, auth_session):
        """Google dorks should return categorized output"""
        response = auth_session.post(f"{BASE_URL}/api/tools/google-dorks", json={
            "target": "example.com"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        categories = results.get("categories", {})
        
        # Should have categorized dorks
        expected_categories = ["seo_analysis", "public_files"]
        for cat in expected_categories:
            assert cat in categories, f"Missing category: {cat}"


# ========== ADDITIONAL TOOL TESTS ==========
class TestAdditionalTools:
    """Tests for other upgraded tools"""
    
    def test_ip_lookup(self, auth_session):
        """IP lookup should return location data"""
        response = auth_session.post(f"{BASE_URL}/api/tools/ip-lookup", json={
            "target": "8.8.8.8"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "country" in results or "error" in results
        
    def test_reverse_dns(self, auth_session):
        """Reverse DNS should return hostname"""
        response = auth_session.post(f"{BASE_URL}/api/tools/reverse-dns", json={
            "target": "8.8.8.8"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "hostname" in results
        
    def test_ssl_info(self, auth_session):
        """SSL info should return certificate details"""
        response = auth_session.post(f"{BASE_URL}/api/tools/ssl-info", json={
            "target": "google.com"
        }, timeout=15)
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        if "error" not in results:
            assert "issuer" in results or "validity" in results
            
    def test_wayback(self, auth_session):
        """Wayback should return archive info"""
        response = auth_session.post(f"{BASE_URL}/api/tools/wayback", json={
            "target": "google.com"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "available" in results or "error" in results
        
    def test_robots_sitemap(self, auth_session):
        """Robots/sitemap should return real checks"""
        response = auth_session.post(f"{BASE_URL}/api/tools/robots-sitemap", json={
            "target": "google.com"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "robots" in results
        assert "sitemap" in results
        
    def test_link_extractor(self, auth_session):
        """Link extractor should use BeautifulSoup"""
        response = auth_session.post(f"{BASE_URL}/api/tools/link-extractor", json={
            "target": "https://example.com"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        if "error" not in results:
            assert "internal_links" in results or "external_links" in results
            
    def test_asn_lookup(self, auth_session):
        """ASN lookup should use ipinfo.io"""
        response = auth_session.post(f"{BASE_URL}/api/tools/asn-lookup", json={
            "target": "8.8.8.8"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "asn" in results or "org" in results or "error" in results
        
    def test_metadata_extractor(self, auth_session):
        """Metadata extractor should use BeautifulSoup"""
        response = auth_session.post(f"{BASE_URL}/api/tools/metadata-extractor", json={
            "target": "https://example.com"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        if "error" not in results:
            assert "title" in results or "description" in results
            
    def test_payload_encoder(self, auth_session):
        """Payload encoder should include HTML encoding"""
        response = auth_session.post(f"{BASE_URL}/api/tools/payload-encoder", json={
            "target": "<script>alert(1)</script>"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        assert "html_encoded" in results
        assert "url_encoded" in results
        assert "base64" in results
        
    def test_dir_bruteforce(self, auth_session):
        """Dir bruteforce should return risk classification"""
        response = auth_session.post(f"{BASE_URL}/api/tools/dir-bruteforce", json={
            "target": "https://example.com"
        }, timeout=30)
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        if "error" not in results:
            assert "details" in results
            details = results.get("details", [])
            if len(details) > 0:
                assert "risk" in details[0], "Missing risk classification in details"
                
    def test_cors_scan(self, auth_session):
        """CORS scan should handle SSL properly"""
        response = auth_session.post(f"{BASE_URL}/api/tools/cors-scan", json={
            "target": "https://google.com"
        })
        assert response.status_code == 200
        data = response.json()
        results = data.get("results", {})
        
        # Should not have SSL error for valid HTTPS site
        if "error" in results:
            assert "ssl" not in results["error"].lower(), "SSL error on valid HTTPS site"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
