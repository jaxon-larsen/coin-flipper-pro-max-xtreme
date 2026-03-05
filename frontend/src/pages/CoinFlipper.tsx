import { useState } from "react";
import { useNavigate } from "react-router-dom";

function CoinFlipper() {
  const [result, setResult] = useState("");
  const navigate = useNavigate();

  const flipCoin = () => {
    const flip = Math.random() < 0.5 ? "Heads" : "Tails";
    setResult(flip);
  };

  const handleLogin = () => {
    navigate("/login");
  };

  return (
    <>
      <div className="header">
        <button onClick={handleLogin}>Login</button>
        <img
          src="src/assets/cfpmx_logo.png"
          alt="Coin Flipper Pro Max XTreme Logo"
          style={{ width: "1000px", height: "200px" }}
        />
      </div>
      <div className="card">
        <button onClick={flipCoin}>Flip coin</button>
        <p>{result}</p>
      </div>
    </>
  );
}

export default CoinFlipper;
