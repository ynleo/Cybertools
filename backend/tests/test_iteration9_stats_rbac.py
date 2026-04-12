"""
Iteration 9 Tests: Stats Persistence & RBAC Enforcement
Tests:
- /api/stats/me - Per-user stats from MongoDB
- /api/stats/track-scan - Increment scans and tools_used
- /api/stats/lab-progress - Get completed labs
- /api/stats/lab-toggle - Toggle lab completion
- RBAC: Admin routes require admin role (403 for non-admin)
"""

import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

# Test credentials
ADMIN_EMAIL = "admin@yntoolkit.com"
ADMIN_PASSWORD = "admin123"
TEST_USER_EMAIL = "testuser@example.com"
TEST_USER_PASSWORD = "TestPass123!"


class TestAuthSetup:
    """Setup: Login and get session cookies"""
    
    @pytest.fixture(scope="class")
    def admin_session(self):
        """Login as admin and return session with cookies"""
        session = requests.Session()
        response = session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD
        })
        assert response.status_code == 200, f"Admin login failed: {response.text}"
        data = response.json()
        assert data.get("role") == "admin", "Admin user should have admin role"
        return session
    
    @pytest.fixture(scope="class")
    def regular_user_session(self):
        """Login or register as regular user and return session"""
        session = requests.Session()
        # Try login first
        response = session.post(f"{BASE_URL}/api/auth/login", json={
            "email": TEST_USER_EMAIL,
            "password": TEST_USER_PASSWORD
        })
        if response.status_code == 401:
            # Register new user
            response = session.post(f"{BASE_URL}/api/auth/register", json={
                "email": TEST_USER_EMAIL,
                "password": TEST_USER_PASSWORD,
                "name": "Test User"
            })
            assert response.status_code == 200, f"User registration failed: {response.text}"
        else:
            assert response.status_code == 200, f"User login failed: {response.text}"
        data = response.json()
        assert data.get("role") == "user", "Regular user should have user role"
        return session


class TestStatsMe(TestAuthSetup):
    """Test GET /api/stats/me - Per-user persistent stats"""
    
    def test_stats_me_returns_user_stats(self, admin_session):
        """GET /api/stats/me should return user stats from MongoDB"""
        response = admin_session.get(f"{BASE_URL}/api/stats/me")
        assert response.status_code == 200, f"Failed: {response.text}"
        data = response.json()
        
        # Verify response structure
        assert "tools_used" in data, "Response should have tools_used count"
        assert "tools_used_list" in data, "Response should have tools_used_list array"
        assert "total_scans" in data, "Response should have total_scans"
        assert "labs_completed" in data, "Response should have labs_completed"
        assert "hours_logged" in data, "Response should have hours_logged"
        
        # Verify types
        assert isinstance(data["tools_used"], int), "tools_used should be int"
        assert isinstance(data["tools_used_list"], list), "tools_used_list should be list"
        assert isinstance(data["total_scans"], int), "total_scans should be int"
        assert isinstance(data["labs_completed"], list), "labs_completed should be list"
        print(f"✓ Stats/me returned: tools_used={data['tools_used']}, total_scans={data['total_scans']}, labs_completed={len(data['labs_completed'])}")
    
    def test_stats_me_requires_auth(self):
        """GET /api/stats/me should require authentication"""
        response = requests.get(f"{BASE_URL}/api/stats/me")
        assert response.status_code == 401, "Should return 401 without auth"
        print("✓ Stats/me correctly requires authentication")


class TestTrackScan(TestAuthSetup):
    """Test POST /api/stats/track-scan - Track tool usage"""
    
    def test_track_scan_increments_stats(self, admin_session):
        """POST /api/stats/track-scan should increment total_scans and add to tools_used"""
        # Get initial stats
        initial = admin_session.get(f"{BASE_URL}/api/stats/me").json()
        initial_scans = initial["total_scans"]
        
        # Track a scan
        response = admin_session.post(f"{BASE_URL}/api/stats/track-scan", json={
            "tool_id": "TEST_ip-lookup"
        })
        assert response.status_code == 200, f"Failed: {response.text}"
        data = response.json()
        
        # Verify increment
        assert data["total_scans"] == initial_scans + 1, "total_scans should increment by 1"
        print(f"✓ Track-scan incremented: {initial_scans} -> {data['total_scans']}")
    
    def test_track_scan_adds_to_tools_used_set(self, admin_session):
        """POST /api/stats/track-scan should add tool_id to tools_used set (no duplicates)"""
        unique_tool = "TEST_unique_tool_xyz"
        
        # Track first time
        response1 = admin_session.post(f"{BASE_URL}/api/stats/track-scan", json={
            "tool_id": unique_tool
        })
        assert response1.status_code == 200
        
        # Get stats to check tools_used_list
        stats = admin_session.get(f"{BASE_URL}/api/stats/me").json()
        assert unique_tool in stats["tools_used_list"], "Tool should be in tools_used_list"
        
        # Track same tool again - should not duplicate
        initial_count = stats["tools_used"]
        response2 = admin_session.post(f"{BASE_URL}/api/stats/track-scan", json={
            "tool_id": unique_tool
        })
        assert response2.status_code == 200
        
        stats2 = admin_session.get(f"{BASE_URL}/api/stats/me").json()
        # tools_used count should stay same (set behavior)
        assert stats2["tools_used"] == initial_count, "tools_used count should not increase for duplicate tool"
        print(f"✓ Track-scan uses set behavior (no duplicates)")
    
    def test_track_scan_requires_tool_id(self, admin_session):
        """POST /api/stats/track-scan should require tool_id"""
        response = admin_session.post(f"{BASE_URL}/api/stats/track-scan", json={})
        assert response.status_code == 400, "Should return 400 without tool_id"
        print("✓ Track-scan correctly requires tool_id")


