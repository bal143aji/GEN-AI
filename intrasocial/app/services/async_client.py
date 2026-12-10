"""Async I/O client utilities for concurrent REST API calls and external integrations."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx


async def _fetch_pypi_package(
    client: httpx.AsyncClient, package_name: str
) -> dict[str, Any]:
    started = time.perf_counter()
    url = f"https://pypi.org/pypi/{package_name}/json"
    try:
        resp = await client.get(url)
        resp.raise_for_status()
        data = resp.json()
        info = data.get("info", {})
        return {
            "source": f"PyPI:{package_name}",
            "status": "live",
            "version": info.get("version", "unknown"),
            "summary": (info.get("summary") or "")[:140],
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        }
    except Exception as exc:
        return {
            "source": f"PyPI:{package_name}",
            "status": "offline_fallback",
            "version": "unavailable",
            "summary": f"External request unavailable ({type(exc).__name__}).",
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        }


async def _fetch_hn_top_stories(
    client: httpx.AsyncClient, limit: int = 3
) -> dict[str, Any]:
    started = time.perf_counter()
    try:
        ids_resp = await client.get(
            "https://hacker-news.firebaseio.com/v0/topstories.json"
        )
        ids_resp.raise_for_status()
        story_ids = ids_resp.json()[:limit]

        async def _get_item(sid: int) -> dict[str, Any]:
            r = await client.get(
                f"https://hacker-news.firebaseio.com/v0/item/{sid}.json"
            )
            r.raise_for_status()
            item = r.json() or {}
            return {
                "title": item.get("title", "Untitled"),
                "url": item.get("url", f"https://news.ycombinator.com/item?id={sid}"),
                "score": item.get("score", 0),
                "by": item.get("by", "unknown"),
            }

        stories = await asyncio.gather(
            *[_get_item(sid) for sid in story_ids], return_exceptions=True
        )
        clean_stories = [s for s in stories if isinstance(s, dict)]
        return {
            "source": "HackerNews",
            "status": "live",
            "stories": clean_stories,
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        }
    except Exception as exc:
        return {
            "source": "HackerNews",
            "status": "offline_fallback",
            "stories": [
                {
                    "title": "Applied Cryptography Best Practices (Cached Reference)",
                    "url": "https://cryptography.io/",
                    "score": 0,
                    "by": "local-cache",
                },
                {
                    "title": "Python Asyncio Concurrent Streams Pattern (Cached Reference)",
                    "url": "https://docs.python.org/3/library/asyncio.html",
                    "score": 0,
                    "by": "local-cache",
                },
            ],
            "note": f"External API unreachable ({type(exc).__name__}); serving local reference.",
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        }


async def _fetch_github_zen(client: httpx.AsyncClient) -> dict[str, Any]:
    started = time.perf_counter()
    try:
        resp = await client.get(
            "https://api.github.com/zen",
            headers={"Accept": "application/vnd.github+json", "User-Agent": "IntraSocial/1.0"},
        )
        resp.raise_for_status()
        return {
            "source": "GitHub Zen",
            "status": "live",
            "quote": resp.text.strip(),
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        }
    except Exception as exc:
        return {
            "source": "GitHub Zen",
            "status": "offline_fallback",
            "quote": "Keep it logically awesome.",
            "note": f"External API unreachable ({type(exc).__name__}).",
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        }


async def fetch_external_briefing(timeout: float = 4.0) -> dict[str, Any]:
    """Concurrently fetch multiple external REST APIs using asyncio.gather."""
    started = time.perf_counter()
    client_timeout = httpx.Timeout(timeout)
    async with httpx.AsyncClient(timeout=client_timeout, follow_redirects=True) as client:
        hn_task = _fetch_hn_top_stories(client, limit=3)
        zen_task = _fetch_github_zen(client)
        fastapi_task = _fetch_pypi_package(client, "fastapi")
        cryptography_task = _fetch_pypi_package(client, "cryptography")
        hn_res, zen_res, fastapi_res, crypto_res = await asyncio.gather(
            hn_task, zen_task, fastapi_task, cryptography_task
        )

    total_ms = round((time.perf_counter() - started) * 1000, 1)
    return {
        "total_concurrent_ms": total_ms,
        "headlines": hn_res,
        "engineering_note": zen_res,
        "dependencies": [fastapi_res, crypto_res],
    }


async def fetch_dashboard_bundle(
    api_base_url: str,
    token: str,
    batch_size: int = 5,
    tag: str | None = None,
    query: str | None = None,
) -> dict[str, Any]:
    """Concurrently query internal REST endpoints (profile, directory, feed) via asyncio.gather."""
    headers = {"Authorization": f"Bearer {token}"}
    feed_params: dict[str, Any] = {"cursor": 0, "batch_size": batch_size}
    if tag:
        feed_params["tag"] = tag
    if query:
        feed_params["q"] = query

    started = time.perf_counter()
    async with httpx.AsyncClient(base_url=api_base_url, timeout=8.0) as client:
        me_req = client.get("/api/users/me", headers=headers)
        users_req = client.get("/api/users", headers=headers)
        feed_req = client.get("/api/posts/feed", headers=headers, params=feed_params)
        lan_req = client.get("/api/lan/info", headers=headers)
        me_resp, users_resp, feed_resp, lan_resp = await asyncio.gather(
            me_req, users_req, feed_req, lan_req
        )

    me_resp.raise_for_status()
    users_resp.raise_for_status()
    feed_resp.raise_for_status()
    lan_resp.raise_for_status()

    return {
        "me": me_resp.json(),
        "users": users_resp.json(),
        "feed": feed_resp.json(),
        "lan_info": lan_resp.json(),
        "fetch_ms": round((time.perf_counter() - started) * 1000, 1),
    }

