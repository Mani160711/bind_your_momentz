import secrets
from datetime import datetime, timedelta

from app import repositories as repo
from app.core.config import IST, settings
from app.core.exceptions import Problem
from app.core.security import digest
from app.enums import Role
from app.models import Offer, Token, User
from app.schemas import Access, Promotion


def login(db, phone: str) -> Access:
    user = repo.staff(db, phone)
    if not user or not user.is_active:
        raise Problem(401, "Access denied", "UNAUTHORIZED")
    token = secrets.token_urlsafe(32)
    repo.save(
        db,
        Token(
            digest=digest(token),
            user_id=user.id,
            expires_at=datetime.now(IST)
            + timedelta(minutes=settings.access_token_expire_minutes),
        ),
    )
    return Access(
        user_id=user.id,
        name=user.full_name,
        phone_number=user.phone_number,
        role=user.role,
        access_token=token,
    )


def update_user(db, uid: int, patch):
    count = repo.admins(db)
    user = repo.get(db, User, uid, True)
    changes = patch.model_dump(exclude_unset=True)
    removing = (
        not changes.get("is_active", True)
        or changes.get("role", Role.ADMIN) != Role.ADMIN
    )
    if removing and (
        user.is_primary_admin
        or (user.is_active and user.role == Role.ADMIN and count <= 1)
    ):
        raise Problem(
            409, "Primary or last active admin is protected", "ADMIN_PROTECTED"
        )
    if changes.keys() & {"phone_number", "role", "is_active"}:
        repo.revoke(db, uid)
    return repo.save(db, user, **changes)


def update_offer(db, oid: int, patch, actor: int):
    row = repo.get(db, Offer, oid, True)
    fields = {k: getattr(row, k) for k in Promotion.model_fields}
    fields.update(patch.model_dump(exclude_unset=True))
    return repo.save(db, row, updated_by=actor, **Promotion(**fields).model_dump())
