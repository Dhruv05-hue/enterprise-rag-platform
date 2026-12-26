
import { useEffect, useState, type FormEvent } from "react";
import { Link, useLocation } from "react-router-dom";

import { forgotPassword, resetPassword } from "../../services/auth";
import { useToast } from "../../context/ToastContext";
import "./AuthPages.css";

interface ResetPasswordLocationState {
  email?: string;
}

const RESEND_COOLDOWN = 60;

export default function ResetPasswordPage() {
  const location = useLocation();
  const { showToast } = useToast();

  const state = location.state as ResetPasswordLocationState | null;
  const initialEmail = state?.email ?? "";

  const [email, setEmail] = useState(initialEmail);
  const [otp, setOtp] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isResending, setIsResending] = useState(false);

  const [resendCooldown, setResendCooldown] = useState(
    initialEmail ? RESEND_COOLDOWN : 0
  );

  const isBusy = isSubmitting || isResending;

  // Manage the OTP resend countdown.
  useEffect(() => {
    if (resendCooldown <= 0) {
      return;
    }

    const timer = window.setTimeout(() => {
      setResendCooldown((previous) => Math.max(0, previous - 1));
    }, 1000);

    return () => window.clearTimeout(timer);
  }, [resendCooldown]);

  // Request another password-reset OTP.
  const handleResend = async () => {
    if (isBusy || resendCooldown > 0) {
      return;
    }

    setError("");
    setSuccess("");

    const normalizedEmail = email.trim();

    if (!normalizedEmail) {
      setError("Please enter your email address first.");
      return;
    }

    setIsResending(true);

    try {
      const response = await forgotPassword(normalizedEmail);

      showToast(
        "success",
        "Reset code request processed",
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
            : "Unable to resend the password-reset code. Please try again later."
      );
    } finally {
      setIsResending(false);
    }
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (isBusy) {
      return;
    }

    setError("");
    setSuccess("");

    const normalizedEmail = email.trim();

    if (!normalizedEmail) {
      setError("Please enter your email address.");
      return;
    }

    if (!/^\d{6}$/.test(otp)) {
      setError("Please enter the complete six-digit OTP.");
      return;
    }

    if (newPassword !== confirmPassword) {
      setError("New password and confirm password do not match.");
      return;
    }

    if (newPassword.length < 12 || newPassword.length > 128) {
      setError("Password must be between 12 and 128 characters.");
      return;
    }

    setIsSubmitting(true);

    try {
      await resetPassword({
        email: normalizedEmail,
        otp,
        new_password: newPassword,
      });

      const successMessage =
        "Your password has been reset successfully. You can now sign in with your new password.";

      setSuccess(successMessage);

      showToast(
        "success",
        "Password changed successfully",
        "Your password has been updated. You can now securely sign in."
      );

      setOtp("");
      setNewPassword("");
      setConfirmPassword("");
      setShowNewPassword(false);
      setShowConfirmPassword(false);
    } catch (err: any) {
      const detail = err.response?.data?.detail;

      if (typeof detail === "string") {
        setError(detail);
      } else if (typeof detail?.message === "string") {
        setError(detail.message);
      } else {
        setError("Unable to reset your password. Please try again.");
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

        <section className="auth-panel auth-reset-panel">
          <div className="auth-panel-heading">
            <span className="auth-kicker">ACCOUNT RECOVERY</span>

            <h1>Reset your password</h1>

            <p>
              Verify your email with the OTP and create a new
              password for your Northstar workspace.
            </p>
          </div>

          <div className="auth-reset-content">
            <div className="auth-verification-icon" aria-hidden="true">
              ◈
            </div>

            <form
              onSubmit={handleSubmit}
              className="auth-form"
              aria-busy={isBusy}
            >
              <div className="auth-field">
                <label htmlFor="reset-email" className="auth-label">
                  Email address
                </label>

                <div className="auth-input-wrap">
                  <span className="auth-input-icon" aria-hidden="true">
                    ✉
                  </span>

                  <input
                    id="reset-email"
                    type="email"
                    autoComplete="email"
                    required
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    className="auth-input"
                    placeholder="you@example.com"
                    disabled={isBusy || Boolean(success)}
                  />
                </div>
              </div>

              <div className="auth-field">
                <label htmlFor="reset-otp" className="auth-label">
                  Six-digit OTP
                </label>

                <div className="auth-input-wrap">
                  <input
                    id="reset-otp"
                    type="text"
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    required
                    maxLength={6}
                    pattern="[0-9]{6}"
                    value={otp}
                    onChange={(event) =>
                      setOtp(event.target.value.replace(/\D/g, "").slice(0, 6))
                    }
                    className="auth-input auth-otp-input"
                    placeholder="000000"
                    disabled={isBusy || Boolean(success)}
                  />
                </div>
              </div>

              <div className="auth-resend">
                <span>Didn't receive the password-reset code?</span>

                <button
                  type="button"
                  onClick={handleResend}
                  disabled={isBusy || resendCooldown > 0 || Boolean(success)}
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
                    "Resend password-reset code"
                  )}
                </button>
              </div>

              <div className="auth-field">
                <label htmlFor="new-password" className="auth-label">
                  New password
                </label>

                <div className="auth-input-wrap">
                  <span className="auth-input-icon" aria-hidden="true">
                    ◈
                  </span>

                  <input
                    id="new-password"
                    type={showNewPassword ? "text" : "password"}
                    autoComplete="new-password"
                    required
                    minLength={12}
                    maxLength={128}
                    value={newPassword}
                    onChange={(event) => setNewPassword(event.target.value)}
                    className="auth-input auth-password-input"
                    placeholder="Enter your new password"
                    disabled={isBusy || Boolean(success)}
                  />

                  <button
                    type="button"
                    className="auth-password-toggle"
                    onClick={() =>
                      setShowNewPassword((previous) => !previous)
                    }
                    aria-label={
                      showNewPassword
                        ? "Hide new password"
                        : "Show new password"
                    }
                    aria-pressed={showNewPassword}
                    disabled={isBusy || Boolean(success)}
                  >
                    {showNewPassword ? "◉" : "◎"}
                  </button>
                </div>
              </div>

              <div className="auth-field">
                <label htmlFor="confirm-password" className="auth-label">
                  Confirm new password
                </label>

                <div className="auth-input-wrap">
                  <span className="auth-input-icon" aria-hidden="true">
                    ◈
                  </span>

                  <input
                    id="confirm-password"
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
                    placeholder="Confirm your new password"
                    disabled={isBusy || Boolean(success)}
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
                    disabled={isBusy || Boolean(success)}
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

              {success && (
                <p role="status" className="auth-success">
                  {success}
                </p>
              )}

              {!success && (
                <button
                  type="submit"
                  disabled={isBusy}
                  className="auth-submit"
                >
                  {isSubmitting ? (
                    <span className="auth-loading-content">
                      <span className="auth-spinner" aria-hidden="true" />
                      Resetting password...
                    </span>
                  ) : (
                    <>
                      Reset password
                      <span aria-hidden="true">→</span>
                    </>
                  )}
                </button>
              )}

              {isBusy && (
                <span className="auth-sr-only" role="status">
                  {isSubmitting
                    ? "Resetting your password."
                    : "Sending a new password-reset code."}
                </span>
              )}

              {success && (
                <Link to="/login" className="auth-submit auth-reset-login">
                  Continue to login
                  <span aria-hidden="true">→</span>
                </Link>
              )}
            </form>

            {!success && (
              <Link to="/forgot-password" className="auth-back-link">
                ← Request another OTP
              </Link>
            )}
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
