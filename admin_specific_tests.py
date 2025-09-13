import requests
import sys
import json
from datetime import datetime

class AdminSpecificTester:
    def __init__(self, base_url="https://bingo-tickets-2.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.admin_token = None
        self.tests_run = 0
        self.tests_passed = 0

    def run_test(self, name, method, endpoint, expected_status, data=None, params=None, token=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}
        
        if token:
            headers['Authorization'] = f'Bearer {token}'

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, params=params)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    response_data = response.json()
                    if isinstance(response_data, dict) and len(str(response_data)) < 1000:
                        print(f"   Response: {response_data}")
                    elif isinstance(response_data, list):
                        print(f"   Response: List with {len(response_data)} items")
                    return True, response_data
                except:
                    return True, {}
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"   Error: {error_data}")
                except:
                    print(f"   Error: {response.text}")
                return False, {}

        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            return False, {}

    def login_admin(self):
        """Login as admin"""
        login_data = {
            "email": "admin@bingo.com",
            "password": "admin123"
        }
        
        success, response = self.run_test(
            "Admin Login",
            "POST",
            "auth/login",
            200,
            data=login_data
        )
        
        if success and 'access_token' in response:
            self.admin_token = response['access_token']
            print(f"   ✅ Admin logged in successfully")
            return True
        return False

    def test_admin_available_cards(self):
        """Test getting available cards for admin"""
        if not self.admin_token:
            return False
            
        success, response = self.run_test(
            "Admin Get Available Cards",
            "GET",
            "admin/available-cards?limit=10",
            200,
            token=self.admin_token
        )
        
        if success:
            cards = response.get('cards', [])
            print(f"   Found {len(cards)} available cards for admin")
            return success, cards
        return False, []

    def test_admin_take_cards(self):
        """Test admin taking cards directly"""
        if not self.admin_token:
            return False
        
        # First get available cards
        success, cards = self.test_admin_available_cards()
        if not success or not cards:
            print("❌ No available cards to take")
            return False
        
        # Take first 3 cards
        card_ids = [card['id'] for card in cards[:3]]
        
        take_data = {
            "card_ids": card_ids
        }
        
        success, response = self.run_test(
            "Admin Take Cards",
            "POST",
            "admin/take-cards",
            200,
            data=take_data,
            token=self.admin_token
        )
        
        if success:
            print(f"   ✅ Admin took {response.get('cards_taken', 0)} cards")
            print(f"   Card numbers: {response.get('card_numbers', [])}")
        return success

    def test_admin_my_cards(self):
        """Test getting admin's cards"""
        if not self.admin_token:
            return False
            
        success, response = self.run_test(
            "Admin Get My Cards",
            "GET",
            "admin/my-cards",
            200,
            token=self.admin_token
        )
        
        if success:
            admin_cards = response.get('admin_cards', [])
            print(f"   Admin has {len(admin_cards)} cards")
            if admin_cards:
                print(f"   Sample card: {admin_cards[0].get('card_number', 'N/A')}")
        return success

    def test_game_restart(self):
        """Test game restart functionality"""
        if not self.admin_token:
            return False
            
        success, response = self.run_test(
            "Admin Restart Game",
            "POST",
            "admin/restart-game",
            200,
            token=self.admin_token
        )
        
        if success:
            print(f"   ✅ Game restarted successfully")
            print(f"   Old game ID: {response.get('old_game_id', 'N/A')}")
            print(f"   New game ID: {response.get('new_game_id', 'N/A')}")
            print(f"   New game name: {response.get('new_game_name', 'N/A')}")
            print(f"   Cards generated: {response.get('cards_generated', 0)}")
            print(f"   Numbers drawn: {response.get('numbers_drawn', 0)}")
        return success

    def test_duplicate_number_entry(self):
        """Test entering duplicate numbers"""
        if not self.admin_token:
            return False
        
        # Get current game ID
        success, dashboard_data = self.run_test(
            "Get Dashboard for Game ID",
            "GET",
            "admin/dashboard",
            200,
            token=self.admin_token
        )
        
        if not success:
            return False
            
        game_id = dashboard_data.get('current_game', {}).get('id')
        drawn_numbers = dashboard_data.get('current_game', {}).get('drawn_numbers', [])
        
        if not drawn_numbers:
            # Draw a number first
            manual_data = {"game_id": game_id, "number": 25}
            self.run_test("Draw Initial Number", "POST", "admin/manual-draw", 200, data=manual_data, token=self.admin_token)
            test_number = 25
        else:
            test_number = drawn_numbers[0]
        
        # Try to draw the same number again
        duplicate_data = {
            "game_id": game_id,
            "number": test_number
        }
        
        success, response = self.run_test(
            "Admin Manual Draw - Duplicate Number",
            "POST",
            "admin/manual-draw",
            400,  # Should fail with 400
            data=duplicate_data,
            token=self.admin_token
        )
        
        if success:
            print(f"   ✅ Correctly rejected duplicate number {test_number}")
        return success

    def test_live_status_endpoint(self):
        """Test the live status endpoint for clients"""
        if not self.admin_token:
            return False
            
        success, response = self.run_test(
            "Game Live Status",
            "GET",
            "game/live-status",
            200,
            token=self.admin_token
        )
        
        if success:
            game = response.get('game', {})
            print(f"   Game name: {game.get('name', 'N/A')}")
            print(f"   Numbers drawn: {len(response.get('drawn_numbers', []))}")
            print(f"   User cards: {len(response.get('user_cards', []))}")
            print(f"   Game status: {response.get('game_status', 'N/A')}")
        return success

def main():
    print("🎯 Spanish Bingo Admin-Specific Testing")
    print("=" * 50)
    
    tester = AdminSpecificTester()
    
    # Login as admin
    if not tester.login_admin():
        print("❌ Failed to login as admin, stopping tests")
        return 1
    
    print("\n🎫 ADMIN CARD TAKING TESTS")
    tester.test_admin_available_cards()
    tester.test_admin_take_cards()
    tester.test_admin_my_cards()
    
    print("\n🔄 GAME MANAGEMENT TESTS")
    tester.test_game_restart()
    
    print("\n🎯 MANUAL NUMBER ENTRY VALIDATION")
    tester.test_duplicate_number_entry()
    
    print("\n📺 CLIENT INTERFACE TESTS")
    tester.test_live_status_endpoint()
    
    # Final results
    print("\n" + "=" * 50)
    print(f"📊 ADMIN-SPECIFIC TEST RESULTS")
    print(f"Tests passed: {tester.tests_passed}/{tester.tests_run}")
    
    success_rate = (tester.tests_passed / tester.tests_run) * 100 if tester.tests_run > 0 else 0
    print(f"Success rate: {success_rate:.1f}%")
    
    if success_rate >= 80:
        print("✅ Admin functionality is working well!")
        return 0
    else:
        print("❌ Admin functionality has issues")
        return 1

if __name__ == "__main__":
    sys.exit(main())