
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.rate_limiter import limiter
from app.database.dependencies import get_db
from app.database.models import User

from app.schemas.auth import (
    UserRegisterRequest,
    UserResponse,
    TokenResponse
)

from app.security.password_service import (
    hash_password,
    verify_password
)

from app.security.token_service import create_access_token
from app.security.audit_service import log_audit_event
from app.security.audit_events import AuditEvents

from app.api.dependencies import get_current_user


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
@limiter.limit("3/hour")
def register_user(
    request: Request,
    user_request: UserRegisterRequest,
    db: Session = Depends(get_db)
):

    email = user_request.email.strip().lower()

    if not email or "@" not in email:
        raise HTTPException(
            status_code=422,
            detail="A valid email address is required."
        )

    existing_user = db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists."
        )

    user = User(
        email=email,
        hashed_password=hash_password(user_request.password),
        is_active=True
    )

    try:
        # Add user to the current transaction
        db.add(user)

        # Generate user ID without committing
        db.flush()

        # Record successful registration
        log_audit_event(
            db=db,
            action=AuditEvents.USER_REGISTERED,
            user_id=user.id,
            resource_type="user",
            resource_id=str(user.id),
            details={
                "message": "New user registered successfully"
            },
            ip_address=request.client.host if request.client else None
        )

        # Commit user and audit event together
        db.commit()
        db.refresh(user)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists."
        )

    except Exception:
        db.rollback()
        raise

    return user


@router.post(
    "/login",
    response_model=TokenResponse
)
@limiter.limit("5/minute")
def login_user(
    request: Request,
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

    # Case 3: Successful login
    access_token = create_access_token(
        user_id=user.id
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
