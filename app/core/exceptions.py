import json
import logging

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException

from app.core.constants import CONFLICT


class Problem(Exception):
    def __init__(
        self, status: int, message: str, code: str = "INVALID_REQUEST", details=None
    ):
        self.status = status
        self.body = dict(
            success=False, error_code=code, message=message, details=details or []
        )


def handlers(app: FastAPI):
    @app.exception_handler(Problem)
    async def problem(request, e):
        return JSONResponse(e.body, e.status)

    @app.exception_handler(HTTPException)
    async def http(request, e):
        return await problem(
            request, Problem(e.status_code, str(e.detail), "HTTP_ERROR")
        )

    @app.exception_handler(RequestValidationError)
    @app.exception_handler(ValidationError)
    async def invalid(request, e):
        return await problem(
            request,
            Problem(
                422,
                "Invalid request",
                "VALIDATION_ERROR",
                [dict(field=list(x["loc"]), message=x["msg"]) for x in e.errors()],
            ),
        )

    @app.exception_handler(IntegrityError)
    async def integrity(request, e):
        if e.orig.sqlstate == "23P01":
            return await problem(request, Problem(409, CONFLICT, "EVENT_TIME_CONFLICT"))
        return await problem(
            request,
            Problem(409, "Record conflicts with existing data", "DATA_CONFLICT"),
        )

    @app.exception_handler(Exception)
    async def internal(request, e):
        logging.error(json.dumps(dict(event="request_failed", error=type(e).__name__)))
        return await problem(
            request, Problem(500, "Internal server error", "INTERNAL_ERROR")
        )
