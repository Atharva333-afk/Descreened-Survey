"""Filesystem settings for Descreened."""

from dataclasses import dataclass
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
BUNDLED_REPORT = ROOT.parent / "data" / "dashboard.html.gz"


@dataclass(frozen=True)
class Settings:
    directory: Path
    allowed_origins: tuple[str, ...] = ()
    rate_limit: int = 60
    trusted_proxies: tuple[str, ...] = ()

    @classmethod
    def from_env(cls):
        origins = os.environ.get("DESCREENED_ORIGINS", "")
        rate = int(os.environ.get("DESCREENED_RATE_LIMIT", "60"))

        if not 1 <= rate <= 100000:
            raise ValueError(
                "DESCREENED_RATE_LIMIT must be between 1 and 100000."
            )

        proxies = tuple(
            p.strip()
            for p in os.environ.get(
                "DESCREENED_TRUSTED_PROXIES", ""
            ).split(",")
            if p.strip()
        )

        if "*" in proxies:
            raise ValueError("List the specific trusted proxy addresses.")

        return cls(
            Path(os.environ.get("DESCREENED_DATA", "var")).resolve(),
            tuple(
                s.strip().rstrip("/")
                for s in origins.split(",")
                if s.strip()
            ),
            rate,
            proxies,
        )

    @property
    def live_db(self):
        return self.directory / "survey-v2.sqlite3"

    @property
    def archive_db(self):
        return self.directory / "archive.sqlite3"