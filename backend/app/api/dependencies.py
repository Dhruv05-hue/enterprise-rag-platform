
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.dependencies import get_db
from app.database.models import User
from app.security.token_service import verify_access_token_with_version


oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login",
    auto_error=False,
)



def get_current_user(
    request: Request,
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> User:
    """
    Authenticate using an HttpOnly cookie or Bearer token.

    Verify the JWT and its token version against PostgreSQL.
    """

    unauthorized_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    # Step 1: Extract authentication token.
    # Bearer authentication takes precedence.
    if not token:
        token = request.cookies.get(settings.auth_cookie_name)

    if not token:
        raise unauthorized_exception

    # Step 2: Verify JWT and extract its version.
    token_data = verify_access_token_with_version(token)

    if token_data is None:
        raise unauthorized_exception

    user_id, token_version = token_data

    # Step 3: Retrieve user from PostgreSQL.
    user = db.get(User, user_id)

    if user is None:
        raise unauthorized_exception

    # Step 4: Reject tokens issued before a password reset.
    if token_version != user.token_version:
        raise unauthorized_exception

    # Step 5: Reject inactive accounts.
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive."
        )

    return user

