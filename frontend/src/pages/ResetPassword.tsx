import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

// Renders the reset-password page and submits the new password.
function ResetPassword() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") || "";

  const [questionText, setQuestionText] = useState("");
  const [answer, setAnswer] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [isLoadingQuestion, setIsLoadingQuestion] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const navigate = useNavigate();

  useEffect(() => {
    const loadQuestion = async () => {
      if (!token) {
        setError("Missing reset token");
        setIsLoadingQuestion(false);
        return;
      }

      try {
        const response = await fetch(
          `/api/reset-password/question?token=${encodeURIComponent(token)}`,
          {
            credentials: "include",
          },
        );

        const data = await response.json();

        if (!response.ok) {
          setError(data.detail || "Invalid or expired reset link");
          return;
        }

        setQuestionText(data.question_text);
      } catch (err) {
        console.error(err);
        setError("Failed to connect to server");
      } finally {
        setIsLoadingQuestion(false);
      }
    };

    void loadQuestion();
  }, [token]);

  const handleResetPassword = async (e: React.SubmitEvent) => {
    e.preventDefault();
    setError("");
    setMessage("");

    if (!answer.trim() || !newPassword || !confirmPassword) {
      setError("All fields are required");
      return;
    }

    if (newPassword !== confirmPassword) {
      setError("Passwords do not match");
      return;
    }

    try {
      setIsSubmitting(true);

      const response = await fetch("/api/reset-password", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        credentials: "include",
        body: JSON.stringify({
          token,
          answer: answer.trim(),
          new_password: newPassword,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        setError(data.detail || "Failed to reset password");
        return;
      }

      setMessage(data.message || "Password reset successful");

      setTimeout(() => {
        navigate("/login");
      }, 1500);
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
        <h2>Reset Password</h2>

        {isLoadingQuestion ? (
          <p>Loading security question...</p>
        ) : (
          <>
            {error && <p className="error">{error}</p>}
            {message && <p>{message}</p>}

            {questionText && !message && (
              <form onSubmit={handleResetPassword}>
                <div className="form-group">
                  <label>Security Question:</label>
                  <p>{questionText}</p>
                </div>

                <div className="form-group">
                  <label htmlFor="answer">Answer:</label>
                  <input
                    id="answer"
                    type="text"
                    value={answer}
                    onChange={(e) => setAnswer(e.target.value)}
                    placeholder="Enter your answer"
                    required
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="new-password">New Password:</label>
                  <input
                    id="new-password"
                    type="password"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="Enter a new password"
                    required
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="confirm-password">
                    Confirm New Password:
                  </label>
                  <input
                    id="confirm-password"
                    type="password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Confirm your new password"
                    required
                  />
                </div>

                <button type="submit" disabled={isSubmitting}>
                  {isSubmitting ? "Resetting..." : "Reset Password"}
                </button>
              </form>
            )}

            <button onClick={() => navigate("/login")}>Back</button>
          </>
        )}
      </div>
    </div>
  );
}

export default ResetPassword;
