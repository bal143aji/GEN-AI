"""Unified launcher for IntraSocial LAN (React + FastAPI + WebSockets + E2EE)."""

from __future__ import annotations

import subprocess
import sys

from app.config import get_lan_ip, settings


def main() -> int:
    lan_ip = get_lan_ip()
    print("=" * 64)
    print("IntraSocial LAN - Modern 3-Column Social & Collaboration Platform")
    print("=" * 64)
    print(f"Local App URL : http://127.0.0.1:{settings.api_port}")
    print(f"LAN App URL   : http://{lan_ip}:{settings.api_port}")
    print(f"API Docs      : http://{lan_ip}:{settings.api_port}/docs")
    print("Press Ctrl+C to stop.")
    print("=" * 64)

    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "app.api.server:app",
        "--host",
        settings.api_host,
        "--port",
        str(settings.api_port),
        "--log-level",
        "info",
    ]
    return subprocess.call(cmd)


if __name__ == "__main__":
    raise SystemExit(main())
