from enum import Enum


class Role(str, Enum):
    ADMIN = "ADMIN"
    MANAGER = "MANAGER"
    WORKER = "WORKER"


class Kind(str, Enum):
    BIRTHDAY = "BIRTHDAY"
    ANNIVERSARY = "ANNIVERSARY"
    PROPOSAL = "PROPOSAL"
    OTHER = "OTHER"


class Status(str, Enum):
    BOOKED = "BOOKED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class Discount(str, Enum):
    NONE = "NONE"
    STUDENT = "STUDENT"
    PROMOTIONAL = "PROMOTIONAL"
