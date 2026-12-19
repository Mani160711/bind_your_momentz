import os
import secrets

from sqlalchemy.engine import make_url

url = os.environ.get("TEST_DATABASE_URL")
if url:
    target = make_url(url)
    if target.drivername != "postgresql+psycopg" or not target.database.endswith(
        "_test"
    ):
        raise RuntimeError("Use a dedicated PostgreSQL database ending in _test")
os.environ.update(
    DATABASE_URL=url or "postgresql+psycopg://localhost/unused_test",
    SECRET_KEY=secrets.token_hex(32),
    INITIAL_ADMIN_NAME="Test",
    INITIAL_ADMIN_PHONE="9000000001",
)
