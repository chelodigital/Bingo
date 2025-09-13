import { useState, useEffect, createContext, useContext } from "react";
import "./App.css";
import { BrowserRouter, Routes, Route, Navigate, useNavigate } from "react-router-dom";
import axios from "axios";
import { Button } from "./components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./components/ui/card";
import { Input } from "./components/ui/input";
import { Label } from "./components/ui/label";
import { Badge } from "./components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./components/ui/tabs";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "./components/ui/dialog";
import { Alert, AlertDescription } from "./components/ui/alert";
import { Separator } from "./components/ui/separator";
import { Switch } from "./components/ui/switch";
import { Users, CreditCard, Trophy, Play, Shuffle, LogOut, User, Shield, DollarSign, Target, Gift } from "lucide-react";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;
const BINGO_PRICE = 5.0; // Price per bingo card in EUR

// Auth Context
const AuthContext = createContext();

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(localStorage.getItem('token'));
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (token) {
      axios.defaults.headers.common['Authorization'] = `Bearer ${token}`;
      fetchUserProfile();
    } else {
      setLoading(false);
    }
  }, [token]);

  const fetchUserProfile = async () => {
    try {
      const response = await axios.get(`${API}/auth/me`);
      setUser(response.data);
    } catch (error) {
      console.error('Error fetching user profile:', error);
      // Don't logout immediately, might be a temporary error
      setUser(null);
      setToken(null);
      localStorage.removeItem('token');
      delete axios.defaults.headers.common['Authorization'];
    } finally {
      setLoading(false);
    }
  };

  const login = async (email, password, navigate) => {
    try {
      const response = await axios.post(`${API}/auth/login`, { email, password });
      const { access_token, user: userData } = response.data;
      
      setToken(access_token);
      setUser(userData);
      localStorage.setItem('token', access_token);
      axios.defaults.headers.common['Authorization'] = `Bearer ${access_token}`;
      
      // Auto-redirect based on user type
      if (userData.is_admin && navigate) {
        navigate('/admin');
      } else if (navigate) {
        navigate('/game');
      }
      
      return { success: true };
    } catch (error) {
      return { 
        success: false, 
        error: error.response?.data?.detail || 'Error al iniciar sesión' 
      };
    }
  };

  const register = async (email, name, password) => {
    try {
      const response = await axios.post(`${API}/auth/register`, { email, name, password });
      const { access_token, user: userData } = response.data;
      
      setToken(access_token);
      setUser(userData);
      localStorage.setItem('token', access_token);
      axios.defaults.headers.common['Authorization'] = `Bearer ${access_token}`;
      
      return { success: true };
    } catch (error) {
      return { 
        success: false, 
        error: error.response?.data?.detail || 'Error al registrarse' 
      };
    }
  };

  const logout = () => {
    setUser(null);
    setToken(null);
    localStorage.removeItem('token');
    delete axios.defaults.headers.common['Authorization'];
  };

  const value = {
    user,
    token,
    loading,
    login,
    register,
    logout
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

const BingoCardDisplay = ({ numbers, cardNumber, isSelected = false, onClick = null, hasLineWin = false, hasFullCardWin = false, linePrize = 0, fullCardPrize = 0, drawnNumbers = [], isLive = false }) => {
  const totalPrize = linePrize + fullCardPrize;
  
  return (
    <div 
      className={`bg-white border-2 rounded-lg p-4 transition-all relative ${
        onClick ? 'cursor-pointer' : ''
      } ${
        isSelected ? 'border-emerald-500 shadow-lg' : 'border-gray-200 hover:border-emerald-300'
      } ${
        hasLineWin || hasFullCardWin ? 'ring-4 ring-yellow-300 shadow-xl' : ''
      }`}
      onClick={onClick}
    >
      {(hasLineWin || hasFullCardWin) && (
        <div className="absolute -top-2 -right-2 z-10">
          <Badge className="bg-yellow-500 text-yellow-900 font-bold animate-pulse">
            ¡GANADOR! €{totalPrize.toFixed(2)}
          </Badge>
        </div>
      )}
      
      <div className="text-center mb-3">
        <Badge variant="outline" className="font-bold text-emerald-700">
          {cardNumber}
        </Badge>
        {(hasLineWin || hasFullCardWin) && (
          <div className="mt-1 text-xs">
            {hasLineWin && <div className="text-blue-600 font-bold">🏆 Línea: €{linePrize.toFixed(2)}</div>}
            {hasFullCardWin && <div className="text-purple-600 font-bold">🎉 Cartón: €{fullCardPrize.toFixed(2)}</div>}
          </div>
        )}
      </div>
      
      <div className="grid grid-cols-9 gap-1 text-xs">
        {numbers.map((row, rowIndex) => 
          row.map((number, colIndex) => {
            const isDrawn = isLive && drawnNumbers.includes(number) && number !== 0;
            return (
              <div
                key={`${rowIndex}-${colIndex}`}
                className={`h-8 w-8 flex items-center justify-center border border-gray-300 rounded text-center font-semibold transition-all ${
                  number === 0 
                    ? 'bg-gray-100' 
                    : isDrawn 
                      ? 'bg-yellow-400 text-yellow-900 shadow-lg transform scale-105 font-bold animate-pulse' 
                      : 'bg-emerald-50 text-emerald-800'
                }`}
              >
                {number === 0 ? '' : number}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};

const LoginForm = () => {
  const [isLogin, setIsLogin] = useState(true);
  const [formData, setFormData] = useState({ email: '', name: '', password: '' });
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const { login, register } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');

    try {
      const result = isLogin 
        ? await login(formData.email, formData.password, navigate)
        : await register(formData.email, formData.name, formData.password);

      if (!result.success) {
        setError(result.error);
      } else {
        // Success - redirect to main page
        console.log('Login/Register successful');
        navigate('/');
      }
    } catch (err) {
      console.error('Submit error:', err);
      setError('Error de conexión');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-emerald-50 to-teal-100 flex items-center justify-center p-4">
      <Card className="w-full max-w-md">
        <CardHeader className="text-center">
          <CardTitle className="text-2xl">
            🎱 Lotería Bingo Español
          </CardTitle>
          <CardDescription>
            {isLogin ? 'Inicia sesión en tu cuenta' : 'Crea tu cuenta nueva'}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            {error && (
              <Alert className="border-red-200 bg-red-50">
                <AlertDescription className="text-red-700">{error}</AlertDescription>
              </Alert>
            )}
            
            <div>
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                value={formData.email}
                onChange={(e) => setFormData({...formData, email: e.target.value})}
                required
              />
            </div>
            
            {!isLogin && (
              <div>
                <Label htmlFor="name">Nombre</Label>
                <Input
                  id="name"
                  type="text"
                  value={formData.name}
                  onChange={(e) => setFormData({...formData, name: e.target.value})}
                  required
                />
              </div>
            )}
            
            <div>
              <Label htmlFor="password">Contraseña</Label>
              <Input
                id="password"
                type="password"
                value={formData.password}
                onChange={(e) => setFormData({...formData, password: e.target.value})}
                required
              />
            </div>
            
            <Button 
              type="submit" 
              className="w-full bg-emerald-600 hover:bg-emerald-700"
              disabled={loading}
            >
              {loading ? 'Procesando...' : (isLogin ? 'Iniciar Sesión' : 'Registrarse')}
            </Button>
          </form>
          
          <div className="mt-4 text-center">
            <button
              type="button"
              className="text-emerald-600 hover:text-emerald-700 text-sm"
              onClick={() => setIsLogin(!isLogin)}
            >
              {isLogin ? '¿No tienes cuenta? Regístrate' : '¿Ya tienes cuenta? Inicia sesión'}
            </button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

const GameInstructions = () => {
  const [instructions, setInstructions] = useState(null);

  useEffect(() => {
    fetchInstructions();
  }, []);

  const fetchInstructions = async () => {
    try {
      const response = await axios.get(`${API}/game/instructions`);
      setInstructions(response.data);
    } catch (error) {
      console.error('Error fetching instructions:', error);
    }
  };

  if (!instructions) return null;

  return (
    <Card className="mb-6">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Target className="h-5 w-5" />
          {instructions.title}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-4">
          <div>
            <h4 className="font-semibold mb-2">Reglas del Juego:</h4>
            <ul className="text-sm space-y-1">
              {instructions.rules.map((rule, index) => (
                <li key={index} className="text-gray-700">{rule}</li>
              ))}
            </ul>
          </div>
          
          <Separator />
          
          <div>
            <h4 className="font-semibold mb-2">Distribución de Premios:</h4>
            <div className="grid md:grid-cols-3 gap-4 text-sm">
              <div className="p-3 bg-blue-50 rounded-lg">
                <strong>Premio de Línea</strong>
                <p className="text-blue-700">{instructions.prize_distribution.line_prize}</p>
              </div>
              <div className="p-3 bg-purple-50 rounded-lg">
                <strong>Premio Principal</strong>
                <p className="text-purple-700">{instructions.prize_distribution.full_card_prize}</p>
              </div>
              <div className="p-3 bg-gray-50 rounded-lg">
                <strong>Comisión</strong>
                <p className="text-gray-700">{instructions.prize_distribution.admin_commission}</p>
              </div>
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  );
};

const GameStats = () => {
  const [stats, setStats] = useState(null);

  useEffect(() => {
    fetchStats();
    const interval = setInterval(fetchStats, 30000); // Update every 30 seconds
    return () => clearInterval(interval);
  }, []);

  const fetchStats = async () => {
    try {
      const response = await axios.get(`${API}/game/stats`);
      setStats(response.data);
    } catch (error) {
      console.error('Error fetching stats:', error);
    }
  };

  if (!stats) return null;

  return (
    <div className="grid md:grid-cols-4 gap-4 mb-6">
      <Card>
        <CardContent className="p-4">
          <div className="flex items-center gap-2">
            <CreditCard className="h-4 w-4 text-blue-600" />
            <div>
              <p className="text-sm text-gray-600">Cartones Vendidos</p>
              <p className="text-xl font-bold text-blue-600">{stats.cards_sold}</p>
            </div>
          </div>
        </CardContent>
      </Card>
      
      <Card>
        <CardContent className="p-4">
          <div className="flex items-center gap-2">
            <DollarSign className="h-4 w-4 text-green-600" />
            <div>
              <p className="text-sm text-gray-600">Total Recaudado</p>
              <p className="text-xl font-bold text-green-600">€{stats.total_sales.toFixed(2)}</p>
            </div>
          </div>
        </CardContent>
      </Card>
      
      <Card>
        <CardContent className="p-4">
          <div className="flex items-center gap-2">
            <Trophy className="h-4 w-4 text-yellow-600" />
            <div>
              <p className="text-sm text-gray-600">Premio Línea</p>
              <p className="text-xl font-bold text-yellow-600">€{stats.line_prize_pool.toFixed(2)}</p>
            </div>
          </div>
        </CardContent>
      </Card>
      
      <Card>
        <CardContent className="p-4">
          <div className="flex items-center gap-2">
            <Gift className="h-4 w-4 text-purple-600" />
            <div>
              <p className="text-sm text-gray-600">Premio Principal</p>
              <p className="text-xl font-bold text-purple-600">€{stats.full_card_prize_pool.toFixed(2)}</p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

const ClientGameView = () => {
  const [gameStatus, setGameStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const { user } = useAuth();

  useEffect(() => {
    fetchGameStatus();
    const interval = setInterval(fetchGameStatus, 3000); // Update every 3 seconds
    return () => clearInterval(interval);
  }, []);

  const fetchGameStatus = async () => {
    try {
      const response = await axios.get(`${API}/game/live-status`);
      setGameStatus(response.data);
    } catch (error) {
      console.error('Error fetching game status:', error);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-emerald-50 to-teal-100 flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin w-8 h-8 border-4 border-emerald-600 border-t-transparent rounded-full mx-auto mb-4"></div>
          <p>Cargando estado del juego...</p>
        </div>
      </div>
    );
  }

  if (!gameStatus) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-emerald-50 to-teal-100 flex items-center justify-center">
        <p>Error al cargar el juego</p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-emerald-50 to-teal-100">
      <div className="container mx-auto px-4 py-8">
        <div className="text-center mb-8">
          <h1 className="text-4xl font-bold text-emerald-800 mb-4">
            🎱 {gameStatus.game.name}
          </h1>
          <p className="text-emerald-600 text-lg">
            ¡Bienvenido {user?.name}! Sigue el juego en vivo
          </p>
        </div>

        {/* Números Sorteados */}
        <Card className="mb-8">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              🎯 Números Sorteados ({gameStatus.total_numbers_drawn}/90)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-10 gap-2 mb-4">
              {Array.from({length: 90}, (_, i) => i + 1).map(num => (
                <div
                  key={num}
                  className={`h-10 w-10 flex items-center justify-center rounded-full font-bold text-sm ${
                    gameStatus.drawn_numbers.includes(num)
                      ? 'bg-yellow-400 text-yellow-900 shadow-lg transform scale-110'
                      : 'bg-gray-200 text-gray-500'
                  }`}
                >
                  {num}
                </div>
              ))}
            </div>
            
            {gameStatus.last_number && (
              <div className="text-center">
                <div className="inline-block bg-red-500 text-white text-3xl font-bold rounded-full h-20 w-20 flex items-center justify-center shadow-lg animate-pulse">
                  {gameStatus.last_number}
                </div>
                <p className="mt-2 text-lg font-semibold text-red-600">Último número sorteado</p>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Mis Cartones */}
        <Card>
          <CardHeader>
            <CardTitle>🎫 Mis Cartones ({gameStatus.user_cards.length})</CardTitle>
          </CardHeader>
          <CardContent>
            {gameStatus.user_cards.length === 0 ? (
              <div className="text-center py-8">
                <p className="text-gray-500 mb-4">No tienes cartones en esta partida</p>
                <Button 
                  onClick={() => window.location.href = '/buy-cards'}
                  className="bg-emerald-600 hover:bg-emerald-700"
                >
                  Comprar Cartones
                </Button>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
                {gameStatus.user_cards.map((card) => (
                  <BingoCardDisplay
                    key={card.id}
                    numbers={card.numbers}
                    cardNumber={card.card_number}
                    hasLineWin={card.has_line_win}
                    hasFullCardWin={card.has_full_card_win}
                    linePrize={card.line_prize_won}
                    fullCardPrize={card.full_card_prize_won}
                    drawnNumbers={gameStatus.drawn_numbers}
                    isLive={true}
                  />
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Estado del Juego */}
        <Card className="mt-8">
          <CardHeader>
            <CardTitle>📊 Estado del Juego</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid md:grid-cols-3 gap-4">
              <div className="text-center p-4 bg-blue-50 rounded-lg">
                <p className="text-2xl font-bold text-blue-600">{gameStatus.total_numbers_drawn}</p>
                <p className="text-sm text-gray-600">Números Sorteados</p>
              </div>
              <div className="text-center p-4 bg-green-50 rounded-lg">
                <p className="text-2xl font-bold text-green-600">
                  {gameStatus.game_status === 'completed' ? 'Finalizado' : 'En Vivo'}
                </p>
                <p className="text-sm text-gray-600">Estado</p>
              </div>
              <div className="text-center p-4 bg-purple-50 rounded-lg">
                <p className="text-2xl font-bold text-purple-600">{gameStatus.recent_winners.length}</p>
                <p className="text-sm text-gray-600">Ganadores</p>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

const HomePage = () => {
  const [availableCards, setAvailableCards] = useState([]);
  const [selectedCards, setSelectedCards] = useState([]);
  const [cardCount, setCardCount] = useState(1);
  const [isRandom, setIsRandom] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalAvailable, setTotalAvailable] = useState(0);
  const { user } = useAuth();

  useEffect(() => {
    if (isRandom) {
      fetchRandomCards();
    } else {
      fetchAvailableCards();
    }
  }, [isRandom, cardCount, currentPage]);

  const fetchAvailableCards = async (page = currentPage) => {
    try {
      const response = await axios.get(`${API}/cards/available?page=${page}&limit=60`);
      setAvailableCards(response.data.cards || response.data);
      setTotalPages(response.data.total_pages || 1);
      setTotalAvailable(response.data.total_available || response.data.length);
      setSelectedCards([]);
    } catch (error) {
      console.error("Error fetching cards:", error);
      setError("Error al cargar los cartones disponibles");
    }
  };

  const fetchRandomCards = async () => {
    if (cardCount > 200) {
      setError("Máximo 200 cartones por compra");
      return;
    }
    
    try {
      const response = await axios.get(`${API}/cards/random/${cardCount}`);
      setAvailableCards(response.data);
      setSelectedCards(response.data); // Auto-select random cards
    } catch (error) {
      console.error("Error fetching random cards:", error);
      setError("Error al cargar cartones aleatorios: " + (error.response?.data?.detail || "Error desconocido"));
    }
  };

  const toggleCardSelection = (card) => {
    if (isRandom) return; // Can't manually select in random mode
    
    setSelectedCards(prev => {
      const isSelected = prev.find(c => c.id === card.id);
      if (isSelected) {
        return prev.filter(c => c.id !== card.id);
      } else if (prev.length < 200) {  // Increased limit
        return [...prev, card];
      } else {
        setError("Máximo 200 cartones por compra");
      }
      return prev;
    });
  };

  const handlePurchase = async () => {
    setIsLoading(true);
    setError("");

    try {
      const hostUrl = window.location.origin;
      const response = await axios.post(`${API}/purchase/create`, {
        card_count: isRandom ? cardCount : selectedCards.length,
        host_url: hostUrl,
        is_random: isRandom
      });

      // Redirect to Stripe checkout
      window.location.href = response.data.checkout_url;
    } catch (error) {
      console.error("Error creating purchase:", error);
      setError("Error al procesar la compra: " + (error.response?.data?.detail || "Error desconocido"));
    } finally {
      setIsLoading(false);
    }
  };

  const cardsToShow = isRandom ? selectedCards : availableCards.slice(0, 30);
  const totalPrice = isRandom ? cardCount * BINGO_PRICE : selectedCards.length * BINGO_PRICE;

  return (
    <div className="min-h-screen bg-gradient-to-br from-emerald-50 to-teal-100">
      <div className="container mx-auto px-4 py-8">
        <div className="text-center mb-8">
          <h1 className="text-4xl font-bold text-emerald-800 mb-4">
            🎱 Lotería Bingo Español
          </h1>
          <p className="text-emerald-600 text-lg">
            ¡Bienvenido {user?.name}! Selecciona tus cartones y participa
          </p>
        </div>

        <GameStats />
        <GameInstructions />

        {error && (
          <Alert className="mb-6 border-red-200 bg-red-50">
            <AlertDescription className="text-red-700">{error}</AlertDescription>
          </Alert>
        )}

        <div className="grid lg:grid-cols-4 gap-8">
          {/* Card Selection */}
          <div className="lg:col-span-3">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <CreditCard className="h-5 w-5" />
                  Selección de Cartones
                </CardTitle>
                <CardDescription>
                  {isRandom ? 'Cartones seleccionados aleatoriamente' : 'Haz clic en los cartones que desees comprar'}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="mb-4 flex items-center gap-4">
                  <div className="flex items-center space-x-2">
                    <Switch
                      id="random-mode"
                      checked={isRandom}
                      onCheckedChange={setIsRandom}
                    />
                    <Label htmlFor="random-mode">Selección Aleatoria</Label>
                  </div>
                  
                  {isRandom && (
                    <div className="flex items-center gap-2">
                      <Label htmlFor="card-count">Cantidad:</Label>
                      <Input
                        id="card-count"
                        type="number"
                        min="1"
                        max="200"
                        value={cardCount}
                        onChange={(e) => setCardCount(parseInt(e.target.value) || 1)}
                        className="w-24"
                      />
                      <span className="text-sm text-gray-600">(máx. 200)</span>
                    </div>
                  )}
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                  {cardsToShow.map((card) => (
                    <BingoCardDisplay
                      key={card.id}
                      numbers={card.numbers}
                      cardNumber={card.card_number}
                      isSelected={isRandom || selectedCards.find(c => c.id === card.id)}
                      onClick={() => toggleCardSelection(card)}
                    />
                  ))}
                </div>
                
                {/* Pagination Controls */}
                {!isRandom && totalPages > 1 && (
                  <div className="flex justify-center items-center gap-4 mt-6">
                    <Button
                      variant="outline"
                      onClick={() => {
                        setCurrentPage(prev => Math.max(1, prev - 1));
                      }}
                      disabled={currentPage === 1}
                    >
                      Anterior
                    </Button>
                    
                    <span className="text-sm text-gray-600">
                      Página {currentPage} de {totalPages} ({totalAvailable} cartones disponibles)
                    </span>
                    
                    <Button
                      variant="outline"
                      onClick={() => {
                        setCurrentPage(prev => Math.min(totalPages, prev + 1));
                      }}
                      disabled={currentPage === totalPages}
                    >
                      Siguiente
                    </Button>
                  </div>
                )}
                
                {cardsToShow.length === 0 && (
                  <div className="text-center py-8 text-gray-500">
                    No hay cartones disponibles en este momento.
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          {/* Purchase Form */}
          <div>
            <Card className="sticky top-4">
              <CardHeader>
                <CardTitle>Finalizar Compra</CardTitle>
                <CardDescription>
                  {isRandom ? cardCount : selectedCards.length} cartón{(isRandom ? cardCount : selectedCards.length) !== 1 ? 'es' : ''} seleccionado{(isRandom ? cardCount : selectedCards.length) !== 1 ? 's' : ''}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="p-3 bg-blue-50 rounded-lg">
                  <p className="text-sm text-blue-700 font-semibold">Usuario:</p>
                  <p className="text-blue-800">{user?.name}</p>
                  <p className="text-blue-600 text-sm">{user?.email}</p>
                </div>

                <Separator />

                <div className="space-y-2">
                  <div className="flex justify-between">
                    <span>Cartones:</span>
                    <span>{isRandom ? cardCount : selectedCards.length}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Precio por cartón:</span>
                    <span>€5.00</span>
                  </div>
                  <div className="flex justify-between font-bold text-lg">
                    <span>Total:</span>
                    <span>€{totalPrice.toFixed(2)}</span>
                  </div>
                  {totalAvailable > 0 && (
                    <div className="text-xs text-gray-600 pt-2 border-t">
                      {totalAvailable} cartones disponibles en total
                    </div>
                  )}
                </div>

                <Button
                  onClick={handlePurchase}
                  disabled={(isRandom ? cardCount === 0 : selectedCards.length === 0) || isLoading}
                  className="w-full bg-emerald-600 hover:bg-emerald-700"
                  size="lg"
                >
                  {isLoading ? "Procesando..." : `Comprar por €${totalPrice.toFixed(2)}`}
                </Button>
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </div>
  );
};

const UserDashboard = () => {
  const [userCards, setUserCards] = useState([]);
  const [loading, setLoading] = useState(true);
  const { user } = useAuth();

  useEffect(() => {
    fetchUserCards();
  }, []);

  const fetchUserCards = async () => {
    try {
      const response = await axios.get(`${API}/user/cards`);
      setUserCards(response.data);
    } catch (error) {
      console.error('Error fetching user cards:', error);
    } finally {
      setLoading(false);
    }
  };

  const totalWinnings = userCards.reduce((sum, card) => 
    sum + (card.line_prize_won || 0) + (card.full_card_prize_won || 0), 0
  );

  const winningCards = userCards.filter(card => 
    card.has_line_win || card.has_full_card_win
  );

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full mx-auto mb-4"></div>
          <p>Cargando tus cartones...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100">
      <div className="container mx-auto px-4 py-8">
        <div className="text-center mb-8">
          <h1 className="text-4xl font-bold text-blue-800 mb-4">
            🏆 Mi Dashboard
          </h1>
          <p className="text-blue-600 text-lg">
            Bienvenido {user?.name}, aquí tienes tus cartones y premios
          </p>
        </div>

        {/* Stats Cards */}
        <div className="grid md:grid-cols-4 gap-6 mb-8">
          <Card>
            <CardContent className="p-4">
              <div className="text-center">
                <CreditCard className="h-8 w-8 text-blue-600 mx-auto mb-2" />
                <p className="text-2xl font-bold text-blue-600">{userCards.length}</p>
                <p className="text-sm text-gray-600">Cartones Comprados</p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="p-4">
              <div className="text-center">
                <Trophy className="h-8 w-8 text-yellow-600 mx-auto mb-2" />
                <p className="text-2xl font-bold text-yellow-600">{winningCards.length}</p>
                <p className="text-sm text-gray-600">Cartones Ganadores</p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="p-4">
              <div className="text-center">
                <Gift className="h-8 w-8 text-green-600 mx-auto mb-2" />
                <p className="text-2xl font-bold text-green-600">€{totalWinnings.toFixed(2)}</p>
                <p className="text-sm text-gray-600">Total Ganado</p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="p-4">
              <div className="text-center">
                <DollarSign className="h-8 w-8 text-purple-600 mx-auto mb-2" />
                <p className="text-2xl font-bold text-purple-600">€{(userCards.length * 5).toFixed(2)}</p>
                <p className="text-sm text-gray-600">Total Invertido</p>
              </div>
            </CardContent>
          </Card>
        </div>

        {/* User Cards */}
        <Card>
          <CardHeader>
            <CardTitle>Mis Cartones</CardTitle>
            <CardDescription>
              Todos tus cartones comprados y su estado actual
            </CardDescription>
          </CardHeader>
          <CardContent>
            {userCards.length === 0 ? (
              <div className="text-center py-8">
                <p className="text-gray-500 mb-4">No tienes cartones comprados aún</p>
                <Button className="bg-blue-600 hover:bg-blue-700">
                  Comprar Cartones
                </Button>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                {userCards.map((card) => (
                  <BingoCardDisplay
                    key={card.id}
                    numbers={card.numbers}
                    cardNumber={card.card_number}
                    hasLineWin={card.has_line_win}
                    hasFullCardWin={card.has_full_card_win}
                    linePrize={card.line_prize_won || 0}
                    fullCardPrize={card.full_card_prize_won || 0}
                  />
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

const AdminPanel = () => {
  const [dashboardData, setDashboardData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [drawingNumber, setDrawingNumber] = useState(false);
  const [manualNumber, setManualNumber] = useState("");
  const [gameNotification, setGameNotification] = useState(null);
  const [availableCards, setAvailableCards] = useState([]);
  const [selectedCards, setSelectedCards] = useState([]);
  const [adminCards, setAdminCards] = useState([]);
  const [showCardSelection, setShowCardSelection] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const { user } = useAuth();

  useEffect(() => {
    fetchDashboardData();
    fetchAdminCards();
  }, []);

  const fetchDashboardData = async () => {
    try {
      const response = await axios.get(`${API}/admin/dashboard`);
      setDashboardData(response.data);
    } catch (error) {
      console.error('Error fetching dashboard data:', error);
    } finally {
      setLoading(false);
    }
  };

  const fetchAvailableCards = async () => {
    try {
      const response = await axios.get(`${API}/admin/available-cards?limit=30`);
      setAvailableCards(response.data.cards);
    } catch (error) {
      console.error('Error fetching available cards:', error);
    }
  };

  const fetchAdminCards = async () => {
    try {
      const response = await axios.get(`${API}/admin/my-cards`);
      setAdminCards(response.data.admin_cards);
    } catch (error) {
      console.error('Error fetching admin cards:', error);
    }
  };

  const drawNumber = async () => {
    setDrawingNumber(true);
    try {
      const response = await axios.post(`${API}/admin/draw-number`);
      handleGameResponse(response.data);
      fetchDashboardData(); // Refresh data
    } catch (error) {
      console.error('Error drawing number:', error);
      alert('Error al sortear número: ' + (error.response?.data?.detail || 'Error desconocido'));
    } finally {
      setDrawingNumber(false);
    }
  };

  const drawManualNumber = async () => {
    const number = parseInt(manualNumber);
    if (!number || number < 1 || number > 90) {
      alert('Por favor ingresa un número válido entre 1 y 90');
      return;
    }

    setDrawingNumber(true);
    try {
      const response = await axios.post(`${API}/admin/manual-draw`, {
        game_id: dashboardData?.current_game?.id,
        number: number
      });
      
      handleGameResponse(response.data);
      setManualNumber("");
      fetchDashboardData(); // Refresh data
    } catch (error) {
      console.error('Error drawing manual number:', error);
      alert('Error al ingresar número: ' + (error.response?.data?.detail || 'Error desconocido'));
    } finally {
      setDrawingNumber(false);
    }
  };

  const pauseGame = async () => {
    try {
      const response = await axios.post(`${API}/admin/pause-game`);
      setIsPaused(response.data.is_paused);
      alert(response.data.message);
      fetchDashboardData();
    } catch (error) {
      console.error('Error pausing game:', error);
      alert('Error al pausar/reanudar juego: ' + (error.response?.data?.detail || 'Error desconocido'));
    }
  };

  const restartGame = async () => {
    const currentNumbers = dashboardData?.current_game?.drawn_numbers?.length || 0;
    const confirmMessage = currentNumbers > 0 
      ? `🚨 REINICIAR JUEGO 🚨\n\n⚠️ Se perderán los ${currentNumbers} números ya sorteados\n⚠️ Se creará una partida completamente nueva\n⚠️ Todos los números volverán a 0\n\n¿Continuar?`
      : '🔄 REINICIAR JUEGO\n\nSe creará una nueva partida limpia con 0 números sorteados.\n\n¿Continuar?';
      
    if (!confirm(confirmMessage)) {
      return;
    }

    try {
      setLoading(true);
      const response = await axios.post(`${API}/admin/restart-game`);
      
      // Force reload to ensure clean state
      setTimeout(() => {
        window.location.reload();
      }, 1000);
      
      alert(`✅ ¡JUEGO REINICIADO EXITOSAMENTE!\n\n🎮 Partida: ${response.data.new_game_name}\n🎫 Cartones: ${response.data.cards_generated}\n🎯 Números: ${response.data.numbers_drawn}/90\n\n¡Listo para comenzar!`);
      
    } catch (error) {
      console.error('Error restarting game:', error);
      alert('❌ Error al reiniciar juego: ' + (error.response?.data?.detail || 'Error desconocido'));
      setLoading(false);
    }
  };

  const handleGameResponse = (data) => {
    let message = `¡Número sorteado: ${data.drawn_number}!\n`;
    message += `Total números: ${data.total_drawn}/90\n`;
    
    if (data.game_stopped) {
      if (data.stop_reason === 'full_card') {
        message += `\n🎉 ¡CARTÓN COMPLETO! 🎉\n`;
        message += `Ganadores del premio principal:\n`;
        data.winner_details.forEach(winner => {
          message += `- ${winner.customer_name} (${winner.card_number})\n`;
        });
        message += `\n¡EL JUEGO SE HA COMPLETADO AUTOMÁTICAMENTE!`;
      } else if (data.stop_reason === 'line') {
        message += `\n🏆 ¡LÍNEA GANADORA! 🏆\n`;
        message += `Ganadores de línea:\n`;
        data.winner_details.forEach(winner => {
          message += `- ${winner.customer_name} (${winner.card_number})\n`;
        });
        message += `\n¡PUEDES CONTINUAR PARA EL PREMIO PRINCIPAL!`;
      }
      
      setGameNotification({
        type: data.stop_reason,
        winners: data.winner_details,
        message: message
      });
    } else if (data.game_paused) {
      if (data.stop_reason === 'line') {
        message += `\n🏆 ¡LÍNEA GANADORA! 🏆\n`;
        message += `Ganadores de línea:\n`;
        data.winner_details.forEach(winner => {
          message += `- ${winner.customer_name} (${winner.card_number})\n`;
        });
        message += `\n¡CONTINÚA PARA EL PREMIO PRINCIPAL!`;
      }
    } else if (data.new_winners > 0) {
      message += `\nNuevos ganadores: ${data.new_winners}`;
    }
    
    alert(message);
  };

  const generateMoreCards = async (count) => {
    if (!confirm(`¿Generar ${count} cartones adicionales?`)) {
      return;
    }

    try {
      const response = await axios.post(`${API}/admin/generate-more-cards?count=${count}`);
      alert(`¡${count} cartones generados exitosamente!\nNuevos cartones: ${response.data.starting_number} - ${response.data.ending_number}`);
      fetchDashboardData(); // Refresh data
    } catch (error) {
      console.error('Error generating cards:', error);
      alert('Error al generar cartones: ' + (error.response?.data?.detail || 'Error desconocido'));
    }
  };

  const toggleCardSelection = (card) => {
    setSelectedCards(prev => {
      const isSelected = prev.find(c => c.id === card.id);
      if (isSelected) {
        return prev.filter(c => c.id !== card.id);
      } else if (prev.length < 20) {  // Admin can take up to 20 cards
        return [...prev, card];
      }
      return prev;
    });
  };

  const takeSelectedCards = async () => {
    if (selectedCards.length === 0) {
      alert('Selecciona al menos un cartón');
      return;
    }

    if (!confirm(`¿Tomar ${selectedCards.length} cartones directamente sin pago?`)) {
      return;
    }

    try {
      const cardIds = selectedCards.map(card => card.id);
      const response = await axios.post(`${API}/admin/take-cards`, { card_ids: cardIds });
      
      alert(`¡Cartones tomados exitosamente!\n${response.data.message}\nCartones: ${response.data.card_numbers.join(', ')}`);
      
      setSelectedCards([]);
      setShowCardSelection(false);
      fetchDashboardData();
      fetchAdminCards();
      fetchAvailableCards();
    } catch (error) {
      console.error('Error taking cards:', error);
      alert('Error al tomar cartones: ' + (error.response?.data?.detail || 'Error desconocido'));
    }
  };

  const completeGame = async () => {
    if (!confirm('¿Estás seguro de que quieres completar la partida? Esta acción no se puede deshacer.')) {
      return;
    }

    try {
      const response = await axios.post(`${API}/admin/complete-game`);
      alert(`¡Partida completada!\nGanadores de línea: ${response.data.line_winners}\nGanadores de cartón: ${response.data.full_card_winners}\nPremio por línea: €${response.data.line_prize_per_winner.toFixed(2)}\nPremio por cartón: €${response.data.full_card_prize_per_winner.toFixed(2)}`);
      fetchDashboardData(); // Refresh data
    } catch (error) {
      console.error('Error completing game:', error);
      alert('Error al completar partida: ' + (error.response?.data?.detail || 'Error desconocido'));
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-red-50 to-pink-100 flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin w-8 h-8 border-4 border-red-600 border-t-transparent rounded-full mx-auto mb-4"></div>
          <p>Cargando panel de administración...</p>
        </div>
      </div>
    );
  }

  if (!dashboardData) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-red-50 to-pink-100 flex items-center justify-center">
        <p>Error al cargar datos del panel</p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-red-50 to-pink-100">
      <div className="container mx-auto px-4 py-8">
        <div className="text-center mb-8">
          <h1 className="text-4xl font-bold text-red-800 mb-4">
            ⚡ Panel de Administración
          </h1>
          <p className="text-red-600 text-lg">
            Bienvenido Admin {user?.name}
          </p>
        </div>

        {/* Bolitas Sorteadas */}
        <Card className="mb-8">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              🎯 Bolitas Sorteadas ({dashboardData.current_game?.drawn_numbers?.length || 0}/90)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-10 gap-2 mb-6">
              {Array.from({length: 90}, (_, i) => i + 1).map(num => (
                <div
                  key={num}
                  className={`h-10 w-10 flex items-center justify-center rounded-full font-bold text-sm border-2 transition-all ${
                    dashboardData.current_game?.drawn_numbers?.includes(num)
                      ? 'bg-yellow-400 text-yellow-900 border-yellow-600 shadow-lg transform scale-110'
                      : 'bg-gray-100 text-gray-400 border-gray-300'
                  }`}
                >
                  {num}
                </div>
              ))}
            </div>
            
            {dashboardData.current_game?.drawn_numbers?.length > 0 && (
              <div className="text-center mb-4">
                <div className="inline-block bg-red-500 text-white text-4xl font-bold rounded-full h-24 w-24 flex items-center justify-center shadow-lg">
                  {dashboardData.current_game.drawn_numbers[dashboardData.current_game.drawn_numbers.length - 1]}
                </div>
                <p className="mt-2 text-lg font-semibold text-red-600">Última bolita sorteada</p>
              </div>
            )}
          </CardContent>
        </Card>

        {/* CONTROLES DE BINGO EN VIVO */}
        <Card className="mb-8 bg-gradient-to-r from-red-50 to-orange-50 border-2 border-red-200">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-red-800">
              🎮 CONTROLES DE BINGO EN VIVO
            </CardTitle>
            <CardDescription className="text-red-600">
              Partida: {dashboardData.current_game?.name} | 
              Estado: {dashboardData.current_game?.is_completed ? 
                '🔴 COMPLETADA' : 
                dashboardData.current_game?.is_paused ? 
                  '⏸️ PAUSADA' : 
                  '🟢 EN VIVO'
              } | 
              Números: {dashboardData.current_game?.drawn_numbers?.length || 0}/90
            </CardDescription>
          </CardHeader>
          <CardContent>
            
            {/* CONTROLES PRINCIPALES */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
              <Button
                onClick={pauseGame}
                disabled={dashboardData.current_game?.is_completed}
                className={`${dashboardData.current_game?.is_paused ? 
                  'bg-green-600 hover:bg-green-700' : 
                  'bg-yellow-600 hover:bg-yellow-700'
                } text-white font-bold py-3`}
              >
                {dashboardData.current_game?.is_paused ? 
                  '▶️ REANUDAR' : 
                  '⏸️ PAUSAR'
                }
              </Button>

              <Button
                onClick={restartGame}
                className="bg-blue-600 hover:bg-blue-700 text-white font-bold py-3"
                disabled={loading}
              >
                🔄 REINICIAR
              </Button>

              <Button
                onClick={completeGame}
                disabled={dashboardData.current_game?.is_completed || (dashboardData.current_game?.drawn_numbers?.length || 0) === 0}
                className="bg-red-600 hover:bg-red-700 text-white font-bold py-3"
              >
                🏁 FINALIZAR
              </Button>

              <Button
                onClick={drawNumber}
                disabled={drawingNumber || dashboardData.current_game?.is_completed || dashboardData.current_game?.is_paused}
                className="bg-orange-600 hover:bg-orange-700 text-white font-bold py-3"
              >
                <Shuffle className="h-4 w-4 mr-2" />
                {drawingNumber ? '🎲 SORTEANDO...' : '🎲 SORTEAR'}
              </Button>
            </div>

            {/* INGRESO MANUAL DE NÚMEROS */}
            <Card className="bg-white border-2 border-green-200">
              <CardHeader className="pb-3">
                <CardTitle className="text-lg text-green-800">📝 INGRESAR NÚMERO MANUALMENTE</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="flex gap-3 items-center">
                  <div className="flex items-center gap-2">
                    <Label className="font-semibold">Número:</Label>
                    <Input
                      type="number"
                      min="1"
                      max="90"
                      value={manualNumber}
                      onChange={(e) => setManualNumber(e.target.value)}
                      placeholder="1-90"
                      className="w-20 text-center font-bold"
                      disabled={drawingNumber || dashboardData.current_game?.is_completed || dashboardData.current_game?.is_paused}
                    />
                  </div>
                  
                  <Button
                    onClick={drawManualNumber}
                    disabled={drawingNumber || !manualNumber || dashboardData.current_game?.is_completed || dashboardData.current_game?.is_paused}
                    className="bg-green-600 hover:bg-green-700 text-white font-bold px-6"
                  >
                    ✅ INGRESAR BOLITA
                  </Button>
                  
                  <div className="text-sm text-gray-600">
                    {dashboardData.current_game?.is_completed ? 
                      "🔴 Juego completado" : 
                      dashboardData.current_game?.is_paused ?
                        "⏸️ Juego pausado" :
                        "🎯 Listo para sortear"
                    }
                  </div>
                </div>
              </CardContent>
            </Card>
            
            {/* GENERACIÓN DE CARTONES */}
            <Card className="mt-4 bg-white border-2 border-purple-200">
              <CardHeader className="pb-3">
                <CardTitle className="text-lg text-purple-800">🎫 GENERAR CARTONES ADICIONALES</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="flex flex-wrap gap-3">
                  <Button
                    onClick={() => generateMoreCards(100)}
                    variant="outline"
                    className="bg-blue-50 hover:bg-blue-100 border-blue-300 text-blue-700 font-semibold"
                  >
                    +100 Cartones
                  </Button>
                  <Button
                    onClick={() => generateMoreCards(500)}
                    variant="outline"
                    className="bg-green-50 hover:bg-green-100 border-green-300 text-green-700 font-semibold"
                  >
                    +500 Cartones
                  </Button>
                  <Button
                    onClick={() => generateMoreCards(1000)}
                    variant="outline"
                    className="bg-purple-50 hover:bg-purple-100 border-purple-300 text-purple-700 font-semibold"
                  >
                    +1000 Cartones
                  </Button>
                </div>
              </CardContent>
            </Card>
          </CardContent>
        </Card>

        {/* Stats */}
        <div className="grid md:grid-cols-6 gap-4 mb-8">
          <Card>
            <CardContent className="p-4">
              <div className="text-center">
                <CreditCard className="h-6 w-6 text-blue-600 mx-auto mb-2" />
                <p className="text-xl font-bold text-blue-600">{dashboardData.stats.cards_sold}</p>
                <p className="text-xs text-gray-600">Vendidos</p>
                <p className="text-xs text-gray-500">{dashboardData.stats.sales_percentage.toFixed(1)}%</p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="p-4">
              <div className="text-center">
                <Users className="h-6 w-6 text-green-600 mx-auto mb-2" />
                <p className="text-xl font-bold text-green-600">{dashboardData.stats.cards_available}</p>
                <p className="text-xs text-gray-600">Disponibles</p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="p-4">
              <div className="text-center">
                <DollarSign className="h-6 w-6 text-purple-600 mx-auto mb-2" />
                <p className="text-xl font-bold text-purple-600">€{dashboardData.stats.total_sales.toFixed(2)}</p>
                <p className="text-xs text-gray-600">Recaudado</p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="p-4">
              <div className="text-center">
                <Trophy className="h-6 w-6 text-yellow-600 mx-auto mb-2" />
                <p className="text-xl font-bold text-yellow-600">€{dashboardData.stats.line_prize_pool.toFixed(2)}</p>
                <p className="text-xs text-gray-600">Premio Línea</p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="p-4">
              <div className="text-center">
                <Gift className="h-6 w-6 text-purple-600 mx-auto mb-2" />
                <p className="text-xl font-bold text-purple-600">€{dashboardData.stats.full_card_prize_pool.toFixed(2)}</p>
                <p className="text-xs text-gray-600">Premio Principal</p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="p-4">
              <div className="text-center">
                <DollarSign className="h-6 w-6 text-red-600 mx-auto mb-2" />
                <p className="text-xl font-bold text-red-600">€{dashboardData.stats.admin_profit.toFixed(2)}</p>
                <p className="text-xs text-gray-600">Tu Ganancia</p>
              </div>
            </CardContent>
          </Card>
        </div>

        <Tabs defaultValue="customers" className="space-y-6">
          <TabsList className="grid w-full grid-cols-5">
            <TabsTrigger value="customers">Clientes y Cartones</TabsTrigger>
            <TabsTrigger value="admin-cards">Mis Cartones</TabsTrigger>
            <TabsTrigger value="winners">Ganadores</TabsTrigger>
            <TabsTrigger value="money">Distribución Dinero</TabsTrigger>
            <TabsTrigger value="purchases">Compras Recientes</TabsTrigger>
          </TabsList>

          <TabsContent value="admin-cards">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  🎫 Mis Cartones ({adminCards.length})
                </CardTitle>
                <CardDescription>
                  Cartones que has tomado directamente como administrador
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="mb-4">
                  <Button
                    onClick={() => {
                      setShowCardSelection(!showCardSelection);
                      if (!showCardSelection) {
                        fetchAvailableCards();
                      }
                    }}
                    className="bg-purple-600 hover:bg-purple-700"
                  >
                    {showCardSelection ? 'Ocultar Selección' : '🎯 Tomar Cartones'}
                  </Button>
                </div>

                {showCardSelection && (
                  <Card className="mb-6 bg-purple-50">
                    <CardHeader>
                      <CardTitle className="text-lg">Seleccionar Cartones Disponibles</CardTitle>
                      <CardDescription>
                        Haz clic en los cartones que quieras tomar (máximo 20). No requiere pago.
                      </CardDescription>
                    </CardHeader>
                    <CardContent>
                      <div className="mb-4 flex justify-between items-center">
                        <span>Seleccionados: {selectedCards.length}/20</span>
                        <div className="flex gap-2">
                          <Button
                            onClick={() => setSelectedCards([])}
                            variant="outline"
                            size="sm"
                          >
                            Limpiar Selección
                          </Button>
                          <Button
                            onClick={takeSelectedCards}
                            disabled={selectedCards.length === 0}
                            className="bg-green-600 hover:bg-green-700"
                          >
                            Tomar {selectedCards.length} Cartones
                          </Button>
                        </div>
                      </div>
                      
                      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 max-h-96 overflow-y-auto">
                        {availableCards.map((card) => (
                          <BingoCardDisplay
                            key={card.id}
                            numbers={card.numbers}
                            cardNumber={card.card_number}
                            isSelected={selectedCards.find(c => c.id === card.id)}
                            onClick={() => toggleCardSelection(card)}
                          />
                        ))}
                      </div>
                    </CardContent>
                  </Card>
                )}

                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                  {adminCards.map((card) => (
                    <BingoCardDisplay
                      key={card.id}
                      numbers={card.numbers}
                      cardNumber={card.card_number}
                      hasLineWin={card.has_line_win}
                      hasFullCardWin={card.has_full_card_win}
                      linePrize={card.line_prize_won}
                      fullCardPrize={card.full_card_prize_won}
                      drawnNumbers={dashboardData?.current_game?.drawn_numbers || []}
                      isLive={true}
                    />
                  ))}
                </div>

                {adminCards.length === 0 && (
                  <div className="text-center py-8 text-gray-500">
                    No has tomado cartones aún. Usa el botón "Tomar Cartones" para seleccionar algunos.
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="customers">
            <Card>
              <CardHeader>
                <CardTitle>Clientes con Cartones Comprados</CardTitle>
                <CardDescription>
                  Lista de todos los clientes y sus cartones en la partida actual
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-6">
                  {dashboardData.customers_with_cards.map((customer, index) => (
                    <div key={index} className="border rounded-lg p-4">
                      <div className="flex justify-between items-start mb-4">
                        <div>
                          <h3 className="font-semibold text-lg">{customer.name}</h3>
                          <p className="text-gray-600">{customer.email}</p>
                          <p className="text-sm text-green-600 font-medium">
                            Total pagado: €{customer.total_paid.toFixed(2)}
                          </p>
                        </div>
                        <Badge className="bg-blue-100 text-blue-800">
                          {customer.cards.length} cartones
                        </Badge>
                      </div>
                      
                      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                        {customer.cards.map((card) => (
                          <div key={card.card_id} className="border border-gray-200 rounded p-2">
                            <div className="text-center mb-2">
                              <Badge variant="outline" className="text-xs">
                                {card.card_number}
                              </Badge>
                            </div>
                            <div className="grid grid-cols-9 gap-1 text-xs">
                              {card.numbers.map((row, rowIndex) => 
                                row.map((number, colIndex) => (
                                  <div
                                    key={`${rowIndex}-${colIndex}`}
                                    className={`h-4 w-4 flex items-center justify-center text-xs border border-gray-300 rounded ${
                                      number === 0 ? 'bg-gray-100' : 
                                      (dashboardData.current_game?.drawn_numbers?.includes(number) ? 
                                        'bg-yellow-300 font-bold' : 'bg-emerald-50 text-emerald-800')
                                    }`}
                                  >
                                    {number === 0 ? '' : number}
                                  </div>
                                ))
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                  
                  {dashboardData.customers_with_cards.length === 0 && (
                    <div className="text-center py-8 text-gray-500">
                      No hay clientes con cartones comprados aún
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="winners">
            <Card>
              <CardHeader>
                <CardTitle>🏆 Ganadores del Juego</CardTitle>
                <CardDescription>
                  Lista de todos los ganadores con información detallada
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-4">
                  {dashboardData.winners.map((winner, index) => (
                    <div key={index} className={`p-4 border rounded-lg ${
                      winner.prize_type === 'full_card' ? 'bg-purple-50 border-purple-200' : 'bg-yellow-50 border-yellow-200'
                    }`}>
                      <div className="flex justify-between items-start">
                        <div>
                          <h3 className="font-semibold text-lg">{winner.customer_name}</h3>
                          <p className="text-gray-600">{winner.customer_email}</p>
                          <p className="text-sm font-medium">Cartón: {winner.card_number}</p>
                        </div>
                        <div className="text-right">
                          <Badge className={`${
                            winner.prize_type === 'full_card' ? 'bg-purple-600' : 'bg-yellow-600'
                          } text-white`}>
                            {winner.prize_type === 'full_card' ? '🎉 CARTÓN COMPLETO' : '🏆 LÍNEA'}
                          </Badge>
                          <p className="text-lg font-bold text-green-600 mt-1">
                            €{winner.prize_amount.toFixed(2)}
                          </p>
                        </div>
                      </div>
                      <div className="mt-2 text-xs text-gray-600">
                        Números ganadores: {winner.winning_numbers.length} números sorteados
                      </div>
                    </div>
                  ))}
                  
                  {dashboardData.winners.length === 0 && (
                    <div className="text-center py-8 text-gray-500">
                      No hay ganadores aún en esta partida
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="money">
            <Card>
              <CardHeader>
                <CardTitle>💰 Distribución del Dinero</CardTitle>
                <CardDescription>
                  Desglose detallado de cómo se distribuye el dinero recaudado
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-6">
                  <div className="grid md:grid-cols-2 gap-6">
                    <div className="space-y-4">
                      <h3 className="font-semibold text-lg">💵 Dinero Recaudado</h3>
                      <div className="space-y-2">
                        <div className="flex justify-between">
                          <span>Total recaudado:</span>
                          <span className="font-bold">€{dashboardData.money_distribution.total_collected.toFixed(2)}</span>
                        </div>
                        <div className="flex justify-between">
                          <span>Cartones vendidos:</span>
                          <span>{dashboardData.stats.cards_sold}</span>
                        </div>
                        <div className="flex justify-between">
                          <span>Precio por cartón:</span>
                          <span>€5.00</span>
                        </div>
                      </div>
                    </div>
                    
                    <div className="space-y-4">
                      <h3 className="font-semibold text-lg">🏆 Distribución de Premios</h3>
                      <div className="space-y-2">
                        <div className="flex justify-between">
                          <span>Premio Línea (40%):</span>
                          <span className="font-bold text-yellow-600">€{dashboardData.money_distribution.line_prize_pool.toFixed(2)}</span>
                        </div>
                        <div className="flex justify-between">
                          <span>Premio Principal (60%):</span>
                          <span className="font-bold text-purple-600">€{dashboardData.money_distribution.full_card_prize_pool.toFixed(2)}</span>
                        </div>
                        <div className="flex justify-between border-t pt-2">
                          <span className="font-semibold">Tu Ganancia (20%):</span>
                          <span className="font-bold text-green-600">€{dashboardData.money_distribution.admin_profit.toFixed(2)}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                  
                  <div className="border-t pt-4">
                    <h3 className="font-semibold text-lg mb-4">📊 Gráfico de Distribución</h3>
                    <div className="space-y-2">
                      <div className="flex items-center">
                        <div className="w-4 h-4 bg-yellow-500 mr-2"></div>
                        <span className="text-sm">40% Premio Línea (€{dashboardData.money_distribution.line_prize_pool.toFixed(2)})</span>
                      </div>
                      <div className="flex items-center">
                        <div className="w-4 h-4 bg-purple-500 mr-2"></div>
                        <span className="text-sm">60% Premio Principal (€{dashboardData.money_distribution.full_card_prize_pool.toFixed(2)})</span>
                      </div>
                      <div className="flex items-center">
                        <div className="w-4 h-4 bg-green-500 mr-2"></div>
                        <span className="text-sm">20% Tu Ganancia (€{dashboardData.money_distribution.admin_profit.toFixed(2)})</span>
                      </div>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="purchases">
            <Card>
              <CardHeader>
                <CardTitle>🛒 Compras Recientes</CardTitle>
                <CardDescription>
                  Últimas transacciones realizadas
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-4">
                  {dashboardData.recent_purchases.map((purchase) => (
                    <div key={purchase.id} className="flex justify-between items-center p-4 border rounded-lg">
                      <div>
                        <p className="font-semibold">{purchase.customer_name}</p>
                        <p className="text-sm text-gray-600">{purchase.customer_email}</p>
                        <p className="text-sm text-gray-600">
                          {purchase.card_ids.length} cartones - €{purchase.total_amount.toFixed(2)}
                        </p>
                        <p className="text-xs text-gray-500">
                          {new Date(purchase.created_at).toLocaleString('es-ES')}
                        </p>
                      </div>
                      <Badge variant="default" className="bg-green-100 text-green-800">
                        PAGADO
                      </Badge>
                    </div>
                  ))}
                  
                  {dashboardData.recent_purchases.length === 0 && (
                    <div className="text-center py-8 text-gray-500">
                      No hay compras recientes
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
};

const SuccessPage = () => {
  const [status, setStatus] = useState("checking");
  const [purchaseData, setPurchaseData] = useState(null);
  const navigate = useNavigate();

  useEffect(() => {
    const urlParams = new URLSearchParams(window.location.search);
    const sessionId = urlParams.get('session_id');
    
    if (sessionId) {
      checkPaymentStatus(sessionId);
    } else {
      setStatus("error");
    }
  }, []);

  const checkPaymentStatus = async (sessionId, attempts = 0) => {
    const maxAttempts = 5;
    const pollInterval = 2000;

    if (attempts >= maxAttempts) {
      setStatus("timeout");
      return;
    }

    try {
      const response = await axios.get(`${API}/purchase/status/${sessionId}`);
      
      if (response.data.payment_status === 'paid') {
        setStatus("success");
        setPurchaseData(response.data);
        return;
      } else if (response.data.status === 'expired') {
        setStatus("expired");
        return;
      }

      // Continue polling
      setTimeout(() => checkPaymentStatus(sessionId, attempts + 1), pollInterval);
    } catch (error) {
      console.error('Error checking payment status:', error);
      setStatus("error");
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-green-50 to-emerald-100 flex items-center justify-center">
      <Card className="w-full max-w-md">
        <CardHeader className="text-center">
          <CardTitle className="text-2xl">
            {status === "checking" && "🔄 Verificando pago..."}
            {status === "success" && "✅ ¡Compra exitosa!"}
            {status === "expired" && "⏰ Sesión expirada"}
            {status === "timeout" && "⏱️ Tiempo agotado"}
            {status === "error" && "❌ Error"}
          </CardTitle>
        </CardHeader>
        <CardContent className="text-center space-y-4">
          {status === "checking" && (
            <div>
              <div className="animate-spin w-8 h-8 border-4 border-green-600 border-t-transparent rounded-full mx-auto mb-4"></div>
              <p>Verificando el estado de tu pago...</p>
            </div>
          )}
          
          {status === "success" && (
            <div>
              <p className="text-green-600 font-semibold mb-4">
                ¡Tu compra se ha procesado correctamente!
              </p>
              <p className="text-sm text-gray-600 mb-4">
                Tus cartones ya están disponibles en tu dashboard.
              </p>
              <Button 
                onClick={() => navigate('/dashboard')}
                className="bg-green-600 hover:bg-green-700"
              >
                Ver Mis Cartones
              </Button>
            </div>
          )}

          {(status === "expired" || status === "timeout" || status === "error") && (
            <div>
              <p className="text-red-600 mb-4">
                Hubo un problema con el pago. Por favor, intenta de nuevo.
              </p>
              <Button onClick={() => navigate('/')}>
                Volver al inicio
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
};

const ClientNavbar = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/');
  };

  return (
    <div className="bg-white shadow-sm border-b">
      <div className="container mx-auto px-4 py-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-6">
            <h2 className="text-xl font-bold text-emerald-800">🎱 Bingo Español</h2>
            <nav className="flex gap-4">
              <Button
                variant="ghost"
                onClick={() => navigate('/game')}
                className="text-emerald-700 hover:text-emerald-800"
              >
                🎯 Juego En Vivo
              </Button>
              <Button
                variant="ghost"
                onClick={() => navigate('/buy-cards')}
                className="text-blue-700 hover:text-blue-800"
              >
                🎫 Comprar Cartones
              </Button>
              <Button
                variant="ghost"
                onClick={() => navigate('/dashboard')}
                className="text-purple-700 hover:text-purple-800"
              >
                <User className="h-4 w-4 mr-2" />
                Mis Cartones
              </Button>
            </nav>
          </div>
          
          <div className="flex items-center gap-4">
            <span className="text-sm text-gray-600">
              {user?.name}
            </span>
            <Button
              variant="outline"
              size="sm"
              onClick={handleLogout}
              className="text-gray-600 hover:text-gray-800"
            >
              <LogOut className="h-4 w-4 mr-2" />
              Salir
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
};

const AdminNavbar = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/');
  };

  return (
    <div className="bg-red-600 shadow-sm border-b">
      <div className="container mx-auto px-4 py-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-6">
            <h2 className="text-xl font-bold text-white">⚡ Panel de Administración</h2>
          </div>
          
          <div className="flex items-center gap-4">
            <span className="text-sm text-red-100">
              Administrador: {user?.name}
            </span>
            <Button
              variant="outline"
              size="sm"
              onClick={handleLogout}
              className="text-red-600 bg-white hover:bg-red-50"
            >
              <LogOut className="h-4 w-4 mr-2" />
              Salir
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
};

const ProtectedRoute = ({ children, adminOnly = false }) => {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="animate-spin w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full"></div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (adminOnly && !user.is_admin) {
    return <Navigate to="/game" replace />;
  }

  // If admin tries to access client routes, redirect to admin
  if (user.is_admin && !adminOnly && window.location.pathname !== '/login') {
    return <Navigate to="/admin" replace />;
  }

  return (
    <>
      {adminOnly ? <AdminNavbar /> : <ClientNavbar />}
      {children}
    </>
  );
};

function App() {
  return (
    <AuthProvider>
      <div className="App">
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginForm />} />
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <ClientGameView />
                </ProtectedRoute>
              }
            />
            <Route
              path="/game"
              element={
                <ProtectedRoute>
                  <ClientGameView />
                </ProtectedRoute>
              }
            />
            <Route
              path="/buy-cards"
              element={
                <ProtectedRoute>
                  <HomePage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <UserDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin"
              element={
                <ProtectedRoute adminOnly={true}>
                  <AdminPanel />
                </ProtectedRoute>
              }
            />
            <Route
              path="/success"
              element={
                <ProtectedRoute>
                  <SuccessPage />
                </ProtectedRoute>
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </div>
    </AuthProvider>
  );
}

export default App;