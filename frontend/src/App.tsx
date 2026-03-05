import { BrowserRouter as Router, Routes, Route } from "react-router-dom";
import CoinFlipper from "./pages/CoinFlipper";
import Login from "./pages/Login";

function App() {
  return (
    <Router>
      <Routes>
        <Route path="/" element={<CoinFlipper />} />
        <Route path="/login" element={<Login />} />
      </Routes>
    </Router>
  );
}

export default App;
