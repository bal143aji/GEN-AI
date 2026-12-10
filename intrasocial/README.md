# IntraSocial LAN v2.0

IntraSocial LAN is a private Local Area Network (LAN) social networking and collaboration platform combining a three-column React + Vite + Tailwind CSS + Lucide React + Framer Motion frontend with a Python FastAPI + SQLite + WebSocket + End-to-End Encrypted backend.

## Architecture and Python Concepts

- **OOP Domain Models (`app/models/entities.py`)**: `User`, `Post`, `Comment`, `Message`, and `Role` (`member`, `moderator`, `admin`) supporting departments, media/video/file/code/poll posts, reposts, bookmarks, and E2EE envelopes.
- **Security and E2EE (`app/security/crypto.py`, `frontend/src/lib/crypto.js`)**:
  - Argon2id password hashing and HS256 JWT authentication.
  - RSA-2048 keypairs per user wrapped at rest with PBKDF2-HMAC-SHA256 + AES-256-GCM.
  - Client-side E2EE direct messaging using RSA-OAEP-2048 + AES-256-GCM + RSA-PSS-SHA256 (compatible over plain HTTP LAN via `node-forge`).
- **Decorators (`app/security/decorators.py`)**: `@require_auth`, `@require_role`, `@require_owner_or_role`, and `@audit_log`.
- **Generators (`app/services/feed_generator.py`)**: Lazy paginated feed streaming (`iter_posts`, `filter_posts`, `stream_feed_batches`, `get_feed_batch`) supporting `For You` and `Following` tabs.
- **Async I/O (`app/services/async_client.py`)**: Concurrent `asyncio.gather` + `httpx.AsyncClient` requests.
- **REST API and WebSocket Hub (`app/api/server.py`, `app/storage/database.py`)**: Profiles, posts, polls, multipart media/file upload, stories, notifications, communities, trending hashtags, LAN pulse, follow/unfollow, E2EE messaging, admin audit logs, and real-time `/ws` presence/updates.
- **Frontend (`frontend/`)**: Three-column SaaS dashboard (`LeftSidebar`, `Center Feed` with `StoriesBar`, `CreatePostCard`, `PostCard`, and `RightSidebar` with `LAN Pulse`, `Trending in LAN`, `Who to Follow`, Search, Dark/Light mode), plus all 11 functional pages.

## Running Commands (Windows PowerShell)

Start the unified server (serves the built React app + REST API + WebSockets on `0.0.0.0:8000`):

```powershell
python run_intrasocial.py
```

Optional — run frontend in Vite dev mode (`0.0.0.0:5173`, proxying `/api` and `/ws` to port `8000`):

```powershell
cd frontend
npm.cmd run dev
```

Rebuild the React production bundle after frontend edits:

```powershell
cd frontend
npm.cmd run build
```

Run backend tests:

```powershell
python -m pytest -v
```
