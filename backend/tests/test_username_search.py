"""
Backend tests for username-search OSINT tool
Tests the username lookup functionality with proper HTTP status handling:
- 200 = found (high confidence)
- 301/302 = follow redirect and check
- 403 = may exist (low confidence)
- 404 = not found (high confidence)
- Soft 404 detection (200 with 'user not found' text)
"""
import pytest
import requests
import os
import time

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

class TestUsernameSearch:
    """Username search OSINT tool tests"""
    
    def test_username_search_returns_correct_structure(self):
        """Test that username-search returns correct response structure"""
        response = requests.post(
            f"{BASE_URL}/api/tools/username-search",
            json={"target": "torvalds", "options": {}},
            timeout=60
        )
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        data = response.json()
        
        # Check top-level structure
        assert "tool_name" in data, "Missing tool_name"
        assert "target" in data, "Missing target"
        assert "status" in data, "Missing status"
        assert "results" in data, "Missing results"
        assert "timestamp" in data, "Missing timestamp"
        
        assert data["tool_name"] == "username-search"
        assert data["target"] == "torvalds"
        assert data["status"] == "completed"
        
        # Check results structure
        results = data["results"]
        assert "username" in results, "Missing username in results"
        assert "total_platforms" in results, "Missing total_platforms"
        assert "found_count" in results, "Missing found_count"
        assert "not_found_count" in results, "Missing not_found_count"
        assert "platforms" in results, "Missing platforms array"
        
        print(f"✓ Response structure is correct")
        print(f"  - Username: {results['username']}")
        print(f"  - Total platforms: {results['total_platforms']}")
        print(f"  - Found: {results['found_count']}")
        print(f"  - Not found: {results['not_found_count']}")
    
    def test_platform_entry_structure(self):
        """Test that each platform entry has required fields"""
        response = requests.post(
            f"{BASE_URL}/api/tools/username-search",
            json={"target": "torvalds", "options": {}},
            timeout=60
        )
        
        assert response.status_code == 200
        data = response.json()
        platforms = data["results"]["platforms"]
        
        assert len(platforms) > 0, "No platforms returned"
        
        required_fields = ["platform", "url", "found", "confidence", "status", "final_url", "reason"]
        
        for entry in platforms:
            for field in required_fields:
                assert field in entry, f"Missing field '{field}' in platform entry for {entry.get('platform', 'unknown')}"
            
            # Validate confidence is between 0.0 and 1.0
            assert 0.0 <= entry["confidence"] <= 1.0, f"Confidence {entry['confidence']} out of range for {entry['platform']}"
            
            # Validate found is boolean
            assert isinstance(entry["found"], bool), f"found should be boolean for {entry['platform']}"
            
            # Validate reason is non-empty string
            assert isinstance(entry["reason"], str) and len(entry["reason"]) > 0, f"reason should be non-empty string for {entry['platform']}"
            
            print(f"✓ {entry['platform']}: found={entry['found']}, confidence={entry['confidence']}, status={entry['status']}")
    
    def test_200_status_returns_found_high_confidence(self):
        """Test that HTTP 200 returns found=true with confidence=1.0 (unless soft 404)"""
        # Using 'torvalds' which should exist on GitHub
        response = requests.post(
            f"{BASE_URL}/api/tools/username-search",
            json={"target": "torvalds", "options": {}},
            timeout=60
        )
        
        assert response.status_code == 200
        data = response.json()
        platforms = data["results"]["platforms"]
        
        # Find GitHub entry
        github_entry = next((p for p in platforms if p["platform"] == "GitHub"), None)
        
        if github_entry and github_entry["status"] == 200:
            # If status is 200 and no soft 404, should be found with high confidence
            if "not found" not in github_entry["reason"].lower():
                assert github_entry["found"] == True, f"GitHub with 200 should be found=true"
                assert github_entry["confidence"] == 1.0, f"GitHub with 200 should have confidence=1.0, got {github_entry['confidence']}"
                print(f"✓ HTTP 200 correctly returns found=true, confidence=1.0 for GitHub")
            else:
                print(f"⚠ GitHub returned 200 but detected as soft 404")
        else:
            print(f"⚠ GitHub status was {github_entry['status'] if github_entry else 'not found'}, skipping 200 test")
    
    def test_404_status_returns_not_found_high_confidence(self):
        """Test that HTTP 404 returns found=false with confidence=1.0"""
        # Using a random username that likely doesn't exist
        response = requests.post(
            f"{BASE_URL}/api/tools/username-search",
            json={"target": "xyznonexistent12345abc", "options": {}},
            timeout=60
        )
        
        assert response.status_code == 200
        data = response.json()
        platforms = data["results"]["platforms"]
        
        # Find any entry with 404 status
        not_found_entries = [p for p in platforms if p["status"] == 404]
        
        if not_found_entries:
            for entry in not_found_entries:
                assert entry["found"] == False, f"{entry['platform']} with 404 should be found=false"
                assert entry["confidence"] == 1.0, f"{entry['platform']} with 404 should have confidence=1.0, got {entry['confidence']}"
                print(f"✓ HTTP 404 correctly returns found=false, confidence=1.0 for {entry['platform']}")
        else:
            print("⚠ No 404 responses found in test, platforms may be blocking or timing out")
    
    def test_403_status_returns_may_exist_low_confidence(self):
        """Test that HTTP 403 returns found=true with low confidence (0.4)"""
        response = requests.post(
            f"{BASE_URL}/api/tools/username-search",
            json={"target": "torvalds", "options": {}},
            timeout=60
        )
        
        assert response.status_code == 200
        data = response.json()
        platforms = data["results"]["platforms"]
        
        # Find any entry with 403 status
        forbidden_entries = [p for p in platforms if p["status"] == 403]
        
        if forbidden_entries:
            for entry in forbidden_entries:
                # 403 should NOT be marked as "not found" - it should be found=true with low confidence
                assert entry["found"] == True, f"{entry['platform']} with 403 should be found=true (may exist), got found={entry['found']}"
                assert entry["confidence"] == 0.4, f"{entry['platform']} with 403 should have confidence=0.4, got {entry['confidence']}"
                assert "403" in entry["reason"], f"Reason should mention 403 for {entry['platform']}"
                print(f"✓ HTTP 403 correctly returns found=true, confidence=0.4 for {entry['platform']}")
        else:
            print("⚠ No 403 responses found in test - this is expected if platforms aren't rate limiting")
    
    def test_redirect_handling(self):
        """Test that 301/302 redirects are followed and classified correctly"""
        response = requests.post(
            f"{BASE_URL}/api/tools/username-search",
            json={"target": "torvalds", "options": {}},
            timeout=60
        )
        
        assert response.status_code == 200
        data = response.json()
        platforms = data["results"]["platforms"]
        
        # Find any entry with redirect status
        redirect_entries = [p for p in platforms if p["status"] in (301, 302, 303, 307, 308)]
        
        if redirect_entries:
            for entry in redirect_entries:
                # Check that final_url is populated
                assert entry["final_url"], f"final_url should be set for redirect on {entry['platform']}"
                # Check that reason mentions redirect
                assert "redirect" in entry["reason"].lower() or str(entry["status"]) in entry["reason"], \
                    f"Reason should mention redirect for {entry['platform']}"
                print(f"✓ Redirect ({entry['status']}) handled for {entry['platform']}: final_url={entry['final_url']}")
        else:
            print("⚠ No redirect responses found in test")
    
    def test_soft_404_detection(self):
        """Test that HTTP 200 with 'user not found' text returns found=false"""
        # This tests the soft 404 detection logic
        response = requests.post(
            f"{BASE_URL}/api/tools/username-search",
            json={"target": "xyznonexistent12345abc", "options": {}},
            timeout=60
        )
        
        assert response.status_code == 200
        data = response.json()
        platforms = data["results"]["platforms"]
        
        # Look for any soft 404 detections
        soft_404_entries = [p for p in platforms if p["status"] == 200 and p["found"] == False]
        
        if soft_404_entries:
            for entry in soft_404_entries:
                assert "soft 404" in entry["reason"].lower() or "not found" in entry["reason"].lower(), \
                    f"Soft 404 reason should mention detection for {entry['platform']}"
                print(f"✓ Soft 404 detected for {entry['platform']}: {entry['reason']}")
        else:
            print("⚠ No soft 404 detections found - platforms may return proper 404s")
    
    def test_summary_stats_accuracy(self):
        """Test that summary statistics match platform results"""
        response = requests.post(
            f"{BASE_URL}/api/tools/username-search",
            json={"target": "torvalds", "options": {}},
            timeout=60
        )
        
        assert response.status_code == 200
        data = response.json()
        results = data["results"]
        platforms = results["platforms"]
        
        # Calculate expected counts
        actual_found = sum(1 for p in platforms if p["found"])
        actual_not_found = len(platforms) - actual_found
        
        assert results["total_platforms"] == len(platforms), \
            f"total_platforms mismatch: {results['total_platforms']} vs {len(platforms)}"
        assert results["found_count"] == actual_found, \
            f"found_count mismatch: {results['found_count']} vs {actual_found}"
        assert results["not_found_count"] == actual_not_found, \
            f"not_found_count mismatch: {results['not_found_count']} vs {actual_not_found}"
        
        print(f"✓ Summary stats are accurate: {results['found_count']} found, {results['not_found_count']} not found")


