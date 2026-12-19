import re
from decimal import Decimal


def phone(value: str) -> str:
    match = re.fullmatch(r"(?:\+?91|0)?([6-9][0-9]{9})", re.sub(r"[\s()-]", "", value))
    if not match:
        raise ValueError("Expected an Indian mobile number")
    return match[1]


def hours(value: Decimal) -> Decimal:
    if value > Decimal(2147483647) / 60 or value * 60 != int(value * 60):
        raise ValueError("Duration must fit in whole minutes")
    return value
