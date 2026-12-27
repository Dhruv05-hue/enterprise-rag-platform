
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)
from app.core.config import settings
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.rate_limiter import limiter
from app.database.dependencies import get_db
from app.database.models import User
from app.ingestion.otp_service import create_otp
from app.ingestion.email_service import (
    send_otp_email,
    EmailDeliveryError,
)
from app.security.csrf_service import create_csrf_token
from app.schemas.auth import (
    UserRegisterRequest,
    UserResponse,
    TokenResponse,
    OTPVerificationRequest,
    ResendOTPRequest,
    ForgotPasswordRequest,
    PasswordResetRequest
)

from app.security.password_service import (
    hash_password,
    verify_password
)

from app.security.token_service import create_access_token
from app.security.audit_service import log_audit_event
from app.security.audit_events import AuditEvents

from app.api.dependencies import get_current_user

from app.ingestion.otp_service import (
    create_otp,
    verify_and_consume_otp,
    OTPRateLimitError,
    invalidate_otp
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)




@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
@limiter.limit("6/hour")
def register_user(
    request: Request,
    user_request: UserRegisterRequest,
    db: Session = Depends(get_db)
):
    email = user_request.email.strip().lower()

    existing_user = db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists."
        )

    user = User(
        email=email,
        hashed_password=hash_password(user_request.password),
        is_active=True,
        email_verified=False,
    )

    try:
        # 1. Stage the user inside the current transaction.
        db.add(user)
        db.flush()

        # 2. Generate and stage the OTP.
        otp = create_otp(
            db=db,
            user_id=user.id,
            purpose="email_verification",
        )

        # 3. Stage the audit event in the same transaction.
        log_audit_event(
            db=db,
            action=AuditEvents.USER_REGISTERED,
            user_id=user.id,
            resource_type="user",
            resource_id=str(user.id),
            details={
                "message": "User registered; email verification pending"
            },
            ip_address=request.client.host if request.client else None
        )

        # 4. Submit the OTP email before committing.
        send_otp_email(
            to_email=email,
            otp=otp,
            purpose="email_verification",
        )

        # 5. Commit only after successful email submission.
        db.commit()
        db.refresh(user)

        return user

    except EmailDeliveryError:
        # Removes the staged user, OTP and audit event.
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "We could not send your verification email. "
                "No account was created. Please try registering again later."
            ),
        )

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists."
        )

    except Exception:
        db.rollback()
        raise




@router.post("/verify-email")
@limiter.limit("10/minute")
def verify_email(
    request: Request,
    verification_request: OTPVerificationRequest,
    db: Session = Depends(get_db),
):
    email = verification_request.email.strip().lower()

    user = db.scalar(
        select(User).where(User.email == email)
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification OTP.",
        )

    if user.email_verified:
        return {
            "message": "Email address is already verified."
        }

    try:
        is_valid = verify_and_consume_otp(
            db=db,
            user_id=user.id,
            purpose="email_verification",
            plain_otp=verification_request.otp,
        )

        if not is_valid:
            log_audit_event(
                db=db,
                action=AuditEvents.EMAIL_VERIFICATION_FAILED,
                user_id=user.id,
                resource_type="authentication",
                resource_id=str(user.id),
                details={
                    "reason": "invalid_or_expired_otp"
                },
                ip_address=request.client.host if request.client else None,
            )

            # Commit failed attempts and OTP consumption.
            db.commit()

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired verification OTP.",
            )

        user.email_verified = True

        log_audit_event(
            db=db,
            action=AuditEvents.EMAIL_VERIFICATION_SUCCESS,
            user_id=user.id,
            resource_type="authentication",
            resource_id=str(user.id),
            details={
                "message": "Email address verified successfully"
            },
            ip_address=request.client.host if request.client else None,
        )

        db.commit()

    except HTTPException:
        raise

    except Exception:
        db.rollback()
        raise

    return {
        "message": "Email address verified successfully."
    }


