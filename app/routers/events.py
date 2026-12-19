from datetime import date, datetime

from fastapi import APIRouter, Query

from app import repositories as repo
from app import schemas as s
from app.core.config import IST
from app.dependencies import DB, Actor, Editor
from app.enums import Kind, Role, Status
from app.models import Event
from app.services import events

router = APIRouter()


@router.post(
    "/events/check-availability",
    tags=["Event Availability"],
    response_model=s.Result[s.Availability],
    status_code=200,
    description="ADMIN or MANAGER. Does not reserve a slot. Times use Asia/Kolkata.",
)
def available_slot(db: DB, user: Editor, body: s.Slot):
    return dict(data=events.availability(db, body))


@router.post(
    "/events/calculate-price",
    tags=["Event Management"],
    response_model=s.Result[s.Breakdown],
    status_code=200,
    description="ADMIN or MANAGER",
)
def preview(db: DB, user: Editor, body: s.Quote):
    return dict(data=events.price(db, body))


@router.post(
    "/events",
    tags=["Event Management"],
    response_model=s.Result[s.EventView],
    status_code=201,
    description="ADMIN or MANAGER. Future local start, whole-minute duration, one discount at most. Returns 409 on overlap.",
)
def book(db: DB, user: Editor, body: s.Booking):
    row = events.booking(db, body, user.id)
    return dict(message="Event booked successfully", data=events.view(row))


@router.get(
    "/events",
    tags=["Event Management"],
    response_model=s.Page[s.EventView],
    status_code=200,
    description="ADMIN or MANAGER",
)
def search(
    db: DB,
    user: Editor,
    event_date: date | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    event_type: Kind | None = None,
    status: Status | None = None,
    customer_name: str | None = None,
    customer_phone_number: s.Phone | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return events.listing(
        db,
        False,
        page,
        page_size,
        event_date,
        False,
        from_date,
        to_date,
        event_type,
        status,
        customer_name,
        customer_phone_number,
    )


@router.get(
    "/events/today",
    tags=["Event Management"],
    response_model=s.Page[s.EventView | s.WorkerView],
    status_code=200,
    description="All active roles. Workers receive only limited schedule fields on event routes",
)
def today(
    db: DB,
    user: Actor,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return events.listing(
        db, user.role == Role.WORKER, page, page_size, datetime.now(IST).date()
    )


@router.get(
    "/events/upcoming",
    tags=["Event Management"],
    response_model=s.Page[s.EventView | s.WorkerView],
    status_code=200,
    description="All active roles. Workers receive only limited schedule fields on event routes",
)
def upcoming(
    db: DB,
    user: Actor,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return events.listing(db, user.role == Role.WORKER, page, page_size, upcoming=True)


@router.get(
    "/events/schedule",
    tags=["Event Management"],
    response_model=s.Page[s.EventView],
    status_code=200,
    description="ADMIN or MANAGER",
)
def schedule(
    db: DB,
    user: Editor,
    day: date = Query(alias="date"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return events.listing(db, user.role == Role.WORKER, page, page_size, day)


@router.get(
    "/events/{event_id}",
    tags=["Event Management"],
    response_model=s.Result[s.EventView],
    status_code=200,
    description="ADMIN or MANAGER",
)
def event(db: DB, user: Editor, event_id: int):
    return dict(data=events.view(repo.get(db, Event, event_id)))


@router.patch(
    "/events/{event_id}",
    tags=["Event Management"],
    response_model=s.Result[s.EventView],
    status_code=200,
    description="ADMIN or MANAGER",
)
def edit_event(db: DB, user: Editor, event_id: int, body: s.EventPatch):
    return dict(data=events.view(events.booking(db, body, user.id, event_id)))


@router.patch(
    "/events/{event_id}/cancel",
    tags=["Event Management"],
    response_model=s.Result[s.EventView],
    status_code=200,
    description="ADMIN or MANAGER",
)
def cancel(db: DB, user: Editor, event_id: int):
    return dict(data=events.view(events.close(db, event_id, Status.CANCELLED, user.id)))


@router.patch(
    "/events/{event_id}/complete",
    tags=["Event Management"],
    response_model=s.Result[s.EventView],
    status_code=200,
    description="ADMIN or MANAGER",
)
def complete(db: DB, user: Editor, event_id: int):
    return dict(data=events.view(events.close(db, event_id, Status.COMPLETED, user.id)))