class TestAuthEndpoints:
    """Basic auth endpoint tests"""
    
    def test_login_success(self):
        """Test login with valid credentials"""
        response = requests.post(
            f"{BASE_URL}/api/auth/login",
            json={"email": "admin@yntoolkit.com", "password": "admin123"},
            timeout=10
        )
        
        assert response.status_code == 200, f"Login failed with status {response.status_code}: {response.text}"
        
        data = response.json()
        assert "id" in data, "Missing id in response"
        assert "email" in data, "Missing email in response"
        assert data["email"] == "admin@yntoolkit.com"
        assert data["role"] == "admin"
        
        print(f"✓ Login successful for admin@yntoolkit.com")
    
    def test_login_invalid_credentials(self):
        """Test login with invalid credentials"""
        response = requests.post(
            f"{BASE_URL}/api/auth/login",
            json={"email": "wrong@example.com", "password": "wrongpass"},
            timeout=10
        )
        
        assert response.status_code == 401, f"Expected 401, got {response.status_code}"
        print(f"✓ Invalid credentials correctly rejected with 401")


class TestToolsList:
    """Test tools list endpoint"""
    
    def test_tools_list_returns_categories(self):
        """Test that tools list returns categorized tools"""
        response = requests.get(f"{BASE_URL}/api/tools/list", timeout=10)
        
        assert response.status_code == 200
        data = response.json()
        
        # Should have categories
        assert len(data) > 0, "No tool categories returned"
        
        # Check for username-search tool
        all_tools = []
        for category, tools in data.items():
            all_tools.extend(tools)
        
        username_tool = next((t for t in all_tools if t["id"] == "username-search"), None)
        assert username_tool is not None, "username-search tool not found in tools list"
        
        print(f"✓ Tools list returned {len(data)} categories with {len(all_tools)} total tools")
        print(f"✓ username-search tool found: {username_tool['name']}")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
