import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from alembic import command
from app import repositories as repo
from app.core.config import IST
from app.database.connection import engine
from app.main import app
from scripts.seed import seed

pytestmark = pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"), reason="Set TEST_DATABASE_URL"
)
client = TestClient(app)
day = datetime.now(IST).date() + timedelta(days=10)
event = dict(
    customer_name="Guest",
    customer_phone_number="9876543210",
    event_type="BIRTHDAY",
    event_date=str(day),
    start_time="14:00",
    number_of_hours="2",
)
offer = dict(
    offer_name="Festival", offer_purpose="Celebration", discount_percentage="15"
)


def call(method, path, token="", body=None, code=200):
    response = client.request(
        method,
        "/api/v1/" + path,
        headers={"Authorization": "Bearer " + token} if token else {},
        json=body,
    )
    assert response.status_code == code, (path, response.text)
    return response.json().get("data", response.json())


def login(i):
    data = call("POST", "auth/login", body={"phone_number": f"+91 900000000{i}"})
    assert data["role"] == ["", "ADMIN", "MANAGER", "WORKER"][i]
    return data["access_token"]


@pytest.fixture(scope="module")
def roles():
    with engine.connect() as conn:
        assert not conn.scalar(
            text(
                "SELECT count(*) FROM pg_tables WHERE schemaname='public' AND tablename!='alembic_version'"
            )
        ), "Need an empty test database"
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")
    try:
        seed()
        seed()
        a = login(1)
        for i, role in enumerate(["MANAGER", "WORKER"], 2):
            call(
                "POST",
                "users",
                a,
                dict(full_name=role, phone_number=f"900000000{i}", role=role),
                201,
            )
        call("PUT", "pricing", a, dict(hourly_price="549"))
        yield a, login(2), login(3)
    finally:
        command.downgrade(cfg, "base")


def test_access(roles):
    a, m, w = roles
    assert call("GET", "health")["status"] == "healthy"
    assert len(call("GET", "users?role=ADMIN", a)) == 1
    call("GET", "users/1", a)
    call("PATCH", "users/1", a, dict(role="MANAGER"), 409)
    call("PATCH", "users/1/status", a, dict(is_active=False), 409)
    call(
        "POST",
        "users",
        a,
        dict(full_name="x", phone_number="+91 9000000002", role="ADMIN"),
        409,
    )
    call("POST", "auth/login", body=dict(phone_number="9876543210"), code=401)
    call(
        "POST",
        "auth/login",
        body=dict(phone_number="9000000001", role="ADMIN"),
        code=422,
    )
    call("POST", "users", m, {}, 403)
    call("POST", "events", w, event, 403)
    call("PUT", "pricing", m, dict(hourly_price=10), 403)
    call("GET", "pricing", m)
    call("POST", "offers", w, offer, 403)
    call("GET", "events", w, code=403)
    t = login(1)
    call("POST", "auth/logout", t)
    call("GET", "users", t, code=401)
    t = login(1)
    from app.core.security import digest

    with engine.begin() as conn:
        conn.execute(
            text("UPDATE sessions SET expires_at=now() WHERE digest=:key"),
            dict(key=digest(t)),
        )
    call("GET", "users", t, code=401)
    u = call(
        "POST",
        "users",
        a,
        dict(full_name="X", role="WORKER", phone_number="9000000004"),
        201,
    )
    call("PATCH", f"users/{u['id']}/status", a, dict(is_active=False))
    call("POST", "auth/login", body=dict(phone_number="9000000004"), code=401)


