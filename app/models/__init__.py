from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint

from app.database.base import Base
from app.enums import Discount, Kind, Role, Status


def actor():
    return Column(ForeignKey("users.id"), nullable=False)


def money():
    return Column(Numeric(20, 2), nullable=False)


def percent():
    return Column(Numeric(5, 2), nullable=False)


class Record:
    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime(True), nullable=False, server_default=func.now())
    updated_at = Column(
        DateTime(True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class User(Record, Base):
    __tablename__ = "users"
    full_name = Column(String, nullable=False)
    phone_number = Column(String(10), unique=True, nullable=False)
    role = Column(Enum(Role), nullable=False)
    is_active = Column(Boolean, nullable=False, server_default="true")
    is_primary_admin = Column(Boolean, nullable=False, server_default="false")
    created_by = Column(ForeignKey("users.id"))
    __table_args__ = (
        CheckConstraint("phone_number ~ '^[6-9][0-9]{9}$'"),
        CheckConstraint("NOT is_primary_admin OR (role='ADMIN' AND is_active)"),
        Index(
            "one_owner",
            "is_primary_admin",
            unique=True,
            postgresql_where=text("is_primary_admin"),
        ),
    )


class Token(Base):
    __tablename__ = "sessions"
    digest = Column(String(64), primary_key=True)
    user_id = Column(ForeignKey("users.id"), nullable=False, index=True)
    expires_at = Column(DateTime(True), nullable=False, index=True)


class Pricing(Record, Base):
    __tablename__ = "pricing_settings"
    hourly_price = money()
    updated_by = actor()
    __table_args__ = (CheckConstraint("id=1 AND hourly_price>0"),)


class Offer(Record, Base):
    __tablename__ = "promotional_offers"
    offer_name = Column(String, nullable=False)
    offer_purpose = Column(String, nullable=False)
    description = Column(String)
    discount_percentage = percent()
    valid_from = Column(Date)
    valid_until = Column(Date)
    is_active = Column(Boolean, nullable=False, index=True, server_default="true")
    created_by = actor()
    updated_by = actor()
    __table_args__ = (
        CheckConstraint(
            "discount_percentage BETWEEN 0 AND 100 AND (valid_until IS NULL OR valid_from IS NULL OR valid_until>=valid_from)"
        ),
    )


class Event(Record, Base):
    __tablename__ = "events"
    booking_reference = Column(String, unique=True, nullable=False)
    customer_name = Column(String, nullable=False)
    customer_phone_number = Column(String(10), nullable=False)
    event_type = Column(Enum(Kind), nullable=False, index=True)
    start_at = Column(DateTime(True), nullable=False, index=True)
    end_at = Column(DateTime(True), nullable=False)
    duration_minutes = Column(Integer, nullable=False)
    notes = Column(String)
    hourly_price = money()
    base_price = money()
    discount_type = Column(Enum(Discount), nullable=False)
    student_offer_enabled = Column(Boolean, nullable=False)
    student_discount_percentage = percent()
    promotional_offer_id = Column(ForeignKey("promotional_offers.id"))
    applied_offer_name = Column(String)
    discount_percentage = percent()
    discount_amount = money()
    final_price = money()
    status = Column(Enum(Status), nullable=False, index=True, server_default="BOOKED")
    created_by = actor()
    updated_by = actor()
    __table_args__ = (
        CheckConstraint(
            "duration_minutes>0 AND end_at=start_at + duration_minutes * interval '1 minute'"
        ),
        CheckConstraint(
            "hourly_price>0 AND discount_percentage BETWEEN 0 AND 100 AND final_price>=0 AND discount_amount>=0 AND final_price=base_price-discount_amount"
        ),
        CheckConstraint(
            "(discount_type='STUDENT')=student_offer_enabled AND (discount_type='PROMOTIONAL')=(promotional_offer_id IS NOT NULL) AND student_discount_percentage=CASE WHEN student_offer_enabled THEN discount_percentage ELSE 0 END"
        ),
        ExcludeConstraint(
            (func.tstzrange(start_at, end_at, text("'[)'")), "&&"),
            using="gist",
            where=text("status <> 'CANCELLED'"),
            name="events_no_overlap",
        ),
    )
