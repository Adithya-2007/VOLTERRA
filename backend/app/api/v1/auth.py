"""Authentication endpoints: register, login, current user, refresh token."""

import uuid

import jwt
from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, record_audit
from app.core.errors import AppError
from app.core.rate_limit import check_auth_rate_limit
from app.core.security import create_token, decode_token, hash_password, verify_password
from app.models.entities import Driver, User
from app.schemas.dto import LoginRequest, RefreshRequest, RegisterRequest, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
    _rl=Depends(check_auth_rate_limit),
):
    email = payload.email.lower().strip()
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise AppError(status.HTTP_409_CONFLICT, "EMAIL_EXISTS", "An account with this email already exists.")

    # Self-registration defaults safely to driver unless explicitly needed in dev; block self-minting admin in prod
    role = payload.role
    if role == "admin":
        raise AppError(
            status.HTTP_403_FORBIDDEN,
            "ROLE_RESTRICTED",
            "Admin accounts cannot be self-registered. Use an existing admin account or contact system ops.",
        )

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=role,
    )
    db.add(user)
    db.flush()

    if role == "driver":
        driver = Driver(
            user_id=user.id,
            driver_code=f"DRV-{uuid.uuid4().hex[:5].upper()}",
            full_name=user.full_name,
            phone=(payload.phone or "+91-98000-00000").strip(),
            status="active",
        )
        db.add(driver)

    record_audit(db, user=user, action="USER_REGISTERED", entity_type="user", entity_id=str(user.id), payload={"role": role}, request=request)
    db.commit()
    db.refresh(user)

    return TokenResponse(
        access_token=create_token(str(user.id), user.role, "access"),
        refresh_token=create_token(str(user.id), user.role, "refresh"),
        user=UserOut.model_validate(user),
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
    _rl=Depends(check_auth_rate_limit),
):
    email = payload.email.lower().strip()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_CREDENTIALS", "Invalid email or password.")
    if not user.is_active:
        raise AppError(status.HTTP_403_FORBIDDEN, "USER_DISABLED", "This account is currently disabled.")

    record_audit(db, user=user, action="USER_LOGIN", entity_type="user", entity_id=str(user.id), request=request)
    db.commit()

    return TokenResponse(
        access_token=create_token(str(user.id), user.role, "access"),
        refresh_token=create_token(str(user.id), user.role, "refresh"),
        user=UserOut.model_validate(user),
    )


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(
    payload: RefreshRequest,
    db: Session = Depends(get_db),
    _rl=Depends(check_auth_rate_limit),
):
    try:
        decoded = decode_token(payload.refresh_token)
    except jwt.ExpiredSignatureError:
        raise AppError(status.HTTP_401_UNAUTHORIZED, "REFRESH_EXPIRED", "Refresh token has expired.")
    except jwt.InvalidTokenError:
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_REFRESH", "Invalid refresh token.")

    if decoded.get("type") != "refresh":
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_TOKEN_TYPE", "Expected a refresh token.")

    try:
        user_id = uuid.UUID(decoded["sub"])
    except Exception:
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_REFRESH", "Invalid token subject.")

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AppError(status.HTTP_401_UNAUTHORIZED, "USER_INACTIVE", "User not found or inactive.")

    return TokenResponse(
        access_token=create_token(str(user.id), user.role, "access"),
        refresh_token=create_token(str(user.id), user.role, "refresh"),
        user=UserOut.model_validate(user),
    )
