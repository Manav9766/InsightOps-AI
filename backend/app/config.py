"""Release settings. Production refuses to start without access protection."""
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

load_dotenv()
APP_DIR = Path(__file__).resolve().parent
DEFAULT_UPLOAD_LIMIT = 5 * 1024 * 1024
MULTIPART_OVERHEAD = 64 * 1024


def storage_dir() -> Path:
    return Path(os.getenv("INSIGHTOPS_STORAGE_DIR") or APP_DIR / "storage")


@dataclass(frozen=True)
class Settings:
    production: bool
    username: str
    password: str
    origins: tuple[str, ...]
    upload_limit: int
    static_dir: Path | None

    @classmethod
    def from_env(cls):
        environment = os.getenv("INSIGHTOPS_ENV", "development")
        if environment not in ("development", "production"):
            raise RuntimeError("INSIGHTOPS_ENV must be development or production.")
        production = environment == "production"
        username = os.getenv("INSIGHTOPS_USERNAME", "")
        password = os.getenv("INSIGHTOPS_PASSWORD", "")
        if (
            (production or username or password)
            and (
                not username.isascii()
                or not username.strip()
                or ":" in username
                or not password.isascii()
                or len(password) < 24
                or any(not 33 <= ord(c) <= 126 for c in username + password)
            )
        ):
            raise RuntimeError("Set an operator username and a random password of at least 24 characters.")
        default_origins = "" if production else "http://localhost:5173,http://127.0.0.1:5173"
        origins = tuple(x.strip() for x in os.getenv("INSIGHTOPS_ALLOWED_ORIGINS", default_origins).split(",") if x.strip())
        for origin in origins:
            url = urlsplit(origin)
            if url.scheme not in (("https",) if production else ("http", "https")) or not url.hostname or url.path or url.query or url.fragment or url.username or url.password or "*" in origin:
                raise RuntimeError("INSIGHTOPS_ALLOWED_ORIGINS must list exact web origins.")
        upload_limit = int(os.getenv("INSIGHTOPS_MAX_UPLOAD_BYTES", str(DEFAULT_UPLOAD_LIMIT)))
        if not 1 <= upload_limit <= 20 * 1024 * 1024:
            raise RuntimeError("INSIGHTOPS_MAX_UPLOAD_BYTES must be between 1 byte and 20 MiB.")
        static_dir = os.getenv("INSIGHTOPS_STATIC_DIR")
        return cls(production, username, password, origins, upload_limit, Path(static_dir) if static_dir else None)