@router.post("/resend-verification")
@limiter.limit("3/hour")
def resend_verification(
    request: Request,
    resend_request: ResendOTPRequest,
    db: Session = Depends(get_db),
):
    email = resend_request.email.strip().lower()

    generic_response = {
        "message": (
            "If the account exists and requires verification, "
            "a verification email will be sent."
        )
    }

    user = db.scalar(
        select(User).where(User.email == email)
    )

    if user is None or user.email_verified:
        return generic_response

    try:
        otp = create_otp(
            db=db,
            user_id=user.id,
            purpose="email_verification",
        )

        db.commit()

    except OTPRateLimitError:
        db.rollback()
        return generic_response

    except Exception:
        db.rollback()
        raise

    try:
        send_otp_email(
            to_email=user.email,
            otp=otp,
            purpose="email_verification",
        )

        log_audit_event(
            db=db,
            action=AuditEvents.EMAIL_VERIFICATION_OTP_SENT,
            user_id=user.id,
            resource_type="authentication",
            resource_id=str(user.id),
            details={
                "message": "Email verification OTP sent"
            },
            ip_address=request.client.host if request.client else None,
        )

        db.commit()

    except EmailDeliveryError:
        try:
            invalidate_otp(
                db=db,
                user_id=user.id,
                purpose="email_verification",
                plain_otp=otp,
            )
            db.commit()

        except Exception:
            db.rollback()
            raise

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to send verification email. Please try again later.",
        )

    except Exception:
        db.rollback()
        raise

    return generic_response



@router.post("/forgot-password")
@limiter.limit("3/hour")
def forgot_password(
    request: Request,
    forgot_request: ForgotPasswordRequest,
    db: Session = Depends(get_db),
):
    email = forgot_request.email.strip().lower()

    generic_response = {
        "message": (
            "If an eligible account exists, "
            "a password-reset email will be sent."
        )
    }

    user = db.scalar(
        select(User).where(User.email == email)
    )

    if user is None or not user.is_active or not user.email_verified:
        return generic_response

    try:
        otp = create_otp(
            db=db,
            user_id=user.id,
            purpose="password_reset",
        )

        db.commit()

    except OTPRateLimitError:
        db.rollback()
        return generic_response

    except Exception:
        db.rollback()
        raise

    try:
        send_otp_email(
            to_email=user.email,
            otp=otp,
            purpose="password_reset",
        )

        log_audit_event(
            db=db,
            action=AuditEvents.PASSWORD_RESET_OTP_SENT,
            user_id=user.id,
            resource_type="authentication",
            resource_id=str(user.id),
            details={
                "message": "Password reset OTP sent"
            },
            ip_address=request.client.host if request.client else None,
        )

        db.commit()

    except EmailDeliveryError:
        try:
            invalidate_otp(
                db=db,
                user_id=user.id,
                purpose="password_reset",
                plain_otp=otp,
            )
            db.commit()

        except Exception:
            db.rollback()
            raise

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to send the password-reset email. Please try again later.",
        )

    except Exception:
        db.rollback()
        raise

    return generic_response



@router.post("/reset-password")
@limiter.limit("5/minute")
def reset_password(
    request: Request,
    reset_request: PasswordResetRequest,
    db: Session = Depends(get_db),
):
    email = reset_request.email.strip().lower()

    user = db.scalar(
        select(User)
        .where(User.email == email)
        .with_for_update()
    )

    if user is None or not user.is_active or not user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password-reset OTP.",
        )

    try:
        is_valid = verify_and_consume_otp(
            db=db,
            user_id=user.id,
            purpose="password_reset",
            plain_otp=reset_request.otp,
        )

        if not is_valid:
            log_audit_event(
                db=db,
                action=AuditEvents.PASSWORD_RESET_FAILED,
                user_id=user.id,
                resource_type="authentication",
                resource_id=str(user.id),
                details={
                    "reason": "invalid_or_expired_otp"
                },
                ip_address=request.client.host if request.client else None,
            )

            db.commit()

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired password-reset OTP.",
            )

        user.hashed_password = hash_password(
            reset_request.new_password
        )

        # Revoke all previously issued access tokens.
        user.token_version += 1

        log_audit_event(
            db=db,
            action=AuditEvents.PASSWORD_RESET_SUCCESS,
            user_id=user.id,
            resource_type="authentication",
            resource_id=str(user.id),
            details={
                "message": "Password reset successfully"
            },
            ip_address=request.client.host if request.client else None,
        )

        db.commit()

    except HTTPException:
        raise

    except Exception:
        db.rollback()
        raise

    return {
        "message": "Password reset successfully. Please sign in again."
    }




