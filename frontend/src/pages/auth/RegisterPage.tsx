
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { register } from "../../services/auth";
import { useToast } from "../../context/ToastContext";
import "./AuthPages.css";

export default function RegisterPage() {
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (isSubmitting) {
      return;
    }

    setError("");

    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    if (password.length < 12 || password.length > 128) {
      setError("Password must be between 12 and 128 characters.");
      return;
    }

    setIsSubmitting(true);

    try {
      const normalizedEmail = email.trim();

      await register({
        email: normalizedEmail,
        password,
      });

      showToast(
        "success",
        "Account created successfully",
        "Your account is ready. Check your email for the verification code."
      );

      navigate("/verify-email", {
        replace: true,
        state: { email: normalizedEmail },
      });
    } catch (err: any) {
      const detail = err.response?.data?.detail;

      setError(
        typeof detail === "string"
          ? detail
          : "Unable to create your account. Please try again."
      );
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

          <div className="auth-nav-right">
            <span className="auth-secure-pill">
              <span className="auth-status-dot" />
              Secure registration
            </span>
          </div>
        </header>

        <section className="auth-panel auth-registration-panel">
          <div className="auth-panel-heading">
            <span className="auth-kicker">JOIN NORTHSTAR</span>
            <h1>Create your account</h1>
            <p>
              Start building a smarter workspace for your documents
              and knowledge.
            </p>
          </div>

          <div className="auth-content auth-registration-content">
            <div className="auth-form-column">
              <form
                onSubmit={handleSubmit}
                className="auth-form"
                aria-busy={isSubmitting}
              >
                <div className="auth-field">
                  <label htmlFor="email" className="auth-label">
                    Email address
                  </label>

                  <div className="auth-input-wrap">
                    <span className="auth-input-icon" aria-hidden="true">
                      ✉
                    </span>

                    <input
                      id="email"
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

                <div className="auth-field">
                  <label htmlFor="password" className="auth-label">
                    Password
                  </label>

                  <div className="auth-input-wrap">
                    <span className="auth-input-icon" aria-hidden="true">
                      ◈
                    </span>

                    <input
                      id="password"
                      type={showPassword ? "text" : "password"}
                      autoComplete="new-password"
                      required
                      minLength={12}
                      maxLength={128}
                      value={password}
                      onChange={(event) => setPassword(event.target.value)}
                      className="auth-input auth-password-input"
                      placeholder="At least 12 characters"
                      disabled={isSubmitting}
                    />

                    <button
                      type="button"
                      className="auth-password-toggle"
                      onClick={() =>
                        setShowPassword((previous) => !previous)
                      }
                      aria-label={
                        showPassword ? "Hide password" : "Show password"
                      }
                      aria-pressed={showPassword}
                      disabled={isSubmitting}
                    >
                      {showPassword ? "◉" : "◎"}
                    </button>
                  </div>
                </div>

                <div className="auth-field">
                  <label htmlFor="confirmPassword" className="auth-label">
                    Confirm password
                  </label>

                  <div className="auth-input-wrap">
                    <span className="auth-input-icon" aria-hidden="true">
                      ◈
                    </span>

                    <input
                      id="confirmPassword"
                      type={showConfirmPassword ? "text" : "password"}
                      autoComplete="new-password"
                      required
                      minLength={12}
                      maxLength={128}
                      value={confirmPassword}
                      onChange={(event) =>
                        setConfirmPassword(event.target.value)
                      }
                      className="auth-input auth-password-input"
                      placeholder="Re-enter your password"
                      disabled={isSubmitting}
                    />

                    <button
                      type="button"
                      className="auth-password-toggle"
                      onClick={() =>
                        setShowConfirmPassword((previous) => !previous)
                      }
                      aria-label={
                        showConfirmPassword
                          ? "Hide confirm password"
                          : "Show confirm password"
                      }
                      aria-pressed={showConfirmPassword}
                      disabled={isSubmitting}
                    >
                      {showConfirmPassword ? "◉" : "◎"}
                    </button>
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
                      Creating account...
                    </span>
                  ) : (
                    <>
                      Create account
                      <span aria-hidden="true">→</span>
                    </>
                  )}
                </button>

                {isSubmitting && (
                  <span className="auth-sr-only" role="status">
                    Creating your Northstar account.
                  </span>
                )}
              </form>

              <div className="auth-forgot">
                <span>Already have an account? </span>
                <Link to="/login">Sign in</Link>
              </div>
            </div>

            <div className="auth-divider" />

            <aside className="auth-product-column">
              <div className="auth-product-icon">✧</div>

              <span className="auth-product-label">
                YOUR KNOWLEDGE WORKSPACE
              </span>

              <h2>
                Everything you know, connected in one place.
              </h2>

              <p>
                Create your workspace and experience intelligent
                document retrieval powered by AI.
              </p>

              <div className="auth-capabilities">
                <div className="auth-capability">
                  <span>01</span>
                  <div>
                    <strong>Secure account</strong>
                    <small>Your own authenticated workspace.</small>
                  </div>
                </div>

                <div className="auth-capability">
                  <span>02</span>
                  <div>
                    <strong>Email verification</strong>
                    <small>Verify your email before signing in.</small>
                  </div>
                </div>

                <div className="auth-capability">
                  <span>03</span>
                  <div>
                    <strong>AI-powered knowledge</strong>
                    <small>Discover insights from your documents.</small>
                  </div>
                </div>
              </div>
            </aside>
          </div>

          <div className="auth-panel-bottom">
            Secure authentication · Private workspace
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
