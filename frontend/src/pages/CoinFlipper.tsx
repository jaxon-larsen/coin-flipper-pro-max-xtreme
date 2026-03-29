import { useState } from "react";
import { useNavigate } from "react-router-dom";
import headsImg from "../assets/heads.png";
import tailsImg from "../assets/tails.png";
import epicFlipAnimation from "../assets/flip_animation.gif";
import logoImg from "../assets/cfpmx_logo.png";

const FLIP_ANIMATION_MS = 1500;

function CoinFlipper() {
  const [result, setResult] = useState("");
  const [error, setError] = useState("");
  const [isFlipping, setIsFlipping] = useState(false);
  const [showFlipAnimation, setShowFlipAnimation] = useState(false);
  const [headsChance, setHeadsChance] = useState(50);
  const navigate = useNavigate();

  const flipCoin = async () => {
    setError("");
    setResult("");
    setShowFlipAnimation(true);

    const animationDelay = new Promise((resolve) => {
      setTimeout(resolve, FLIP_ANIMATION_MS);
    });

    try {
      setIsFlipping(true);
      const response = await fetch(`/api/flip?heads_chance=${headsChance}`, {
        credentials: "include", // This sends the session cookie
      });
      if (!response.ok) {
        await animationDelay;
        setError("Unable to flip coin right now");
        return;
      }

      const data = (await response.json()) as { result?: string };
      await animationDelay;
      setResult(data.result ?? "");
    } catch (err) {
      await animationDelay;
      setError("Failed to connect to server");
      console.error(err);
    } finally {
      setShowFlipAnimation(false);
      setIsFlipping(false);
    }
  };

  const handleLogin = () => {
    navigate("/login");
  };

  const handleLogout = async() => {
    try {
      await fetch("/api/logout", {
        method: "POST",
        credentials: "include",
    });
  } catch (err) {
    console.error("Logout failed", err);
  } finally {
    navigate("/login"); // redirect AFTER logout
  }
  }

  const resultImage =
    result === "Heads" ? headsImg : result === "Tails" ? tailsImg : null;

  return (
    <>
      <div className="header">
        <img
          src={logoImg}
          alt="Coin Flipper Pro Max XTreme Logo"
          style={{ width: "1000px", height: "200px" }}
        />
      </div>
      {showFlipAnimation && (
        <img
          src={epicFlipAnimation}
          alt="Flipping coin"
          style={{ width: "160px", height: "160px", objectFit: "contain" }}
        />
      )}
      {!showFlipAnimation && resultImage && (
        <img
          src={resultImage}
          alt={result}
          style={{ width: "160px", height: "160px", objectFit: "contain" }}
        />
      )}
      <div className="card">
        <div className="form-group" style={{ marginBottom: "1rem" }}>
          <p className="coin-result">{result}</p>
          <label className="chance-text" htmlFor="heads-chance-slider">
            Heads chance: {headsChance}% Tails chance: {100 - headsChance}%
          </label>
          <input
            id="heads-chance-slider"
            type="range"
            min={0}
            max={100}
            step={1}
            value={headsChance}
            onChange={(e) => setHeadsChance(Number(e.target.value))}
            disabled={isFlipping}
          />
        </div>
        <button onClick={flipCoin} disabled={isFlipping}>
          {isFlipping ? "Flipping..." : "Flip coin"}
        </button>
        {error && <p className="error">{error}</p>}
        <button className="login-button" onClick={handleLogin}>
          Login
        </button>
        <button className="logout_button" onClick={handleLogout}>
          Logout
        </button>
      </div>
    </>
  );
}

export default CoinFlipper;