@router.post(
    "/login",
    response_model=TokenResponse
)
@limiter.limit("5/minute")
def login_user(
    request: Request,
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):

    email = form_data.username.strip().lower()

    user = db.scalar(
        select(User).where(User.email == email)
    )

    # Case 1: Invalid credentials
    if user is None or not verify_password(
        form_data.password,
        user.hashed_password
    ):

        log_audit_event(
            db=db,
            action=AuditEvents.LOGIN_FAILED,
            user_id=user.id if user else None,
            resource_type="authentication",
            details={
                "reason": "invalid_credentials"
            },
            ip_address=request.client.host if request.client else None
        )

        db.commit()

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # Case 2: Inactive account
    if not user.is_active:

        log_audit_event(
            db=db,
            action=AuditEvents.LOGIN_BLOCKED,
            user_id=user.id,
            resource_type="authentication",
            resource_id=str(user.id),
            details={
                "reason": "account_inactive"
            },
            ip_address=request.client.host if request.client else None
        )

        db.commit()

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive."
        )

    # Case 3: Email not verified
    if not user.email_verified:

        log_audit_event(
            db=db,
            action=AuditEvents.LOGIN_BLOCKED,
            user_id=user.id,
            resource_type="authentication",
            resource_id=str(user.id),
            details={
                "reason": "email_not_verified"
            },
            ip_address=request.client.host if request.client else None
        )

        db.commit()

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "EMAIL_NOT_VERIFIED",
                "message": "Please verify your email address before signing in."
            }
        )

    # Case 4: Successful login
    access_token = create_access_token(
        user_id=user.id,
        token_version=user.token_version
    )

    log_audit_event(
        db=db,
        action=AuditEvents.LOGIN_SUCCESS,
        user_id=user.id,
        resource_type="authentication",
        resource_id=str(user.id),
        details={
            "message": "User authenticated successfully"
        },
        ip_address=request.client.host if request.client else None
    )

    db.commit()

        # Set HttpOnly authentication cookie.
    cookie_max_age = settings.access_token_expire_minutes * 60

    response.set_cookie(
        key=settings.auth_cookie_name,
        value=access_token,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
        max_age=cookie_max_age,
        path=settings.auth_cookie_path,
        domain=settings.auth_cookie_domain,
    )

    # Generate a CSRF token bound to this authentication session.
    csrf_token = create_csrf_token(access_token)

    # Set CSRF cookie accessible to the frontend.
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        secure=settings.auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
        max_age=cookie_max_age,
        path=settings.auth_cookie_path,
        domain=settings.auth_cookie_domain,
    )

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }



@router.get(
    "/me",
    response_model=UserResponse
)
def get_user_profile(
    current_user: User = Depends(get_current_user)
):

    return current_user


@router.post("/logout")
def logout_user(response: Response):

    # Clear the HttpOnly authentication cookie.
    response.delete_cookie(
        key=settings.auth_cookie_name,
        path=settings.auth_cookie_path,
        domain=settings.auth_cookie_domain,
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
    )

    # Clear the frontend-readable CSRF cookie.
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        path=settings.auth_cookie_path,
        domain=settings.auth_cookie_domain,
        secure=settings.auth_cookie_secure,
        httponly=False,
        samesite=settings.auth_cookie_samesite,
    )

    return {
        "message": "Logged out successfully."
    }
