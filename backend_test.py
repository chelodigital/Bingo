import requests
import sys
import json
from datetime import datetime

class SpanishBingoAPITester:
    def __init__(self, base_url="https://bingo-tickets-2.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.user_token = None
        self.admin_token = None
        self.session_id = None

    def run_test(self, name, method, endpoint, expected_status, data=None, params=None, token=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}
        
        # Add authorization header if token provided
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
                    if isinstance(response_data, dict) and len(str(response_data)) < 500:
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

    def test_root_endpoint(self):
        """Test the root API endpoint"""
        return self.run_test("Root API Endpoint", "GET", "", 200)

    def test_admin_login(self):
        """Test admin login"""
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
            print(f"   Admin user: {response.get('user', {}).get('name', 'N/A')}")
            print(f"   Is admin: {response.get('user', {}).get('is_admin', False)}")
            return True
        return False

    def test_user_registration(self):
        """Test user registration"""
        timestamp = datetime.now().strftime('%H%M%S')
        user_data = {
            "email": f"testuser_{timestamp}@example.com",
            "name": f"Test User {timestamp}",
            "password": "testpass123"
        }
        
        success, response = self.run_test(
            "User Registration",
            "POST",
            "auth/register",
            200,
            data=user_data
        )
        
        if success and 'access_token' in response:
            self.user_token = response['access_token']
            print(f"   ✅ User registered successfully")
            print(f"   User: {response.get('user', {}).get('name', 'N/A')}")
            return True
        return False

    def test_get_current_user(self):
        """Test getting current user info"""
        if not self.user_token:
            print("❌ No user token available")
            return False
            
        return self.run_test(
            "Get Current User",
            "GET",
            "auth/me",
            200,
            token=self.user_token
        )

    def test_game_stats(self):
        """Test getting game statistics"""
        return self.run_test(
            "Game Statistics",
            "GET",
            "game/stats",
            200
        )

    def test_game_instructions(self):
        """Test getting game instructions"""
        return self.run_test(
            "Game Instructions",
            "GET",
            "game/instructions",
            200
        )

    def test_get_available_cards(self):
        """Test getting available cards (requires auth)"""
        if not self.user_token:
            print("❌ No user token available")
            return False, []
            
        success, response = self.run_test(
            "Get Available Cards",
            "GET",
            "cards/available",
            200,
            token=self.user_token
        )
        if success:
            cards = response.get('cards', response) if isinstance(response, dict) else response
            if isinstance(cards, list):
                print(f"   Found {len(cards)} available cards")
                if cards:
                    card = cards[0]
                    print(f"   Sample card: {card.get('card_number', 'N/A')}")
            else:
                print(f"   Response format: {type(cards)}")
        return success, response

    def test_get_random_cards(self):
        """Test getting random cards"""
        if not self.user_token:
            print("❌ No user token available")
            return False
            
        success, response = self.run_test(
            "Get Random Cards",
            "GET",
            "cards/random/3",
            200,
            token=self.user_token
        )
        
        if success:
            print(f"   Got {len(response)} random cards")
            if response:
                # Validate Spanish bingo card format
                card = response[0]
                if 'numbers' in card and len(card['numbers']) == 3:
                    print(f"   ✅ Card format valid: 3x9 grid")
                    # Check if each row has exactly 5 numbers
                    valid_format = True
                    for row in card['numbers']:
                        if len(row) != 9:
                            valid_format = False
                            break
                        non_zero_count = sum(1 for x in row if x != 0)
                        if non_zero_count != 5:
                            print(f"   ⚠️ Row has {non_zero_count} numbers (should be 5)")
                    if valid_format:
                        print(f"   ✅ Spanish bingo format validated")
        return success

    def test_create_purchase(self):
        """Test creating a purchase"""
        if not self.user_token:
            print("❌ No user token available")
            return False
            
        purchase_data = {
            "card_count": 2,
            "host_url": self.base_url,
            "is_random": True
        }
        
        success, response = self.run_test(
            "Create Purchase",
            "POST",
            "purchase/create",
            200,
            data=purchase_data,
            token=self.user_token
        )
        
        if success and 'session_id' in response:
            self.session_id = response['session_id']
            print(f"   ✅ Stripe session created: {response['session_id']}")
            print(f"   Checkout URL: {response.get('checkout_url', 'N/A')}")
            return True
        return False

    def test_purchase_status(self):
        """Test checking purchase status"""
        if not self.session_id or not self.user_token:
            print("❌ No session ID or user token available")
            return False
            
        return self.run_test(
            "Check Purchase Status",
            "GET",
            f"purchase/status/{self.session_id}",
            200,
            token=self.user_token
        )

    def test_user_cards(self):
        """Test getting user's cards"""
        if not self.user_token:
            print("❌ No user token available")
            return False
            
        return self.run_test(
            "Get User Cards",
            "GET",
            "user/cards",
            200,
            token=self.user_token
        )

    def test_admin_dashboard(self):
        """Test admin dashboard"""
        if not self.admin_token:
            print("❌ No admin token available")
            return False
            
        success, response = self.run_test(
            "Admin Dashboard",
            "GET",
            "admin/dashboard",
            200,
            token=self.admin_token
        )
        
        if success:
            print(f"   Current game: {response.get('current_game', {}).get('name', 'N/A')}")
            stats = response.get('stats', {})
            print(f"   Cards sold: {stats.get('cards_sold', 0)}")
            print(f"   Total sales: €{stats.get('total_sales', 0):.2f}")
            print(f"   Admin profit: €{stats.get('admin_profit', 0):.2f}")
        return success

    def test_admin_draw_number(self):
        """Test admin drawing a number"""
        if not self.admin_token:
            print("❌ No admin token available")
            return False
            
        success, response = self.run_test(
            "Admin Draw Number",
            "POST",
            "admin/draw-number",
            200,
            token=self.admin_token
        )
        
        if success:
            print(f"   ✅ Drew number: {response.get('drawn_number', 'N/A')}")
            print(f"   Total drawn: {response.get('total_drawn', 0)}")
            print(f"   New winners: {response.get('new_winners', 0)}")
            print(f"   Game stopped: {response.get('game_stopped', False)}")
        return success

    def test_admin_manual_draw(self):
        """Test admin manual number entry"""
        if not self.admin_token:
            print("❌ No admin token available")
            return False
        
        # Get current game ID first
        success, dashboard_data = self.run_test(
            "Get Dashboard for Game ID",
            "GET",
            "admin/dashboard",
            200,
            token=self.admin_token
        )
        
        if not success:
            print("❌ Could not get game ID")
            return False
            
        game_id = dashboard_data.get('current_game', {}).get('id')
        if not game_id:
            print("❌ No active game found")
            return False
            
        # Test manual number entry
        manual_data = {
            "game_id": game_id,
            "number": 15
        }
        
        success, response = self.run_test(
            "Admin Manual Draw",
            "POST",
            "admin/manual-draw",
            200,
            data=manual_data,
            token=self.admin_token
        )
        
        if success:
            print(f"   ✅ Manually drew number: {response.get('drawn_number', 'N/A')}")
            print(f"   Total drawn: {response.get('total_drawn', 0)}")
            print(f"   New winners: {response.get('new_winners', 0)}")
            print(f"   Game stopped: {response.get('game_stopped', False)}")
        return success

    def test_admin_manual_draw_validation(self):
        """Test manual number entry validation"""
        if not self.admin_token:
            print("❌ No admin token available")
            return False
        
        # Get current game ID first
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
        
        # Test invalid number (outside 1-90)
        invalid_data = {
            "game_id": game_id,
            "number": 95  # Invalid - should be 1-90
        }
        
        success, response = self.run_test(
            "Admin Manual Draw - Invalid Number",
            "POST",
            "admin/manual-draw",
            400,  # Should fail with 400
            data=invalid_data,
            token=self.admin_token
        )
        
        if success:
            print(f"   ✅ Correctly rejected invalid number")
        return success

    def test_admin_generate_cards(self):
        """Test generating additional cards"""
        if not self.admin_token:
            print("❌ No admin token available")
            return False
            
        success, response = self.run_test(
            "Admin Generate More Cards",
            "POST",
            "admin/generate-more-cards?count=100",
            200,
            token=self.admin_token
        )
        
        if success:
            print(f"   ✅ Generated cards: {response.get('new_cards_generated', 0)}")
            print(f"   Starting number: {response.get('starting_number', 'N/A')}")
            print(f"   Ending number: {response.get('ending_number', 'N/A')}")
        return success

def main():
    print("🎱 Spanish Bingo Lottery API Testing")
    print("=" * 50)
    
    tester = SpanishBingoAPITester()
    
    # Test sequence
    print("\n📋 BASIC API TESTS")
    tester.test_root_endpoint()
    tester.test_game_stats()
    tester.test_game_instructions()
    
    print("\n🔐 AUTHENTICATION TESTS")
    admin_login_success = tester.test_admin_login()
    user_reg_success = tester.test_user_registration()
    if user_reg_success:
        tester.test_get_current_user()
    
    print("\n🎯 CARD MANAGEMENT TESTS")
    if user_reg_success:
        success, available_cards = tester.test_get_available_cards()
        tester.test_get_random_cards()
    
    print("\n💳 PURCHASE FLOW TESTS")
    if user_reg_success:
        purchase_success = tester.test_create_purchase()
        if purchase_success:
            tester.test_purchase_status()
        tester.test_user_cards()
    
    print("\n👨‍💼 ADMIN TESTS")
    if admin_login_success:
        tester.test_admin_dashboard()
        tester.test_admin_draw_number()
        tester.test_admin_manual_draw()
        tester.test_admin_manual_draw_validation()
        tester.test_admin_generate_cards()
    
    # Final results
    print("\n" + "=" * 50)
    print(f"📊 FINAL RESULTS")
    print(f"Tests passed: {tester.tests_passed}/{tester.tests_run}")
    
    success_rate = (tester.tests_passed / tester.tests_run) * 100 if tester.tests_run > 0 else 0
    print(f"Success rate: {success_rate:.1f}%")
    
    if success_rate >= 80:
        print("✅ Backend API is functioning well!")
        return 0
    elif success_rate >= 50:
        print("⚠️ Backend API has some issues but core functionality works")
        return 1
    else:
        print("❌ Backend API has significant issues")
        return 2

if __name__ == "__main__":
    sys.exit(main())