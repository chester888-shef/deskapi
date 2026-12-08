import hashlib
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import User

bearer = HTTPBearer(auto_error=False)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    session: Annotated[Session, Depends(get_session)],
) -> User:
    user = None
    if credentials:
        digest = hash_token(credentials.credentials)
        user = session.scalar(select(User).where(User.token_hash == digest))
    if user is None:
        raise HTTPException(401, "Missing or invalid bearer token")
    return user


def require_roles(*roles: str):
    def check(user: Annotated[User, Depends(current_user)]) -> User:
        if user.role not in roles:
            raise HTTPException(
                403, f"Role '{user.role}' may not do this; need: {', '.join(roles)}"
            )
        return user

    return check


def channel(x_client_channel: Annotated[str | None, Header()] = None) -> str:
    """Label for the audit log only. It never grants or removes permissions."""
    return "mcp" if x_client_channel == "mcp" else "api"


AnyRole = Annotated[User, Depends(current_user)]
Staff = Annotated[User, Depends(require_roles("manager", "support"))]
Manager = Annotated[User, Depends(require_roles("manager"))]
Channel = Annotated[str, Depends(channel)]
DbSession = Annotated[Session, Depends(get_session)]
