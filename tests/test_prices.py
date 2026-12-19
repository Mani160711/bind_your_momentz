from decimal import Decimal

import pytest

from app.schemas import Login, Quote
from app.services.events import totals


@pytest.mark.parametrize(
    "minutes,pct,expected",
    [
        (120, 0, "1098.00"),
        (120, 10, "988.20"),
        (180, 15, "1399.95"),
        (120, 100, "0.00"),
        (1, 10, "8.23"),
    ],
)
def test_price(minutes, pct, expected):
    assert totals(Decimal(549), minutes, Decimal(pct))["final_price"] == Decimal(
        expected
    )


@pytest.mark.parametrize(
    "override",
    [
        dict(student_discount_percentage=-1),
        dict(student_discount_percentage=101),
        dict(student_discount_percentage=None),
        dict(promotional_offer_id=1),
        dict(number_of_hours="0.001"),
        dict(number_of_hours=0),
        dict(student_offer_enabled=False),
    ],
)
def test_invalid(override):
    data = dict(
        event_date="2030-01-01",
        number_of_hours=1,
        discount_type="STUDENT",
        student_offer_enabled=True,
        student_discount_percentage=10,
    )
    with pytest.raises(ValueError):
        Quote(**(data | override))


def test_phone():
    assert Login(phone_number="+91 98765-43210").phone_number == "9876543210"
    with pytest.raises(ValueError):
        Login(phone_number="1234567890")
