from fastapi import FastAPI, APIRouter, HTTPException, Request, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional, Dict
import uuid
from datetime import datetime, timezone, timedelta
import random
from emergentintegrations.payments.stripe.checkout import StripeCheckout, CheckoutSessionResponse, CheckoutStatusResponse, CheckoutSessionRequest
from jose import JWTError, jwt
from passlib.context import CryptContext

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Stripe setup
STRIPE_API_KEY = os.environ.get('STRIPE_API_KEY')

# JWT and Security setup
SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'your-secret-key-change-in-production')
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30 * 24 * 60  # 30 days

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

# Create the main app without a prefix
app = FastAPI(title="Spanish Bingo Lottery API", version="2.0.0")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Game configuration
BINGO_PRICE = 5.0  # Price per bingo card in EUR
BINGO_CURRENCY = "eur"
TOTAL_CARDS = 2000  # Total cards available per game - increased capacity
ADMIN_PROFIT_PERCENTAGE = 20  # Admin keeps 20% of sales

# Security functions
def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    user = await db.users.find_one({"email": email})
    if user is None:
        raise credentials_exception
    return User(**user)

async def get_current_admin_user(current_user: "User" = Depends(get_current_user)):
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    return current_user

# Define Models
class User(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: EmailStr
    name: str
    password_hash: str
    is_admin: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_active: bool = True

class UserCreate(BaseModel):
    email: EmailStr
    name: str
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: str
    email: str
    name: str
    is_admin: bool
    created_at: datetime

class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse

class BingoCard(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    card_number: str  # Sequential number like BINGO001
    numbers: List[List[int]]  # 3x9 grid
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_sold: bool = False
    sold_at: Optional[datetime] = None
    customer_email: Optional[str] = None
    game_id: Optional[str] = None
    is_admin_card: bool = False  # Flag to identify admin cards

class Purchase(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    customer_email: str
    customer_name: str
    card_ids: List[str]
    total_amount: float
    currency: str
    stripe_session_id: str
    payment_status: str = "pending"
    game_id: str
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
    is_completed: bool = False
    is_paused: bool = False
    total_sales: float = 0.0
    line_prize_amount: float = 0.0
    full_card_prize_amount: float = 0.0
    admin_profit: float = 0.0
    line_winners_count: int = 0
    full_card_winners_count: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    finished_at: Optional[datetime] = None

class Winner(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    game_id: str
    card_id: str
    user_id: str
    customer_email: str
    customer_name: str
    prize_type: str  # "line" or "full_card"
    prize_amount: float
    winning_numbers: List[int]
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class GameStats(BaseModel):
    current_game: Optional[Game]
    line_prize_pool: float
    full_card_prize_pool: float
    cards_sold: int
    total_sales: float

# Request models
class PurchaseRequest(BaseModel):
    card_count: int
    host_url: str
    is_random: bool = False

class CreateGameRequest(BaseModel):
    game_name: str

class DrawNumberRequest(BaseModel):
    game_id: str

class ManualDrawRequest(BaseModel):
    game_id: str
    number: int

class AdminCreateRequest(BaseModel):
    admin_email: EmailStr
    admin_name: str
    admin_password: str
    admin_secret_key: str = "ADMIN_CREATE_SECRET_2024"

class AdminTakeCardsRequest(BaseModel):
    card_ids: List[str]

# Utility functions
def generate_unique_bingo_card(existing_cards_set: set = None) -> List[List[int]]:
    """Generate a unique Spanish bingo card (3x9 with numbers 1-90)"""
    max_attempts = 1000
    attempts = 0
    
    while attempts < max_attempts:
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
        
        # Generate numbers for each column systematically
        for col in range(9):
            start, end = column_ranges[col]
            available_numbers = list(range(start, end + 1))
            random.shuffle(available_numbers)
            
            # Each column should have 1-3 numbers, distributed more evenly
            if col < 3:
                num_numbers_in_col = random.choice([1, 2, 2])  # Slightly favor 2 numbers
            elif col < 6:
                num_numbers_in_col = random.choice([1, 2, 2, 3])  # More variation in middle
            else:
                num_numbers_in_col = random.choice([1, 2])  # Keep last columns lighter
                
            selected_positions = random.sample(range(3), num_numbers_in_col)
            
            for i, pos in enumerate(selected_positions):
                card[pos][col] = available_numbers[i]
        
        # Ensure each row has exactly 5 numbers
        for row in range(3):
            non_zero_count = sum(1 for x in card[row] if x != 0)
            
            # Add numbers if less than 5
            if non_zero_count < 5:
                empty_cols = [i for i, x in enumerate(card[row]) if x == 0]
                needed = 5 - non_zero_count
                cols_to_fill = random.sample(empty_cols, min(needed, len(empty_cols)))
                
                for col in cols_to_fill:
                    start, end = column_ranges[col]
                    # Get numbers not already used in this column
                    used_in_col = [card[i][col] for i in range(3) if card[i][col] != 0]
                    available = [x for x in range(start, end + 1) if x not in used_in_col]
                    if available:
                        card[row][col] = random.choice(available)
            
            # Remove numbers if more than 5
            elif non_zero_count > 5:
                non_zero_cols = [i for i, x in enumerate(card[row]) if x != 0]
                excess = non_zero_count - 5
                cols_to_empty = random.sample(non_zero_cols, excess)
                for col in cols_to_empty:
                    card[row][col] = 0
        
        # Create a unique signature for this card
        card_signature = tuple(tuple(row) for row in card)
        
        # Check if this combination already exists
        if existing_cards_set is None or card_signature not in existing_cards_set:
            if existing_cards_set is not None:
                existing_cards_set.add(card_signature)
            return card
        
        attempts += 1
    
    # If we couldn't generate a unique card after max attempts, return a random one
    # This is extremely unlikely with proper number distribution
    return card

async def get_next_card_number(game_id: str) -> str:
    """Get the next sequential card number for a game"""
    # Find the highest card number for this game
    last_card = await db.bingo_cards.find({"game_id": game_id}).sort("card_number", -1).limit(1).to_list(1)
    if last_card:
        last_num = int(last_card[0]["card_number"].split("-")[1])
        return f"BINGO-{last_num + 1:03d}"
    return "BINGO-001"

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

async def calculate_prize_amounts(game_id: str) -> tuple:
    """Calculate line and full card prize amounts based on sales"""
    game = await db.games.find_one({"id": game_id})
    if not game:
        return 0.0, 0.0
    
    total_sales = game.get("total_sales", 0.0)
    # 80% for prizes, 20% for admin
    prize_pool = total_sales * 0.8
    
    # 40% for line prizes, 60% for full card prizes
    line_prize_pool = prize_pool * 0.4
    full_card_prize_pool = prize_pool * 0.6
    
    return line_prize_pool, full_card_prize_pool

async def get_or_create_active_game() -> Game:
    """Get the current active game or create one"""
    active_game = await db.games.find_one({"is_active": True, "is_completed": False})
    if active_game:
        return Game(**active_game)
    
    # Create new game with empty drawn numbers
    game_name = f"Partida {datetime.now().strftime('%Y%m%d-%H%M')}"
    game = Game(
        name=game_name,
        drawn_numbers=[],  # Start with zero numbers drawn
        is_active=True,
        is_completed=False,
        total_sales=0.0,
        line_prize_amount=0.0,
        full_card_prize_amount=0.0,
        admin_profit=0.0,
        line_winners_count=0,
        full_card_winners_count=0
    )
    await db.games.insert_one(game.model_dump())
    
    # Generate cards for this game
    await generate_cards_for_game(game.id, TOTAL_CARDS)
    
    return game

async def generate_cards_for_game(game_id: str, count: int):
    """Generate unique cards for a specific game"""
    cards = []
    existing_cards_set = set()
    
    # Get existing cards for this game to avoid duplicates
    existing_cards = await db.bingo_cards.find({"game_id": game_id}).to_list(10000)
    for card in existing_cards:
        card_signature = tuple(tuple(row) for row in card["numbers"])
        existing_cards_set.add(card_signature)
    
    print(f"Generating {count} unique bingo cards for game {game_id}...")
    
    for i in range(count):
        card_number = f"BINGO-{i+1:04d}"  # Changed to 4 digits for larger numbers
        numbers = generate_unique_bingo_card(existing_cards_set)
        
        card = BingoCard(
            card_number=card_number,
            numbers=numbers,
            game_id=game_id
        )
        cards.append(card.model_dump())
        
        # Progress indicator for large batches
        if (i + 1) % 100 == 0:
            print(f"Generated {i + 1}/{count} cards...")
    
    if cards:
        # Insert in batches for better performance
        batch_size = 100
        for i in range(0, len(cards), batch_size):
            batch = cards[i:i + batch_size]
            await db.bingo_cards.insert_many(batch)
            print(f"Inserted batch {i//batch_size + 1}/{(len(cards) + batch_size - 1)//batch_size}")
    
    print(f"Successfully generated {len(cards)} unique cards!")

# Authentication Routes
@api_router.post("/auth/register", response_model=Token)
async def register(user_data: UserCreate):
    """Register a new user"""
    # Check if user already exists
    existing_user = await db.users.find_one({"email": user_data.email})
    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )
    
    # Hash password
    hashed_password = get_password_hash(user_data.password)
    
    # Create user
    user = User(
        email=user_data.email,
        name=user_data.name,
        password_hash=hashed_password
    )
    
    await db.users.insert_one(user.model_dump())
    
    # Create access token
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    
    user_response = UserResponse(
        id=user.id,
        email=user.email,
        name=user.name,
        is_admin=user.is_admin,
        created_at=user.created_at
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user_response
    }

@api_router.post("/auth/login", response_model=Token)
async def login(user_data: UserLogin):
    """Login user"""
    user = await db.users.find_one({"email": user_data.email})
    if not user or not verify_password(user_data.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not user.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inactive user"
        )
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user["email"]}, expires_delta=access_token_expires
    )
    
    user_response = UserResponse(
        id=user["id"],
        email=user["email"],
        name=user["name"],
        is_admin=user.get("is_admin", False),
        created_at=user["created_at"]
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user_response
    }

@api_router.get("/auth/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Get current user info"""
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        name=current_user.name,
        is_admin=current_user.is_admin,
        created_at=current_user.created_at
    )

@api_router.post("/auth/create-admin")
async def create_admin(admin_data: AdminCreateRequest):
    """Create admin user - protected endpoint"""
    if admin_data.admin_secret_key != "ADMIN_CREATE_SECRET_2024":
        raise HTTPException(status_code=403, detail="Invalid secret key")
    
    # Check if admin already exists
    existing_admin = await db.users.find_one({"email": admin_data.admin_email})
    if existing_admin:
        raise HTTPException(status_code=400, detail="Admin user already exists")
    
    # Create admin user
    hashed_password = get_password_hash(admin_data.admin_password)
    admin_user = User(
        email=admin_data.admin_email,
        name=admin_data.admin_name,
        password_hash=hashed_password,
        is_admin=True
    )
    
    await db.users.insert_one(admin_user.model_dump())
    
    return {"message": "Admin user created successfully"}

# Public Routes
@api_router.get("/")
async def root():
    return {"message": "Spanish Bingo Lottery API v2.0"}

@api_router.get("/game/stats", response_model=GameStats)
async def get_game_stats():
    """Get current game statistics"""
    current_game = await get_or_create_active_game()
    
    # Calculate current prizes
    line_prize_pool, full_card_prize_pool = await calculate_prize_amounts(current_game.id)
    
    # Count sold cards
    cards_sold = await db.bingo_cards.count_documents({"game_id": current_game.id, "is_sold": True})
    
    return GameStats(
        current_game=current_game,
        line_prize_pool=line_prize_pool,
        full_card_prize_pool=full_card_prize_pool,
        cards_sold=cards_sold,
        total_sales=current_game.total_sales
    )

@api_router.get("/game/instructions")
async def get_game_instructions():
    """Get game instructions"""
    return {
        "title": "Instrucciones del Bingo Español",
        "rules": [
            "1. Cada cartón tiene 3 filas y 9 columnas con números del 1 al 90",
            "2. Cada fila contiene exactamente 5 números",
            "3. Los números están distribuidos por columnas: 1-9, 10-19, 20-29, etc.",
            "4. Se sortean números del 1 al 90 uno por uno",
            "5. Hay dos tipos de premios:",
            "   • Premio de Línea: Completar una columna vertical completa",
            "   • Premio Principal: Completar todo el cartón (15 números)",
            "6. Puede haber múltiples ganadores por categoría",
            "7. Los premios se dividen entre los ganadores de cada categoría"
        ],
        "prize_distribution": {
            "line_prize": "40% del total recaudado se reparte entre ganadores de línea",
            "full_card_prize": "60% del total recaudado se reparte entre ganadores de cartón completo",
            "admin_commission": "20% se queda como comisión administrativa"
        }
    }

@api_router.get("/cards/available")
async def get_available_cards(page: int = 1, limit: int = 50, current_user: User = Depends(get_current_user)):
    """Get available cards for current game with pagination"""
    current_game = await get_or_create_active_game()
    
    # Calculate skip value for pagination
    skip = (page - 1) * limit
    max_limit = min(limit, 100)  # Cap at 100 cards per request
    
    # Get total count for pagination info
    total_available = await db.bingo_cards.count_documents({
        "game_id": current_game.id,
        "is_sold": False
    })
    
    cards = await db.bingo_cards.find({
        "game_id": current_game.id,
        "is_sold": False
    }).skip(skip).limit(max_limit).to_list(max_limit)
    
    return {
        "cards": [BingoCard(**card) for card in cards],
        "total_available": total_available,
        "page": page,
        "limit": max_limit,
        "total_pages": (total_available + max_limit - 1) // max_limit
    }

@api_router.get("/cards/random/{count}")
async def get_random_cards(count: int, current_user: User = Depends(get_current_user)):
    """Get random available cards"""
    if count < 1 or count > 200:
        raise HTTPException(status_code=400, detail="Count must be between 1 and 200")
    
    current_game = await get_or_create_active_game()
    
    # Get available cards
    available_cards = await db.bingo_cards.find({
        "game_id": current_game.id,
        "is_sold": False
    }).to_list(1000)
    
    if len(available_cards) < count:
        raise HTTPException(status_code=400, detail=f"Only {len(available_cards)} cards available")
    
    # Select random cards
    selected_cards = random.sample(available_cards, count)
    return [BingoCard(**card) for card in selected_cards]

@api_router.post("/purchase/create")
async def create_purchase(request: PurchaseRequest, current_user: User = Depends(get_current_user)):
    """Create a purchase and initiate Stripe checkout"""
    # Validate card count - increased limit for bulk purchases
    if request.card_count < 1 or request.card_count > 200:
        raise HTTPException(status_code=400, detail="Card count must be between 1 and 200")
    
    current_game = await get_or_create_active_game()
    
    # Get available cards (random or first available)
    if request.is_random:
        # For random selection, get more cards to choose from
        available_cards = await db.bingo_cards.find({
            "game_id": current_game.id,
            "is_sold": False
        }).to_list(min(request.card_count * 5, 5000))  # Get 5x the needed amount or max 5000
        
        if len(available_cards) < request.card_count:
            raise HTTPException(status_code=400, detail=f"Only {len(available_cards)} cards available")
        
        selected_cards = random.sample(available_cards, request.card_count)
    else:
        # For sequential selection, just get the exact amount needed
        selected_cards = await db.bingo_cards.find({
            "game_id": current_game.id,
            "is_sold": False
        }).limit(request.card_count).to_list(request.card_count)
        
        if len(selected_cards) < request.card_count:
            raise HTTPException(status_code=400, detail=f"Only {len(selected_cards)} cards available")
    
    # Calculate total amount
    total_amount = request.card_count * BINGO_PRICE
    
    # Setup Stripe
    webhook_url = f"{request.host_url}/api/webhook/stripe"
    stripe_checkout = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url=webhook_url)
    
    # Create checkout session
    success_url = f"{request.host_url}/success?session_id={{CHECKOUT_SESSION_ID}}"
    cancel_url = f"{request.host_url}/dashboard"
    
    checkout_request = CheckoutSessionRequest(
        amount=total_amount,
        currency=BINGO_CURRENCY,
        success_url=success_url,
        cancel_url=cancel_url,
        metadata={
            "user_id": current_user.id,
            "customer_email": current_user.email,
            "customer_name": current_user.name,
            "card_count": str(request.card_count),
            "card_ids": ",".join([card["id"] for card in selected_cards]),
            "game_id": current_game.id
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
        user_id=current_user.id,
        customer_email=current_user.email,
        customer_name=current_user.name,
        card_ids=[card["id"] for card in selected_cards],
        total_amount=total_amount,
        currency=BINGO_CURRENCY,
        stripe_session_id=session.session_id,
        payment_status="pending",
        game_id=current_game.id
    )
    
    await db.purchases.insert_one(purchase.model_dump())
    
    return {"checkout_url": session.url, "session_id": session.session_id}

@api_router.get("/purchase/status/{session_id}")
async def get_purchase_status(session_id: str, current_user: User = Depends(get_current_user)):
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
                
                # Update game total sales
                await db.games.update_one(
                    {"id": purchase["game_id"]},
                    {"$inc": {"total_sales": purchase["total_amount"]}}
                )
    
    return {
        "status": checkout_status.status,
        "payment_status": checkout_status.payment_status,
        "amount_total": checkout_status.amount_total,
        "currency": checkout_status.currency
    }

@api_router.get("/game/live-status")
async def get_live_game_status(current_user: User = Depends(get_current_user)):
    """Get live game status for clients"""
    current_game = await get_or_create_active_game()
    
    # Get user's cards for current game
    user_purchases = await db.purchases.find({
        "user_id": current_user.id,
        "game_id": current_game.id,
        "payment_status": "paid"
    }).to_list(1000)
    
    user_cards = []
    for purchase in user_purchases:
        cards = await db.bingo_cards.find({
            "id": {"$in": purchase["card_ids"]}
        }).to_list(1000)
        
        for card in cards:
            # Check for wins
            line_win = check_line_win(card["numbers"], current_game.drawn_numbers)
            full_card_win = check_full_card_win(card["numbers"], current_game.drawn_numbers)
            
            # Get actual winnings
            winner_line = await db.winners.find_one({
                "card_id": card["id"],
                "prize_type": "line"
            })
            winner_full = await db.winners.find_one({
                "card_id": card["id"],
                "prize_type": "full_card"
            })
            
            card["has_line_win"] = line_win
            card["has_full_card_win"] = full_card_win
            card["line_prize_won"] = winner_line["prize_amount"] if winner_line else 0.0
            card["full_card_prize_won"] = winner_full["prize_amount"] if winner_full else 0.0
        
        user_cards.extend(cards)
    
    # Get recent winners to show notifications
    recent_winners = await db.winners.find({
        "game_id": current_game.id
    }).sort("created_at", -1).limit(10).to_list(10)
    
    return {
        "game": current_game,
        "drawn_numbers": current_game.drawn_numbers,
        "user_cards": user_cards,
        "recent_winners": recent_winners,
        "total_numbers_drawn": len(current_game.drawn_numbers),
        "game_status": "completed" if current_game.is_completed else "active",
        "last_number": current_game.drawn_numbers[-1] if current_game.drawn_numbers else None
    }

@api_router.get("/user/cards")
async def get_user_cards(current_user: User = Depends(get_current_user)):
    """Get cards owned by current user"""
    purchases = await db.purchases.find({
        "user_id": current_user.id,
        "payment_status": "paid"
    }).to_list(1000)
    
    user_cards = []
    for purchase in purchases:
        cards = await db.bingo_cards.find({
            "id": {"$in": purchase["card_ids"]}
        }).to_list(1000)
        
        # Check for wins
        for card in cards:
            card_obj = BingoCard(**card)
            game = await db.games.find_one({"id": card["game_id"]})
            if game and game["drawn_numbers"]:
                # Check if won
                line_win = check_line_win(card_obj.numbers, game["drawn_numbers"])
                full_card_win = check_full_card_win(card_obj.numbers, game["drawn_numbers"])
                
                card["has_line_win"] = line_win
                card["has_full_card_win"] = full_card_win
                
                # Get actual winnings
                winner_line = await db.winners.find_one({
                    "card_id": card["id"],
                    "prize_type": "line"
                })
                winner_full = await db.winners.find_one({
                    "card_id": card["id"],
                    "prize_type": "full_card"
                })
                
                card["line_prize_won"] = winner_line["prize_amount"] if winner_line else 0.0
                card["full_card_prize_won"] = winner_full["prize_amount"] if winner_full else 0.0
            else:
                card["has_line_win"] = False
                card["has_full_card_win"] = False
                card["line_prize_won"] = 0.0
                card["full_card_prize_won"] = 0.0
        
        user_cards.extend(cards)
    
    return user_cards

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

# Admin Routes
@api_router.get("/admin/dashboard")
async def get_admin_dashboard(current_admin: User = Depends(get_current_admin_user)):
    """Get admin dashboard data"""
    current_game = await get_or_create_active_game()
    
    # Get sales data
    total_sales = current_game.total_sales
    cards_sold = await db.bingo_cards.count_documents({"game_id": current_game.id, "is_sold": True})
    cards_available = await db.bingo_cards.count_documents({"game_id": current_game.id, "is_sold": False})
    total_cards_generated = await db.bingo_cards.count_documents({"game_id": current_game.id})
    total_users = await db.users.count_documents({"is_admin": False})
    
    # Calculate prizes
    line_prize_pool, full_card_prize_pool = await calculate_prize_amounts(current_game.id)
    admin_profit = total_sales * (ADMIN_PROFIT_PERCENTAGE / 100)
    
    # Get detailed customer info with their cards
    sold_cards_with_customers = await db.bingo_cards.find({
        "game_id": current_game.id,
        "is_sold": True
    }).to_list(1000)
    
    # Get customer purchase details
    customers_with_cards = {}
    for card in sold_cards_with_customers:
        email = card["customer_email"]
        if email not in customers_with_cards:
            # Get customer info
            purchase = await db.purchases.find_one({
                "game_id": current_game.id,
                "customer_email": email,
                "payment_status": "paid"
            })
            if purchase:
                customers_with_cards[email] = {
                    "name": purchase["customer_name"],
                    "email": email,
                    "cards": [],
                    "total_paid": 0
                }
        
        if email in customers_with_cards:
            customers_with_cards[email]["cards"].append({
                "card_number": card["card_number"],
                "card_id": card["id"],
                "numbers": card["numbers"]
            })
    
    # Calculate total paid per customer
    purchases = await db.purchases.find({
        "game_id": current_game.id,
        "payment_status": "paid"
    }).to_list(1000)
    
    for purchase in purchases:
        email = purchase["customer_email"]
        if email in customers_with_cards:
            customers_with_cards[email]["total_paid"] += purchase["total_amount"]
    
    # Get winners info
    winners = await db.winners.find({"game_id": current_game.id}).to_list(1000)
    winners_detailed = []
    for winner in winners:
        card = await db.bingo_cards.find_one({"id": winner["card_id"]})
        if card:
            winners_detailed.append({
                "customer_name": winner["customer_name"],
                "customer_email": winner["customer_email"],
                "card_number": card["card_number"],
                "prize_type": winner["prize_type"],
                "prize_amount": winner["prize_amount"],
                "winning_numbers": winner["winning_numbers"]
            })
    
    # Get recent purchases
    recent_purchases = await db.purchases.find({
        "game_id": current_game.id,
        "payment_status": "paid"
    }).sort("created_at", -1).limit(10).to_list(10)
    
    return {
        "current_game": current_game,
        "stats": {
            "total_sales": total_sales,
            "cards_sold": cards_sold,
            "cards_available": cards_available,
            "total_cards_generated": total_cards_generated,
            "total_users": total_users,
            "line_prize_pool": line_prize_pool,
            "full_card_prize_pool": full_card_prize_pool,
            "admin_profit": admin_profit,
            "sales_percentage": (cards_sold / total_cards_generated * 100) if total_cards_generated > 0 else 0
        },
        "customers_with_cards": list(customers_with_cards.values()),
        "winners": winners_detailed,
        "recent_purchases": recent_purchases,
        "money_distribution": {
            "total_collected": total_sales,
            "line_prize_pool": line_prize_pool,
            "full_card_prize_pool": full_card_prize_pool,
            "admin_profit": admin_profit,
            "line_prize_percentage": 40,
            "full_card_prize_percentage": 60,
            "admin_profit_percentage": 20
        }
    }

@api_router.post("/admin/draw-number")
async def admin_draw_number(current_admin: User = Depends(get_current_admin_user)):
    """Draw the next number for current game (random)"""
    current_game = await get_or_create_active_game()
    
    if current_game.is_completed:
        raise HTTPException(status_code=400, detail="Game is already completed")
    
    # Get available numbers (1-90) that haven't been drawn
    drawn_numbers = current_game.drawn_numbers
    available_numbers = [i for i in range(1, 91) if i not in drawn_numbers]
    
    if not available_numbers:
        raise HTTPException(status_code=400, detail="All numbers have been drawn")
    
    # Draw random number
    new_number = random.choice(available_numbers)
    drawn_numbers.append(new_number)
    
    # Update game
    await db.games.update_one(
        {"id": current_game.id},
        {"$set": {"drawn_numbers": drawn_numbers}}
    )
    
    # Check for winners and auto-stop if needed
    winners_result = await check_for_winners_with_auto_stop(current_game.id, drawn_numbers)
    
    return {
        "drawn_number": new_number,
        "total_drawn": len(drawn_numbers),
        "new_winners": len(winners_result["new_winners"]),
        "winners": winners_result["new_winners"],
        "game_stopped": winners_result["game_stopped"],
        "game_paused": winners_result["game_paused"],
        "stop_reason": winners_result["stop_reason"],
        "winner_details": winners_result["winner_details"]
    }

@api_router.post("/admin/manual-draw")
async def admin_manual_draw(request: ManualDrawRequest, current_admin: User = Depends(get_current_admin_user)):
    """Manually input a specific number for the game"""
    current_game = await get_or_create_active_game()
    
    if current_game.is_completed:
        raise HTTPException(status_code=400, detail="Game is already completed")
    
    # Validate number
    if request.number < 1 or request.number > 90:
        raise HTTPException(status_code=400, detail="Number must be between 1 and 90")
    
    # Check if number already drawn
    if request.number in current_game.drawn_numbers:
        raise HTTPException(status_code=400, detail=f"Number {request.number} has already been drawn")
    
    # Add number to drawn numbers
    drawn_numbers = current_game.drawn_numbers
    drawn_numbers.append(request.number)
    
    # Update game
    await db.games.update_one(
        {"id": current_game.id},
        {"$set": {"drawn_numbers": drawn_numbers}}
    )
    
    # Check for winners and auto-stop if needed
    winners_result = await check_for_winners_with_auto_stop(current_game.id, drawn_numbers)
    
    return {
        "drawn_number": request.number,
        "total_drawn": len(drawn_numbers),
        "new_winners": len(winners_result["new_winners"]),
        "winners": winners_result["new_winners"],
        "game_stopped": winners_result["game_stopped"],
        "game_paused": winners_result["game_paused"],
        "stop_reason": winners_result["stop_reason"],
        "winner_details": winners_result["winner_details"]
    }

@api_router.post("/admin/take-cards")
async def admin_take_cards(request: AdminTakeCardsRequest, current_admin: User = Depends(get_current_admin_user)):
    """Admin takes cards directly without payment"""
    card_ids = request.card_ids
    if not card_ids or len(card_ids) > 50:
        raise HTTPException(status_code=400, detail="Must select between 1 and 50 cards")
    
    current_game = await get_or_create_active_game()
    
    # Check if cards are available
    cards = await db.bingo_cards.find({
        "id": {"$in": card_ids},
        "game_id": current_game.id,
        "is_sold": False
    }).to_list(100)
    
    if len(cards) != len(card_ids):
        raise HTTPException(status_code=400, detail="Some cards are not available")
    
    # Mark cards as taken by admin
    await db.bingo_cards.update_many(
        {"id": {"$in": card_ids}},
        {
            "$set": {
                "is_sold": True,
                "sold_at": datetime.now(timezone.utc),
                "customer_email": current_admin.email,
                "is_admin_card": True  # Special flag for admin cards
            }
        }
    )
    
    # Create a special "admin purchase" record
    admin_purchase = Purchase(
        user_id=current_admin.id,
        customer_email=current_admin.email,
        customer_name=current_admin.name,
        card_ids=card_ids,
        total_amount=0.0,  # No payment for admin
        currency=BINGO_CURRENCY,
        stripe_session_id="ADMIN_DIRECT",
        payment_status="admin_direct",
        game_id=current_game.id
    )
    
    await db.purchases.insert_one(admin_purchase.model_dump())
    
    return {
        "message": f"Admin successfully took {len(card_ids)} cards",
        "cards_taken": len(card_ids),
        "card_numbers": [card["card_number"] for card in cards]
    }

@api_router.get("/admin/available-cards")
async def admin_get_available_cards(page: int = 1, limit: int = 30, current_admin: User = Depends(get_current_admin_user)):
    """Get available cards for admin selection"""
    current_game = await get_or_create_active_game()
    
    # Calculate skip value for pagination
    skip = (page - 1) * limit
    max_limit = min(limit, 50)
    
    # Get total count for pagination info
    total_available = await db.bingo_cards.count_documents({
        "game_id": current_game.id,
        "is_sold": False
    })
    
    cards = await db.bingo_cards.find({
        "game_id": current_game.id,
        "is_sold": False
    }).skip(skip).limit(max_limit).to_list(max_limit)
    
    return {
        "cards": [BingoCard(**card) for card in cards],
        "total_available": total_available,
        "page": page,
        "limit": max_limit,
        "total_pages": (total_available + max_limit - 1) // max_limit
    }

@api_router.get("/admin/my-cards")
async def admin_get_my_cards(current_admin: User = Depends(get_current_admin_user)):
    """Get cards taken by admin"""
    current_game = await get_or_create_active_game()
    
    # Get admin's cards
    admin_cards_raw = await db.bingo_cards.find({
        "game_id": current_game.id,
        "customer_email": current_admin.email,
        "is_sold": True
    }).to_list(1000)
    
    admin_cards = []
    
    # Check for wins on admin cards
    for card_data in admin_cards_raw:
        # Convert to BingoCard object to handle serialization
        card = BingoCard(**card_data)
        
        # Check if won
        line_win = check_line_win(card.numbers, current_game.drawn_numbers)
        full_card_win = check_full_card_win(card.numbers, current_game.drawn_numbers)
        
        # Get actual winnings
        winner_line = await db.winners.find_one({
            "card_id": card.id,
            "prize_type": "line"
        })
        winner_full = await db.winners.find_one({
            "card_id": card.id,
            "prize_type": "full_card"
        })
        
        # Create serializable card dict
        card_dict = card.model_dump()
        card_dict["has_line_win"] = line_win
        card_dict["has_full_card_win"] = full_card_win
        card_dict["line_prize_won"] = winner_line["prize_amount"] if winner_line else 0.0
        card_dict["full_card_prize_won"] = winner_full["prize_amount"] if winner_full else 0.0
        
        admin_cards.append(card_dict)
    
    return {
        "admin_cards": admin_cards,
        "total_cards": len(admin_cards)
    }

@api_router.post("/admin/generate-more-cards")
async def admin_generate_more_cards(count: int, current_admin: User = Depends(get_current_admin_user)):
    """Generate additional cards for current game"""
    if count < 1 or count > 1000:
        raise HTTPException(status_code=400, detail="Count must be between 1 and 1000")
    
    current_game = await get_or_create_active_game()
    
    # Get current highest card number
    last_card = await db.bingo_cards.find({"game_id": current_game.id}).sort("card_number", -1).limit(1).to_list(1)
    start_number = 1
    if last_card:
        last_num = int(last_card[0]["card_number"].split("-")[1])
        start_number = last_num + 1
    
    # Generate new cards
    cards = []
    existing_cards_set = set()
    
    # Get existing cards to avoid duplicates
    existing_cards = await db.bingo_cards.find({"game_id": current_game.id}).to_list(10000)
    for card in existing_cards:
        card_signature = tuple(tuple(row) for row in card["numbers"])
        existing_cards_set.add(card_signature)
    
    for i in range(count):
        card_number = f"BINGO-{start_number + i:04d}"
        numbers = generate_unique_bingo_card(existing_cards_set)
        
        card = BingoCard(
            card_number=card_number,
            numbers=numbers,
            game_id=current_game.id
        )
        cards.append(card.model_dump())
    
    if cards:
        await db.bingo_cards.insert_many(cards)
    
    return {
        "message": f"Generated {count} additional cards successfully",
        "new_cards_generated": count,
        "starting_number": start_number,
        "ending_number": start_number + count - 1
    }

@api_router.post("/admin/pause-game")
async def admin_pause_game(current_admin: User = Depends(get_current_admin_user)):
    """Pause/unpause the current game"""
    current_game = await get_or_create_active_game()
    
    if current_game.is_completed:
        raise HTTPException(status_code=400, detail="Cannot pause a completed game")
    
    new_pause_state = not current_game.is_paused
    
    await db.games.update_one(
        {"id": current_game.id},
        {"$set": {"is_paused": new_pause_state}}
    )
    
    return {
        "message": f"Game {'paused' if new_pause_state else 'resumed'}",
        "is_paused": new_pause_state
    }

@api_router.post("/admin/restart-game")
async def admin_restart_game(current_admin: User = Depends(get_current_admin_user)):
    """Restart/create a new game (can be called at any time)"""
    current_game = await get_or_create_active_game()
    
    # Complete current game if it's not already completed
    if not current_game.is_completed:
        # Get all winners
        line_winners = await db.winners.find({"game_id": current_game.id, "prize_type": "line"}).to_list(1000)
        full_card_winners = await db.winners.find({"game_id": current_game.id, "prize_type": "full_card"}).to_list(1000)
        
        # Calculate final prize amounts
        line_prize_pool, full_card_prize_pool = await calculate_prize_amounts(current_game.id)
        
        # Distribute line prizes
        if line_winners:
            line_prize_per_winner = line_prize_pool / len(line_winners)
            for winner in line_winners:
                await db.winners.update_one(
                    {"id": winner["id"]},
                    {"$set": {"prize_amount": line_prize_per_winner}}
                )
        
        # Distribute full card prizes
        if full_card_winners:
            full_card_prize_per_winner = full_card_prize_pool / len(full_card_winners)
            for winner in full_card_winners:
                await db.winners.update_one(
                    {"id": winner["id"]},
                    {"$set": {"prize_amount": full_card_prize_per_winner}}
                )
        
        # Mark current game as completed
        await db.games.update_one(
            {"id": current_game.id},
            {
                "$set": {
                    "is_completed": True,
                    "is_active": False,
                    "finished_at": datetime.now(timezone.utc),
                    "line_prize_amount": line_prize_pool,
                    "full_card_prize_amount": full_card_prize_pool,
                    "admin_profit": current_game.total_sales * (ADMIN_PROFIT_PERCENTAGE / 100),
                    "line_winners_count": len(line_winners),
                    "full_card_winners_count": len(full_card_winners)
                }
            }
        )
    
    # Create new game with zero numbers drawn - FORCE CLEAN START
    new_game_name = f"Partida {datetime.now().strftime('%Y%m%d-%H%M')}"
    new_game = Game(
        name=new_game_name,
        drawn_numbers=[],  # ALWAYS start with empty list
        is_active=True,
        is_completed=False,
        is_paused=False,  # Start unpaused
        total_sales=0.0,
        line_prize_amount=0.0,
        full_card_prize_amount=0.0,
        admin_profit=0.0,
        line_winners_count=0,
        full_card_winners_count=0
    )
    
    # Insert with explicit empty drawn_numbers
    game_dict = new_game.model_dump()
    game_dict["drawn_numbers"] = []  # Double ensure it's empty
    await db.games.insert_one(game_dict)
    
    # Generate cards for new game
    await generate_cards_for_game(new_game.id, TOTAL_CARDS)
    
    return {
        "message": "New game created successfully - CLEAN START",
        "old_game_id": current_game.id,
        "new_game_id": new_game.id,
        "new_game_name": new_game_name,
        "cards_generated": TOTAL_CARDS,
        "numbers_drawn": 0,  # Confirm zero numbers drawn
        "drawn_numbers": []  # Show empty array
    }

@api_router.post("/admin/complete-game")
async def admin_complete_game(current_admin: User = Depends(get_current_admin_user)):
    """Complete current game and distribute prizes"""
    current_game = await get_or_create_active_game()
    
    # Get all winners
    line_winners = await db.winners.find({"game_id": current_game.id, "prize_type": "line"}).to_list(1000)
    full_card_winners = await db.winners.find({"game_id": current_game.id, "prize_type": "full_card"}).to_list(1000)
    
    # Calculate final prize amounts
    line_prize_pool, full_card_prize_pool = await calculate_prize_amounts(current_game.id)
    
    # Distribute line prizes
    if line_winners:
        line_prize_per_winner = line_prize_pool / len(line_winners)
        for winner in line_winners:
            await db.winners.update_one(
                {"id": winner["id"]},
                {"$set": {"prize_amount": line_prize_per_winner}}
            )
    
    # Distribute full card prizes
    if full_card_winners:
        full_card_prize_per_winner = full_card_prize_pool / len(full_card_winners)
        for winner in full_card_winners:
            await db.winners.update_one(
                {"id": winner["id"]},
                {"$set": {"prize_amount": full_card_prize_per_winner}}
            )
    
    # Update game as completed
    await db.games.update_one(
        {"id": current_game.id},
        {
            "$set": {
                "is_completed": True,
                "is_active": False,
                "finished_at": datetime.now(timezone.utc),
                "line_prize_amount": line_prize_pool,
                "full_card_prize_amount": full_card_prize_pool,
                "admin_profit": current_game.total_sales * (ADMIN_PROFIT_PERCENTAGE / 100),
                "line_winners_count": len(line_winners),
                "full_card_winners_count": len(full_card_winners)
            }
        }
    )
    
    return {
        "message": "Game completed successfully",
        "line_winners": len(line_winners),
        "full_card_winners": len(full_card_winners),
        "line_prize_pool": line_prize_pool,
        "full_card_prize_pool": full_card_prize_pool,
        "line_prize_per_winner": line_prize_pool / len(line_winners) if line_winners else 0,
        "full_card_prize_per_winner": full_card_prize_pool / len(full_card_winners) if full_card_winners else 0
    }

async def check_for_winners_with_auto_stop(game_id: str, drawn_numbers: List[int]) -> dict:
    """Check for winners and auto-pause/stop game as needed"""
    winners = []
    game_paused = False
    game_stopped = False
    stop_reason = ""
    winner_details = []
    
    # Get all sold cards for this game
    sold_cards = await db.bingo_cards.find({"game_id": game_id, "is_sold": True}).to_list(1000)
    
    line_winners = []
    full_card_winners = []
    
    for card_data in sold_cards:
        card = BingoCard(**card_data)
        
        # Get user info
        purchase = await db.purchases.find_one({"card_ids": {"$in": [card.id]}, "payment_status": "paid"})
        if not purchase:
            continue
        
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
                    user_id=purchase["user_id"],
                    customer_email=purchase["customer_email"],
                    customer_name=purchase["customer_name"],
                    prize_type="line",
                    prize_amount=0.0,  # Will be calculated when game completes
                    winning_numbers=drawn_numbers.copy()
                )
                await db.winners.insert_one(winner.model_dump())
                winners.append(winner)
                line_winners.append({
                    "customer_name": purchase["customer_name"],
                    "customer_email": purchase["customer_email"],
                    "card_number": card.card_number,
                    "card_id": card.id,
                    "prize_type": "line",
                    "numbers": card.numbers
                })
        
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
                    user_id=purchase["user_id"],
                    customer_email=purchase["customer_email"],
                    customer_name=purchase["customer_name"],
                    prize_type="full_card",
                    prize_amount=0.0,  # Will be calculated when game completes
                    winning_numbers=drawn_numbers.copy()
                )
                await db.winners.insert_one(winner.model_dump())
                winners.append(winner)
                full_card_winners.append({
                    "customer_name": purchase["customer_name"],
                    "customer_email": purchase["customer_email"],
                    "card_number": card.card_number,
                    "card_id": card.id,
                    "prize_type": "full_card",
                    "numbers": card.numbers
                })
    
    # Auto-pause/stop logic
    if full_card_winners:
        # Full card winners stop the game completely
        game_stopped = True
        stop_reason = "full_card"
        winner_details = full_card_winners
        
        # Mark game as completed
        await db.games.update_one(
            {"id": game_id},
            {"$set": {"is_completed": True, "finished_at": datetime.now(timezone.utc)}}
        )
        
    elif line_winners and len(line_winners) >= 1:
        # Line winners pause the game but don't complete it
        game_paused = True
        stop_reason = "line"
        winner_details = line_winners
        
        # Don't mark as completed, just notify
    
    return {
        "new_winners": winners,
        "game_paused": game_paused,
        "game_stopped": game_stopped,
        "stop_reason": stop_reason,
        "winner_details": winner_details,
        "line_winners_count": len(line_winners),
        "full_card_winners_count": len(full_card_winners)
    }

async def check_for_winners(game_id: str, drawn_numbers: List[int]) -> List[Winner]:
    """Check for winners after drawing a number (legacy function)"""
    result = await check_for_winners_with_auto_stop(game_id, drawn_numbers)
    return result["new_winners"]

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