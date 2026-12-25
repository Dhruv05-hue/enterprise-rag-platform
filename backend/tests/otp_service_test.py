
from datetime import datetime, timedelta, timezone

import pytest

from app.core.config import settings
from app.database.models.auth_otp import AuthOTP
from app.database.models.user import User
from app.ingestion.otp_service import (
    create_otp,
    OTPRateLimitError,
    verify_otp_hash,
    verify_and_consume_otp
)

import uuid


@pytest.fixture
def otp_test_user(test_db_session):
    unique_email = f"otp_test_{uuid.uuid4().hex}@example.com"

    user = User(
        email=unique_email,
        hashed_password="test_password_hash",
        is_active=True,
        email_verified=False,
    )

    test_db_session.add(user)
    test_db_session.flush()

    return user


def test_create_otp_stores_hash_not_plaintext(
    test_db_session,
    otp_test_user,
):
    otp = create_otp(
        test_db_session,
        otp_test_user.id,
        "email_verification",
    )

    record = (
        test_db_session.query(AuthOTP)
        .filter_by(user_id=otp_test_user.id)
        .one()
    )

    assert len(otp) == 6
    assert otp.isdigit()
    assert record.otp_hash != otp
    assert verify_otp_hash(otp, record.otp_hash)
    assert record.attempts == 0
    assert record.consumed_at is None


def test_resend_cooldown(
    test_db_session,
    otp_test_user,
):
    create_otp(
        test_db_session,
        otp_test_user.id,
        "email_verification",
    )

    with pytest.raises(OTPRateLimitError):
        create_otp(
            test_db_session,
            otp_test_user.id,
            "email_verification",
        )


def test_hourly_send_limit(
    test_db_session,
    otp_test_user,
):
    for _ in range(settings.otp_max_sends_per_hour):
        create_otp(
            test_db_session,
            otp_test_user.id,
            "email_verification",
        )

        # Simulate 61 seconds passing while keeping
        # all requests within the previous hour.
        latest = (
            test_db_session.query(AuthOTP)
            .filter_by(
                user_id=otp_test_user.id,
                purpose="email_verification",
            )
            .order_by(AuthOTP.created_at.desc())
            .first()
        )

        latest.created_at = (
            datetime.now(timezone.utc)
            - timedelta(seconds=61)
        )

        test_db_session.flush()

    with pytest.raises(OTPRateLimitError):
        create_otp(
            test_db_session,
            otp_test_user.id,
            "email_verification",
        )


def test_new_otp_invalidates_previous_otp(
    test_db_session,
    otp_test_user,
):
    first_otp = create_otp(
        test_db_session,
        otp_test_user.id,
        "email_verification",
    )

    first_record = (
        test_db_session.query(AuthOTP)
        .filter_by(user_id=otp_test_user.id)
        .one()
    )

    first_record.created_at = (
        datetime.now(timezone.utc)
        - timedelta(seconds=61)
    )

    test_db_session.flush()

    second_otp = create_otp(
        test_db_session,
        otp_test_user.id,
        "email_verification",
    )

    assert first_otp != second_otp
    assert first_record.consumed_at is not None




def test_correct_otp_is_consumed(
    test_db_session,
    otp_test_user,
):
    otp = create_otp(
        test_db_session,
        otp_test_user.id,
        "email_verification",
    )

    result = verify_and_consume_otp(
        test_db_session,
        otp_test_user.id,
        "email_verification",
        otp,
    )

    assert result is True

    record = (
        test_db_session.query(AuthOTP)
        .filter_by(user_id=otp_test_user.id)
        .one()
    )

    assert record.consumed_at is not None

    # Reusing the same OTP must fail.
    test_db_session.commit()

    assert verify_and_consume_otp(
        test_db_session,
        otp_test_user.id,
        "email_verification",
        otp,
    ) is False

    test_db_session.commit()


def test_incorrect_otp_increments_attempts(
    test_db_session,
    otp_test_user,
):
    otp = create_otp(
        test_db_session,
        otp_test_user.id,
        "email_verification",
    )

    wrong_otp = (
        "000000" if otp != "000000" else "000001"
    )

    result = verify_and_consume_otp(
        test_db_session,
        otp_test_user.id,
        "email_verification",
        wrong_otp,
    )

    assert result is False

    # Commit failed-attempt counter.
    test_db_session.commit()

    record = (
        test_db_session.query(AuthOTP)
        .filter_by(user_id=otp_test_user.id)
        .one()
    )

    assert record.attempts == 1
    assert record.consumed_at is None


def test_otp_expires(
    test_db_session,
    otp_test_user,
):
    otp = create_otp(
        test_db_session,
        otp_test_user.id,
        "email_verification",
    )

    record = (
        test_db_session.query(AuthOTP)
        .filter_by(user_id=otp_test_user.id)
        .one()
    )

    record.expires_at = (
        datetime.now(timezone.utc)
        - timedelta(seconds=1)
    )

    test_db_session.flush()

    result = verify_and_consume_otp(
        test_db_session,
        otp_test_user.id,
        "email_verification",
        otp,
    )

    assert result is False

    test_db_session.commit()

    assert record.consumed_at is not None



def test_otp_is_consumed_after_max_failed_attempts(
    test_db_session,
    otp_test_user,
):
    otp = create_otp(
        test_db_session,
        otp_test_user.id,
        "email_verification",
    )
    test_db_session.commit()

    for _ in range(settings.otp_max_attempts):
        result = verify_and_consume_otp(
            test_db_session,
            otp_test_user.id,
            "email_verification",
            "000000" if otp != "000000" else "111111",
        )

        assert result is False
        test_db_session.commit()

    otp_record = (
        test_db_session.query(AuthOTP)
        .filter_by(
            user_id=otp_test_user.id,
            purpose="email_verification",
        )
        .one()
    )

    assert otp_record.attempts == settings.otp_max_attempts
    assert otp_record.consumed_at is not None


def test_otp_purpose_isolation(
    test_db_session,
    otp_test_user,
):
    verification_otp = create_otp(
        test_db_session,
        otp_test_user.id,
        "email_verification",
    )
    test_db_session.commit()

    # An email verification OTP must not work for password reset.
    result = verify_and_consume_otp(
        test_db_session,
        otp_test_user.id,
        "password_reset",
        verification_otp,
    )

    assert result is False
    test_db_session.commit()

    # The same OTP must still work for its intended purpose.
    result = verify_and_consume_otp(
        test_db_session,
        otp_test_user.id,
        "email_verification",
        verification_otp,
    )

    assert result is True
    test_db_session.commit()