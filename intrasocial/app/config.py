"""Application configuration, LAN IP discovery, and secret management."""

from __future__ import annotations

import os
import secrets
import socket
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MEDIA_DIR = DATA_DIR / "media"
DATA_DIR.mkdir(parents=True, exist_ok=True)
MEDIA_DIR.mkdir(parents=True, exist_ok=True)


def get_lan_ip() -> str:
    """Detect the host machine's primary LAN IPv4 address without sending traffic."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("10.255.255.255", 1))
        ip = sock.getsockname()[0]
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass
    finally:
        sock.close()

    try:
        hostname_ip = socket.gethostbyname(socket.gethostname())
        if hostname_ip and not hostname_ip.startswith("127."):
            return hostname_ip
    except OSError:
        pass
    return "127.0.0.1"


def _load_or_create_jwt_secret(secret_file: Path) -> str:
    env_secret = os.environ.get("INTRASOCIAL_JWT_SECRET") or os.environ.get(
        "CIPHERSTREAM_JWT_SECRET"
    )
    if env_secret:
        return env_secret
    if secret_file.exists():
        stored = secret_file.read_text(encoding="utf-8").strip()
        if len(stored) >= 32:
            return stored
    generated = secrets.token_urlsafe(48)
    secret_file.write_text(generated, encoding="utf-8")
    return generated


@dataclass(frozen=True)
class Settings:
    app_name: str = "IntraSocial"
    api_host: str = os.environ.get("INTRASOCIAL_API_HOST", "0.0.0.0")
    api_port: int = int(os.environ.get("INTRASOCIAL_API_PORT", "8000"))
    web_port: int = int(os.environ.get("INTRASOCIAL_WEB_PORT", "8501"))
    db_path: Path = Path(
        os.environ.get("INTRASOCIAL_DB_PATH", str(DATA_DIR / "intrasocial.db"))
    )
    jwt_secret: str = _load_or_create_jwt_secret(DATA_DIR / ".jwt_secret")
    jwt_algorithm: str = "HS256"
    jwt_ttl_minutes: int = 120
    default_feed_batch_size: int = 5
    external_timeout_seconds: float = 4.0

    @property
    def api_base_url(self) -> str:
        local_connect_host = "127.0.0.1" if self.api_host == "0.0.0.0" else self.api_host
        return f"http://{local_connect_host}:{self.api_port}"


settings = Settings()
