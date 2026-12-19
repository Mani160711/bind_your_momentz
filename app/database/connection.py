from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

engine = create_engine(
    str(settings.database_url),
    pool_pre_ping=True,
    hide_parameters=True,
    connect_args={"connect_timeout": 15, "options": "-c timezone=Asia/Kolkata"},
)
Factory = sessionmaker(engine, expire_on_commit=False)


def session():
    with Factory() as db:
        yield db
