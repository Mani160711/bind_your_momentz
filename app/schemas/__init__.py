from datetime import date, datetime, time
from decimal import Decimal
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    create_model,
    model_validator,
)

from app.enums import Discount, Kind, Role, Status
from app.utils.validation import hours, phone

Phone = Annotated[str, AfterValidator(phone), Field(examples=["9876543210"])]
Name = Annotated[str, Field(min_length=1, max_length=200)]
Percent = Annotated[Decimal, Field(ge=0, le=100, decimal_places=2, examples=["10.00"])]
Hours = Annotated[
    Decimal,
    Field(gt=0, max_digits=24, decimal_places=14, examples=["2"]),
    AfterValidator(hours),
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Login(Input):
    phone_number: Phone


class Staff(Login):
    full_name: Name
    role: Role


class Active(Input):
    is_active: bool


class Rate(Input):
    hourly_price: Decimal = Field(
        gt=0, max_digits=12, decimal_places=2, examples=["549.00"]
    )


class Promotion(Input):
    offer_name: Name
    offer_purpose: Name
    description: str | None = None
    discount_percentage: Percent
    valid_from: date | None = None
    valid_until: date | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def dates(self):
        if self.valid_from and self.valid_until and self.valid_from > self.valid_until:
            raise ValueError("Invalid validity dates")
        return self


class Duration(Input):
    event_date: date
    number_of_hours: Hours


class Slot(Duration):
    start_time: time = Field(examples=["16:00"])

    @model_validator(mode="after")
    def local(self):
        if (
            self.start_time.tzinfo
            or self.start_time.second
            or self.start_time.microsecond
        ):
            raise ValueError("Use local HH:MM")
        return self


class Quote(Duration):
    discount_type: Discount = Discount.NONE
    student_offer_enabled: bool = False
    student_discount_percentage: Percent | None = None
    promotional_offer_id: PositiveInt | None = None

    @model_validator(mode="after")
    def compatible(self):
        student = self.discount_type == Discount.STUDENT
        if (
            student != self.student_offer_enabled
            or (student and self.student_discount_percentage is None)
            or (not student and self.student_discount_percentage)
            or (self.discount_type == Discount.PROMOTIONAL)
            != (self.promotional_offer_id is not None)
        ):
            raise ValueError("Select one matching discount and provide its details")
        return self


class Booking(Quote, Slot):
    customer_name: Name
    customer_phone_number: Phone
    event_type: Kind
    notes: str | None = None


def partial(model):
    return create_model(
        model.__name__ + "Patch",
        __base__=Input,
        **{k: (v.rebuild_annotation(), None) for k, v in model.model_fields.items()},
    )


StaffPatch = partial(Staff)
OfferPatch = partial(Promotion)
EventPatch = partial(Booking)


class Record(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime


class UserView(Record):
    full_name: str
    phone_number: str
    role: Role
    is_active: bool
    is_primary_admin: bool
    created_by: int | None


class RateView(Record):
    hourly_price: Decimal
    updated_by: int
    currency: Literal["INR"] = "INR"


class OfferView(Record):
    offer_name: str
    offer_purpose: str
    description: str | None
    discount_percentage: Decimal
    valid_from: date | None
    valid_until: date | None
    is_active: bool
    created_by: int
    updated_by: int


class Access(BaseModel):
    user_id: int
    name: str
    phone_number: str
    role: Role
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class Breakdown(BaseModel):
    currency: Literal["INR"] = "INR"
    hourly_price: Decimal
    base_price: Decimal
    discount_type: Discount
    student_offer_enabled: bool
    student_discount_percentage: Decimal
    promotional_offer_id: int | None
    applied_offer_name: str | None
    discount_percentage: Decimal
    discount_amount: Decimal
    final_price: Decimal


class Timing(BaseModel):
    start_time: str
    end_time: str


class Availability(Timing):
    available: bool
    message: str | None = None


class WorkerView(Timing):
    event_id: int
    booking_reference: str
    customer_name: str
    event_type: Kind
    event_date: date
    number_of_hours: Decimal
    notes: str | None
    status: Status


class EventView(WorkerView, Breakdown):
    customer_phone_number: str
    start_at: datetime
    end_at: datetime
    created_by: int
    updated_by: int
    created_at: datetime
    updated_at: datetime


T = TypeVar("T")


class Result(BaseModel, Generic[T]):
    success: Literal[True] = True
    message: str = "Operation completed successfully"
    data: T


class Pagination(BaseModel):
    page: int
    page_size: int
    total_records: int
    total_pages: int


class Page(Result[list[T]], Generic[T]):
    pagination: Pagination


class Error(BaseModel):
    success: Literal[False] = False
    error_code: str
    message: str
    details: list | dict


class Health(BaseModel):
    status: str = "healthy"
    application: str
    database: str = "connected"
