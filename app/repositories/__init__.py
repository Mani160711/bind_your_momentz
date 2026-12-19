from sqlalchemy import delete, func, or_, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.exceptions import Problem
from app.enums import Status
from app.models import Event, Offer, Pricing, Token, User


def get(db: Session, model, key: int, lock=False):
    row = db.get(model, key, with_for_update=lock, populate_existing=lock)
    if not row:
        raise Problem(404, model.__name__ + " not found", "NOT_FOUND")
    return row


def save(db: Session, row, **changes):
    for k, v in changes.items():
        setattr(row, k, v)
    db.add(row)
    try:
        db.flush()
        db.refresh(row)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return row


def staff(db, phone):
    return db.scalar(select(User).filter_by(phone_number=phone))


def revoke(db, user_id):
    db.execute(delete(Token).filter_by(user_id=user_id))


def identity(db, key):
    return db.scalar(
        select(User)
        .join(Token)
        .where(Token.digest == key, Token.expires_at > func.now(), User.is_active)
    )


def admins(db):
    db.execute(text("LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE"))
    return db.scalar(
        select(func.count()).select_from(User).filter_by(role="ADMIN", is_active=True)
    )


def rate(db, price, uid):
    values = dict(hourly_price=price, updated_by=uid)
    db.execute(
        insert(Pricing)
        .values(id=1, **values)
        .on_conflict_do_update(
            index_elements=["id"], set_=dict(**values, updated_at=func.now())
        )
    )
    return save(db, get(db, Pricing, 1))


def offers(db, day=None):
    q = select(Offer).order_by(Offer.id)
    if day:
        q = q.where(
            Offer.is_active,
            or_(Offer.valid_from == None, Offer.valid_from <= day),
            or_(Offer.valid_until == None, Offer.valid_until >= day),
        )
    return db.scalars(q).all()


def overlap(db, start, end, exclude=None):
    return db.scalar(
        select(Event)
        .where(
            Event.id != exclude,
            Event.status != Status.CANCELLED,
            Event.start_at < end,
            Event.end_at > start,
        )
        .order_by(Event.start_at)
        .limit(1)
    )


def reference(db, day):
    n = db.scalar(text("SELECT nextval('booking_number')"))
    return f"BYM-{day:%Y%m%d}-{n:04d}"


def page(db, model, filters, order, p, size):
    q = select(model).where(*filters)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.scalars(q.order_by(*order).offset((p - 1) * size).limit(size)).all()
    return dict(
        data=rows,
        pagination=dict(
            page=p,
            page_size=size,
            total_records=total,
            total_pages=(total + size - 1) // size,
        ),
    )
