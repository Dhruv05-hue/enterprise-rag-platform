
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { forgotPassword } from "../../services/auth";
import { useToast } from "../../context/ToastContext";
import "./AuthPages.css";

export default function ForgotPasswordPage() {
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (isSubmitting) {
      return;
    }

    setError("");

    const normalizedEmail = email.trim();

    if (!normalizedEmail) {
      setError("Please enter your email address.");
      return;
    }

    setIsSubmitting(true);

    try {
      await forgotPassword(normalizedEmail);

      showToast(
        "success",
        "Request processed",
        "If an account exists for this email, password-reset instructions have been sent."
      );

      navigate("/reset-password", {
        state: { email: normalizedEmail },
      });
    } catch (err: any) {
      const detail = err.response?.data?.detail;

      if (typeof detail === "string") {
        setError(detail);
      } else if (typeof detail?.message === "string") {
        setError(detail.message);
      } else {
        setError(
          "Unable to process your request. Please try again."
        );
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <main className="auth-page">
      <div className="auth-atmosphere" aria-hidden="true">
        <div className="auth-glow auth-glow-one" />
        <div className="auth-glow auth-glow-two" />
        <div className="auth-grid" />
      </div>

      <div className="auth-shell">
        <header className="auth-navbar">
          <Link to="/login" className="auth-brand">
            <span className="auth-brand-icon">✦</span>
            <span>NORTHSTAR</span>
          </Link>

          <div className="auth-nav-links" aria-label="Platform">
            <span>About</span>
            <span>Features</span>
            <span>Platform</span>
          </div>

          <div className="auth-nav-right">
            <Link to="/login" className="auth-nav-login">
              Login
            </Link>

            <span className="auth-secure-pill">
              <span className="auth-status-dot" />
              Secure access
            </span>
          </div>
        </header>

        <section className="auth-panel auth-recovery-panel">
          <div className="auth-panel-heading">
            <span className="auth-kicker">
              ACCOUNT RECOVERY
            </span>

            <h1>Forgot your password?</h1>

            <p>
              Enter your registered email address and we'll help
              you recover access to your Northstar workspace.
            </p>
          </div>

          <div className="auth-recovery-content">
            <div className="auth-verification-icon" aria-hidden="true">
              ✉
            </div>

            <form
              onSubmit={handleSubmit}
              className="auth-form"
              aria-busy={isSubmitting}
            >
              <div className="auth-field">
                <label htmlFor="recovery-email" className="auth-label">
                  Email address
                </label>

                <div className="auth-input-wrap">
                  <span className="auth-input-icon" aria-hidden="true">
                    ✉
                  </span>

                  <input
                    id="recovery-email"
                    type="email"
                    autoComplete="email"
                    required
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    className="auth-input"
                    placeholder="you@example.com"
                    disabled={isSubmitting}
                  />
                </div>
              </div>

              {error && (
                <p role="alert" className="auth-error">
                  {error}
                </p>
              )}

              <button
                type="submit"
                disabled={isSubmitting}
                className="auth-submit"
              >
                {isSubmitting ? (
                  <span className="auth-loading-content">
                    <span className="auth-spinner" aria-hidden="true" />
                    Sending request...
                  </span>
                ) : (
                  <>
                    Continue
                    <span aria-hidden="true">→</span>
                  </>
                )}
              </button>

              {isSubmitting && (
                <span className="auth-sr-only" role="status">
                  Processing your password recovery request.
                </span>
              )}
            </form>

            <Link to="/login" className="auth-back-link">
              ← Back to login
            </Link>
          </div>

          <div className="auth-panel-bottom">
            <span>Secure authentication · Private workspace</span>
            <span>Powered by Northstar</span>
          </div>
        </section>

        <footer className="auth-footer">
          <span>Terms &amp; Privacy</span>
          <span>© Northstar 2026</span>
        </footer>
      </div>
    </main>
  );
}
