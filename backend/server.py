from fastapi import FastAPI, APIRouter, HTTPException, Request
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
import uuid
from datetime import datetime, timezone
import random
from emergentintegrations.payments.stripe.checkout import StripeCheckout, CheckoutSessionResponse, CheckoutStatusResponse, CheckoutSessionRequest

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Stripe setup
STRIPE_API_KEY = os.environ.get('STRIPE_API_KEY')

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Bingo configuration
BINGO_PRICE = 5.0  # Price per bingo card in EUR
BINGO_CURRENCY = "eur"

# Define Models
class BingoCard(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    card_number: str  # Sequential number like BINGO001
    numbers: List[List[int]]  # 3x9 grid
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_sold: bool = False
    sold_at: Optional[datetime] = None
    customer_email: Optional[str] = None

class Customer(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: str
    name: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Purchase(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    customer_email: str
    card_ids: List[str]
    total_amount: float
    currency: str
    stripe_session_id: str
    payment_status: str = "pending"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    paid_at: Optional[datetime] = None

class PaymentTransaction(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    payment_id: Optional[str] = None
    amount: float
    currency: str
    payment_status: str = "pending"
    metadata: Dict[str, str] = {}
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Game(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    drawn_numbers: List[int] = []
    is_active: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    finished_at: Optional[datetime] = None

class Winner(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    game_id: str
    card_id: str
    customer_email: str
    prize_type: str  # "line" or "full_card"
    winning_numbers: List[int]
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# Request models
class PurchaseRequest(BaseModel):
    customer_email: str
    customer_name: Optional[str] = None
    card_count: int
    host_url: str

class CreateGameRequest(BaseModel):
    game_name: str

class DrawNumberRequest(BaseModel):
    game_id: str

# Utility functions
def generate_bingo_card() -> List[List[int]]:
    """Generate a valid Spanish bingo card (3x9 with numbers 1-90)"""
    card = [[0 for _ in range(9)] for _ in range(3)]
    
    # Column ranges for Spanish bingo
    column_ranges = [
        (1, 9),   # Column 0: 1-9
        (10, 19), # Column 1: 10-19
        (20, 29), # Column 2: 20-29
        (30, 39), # Column 3: 30-39
        (40, 49), # Column 4: 40-49
        (50, 59), # Column 5: 50-59
        (60, 69), # Column 6: 60-69
        (70, 79), # Column 7: 70-79
        (80, 90)  # Column 8: 80-90
    ]
    
    # Generate numbers for each column
    for col in range(9):
        start, end = column_ranges[col]
        available_numbers = list(range(start, end + 1))
        random.shuffle(available_numbers)
        
        # Assign numbers to rows (some cells will remain empty)
        num_numbers_in_col = random.randint(1, 3)  # 1-3 numbers per column
        selected_positions = random.sample(range(3), num_numbers_in_col)
        
        for i, pos in enumerate(selected_positions):
            card[pos][col] = available_numbers[i]
    
    # Ensure each row has exactly 5 numbers
    for row in range(3):
        non_zero_count = sum(1 for x in card[row] if x != 0)
        if non_zero_count < 5:
            # Add more numbers
            empty_cols = [i for i, x in enumerate(card[row]) if x == 0]
            needed = 5 - non_zero_count
            cols_to_fill = random.sample(empty_cols, min(needed, len(empty_cols)))
            
            for col in cols_to_fill:
                start, end = column_ranges[col]
                available = [x for x in range(start, end + 1) if x not in [card[i][col] for i in range(3)]]
                if available:
                    card[row][col] = random.choice(available)
        elif non_zero_count > 5:
            # Remove excess numbers
            non_zero_cols = [i for i, x in enumerate(card[row]) if x != 0]
            excess = non_zero_count - 5
            cols_to_empty = random.sample(non_zero_cols, excess)
            for col in cols_to_empty:
                card[row][col] = 0
    
    return card

async def get_next_card_number() -> str:
    """Get the next sequential card number"""
    # Find the highest card number
    last_card = await db.bingo_cards.find().sort("card_number", -1).limit(1).to_list(1)
    if last_card:
        last_num = int(last_card[0]["card_number"].replace("BINGO", ""))
        return f"BINGO{last_num + 1:03d}"
    return "BINGO001"

def check_line_win(card_numbers: List[List[int]], drawn_numbers: List[int]) -> bool:
    """Check if any vertical line is complete"""
    for col in range(9):
        column_numbers = [card_numbers[row][col] for row in range(3) if card_numbers[row][col] != 0]
        if column_numbers and all(num in drawn_numbers for num in column_numbers):
            return True
    return False

def check_full_card_win(card_numbers: List[List[int]], drawn_numbers: List[int]) -> bool:
    """Check if the full card is complete"""
    for row in range(3):
        for col in range(9):
            if card_numbers[row][col] != 0 and card_numbers[row][col] not in drawn_numbers:
                return False
    return True

# Routes
@api_router.get("/")
async def root():
    return {"message": "Bingo Lottery System API"}

@api_router.post("/cards/generate/{count}")
async def generate_cards(count: int):
    """Generate multiple bingo cards"""
    if count < 1 or count > 100:
        raise HTTPException(status_code=400, detail="Card count must be between 1 and 100")
    
    cards = []
    for _ in range(count):
        card_number = await get_next_card_number()
        numbers = generate_bingo_card()
        
        card = BingoCard(
            card_number=card_number,
            numbers=numbers
        )
        
        result = await db.bingo_cards.insert_one(card.model_dump())
        cards.append(card)
    
    return {"message": f"Generated {count} bingo cards", "cards": cards}

@api_router.get("/cards/available", response_model=List[BingoCard])
async def get_available_cards():
    """Get all available (unsold) bingo cards"""
    cards = await db.bingo_cards.find({"is_sold": False}).to_list(1000)
    return [BingoCard(**card) for card in cards]

@api_router.get("/cards/{card_id}", response_model=BingoCard)
async def get_card(card_id: str):
    """Get a specific bingo card"""
    card = await db.bingo_cards.find_one({"id": card_id})
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")
    return BingoCard(**card)

@api_router.post("/purchase/create")
async def create_purchase(request: PurchaseRequest):
    """Create a purchase and initiate Stripe checkout"""
    # Validate card count
    if request.card_count < 1 or request.card_count > 10:
        raise HTTPException(status_code=400, detail="Card count must be between 1 and 10")
    
    # Check available cards
    available_cards = await db.bingo_cards.find({"is_sold": False}).limit(request.card_count).to_list(request.card_count)
    if len(available_cards) < request.card_count:
        raise HTTPException(status_code=400, detail=f"Only {len(available_cards)} cards available")
    
    # Calculate total amount
    total_amount = request.card_count * BINGO_PRICE
    
    # Setup Stripe
    webhook_url = f"{request.host_url}/api/webhook/stripe"
    stripe_checkout = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url=webhook_url)
    
    # Create checkout session
    success_url = f"{request.host_url}/success?session_id={{CHECKOUT_SESSION_ID}}"
    cancel_url = f"{request.host_url}"
    
    checkout_request = CheckoutSessionRequest(
        amount=total_amount,
        currency=BINGO_CURRENCY,
        success_url=success_url,
        cancel_url=cancel_url,
        metadata={
            "customer_email": request.customer_email,
            "card_count": str(request.card_count),
            "card_ids": ",".join([card["id"] for card in available_cards])
        }
    )
    
    session: CheckoutSessionResponse = await stripe_checkout.create_checkout_session(checkout_request)
    
    # Create payment transaction record
    payment_transaction = PaymentTransaction(
        session_id=session.session_id,
        amount=total_amount,
        currency=BINGO_CURRENCY,
        payment_status="pending",
        metadata=checkout_request.metadata
    )
    
    await db.payment_transactions.insert_one(payment_transaction.model_dump())
    
    # Create purchase record
    purchase = Purchase(
        customer_email=request.customer_email,
        card_ids=[card["id"] for card in available_cards],
        total_amount=total_amount,
        currency=BINGO_CURRENCY,
        stripe_session_id=session.session_id,
        payment_status="pending"
    )
    
    await db.purchases.insert_one(purchase.model_dump())
    
    return {"checkout_url": session.url, "session_id": session.session_id}

@api_router.get("/purchase/status/{session_id}")
async def get_purchase_status(session_id: str):
    """Check purchase payment status"""
    stripe_checkout = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url="")
    checkout_status: CheckoutStatusResponse = await stripe_checkout.get_checkout_status(session_id)
    
    # Update payment transaction
    payment_transaction = await db.payment_transactions.find_one({"session_id": session_id})
    if payment_transaction and payment_transaction["payment_status"] != checkout_status.payment_status:
        await db.payment_transactions.update_one(
            {"session_id": session_id},
            {
                "$set": {
                    "payment_status": checkout_status.payment_status,
                    "updated_at": datetime.now(timezone.utc)
                }
            }
        )
        
        # If payment successful, mark cards as sold
        if checkout_status.payment_status == "paid":
            purchase = await db.purchases.find_one({"stripe_session_id": session_id})
            if purchase:
                # Mark cards as sold
                await db.bingo_cards.update_many(
                    {"id": {"$in": purchase["card_ids"]}},
                    {
                        "$set": {
                            "is_sold": True,
                            "sold_at": datetime.now(timezone.utc),
                            "customer_email": purchase["customer_email"]
                        }
                    }
                )
                
                # Update purchase
                await db.purchases.update_one(
                    {"stripe_session_id": session_id},
                    {
                        "$set": {
                            "payment_status": "paid",
                            "paid_at": datetime.now(timezone.utc)
                        }
                    }
                )
                
                # Create/update customer
                customer_exists = await db.customers.find_one({"email": purchase["customer_email"]})
                if not customer_exists:
                    customer = Customer(email=purchase["customer_email"])
                    await db.customers.insert_one(customer.model_dump())
    
    return {
        "status": checkout_status.status,
        "payment_status": checkout_status.payment_status,
        "amount_total": checkout_status.amount_total,
        "currency": checkout_status.currency
    }

@api_router.post("/webhook/stripe")
async def stripe_webhook(request: Request):
    """Handle Stripe webhooks"""
    body = await request.body()
    signature = request.headers.get("Stripe-Signature")
    
    try:
        stripe_checkout = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url="")
        webhook_response = await stripe_checkout.handle_webhook(body, signature)
        
        # Update payment transaction based on webhook
        if webhook_response.session_id:
            await db.payment_transactions.update_one(
                {"session_id": webhook_response.session_id},
                {
                    "$set": {
                        "payment_status": webhook_response.payment_status,
                        "updated_at": datetime.now(timezone.utc)
                    }
                }
            )
        
        return {"status": "success"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@api_router.get("/admin/sales")
async def get_sales():
    """Get all sales data for admin"""
    purchases = await db.purchases.find().to_list(1000)
    customers = await db.customers.find().to_list(1000)
    cards = await db.bingo_cards.find({"is_sold": True}).to_list(1000)
    
    return {
        "purchases": [Purchase(**p) for p in purchases],
        "customers": [Customer(**c) for c in customers],
        "sold_cards": [BingoCard(**c) for c in cards]
    }

@api_router.post("/games/create", response_model=Game)
async def create_game(request: CreateGameRequest):
    """Create a new bingo game"""
    game = Game(name=request.game_name)
    await db.games.insert_one(game.model_dump())
    return game

@api_router.get("/games/active", response_model=List[Game])
async def get_active_games():
    """Get all active games"""
    games = await db.games.find({"is_active": True}).to_list(1000)
    return [Game(**game) for game in games]

@api_router.post("/games/draw")
async def draw_number(request: DrawNumberRequest):
    """Draw a number for a game"""
    game = await db.games.find_one({"id": request.game_id})
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")
    
    if not game["is_active"]:
        raise HTTPException(status_code=400, detail="Game is not active")
    
    # Get available numbers (1-90) that haven't been drawn
    drawn_numbers = game["drawn_numbers"]
    available_numbers = [i for i in range(1, 91) if i not in drawn_numbers]
    
    if not available_numbers:
        raise HTTPException(status_code=400, detail="All numbers have been drawn")
    
    # Draw random number
    new_number = random.choice(available_numbers)
    drawn_numbers.append(new_number)
    
    # Update game
    await db.games.update_one(
        {"id": request.game_id},
        {"$set": {"drawn_numbers": drawn_numbers}}
    )
    
    # Check for winners
    winners = await check_for_winners(request.game_id, drawn_numbers)
    
    return {
        "drawn_number": new_number,
        "total_drawn": len(drawn_numbers),
        "new_winners": winners
    }

async def check_for_winners(game_id: str, drawn_numbers: List[int]) -> List[Winner]:
    """Check for winners after drawing a number"""
    winners = []
    
    # Get all sold cards
    sold_cards = await db.bingo_cards.find({"is_sold": True}).to_list(1000)
    
    for card_data in sold_cards:
        card = BingoCard(**card_data)
        
        # Check for line wins
        if check_line_win(card.numbers, drawn_numbers):
            # Check if this card already won a line prize in this game
            existing_line_win = await db.winners.find_one({
                "game_id": game_id,
                "card_id": card.id,
                "prize_type": "line"
            })
            
            if not existing_line_win:
                winner = Winner(
                    game_id=game_id,
                    card_id=card.id,
                    customer_email=card.customer_email,
                    prize_type="line",
                    winning_numbers=drawn_numbers.copy()
                )
                await db.winners.insert_one(winner.model_dump())
                winners.append(winner)
        
        # Check for full card wins
        if check_full_card_win(card.numbers, drawn_numbers):
            # Check if this card already won the full card prize in this game
            existing_full_win = await db.winners.find_one({
                "game_id": game_id,
                "card_id": card.id,
                "prize_type": "full_card"
            })
            
            if not existing_full_win:
                winner = Winner(
                    game_id=game_id,
                    card_id=card.id,
                    customer_email=card.customer_email,
                    prize_type="full_card",
                    winning_numbers=drawn_numbers.copy()
                )
                await db.winners.insert_one(winner.model_dump())
                winners.append(winner)
    
    return winners

@api_router.get("/games/{game_id}/winners", response_model=List[Winner])
async def get_game_winners(game_id: str):
    """Get winners for a specific game"""
    winners = await db.winners.find({"game_id": game_id}).to_list(1000)
    return [Winner(**winner) for winner in winners]

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()