from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field, PositiveInt, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", hide_input_in_errors=True
    )
    app_name: str = Field("Bind Your Momentz", min_length=1)
    app_env: str = "development"
    app_host: str = Field("0.0.0.0", min_length=1)
    app_port: int = Field(8000, gt=0, le=65535)
    database_url: PostgresDsn = Field(repr=False)
    database_url_unpooled: PostgresDsn | None = Field(None, repr=False)
    secret_key: str = Field(min_length=32, repr=False)
    access_token_expire_minutes: PositiveInt = Field(1440, le=525600)
    initial_admin_name: str = ""
    initial_admin_phone: str = ""
    business_timezone: Literal["Asia/Kolkata"] = "Asia/Kolkata"
    currency: Literal["INR"] = "INR"
    cors_origins: str = ""


settings = Settings()
if settings.database_url.scheme in {"postgres", "postgresql"}:
    # SQLAlchemy manages its own pool. Direct connections retain session timezone.
    direct = settings.database_url_unpooled or settings.database_url
    settings.database_url = PostgresDsn("postgresql+psycopg:" + str(direct).split(":", 1)[1])
if settings.database_url.scheme != "postgresql+psycopg":
    raise ValueError("Use postgresql+psycopg")
IST = ZoneInfo(settings.business_timezone)
