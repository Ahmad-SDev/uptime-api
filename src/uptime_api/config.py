import os
from dataclasses import dataclass

DEFAULT_DATABASE_URL = "postgresql+psycopg://uptime:uptime@localhost:5432/uptime"


@dataclass(frozen=True)
class Settings:
    database_url: str
    check_interval_seconds: float
    check_timeout_seconds: float

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_url=os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL),
            check_interval_seconds=float(os.environ.get("CHECK_INTERVAL_SECONDS", "30")),
            check_timeout_seconds=float(os.environ.get("CHECK_TIMEOUT_SECONDS", "5")),
        )
