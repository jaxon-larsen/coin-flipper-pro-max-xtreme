import { useState } from "react";
import { useNavigate } from "react-router-dom";

function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [resetLink, setResetLink] = useState("");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const navigate = useNavigate();

  const handleForgotPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMessage("");
    setResetLink("");

    if (!email.trim()) {
      setError("Email is required");
      return;
    }

    try {
      setIsSubmitting(true);

      const response = await fetch("/api/forgot-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({
          email: email.trim().toLowerCase(),
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        setError(data.detail || "Failed to generate reset link");
        return;
      }

      setMessage(
        data.message ||
          "If that email exists, a password reset link has been generated.",
      );

      if (data.reset_link) {
        setResetLink(data.reset_link);
      }
    } catch (err) {
      console.error(err);
      setError("Failed to connect to server");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="login-container">
      <div className="login-box">
        <h2>Forgot Password</h2>

        <form onSubmit={handleForgotPassword}>
          <div className="form-group">
            <label htmlFor="email">Email:</label>
            <input
              id="email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="your@example.com"
              autoComplete="email"
              required
            />
          </div>

          {error && <p className="error">{error}</p>}
          {message && <p>{message}</p>}

          {resetLink && (
            <div className="form-group">
              <label>Reset Link:</label>
              <p>
                <a href={resetLink}>{resetLink}</a>
              </p>
            </div>
          )}

          <button type="submit" disabled={isSubmitting}>
            {isSubmitting ? "Generating..." : "Generate Reset Link"}
          </button>
        </form>

        <button onClick={() => navigate("/login")}>Back</button>
      </div>
    </div>
  );
}

export default ForgotPassword;
