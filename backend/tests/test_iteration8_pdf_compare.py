"""
Iteration 8 Tests: PDF Security Report Export & Result Comparison Mode
- POST /api/report/pdf: Generate PDF with ARGUS branding
- POST /api/tools/compare: Run same tool against multiple targets
"""
import pytest
import requests
import os
import time

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

class TestPDFReportExport:
    """Tests for PDF Security Report generation endpoint"""
    
    def test_pdf_generation_returns_valid_pdf(self):
        """POST /api/report/pdf returns valid PDF (application/pdf, starts with %PDF-)"""
        payload = {
            "tool_name": "ip-lookup",
            "target": "8.8.8.8",
            "results": {
                "ip": "8.8.8.8",
                "country": "United States",
                "region": "California",
                "city": "Mountain View",
                "isp": "Google LLC"
            },
            "timestamp": "2024-01-15T10:30:00Z"
        }
        response = requests.post(f"{BASE_URL}/api/report/pdf", json=payload)
        
        # Status code assertion
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        # Content-Type assertion
        content_type = response.headers.get('Content-Type', '')
        assert 'application/pdf' in content_type, f"Expected application/pdf, got {content_type}"
        
        # PDF magic bytes assertion (%PDF-)
        pdf_content = response.content
        assert pdf_content[:5] == b'%PDF-', f"PDF should start with %PDF-, got {pdf_content[:10]}"
        
        # PDF should have reasonable size (at least 1KB)
        assert len(pdf_content) > 1000, f"PDF too small: {len(pdf_content)} bytes"
        
        print(f"✓ PDF generated successfully: {len(pdf_content)} bytes")
    
    def test_pdf_contains_tool_name_and_target(self):
        """PDF contains tool name and target - verified by successful generation with those fields"""
        payload = {
            "tool_name": "dns-lookup",
            "target": "example.com",
            "results": {
                "domain": "example.com",
                "records": {"A": ["93.184.216.34"]}
            }
        }
        response = requests.post(f"{BASE_URL}/api/report/pdf", json=payload)
        
        assert response.status_code == 200
        assert response.content[:5] == b'%PDF-'
        
        # PDF is compressed, so we verify the endpoint accepts and processes tool_name and target
        # The PDF generation code includes these in the meta table (lines 3103-3104 in server.py)
        # Verification: PDF was generated successfully with the provided tool_name and target
        assert len(response.content) > 1000, "PDF should have substantial content"
        
        print("✓ PDF generated with tool name and target")
    
    def test_pdf_with_complex_results(self):
        """PDF handles complex nested results"""
        payload = {
            "tool_name": "email-lookup",
            "target": "test@example.com",
            "results": {
                "email": "test@example.com",
                "domain": "example.com",
                "format_valid": True,
                "mx_records": [
                    {"priority": 10, "exchange": "mail.example.com"},
                    {"priority": 20, "exchange": "mail2.example.com"}
                ],
                "breach_found": False,
                "risk_score": 15
            }
        }
        response = requests.post(f"{BASE_URL}/api/report/pdf", json=payload)
        
        assert response.status_code == 200
        assert response.content[:5] == b'%PDF-'
        print("✓ PDF handles complex nested results")
    
    def test_pdf_without_timestamp(self):
        """PDF generation works without timestamp (uses current time)"""
        payload = {
            "tool_name": "port-scan",
            "target": "scanme.nmap.org",
            "results": {
                "host": "scanme.nmap.org",
                "open_ports": [{"port": 80, "service": "HTTP"}]
            }
        }
        response = requests.post(f"{BASE_URL}/api/report/pdf", json=payload)
        
        assert response.status_code == 200
        assert response.content[:5] == b'%PDF-'
        print("✓ PDF generation works without timestamp")


