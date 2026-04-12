"""
Iteration 5: Dashboard UX Overhaul Tests
Tests for:
- GET /api/settings - User settings retrieval
- PUT /api/settings - User settings update
- GET /api/notifications - Notifications retrieval
- POST /api/notifications/read - Mark notifications as read
- GET /api/dashboard/overview - Dashboard overview data
"""
import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

class TestDashboardUXEndpoints:
    """Test Dashboard UX overhaul endpoints"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup - login and get auth cookies"""
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        
        # Login with admin credentials
        login_response = self.session.post(
            f"{BASE_URL}/api/auth/login",
            json={"email": "admin@yntoolkit.com", "password": "admin123"}
        )
        assert login_response.status_code == 200, f"Login failed: {login_response.text}"
        self.user = login_response.json()
        print(f"Logged in as: {self.user['email']}")
    
    # ========== GET /api/settings ==========
    def test_get_settings_returns_200(self):
        """GET /api/settings returns 200 with user settings"""
        response = self.session.get(f"{BASE_URL}/api/settings")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        print(f"Settings response: {data}")
        
        # Verify required fields exist
        assert "mode" in data, "Missing 'mode' field"
        assert "safe_simulation" in data, "Missing 'safe_simulation' field"
        assert "enabled_categories" in data, "Missing 'enabled_categories' field"
        
    def test_get_settings_has_correct_structure(self):
        """GET /api/settings returns correct data structure"""
        response = self.session.get(f"{BASE_URL}/api/settings")
        assert response.status_code == 200
        data = response.json()
        
        # Verify mode is valid
        assert data["mode"] in ["beginner", "learning", "lab", "expert"], f"Invalid mode: {data['mode']}"
        
        # Verify safe_simulation is boolean
        assert isinstance(data["safe_simulation"], bool), "safe_simulation should be boolean"
        
        # Verify enabled_categories structure
        assert isinstance(data["enabled_categories"], dict), "enabled_categories should be dict"
        expected_cats = ["osint", "exploitation", "stress", "phishing", "advanced"]
        for cat in expected_cats:
            assert cat in data["enabled_categories"], f"Missing category: {cat}"
    
    # ========== PUT /api/settings ==========
    def test_update_settings_mode(self):
        """PUT /api/settings updates mode correctly"""
        # Update to beginner mode
        response = self.session.put(
            f"{BASE_URL}/api/settings",
            json={"mode": "beginner"}
        )
        assert response.status_code == 200, f"Update failed: {response.text}"
        data = response.json()
        assert "updated" in data, "Missing 'updated' field in response"
        assert "mode" in data["updated"], "mode not in updated list"
        
        # Verify the change persisted
        get_response = self.session.get(f"{BASE_URL}/api/settings")
        assert get_response.status_code == 200
        settings = get_response.json()
        assert settings["mode"] == "beginner", f"Mode not updated: {settings['mode']}"
        
        # Reset to lab mode
        self.session.put(f"{BASE_URL}/api/settings", json={"mode": "lab"})
        print("Mode update test passed - beginner mode set and verified")
    
    def test_update_settings_safe_simulation(self):
        """PUT /api/settings updates safe_simulation toggle"""
        # Get current value
        get_response = self.session.get(f"{BASE_URL}/api/settings")
        original = get_response.json()["safe_simulation"]
        
        # Toggle the value
        new_value = not original
        response = self.session.put(
            f"{BASE_URL}/api/settings",
            json={"safe_simulation": new_value}
        )
        assert response.status_code == 200
        
        # Verify change
        get_response = self.session.get(f"{BASE_URL}/api/settings")
        assert get_response.json()["safe_simulation"] == new_value
        
        # Reset to original
        self.session.put(f"{BASE_URL}/api/settings", json={"safe_simulation": original})
        print(f"Safe simulation toggle test passed - toggled from {original} to {new_value}")
    
    def test_update_settings_enabled_categories(self):
        """PUT /api/settings updates enabled_categories"""
        response = self.session.put(
            f"{BASE_URL}/api/settings",
            json={"enabled_categories": {"osint": True, "exploitation": False, "stress": True, "phishing": True, "advanced": True}}
        )
        assert response.status_code == 200
        
        # Verify change
        get_response = self.session.get(f"{BASE_URL}/api/settings")
        cats = get_response.json()["enabled_categories"]
        assert cats["exploitation"] == False, "exploitation category not disabled"
        
        # Reset
        self.session.put(
            f"{BASE_URL}/api/settings",
            json={"enabled_categories": {"osint": True, "exploitation": True, "stress": True, "phishing": True, "advanced": True}}
        )
        print("Enabled categories update test passed")
    
    # ========== GET /api/notifications ==========
    def test_get_notifications_returns_200(self):
        """GET /api/notifications returns 200 with notifications array"""
        response = self.session.get(f"{BASE_URL}/api/notifications")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        print(f"Notifications response: {data}")
        
        # Verify structure
        assert "notifications" in data, "Missing 'notifications' field"
        assert "unread_count" in data, "Missing 'unread_count' field"
        assert isinstance(data["notifications"], list), "notifications should be a list"
        assert isinstance(data["unread_count"], int), "unread_count should be int"
    
    # ========== POST /api/notifications/read ==========
    def test_mark_notifications_read(self):
        """POST /api/notifications/read marks all as read"""
        response = self.session.post(f"{BASE_URL}/api/notifications/read")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        assert "message" in data, "Missing 'message' field"
        print(f"Mark read response: {data}")
    
    # ========== GET /api/dashboard/overview ==========
    def test_dashboard_overview_returns_200(self):
        """GET /api/dashboard/overview returns 200 with overview data"""
        response = self.session.get(f"{BASE_URL}/api/dashboard/overview")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        print(f"Dashboard overview response: {data}")
        
        # Verify required fields
        assert "total_scans" in data, "Missing 'total_scans' field"
        assert "unique_tools_used" in data, "Missing 'unique_tools_used' field"
        assert "skill_progress" in data, "Missing 'skill_progress' field"
    
    def test_dashboard_overview_has_correct_types(self):
        """GET /api/dashboard/overview returns correct data types"""
        response = self.session.get(f"{BASE_URL}/api/dashboard/overview")
        assert response.status_code == 200
        data = response.json()
        
        # Verify types
        assert isinstance(data["total_scans"], int), "total_scans should be int"
        assert isinstance(data["unique_tools_used"], int), "unique_tools_used should be int"
        assert isinstance(data["skill_progress"], int), "skill_progress should be int"
        assert 0 <= data["skill_progress"] <= 100, f"skill_progress should be 0-100, got {data['skill_progress']}"
        
        # Optional fields
        if "top_tools" in data:
            assert isinstance(data["top_tools"], list), "top_tools should be list"
        if "recent_activity" in data:
            assert isinstance(data["recent_activity"], list), "recent_activity should be list"
    
    # ========== Auth Required Tests ==========
    def test_settings_requires_auth(self):
        """GET /api/settings requires authentication"""
        # Create new session without auth
        no_auth_session = requests.Session()
        response = no_auth_session.get(f"{BASE_URL}/api/settings")
        assert response.status_code == 401, f"Expected 401, got {response.status_code}"
    
    def test_notifications_requires_auth(self):
        """GET /api/notifications requires authentication"""
        no_auth_session = requests.Session()
        response = no_auth_session.get(f"{BASE_URL}/api/notifications")
        assert response.status_code == 401, f"Expected 401, got {response.status_code}"
    
    def test_dashboard_overview_requires_auth(self):
        """GET /api/dashboard/overview requires authentication"""
        no_auth_session = requests.Session()
        response = no_auth_session.get(f"{BASE_URL}/api/dashboard/overview")
        assert response.status_code == 401, f"Expected 401, got {response.status_code}"


class TestModeFiltering:
    """Test mode-based tool filtering logic"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        login_response = self.session.post(
            f"{BASE_URL}/api/auth/login",
            json={"email": "admin@yntoolkit.com", "password": "admin123"}
        )
        assert login_response.status_code == 200
    
    def test_mode_values_accepted(self):
        """All mode values (beginner, learning, lab, expert) are accepted"""
        modes = ["beginner", "learning", "lab", "expert"]
        for mode in modes:
            response = self.session.put(
                f"{BASE_URL}/api/settings",
                json={"mode": mode}
            )
            assert response.status_code == 200, f"Mode '{mode}' not accepted: {response.text}"
            
            # Verify it was saved
            get_response = self.session.get(f"{BASE_URL}/api/settings")
            assert get_response.json()["mode"] == mode, f"Mode '{mode}' not saved"
        
        # Reset to lab
        self.session.put(f"{BASE_URL}/api/settings", json={"mode": "lab"})
        print("All mode values accepted and saved correctly")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
