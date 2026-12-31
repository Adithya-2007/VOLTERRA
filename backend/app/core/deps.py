"""FastAPI authentication, RBAC, and audit logging dependencies."""

from typing import Iterable, Optional
import uuid

import jwt
from fastapi import Depends, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import decode_token
from app.models.entities import AuditLog, User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(status.HTTP_401_UNAUTHORIZED, "AUTH_REQUIRED", "Authentication required.")
    try:
        payload = decode_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise AppError(status.HTTP_401_UNAUTHORIZED, "TOKEN_EXPIRED", "Access token has expired.")
    except jwt.InvalidTokenError:
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_TOKEN", "Invalid access token.")

    if payload.get("type") != "access":
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_TOKEN_TYPE", "Expected an access token.")

    sub = payload.get("sub")
    if not sub:
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_TOKEN", "Token subject missing.")

    try:
        user_id = uuid.UUID(sub)
    except ValueError:
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_TOKEN", "Invalid user identifier in token.")

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AppError(status.HTTP_401_UNAUTHORIZED, "USER_INACTIVE", "User account not found or inactive.")
    return user


def require_roles(allowed_roles: Iterable[str]):
    allowed = set(allowed_roles)

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed:
            raise AppError(
                status.HTTP_403_FORBIDDEN,
                "FORBIDDEN",
                f"Role '{current_user.role}' is not authorized for this action.",
            )
        return current_user

    return _checker


def record_audit(
    db: Session,
    *,
    user: Optional[User],
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    payload: Optional[dict] = None,
    request: Optional[Request] = None,
) -> None:
    ip = None
    if request is not None and request.client is not None:
        ip = request.client.host
    db.add(
        AuditLog(
            user_id=user.id if user else None,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            payload=payload or {},
            ip_address=ip,
        )
    )
