"""Authentication routes for user registration, login, logout, and profile retrieval."""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.db.database import get_db
from app.db.models import User
from app.schemas.user import (
    MessageResponse,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserProfileUpdate,
    UserResponse,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def to_user_response(user: User) -> UserResponse:
    from app.core.config import settings
    has_sportapi = bool(user.sportapi_key or getattr(settings, "SPORTAPI_KEY", ""))
    has_fd = bool(user.football_data_key or settings.FOOTBALL_DATA_API_KEY)
    has_api_sports = bool(user.api_sports_key or settings.API_SPORTS_KEY or getattr(settings, "API_FOOTBALL_KEY", ""))
    has_gem = bool(user.gemini_api_key or settings.GEMINI_API_KEY)
    return UserResponse(
        id=user.id,
        email=user.email,
        has_sportapi_key=has_sportapi,
        has_football_data_key=has_fd,
        has_api_sports_key=has_api_sports,
        has_gemini_key=has_gem,
        created_at=user.created_at,
    )



def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Dependency that extracts and validates the current user from a JWT Bearer token.

    Args:
        token: The JWT access token extracted from the Authorization header.
        db: The database session.

    Returns:
        The authenticated User ORM object.

    Raises:
        HTTPException: 401 if the token is invalid or the user is not found.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    user_id_str: str | None = payload.get("sub")
    if user_id_str is None:
        raise credentials_exception

    try:
        user_id = int(user_id_str)
    except (ValueError, TypeError):
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise credentials_exception

    return user


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
def register(user_data: UserCreate, db: Session = Depends(get_db)) -> User:
    """Register a new user account.

    Args:
        user_data: The registration payload containing email and password.
        db: The database session.

    Returns:
        The newly created user record.

    Raises:
        HTTPException: 400 if the email is already registered.
    """
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    hashed = hash_password(user_data.password)
    new_user = User(
        email=user_data.email,
        hashed_password=hashed,
        sportapi_key=user_data.sportapi_key.strip() if user_data.sportapi_key else None,
        football_data_key=user_data.football_data_key.strip() if user_data.football_data_key else None,
        api_sports_key=user_data.api_sports_key.strip() if user_data.api_sports_key else None,
        gemini_api_key=user_data.gemini_api_key.strip() if user_data.gemini_api_key else None,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return to_user_response(new_user)



@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Log in and receive a JWT token",
)
def login(user_data: UserLogin, db: Session = Depends(get_db)) -> dict:
    """Authenticate a user and return a JWT access token.

    Args:
        user_data: The login payload containing email and password.
        db: The database session.

    Returns:
        A dictionary with the access_token and token_type.

    Raises:
        HTTPException: 401 if the credentials are invalid.
    """
    user = db.query(User).filter(User.email == user_data.email).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    if not verify_password(user_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    access_token = create_access_token(data={"sub": str(user.id)})
    return {"access_token": access_token, "token_type": "bearer"}


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Log out (stateless — clears client-side token)",
)
def logout() -> dict:
    """Log out the current user.

    Since JWT authentication is stateless, this endpoint simply returns a
    confirmation message. In a cookie-based implementation this would clear the
    session cookie.

    Returns:
        A confirmation message.
    """
    return {"message": "Logged out successfully"}


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current authenticated user profile",
)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Return the profile of the currently authenticated user."""
    return to_user_response(current_user)


@router.patch(
    "/profile",
    response_model=UserResponse,
    summary="Update user-level API keys",
)
def update_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Update API keys for the current user."""
    if payload.sportapi_key is not None:
        current_user.sportapi_key = payload.sportapi_key.strip() or None
    if payload.football_data_key is not None:
        current_user.football_data_key = payload.football_data_key.strip() or None
    if payload.api_sports_key is not None:
        current_user.api_sports_key = payload.api_sports_key.strip() or None
    if payload.gemini_api_key is not None:
        current_user.gemini_api_key = payload.gemini_api_key.strip() or None
    db.commit()
    db.refresh(current_user)
    return to_user_response(current_user)

