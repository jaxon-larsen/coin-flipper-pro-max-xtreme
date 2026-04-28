import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

type PasswordErrorItem = {
  code?: string;
  message?: string;
};

type PasswordValidationDetail = {
  valid?: boolean;
  message?: string;
  errors?: PasswordErrorItem[];
  min_length?: number;
};

// Renders the signup page and collects security questions.
function SignUp() {
  const REQUIRED_SECURITY_QUESTIONS = 3;
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [passwordErrors, setPasswordErrors] = useState<string[]>([]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const SECURITY_QUESTION_OPTIONS = [
    "What was the name of your first pet?",
    "What city were you born in?",
    "What was the make of your first car?",
    "What elementary school did you attend?",
    "What is your mother's maiden name?",
    "What was the name of your childhood best friend?",
    "What was your favorite teacher's last name?",
    "What was the first concert you attended?",
  ];
  const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);
  const [questions, setQuestions] = useState([
    { question: "", answer: "" },
    { question: "", answer: "" },
    { question: "", answer: "" },
  ]);

  /** Validates all signup form fields: required fields, email format, and password match. Returns error message or empty string. */
  const validateForm = () => {
    if (!username.trim() || !email.trim() || !password || !confirmPassword) {
      return "All fields are required";
    }

    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(email)) {
      return "Please enter a valid email address";
    }

    if (password !== confirmPassword) {
      return "Passwords do not match";
    }

    const selectedQuestions = questions.map((q) => q.question.trim());
    if (selectedQuestions.some((q) => !q)) {
      return "All security questions must be selected";
    }
    if (new Set(selectedQuestions).size !== selectedQuestions.length) {
      return "Security questions must be unique";
    }

    for (const q of questions) {
      if (!q.question.trim() || !q.answer.trim()) {
        return "All security questions and answers are required";
      }
    }

    return "";
  };

  /** Validates form, submits signup credentials to backend, and displays password policy errors if returned by server. */
  const handleSignUp = async (e: React.SubmitEvent) => {
    e.preventDefault();
    setError("");
    setPasswordErrors([]);

    const validationError = validateForm();
    if (validationError) {
      setError(validationError);
      return;
    }

    try {
      setIsSubmitting(true);
      const response = await fetch("/api/signup", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({
          username: username.trim(),
          email: email.trim().toLowerCase(),
          password,
          security_questions: questions.map((q) => ({
            question_text: q.question,
            answer: q.answer,
          })),
        }),
      });

      if (response.ok) {
        navigate("/login");
        return;
      }

      let message = "Unable to create account";
      try {
        const data = (await response.json()) as {
          detail?: string | PasswordValidationDetail;
          message?: string;
        };

        if (typeof data.detail === "string") {
          message = data.detail;
        } else if (data.detail && typeof data.detail === "object") {
          const detailMessage = data.detail.message || data.message;
          const detailErrors = (data.detail.errors || [])
            .map((item) => item.message)
            .filter((item): item is string => Boolean(item));

          if (detailErrors.length > 0) {
            setPasswordErrors(detailErrors);
          }

          message = detailMessage || message;
        } else {
          message = data.message || message;
        }
      } catch {
        // If backend does not return JSON, keep the fallback message.
      }

      setError(message);
    } catch (err) {
      setError("Failed to connect to server");
      console.error(err);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="login-container">
      <div className="login-box">
        <h2>Create Account</h2>
        <form onSubmit={handleSignUp}>
          <div className="form-group">
            <label htmlFor="username">Username:</label>
            <input
              id="username"
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Choose a username"
              autoComplete="username"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="email">Email:</label>
            <input
              id="email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              autoComplete="email"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="password">Password:</label>
            <input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Create a password"
              autoComplete="new-password"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="confirm-password">Confirm Password:</label>
            <input
              id="confirm-password"
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Confirm your password"
              autoComplete="new-password"
              required
            />
          </div>

          <h3>Security Questions</h3>

          <div className="progress-wrapper">
            <div className="progress-label">
              Question {currentQuestionIndex + 1} of{" "}
              {REQUIRED_SECURITY_QUESTIONS}
            </div>
            <div className="progress-bar">
              <div
                className="progress-fill"
                style={{
                  width: `${((currentQuestionIndex + 1) / REQUIRED_SECURITY_QUESTIONS) * 100}%`,
                }}
              />
            </div>
          </div>

          <div className="form-group">
            <label>Security Question {currentQuestionIndex + 1}:</label>
            <select
              value={questions[currentQuestionIndex].question}
              onChange={(e) => {
                const updated = [...questions];
                updated[currentQuestionIndex].question = e.target.value;
                setQuestions(updated);
              }}
              required
            >
              <option value="">Select a question</option>
              {SECURITY_QUESTION_OPTIONS.map((option) => {
                const alreadyUsed = questions.some(
                  (q, index) =>
                    index !== currentQuestionIndex && q.question === option,
                );

                return (
                  <option key={option} value={option} disabled={alreadyUsed}>
                    {option}
                  </option>
                );
              })}
            </select>
          </div>

          <div className="form-group">
            <label>Answer {currentQuestionIndex + 1}:</label>
            <input
              type="text"
              value={questions[currentQuestionIndex].answer}
              onChange={(e) => {
                const updated = [...questions];
                updated[currentQuestionIndex].answer = e.target.value;
                setQuestions(updated);
              }}
              placeholder="Enter your answer"
              required
            />
          </div>

          <div className="question-navigation">
            <button
              type="button"
              onClick={() => {
                setError("");
                setCurrentQuestionIndex((prev) => prev - 1);
              }}
              disabled={currentQuestionIndex === 0}
            >
              Previous
            </button>

            {currentQuestionIndex < REQUIRED_SECURITY_QUESTIONS - 1 ? (
              <button
                type="button"
                onClick={() => {
                  const current = questions[currentQuestionIndex];

                  if (!current.question.trim() || !current.answer.trim()) {
                    setError(
                      "Please select a question and enter an answer before continuing",
                    );
                    return;
                  }

                  setError("");
                  setCurrentQuestionIndex((prev) => prev + 1);
                }}
              >
                Next
              </button>
            ) : (
              <button type="submit" disabled={isSubmitting}>
                {isSubmitting ? "Creating account..." : "Sign up"}
              </button>
            )}
          </div>

          {error && <p className="error">{error}</p>}

          {passwordErrors.length > 0 && (
            <div className="error">
              {passwordErrors.map((item, index) => (
                <p key={`${item}-${index}`}>{item}</p>
              ))}
            </div>
          )}
        </form>

        <button onClick={() => navigate("/")}>Back</button>

        <p className="signup-link">
          Already have an account? <Link to="/login">Login</Link>
        </p>
      </div>
    </div>
  );
}
export default SignUp;
