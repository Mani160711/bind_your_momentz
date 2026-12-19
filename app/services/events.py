from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app import repositories as repo
from app.core.config import IST
from app.core.constants import CONFLICT
from app.core.exceptions import Problem
from app.enums import Status
from app.models import Event, Offer, Pricing
from app.schemas import Booking, EventView, Quote, Slot, WorkerView


def money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def totals(rate: Decimal, minutes: int, percentage: Decimal):
    base = money(rate * minutes / 60)
    reduction = money(base * percentage / 100)
    return dict(
        base_price=base, discount_amount=reduction, final_price=base - reduction
    )


def price(db, q: Quote, old: Event | None = None, rescheduled=False) -> dict:
    rate = old.hourly_price if old else repo.get(db, Pricing, 1).hourly_price
    pct = money(q.student_discount_percentage or Decimal(0))
    name = None
    if q.promotional_offer_id:
        same = old and old.promotional_offer_id == q.promotional_offer_id
        if not same or rescheduled:
            offer = repo.get(db, Offer, q.promotional_offer_id, True)
            if (
                not offer.is_active
                or (offer.valid_from and q.event_date < offer.valid_from)
                or (offer.valid_until and q.event_date > offer.valid_until)
            ):
                raise Problem(
                    400,
                    "Offer is inactive or outside its validity dates",
                    "INVALID_OFFER",
                )
            name, pct = offer.offer_name, offer.discount_percentage
        if same:
            name, pct = old.applied_offer_name, old.discount_percentage
    return dict(
        hourly_price=rate,
        discount_percentage=pct,
        applied_offer_name=name,
        discount_type=q.discount_type,
        student_offer_enabled=q.student_offer_enabled,
        student_discount_percentage=pct if q.student_offer_enabled else Decimal("0.00"),
        promotional_offer_id=q.promotional_offer_id,
        **totals(rate, int(q.number_of_hours * 60), pct),
    )


def interval(slot: Slot):
    start = datetime.combine(slot.event_date, slot.start_time, IST)
    try:
        end = start + timedelta(minutes=int(slot.number_of_hours * 60))
    except OverflowError:
        raise Problem(422, "End time out of range")
    if start <= datetime.now(IST):
        raise Problem(400, "Start time must be in the future")
    return start, end


def timing(start, end):
    return dict(start_time=start.strftime("%H:%M"), end_time=end.strftime("%H:%M"))


def availability(db, slot: Slot):
    start, end = interval(slot)
    free = repo.overlap(db, start, end) is None
    return dict(
        available=free, message=None if free else CONFLICT, **timing(start, end)
    )


def editable(db, key: int):
    row = repo.get(db, Event, key, True)
    if row.status != Status.BOOKED:
        raise Problem(409, "Booking is already closed", "INVALID_STATUS")
    return row


def close(db, key: int, status: Status, uid: int):
    row = editable(db, key)
    if status == Status.COMPLETED and row.end_at > datetime.now(IST):
        raise Problem(409, "Event has not ended", "INVALID_STATUS")
    return repo.save(db, row, status=status, updated_by=uid)


def booking(db, payload, uid: int, key: int | None = None):
    old = editable(db, key) if key is not None else None
    if old:
        fields = {k: getattr(old, k, None) for k in Booking.model_fields}
        fields.update(
            event_date=old.start_at.date(),
            start_time=old.start_at.time(),
            number_of_hours=Decimal(old.duration_minutes) / 60,
        )
        changes = payload.model_dump(exclude_unset=True)
        if changes.get("discount_type", old.discount_type) != old.discount_type:
            fields.update(
                student_offer_enabled=False,
                student_discount_percentage=None,
                promotional_offer_id=None,
            )
        fields.update(changes)
        payload = Booking(**fields)
    start, end = interval(payload)
    conflict = repo.overlap(db, start, end, key)
    if conflict:
        raise Problem(
            409,
            CONFLICT,
            "EVENT_TIME_CONFLICT",
            dict(
                conflicting_booking_reference=conflict.booking_reference,
                existing_start_time=conflict.start_at.isoformat(),
                existing_end_time=conflict.end_at.isoformat(),
            ),
        )
    costs = price(db, payload, old, bool(old and old.start_at != start))
    row = old or Event(
        created_by=uid, booking_reference=repo.reference(db, payload.event_date)
    )
    return repo.save(
        db,
        row,
        updated_by=uid,
        start_at=start,
        end_at=end,
        duration_minutes=int(payload.number_of_hours * 60),
        customer_name=payload.customer_name,
        customer_phone_number=payload.customer_phone_number,
        event_type=payload.event_type,
        notes=payload.notes,
        **costs,
    )


def view(row: Event, worker=False):
    data = dict(
        event_id=row.id,
        booking_reference=row.booking_reference,
        customer_name=row.customer_name,
        event_type=row.event_type,
        event_date=row.start_at.date(),
        number_of_hours=(Decimal(row.duration_minutes) / 60).normalize(),
        notes=row.notes,
        status=row.status,
        **timing(row.start_at, row.end_at),
    )
    if worker:
        return WorkerView(**data)
    return EventView(
        **data,
        **{
            k: getattr(row, k)
            for k in EventView.model_fields
            if k not in data and k != "currency"
        },
    )


def midnight(day: date, after=False):
    if day in (date.max, date.min):
        raise Problem(422, "Date out of range")
    return datetime.combine(day, time.min, IST) + timedelta(days=int(after))


def listing(
    db,
    worker,
    p,
    size,
    day=None,
    upcoming=False,
    from_date=None,
    to_date=None,
    event_type=None,
    status=None,
    customer_name=None,
    customer_phone_number=None,
):
    filters = []
    if from_date and to_date and from_date > to_date:
        raise Problem(422, "Invalid date range")
    if day:
        filters.extend(
            [Event.start_at < midnight(day, True), Event.end_at > midnight(day)]
        )
    if upcoming:
        filters.append(Event.start_at >= datetime.now(IST))
    if worker or upcoming:
        filters.append(Event.status == Status.BOOKED)
    if from_date:
        filters.append(Event.start_at >= midnight(from_date))
    if to_date:
        filters.append(Event.start_at < midnight(to_date, True))
    if event_type:
        filters.append(Event.event_type == event_type)
    if status:
        filters.append(Event.status == status)
    if customer_name:
        filters.append(Event.customer_name.icontains(customer_name, autoescape=True))
    if customer_phone_number:
        filters.append(Event.customer_phone_number == customer_phone_number)
    result = repo.page(db, Event, filters, [Event.start_at, Event.id], p, size)
    result["data"] = [view(row, worker) for row in result["data"]]
    return result
