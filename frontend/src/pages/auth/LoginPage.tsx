
  import { useState, type FormEvent } from "react";
  import { Link, useNavigate } from "react-router-dom";
  import { useAuth } from "../../context/AuthContext";
  import { useToast } from "../../context/ToastContext";
  import "./LoginPage.css";

  export default function LoginPage() {
    const { login } = useAuth();
    const { showToast } = useToast();
    const navigate = useNavigate();

    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [showPassword, setShowPassword] = useState(false);
    const [error, setError] = useState("");
    const [isSubmitting, setIsSubmitting] = useState(false);

    const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();

      if (isSubmitting) {
        return;
      }

      setError("");

      const normalizedEmail = email.trim();

      if (!normalizedEmail || !password) {
        setError("Please enter your email address and password.");
        return;
      }

      setIsSubmitting(true);

      try {
        await login(normalizedEmail, password);

        showToast(
          "success",
          "Login successful",
          "Welcome back! You are now securely signed in."
        );

        navigate("/dashboard", { replace: true });
      } catch (err: any) {
        const detail = err.response?.data?.detail;

        if (detail?.code === "EMAIL_NOT_VERIFIED") {
          setError(detail.message);
        } else if (typeof detail === "string") {
          setError(detail);
        } else {
          setError("Unable to sign in. Please try again.");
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
              <span className="auth-nav-login">Login</span>
              <span className="auth-secure-pill">
                <span className="auth-status-dot" />
                Secure access
              </span>
            </div>
          </header>

          <section className="auth-panel">
            <div className="auth-panel-heading">
              <span className="auth-kicker">NORTHSTAR WORKSPACE</span>
              <h1>Login to your account</h1>
              <p>
                Access your knowledge workspace and unlock intelligent
                insights from your documents.
              </p>
            </div>

            <div className="auth-content">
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
                        autoComplete="current-password"
                        required
                        value={password}
                        onChange={(event) => setPassword(event.target.value)}
                        className="auth-input auth-password-input"
                        placeholder="Enter your password"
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

                  {error && (
                    <div className="auth-error" role="alert">
                      {error}
                    </div>
                  )}

                  <button
                    type="submit"
                    disabled={isSubmitting}
                    className="auth-submit"
                  >
                    {isSubmitting ? (
                      <span className="auth-loading-content">
                        <span className="auth-spinner" aria-hidden="true" />
                        Signing in...
                      </span>
                    ) : (
                      <>
                        Login to your account
                        <span aria-hidden="true">→</span>
                      </>
                    )}
                  </button>

                  {isSubmitting && (
                    <span className="auth-sr-only" role="status">
                      Signing in to your Northstar workspace.
                    </span>
                  )}
                </form>

                <div className="auth-forgot">
                  <Link to="/forgot-password">Forgot password?</Link>
                </div>
              </div>

              <div className="auth-divider" />

              <aside className="auth-product-column">
                <div className="auth-product-icon">✧</div>

                <span className="auth-product-label">
                  YOUR INTELLIGENCE WORKSPACE
                </span>

                <h2>
                  Knowledge is more powerful when it's connected.
                </h2>

                <p>
                  Bring your documents together, discover relevant context,
                  and get AI-powered answers from your knowledge base.
                </p>

                <div className="auth-capabilities">
                  <div className="auth-capability">
                    <span>01</span>
                    <div>
                      <strong>Document intelligence</strong>
                      <small>
                        Turn documents into searchable knowledge.
                      </small>
                    </div>
                  </div>

                  <div className="auth-capability">
                    <span>02</span>
                    <div>
                      <strong>Contextual retrieval</strong>
                      <small>Find information that matters.</small>
                    </div>
                  </div>

                  <div className="auth-capability">
                    <span>03</span>
                    <div>
                      <strong>AI-powered answers</strong>
                      <small>Get answers grounded in your content.</small>
                    </div>
                  </div>
                </div>
              </aside>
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