def test_booking(roles):
    a, m, w = roles

    def book(start, h=2, code=409):
        return call(
            "POST", "events", m, event | dict(start_time=start, number_of_hours=h), code
        )

    row = book("14:00", 2, 201)
    path = "events/" + str(row["event_id"])
    for start, h in [("13:00", 2), ("14:00", 2), ("15:00", 2), ("13:00", 4)]:
        assert book(start, h)["error_code"] == "EVENT_TIME_CONFLICT"
    book("12:00", 2, 201)
    book("16:00", 2, 201)
    call("PATCH", path, m, dict(notes="flowers"))
    call("PATCH", path, m, dict(start_time="15:00"), 409)
    call("PATCH", path + "/complete", m, code=409)
    call("PATCH", path + "/cancel", m)
    call("PATCH", path, m, dict(notes="x"), 409)
    book("14:00", 2, 201)
    book("23:00", 2, 201)
    call(
        "POST",
        "events",
        a,
        event | dict(event_date=str(day + timedelta(days=1)), start_time="00:30"),
        409,
    )
    call("GET", "events/today", w)
    rows = call("GET", "events/upcoming", w)
    assert set(rows[0]) == set(
        "event_id booking_reference customer_name event_type event_date start_time end_time number_of_hours notes status".split()
    )
    assert call("GET", "events/schedule?date=" + str(day), m)
    assert call("GET", "events?customer_phone_number=9876543210", a)
    slot = {k: event[k] for k in ["event_date", "number_of_hours", "start_time"]}
    assert not call("POST", "events/check-availability", m, slot)["available"]
    assert (
        call(
            "POST",
            "events/calculate-price",
            m,
            dict(
                number_of_hours=2,
                event_date=str(day),
                discount_type="STUDENT",
                student_offer_enabled=True,
                student_discount_percentage=10,
            ),
        )["final_price"]
        == "988.20"
    )


def test_promotion(roles):
    a, m, w = roles
    call("POST", "offers", a, offer, 201)
    oid = call("POST", "offers", m, offer, 201)["id"]
    path = f"offers/{oid}"
    call("GET", path, a)
    call("GET", "offers", m)
    assert call("GET", "offers/available?event_date=" + str(day), m)
    body = event | dict(
        start_time="06:00",
        discount_type="PROMOTIONAL",
        promotional_offer_id=oid,
        number_of_hours=3,
    )
    row = call("POST", "events", m, body, 201)
    assert row["final_price"] == "1399.95"
    ep = "events/" + str(row["event_id"])
    call("PATCH", path, m, dict(discount_percentage=50, offer_name="Changed"))
    call("PUT", "pricing", a, dict(hourly_price="600"))
    updated = call("PATCH", ep, a, dict(number_of_hours=2))
    assert (
        updated["final_price"] == "933.30"
        and updated["applied_offer_name"] == "Festival"
    )
    call("GET", ep, m)
    call("PUT", "pricing", a, dict(hourly_price=549))
    call("PATCH", path + "/status", m, dict(is_active=False))
    call("PATCH", ep, m, dict(start_time="07:00"), 400)
    call(
        "PATCH", path, m, dict(is_active=True, valid_until=str(day - timedelta(days=1)))
    )
    call("POST", "events", m, body | dict(start_time="02:00"), 400)


def test_race(roles, monkeypatch):
    barrier = Barrier(2, timeout=10)
    original = repo.overlap

    def synchronized(*args):
        result = original(*args)
        assert result is None
        barrier.wait()
        return result

    monkeypatch.setattr(repo, "overlap", synchronized)

    def run(token):
        with TestClient(app) as c:
            return c.post(
                "/api/v1/events",
                json=event | dict(event_date=str(day + timedelta(days=3))),
                headers={"Authorization": "Bearer " + token},
            )

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(run, roles[:2]))
    assert sorted(r.status_code for r in results) == [201, 409]
    assert (
        next(r for r in results if r.status_code == 409).json()["error_code"]
        == "EVENT_TIME_CONFLICT"
    )
    with engine.connect() as conn:
        assert (
            conn.scalar(
                text("SELECT count(*) FROM events WHERE start_at::date=:day"),
                dict(day=day + timedelta(days=3)),
            )
            == 1
        )


def test_completion(roles):
    a, m, w = roles
    row = call(
        "POST", "events", m, event | dict(event_date=str(day + timedelta(days=5))), 201
    )
    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE events SET start_at=now()-interval '3 hours', end_at=now()-interval '1 hour' WHERE id=:id"
            ),
            dict(id=row["event_id"]),
        )
    path = "events/" + str(row["event_id"])
    assert call("PATCH", path + "/complete", a)["status"] == "COMPLETED"
    call("PATCH", path + "/cancel", a, code=409)
    call("PATCH", path, m, dict(notes="closed"), 409)


def test_docs():
    for url in ["/docs", "/redoc", "/openapi.json"]:
        assert client.get(url).status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert sum(map(len, paths.values())) == 27


def test_login_limit():
    from app.core.exceptions import Problem
    from app.core.security import limit

    for _ in range(20):
        limit("test-ip")
    with pytest.raises(Problem) as caught:
        limit("test-ip")
    assert caught.value.status == 429
