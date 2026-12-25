
import httpx

from app.core.config import settings


BREVO_EMAIL_API_URL = "https://api.brevo.com/v3/smtp/email"


class EmailDeliveryError(Exception):
    """Raised when transactional email delivery fails."""


def send_email(
    to_email: str,
    subject: str,
    html_content: str,
    text_content: str,
) -> None:
    api_key = settings.brevo_api_key
    sender_email = settings.brevo_sender_email

    if not api_key or not sender_email:
        raise EmailDeliveryError("Email service is not configured.")

    payload = {
        "sender": {
            "name": settings.brevo_sender_name,
            "email": sender_email,
        },
        "to": [{"email": to_email}],
        "subject": subject,
        "htmlContent": html_content,
        "textContent": text_content,
    }

    headers = {
        "accept": "application/json",
        "api-key": api_key,
        "content-type": "application/json",
    }

    try:
        response = httpx.post(
            BREVO_EMAIL_API_URL,
            json=payload,
            headers=headers,
            timeout=15.0,
        )
        response.raise_for_status()

    except httpx.HTTPError as exc:
        # Do not expose API keys, provider responses, or email contents.
        raise EmailDeliveryError(
            "Unable to deliver the email."
        ) from exc



def send_otp_email(
    to_email: str,
    otp: str,
    purpose: str,
) -> None:
    if purpose == "email_verification":
        subject = "Verify your Enterprise RAG Platform account"
        heading = "Verify your email address"
        message = "Use the following OTP to verify your email address."

    elif purpose == "password_reset":
        subject = "Enterprise RAG Platform password reset"
        heading = "Reset your password"
        message = "Use the following OTP to reset your password."

    else:
        raise ValueError("Invalid OTP email purpose.")

    html_content = f"""
    <html>
        <body>
            <h2>{heading}</h2>
            <p>{message}</p>
            <h1 style="letter-spacing: 8px;">{otp}</h1>
            <p>This OTP expires in 10 minutes.</p>
            <p>If you did not request this, you can ignore this email.</p>
        </body>
    </html>
    """

    text_content = (
        f"{heading}\n\n"
        f"{message}\n\n"
        f"Your OTP: {otp}\n\n"
        "This OTP expires in 10 minutes.\n"
        "If you did not request this, you can ignore this email."
    )

    send_email(
        to_email=to_email,
        subject=subject,
        html_content=html_content,
        text_content=text_content,
    )

