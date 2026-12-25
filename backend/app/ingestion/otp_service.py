
import hashlib
import hmac
import secrets

from app.core.config import settings
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.models.auth_otp import AuthOTP
from app.database.models.user import User




OTP_LENGTH = 6
ALLOWED_PURPOSES = {
    "email_verification",
    "password_reset",
}


class OTPRateLimitError(Exception):
    """Raised when an OTP request exceeds allowed limits."""


class OTPUserNotFoundError(Exception):
    """Raised when the requested user does not exist."""

def generate_otp() -> str:
    """
    Generate a cryptographically secure six-digit OTP.
    Leading zeros are allowed.
    """
    return f"{secrets.randbelow(10 ** OTP_LENGTH):06d}"


def hash_otp(otp: str) -> str:
    """
    Hash an OTP using HMAC-SHA256 and a dedicated secret.
    """
    if not settings.otp_hash_secret:
        raise RuntimeError("OTP hashing secret is not configured.")

    if len(otp) != OTP_LENGTH or not otp.isdigit():
        raise ValueError("OTP must contain exactly six digits.")

    return hmac.new(
        settings.otp_hash_secret.encode("utf-8"),
        otp.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def verify_otp_hash(plain_otp: str, stored_hash: str) -> bool:
    """
    Securely compare a submitted OTP against its stored hash.
    """
    if not plain_otp or not stored_hash:
        return False

    if len(plain_otp) != OTP_LENGTH or not plain_otp.isdigit():
        return False

    calculated_hash = hash_otp(plain_otp)

    return hmac.compare_digest(
        calculated_hash,
        stored_hash,
    )


def create_otp(
    db: Session,
    user_id: int,
    purpose: str,
) -> str:
    """
    Create and store a new OTP.

    Enforces:
    - Valid OTP purpose
    - 60-second resend cooldown
    - Maximum sends per hour
    - Invalidation of previous active OTPs

    The caller is responsible for committing or rolling
    back the transaction.

    Returns the plaintext OTP for email delivery.
    """

    if purpose not in ALLOWED_PURPOSES:
        raise ValueError("Invalid OTP purpose.")

    now = datetime.now(timezone.utc)
    one_hour_ago = now - timedelta(hours=1)

    # Lock the user row to serialize OTP creation
    # requests for the same user.
    user = db.execute(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
    ).scalar_one_or_none()

    if user is None:
        raise OTPUserNotFoundError("User does not exist.")

    # Find the latest OTP created for this purpose.
    latest_otp = db.execute(
        select(AuthOTP)
        .where(
            AuthOTP.user_id == user_id,
            AuthOTP.purpose == purpose,
        )
        .order_by(AuthOTP.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    # Enforce resend cooldown.
    if latest_otp is not None:
        elapsed_seconds = (
            now - latest_otp.created_at
        ).total_seconds()

        if elapsed_seconds < settings.otp_resend_cooldown_seconds:
            raise OTPRateLimitError(
                "Please wait before requesting another OTP."
            )

    # Count all OTP requests for this user and purpose
    # within the previous hour.
    hourly_count = db.execute(
        select(func.count(AuthOTP.id))
        .where(
            AuthOTP.user_id == user_id,
            AuthOTP.purpose == purpose,
            AuthOTP.created_at >= one_hour_ago,
        )
    ).scalar_one()

    if hourly_count >= settings.otp_max_sends_per_hour:
        raise OTPRateLimitError(
            "OTP request limit exceeded."
        )

    # Invalidate all previous unused OTPs for this purpose.
    previous_otps = db.execute(
        select(AuthOTP)
        .where(
            AuthOTP.user_id == user_id,
            AuthOTP.purpose == purpose,
            AuthOTP.consumed_at.is_(None),
        )
        .with_for_update()
    ).scalars().all()

    for previous_otp in previous_otps:
        previous_otp.consumed_at = now

    # Generate and hash the new OTP.
    plain_otp = generate_otp()
    hashed_otp = hash_otp(plain_otp)

    otp_record = AuthOTP(
        user_id=user_id,
        purpose=purpose,
        otp_hash=hashed_otp,
        attempts=0,
        expires_at=now + timedelta(
            minutes=settings.otp_expiry_minutes
        ),
    )

    db.add(otp_record)

    # Send nothing to the database until the caller commits.
    db.flush()

    return plain_otp




def invalidate_otp(
    db: Session,
    user_id: int,
    purpose: str,
    plain_otp: str,
) -> None:
    """
    Invalidate a specific OTP after email delivery fails.

    The caller is responsible for committing or rolling
    back the transaction.
    """

    if purpose not in ALLOWED_PURPOSES:
        raise ValueError("Invalid OTP purpose.")

    hashed_otp = hash_otp(plain_otp)

    otp_record = db.execute(
        select(AuthOTP)
        .where(
            AuthOTP.user_id == user_id,
            AuthOTP.purpose == purpose,
            AuthOTP.otp_hash == hashed_otp,
            AuthOTP.consumed_at.is_(None),
        )
        .with_for_update()
    ).scalar_one_or_none()

    if otp_record is not None:
        otp_record.consumed_at = datetime.now(timezone.utc)
        db.flush()




def verify_and_consume_otp(
    db: Session,
    user_id: int,
    purpose: str,
    plain_otp: str,
) -> bool:
    """
    Verify an OTP and consume it exactly once.

    Returns:
        True: OTP successfully verified and consumed.
        False: OTP invalid, expired, missing, or exhausted.

    The caller MUST commit the transaction even when
    False is returned, so failed attempts are persisted.
    """

    if purpose not in ALLOWED_PURPOSES:
        raise ValueError("Invalid OTP purpose.")

    now = datetime.now(timezone.utc)

    # Savepoint protects the attempt update from accidental
    # rollback within this function's verification logic.
    with db.begin_nested():

        otp_record = db.execute(
            select(AuthOTP)
            .where(
                AuthOTP.user_id == user_id,
                AuthOTP.purpose == purpose,
                AuthOTP.consumed_at.is_(None),
            )
            .order_by(AuthOTP.created_at.desc())
            .limit(1)
            .with_for_update()
        ).scalar_one_or_none()

        if otp_record is None:
            return False

        # Reject expired OTPs.
        if otp_record.expires_at <= now:
            otp_record.consumed_at = now
            db.flush()
            return False

        # Reject OTPs that have exhausted their attempts.
        if otp_record.attempts >= settings.otp_max_attempts:
            otp_record.consumed_at = now
            db.flush()
            return False

        # Check submitted OTP.
        if not verify_otp_hash(
            plain_otp,
            otp_record.otp_hash,
        ):
            otp_record.attempts += 1

            # Consume OTP after the final failed attempt.
            if otp_record.attempts >= settings.otp_max_attempts:
                otp_record.consumed_at = now

            db.flush()
            return False

        # Successful verification: consume the OTP.
        otp_record.consumed_at = now
        db.flush()

        return True
