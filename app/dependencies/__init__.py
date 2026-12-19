from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app import repositories as repo
from app.core.exceptions import Problem
from app.core.security import digest
from app.database.connection import session
from app.enums import Role
from app.models import User

DB = Annotated[Session, Depends(session)]
Bearer = Annotated[
    HTTPAuthorizationCredentials | None,
    Depends(
        HTTPBearer(
            auto_error=False,
            description="Paste the access_token from login. All permissions are read from the current account.",
        )
    ),
]


def current(db: DB, credentials: Bearer):
    user = credentials and repo.identity(db, digest(credentials.credentials))
    if not user:
        raise Problem(401, "Invalid or expired session", "UNAUTHORIZED")
    return user


Actor = Annotated[User, Depends(current)]


def allow(*roles):
    def check(user: Actor):
        if user.role not in roles:
            raise Problem(403, "Access denied", "FORBIDDEN")
        return user

    return check


Admin = Annotated[User, Depends(allow(Role.ADMIN))]
Editor = Annotated[User, Depends(allow(Role.ADMIN, Role.MANAGER))]
