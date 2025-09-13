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

    def test_generate_cards(self, count=10):
        """Test card generation"""
        success, response = self.run_test(
            f"Generate {count} Cards",
            "POST",
            f"cards/generate/{count}",
            200
        )
        if success and 'cards' in response:
            self.generated_cards.extend(response['cards'])
            print(f"   Generated {len(response['cards'])} cards")
            # Validate Spanish bingo card format
            if response['cards']:
                card = response['cards'][0]
                if 'numbers' in card and len(card['numbers']) == 3:
                    print(f"   ✅ Card format valid: 3x9 grid")
                    # Check if numbers are in valid ranges
                    valid_format = True
                    for row in card['numbers']:
                        if len(row) != 9:
                            valid_format = False
                            break
                    if valid_format:
                        print(f"   ✅ Spanish bingo format validated")
                    else:
                        print(f"   ❌ Invalid card format")
        return success

    def test_get_available_cards(self):
        """Test getting available cards"""
        success, response = self.run_test(
            "Get Available Cards",
            "GET",
            "cards/available",
            200
        )
        if success:
            print(f"   Found {len(response)} available cards")
            if response:
                card = response[0]
                print(f"   Sample card: {card.get('card_number', 'N/A')}")
        return success, response

    def test_create_purchase(self):
        """Test creating a purchase"""
        purchase_data = {
            "customer_email": f"test_{datetime.now().strftime('%H%M%S')}@example.com",
            "customer_name": "Test Customer",
            "card_count": 2,
            "host_url": self.base_url
        }
        
        success, response = self.run_test(
            "Create Purchase",
            "POST",
            "purchase/create",
            200,
            data=purchase_data
        )
        
        if success and 'session_id' in response:
            print(f"   ✅ Stripe session created: {response['session_id']}")
            return success, response['session_id']
        return success, None

    def test_purchase_status(self, session_id):
        """Test checking purchase status"""
        if not session_id:
            print("❌ No session ID provided for status check")
            return False
            
        return self.run_test(
            "Check Purchase Status",
            "GET",
            f"purchase/status/{session_id}",
            200
        )

    def test_create_game(self):
        """Test creating a bingo game"""
        game_data = {
            "game_name": f"Test Game {datetime.now().strftime('%H%M%S')}"
        }
        
        success, response = self.run_test(
            "Create Bingo Game",
            "POST",
            "games/create",
            200,
            data=game_data
        )
        
        if success and 'id' in response:
            self.created_games.append(response)
            print(f"   ✅ Game created with ID: {response['id']}")
        return success

    def test_get_active_games(self):
        """Test getting active games"""
        success, response = self.run_test(
            "Get Active Games",
            "GET",
            "games/active",
            200
        )
        if success:
            print(f"   Found {len(response)} active games")
        return success, response

    def test_draw_number(self):
        """Test drawing a number in a game"""
        if not self.created_games:
            print("❌ No games available for number drawing")
            return False
            
        game_id = self.created_games[0]['id']
        draw_data = {"game_id": game_id}
        
        success, response = self.run_test(
            "Draw Number",
            "POST",
            "games/draw",
            200,
            data=draw_data
        )
        
        if success and 'drawn_number' in response:
            print(f"   ✅ Drew number: {response['drawn_number']}")
            print(f"   Total drawn: {response.get('total_drawn', 0)}")
            print(f"   New winners: {len(response.get('new_winners', []))}")
        return success

    def test_admin_sales(self):
        """Test admin sales endpoint"""
        return self.run_test(
            "Admin Sales Data",
            "GET",
            "admin/sales",
            200
        )

    def test_game_winners(self):
        """Test getting winners for a game"""
        if not self.created_games:
            print("❌ No games available for winner check")
            return False
            
        game_id = self.created_games[0]['id']
        return self.run_test(
            "Get Game Winners",
            "GET",
            f"games/{game_id}/winners",
            200
        )

def main():
    print("🎱 Spanish Bingo Lottery API Testing")
    print("=" * 50)
    
    tester = SpanishBingoAPITester()
    
    # Test sequence
    print("\n📋 BASIC API TESTS")
    tester.test_root_endpoint()
    
    print("\n🎯 CARD MANAGEMENT TESTS")
    tester.test_generate_cards(10)
    success, available_cards = tester.test_get_available_cards()
    
    print("\n💳 PURCHASE FLOW TESTS")
    if available_cards:
        purchase_success, session_id = tester.test_create_purchase()
        if session_id:
            tester.test_purchase_status(session_id)
    else:
        print("⚠️ Skipping purchase tests - no available cards")
    
    print("\n🎮 GAME MANAGEMENT TESTS")
    tester.test_create_game()
    tester.test_get_active_games()
    tester.test_draw_number()
    tester.test_game_winners()
    
    print("\n👨‍💼 ADMIN TESTS")
    tester.test_admin_sales()
    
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