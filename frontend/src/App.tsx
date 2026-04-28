import { BrowserRouter as Router, Routes, Route } from "react-router-dom";
import CoinFlipper from "./pages/CoinFlipper";
import Login from "./pages/Login";
import SignUp from "./pages/SignUp";
import ForgotPassword from "./pages/ForgotPassword";
import ResetPassword from "./pages/ResetPassword";

// Renders the application's route tree.
function App() {
  return (
    <Router>
      <Routes>
        <Route path="/" element={<CoinFlipper />} />
        <Route path="/login" element={<Login />} />
        <Route path="/signup" element={<SignUp />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/reset-password" element={<ResetPassword />} />
      </Routes>
    </Router>
  );
}

export default App;
