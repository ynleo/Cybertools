"""
Iteration 7 Tests: WebSocket Threat Feed + Admin Tool Config
Tests:
1. WebSocket /api/ws/threat-feed - receives JSON events with correct structure
2. Admin tool-config endpoints - GET/PUT with admin auth
3. Non-admin users get 403 on tool-config endpoints
"""
import pytest
import requests
import os
import json
import asyncio
import websockets

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')
WS_URL = BASE_URL.replace('https://', 'wss://').replace('http://', 'ws://')

# Test credentials
ADMIN_EMAIL = "admin@yntoolkit.com"
ADMIN_PASSWORD = "admin123"
TEST_USER_EMAIL = "testuser_iter7@test.com"
TEST_USER_PASSWORD = "testpass123"


class TestAdminToolConfig:
    """Admin Tool Config endpoint tests"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        """Setup session and login as admin"""
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        
    def _login_admin(self):
        """Login as admin and return session with cookies"""
        response = self.session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD
        })
        assert response.status_code == 200, f"Admin login failed: {response.text}"
        return self.session
    
    def _create_test_user(self):
        """Create a non-admin test user"""
        # Try to register, ignore if already exists
        response = self.session.post(f"{BASE_URL}/api/auth/register", json={
            "email": TEST_USER_EMAIL,
            "password": TEST_USER_PASSWORD,
            "name": "Test User Iter7"
        })
        # Either 200 (created) or 400 (already exists) is fine
        return response.status_code in [200, 400]
    
    def _login_test_user(self):
        """Login as non-admin test user"""
        # First ensure user exists
        self._create_test_user()
        # Create new session for test user
        user_session = requests.Session()
        user_session.headers.update({"Content-Type": "application/json"})
        response = user_session.post(f"{BASE_URL}/api/auth/login", json={
            "email": TEST_USER_EMAIL,
            "password": TEST_USER_PASSWORD
        })
        if response.status_code != 200:
            pytest.skip(f"Test user login failed: {response.text}")
        return user_session
    
    def test_get_tool_config_admin_success(self):
        """GET /api/admin/tool-config returns tool config map for admin"""
        session = self._login_admin()
        response = session.get(f"{BASE_URL}/api/admin/tool-config")
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        # Should return a dict (config map)
        assert isinstance(data, dict), f"Expected dict, got {type(data)}"
        print(f"✓ GET /api/admin/tool-config returned {len(data)} tool configs")
    
    def test_get_tool_config_non_admin_forbidden(self):
        """GET /api/admin/tool-config returns 403 for non-admin users"""
        user_session = self._login_test_user()
        response = user_session.get(f"{BASE_URL}/api/admin/tool-config")
        
        assert response.status_code == 403, f"Expected 403, got {response.status_code}: {response.text}"
        print("✓ Non-admin user correctly gets 403 on GET /api/admin/tool-config")
    
    def test_put_tool_config_admin_enable(self):
        """PUT /api/admin/tool-config/{tool_id} enables a tool"""
        session = self._login_admin()
        tool_id = "ip-lookup"
        
        # Enable the tool
        response = session.put(f"{BASE_URL}/api/admin/tool-config/{tool_id}", json={"enabled": True})
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        assert data.get("tool_id") == tool_id
        assert data.get("enabled") == True
        print(f"✓ PUT /api/admin/tool-config/{tool_id} enabled successfully")
    
    def test_put_tool_config_admin_disable(self):
        """PUT /api/admin/tool-config/{tool_id} disables a tool"""
        session = self._login_admin()
        tool_id = "port-scan"
        
        # Disable the tool
        response = session.put(f"{BASE_URL}/api/admin/tool-config/{tool_id}", json={"enabled": False})
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        assert data.get("tool_id") == tool_id
        assert data.get("enabled") == False
        print(f"✓ PUT /api/admin/tool-config/{tool_id} disabled successfully")
        
        # Re-enable for cleanup
        session.put(f"{BASE_URL}/api/admin/tool-config/{tool_id}", json={"enabled": True})
    
    def test_put_tool_config_non_admin_forbidden(self):
        """PUT /api/admin/tool-config/{tool_id} returns 403 for non-admin users"""
        user_session = self._login_test_user()
        tool_id = "ip-lookup"
        
        response = user_session.put(f"{BASE_URL}/api/admin/tool-config/{tool_id}", json={"enabled": False})
        
        assert response.status_code == 403, f"Expected 403, got {response.status_code}: {response.text}"
        print("✓ Non-admin user correctly gets 403 on PUT /api/admin/tool-config")
    
    def test_get_tool_config_unauthenticated_forbidden(self):
        """GET /api/admin/tool-config returns 401 for unauthenticated users"""
        response = requests.get(f"{BASE_URL}/api/admin/tool-config")
        
        assert response.status_code == 401, f"Expected 401, got {response.status_code}: {response.text}"
        print("✓ Unauthenticated user correctly gets 401 on GET /api/admin/tool-config")
    
    def test_put_tool_config_unauthenticated_forbidden(self):
        """PUT /api/admin/tool-config/{tool_id} returns 401 for unauthenticated users"""
        response = requests.put(f"{BASE_URL}/api/admin/tool-config/ip-lookup", json={"enabled": False})
        
        assert response.status_code == 401, f"Expected 401, got {response.status_code}: {response.text}"
        print("✓ Unauthenticated user correctly gets 401 on PUT /api/admin/tool-config")


class TestWebSocketThreatFeed:
    """WebSocket Threat Feed tests"""
    
    @pytest.mark.asyncio
    async def test_websocket_connects_and_receives_events(self):
        """WebSocket /api/ws/threat-feed connects and receives JSON events"""
        ws_endpoint = f"{WS_URL}/api/ws/threat-feed"
        events_received = []
        
        try:
            async with websockets.connect(ws_endpoint, close_timeout=5) as ws:
                # Wait for 2-3 events (events come every 2-5 seconds)
                for _ in range(3):
                    try:
                        message = await asyncio.wait_for(ws.recv(), timeout=10)
                        event = json.loads(message)
                        events_received.append(event)
                        print(f"  Received event: {event.get('type')} - {event.get('severity')}")
                    except asyncio.TimeoutError:
                        break
        except Exception as e:
            pytest.fail(f"WebSocket connection failed: {e}")
        
        assert len(events_received) >= 1, "Should receive at least 1 event"
        print(f"✓ WebSocket received {len(events_received)} events")
    
    @pytest.mark.asyncio
    async def test_websocket_event_structure(self):
        """WebSocket events have correct JSON structure"""
        ws_endpoint = f"{WS_URL}/api/ws/threat-feed"
        
        try:
            async with websockets.connect(ws_endpoint, close_timeout=5) as ws:
                message = await asyncio.wait_for(ws.recv(), timeout=10)
                event = json.loads(message)
                
                # Verify required fields
                required_fields = ["id", "type", "severity", "region", "source_ip", "risk_score"]
                for field in required_fields:
                    assert field in event, f"Missing required field: {field}"
                
                # Verify severity is valid
                assert event["severity"] in ["CRITICAL", "HIGH", "MEDIUM", "LOW"], f"Invalid severity: {event['severity']}"
                
                # Verify risk_score is a number 0-100
                assert isinstance(event["risk_score"], int), f"risk_score should be int, got {type(event['risk_score'])}"
                assert 0 <= event["risk_score"] <= 100, f"risk_score out of range: {event['risk_score']}"
                
                # Verify source_ip looks like an IP
                assert "." in event["source_ip"], f"source_ip doesn't look like IP: {event['source_ip']}"
                
                print(f"✓ Event structure validated: {event}")
        except Exception as e:
            pytest.fail(f"WebSocket test failed: {e}")
    
    @pytest.mark.asyncio
    async def test_websocket_event_has_all_fields(self):
        """WebSocket events have all expected fields"""
        ws_endpoint = f"{WS_URL}/api/ws/threat-feed"
        
        try:
            async with websockets.connect(ws_endpoint, close_timeout=5) as ws:
                message = await asyncio.wait_for(ws.recv(), timeout=10)
                event = json.loads(message)
                
                # All expected fields from the implementation
                expected_fields = [
                    "id", "type", "category", "severity", "description",
                    "region", "target_sector", "indicators", "source_ip",
                    "timestamp", "risk_score", "system_status"
                ]
                
                for field in expected_fields:
                    assert field in event, f"Missing field: {field}"
                
                # Verify system_status is valid
                assert event["system_status"] in ["SAFE", "WARNING", "CRITICAL"], f"Invalid system_status: {event['system_status']}"
                
                print(f"✓ All {len(expected_fields)} fields present in event")
        except Exception as e:
            pytest.fail(f"WebSocket test failed: {e}")


# Run tests if executed directly
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
