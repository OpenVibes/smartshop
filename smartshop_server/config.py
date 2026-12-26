"""Settings from environment variables. Generic defaults; personal values live only in the server's .env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _on(name: str, default: str) -> bool:
    return os.environ.get(name, default).strip().lower() in ("1", "on", "true", "yes")


@dataclass
class Settings:
    data: Path = Path("/data")                      # SQLite + images/
    bind: str = "0.0.0.0"
    port: int = 8910
    registration: str = "closed"
    session_days: int = 30
    currency: str = "INR"                           # what prices are shown in when an offer doesn't say
    ai: bool = True                                 # local verdicts through Ollama
    ollama: str = "http://127.0.0.1:11434"
    model: str = "qwen2.5:7b"
    refresh_hours: float = 12.0                     # SmartShop re-reads store pages this often (0 = never)
    allow_private_fetch: bool = False               # tests only: let the link reader reach 127.0.0.1
    lease_minutes: float = 20.0                     # an ask a worker went quiet on goes back to the queue
    tz: str = "UTC"                                 # what `today` means in lists, searches and `changes`
    notify_url: str = ""                            # alerts to Pingdesk; off unless both are set
    notify_key: str = ""
    demo: bool = False
    run_background: bool = True

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            data=Path(os.environ.get("SMARTSHOP_DATA", "/data")),
            bind=os.environ.get("SMARTSHOP_BIND", "0.0.0.0"),
            port=int(os.environ.get("SMARTSHOP_PORT", "8910")),
            registration=os.environ.get("SMARTSHOP_REGISTRATION", "closed").strip().lower(),
            session_days=int(os.environ.get("SMARTSHOP_SESSION_DAYS", "30")),
            currency=os.environ.get("SMARTSHOP_CURRENCY", "INR").strip().upper()[:3] or "INR",
            ai=_on("SMARTSHOP_AI", "on"),
            ollama=os.environ.get("SMARTSHOP_OLLAMA", "http://127.0.0.1:11434").rstrip("/"),
            model=os.environ.get("SMARTSHOP_MODEL", "qwen2.5:7b"),
            refresh_hours=float(os.environ.get("SMARTSHOP_REFRESH_HOURS", "12")),
            lease_minutes=float(os.environ.get("SMARTSHOP_LEASE_MINUTES", "20")),
            tz=os.environ.get("SMARTSHOP_TZ", "UTC").strip() or "UTC",
            notify_url=os.environ.get("NOTIFY_URL", "").strip(),
            notify_key=os.environ.get("NOTIFY_KEY", "").strip(),
            demo=_on("SMARTSHOP_DEMO", "off"),
        )
