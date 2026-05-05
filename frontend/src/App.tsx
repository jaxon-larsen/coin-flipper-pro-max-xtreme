import { BrowserRouter as Router, Routes, Route } from "react-router-dom";
import CoinFlipper from "./pages/CoinFlipper";
import Login from "./pages/Login";
import SignUp from "./pages/SignUp";

// Renders the application's route tree.
function App() {
  return (
    <Router>
      <Routes>
        <Route path="/" element={<CoinFlipper />} />
        <Route path="/login" element={<Login />} />
        <Route path="/signup" element={<SignUp />} />
      </Routes>
    </Router>
  );
}

export default App;
