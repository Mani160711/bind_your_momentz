from datetime import date

from fastapi import APIRouter, Query, Request
from sqlalchemy import text

from app import repositories as repo
from app import schemas as s
from app.core.config import settings
from app.core.exceptions import Problem
from app.core.security import digest, limit
from app.dependencies import DB, Actor, Admin, Bearer, Editor
from app.enums import Role
from app.models import Offer, Pricing, Token, User
from app.services import accounts

router = APIRouter()


@router.get(
    "/health",
    tags=["Health Check"],
    response_model=s.Health,
    status_code=200,
    description="Public",
)
def health(db: DB):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise Problem(503, "Database unavailable", "UNHEALTHY")
    return s.Health(application=settings.app_name)


@router.post(
    "/auth/login",
    tags=["Authentication"],
    response_model=s.Result[s.Access],
    status_code=200,
    description="Public. Registered active Indian mobile only. Send the returned token as Bearer on subsequent requests.",
)
def login(db: DB, body: s.Login, request: Request):
    limit(request.client.host if request.client else "unknown")
    return dict(data=accounts.login(db, body.phone_number), message="Login successful")


@router.post(
    "/auth/logout",
    tags=["Authentication"],
    response_model=s.Result[dict],
    status_code=200,
    description="All active roles. Workers receive only limited schedule fields on event routes",
)
def logout(db: DB, user: Actor, credentials: Bearer):
    db.delete(db.get(Token, digest(credentials.credentials)))
    db.commit()
    return dict(data={})


@router.post(
    "/users",
    tags=["User Management"],
    response_model=s.Result[s.UserView],
    status_code=201,
    description="ADMIN only",
)
def create_staff(db: DB, user: Admin, body: s.Staff):
    return dict(data=repo.save(db, User(**body.model_dump(), created_by=user.id)))


@router.get(
    "/users",
    tags=["User Management"],
    response_model=s.Page[s.UserView],
    status_code=200,
    description="ADMIN only",
)
def users(
    db: DB,
    user: Admin,
    role: Role | None = None,
    is_active: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    filters = []
    if role:
        filters.append(User.role == role)
    if is_active is not None:
        filters.append(User.is_active == is_active)
    return repo.page(db, User, filters, [User.id], page, page_size)


@router.get(
    "/users/{user_id}",
    tags=["User Management"],
    response_model=s.Result[s.UserView],
    status_code=200,
    description="ADMIN only",
)
def staff(db: DB, user: Admin, user_id: int):
    return dict(data=repo.get(db, User, user_id))


@router.patch(
    "/users/{user_id}",
    tags=["User Management"],
    response_model=s.Result[s.UserView],
    status_code=200,
    description="ADMIN only",
)
def edit_staff(db: DB, user: Admin, user_id: int, body: s.StaffPatch):
    return dict(data=accounts.update_user(db, user_id, body))


@router.patch(
    "/users/{user_id}/status",
    tags=["User Management"],
    response_model=s.Result[s.UserView],
    status_code=200,
    description="ADMIN only",
)
def staff_status(db: DB, user: Admin, user_id: int, body: s.Active):
    return dict(data=accounts.update_user(db, user_id, body))


@router.get(
    "/pricing",
    tags=["Hourly Pricing"],
    response_model=s.Result[s.RateView],
    status_code=200,
    description="ADMIN or MANAGER",
)
def pricing(db: DB, user: Editor):
    return dict(data=repo.get(db, Pricing, 1))


@router.put(
    "/pricing",
    tags=["Hourly Pricing"],
    response_model=s.Result[s.RateView],
    status_code=200,
    description="ADMIN only",
)
def set_rate(db: DB, user: Admin, body: s.Rate):
    return dict(data=repo.rate(db, body.hourly_price, user.id))


@router.post(
    "/offers",
    tags=["Offers and Promotions"],
    response_model=s.Result[s.OfferView],
    status_code=201,
    description="ADMIN or MANAGER",
)
def create_offer(db: DB, user: Editor, body: s.Promotion):
    return dict(
        data=repo.save(
            db, Offer(**body.model_dump(), created_by=user.id, updated_by=user.id)
        )
    )


@router.get(
    "/offers",
    tags=["Offers and Promotions"],
    response_model=s.Result[list[s.OfferView]],
    status_code=200,
    description="ADMIN or MANAGER",
)
def offers(db: DB, user: Editor):
    return dict(data=repo.offers(db))


@router.get(
    "/offers/available",
    tags=["Offers and Promotions"],
    response_model=s.Result[list[s.OfferView]],
    status_code=200,
    description="ADMIN or MANAGER",
)
def available_offers(db: DB, user: Editor, event_date: date):
    return dict(data=repo.offers(db, event_date))


@router.get(
    "/offers/{offer_id}",
    tags=["Offers and Promotions"],
    response_model=s.Result[s.OfferView],
    status_code=200,
    description="ADMIN or MANAGER",
)
def offer(db: DB, user: Editor, offer_id: int):
    return dict(data=repo.get(db, Offer, offer_id))


@router.patch(
    "/offers/{offer_id}",
    tags=["Offers and Promotions"],
    response_model=s.Result[s.OfferView],
    status_code=200,
    description="ADMIN or MANAGER",
)
def edit_offer(db: DB, user: Editor, offer_id: int, body: s.OfferPatch):
    return dict(data=accounts.update_offer(db, offer_id, body, user.id))


@router.patch(
    "/offers/{offer_id}/status",
    tags=["Offers and Promotions"],
    response_model=s.Result[s.OfferView],
    status_code=200,
    description="ADMIN or MANAGER",
)
def offer_status(db: DB, user: Editor, offer_id: int, body: s.Active):
    return dict(data=accounts.update_offer(db, offer_id, body, user.id))