class TestLabProgress(TestAuthSetup):
    """Test GET /api/stats/lab-progress - Get lab completion progress"""
    
    def test_lab_progress_returns_completed_labs(self, admin_session):
        """GET /api/stats/lab-progress should return completed_labs array"""
        response = admin_session.get(f"{BASE_URL}/api/stats/lab-progress")
        assert response.status_code == 200, f"Failed: {response.text}"
        data = response.json()
        
        assert "completed_labs" in data, "Response should have completed_labs"
        assert "hours_logged" in data, "Response should have hours_logged"
        assert isinstance(data["completed_labs"], list), "completed_labs should be list"
        print(f"✓ Lab-progress returned: {len(data['completed_labs'])} completed labs, {data['hours_logged']} hours")


class TestLabToggle(TestAuthSetup):
    """Test POST /api/stats/lab-toggle - Toggle lab completion"""
    
    def test_lab_toggle_marks_complete(self, admin_session):
        """POST /api/stats/lab-toggle with completed=true should add lab to completed_labs"""
        test_lab = "TEST_lab_p99"
        
        # Mark complete
        response = admin_session.post(f"{BASE_URL}/api/stats/lab-toggle", json={
            "lab_id": test_lab,
            "completed": True,
            "hours": 10
        })
        assert response.status_code == 200, f"Failed: {response.text}"
        data = response.json()
        
        assert test_lab in data["completed_labs"], "Lab should be in completed_labs"
        print(f"✓ Lab-toggle marked {test_lab} as complete")
    
    def test_lab_toggle_marks_incomplete(self, admin_session):
        """POST /api/stats/lab-toggle with completed=false should remove lab from completed_labs"""
        test_lab = "TEST_lab_p99"
        
        # First ensure it's complete
        admin_session.post(f"{BASE_URL}/api/stats/lab-toggle", json={
            "lab_id": test_lab,
            "completed": True
        })
        
        # Now mark incomplete
        response = admin_session.post(f"{BASE_URL}/api/stats/lab-toggle", json={
            "lab_id": test_lab,
            "completed": False
        })
        assert response.status_code == 200, f"Failed: {response.text}"
        data = response.json()
        
        assert test_lab not in data["completed_labs"], "Lab should be removed from completed_labs"
        print(f"✓ Lab-toggle marked {test_lab} as incomplete")
    
    def test_lab_toggle_requires_lab_id(self, admin_session):
        """POST /api/stats/lab-toggle should require lab_id"""
        response = admin_session.post(f"{BASE_URL}/api/stats/lab-toggle", json={
            "completed": True
        })
        assert response.status_code == 400, "Should return 400 without lab_id"
        print("✓ Lab-toggle correctly requires lab_id")


class TestRBACAdminRoutes(TestAuthSetup):
    """Test RBAC: Admin routes should return 403 for non-admin users"""
    
    def test_admin_tool_config_requires_admin(self, regular_user_session):
        """GET /api/admin/tool-config should return 403 for non-admin"""
        response = regular_user_session.get(f"{BASE_URL}/api/admin/tool-config")
        assert response.status_code == 403, f"Expected 403, got {response.status_code}: {response.text}"
        print("✓ RBAC: /api/admin/tool-config returns 403 for non-admin")
    
    def test_admin_tool_config_allows_admin(self, admin_session):
        """GET /api/admin/tool-config should return 200 for admin"""
        response = admin_session.get(f"{BASE_URL}/api/admin/tool-config")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        print("✓ RBAC: /api/admin/tool-config returns 200 for admin")
    
    def test_admin_stats_requires_admin(self, regular_user_session):
        """GET /api/admin/stats should return 403 for non-admin"""
        response = regular_user_session.get(f"{BASE_URL}/api/admin/stats")
        assert response.status_code == 403, f"Expected 403, got {response.status_code}: {response.text}"
        print("✓ RBAC: /api/admin/stats returns 403 for non-admin")
    
    def test_admin_stats_allows_admin(self, admin_session):
        """GET /api/admin/stats should return 200 for admin"""
        response = admin_session.get(f"{BASE_URL}/api/admin/stats")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        assert "total_users" in data, "Admin stats should have total_users"
        assert "total_scans" in data, "Admin stats should have total_scans"
        print(f"✓ RBAC: /api/admin/stats returns 200 for admin (users={data['total_users']}, scans={data['total_scans']})")
    
    def test_admin_users_requires_admin(self, regular_user_session):
        """GET /api/admin/users should return 403 for non-admin"""
        response = regular_user_session.get(f"{BASE_URL}/api/admin/users")
        assert response.status_code == 403, f"Expected 403, got {response.status_code}: {response.text}"
        print("✓ RBAC: /api/admin/users returns 403 for non-admin")
    
    def test_admin_logs_requires_admin(self, regular_user_session):
        """GET /api/admin/logs should return 403 for non-admin"""
        response = regular_user_session.get(f"{BASE_URL}/api/admin/logs")
        assert response.status_code == 403, f"Expected 403, got {response.status_code}: {response.text}"
        print("✓ RBAC: /api/admin/logs returns 403 for non-admin")


class TestCleanup:
    """Cleanup test data"""
    
    def test_cleanup_test_data(self):
        """Cleanup TEST_ prefixed data (informational only)"""
        print("✓ Test data with TEST_ prefix should be cleaned up in production")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
