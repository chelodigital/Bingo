import { useState, useEffect } from "react";
import "./App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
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
import { Users, CreditCard, Trophy, Play, Shuffle } from "lucide-react";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const BingoCardDisplay = ({ numbers, cardNumber, isSelected = false, onClick = null }) => {
  return (
    <div 
      className={`bg-white border-2 rounded-lg p-4 cursor-pointer transition-all ${
        isSelected ? 'border-emerald-500 shadow-lg' : 'border-gray-200 hover:border-emerald-300'
      }`}
      onClick={onClick}
    >
      <div className="text-center mb-3">
        <Badge variant="outline" className="font-bold text-emerald-700">
          {cardNumber}
        </Badge>
      </div>
      <div className="grid grid-cols-9 gap-1 text-xs">
        {numbers.map((row, rowIndex) => 
          row.map((number, colIndex) => (
            <div
              key={`${rowIndex}-${colIndex}`}
              className={`h-8 w-8 flex items-center justify-center border border-gray-300 rounded text-center font-semibold ${
                number === 0 ? 'bg-gray-100' : 'bg-emerald-50 text-emerald-800'
              }`}
            >
              {number === 0 ? '' : number}
            </div>
          ))
        )}
      </div>
    </div>
  );
};

const HomePage = () => {
  const [availableCards, setAvailableCards] = useState([]);
  const [selectedCards, setSelectedCards] = useState([]);
  const [customerEmail, setCustomerEmail] = useState("");
  const [customerName, setCustomerName] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    fetchAvailableCards();
  }, []);

  const fetchAvailableCards = async () => {
    try {
      const response = await axios.get(`${API}/cards/available`);
      setAvailableCards(response.data);
    } catch (error) {
      console.error("Error fetching cards:", error);
      setError("Error al cargar los cartones disponibles");
    }
  };

  const toggleCardSelection = (card) => {
    setSelectedCards(prev => {
      const isSelected = prev.find(c => c.id === card.id);
      if (isSelected) {
        return prev.filter(c => c.id !== card.id);
      } else if (prev.length < 10) {
        return [...prev, card];
      }
      return prev;
    });
  };

  const handlePurchase = async () => {
    if (!customerEmail || selectedCards.length === 0) {
      setError("Por favor, completa el email y selecciona al menos un cartón");
      return;
    }

    setIsLoading(true);
    setError("");

    try {
      const hostUrl = window.location.origin;
      const response = await axios.post(`${API}/purchase/create`, {
        customer_email: customerEmail,
        customer_name: customerName,
        card_count: selectedCards.length,
        host_url: hostUrl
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

  const totalPrice = selectedCards.length * 5; // 5 EUR per card

  return (
    <div className="min-h-screen bg-gradient-to-br from-emerald-50 to-teal-100">
      <div className="container mx-auto px-4 py-8">
        <div className="text-center mb-8">
          <h1 className="text-4xl font-bold text-emerald-800 mb-4">
            🎱 Lotería Bingo Español
          </h1>
          <p className="text-emerald-600 text-lg">
            Selecciona tus cartones favoritos y participa en el sorteo
          </p>
        </div>

        {error && (
          <Alert className="mb-6 border-red-200 bg-red-50">
            <AlertDescription className="text-red-700">{error}</AlertDescription>
          </Alert>
        )}

        {success && (
          <Alert className="mb-6 border-green-200 bg-green-50">
            <AlertDescription className="text-green-700">{success}</AlertDescription>
          </Alert>
        )}

        <div className="grid lg:grid-cols-4 gap-8">
          {/* Card Selection */}
          <div className="lg:col-span-3">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <CreditCard className="h-5 w-5" />
                  Cartones Disponibles
                </CardTitle>
                <CardDescription>
                  Haz clic en los cartones que desees comprar (máximo 10)
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                  {availableCards.slice(0, 30).map((card) => (
                    <BingoCardDisplay
                      key={card.id}
                      numbers={card.numbers}
                      cardNumber={card.card_number}
                      isSelected={selectedCards.find(c => c.id === card.id)}
                      onClick={() => toggleCardSelection(card)}
                    />
                  ))}
                </div>
                
                {availableCards.length === 0 && (
                  <div className="text-center py-8 text-gray-500">
                    No hay cartones disponibles. Genera nuevos cartones desde el panel de administración.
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
                  {selectedCards.length} cartón{selectedCards.length !== 1 ? 'es' : ''} seleccionado{selectedCards.length !== 1 ? 's' : ''}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div>
                  <Label htmlFor="email">Email *</Label>
                  <Input
                    id="email"
                    type="email"
                    value={customerEmail}
                    onChange={(e) => setCustomerEmail(e.target.value)}
                    placeholder="tu@email.com"
                    required
                  />
                </div>
                
                <div>
                  <Label htmlFor="name">Nombre (opcional)</Label>
                  <Input
                    id="name"
                    type="text"
                    value={customerName}
                    onChange={(e) => setCustomerName(e.target.value)}
                    placeholder="Tu nombre"
                  />
                </div>

                <Separator />

                <div className="space-y-2">
                  <div className="flex justify-between">
                    <span>Cartones:</span>
                    <span>{selectedCards.length}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Precio por cartón:</span>
                    <span>€5.00</span>
                  </div>
                  <div className="flex justify-between font-bold text-lg">
                    <span>Total:</span>
                    <span>€{totalPrice.toFixed(2)}</span>
                  </div>
                </div>

                <Button
                  onClick={handlePurchase}
                  disabled={selectedCards.length === 0 || !customerEmail || isLoading}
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

const AdminPanel = () => {
  const [salesData, setSalesData] = useState({ purchases: [], customers: [], sold_cards: [] });
  const [activeGames, setActiveGames] = useState([]);
  const [newGameName, setNewGameName] = useState("");
  const [selectedGame, setSelectedGame] = useState(null);
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    fetchSalesData();
    fetchActiveGames();
  }, []);

  const fetchSalesData = async () => {
    try {
      const response = await axios.get(`${API}/admin/sales`);
      setSalesData(response.data);
    } catch (error) {
      console.error("Error fetching sales data:", error);
    }
  };

  const fetchActiveGames = async () => {
    try {
      const response = await axios.get(`${API}/games/active`);
      setActiveGames(response.data);
    } catch (error) {
      console.error("Error fetching games:", error);
    }
  };

  const generateCards = async (count) => {
    setIsLoading(true);
    try {
      await axios.post(`${API}/cards/generate/${count}`);
      alert(`${count} cartones generados exitosamente`);
    } catch (error) {
      console.error("Error generating cards:", error);
      alert("Error al generar cartones");
    } finally {
      setIsLoading(false);
    }
  };

  const createGame = async () => {
    if (!newGameName) return;

    try {
      await axios.post(`${API}/games/create`, { game_name: newGameName });
      setNewGameName("");
      fetchActiveGames();
    } catch (error) {
      console.error("Error creating game:", error);
    }
  };

  const drawNumber = async (gameId) => {
    try {
      const response = await axios.post(`${API}/games/draw`, { game_id: gameId });
      alert(`Número sorteado: ${response.data.drawn_number}\nNuevos ganadores: ${response.data.new_winners.length}`);
      fetchActiveGames();
    } catch (error) {
      console.error("Error drawing number:", error);
      alert("Error al sortear número: " + (error.response?.data?.detail || "Error desconocido"));
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100">
      <div className="container mx-auto px-4 py-8">
        <div className="text-center mb-8">
          <h1 className="text-4xl font-bold text-blue-800 mb-4">
            🎮 Panel de Administración
          </h1>
          <p className="text-blue-600 text-lg">
            Gestiona cartones, ventas y sorteos
          </p>
        </div>

        <Tabs defaultValue="sales" className="space-y-6">
          <TabsList className="grid w-full grid-cols-4">
            <TabsTrigger value="sales">Ventas</TabsTrigger>
            <TabsTrigger value="cards">Cartones</TabsTrigger>
            <TabsTrigger value="games">Sorteos</TabsTrigger>
            <TabsTrigger value="winners">Ganadores</TabsTrigger>
          </TabsList>

          <TabsContent value="sales">
            <div className="grid md:grid-cols-3 gap-6">
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Users className="h-5 w-5" />
                    Clientes
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="text-3xl font-bold text-blue-600 mb-2">
                    {salesData.customers.length}
                  </div>
                  <p className="text-gray-600">Total de clientes registrados</p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <CreditCard className="h-5 w-5" />
                    Ventas
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="text-3xl font-bold text-green-600 mb-2">
                    {salesData.purchases.length}
                  </div>
                  <p className="text-gray-600">Total de ventas realizadas</p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Trophy className="h-5 w-5" />
                    Cartones Vendidos
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="text-3xl font-bold text-purple-600 mb-2">
                    {salesData.sold_cards.length}
                  </div>
                  <p className="text-gray-600">Total de cartones vendidos</p>
                </CardContent>
              </Card>
            </div>

            <Card className="mt-6">
              <CardHeader>
                <CardTitle>Historial de Ventas</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-4">
                  {salesData.purchases.map((purchase) => (
                    <div key={purchase.id} className="flex justify-between items-center p-4 border rounded-lg">
                      <div>
                        <p className="font-semibold">{purchase.customer_email}</p>
                        <p className="text-sm text-gray-600">
                          {purchase.card_ids.length} cartones - €{purchase.total_amount}
                        </p>
                        <p className="text-xs text-gray-500">
                          {new Date(purchase.created_at).toLocaleString('es-ES')}
                        </p>
                      </div>
                      <Badge variant={purchase.payment_status === 'paid' ? 'default' : 'secondary'}>
                        {purchase.payment_status}
                      </Badge>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="cards">
            <Card>
              <CardHeader>
                <CardTitle>Generar Cartones</CardTitle>
                <CardDescription>
                  Crea nuevos cartones de bingo para la venta
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex gap-4">
                  <Button
                    onClick={() => generateCards(10)}
                    disabled={isLoading}
                    className="bg-green-600 hover:bg-green-700"
                  >
                    Generar 10 Cartones
                  </Button>
                  <Button
                    onClick={() => generateCards(50)}
                    disabled={isLoading}
                    className="bg-blue-600 hover:bg-blue-700"
                  >
                    Generar 50 Cartones
                  </Button>
                  <Button
                    onClick={() => generateCards(100)}
                    disabled={isLoading}
                    className="bg-purple-600 hover:bg-purple-700"
                  >
                    Generar 100 Cartones
                  </Button>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="games">
            <div className="space-y-6">
              <Card>
                <CardHeader>
                  <CardTitle>Crear Nuevo Sorteo</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="flex gap-4">
                    <Input
                      placeholder="Nombre del sorteo"
                      value={newGameName}
                      onChange={(e) => setNewGameName(e.target.value)}
                    />
                    <Button onClick={createGame} disabled={!newGameName}>
                      Crear Sorteo
                    </Button>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Sorteos Activos</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-4">
                    {activeGames.map((game) => (
                      <div key={game.id} className="flex justify-between items-center p-4 border rounded-lg">
                        <div>
                          <h3 className="font-semibold">{game.name}</h3>
                          <p className="text-sm text-gray-600">
                            Números sorteados: {game.drawn_numbers.length}/90
                          </p>
                          <p className="text-xs text-gray-500">
                            Creado: {new Date(game.created_at).toLocaleString('es-ES')}
                          </p>
                        </div>
                        <div className="flex gap-2">
                          <Button
                            onClick={() => drawNumber(game.id)}
                            size="sm"
                            className="bg-orange-600 hover:bg-orange-700"
                          >
                            <Shuffle className="h-4 w-4 mr-2" />
                            Sortear Número
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          <TabsContent value="winners">
            <Card>
              <CardHeader>
                <CardTitle>Ganadores</CardTitle>
                <CardDescription>
                  Lista de todos los ganadores por sorteo
                </CardDescription>
              </CardHeader>
              <CardContent>
                <p className="text-center text-gray-500 py-8">
                  Funcionalidad de ganadores próximamente...
                </p>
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

  useEffect(() => {
    const urlParams = new URLSearchParams(window.location.search);
    const sessionId = urlParams.get('session_id');
    
    if (sessionId) {
      checkPaymentStatus(sessionId);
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
            {status === "success" && "✅ ¡Pago exitoso!"}
            {status === "expired" && "⏰ Sesión expirada"}
            {status === "timeout" && "⏱️ Tiempo agotado"}
            {status === "error" && "❌ Error"}
          </CardTitle>
        </CardHeader>
        <CardContent className="text-center space-y-4">
          {status === "checking" && (
            <p>Verificando el estado de tu pago...</p>
          )}
          
          {status === "success" && (
            <div>
              <p className="text-green-600 font-semibold mb-4">
                ¡Tu compra se ha procesado correctamente!
              </p>
              <p className="text-sm text-gray-600">
                Recibirás un email con los detalles de tus cartones.
              </p>
            </div>
          )}

          {(status === "expired" || status === "timeout" || status === "error") && (
            <div>
              <p className="text-red-600 mb-4">
                Hubo un problema con el pago. Por favor, intenta de nuevo.
              </p>
              <Button onClick={() => window.location.href = "/"}>
                Volver al inicio
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
};

function App() {
  return (
    <div className="App">
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/admin" element={<AdminPanel />} />
          <Route path="/success" element={<SuccessPage />} />
        </Routes>
      </BrowserRouter>
    </div>
  );
}

export default App;