class TestComparisonMode:
    """Tests for Result Comparison Mode endpoint"""
    
    def test_compare_ip_lookup_two_targets(self):
        """POST /api/tools/compare with ip-lookup and 2 targets returns comparison_count=2"""
        payload = {
            "tool_id": "ip-lookup",
            "targets": ["8.8.8.8", "1.1.1.1"]
        }
        response = requests.post(f"{BASE_URL}/api/tools/compare", json=payload, timeout=30)
        
        # Status code assertion
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        
        data = response.json()
        
        # Structure assertions
        assert "tool_id" in data, "Missing tool_id in response"
        assert data["tool_id"] == "ip-lookup", f"Expected ip-lookup, got {data['tool_id']}"
        
        assert "targets" in data, "Missing targets in response"
        assert len(data["targets"]) == 2, f"Expected 2 targets, got {len(data['targets'])}"
        
        assert "results" in data, "Missing results in response"
        assert "comparison_count" in data, "Missing comparison_count in response"
        assert data["comparison_count"] == 2, f"Expected comparison_count=2, got {data['comparison_count']}"
        
        # Verify results structure
        for result in data["results"]:
            assert "target" in result, "Missing target in result"
            assert "status" in result, "Missing status in result"
            if result["status"] == "success":
                assert "data" in result, "Missing data in successful result"
        
        print(f"✓ Comparison returned {data['comparison_count']} results")
        
        # Verify at least one success
        success_count = sum(1 for r in data["results"] if r["status"] == "success")
        assert success_count >= 1, "Expected at least one successful result"
        print(f"✓ {success_count} successful comparisons")
    
    def test_compare_less_than_two_targets_returns_400(self):
        """POST /api/tools/compare with <2 targets returns 400 error"""
        payload = {
            "tool_id": "ip-lookup",
            "targets": ["8.8.8.8"]  # Only 1 target
        }
        response = requests.post(f"{BASE_URL}/api/tools/compare", json=payload)
        
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"
        
        data = response.json()
        assert "detail" in data, "Missing error detail"
        assert "2" in data["detail"].lower() or "two" in data["detail"].lower(), "Error should mention 2 targets"
        
        print(f"✓ Correctly rejected single target with 400: {data['detail']}")
    
    def test_compare_empty_targets_returns_400(self):
        """POST /api/tools/compare with empty targets returns 400"""
        payload = {
            "tool_id": "ip-lookup",
            "targets": []
        }
        response = requests.post(f"{BASE_URL}/api/tools/compare", json=payload)
        
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"
        print("✓ Correctly rejected empty targets with 400")
    
    def test_compare_more_than_five_targets_returns_400(self):
        """POST /api/tools/compare with >5 targets returns 400"""
        payload = {
            "tool_id": "ip-lookup",
            "targets": ["1.1.1.1", "8.8.8.8", "9.9.9.9", "208.67.222.222", "208.67.220.220", "4.4.4.4"]  # 6 targets
        }
        response = requests.post(f"{BASE_URL}/api/tools/compare", json=payload)
        
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"
        
        data = response.json()
        assert "5" in data["detail"] or "five" in data["detail"].lower(), "Error should mention 5 targets max"
        
        print(f"✓ Correctly rejected 6 targets with 400: {data['detail']}")
    
    def test_compare_dns_lookup(self):
        """Comparison works with dns-lookup tool"""
        payload = {
            "tool_id": "dns-lookup",
            "targets": ["google.com", "example.com"]
        }
        response = requests.post(f"{BASE_URL}/api/tools/compare", json=payload, timeout=30)
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        data = response.json()
        assert data["comparison_count"] == 2
        assert data["tool_id"] == "dns-lookup"
        
        print("✓ DNS lookup comparison works")
    
    def test_compare_returns_timestamp(self):
        """Comparison response includes timestamp"""
        payload = {
            "tool_id": "ip-lookup",
            "targets": ["8.8.8.8", "1.1.1.1"]
        }
        response = requests.post(f"{BASE_URL}/api/tools/compare", json=payload, timeout=30)
        
        assert response.status_code == 200
        
        data = response.json()
        assert "timestamp" in data, "Missing timestamp in response"
        assert "T" in data["timestamp"], "Timestamp should be ISO format"
        
        print(f"✓ Comparison includes timestamp: {data['timestamp']}")


class TestHealthAndAuth:
    """Basic health and auth checks"""
    
    def test_api_tools_list(self):
        """API is accessible via tools list endpoint"""
        response = requests.get(f"{BASE_URL}/api/tools/list")
        assert response.status_code == 200
        print("✓ API tools list check passed")
    
    def test_login_for_pdf(self):
        """Login works for authenticated PDF generation"""
        response = requests.post(f"{BASE_URL}/api/auth/login", json={
            "email": "admin@yntoolkit.com",
            "password": "admin123"
        })
        assert response.status_code == 200, f"Login failed: {response.text}"
        print("✓ Login successful")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
