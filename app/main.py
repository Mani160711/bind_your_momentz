import json
import logging
import time

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.constants import PREFIX
from app.core.exceptions import handlers
from app.routers import events, management
from app.schemas import Error

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Private staff API. Phone-only login does not verify identity. Set the hourly rate before booking. Use INR decimal strings and local Asia/Kolkata times. For STUDENT enable the student flag and enter 0 to 100 percent. For PROMOTIONAL supply only the offer ID and discount type.",
    responses={
        n: {"model": Error} for n in (400, 401, 403, 404, 409, 422, 429, 500, 503)
    },
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[x.strip() for x in settings.cors_origins.split(",") if x.strip()],
    allow_methods=["GET", "POST", "PATCH", "PUT"],
    allow_headers=["Authorization", "Content-Type"],
)
handlers(app)


@app.middleware("http")
async def audit(request, call_next):
    start = time.monotonic()
    response = await call_next(request)
    logging.getLogger("uvicorn.error").info(
        json.dumps(
            dict(
                method=request.method,
                route=getattr(request.scope.get("route"), "path", "unknown"),
                status=response.status_code,
                ms=int((time.monotonic() - start) * 1000),
            )
        )
    )
    return response


for router in (management.router, events.router):
    app.include_router(router, prefix=PREFIX)
default_schema = app.openapi


def documented_schema():
    schema = default_schema()
    models = schema["components"]["schemas"]
    models["Booking"]["example"] = dict(
        customer_name="Rahul",
        customer_phone_number="9876543210",
        event_type="BIRTHDAY",
        event_date="2030-12-25",
        start_time="16:00",
        number_of_hours="2",
        discount_type="STUDENT",
        student_offer_enabled=True,
        student_discount_percentage="10",
    )
    models["Error"]["example"] = dict(
        success=False,
        error_code="EVENT_TIME_CONFLICT",
        message="An event is already booked during the requested time slot.",
        details=[],
    )
    models["Access"]["example"] = dict(
        user_id=1,
        name="Admin",
        phone_number="9876543210",
        role="ADMIN",
        access_token="<session_token>",
        token_type="bearer",
    )
    models["Breakdown"]["example"] = dict(
        currency="INR",
        hourly_price="549.00",
        base_price="1098.00",
        discount_type="STUDENT",
        student_offer_enabled=True,
        student_discount_percentage="10.00",
        promotional_offer_id=None,
        applied_offer_name=None,
        discount_percentage="10.00",
        discount_amount="109.80",
        final_price="988.20",
    )
    return schema


app.openapi = documented_schema
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=settings.app_host, port=settings.app_port, access_log=False)
