
import { useEffect, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { resendVerification, verifyEmail } from "../../services/auth";
import { useToast } from "../../context/ToastContext";
import "./AuthPages.css";

interface VerificationLocationState {
  email?: string;
}

const RESEND_COOLDOWN = 60;

export default function VerifyEmailPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const { showToast } = useToast();

  const state = location.state as VerificationLocationState | null;
  const initialEmail = state?.email ?? "";

  const [email, setEmail] = useState(initialEmail);
  const [otp, setOtp] = useState("");
  const [error, setError] = useState("");

  const [isVerifying, setIsVerifying] = useState(false);
  const [isResending, setIsResending] = useState(false);

  const [resendCooldown, setResendCooldown] = useState(
    initialEmail ? RESEND_COOLDOWN : 0
  );

  // Handle the OTP resend countdown.
  useEffect(() => {
    if (resendCooldown <= 0) {
      return;
    }

    const timer = window.setTimeout(() => {
      setResendCooldown((previous) => Math.max(0, previous - 1));
    }, 1000);

    return () => window.clearTimeout(timer);
  }, [resendCooldown]);

  const handleVerify = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (isVerifying || isResending) {
      return;
    }

    setError("");

    const normalizedEmail = email.trim();

    if (!normalizedEmail) {
      setError("Please enter your email address.");
      return;
    }

    if (!/^\d{6}$/.test(otp)) {
      setError("Please enter a valid six-digit verification code.");
      return;
    }

    setIsVerifying(true);

    try {
      await verifyEmail({
        email: normalizedEmail,
        otp,
      });

      showToast(
        "success",
        "Email verified successfully",
        "Your email address is verified. You can now sign in."
      );

      navigate("/login", {
        replace: true,
      });
    } catch (err: any) {
      const detail = err.response?.data?.detail;

      setError(
        typeof detail === "string"
          ? detail
          : typeof detail?.message === "string"
            ? detail.message
            : "Unable to verify your email. Please try again."
      );
    } finally {
      setIsVerifying(false);
    }
  };

  const handleResend = async () => {
    if (isResending || isVerifying || resendCooldown > 0) {
      return;
    }

    setError("");

    const normalizedEmail = email.trim();

    if (!normalizedEmail) {
      setError("Please enter your email address first.");
      return;
    }

    setIsResending(true);

    try {
      const response = await resendVerification(normalizedEmail);

      showToast(
        "success",
        "Verification code sent",
        response.message
      );

      setOtp("");
      setResendCooldown(RESEND_COOLDOWN);
    } catch (err: any) {
      const detail = err.response?.data?.detail;

      setError(
        typeof detail === "string"
          ? detail
          : typeof detail?.message === "string"
            ? detail.message
            : "Unable to resend the verification code. Please try again later."
      );
    } finally {
      setIsResending(false);
    }
  };

  const isBusy = isVerifying || isResending;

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
              Email verification
            </span>
          </div>
        </header>

        <section className="auth-panel auth-verification-panel">
          <div className="auth-panel-heading">
            <span className="auth-kicker">ONE LAST STEP</span>
            <h1>Verify your email</h1>
            <p>
              We've sent a six-digit verification code to your email
              address. Enter it below to activate your account.
            </p>
          </div>

          <div className="auth-verification-content">
            <div className="auth-verification-icon" aria-hidden="true">
              ✉
            </div>

            <form
              onSubmit={handleVerify}
              className="auth-form"
              aria-busy={isBusy}
            >
              <div className="auth-field">
                <label htmlFor="email" className="auth-label">
                  Email address
                </label>

                <input
                  id="email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  className="auth-input auth-verification-email"
                  placeholder="you@example.com"
                  disabled={isBusy}
                />
              </div>

              <div className="auth-field">
                <label htmlFor="otp" className="auth-label">
                  Six-digit verification code
                </label>

                <input
                  id="otp"
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  pattern="[0-9]{6}"
                  maxLength={6}
                  required
                  value={otp}
                  onChange={(event) =>
                    setOtp(event.target.value.replace(/\D/g, "").slice(0, 6))
                  }
                  className="auth-input auth-otp-input"
                  placeholder="000000"
                  disabled={isBusy}
                />
              </div>

              {error && (
                <p role="alert" className="auth-error">
                  {error}
                </p>
              )}

              <button
                type="submit"
                disabled={isBusy}
                className="auth-submit"
              >
                {isVerifying ? (
                  <span className="auth-loading-content">
                    <span className="auth-spinner" aria-hidden="true" />
                    Verifying...
                  </span>
                ) : (
                  <>
                    Verify email
                    <span aria-hidden="true">→</span>
                  </>
                )}
              </button>

              {isVerifying && (
                <span className="auth-sr-only" role="status">
                  Verifying your email address.
                </span>
              )}
            </form>

            <div className="auth-resend">
              <span>Didn't receive the code?</span>

              <button
                type="button"
                onClick={handleResend}
                disabled={isBusy || resendCooldown > 0}
                className="auth-resend-button"
              >
                {isResending ? (
                  <span className="auth-loading-content">
                    <span className="auth-spinner" aria-hidden="true" />
                    Sending...
                  </span>
                ) : resendCooldown > 0 ? (
                  `Resend in 00:${String(resendCooldown).padStart(2, "0")}`
                ) : (
                  "Resend verification code"
                )}
              </button>

              {isResending && (
                <span className="auth-sr-only" role="status">
                  Sending a new verification code.
                </span>
              )}
            </div>

            <Link
              to="/login"
              className="auth-back-link"
              aria-disabled={isBusy}
              onClick={(event) => {
                if (isBusy) event.preventDefault();
              }}
            >
              ← Back to login
            </Link>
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
