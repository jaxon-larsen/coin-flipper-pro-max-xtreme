import { useState } from "react";
import "./App.css";

function App() {
  const [result, setResult] = useState("");

  const flipCoin = () => {
    const flip = Math.random() < 0.5 ? "Heads" : "Tails";
    setResult(flip);
  };

  return (
    <>
      <img
        src="src/assets/cfpmx_logo.png"
        alt="Coin Flipper Pro Max XTreme Logo"
        style={{ width: "1000px", height: "200px" }}
      />
      <div className="card">
        <button onClick={flipCoin}>Flip coin</button>
        <p>{result}</p>
      </div>
    </>
  );
}

export default App;
